"""VoID (Vocabulary of Interlinked Datasets) metadata generator."""

from datetime import UTC, datetime

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, FOAF, RDF, RDFS, SKOS, VOID, XSD

from memorias_sparql.etl.models import ExtractedDataset

VIVO = Namespace("http://vivoweb.org/ontology/core#")
BIBO = Namespace("http://purl.org/ontology/bibo/")


def build_void_graph(
    dataset: ExtractedDataset,
    data_graph: Graph,
    base_uri: str = "https://sw.lifia.ar/memorias/",
    generated_at: datetime | None = None,
) -> Graph:
    """Build a VoID descriptor graph summarizing the published dataset."""
    normalized_base = base_uri.rstrip("/") + "/"
    mem = Namespace(f"{normalized_base}ontology#")
    timestamp = generated_at or datetime.now(UTC)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)

    g = Graph()
    g.bind("void", VOID)
    g.bind("dcterms", DCTERMS)
    g.bind("foaf", FOAF)
    g.bind("mem", mem)
    g.bind("vivo", VIVO)
    g.bind("bibo", BIBO)
    g.bind("skos", SKOS)
    g.bind("xsd", XSD)

    dataset_uri = URIRef(f"{normalized_base}void#dataset")
    void_doc_uri = URIRef(f"{normalized_base}void")
    sparql_endpoint = URIRef(f"{normalized_base}sparql")
    lifia_uri = URIRef(f"{normalized_base}resource/organization/lifia")

    g.add((void_doc_uri, RDF.type, VOID.DatasetDescription))
    g.add((void_doc_uri, FOAF.primaryTopic, dataset_uri))
    g.add(
        (
            void_doc_uri,
            DCTERMS.title,
            Literal("Descripción VoID del dataset Memorias LIFIA", lang="es"),
        )
    )

    g.add((dataset_uri, RDF.type, VOID.Dataset))
    g.add((dataset_uri, DCTERMS.title, Literal("Memorias LIFIA — Linked Open Data", lang="es")))
    g.add((dataset_uri, DCTERMS.title, Literal("LIFIA Memorias — Linked Open Data", lang="en")))
    g.add(
        (
            dataset_uri,
            DCTERMS.description,
            Literal(
                "Grafo RDF de investigadores, publicaciones, proyectos, tesis y becas "
                "del LIFIA (UNLP).",
                lang="es",
            ),
        )
    )
    g.add((dataset_uri, DCTERMS.publisher, lifia_uri))
    g.add((dataset_uri, DCTERMS.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))
    g.add((dataset_uri, DCTERMS.modified, Literal(timestamp.isoformat(), datatype=XSD.dateTime)))
    g.add((dataset_uri, FOAF.homepage, URIRef(normalized_base)))
    g.add((dataset_uri, VOID.sparqlEndpoint, sparql_endpoint))
    g.add((dataset_uri, VOID.uriSpace, Literal(f"{normalized_base}resource/", datatype=XSD.string)))
    g.add((dataset_uri, VOID.triples, Literal(len(data_graph), datatype=XSD.integer)))

    distinct_entities = (
        len(dataset.members)
        + len(dataset.publications)
        + len(dataset.projects)
        + len(dataset.theses)
        + len(dataset.scholarships)
    )
    g.add((dataset_uri, VOID.entities, Literal(distinct_entities, datatype=XSD.integer)))

    for vocab in (
        URIRef(f"{normalized_base}ontology#"),
        URIRef(str(VIVO)),
        URIRef(str(FOAF)),
        URIRef(str(BIBO)),
        URIRef(str(DCTERMS)),
        URIRef(str(SKOS)),
        URIRef(str(RDFS)),
    ):
        g.add((dataset_uri, VOID.vocabulary, vocab))

    partitions: list[tuple[str, URIRef, int]] = [
        ("members", mem.ResearchMember, len(dataset.members)),
        ("publications", BIBO.Document, len(dataset.publications)),
        ("projects", VIVO.Project, len(dataset.projects)),
        ("theses", BIBO.Thesis, len(dataset.theses)),
        ("scholarships", mem.Scholarship, len(dataset.scholarships)),
    ]
    for slug, cls_uri, count in partitions:
        part_uri = URIRef(f"{normalized_base}void#partition-{slug}")
        g.add((dataset_uri, VOID.classPartition, part_uri))
        g.add((part_uri, VOID["class"], cls_uri))
        g.add((part_uri, VOID.entities, Literal(count, datatype=XSD.integer)))

    return g
