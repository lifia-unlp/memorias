"""FastAPI Linked Data server, Content Negotiation, and Read-Only SPARQL 1.1 Gateway."""

from urllib.parse import parse_qs, urlparse

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from rdflib import Graph

from memorias_sparql.config import Settings
from memorias_sparql.server.content_negotiation import (
    TURTLE_FORMAT,
    MediaFormat,
    negotiate_format,
)
from memorias_sparql.server.fuseki_client import (
    FusekiClient,
    SparqlBackend,
    bind_standard_prefixes,
)
from memorias_sparql.server.html_views import (
    render_graph_summary_html,
    render_resource_html,
)
from memorias_sparql.server.sparql_guard import (
    SparqlValidationError,
    validate_read_only_sparql,
)
from memorias_sparql.server.ui_index import render_index_html

ALLOWED_RESOURCE_TYPES: frozenset[str] = frozenset(
    {
        "member",
        "publication",
        "project",
        "thesis",
        "scholarship",
        "organization",
        "topic",
        "position",
        "authorship",
        "interval",
    }
)


def _serialize_graph_response(graph: Graph, fmt: MediaFormat) -> Response:
    assert fmt.rdflib_format is not None
    payload = graph.serialize(format=fmt.rdflib_format)
    content = payload.encode("utf-8") if isinstance(payload, str) else payload
    return Response(
        content=content,
        media_type=fmt.content_type,
        headers={"Vary": "Accept"},
    )


