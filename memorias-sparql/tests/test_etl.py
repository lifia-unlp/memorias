"""Unit tests for ETL SQL privacy, RDF mapping, VoID generation, and Fuseki loader."""

import httpx
import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, FOAF, OWL, RDF, RDFS, SKOS, VOID, XSD

from memorias_sparql.config import Settings
from memorias_sparql.etl import cli, db
from memorias_sparql.etl.loader import is_fuseki_empty, put_default_graph, put_named_graph
from memorias_sparql.etl.mapper import BIBO, VIVO, MemoriasRdfMapper
from memorias_sparql.etl.models import ExtractedDataset
from memorias_sparql.etl.void import build_void_graph

MEM = Namespace("https://sw.lifia.ar/memorias/ontology#")
RES = Namespace("https://sw.lifia.ar/memorias/resource/")


def test_normalize_database_url_strips_prisma_schema_param() -> None:
    prisma_url = "postgresql://new_memorias:secret@postgres-db:5432/new_memorias?schema=public"
    assert (
        db.normalize_database_url(prisma_url)
        == "postgresql://new_memorias:secret@postgres-db:5432/new_memorias"
    )
    mixed_url = (
        "postgresql://user:pass@postgres-db:5432/new_memorias?schema=public&sslmode=require"
    )
    assert (
        db.normalize_database_url(mixed_url)
        == "postgresql://user:pass@postgres-db:5432/new_memorias?sslmode=require"
    )


def test_sql_queries_exclude_sensitive_and_unmapped_fields() -> None:
    forbidden = (
        "personalEmail",
        "institutionalEmail",
        "phone",
        "notes",
        "featured",
        "followUpItemId",
    )
    all_sql = "\n".join(
        [
            db._SQL_MEMBERS,
            db._SQL_PUBLICATIONS,
            db._SQL_PROJECTS,
            db._SQL_THESES,
            db._SQL_SCHOLARSHIPS,
            db._SQL_FINGERPRINT,
        ]
    )
    for col in forbidden:
        assert col not in all_sql, f"Forbidden column '{col}' found in ETL SQL"


