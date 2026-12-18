"""Lightweight HTML rendering for dereferenced Linked Data resources and ontology."""

from html import escape

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import FOAF, RDF, RDFS, SKOS

_BASE_CSS = """
:root { color-scheme: light; --bg: #fafafa; --card: #ffffff; --border: #e2e8f0;
        --text: #1e293b; --muted: #64748b; --accent: #1d4ed8; }
body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg);
       color: var(--text); margin: 0; padding: 2rem 1rem; line-height: 1.5; }
main { max-width: 980px; margin: 0 auto; background: var(--card);
       border: 1px solid var(--border); border-radius: 8px; padding: 1.75rem; }
header { border-bottom: 1px solid var(--border); padding-bottom: 1rem; margin-bottom: 1.5rem; }
h1 { margin: 0 0 0.25rem 0; font-size: 1.5rem; }
h2 { font-size: 1.1rem; margin: 1.75rem 0 0.75rem 0; }
.uri { font-family: ui-monospace, monospace; font-size: 0.875rem; color: var(--muted);
       word-break: break-all; }
.actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.75rem; }
.btn { display: inline-block; padding: 0.3rem 0.65rem; font-size: 0.82rem;
       border: 1px solid var(--border); border-radius: 4px; text-decoration: none;
       color: var(--accent); background: #f8fafc; }
.btn-primary { background: var(--accent); color: #ffffff; border-color: var(--accent); }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { text-align: left; vertical-align: top; padding: 0.55rem 0.65rem;
         border-bottom: 1px solid var(--border); }
th { width: 28%; color: var(--muted); font-weight: 600; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.lang, .dt { font-size: 0.75rem; color: var(--muted); margin-left: 0.35rem; }
.nav { margin-bottom: 1rem; font-size: 0.85rem; }
"""


def _compact_uri(graph: Graph, uri: URIRef) -> str:
    try:
        return graph.namespace_manager.qname(uri)
    except Exception:
        return str(uri)


def _label_for(graph: Graph, node: URIRef) -> str:
    for pred in (RDFS.label, SKOS.prefLabel, FOAF.name):
        for val in graph.objects(node, pred):
            return str(val)
    return _compact_uri(graph, node)


def _render_term(graph: Graph, term: object, base_uri: str, mount_prefix: str) -> str:
    if isinstance(term, URIRef):
        raw = str(term)
        href = raw
        if raw.startswith(base_uri):
            rel = raw[len(base_uri) :]
            href = f"{mount_prefix}/{rel}" if mount_prefix else f"/{rel}"
        display = _label_for(graph, term)
        return f'<a href="{escape(href)}">{escape(display)}</a>'
    if isinstance(term, Literal):
        text = escape(str(term))
        if term.language:
            return f'{text}<span class="lang">@{escape(term.language)}</span>'
        if term.datatype:
            dt_short = _compact_uri(graph, term.datatype)
            if dt_short != "xsd:string":
                return f'{text}<span class="dt">{escape(dt_short)}</span>'
        return text
    return escape(str(term))