def create_app(
    settings: Settings | None = None,
    backend: SparqlBackend | None = None,
) -> FastAPI:
    cfg = settings or Settings()
    base_uri = cfg.normalized_base_uri
    mount_prefix = urlparse(base_uri).path.rstrip("/")
    sparql_backend: SparqlBackend = backend or FusekiClient(
        query_url=cfg.fuseki_query_url,
        base_uri=base_uri,
    )

    app = FastAPI(
        title="Memorias SPARQL & Linked Open Data",
        version="0.1.0",
        docs_url=f"{mount_prefix}/docs",
        openapi_url=f"{mount_prefix}/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
    )

    router = APIRouter(prefix=mount_prefix)

    @router.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "base_uri": base_uri}

    @router.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        html = render_index_html(
            base_uri=base_uri,
            mount_prefix=mount_prefix,
            portal_base_url=cfg.normalized_portal_base_url,
        )
        return HTMLResponse(content=html)

    async def _run_sparql(query: str, accept: str | None) -> Response:
        try:
            validated = validate_read_only_sparql(query)
        except SparqlValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

        try:
            result = await sparql_backend.execute_query(validated, accept=accept)
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=504,
                detail="SPARQL query timed out.",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail="SPARQL triplestore backend unavailable.",
            ) from exc

        return Response(
            content=result.content,
            status_code=result.status_code,
            media_type=result.content_type,
            headers={"Vary": "Accept"},
        )

    @router.get("/sparql")
    async def sparql_get(
        request: Request,
        query: str | None = Query(default=None),
    ) -> Response:
        if query is None:
            raise HTTPException(
                status_code=400,
                detail="Missing 'query' parameter. Provide a SPARQL 1.1 query.",
            )
        return await _run_sparql(query, request.headers.get("accept"))

    @router.post("/sparql")
    async def sparql_post(request: Request) -> Response:
        content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
        raw_body = (await request.body()).decode("utf-8", errors="replace")

        if content_type == "application/sparql-query":
            query = raw_body
        elif content_type == "application/x-www-form-urlencoded":
            parsed = parse_qs(raw_body)
            values = parsed.get("query")
            query = values[0] if values else ""
        else:
            # Also accept query parameter in URL if body was empty
            query = request.query_params.get("query", "")
            if not query:
                raise HTTPException(
                    status_code=415,
                    detail=(
                        "Unsupported Content-Type. Use 'application/sparql-query' "
                        "or 'application/x-www-form-urlencoded'."
                    ),
                )

        return await _run_sparql(query, request.headers.get("accept"))

    def _validate_resource_type(resource_type: str) -> None:
        if resource_type not in ALLOWED_RESOURCE_TYPES:
            raise HTTPException(status_code=404, detail=f"Unknown resource type '{resource_type}'.")

    @router.get("/resource/{resource_type}/{resource_id:path}")
    async def dereference_resource(
        resource_type: str,
        resource_id: str,
        request: Request,
        format: str | None = Query(default=None),
    ) -> RedirectResponse:
        _validate_resource_type(resource_type)
        chosen = negotiate_format(
            request.headers.get("accept"),
            format_param=format,
            allow_html=True,
            default_format=TURTLE_FORMAT,
        )
        if chosen is None:
            raise HTTPException(
                status_code=406,
                detail=(
                    "Not Acceptable. Supported: text/html, text/turtle, "
                    "application/ld+json, application/rdf+xml, application/n-triples."
                ),
            )

        if chosen.is_html:
            location = f"{mount_prefix}/page/{resource_type}/{resource_id}"
        else:
            location = f"{mount_prefix}/data/{resource_type}/{resource_id}"
            if format:
                location = f"{location}?format={chosen.key}"

        return RedirectResponse(
            url=location,
            status_code=303,
            headers={"Vary": "Accept"},
        )

    @router.get("/data/{resource_type}/{resource_id:path}")
    async def resource_data(
        resource_type: str,
        resource_id: str,
        request: Request,
        format: str | None = Query(default=None),
    ) -> Response:
        _validate_resource_type(resource_type)
        chosen = negotiate_format(
            request.headers.get("accept"),
            format_param=format,
            allow_html=False,
            default_format=TURTLE_FORMAT,
        )
        if chosen is None:
            raise HTTPException(
                status_code=406,
                detail=(
                    "Not Acceptable. Supported RDF formats: text/turtle, "
                    "application/ld+json, application/rdf+xml, application/n-triples."
                ),
            )

        resource_uri = f"{base_uri}resource/{resource_type}/{resource_id}"
        graph = await sparql_backend.fetch_resource_graph(resource_uri)
        if len(graph) == 0:
            raise HTTPException(status_code=404, detail="Resource not found.")

        return _serialize_graph_response(graph, chosen)

    @router.get("/page/{resource_type}/{resource_id:path}", response_class=HTMLResponse)
    async def resource_page(
        resource_type: str,
        resource_id: str,
    ) -> HTMLResponse:
        _validate_resource_type(resource_type)
        resource_uri = f"{base_uri}resource/{resource_type}/{resource_id}"
        graph = await sparql_backend.fetch_resource_graph(resource_uri)
        if len(graph) == 0:
            raise HTTPException(status_code=404, detail="Resource not found.")

        html = render_resource_html(
            graph,
            resource_uri,
            base_uri=base_uri,
            mount_prefix=mount_prefix,
            data_path=f"{mount_prefix}/data/{resource_type}/{resource_id}",
        )
        return HTMLResponse(content=html, headers={"Vary": "Accept"})

    @router.get("/ontology")
    async def ontology_endpoint(
        request: Request,
        format: str | None = Query(default=None),
    ) -> Response:
        chosen = negotiate_format(
            request.headers.get("accept"),
            format_param=format,
            allow_html=True,
            default_format=TURTLE_FORMAT,
        )
        if chosen is None:
            raise HTTPException(status_code=406, detail="Not Acceptable.")

        ont_path = cfg.ontology_dir / "memorias.ttl"
        if not ont_path.exists():
            raise HTTPException(status_code=404, detail="Ontology file not found.")

        g = bind_standard_prefixes(Graph(), base_uri)
        g.parse(ont_path, format="turtle")

        if chosen.is_html:
            html = render_graph_summary_html(
                g,
                title="Vocabulario Memorias LIFIA (mem:)",
                canonical_uri=f"{base_uri}ontology",
                download_path=f"{mount_prefix}/ontology",
                mount_prefix=mount_prefix,
            )
            return HTMLResponse(content=html, headers={"Vary": "Accept"})

        return _serialize_graph_response(g, chosen)

    @router.get("/void")
    async def void_endpoint(
        request: Request,
        format: str | None = Query(default=None),
    ) -> Response:
        chosen = negotiate_format(
            request.headers.get("accept"),
            format_param=format,
            allow_html=True,
            default_format=TURTLE_FORMAT,
        )
        if chosen is None:
            raise HTTPException(status_code=406, detail="Not Acceptable.")

        graph = await sparql_backend.fetch_named_graph(cfg.void_graph_uri)
        if len(graph) == 0:
            raise HTTPException(status_code=404, detail="VoID dataset metadata not loaded yet.")

        if chosen.is_html:
            html = render_graph_summary_html(
                graph,
                title="Descriptor VoID — Memorias LIFIA",
                canonical_uri=f"{base_uri}void",
                download_path=f"{mount_prefix}/void",
                mount_prefix=mount_prefix,
            )
            return HTMLResponse(content=html, headers={"Vary": "Accept"})

        return _serialize_graph_response(graph, chosen)

    app.include_router(router)
    return app


app = create_app()
