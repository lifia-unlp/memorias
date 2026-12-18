"""SHACL validation tests against ontology/shapes.ttl."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import FOAF, XSD

from memorias_sparql.etl.loader import load_ontology_graph
from memorias_sparql.etl.mapper import VIVO, MemoriasRdfMapper
from memorias_sparql.etl.models import ExtractedDataset

ONTOLOGY_DIR = Path(__file__).resolve().parents[1] / "ontology"
RES = Namespace("https://sw.lifia.ar/memorias/resource/")


def _load_shapes() -> Graph:
    shapes = Graph()
    shapes.parse(ONTOLOGY_DIR / "shapes.ttl", format="turtle")
    return shapes


def test_ontology_files_parse_cleanly() -> None:
    ont = load_ontology_graph(ONTOLOGY_DIR)
    shapes = _load_shapes()
    fuseki_cfg = Graph()
    fuseki_cfg.parse(ONTOLOGY_DIR.parent / "fuseki" / "config.ttl", format="turtle")
    assert len(ont) > 50
    assert len(shapes) > 30
    assert len(fuseki_cfg) > 10


def test_generated_graph_conforms_to_shacl(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    data_graph = mapper.build_graph(sample_dataset)
    ont_graph = load_ontology_graph(ONTOLOGY_DIR)
    shapes_graph = _load_shapes()

    conforms, _, report_text = validate(
        data_graph,
        shacl_graph=shapes_graph,
        ont_graph=ont_graph,
        inference="rdfs",
    )
    assert conforms, f"SHACL validation failed:\n{report_text}"


def test_shacl_rejects_email_publication(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    data_graph = mapper.build_graph(sample_dataset)
    member_uri = RES["member/11111111-1111-4111-8111-111111111111"]
    data_graph.add((member_uri, FOAF.mbox, URIRef("mailto:ana@lifia.info.unlp.edu.ar")))

    conforms, _, report_text = validate(
        data_graph,
        shacl_graph=_load_shapes(),
        ont_graph=load_ontology_graph(ONTOLOGY_DIR),
        inference="rdfs",
    )
    assert not conforms
    assert "foaf:mbox" in report_text


def test_shacl_rejects_invalid_orcid(sample_dataset: ExtractedDataset) -> None:
    mapper = MemoriasRdfMapper()
    data_graph = mapper.build_graph(sample_dataset)
    member_uri = RES["member/11111111-1111-4111-8111-111111111111"]
    data_graph.remove((member_uri, VIVO.orcidId, None))
    data_graph.add((member_uri, VIVO.orcidId, Literal("invalid-orcid", datatype=XSD.string)))

    conforms, _, _ = validate(
        data_graph,
        shacl_graph=_load_shapes(),
        ont_graph=load_ontology_graph(ONTOLOGY_DIR),
        inference="rdfs",
    )
    assert not conforms
