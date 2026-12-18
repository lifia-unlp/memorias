"""Read-only SPARQL 1.1 query validator (blocks SPARQL Update operations)."""

import re

MAX_QUERY_LENGTH = 16_384

_STRING_OR_COMMENT_RE = re.compile(
    r'"""[\s\S]*?"""'
    r"|'''[\s\S]*?'''"
    r'|"(?:\\.|[^"\\])*"'
    r"|'(?:\\.|[^'\\])*'"
    r"|#[^\n]*",
)

_FORBIDDEN_UPDATE_RE = re.compile(
    r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|COPY|MOVE|ADD)\b",
    re.IGNORECASE,
)

_ALLOWED_QUERY_FORM_RE = re.compile(
    r"\b(SELECT|CONSTRUCT|ASK|DESCRIBE)\b",
    re.IGNORECASE,
)


class SparqlValidationError(ValueError):
    """Raised when a SPARQL query is malformed or attempts a write operation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_read_only_sparql(query: str) -> str:
    """Validate that a SPARQL query is non-empty, bounded, and strictly read-only."""
    cleaned = query.strip()
    if not cleaned:
        raise SparqlValidationError("Missing or empty SPARQL query.", status_code=400)
    if len(cleaned) > MAX_QUERY_LENGTH:
        raise SparqlValidationError(
            f"SPARQL query exceeds maximum length ({MAX_QUERY_LENGTH} characters).",
            status_code=400,
        )

    stripped = _STRING_OR_COMMENT_RE.sub(" ", cleaned)

    if match := _FORBIDDEN_UPDATE_RE.search(stripped):
        raise SparqlValidationError(
            f"Write operation '{match.group(1).upper()}' is not allowed on this "
            "read-only endpoint.",
            status_code=403,
        )

    if not _ALLOWED_QUERY_FORM_RE.search(stripped):
        raise SparqlValidationError(
            "Query must be a valid read-only SPARQL query (SELECT, CONSTRUCT, ASK, or DESCRIBE).",
            status_code=400,
        )

    return cleaned
