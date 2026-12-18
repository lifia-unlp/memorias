"""HTTP Accept header parsing and RDF/HTML content negotiation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MediaFormat:
    key: str
    rdflib_format: str | None  # None for HTML
    content_type: str
    is_html: bool = False


HTML_FORMAT = MediaFormat(
    key="html",
    rdflib_format=None,
    content_type="text/html; charset=utf-8",
    is_html=True,
)
TURTLE_FORMAT = MediaFormat(
    key="ttl",
    rdflib_format="turtle",
    content_type="text/turtle; charset=utf-8",
)
JSONLD_FORMAT = MediaFormat(
    key="jsonld",
    rdflib_format="json-ld",
    content_type="application/ld+json; charset=utf-8",
)
RDFXML_FORMAT = MediaFormat(
    key="rdfxml",
    rdflib_format="xml",
    content_type="application/rdf+xml; charset=utf-8",
)
NTRIPLES_FORMAT = MediaFormat(
    key="nt",
    rdflib_format="nt",
    content_type="application/n-triples; charset=utf-8",
)

RDF_FORMATS: tuple[MediaFormat, ...] = (
    TURTLE_FORMAT,
    JSONLD_FORMAT,
    RDFXML_FORMAT,
    NTRIPLES_FORMAT,
)

ALL_FORMATS: tuple[MediaFormat, ...] = (HTML_FORMAT, *RDF_FORMATS)

_FORMAT_BY_QUERY_PARAM: dict[str, MediaFormat] = {
    "html": HTML_FORMAT,
    "ttl": TURTLE_FORMAT,
    "turtle": TURTLE_FORMAT,
    "jsonld": JSONLD_FORMAT,
    "json-ld": JSONLD_FORMAT,
    "rdf": RDFXML_FORMAT,
    "rdfxml": RDFXML_FORMAT,
    "xml": RDFXML_FORMAT,
    "nt": NTRIPLES_FORMAT,
    "ntriples": NTRIPLES_FORMAT,
}

_MIME_TO_FORMAT: dict[str, MediaFormat] = {
    "text/html": HTML_FORMAT,
    "application/xhtml+xml": HTML_FORMAT,
    "text/turtle": TURTLE_FORMAT,
    "application/x-turtle": TURTLE_FORMAT,
    "application/ld+json": JSONLD_FORMAT,
    "application/rdf+xml": RDFXML_FORMAT,
    "application/n-triples": NTRIPLES_FORMAT,
    "text/plain": NTRIPLES_FORMAT,
}


def _parse_accept_header(accept_header: str) -> list[tuple[str, float, int]]:
    """Return list of (media_range, q_value, specificity) sorted by preference."""
    parsed: list[tuple[str, float, int]] = []
    for raw_item in accept_header.split(","):
        item = raw_item.strip()
        if not item:
            continue
        parts = [p.strip() for p in item.split(";")]
        media_range = parts[0].lower()
        q = 1.0
        for param in parts[1:]:
            if param.lower().startswith("q="):
                try:
                    q = float(param[2:])
                except ValueError:
                    q = 0.0
        if q <= 0.0:
            continue
        if media_range == "*/*":
            specificity = 0
        elif media_range.endswith("/*"):
            specificity = 1
        else:
            specificity = 2
        parsed.append((media_range, q, specificity))
    parsed.sort(key=lambda entry: (entry[1], entry[2]), reverse=True)
    return parsed


def negotiate_format(
    accept_header: str | None,
    format_param: str | None = None,
    *,
    allow_html: bool = True,
    default_format: MediaFormat = TURTLE_FORMAT,
) -> MediaFormat | None:
    """Select the best matching MediaFormat or return None (406 Not Acceptable)."""
    if format_param:
        chosen = _FORMAT_BY_QUERY_PARAM.get(format_param.strip().lower())
        if chosen is None or (chosen.is_html and not allow_html):
            return None
        return chosen

    if not accept_header or not accept_header.strip():
        return default_format

    allowed = ALL_FORMATS if allow_html else RDF_FORMATS
    allowed_set = set(allowed)

    for media_range, _q, _spec in _parse_accept_header(accept_header):
        if media_range == "*/*":
            return default_format
        if media_range in _MIME_TO_FORMAT:
            candidate = _MIME_TO_FORMAT[media_range]
            if candidate in allowed_set:
                return candidate
        if media_range.endswith("/*"):
            prefix = media_range[:-1]
            for mime, candidate in _MIME_TO_FORMAT.items():
                if mime.startswith(prefix) and candidate in allowed_set:
                    return candidate

    return None