def test_member_mapping(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    g = mapper.build_graph(sample_dataset)

    member_uri = RES["member/11111111-1111-4111-8111-111111111111"]
    assert (member_uri, RDF.type, MEM.ResearchMember) in g
    assert (member_uri, RDF.type, FOAF.Person) in g
    assert (member_uri, FOAF.name, Literal("Ana García", datatype=XSD.string)) in g
    assert (
        member_uri,
        FOAF.isPrimaryTopicOf,
        URIRef("https://memorias.lifia.ar/members/ana-garcia"),
    ) in g
    assert (member_uri, VIVO.orcidId, Literal("0000-0002-1825-0097", datatype=XSD.string)) in g
    assert (member_uri, OWL.sameAs, URIRef("https://orcid.org/0000-0002-1825-0097")) in g
    assert (
        member_uri,
        FOAF.depiction,
        URIRef("https://memorias.lifia.ar/uploads/ana.jpg"),
    ) in g
    assert (member_uri, RDFS.seeAlso, URIRef("https://dblp.org/pid/12/3456")) in g
    # Invalid URL must be skipped
    assert (member_uri, RDFS.seeAlso, URIRef("not-a-valid-url")) not in g
    # Emails must never be published
    assert len(list(g.objects(member_uri, FOAF.mbox))) == 0
    # Position at LIFIA & UNLP & CIC generated, CONICET omitted
    assert (
        RES["position/11111111-1111-4111-8111-111111111111-lifia"],
        RDF.type,
        VIVO.Position,
    ) in g
    assert (
        RES["position/11111111-1111-4111-8111-111111111111-conicet"],
        RDF.type,
        VIVO.Position,
    ) not in g
    # Multilingual overview
    assert (
        member_uri,
        VIVO.overview,
        Literal("Investigadora en Web Semántica e Ingeniería Web.", lang="es"),
    ) in g
    assert (
        member_uri,
        VIVO.overview,
        Literal("Researcher in Semantic Web and Web Engineering.", lang="en"),
    ) in g
    assert len(list(g.objects(member_uri, DCTERMS.modified))) == 1


def test_publication_mapping_and_bibtex_fields(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    g = mapper.build_graph(sample_dataset)

    pub_uri = RES["publication/22222222-2222-4222-8222-222222222222"]
    member_uri = RES["member/11111111-1111-4111-8111-111111111111"]
    proj_uri = RES["project/33333333-3333-4333-8333-333333333333"]
    thesis_uri = RES["thesis/44444444-4444-4444-8444-444444444444"]

    assert (pub_uri, RDF.type, BIBO.AcademicArticle) in g
    assert (pub_uri, DCTERMS.issued, Literal("2025", datatype=XSD.gYear)) in g
    assert (pub_uri, BIBO.doi, Literal("10.1000/xyz123", datatype=XSD.string)) in g
    assert (pub_uri, OWL.sameAs, URIRef("https://doi.org/10.1000/xyz123")) in g
    assert (pub_uri, BIBO.isbn, Literal("978-3-16-148410-0", datatype=XSD.string)) in g
    assert (pub_uri, BIBO.issn, Literal("1570-8268", datatype=XSD.string)) in g
    assert (pub_uri, BIBO.edition, Literal("1st", datatype=XSD.string)) in g
    assert (pub_uri, BIBO.chapter, Literal("4", datatype=XSD.string)) in g
    assert (pub_uri, MEM.editorText, Literal("Jane Editor", datatype=XSD.string)) in g
    assert (pub_uri, MEM.series, Literal("LNCS", datatype=XSD.string)) in g
    assert (pub_uri, DCTERMS.creator, member_uri) in g
    assert (pub_uri, MEM.relatedProject, proj_uri) in g
    assert (pub_uri, MEM.relatedThesis, thesis_uri) in g

    auth_uri = RES[
        "authorship/22222222-2222-4222-8222-222222222222-11111111-1111-4111-8111-111111111111"
    ]
    assert (auth_uri, RDF.type, VIVO.Authorship) in g
    assert (auth_uri, VIVO.relates, pub_uri) in g
    assert (auth_uri, VIVO.relates, member_uri) in g


def test_project_thesis_scholarship_mapping(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    g = mapper.build_graph(sample_dataset)

    proj_uri = RES["project/33333333-3333-4333-8333-333333333333"]
    thesis_uri = RES["thesis/44444444-4444-4444-8444-444444444444"]
    schol_uri = RES["scholarship/55555555-5555-4555-8555-555555555555"]

    # Project
    assert (proj_uri, RDF.type, VIVO.Project) in g
    assert (proj_uri, RDF.type, VIVO.Grant) in g
    assert (proj_uri, VIVO.assignedBy, RES["organization/agencia-idi"]) in g
    assert (proj_uri, MEM.fundingAmount, Literal("ARS 15.000.000", datatype=XSD.string)) in g

    # Thesis
    assert (thesis_uri, RDF.type, BIBO.Thesis) in g
    assert (
        thesis_uri,
        MEM.otherAdvisorsText,
        Literal("Dr. Asesor Externo", datatype=XSD.string),
    ) in g
    assert (thesis_uri, MEM.progressPercentage, Literal(80, datatype=XSD.integer)) in g
    assert (RES["topic/fuseki"], RDF.type, SKOS.Concept) in g
    assert (thesis_uri, DCTERMS.subject, RES["topic/sparql"]) in g

    # Scholarship
    assert (schol_uri, RDF.type, MEM.Scholarship) in g
    assert (schol_uri, VIVO.assignedBy, RES["organization/conicet"]) in g
    assert (schol_uri, MEM.relatedProject, proj_uri) in g
    assert (schol_uri, MEM.relatedThesis, thesis_uri) in g


def test_void_graph_generation(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    data_graph = mapper.build_graph(sample_dataset)
    void_graph = build_void_graph(sample_dataset, data_graph)

    dataset_uri = URIRef("https://sw.lifia.ar/memorias/void#dataset")
    assert (dataset_uri, RDF.type, VOID.Dataset) in void_graph
    assert (
        dataset_uri,
        VOID.sparqlEndpoint,
        URIRef("https://sw.lifia.ar/memorias/sparql"),
    ) in void_graph
    assert (dataset_uri, VOID.triples, Literal(len(data_graph), datatype=XSD.integer)) in void_graph
    assert (dataset_uri, VOID.entities, Literal(5, datatype=XSD.integer)) in void_graph


def test_put_named_graph_sends_valid_turtle_via_gsp(sample_dataset: ExtractedDataset) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["content_type"] = request.headers.get("content-type")
        captured["body"] = request.content
        return httpx.Response(204)

    transport = httpx.MockTransport(handler)
    mapper = MemoriasRdfMapper()
    g = mapper.build_graph(sample_dataset)

    with httpx.Client(transport=transport) as client:
        resp = put_named_graph(
            "http://fuseki:3030/memorias/data",
            "https://sw.lifia.ar/memorias/graph/data",
            g,
            client=client,
        )

    assert resp.status_code == 204
    assert captured["method"] == "PUT"
    assert "graph=https%3A%2F%2Fsw.lifia.ar%2Fmemorias%2Fgraph%2Fdata" in str(captured["url"])
    assert "text/turtle" in str(captured["content_type"])

    parsed = Graph()
    parsed.parse(data=captured["body"], format="turtle")
    assert len(parsed) == len(g)


def test_put_default_graph_sends_default_param(sample_dataset: ExtractedDataset) -> None:
    captured_url: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_url.append(str(request.url))
        return httpx.Response(204)

    mapper = MemoriasRdfMapper()
    g = mapper.build_graph(sample_dataset)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        resp = put_default_graph("http://fuseki:3030/memorias/data", g, client=client)

    assert resp.status_code == 204
    assert "default=" in captured_url[0]


def test_is_fuseki_empty() -> None:
    empty_client = httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"boolean": False}))
    )
    non_empty_client = httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"boolean": True}))
    )
    assert is_fuseki_empty("http://fuseki:3030/memorias/query", client=empty_client) is True
    assert is_fuseki_empty("http://fuseki:3030/memorias/query", client=non_empty_client) is False


def test_watch_loop_skips_sync_when_fingerprint_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fingerprints = iter(["fp-aaa", "fp-aaa", "fp-aaa", "fp-bbb"])
    # Cycle 1: empty -> sync; Cycle 2: non-empty & same fp -> skip;
    # Cycle 3: Fuseki restarted empty & same fp -> re-sync; Cycle 4: new fp -> sync
    empty_states = iter([True, False, True, False])
    sync_calls: list[int] = []

    monkeypatch.setattr(cli, "compute_db_fingerprint", lambda _url: next(fingerprints))
    monkeypatch.setattr(cli, "is_fuseki_empty", lambda _url: next(empty_states))
    monkeypatch.setattr(
        cli,
        "sync_all",
        lambda _settings: sync_calls.append(1) or {"data_triples": 10},
    )
    monkeypatch.setattr(cli.time, "sleep", lambda _secs: None)

    cli.run_watch_loop(Settings(sync_interval_seconds=1), max_cycles=4)
    assert len(sync_calls) == 3