def render_resource_html(
    graph: Graph,
    resource_uri: str,
    *,
    base_uri: str,
    mount_prefix: str,
    data_path: str,
) -> str:
    """Render a dereferenced RDF resource as a clean, navigable HTML page."""
    subject = URIRef(resource_uri)
    title = _label_for(graph, subject)
    types = [
        _compact_uri(graph, t)
        for t in graph.objects(subject, RDF.type)
        if isinstance(t, URIRef)
    ]
    portal_urls = [
        str(u)
        for u in graph.objects(subject, FOAF.isPrimaryTopicOf)
        if isinstance(u, URIRef)
    ]

    outgoing = sorted(
        ((_compact_uri(graph, p), p, o) for p, o in graph.predicate_objects(subject)),
        key=lambda item: (item[0], str(item[2])),
    )
    incoming = sorted(
        ((_compact_uri(graph, p), s, p) for s, p in graph.subject_predicates(subject)),
        key=lambda item: (item[0], str(item[1])),
    )

    out_rows = "\n".join(
        f"<tr><th>{escape(p_qname)}</th>"
        f"<td>{_render_term(graph, o, base_uri, mount_prefix)}</td></tr>"
        for p_qname, _p, o in outgoing
    )

    in_section = ""
    if incoming:
        in_rows = "\n".join(
            f"<tr><th>{escape(p_qname)}</th>"
            f"<td>{_render_term(graph, s, base_uri, mount_prefix)}</td></tr>"
            for p_qname, s, _p in incoming
        )
        in_section = f"""
        <h2>Referencias entrantes</h2>
        <table><tbody>{in_rows}</tbody></table>
        """

    portal_btn = ""
    if portal_urls:
        portal_btn = (
            f'<a class="btn btn-primary" href="{escape(portal_urls[0])}" '
            f'target="_blank" rel="noopener">Ver ficha en Memorias</a>'
        )

    types_html = ", ".join(escape(t) for t in types) if types else "rdfs:Resource"
    home_href = f"{mount_prefix}/" if mount_prefix else "/"

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)} — Memorias Linked Data</title>
  <link rel="alternate" type="text/turtle" href="{escape(data_path)}?format=ttl" />
  <link rel="alternate" type="application/ld+json" href="{escape(data_path)}?format=jsonld" />
  <link rel="alternate" type="application/rdf+xml" href="{escape(data_path)}?format=rdfxml" />
  <link rel="alternate" type="application/n-triples" href="{escape(data_path)}?format=nt" />
  <style>{_BASE_CSS}</style>
</head>
<body>
  <main>
    <div class="nav"><a href="{escape(home_href)}">Memorias SPARQL &amp; Linked Data</a></div>
    <header>
      <h1>{escape(title)}</h1>
      <div class="uri">{escape(resource_uri)}</div>
      <div class="uri">Tipo: {types_html}</div>
      <div class="actions">
        {portal_btn}
        <a class="btn" href="{escape(data_path)}?format=ttl">Turtle</a>
        <a class="btn" href="{escape(data_path)}?format=jsonld">JSON-LD</a>
        <a class="btn" href="{escape(data_path)}?format=rdfxml">RDF/XML</a>
        <a class="btn" href="{escape(data_path)}?format=nt">N-Triples</a>
      </div>
    </header>
    <h2>Propiedades</h2>
    <table><tbody>{out_rows}</tbody></table>
    {in_section}
  </main>
</body>
</html>
"""


def render_graph_summary_html(
    graph: Graph,
    title: str,
    canonical_uri: str,
    download_path: str,
    mount_prefix: str,
) -> str:
    """Render an ontology or VoID graph as a lightweight readable HTML page."""
    home_href = f"{mount_prefix}/" if mount_prefix else "/"
    turtle_preview = escape(graph.serialize(format="turtle"))
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)}</title>
  <link rel="alternate" type="text/turtle" href="{escape(download_path)}?format=ttl" />
  <link rel="alternate" type="application/ld+json" href="{escape(download_path)}?format=jsonld" />
  <link rel="alternate" type="application/rdf+xml" href="{escape(download_path)}?format=rdfxml" />
  <style>{_BASE_CSS}
  pre {{ background: #f8fafc; border: 1px solid var(--border); padding: 1rem;
         overflow-x: auto; font-size: 0.82rem; border-radius: 6px; }}
  </style>
</head>
<body>
  <main>
    <div class="nav"><a href="{escape(home_href)}">Memorias SPARQL &amp; Linked Data</a></div>
    <header>
      <h1>{escape(title)}</h1>
      <div class="uri">{escape(canonical_uri)}</div>
      <div class="actions">
        <a class="btn" href="{escape(download_path)}?format=ttl">Turtle</a>
        <a class="btn" href="{escape(download_path)}?format=jsonld">JSON-LD</a>
        <a class="btn" href="{escape(download_path)}?format=rdfxml">RDF/XML</a>
        <a class="btn" href="{escape(download_path)}?format=nt">N-Triples</a>
      </div>
    </header>
    <pre>{turtle_preview}</pre>
  </main>
</body>
</html>
"""
