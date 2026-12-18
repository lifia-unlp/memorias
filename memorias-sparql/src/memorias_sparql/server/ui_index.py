"""Lightweight interactive SPARQL & Linked Data UI (YASGUI + didactic catalog)."""

import json
from html import escape

from memorias_sparql.server.examples import build_query_examples

_PREFIX_ROWS: list[tuple[str, str, str]] = [
    ("mem:", "{base}ontology#", "Vocabulario local Memorias LIFIA"),
    ("res:", "{base}resource/", "Recursos / instancias del laboratorio"),
    ("vivo:", "http://vivoweb.org/ontology/core#", "VIVO-ISF (investigación académica)"),
    ("foaf:", "http://xmlns.com/foaf/0.1/", "Personas y organizaciones"),
    ("bibo:", "http://purl.org/ontology/bibo/", "Publicaciones y tesis"),
    ("dcterms:", "http://purl.org/dc/terms/", "Metadatos Dublin Core"),
    ("skos:", "http://www.w3.org/2004/02/skos/core#", "Áreas temáticas y tags"),
    ("owl:", "http://www.w3.org/2002/07/owl#", "Enlaces de identidad (owl:sameAs)"),
    ("void:", "http://rdfs.org/ns/void#", "Descripción del dataset VoID"),
]


