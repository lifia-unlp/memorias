"""Curated, graded SPARQL query examples for the Semantic Web course."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QueryExample:
    id: str
    level: int
    level_label: str
    title: str
    description: str
    sparql: str
    federated: bool = False


def build_query_examples(base_uri: str = "https://sw.lifia.ar/memorias/") -> list[QueryExample]:
    base = base_uri.rstrip("/") + "/"
    mem_ns = f"{base}ontology#"
    void_graph = f"{base}graph/void"
    ont_graph = f"{base}graph/ontology"

    return [
        # --- Nivel 1: Consultas básicas ---
        QueryExample(
            id="n1-members-orcid",
            level=1,
            level_label="Nivel 1 — Básico",
            title="Integrantes con ORCID y enlace a Memorias",
            description=(
                "Lista investigadores del laboratorio, su identificador ORCID normalizado, "
                "el enlace owl:sameAs y la ficha HTML en memorias-web."
            ),
            sparql=f"""PREFIX mem:  <{mem_ns}>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX vivo: <http://vivoweb.org/ontology/core#>
PREFIX owl:  <http://www.w3.org/2002/07/owl#>

SELECT ?member ?name ?orcid ?portalPage
WHERE {{
  ?member a mem:ResearchMember ;
          foaf:name ?name ;
          foaf:isPrimaryTopicOf ?portalPage .
  OPTIONAL {{ ?member vivo:orcidId ?orcid . }}
}}
ORDER BY ?name
LIMIT 25""",
        ),
        QueryExample(
            id="n1-recent-publications",
            level=1,
            level_label="Nivel 1 — Básico",
            title="Publicaciones recientes (con inferencia RDFS)",
            description=(
                "Consulta por la superclase bibo:Document. Con el razonador RDFS de Fuseki "
                "devuelve artículos, papers de conferencia, libros y tesis."
            ),
            sparql="""PREFIX bibo:    <http://purl.org/ontology/bibo/>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?pub ?title ?year ?doi
WHERE {
  ?pub a bibo:Document ;
       dcterms:title ?title ;
       dcterms:issued ?year .
  OPTIONAL { ?pub bibo:doi ?doi . }
}
ORDER BY DESC(?year) ?title
LIMIT 25""",
        ),
        # --- Nivel 2: Relaciones, OPTIONAL y FILTER ---
        QueryExample(
            id="n2-vivo-authorship",
            level=2,
            level_label="Nivel 2 — Relaciones y filtros",
            title="Publicaciones por integrante (reificación VIVO Authorship)",
            description=(
                "Muestra cómo VIVO-ISF reifica la relación de autoría mediante nodos "
                "vivo:Authorship, conectando publicaciones con integrantes del laboratorio."
            ),
            sparql="""PREFIX vivo:    <http://vivoweb.org/ontology/core#>
PREFIX foaf:    <http://xmlns.com/foaf/0.1/>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?authorName ?pubTitle ?year
WHERE {
  ?authorship a vivo:Authorship ;
              vivo:relates ?member ;
              vivo:relates ?pub .
  ?member a foaf:Person ;
          foaf:name ?authorName .
  ?pub dcterms:title ?pubTitle ;
       dcterms:issued ?year .
}
ORDER BY DESC(?year) ?authorName
LIMIT 30""",
        ),
        QueryExample(
            id="n2-funded-projects",
            level=2,
            level_label="Nivel 2 — Relaciones y filtros",
            title="Proyectos financiados y organismos (ROR / Wikidata)",
            description=(
                "Vincula proyectos con su organismo financiador y expone los enlaces "
                "owl:sameAs hacia ROR y Wikidata."
            ),
            sparql=f"""PREFIX mem:     <{mem_ns}>
PREFIX vivo:    <http://vivoweb.org/ontology/core#>
PREFIX foaf:    <http://xmlns.com/foaf/0.1/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX owl:     <http://www.w3.org/2002/07/owl#>

SELECT ?title ?code ?orgName ?externalId ?amount
WHERE {{
  ?project a vivo:Project ;
           dcterms:title ?title ;
           vivo:assignedBy ?org .
  ?org foaf:name ?orgName .
  OPTIONAL {{ ?project mem:projectCode ?code . }}
  OPTIONAL {{ ?project mem:fundingAmount ?amount . }}
  OPTIONAL {{ ?org owl:sameAs ?externalId . }}
}}
ORDER BY ?orgName ?title
LIMIT 30""",
        ),
        QueryExample(
            id="n2-theses-progress",
            level=2,
            level_label="Nivel 2 — Relaciones y filtros",
            title="Tesis en curso o avanzadas (uso de FILTER)",
            description=(
                "Filtra tesis con porcentaje de avance mayor o igual a 50% mostrando "
                "nivel, carrera y tesista."
            ),
            sparql=f"""PREFIX mem:     <{mem_ns}>
