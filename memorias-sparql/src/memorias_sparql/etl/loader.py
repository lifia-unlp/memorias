"""Atomic Named Graph loader for Apache Jena Fuseki via Graph Store Protocol."""

from pathlib import Path

import httpx
from rdflib import Graph

from memorias_sparql.config import Settings
from memorias_sparql.etl.db import extract_from_postgres
from memorias_sparql.etl.mapper import MemoriasRdfMapper
from memorias_sparql.etl.void import build_void_graph


def load_ontology_graph(ontology_dir: Path) -> Graph:
    """Parse memorias.ttl and external-orgs.ttl into a combined TBox/reference graph."""
    g = Graph()
    for filename in ("memorias.ttl", "external-orgs.ttl"):
        path = ontology_dir / filename
        if path.exists():
            g.parse(path, format="turtle")
    return g


def put_named_graph(
    gsp_url: str,
    graph_uri: str,
    graph: Graph,
    *,
    auth: tuple[str, str] | None = None,
    timeout: float = 60.0,
    client: httpx.Client | None = None,
) -> httpx.Response:
    """Atomically replace a named graph in Fuseki using HTTP PUT (Graph Store Protocol)."""
    payload = graph.serialize(format="turtle").encode("utf-8")
    headers = {"Content-Type": "text/turtle; charset=utf-8"}

    if client is not None:
        resp = client.put(gsp_url, params={"graph": graph_uri}, content=payload, headers=headers)
        resp.raise_for_status()
        return resp

    with httpx.Client(auth=auth, timeout=timeout) as managed_client:
        resp = managed_client.put(
            gsp_url,
            params={"graph": graph_uri},
            content=payload,
            headers=headers,
        )
        resp.raise_for_status()
        return resp


def is_fuseki_empty(
    query_url: str,
    *,
    timeout: float = 10.0,
    client: httpx.Client | None = None,
) -> bool:
    """Return True if Fuseki's default graph currently has no triples (e.g. after restart)."""
    query = b"ASK { ?s ?p ?o }"
    headers = {
        "Content-Type": "application/sparql-query",
        "Accept": "application/sparql-results+json",
    }
    if client is not None:
        resp = client.post(query_url, content=query, headers=headers)
    else:
        with httpx.Client(timeout=timeout) as managed_client:
            resp = managed_client.post(query_url, content=query, headers=headers)
    resp.raise_for_status()
    return not bool(resp.json().get("boolean", False))


def put_default_graph(
    gsp_url: str,
    graph: Graph,
    *,
    auth: tuple[str, str] | None = None,
    timeout: float = 60.0,
    client: httpx.Client | None = None,
) -> httpx.Response:
    """Atomically replace the default graph in Fuseki using HTTP PUT (?default)."""
    payload = graph.serialize(format="turtle").encode("utf-8")
    headers = {"Content-Type": "text/turtle; charset=utf-8"}

    if client is not None:
        resp = client.put(gsp_url, params={"default": ""}, content=payload, headers=headers)
        resp.raise_for_status()
        return resp

    with httpx.Client(auth=auth, timeout=timeout) as managed_client:
        resp = managed_client.put(
            gsp_url,
            params={"default": ""},
            content=payload,
            headers=headers,
        )
        resp.raise_for_status()
        return resp


def sync_all(settings: Settings, *, client: httpx.Client | None = None) -> dict[str, int]:
    """Run full ETL: extract from PostgreSQL, map to RDF, generate VoID, and load into Fuseki."""
    dataset = extract_from_postgres(settings.database_url)
    mapper = MemoriasRdfMapper(
        base_uri=settings.normalized_base_uri,
        portal_base_url=settings.normalized_portal_base_url,
    )
    data_graph = mapper.build_graph(dataset)
    void_graph = build_void_graph(dataset, data_graph, base_uri=settings.normalized_base_uri)
    ontology_graph = load_ontology_graph(settings.ontology_dir)

    auth = (
        (settings.fuseki_admin_user, settings.fuseki_admin_password)
        if settings.fuseki_admin_user and settings.fuseki_admin_password
        else None
    )
    put_named_graph(
        settings.fuseki_gsp_url,
        settings.ontology_graph_uri,
        ontology_graph,
        auth=auth,
        client=client,
    )
    put_named_graph(
        settings.fuseki_gsp_url,
        settings.data_graph_uri,
        data_graph,
        auth=auth,
        client=client,
    )
    put_named_graph(
        settings.fuseki_gsp_url,
        settings.void_graph_uri,
        void_graph,
        auth=auth,
        client=client,
    )

    # Also materialize the union into the default graph so ja:DatasetRDFS serves
    # full RDFS inference on default-graph queries without needing GRAPH clauses.
    union_graph = Graph()
    union_graph += ontology_graph
    union_graph += data_graph
    union_graph += void_graph
    put_default_graph(
        settings.fuseki_gsp_url,
        union_graph,
        auth=auth,
        client=client,
    )

    return {
        "ontology_triples": len(ontology_graph),
        "data_triples": len(data_graph),
        "void_triples": len(void_graph),
        "default_union_triples": len(union_graph),
        "members": len(dataset.members),
        "publications": len(dataset.publications),
        "projects": len(dataset.projects),
        "theses": len(dataset.theses),
        "scholarships": len(dataset.scholarships),
    }
