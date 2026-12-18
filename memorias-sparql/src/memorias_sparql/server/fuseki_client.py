"""Async SPARQL backend protocol and Apache Jena Fuseki HTTP client."""

from dataclasses import dataclass
from typing import Protocol

import httpx
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, FOAF, OWL, RDFS, SKOS, VOID, XSD

VIVO = Namespace("http://vivoweb.org/ontology/core#")
BIBO = Namespace("http://purl.org/ontology/bibo/")


@dataclass(frozen=True)
class SparqlProxyResponse:
    status_code: int
    content: bytes
    content_type: str


class SparqlBackend(Protocol):
    async def execute_query(self, query: str, accept: str | None = None) -> SparqlProxyResponse: ...

    async def fetch_resource_graph(self, resource_uri: str) -> Graph: ...

    async def fetch_named_graph(self, graph_uri: str) -> Graph: ...


def bind_standard_prefixes(graph: Graph, base_uri: str) -> Graph:
    normalized = base_uri.rstrip("/") + "/"
    graph.bind("mem", Namespace(f"{normalized}ontology#"))
    graph.bind("res", Namespace(f"{normalized}resource/"))
    graph.bind("vivo", VIVO)
    graph.bind("foaf", FOAF)
    graph.bind("bibo", BIBO)
    graph.bind("dcterms", DCTERMS)
    graph.bind("skos", SKOS)
    graph.bind("owl", OWL)
    graph.bind("rdfs", RDFS)
    graph.bind("void", VOID)
    graph.bind("xsd", XSD)
    return graph


def _validate_iri(iri: str) -> str:
    if any(ch in iri for ch in ("<", ">", '"', " ", "\n", "\r", "\t")):
        raise ValueError(f"Invalid IRI: {iri!r}")
    return iri


def build_resource_construct_query(resource_uri: str) -> str:
    """Build a CONSTRUCT query returning outgoing, incoming, and 1-hop auxiliary triples."""
    safe_uri = _validate_iri(resource_uri)
    return f"""
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX vivo: <http://vivoweb.org/ontology/core#>

CONSTRUCT {{
    <{safe_uri}> ?p ?o .
    ?s ?p_in <{safe_uri}> .
    ?o rdfs:label ?o_label .
    ?o skos:prefLabel ?o_pref .
    ?s rdfs:label ?s_label .
    ?aux ?aux_p ?aux_o .
}}
WHERE {{
    {{
        <{safe_uri}> ?p ?o .
        OPTIONAL {{ ?o rdfs:label ?o_label . }}
        OPTIONAL {{ ?o skos:prefLabel ?o_pref . }}
        OPTIONAL {{
            FILTER(?p IN (vivo:dateTimeInterval, vivo:relatedBy))
            BIND(?o AS ?aux)
            ?aux ?aux_p ?aux_o .
        }}
    }}
    UNION
    {{
        ?s ?p_in <{safe_uri}> .
        OPTIONAL {{ ?s rdfs:label ?s_label . }}
    }}
}}
"""


class FusekiClient:
    """Async HTTP client talking to Apache Jena Fuseki's read-only /query endpoint."""

    def __init__(
        self,
        query_url: str,
        base_uri: str = "https://sw.lifia.ar/memorias/",
        timeout_seconds: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.query_url = query_url
        self.base_uri = base_uri
        self.timeout_seconds = timeout_seconds
        self._external_client = client

    async def _post_query(self, query: str, accept: str) -> httpx.Response:
        headers = {
            "Content-Type": "application/sparql-query; charset=utf-8",
            "Accept": accept,
        }
        if self._external_client is not None:
            return await self._external_client.post(
                self.query_url,
                content=query.encode("utf-8"),
                headers=headers,
                timeout=self.timeout_seconds,
            )
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            return await client.post(
                self.query_url,
                content=query.encode("utf-8"),
                headers=headers,
            )

    async def execute_query(self, query: str, accept: str | None = None) -> SparqlProxyResponse:
        effective_accept = accept or "application/sparql-results+json, text/turtle;q=0.9, */*;q=0.8"
        resp = await self._post_query(query, effective_accept)
        content_type = resp.headers.get("content-type", "application/sparql-results+json")
        return SparqlProxyResponse(
            status_code=resp.status_code,
            content=resp.content,
            content_type=content_type,
        )

    async def fetch_resource_graph(self, resource_uri: str) -> Graph:
        query = build_resource_construct_query(resource_uri)
        resp = await self._post_query(query, "text/turtle")
        resp.raise_for_status()
        g = bind_standard_prefixes(Graph(), self.base_uri)
        if resp.content.strip():
            g.parse(data=resp.content, format="turtle")
        return g

    async def fetch_named_graph(self, graph_uri: str) -> Graph:
        safe_graph = _validate_iri(graph_uri)
        query = f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ GRAPH <{safe_graph}> {{ ?s ?p ?o }} }}"
        resp = await self._post_query(query, "text/turtle")
        resp.raise_for_status()
        g = bind_standard_prefixes(Graph(), self.base_uri)
        if resp.content.strip():
            g.parse(data=resp.content, format="turtle")
        return g


def extract_resource_subgraph(full_graph: Graph, resource_uri: str, base_uri: str) -> Graph:
    """In-memory helper mirroring build_resource_construct_query for tests/local mode."""
    target = URIRef(resource_uri)
    sub = bind_standard_prefixes(Graph(), base_uri)
    for p, o in full_graph.predicate_objects(target):
        sub.add((target, p, o))
        if isinstance(o, URIRef):
            for lbl in full_graph.objects(o, RDFS.label):
                sub.add((o, RDFS.label, lbl))
            for pref in full_graph.objects(o, SKOS.prefLabel):
                sub.add((o, SKOS.prefLabel, pref))
            if p in (VIVO.dateTimeInterval, VIVO.relatedBy):
                for ap, ao in full_graph.predicate_objects(o):
                    sub.add((o, ap, ao))
    for s, p in full_graph.subject_predicates(target):
        sub.add((s, p, target))
        if isinstance(s, URIRef):
            for lbl in full_graph.objects(s, RDFS.label):
                sub.add((s, RDFS.label, lbl))
    return sub
