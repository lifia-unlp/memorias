"""HTTP integration tests for the FastAPI Linked Data & SPARQL gateway."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph

from memorias_sparql.config import Settings
from memorias_sparql.etl.loader import load_ontology_graph
from memorias_sparql.etl.mapper import MemoriasRdfMapper
from memorias_sparql.etl.models import ExtractedDataset
from memorias_sparql.etl.void import build_void_graph
from memorias_sparql.server.app import create_app
from memorias_sparql.server.examples import build_query_examples
from memorias_sparql.server.fuseki_client import (
    SparqlProxyResponse,
    extract_resource_subgraph,
)
from memorias_sparql.server.sparql_guard import validate_read_only_sparql

ONTOLOGY_DIR = Path(__file__).resolve().parents[1] / "ontology"
MEMBER_ID = "11111111-1111-4111-8111-111111111111"


class InMemorySparqlBackend:
    """In-memory RDFLib backend implementing SparqlBackend for integration tests."""

    def __init__(self, dataset: ExtractedDataset, base_uri: str) -> None:
        self.base_uri = base_uri
        mapper = MemoriasRdfMapper(base_uri=base_uri)
        self.data_graph = mapper.build_graph(dataset)
        self.ont_graph = load_ontology_graph(ONTOLOGY_DIR)
        self.void_graph = build_void_graph(dataset, self.data_graph, base_uri=base_uri)

        self.union_graph = Graph()
        self.union_graph += self.ont_graph
        self.union_graph += self.data_graph
        self.union_graph += self.void_graph

    async def execute_query(self, query: str, accept: str | None = None) -> SparqlProxyResponse:
        res = self.union_graph.query(query)
        if res.type == "CONSTRUCT" or res.type == "DESCRIBE":
            body = res.graph.serialize(format="turtle").encode("utf-8")
            return SparqlProxyResponse(200, body, "text/turtle; charset=utf-8")
        body = res.serialize(format="json")
        return SparqlProxyResponse(200, body, "application/sparql-results+json")

    async def fetch_resource_graph(self, resource_uri: str) -> Graph:
        return extract_resource_subgraph(self.union_graph, resource_uri, self.base_uri)

    async def fetch_named_graph(self, graph_uri: str) -> Graph:
        if graph_uri.endswith("/graph/void"):
            return self.void_graph
        if graph_uri.endswith("/graph/ontology"):
            return self.ont_graph
        return self.data_graph


@pytest.fixture
def client(sample_dataset: ExtractedDataset) -> TestClient:
    settings = Settings(
        base_uri="https://sw.lifia.ar/memorias/",
        ontology_dir=ONTOLOGY_DIR,
    )
    backend = InMemorySparqlBackend(sample_dataset, base_uri=settings.normalized_base_uri)
    app = create_app(settings=settings, backend=backend)
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/memorias/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_sparql_get_and_post_and_cors(client: TestClient) -> None:
    query = "PREFIX foaf: <http://xmlns.com/foaf/0.1/> SELECT ?name WHERE { ?p foaf:name ?name . }"

    # GET
    r_get = client.get("/memorias/sparql", params={"query": query}, headers={"Origin": "https://yasgui.triply.cc"})
    assert r_get.status_code == 200
    assert r_get.headers.get("access-control-allow-origin") == "*"
    data = json.loads(r_get.content)
    names = [row["name"]["value"] for row in data["results"]["bindings"]]
    assert "Ana García" in names

    # POST application/sparql-query
    r_post_raw = client.post(
        "/memorias/sparql",
        content=query.encode("utf-8"),
        headers={"Content-Type": "application/sparql-query"},
    )
    assert r_post_raw.status_code == 200

    # POST application/x-www-form-urlencoded
    r_post_form = client.post(
        "/memorias/sparql",
        data={"query": query},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r_post_form.status_code == 200


@pytest.mark.parametrize(
    "write_query",
    [
        "INSERT DATA { <http://example.org/s> <http://example.org/p> 'x' }",
        "DELETE WHERE { ?s ?p ?o }",
        "DROP ALL",
        "CLEAR DEFAULT",
        "LOAD <http://evil.example/data.ttl>",
    ],
)
def test_sparql_blocks_update_operations(client: TestClient, write_query: str) -> None:
    resp = client.post(
        "/memorias/sparql",
        content=write_query.encode("utf-8"),
        headers={"Content-Type": "application/sparql-query"},
    )
    assert resp.status_code == 403


def test_sparql_allows_forbidden_word_inside_string_literal(client: TestClient) -> None:
    query = 'SELECT ?s WHERE { ?s ?p "DELETE this title" . }'
    resp = client.get("/memorias/sparql", params={"query": query})
    assert resp.status_code == 200


def test_resource_303_content_negotiation(client: TestClient) -> None:
    url = f"/memorias/resource/member/{MEMBER_ID}"

    # Browser -> 303 to /page/
    r_html = client.get(
        url,
        headers={"Accept": "text/html,application/xhtml+xml"},
        follow_redirects=False,
    )
    assert r_html.status_code == 303
    assert r_html.headers["location"] == f"/memorias/page/member/{MEMBER_ID}"
    assert "Accept" in r_html.headers["vary"]

    # RDF Turtle -> 303 to /data/
    r_ttl = client.get(url, headers={"Accept": "text/turtle"}, follow_redirects=False)
    assert r_ttl.status_code == 303
    assert r_ttl.headers["location"] == f"/memorias/data/member/{MEMBER_ID}"

    # Unsupported media type -> 406
    r_406 = client.get(url, headers={"Accept": "image/png"}, follow_redirects=False)
    assert r_406.status_code == 406


@pytest.mark.parametrize(
    ("accept", "expected_mime", "rdflib_fmt"),
    [
        ("text/turtle", "text/turtle", "turtle"),
        ("application/ld+json", "application/ld+json", "json-ld"),
        ("application/rdf+xml", "application/rdf+xml", "xml"),
        ("application/n-triples", "application/n-triples", "nt"),
    ],
)
def test_data_endpoint_serializations(
    client: TestClient,
    accept: str,
    expected_mime: str,
    rdflib_fmt: str,
) -> None:
    resp = client.get(f"/memorias/data/member/{MEMBER_ID}", headers={"Accept": accept})
    assert resp.status_code == 200
    assert expected_mime in resp.headers["content-type"]
    assert "Accept" in resp.headers["vary"]

    g = Graph()
    g.parse(data=resp.content, format=rdflib_fmt)
    assert len(g) > 5


def test_data_and_page_return_404_for_unknown_resource(client: TestClient) -> None:
    missing_id = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/memorias/data/member/{missing_id}").status_code == 404
    assert client.get(f"/memorias/page/member/{missing_id}").status_code == 404
    assert client.get("/memorias/resource/unknown/123", follow_redirects=False).status_code == 404


def test_page_endpoint_renders_html_with_links(client: TestClient) -> None:
    resp = client.get(f"/memorias/page/member/{MEMBER_ID}")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    body = resp.text
    assert "Ana García" in body
    assert "https://memorias.lifia.ar/members/ana-garcia" in body
    assert "https://orcid.org/0000-0002-1825-0097" in body
    assert 'rel="alternate" type="text/turtle"' in body


def test_ontology_and_void_endpoints(client: TestClient) -> None:
    # Ontology as Turtle
    r_ont_ttl = client.get("/memorias/ontology", headers={"Accept": "text/turtle"})
    assert r_ont_ttl.status_code == 200
    assert "text/turtle" in r_ont_ttl.headers["content-type"]
    g_ont = Graph()
    g_ont.parse(data=r_ont_ttl.content, format="turtle")
    assert len(g_ont) > 30

    # Ontology as HTML
    r_ont_html = client.get("/memorias/ontology", headers={"Accept": "text/html"})
    assert r_ont_html.status_code == 200
    assert "Vocabulario Memorias LIFIA" in r_ont_html.text

    # VoID as JSON-LD
    r_void = client.get("/memorias/void", headers={"Accept": "application/ld+json"})
    assert r_void.status_code == 200
    assert "application/ld+json" in r_void.headers["content-type"]
    g_void = Graph()
    g_void.parse(data=r_void.content, format="json-ld")
    assert len(g_void) > 10


def test_index_ui_renders_yasgui_and_course_examples(client: TestClient) -> None:
    resp = client.get("/memorias/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    body = resp.text
    assert "yasgui" in body.lower()
    assert "Nivel 1" in body
    assert "Nivel 4" in body
    assert 'curl -i -H "Accept: text/turtle"' in body


def test_all_course_example_queries_are_valid_read_only_sparql(client: TestClient) -> None:
    examples = build_query_examples("https://sw.lifia.ar/memorias/")
    assert len(examples) >= 10
    for ex in examples:
        # Every example must pass the read-only guard
        validated = validate_read_only_sparql(ex.sparql)
        assert validated
        # Non-federated queries without GRAPH clauses execute cleanly on the in-memory union graph
        if not ex.federated and "GRAPH <" not in ex.sparql:
            resp = client.post(
                "/memorias/sparql",
                content=ex.sparql.encode("utf-8"),
                headers={"Content-Type": "application/sparql-query"},
            )
            assert resp.status_code == 200, f"Example '{ex.id}' failed: {resp.text}"