def render_index_html(base_uri: str, mount_prefix: str, portal_base_url: str) -> str:
    """Render the main SPARQL workbench and Semantic Web course companion page."""
    normalized_base = base_uri.rstrip("/") + "/"
    sparql_path = f"{mount_prefix}/sparql" if mount_prefix else "/sparql"
    ont_path = f"{mount_prefix}/ontology" if mount_prefix else "/ontology"
    void_path = f"{mount_prefix}/void" if mount_prefix else "/void"

    examples = build_query_examples(normalized_base)
    examples_json = json.dumps(
        [
            {
                "id": ex.id,
                "level": ex.level,
                "levelLabel": ex.level_label,
                "title": ex.title,
                "description": ex.description,
                "sparql": ex.sparql,
                "federated": ex.federated,
            }
            for ex in examples
        ],
        ensure_ascii=False,
    )

    grouped_html_parts: list[str] = []
    seen_levels: dict[int, list[str]] = {}
    level_labels: dict[int, str] = {}
    for ex in examples:
        level_labels[ex.level] = ex.level_label
        badge = ' <span class="badge">Federada</span>' if ex.federated else ""
        card = (
            f'<div class="example-card">'
            f'<div class="example-title">{escape(ex.title)}{badge}</div>'
            f'<div class="example-desc">{escape(ex.description)}</div>'
            f'<button type="button" class="btn-load" data-example-id="{escape(ex.id)}">'
            f"Cargar en el editor</button>"
            f"</div>"
        )
        seen_levels.setdefault(ex.level, []).append(card)

    for lvl in sorted(seen_levels):
        cards_html = "\n".join(seen_levels[lvl])
        grouped_html_parts.append(
            f'<div class="level-group">'
            f"<h3>{escape(level_labels[lvl])}</h3>"
            f'<div class="examples-grid">{cards_html}</div>'
            f"</div>"
        )
    examples_section_html = "\n".join(grouped_html_parts)

    prefix_rows_html = "\n".join(
        f"<tr><td><code>{escape(pfx)}</code></td>"
        f"<td><code>{escape(ns.format(base=normalized_base))}</code></td>"
        f"<td>{escape(desc)}</td></tr>"
        for pfx, ns, desc in _PREFIX_ROWS
    )

    curl_sample_uri = f"{normalized_base}resource/organization/unlp"

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Memorias LIFIA — Endpoint SPARQL &amp; Linked Open Data</title>
  <link rel="stylesheet" href="https://unpkg.com/@triply/yasgui/build/yasgui.min.css" />
  <style>
    :root {{
      color-scheme: light;
      --bg: #f8fafc;
      --card: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --accent: #1d4ed8;
      --accent-soft: #eff6ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .container {{ max-width: 1180px; margin: 0 auto; padding: 1.5rem 1.25rem 3rem; }}
    header {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1.5rem;
      margin-bottom: 1.25rem;
    }}
    h1 {{ margin: 0 0 0.35rem 0; font-size: 1.6rem; }}
    .subtitle {{ color: var(--muted); margin: 0 0 1rem 0; font-size: 0.95rem; }}
    .meta-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }}
    .pill {{
      display: inline-block;
      padding: 0.32rem 0.7rem;
      border-radius: 5px;
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--accent);
      text-decoration: none;
      font-size: 0.85rem;
    }}
    .pill:hover {{ background: var(--accent-soft); }}
    .tabs {{
      display: flex;
      gap: 0.5rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 1rem;
    }}
    .tab-btn {{
      padding: 0.6rem 1rem;
      border: 1px solid transparent;
      border-bottom: none;
      border-radius: 6px 6px 0 0;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-size: 0.92rem;
      font-weight: 600;
    }}
    .tab-btn.active {{
      background: var(--card);
      color: var(--accent);
      border-color: var(--border);
      margin-bottom: -1px;
    }}
    .panel {{
      display: none;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 0 8px 8px 8px;
      padding: 1.25rem;
    }}
    .panel.active {{ display: block; }}
    .level-group {{ margin-bottom: 1.25rem; }}
    .level-group h3 {{
      font-size: 1rem;
      margin: 0 0 0.6rem 0;
      color: var(--muted);
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.25rem;
    }}
    .examples-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
      gap: 0.75rem;
    }}
    .example-card {{
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.85rem;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.5rem;
      background: #fcfcfd;
    }}
    .example-title {{ font-weight: 600; font-size: 0.92rem; }}
    .example-desc {{ font-size: 0.84rem; color: var(--muted); }}
    .badge {{
      display: inline-block;
      font-size: 0.72rem;
      padding: 0.1rem 0.4rem;
      border-radius: 4px;
      background: var(--accent-soft);
      color: var(--accent);
      margin-left: 0.35rem;
    }}
    .btn-load {{
      align-self: flex-start;
      padding: 0.35rem 0.7rem;
      font-size: 0.82rem;
      border: 1px solid var(--accent);
      border-radius: 4px;
      background: var(--accent);
      color: #ffffff;
      cursor: pointer;
    }}
    .btn-load:hover {{ opacity: 0.92; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    th, td {{
      text-align: left;
      padding: 0.55rem 0.65rem;
      border-bottom: 1px solid var(--border);
    }}
    th {{ color: var(--muted); font-weight: 600; }}
    pre {{
      background: #0f172a;
      color: #e2e8f0;
      padding: 0.9rem 1rem;
      border-radius: 6px;
      overflow-x: auto;
      font-size: 0.84rem;
    }}
    #fallback-editor {{ display: none; }}
    #fallback-query {{
      width: 100%;
      min-height: 200px;
      font-family: ui-monospace, monospace;
      font-size: 0.86rem;
      padding: 0.75rem;
      border: 1px solid var(--border);
      border-radius: 6px;
    }}
    #fallback-output {{
      margin-top: 0.75rem;
      max-height: 400px;
      overflow: auto;
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Memorias LIFIA — Endpoint SPARQL &amp; Linked Open Data</h1>
      <p class="subtitle">
        Grafo RDF de investigadores, publicaciones, proyectos, tesis y becas del LIFIA (UNLP),
        modelado con VIVO-ISF, FOAF, BIBO, DCTerms y SKOS. Solo lectura con razonamiento RDFS.
      </p>
      <div class="meta-bar">
        <a class="pill" href="{escape(sparql_path)}">Endpoint SPARQL: {escape(sparql_path)}</a>
        <a class="pill" href="{escape(ont_path)}">Ontología (mem:)</a>
        <a class="pill" href="{escape(void_path)}">Descriptor VoID</a>
        <a class="pill" href="{escape(portal_base_url)}" target="_blank" rel="noopener">
          Portal Memorias Web
        </a>
      </div>
    </header>

    <nav class="tabs" role="tablist">
      <button type="button" class="tab-btn active" data-tab="editor">Editor SPARQL</button>
      <button type="button" class="tab-btn" data-tab="examples">
        Consultas de ejemplo (Cátedra)
      </button>
      <button type="button" class="tab-btn" data-tab="prefixes">Prefijos y Ontología</button>
      <button type="button" class="tab-btn" data-tab="conneg">Content Negotiation (curl)</button>
    </nav>

    <section id="panel-editor" class="panel active">
      <div id="yasgui"></div>
      <div id="fallback-editor">
        <p class="subtitle">
          Editor local (YASGUI CDN no disponible). Endpoint: <code>{escape(sparql_path)}</code>
        </p>
        <textarea id="fallback-query"></textarea>
        <div style="margin-top: 0.5rem;">
          <button type="button" id="fallback-run" class="btn-load">Ejecutar consulta</button>
        </div>
        <pre id="fallback-output"></pre>
      </div>
    </section>

    <section id="panel-examples" class="panel">
      <p class="subtitle">
        Consultas graduadas para prácticas de Web Semántica. Hacé clic en cualquier ejemplo
        para cargarlo directamente en el editor SPARQL.
      </p>
      {examples_section_html}
    </section>

    <section id="panel-prefixes" class="panel">
      <h2>Prefijos estándar del grafo</h2>
      <table>
        <thead>
          <tr><th>Prefijo</th><th>Namespace</th><th>Uso</th></tr>
        </thead>
        <tbody>
          {prefix_rows_html}
        </tbody>
      </table>
      <p class="subtitle" style="margin-top: 1rem;">
        La definición completa de clases y propiedades locales se puede consultar en
        <a href="{escape(ont_path)}">{escape(ont_path)}</a> y las estadísticas del dataset en
        <a href="{escape(void_path)}">{escape(void_path)}</a>.
      </p>
    </section>

    <section id="panel-conneg" class="panel">
      <h2>Pruebas de Content Negotiation y Cool URIs (303 See Other)</h2>
      <p class="subtitle">
        Cada recurso bajo <code>{escape(normalized_base)}resource/{{tipo}}/{{id}}</code>
        responde <code>303 See Other</code> hacia <code>/page/</code> (HTML) o
        <code>/data/</code> (RDF) según el encabezado HTTP <code>Accept</code>.
      </p>
      <pre># 1. Inspeccionar la redirección 303 See Other (sin seguirla)