PREFIX bibo:    <http://purl.org/ontology/bibo/>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?title ?level ?student ?progress
WHERE {{
  ?thesis a bibo:Thesis ;
          dcterms:title ?title ;
          mem:progressPercentage ?progress .
  OPTIONAL {{ ?thesis mem:thesisLevel ?level . }}
  OPTIONAL {{ ?thesis mem:studentText ?student . }}
  FILTER(?progress >= 50)
}}
ORDER BY DESC(?progress) ?title""",
        ),
        # --- Nivel 3: Agregaciones y otras formas SPARQL ---
        QueryExample(
            id="n3-pubs-by-year",
            level=3,
            level_label="Nivel 3 — Agregaciones y grafos",
            title="Cantidad de publicaciones por año y tipo BibTeX",
            description="Ejemplo de agregación con GROUP BY, COUNT y ordenamiento descendente.",
            sparql=f"""PREFIX mem:     <{mem_ns}>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?year ?bibtexType (COUNT(?pub) AS ?total)
WHERE {{
  ?pub mem:bibtexType ?bibtexType ;
       dcterms:issued ?year .
}}
GROUP BY ?year ?bibtexType
ORDER BY DESC(?year) DESC(?total)""",
        ),
        QueryExample(
            id="n3-coauthorship-construct",
            level=3,
            level_label="Nivel 3 — Agregaciones y grafos",
            title="Construir grafo de coautorías (CONSTRUCT)",
            description=(
                "Genera un grafo RDF derivado con relaciones foaf:knows entre integrantes "
                "que compartieron al menos una publicación."
            ),
            sparql="""PREFIX foaf:    <http://xmlns.com/foaf/0.1/>
PREFIX dcterms: <http://purl.org/dc/terms/>

CONSTRUCT {
  ?m1 foaf:knows ?m2 ;
      foaf:name ?name1 .
  ?m2 foaf:name ?name2 .
}
WHERE {
  ?pub dcterms:creator ?m1 , ?m2 .
  ?m1 foaf:name ?name1 .
  ?m2 foaf:name ?name2 .
  FILTER(STR(?m1) < STR(?m2))
}
LIMIT 50""",
        ),
        QueryExample(
            id="n3-ask-conicet",
            level=3,
            level_label="Nivel 3 — Agregaciones y grafos",
            title="Verificar si hay becas financiadas por CONICET (ASK)",
            description="Consulta booleana (ASK) que devuelve true/false.",
            sparql=f"""PREFIX mem:  <{mem_ns}>
PREFIX vivo: <http://vivoweb.org/ontology/core#>

ASK {{
  ?s a mem:Scholarship ;
     vivo:assignedBy <{base}resource/organization/conicet> .
}}""",
        ),
        # --- Nivel 4: Web Semántica avanzada ---
        QueryExample(
            id="n4-inspect-ontology",
            level=4,
            level_label="Nivel 4 — Web Semántica avanzada",
            title="Explorar clases y propiedades del vocabulario local (TBox)",
            description=(
                "Inspecciona el grafo de ontología para descubrir términos propios (mem:) "
                "y sus etiquetas en español."
            ),
            sparql=f"""PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl:  <http://www.w3.org/2002/07/owl#>

SELECT ?term ?type ?label
WHERE {{
  GRAPH <{ont_graph}> {{
    ?term a ?type ;
          rdfs:label ?label .
    FILTER(?type IN (owl:Class, owl:ObjectProperty, owl:DatatypeProperty))
    FILTER(LANG(?label) = "es")
  }}
}}
ORDER BY ?type ?term""",
        ),
        QueryExample(
            id="n4-void-stats",
            level=4,
            level_label="Nivel 4 — Web Semántica avanzada",
            title="Consultar estadísticas del dataset en el grafo VoID",
            description=(
                "Lee la metadata VoID (cantidad de tripletas, última actualización y "
                "particiones por clase) directamente desde el named graph VoID."
            ),
            sparql=f"""PREFIX void:    <http://rdfs.org/ns/void#>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?class ?entities ?totalTriples ?modified
WHERE {{
  GRAPH <{void_graph}> {{
    ?ds a void:Dataset ;
        void:triples ?totalTriples ;
        dcterms:modified ?modified ;
        void:classPartition ?part .
    ?part void:class ?class ;
          void:entities ?entities .
  }}
}}
ORDER BY DESC(?entities)""",
        ),
        QueryExample(
            id="n4-federated-wikidata",
            level=4,
            level_label="Nivel 4 — Web Semántica avanzada",
            title="Consulta federada con Wikidata (SERVICE)",
            description=(
                "Cruza los organismos de Memorias con Wikidata usando owl:sameAs para "
                "obtener etiquetas y descripciones externas en tiempo real."
            ),
            sparql="""PREFIX foaf:   <http://xmlns.com/foaf/0.1/>
PREFIX owl:    <http://www.w3.org/2002/07/owl#>
PREFIX schema: <http://schema.org/>

SELECT ?localName ?wdEntity ?wdDescription
WHERE {
  ?org a foaf:Organization ;
       foaf:name ?localName ;
       owl:sameAs ?wdEntity .
  FILTER(STRSTARTS(STR(?wdEntity), "http://www.wikidata.org/entity/"))
  SERVICE <https://query.wikidata.org/sparql> {
    ?wdEntity schema:description ?wdDescription .
    FILTER(LANG(?wdDescription) = "es")
  }
}""",
            federated=True,
        ),
    ]