curl -i -H "Accept: text/turtle" "{escape(curl_sample_uri)}"

# 2. Obtener representación en Turtle siguiendo la redirección (-L)
curl -L -H "Accept: text/turtle" "{escape(curl_sample_uri)}"

# 3. Obtener representación en JSON-LD
curl -L -H "Accept: application/ld+json" "{escape(curl_sample_uri)}"

# 4. Obtener representación en RDF/XML
curl -L -H "Accept: application/rdf+xml" "{escape(curl_sample_uri)}"

# 5. Comprobar rechazo 406 Not Acceptable para formato no soportado
curl -i -H "Accept: image/png" "{escape(curl_sample_uri)}"

# 6. Descargar el vocabulario local (mem:) en Turtle
curl -H "Accept: text/turtle" "{escape(normalized_base)}ontology"

# 7. Consultar el endpoint SPARQL por POST (application/sparql-query)
curl -X POST "{escape(normalized_base)}sparql" \\
  -H "Content-Type: application/sparql-query" \\
  -H "Accept: application/sparql-results+json" \\
  --data 'SELECT ?s ?name WHERE {{
    ?s a <http://xmlns.com/foaf/0.1/Person> ;
       <http://xmlns.com/foaf/0.1/name> ?name
  }} LIMIT 5'</pre>
    </section>
  </div>

  <script src="https://unpkg.com/@triply/yasgui/build/yasgui.min.js"></script>
  <script>
    const SPARQL_ENDPOINT = {json.dumps(sparql_path)};
    const EXAMPLES = {examples_json};
    let yasguiInstance = null;

    function switchTab(tabName) {{
      document.querySelectorAll(".tab-btn").forEach((b) => {{
        b.classList.toggle("active", b.dataset.tab === tabName);
      }});
      document.querySelectorAll(".panel").forEach((p) => {{
        p.classList.toggle("active", p.id === "panel-" + tabName);
      }});
    }}

    document.querySelectorAll(".tab-btn").forEach((btn) => {{
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    }});

    function loadQueryIntoEditor(queryText) {{
      switchTab("editor");
      if (yasguiInstance) {{
        const tab = yasguiInstance.getTab();
        if (tab) {{
          tab.setQuery(queryText);
          return;
        }}
      }}
      const fallbackArea = document.getElementById("fallback-query");
      if (fallbackArea) fallbackArea.value = queryText;
    }}

    document.querySelectorAll(".btn-load").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const found = EXAMPLES.find((e) => e.id === btn.dataset.exampleId);
        if (found) loadQueryIntoEditor(found.sparql);
      }});
    }});

    if (typeof Yasgui !== "undefined") {{
      yasguiInstance = new Yasgui(document.getElementById("yasgui"), {{
        requestConfig: {{ endpoint: SPARQL_ENDPOINT }},
        copyEndpointOnNewTab: true,
      }});
      const initialTab = yasguiInstance.getTab();
      if (initialTab && EXAMPLES.length > 0) {{
        initialTab.setQuery(EXAMPLES[0].sparql);
      }}
    }} else {{
      const fallback = document.getElementById("fallback-editor");
      const area = document.getElementById("fallback-query");
      const out = document.getElementById("fallback-output");
      fallback.style.display = "block";
      if (EXAMPLES.length > 0) area.value = EXAMPLES[0].sparql;
      document.getElementById("fallback-run").addEventListener("click", async () => {{
        out.textContent = "Ejecutando...";
        try {{
          const resp = await fetch(SPARQL_ENDPOINT, {{
            method: "POST",
            headers: {{
              "Content-Type": "application/sparql-query",
              "Accept": "application/sparql-results+json, text/turtle;q=0.9",
            }},
            body: area.value,
          }});
          out.textContent = await resp.text();
        }} catch (err) {{
          out.textContent = "Error: " + err;
        }}
      }});
    }}
  </script>
</body>
</html>
"""
