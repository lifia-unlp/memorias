"""Read-only PostgreSQL extractor for public Memorias tables.

Explicitly selects only public columns (never personalEmail, institutionalEmail,
phone, notes, featured, followUpItemId, or internal tables).
"""

import hashlib
import json
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import psycopg
from psycopg.rows import dict_row

from memorias_sparql.etl.models import (
    ExtractedDataset,
    MemberRecord,
    ProjectRecord,
    PublicationRecord,
    ScholarshipRecord,
    ThesisRecord,
)

# Explicit SQL queries — strictly public columns only
_SQL_MEMBERS = """
SELECT
    id,
    "firstName",
    "lastName",
    slug,
    "startDate",
    "endDate",
    "highestDegree",
    "coursesAtUNLP",
    "positionAtLab",
    "positionAtUnlp",
    category,
    "sicadiCategory",
    "positionAtCIC",
    "positionAtCONICET",
    "webPage",
    orcid,
    "dblpProfile",
    "googleResearchProfile",
    "researchGateProfile",
    "shortCvInSpanish",
    "shortCvInEnglish",
    "interestsInSpanish",
    "interestsInEnglish",
    affiliations,
    "avatarUrl",
    tags,
    "updatedAt"
FROM "Member"
ORDER BY id
"""

_SQL_PUBLICATIONS = """
SELECT
    id,
    slug,
    type,
    title,
    authors,
    year,
    ranking,
    "selfArchivingUrl",
    "bibtexData",
    tags,
    "updatedAt"
FROM "Publication"
ORDER BY id
"""

_SQL_PROJECTS = """
SELECT
    id,
    title,
    code,
    slug,
    "startDate",
    "endDate",
    director,
    "coDirector",
    "responsibleGroup",
    "fundingAgency",
    amount,
    summary,
    website,
    tags,
    "updatedAt"
FROM "Project"
ORDER BY id
"""

_SQL_THESES = """
SELECT
    id,
    title,
    slug,
    career,
    level,
    student,
    director,
    "coDirector",
    "otherAdvisors",
    "startDate",
    "endDate",
    summary,
    "reportUrl",
    progress,
    keywords,
    website,
    tags,
    "updatedAt"
FROM "Thesis"
ORDER BY id
"""

_SQL_SCHOLARSHIPS = """
SELECT
    id,
    title,
    slug,
    type,
    student,
    director,
    "coDirector",
    "fundingAgency",
    "startDate",
    "endDate",
    summary,
    tags,
    "updatedAt"
FROM "Scholarship"
ORDER BY id
"""


def _parse_bibtex_data(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _fetch_relation_map(
    cur: psycopg.Cursor[dict[str, Any]],
    table: str,
    key_col: str,
    val_col: str,
) -> dict[str, list[str]]:
    """Fetch a Prisma implicit M:N join table into a {key_id: [val_id, ...]} mapping."""
    query = (
        f'SELECT "{key_col}" AS k, "{val_col}" AS v '
        f'FROM "{table}" ORDER BY "{key_col}", "{val_col}"'
    )
    cur.execute(query)
    mapping: dict[str, list[str]] = defaultdict(list)
    for row in cur.fetchall():
        mapping[row["k"]].append(row["v"])
    return mapping


def normalize_database_url(database_url: str) -> str:
    """Strip Prisma-specific query parameters (e.g. ?schema=public) rejected by psycopg/libpq."""
    parts = urlsplit(database_url)
    if not parts.query:
        return database_url
    filtered = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "schema"]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(filtered), parts.fragment))


_SQL_FINGERPRINT = """
SELECT 'Member' AS tbl, COUNT(id) AS cnt, MAX("updatedAt")::text AS max_upd FROM "Member"
UNION ALL
SELECT 'Publication', COUNT(id), MAX("updatedAt")::text FROM "Publication"
UNION ALL
SELECT 'Project', COUNT(id), MAX("updatedAt")::text FROM "Project"
UNION ALL
SELECT 'Thesis', COUNT(id), MAX("updatedAt")::text FROM "Thesis"
UNION ALL
SELECT 'Scholarship', COUNT(id), MAX("updatedAt")::text FROM "Scholarship"
UNION ALL
SELECT '_PublicationMembers', COUNT("A"), NULL FROM "_PublicationMembers"
UNION ALL
SELECT '_ProjectPublications', COUNT("A"), NULL FROM "_ProjectPublications"
UNION ALL
SELECT '_ThesisPublications', COUNT("A"), NULL FROM "_ThesisPublications"
UNION ALL
SELECT '_ProjectMembers', COUNT("A"), NULL FROM "_ProjectMembers"
UNION ALL
SELECT '_ThesisMembers', COUNT("A"), NULL FROM "_ThesisMembers"
UNION ALL
SELECT '_ProjectTheses', COUNT("A"), NULL FROM "_ProjectTheses"
UNION ALL
SELECT '_ScholarshipMembers', COUNT("A"), NULL FROM "_ScholarshipMembers"
UNION ALL
SELECT '_ProjectScholarships', COUNT("A"), NULL FROM "_ProjectScholarships"
UNION ALL
SELECT '_ThesisScholarships', COUNT("A"), NULL FROM "_ThesisScholarships"
ORDER BY tbl
"""


def compute_db_fingerprint(database_url: str) -> str:
    """Compute a lightweight SHA-256 fingerprint of public table counts and MAX(updatedAt)."""
    clean_url = normalize_database_url(database_url)
    with psycopg.connect(clean_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(_SQL_FINGERPRINT)
            rows = [
                {"tbl": r["tbl"], "cnt": int(r["cnt"]), "max_upd": r["max_upd"]}
                for r in cur.fetchall()
            ]
    payload = json.dumps(rows, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def extract_from_postgres(database_url: str) -> ExtractedDataset:
    """Connect to PostgreSQL in read-only mode and extract all public entities."""
    clean_url = normalize_database_url(database_url)
    with psycopg.connect(clean_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")

            # Prisma implicit M:N join tables (columns ordered alphabetically by model name)
            pub_members = _fetch_relation_map(cur, "_PublicationMembers", "B", "A")
            pub_projects = _fetch_relation_map(cur, "_ProjectPublications", "B", "A")
            pub_theses = _fetch_relation_map(cur, "_ThesisPublications", "A", "B")

            proj_members = _fetch_relation_map(cur, "_ProjectMembers", "B", "A")

            thesis_members = _fetch_relation_map(cur, "_ThesisMembers", "B", "A")
            thesis_projects = _fetch_relation_map(cur, "_ProjectTheses", "B", "A")

            schol_members = _fetch_relation_map(cur, "_ScholarshipMembers", "B", "A")
            schol_projects = _fetch_relation_map(cur, "_ProjectScholarships", "B", "A")
            schol_theses = _fetch_relation_map(cur, "_ThesisScholarships", "A", "B")

            cur.execute(_SQL_MEMBERS)
            members = [
                MemberRecord(
                    id=r["id"],
                    first_name=r["firstName"],
                    last_name=r["lastName"],
                    slug=r["slug"],
                    start_date=r["startDate"],
                    end_date=r["endDate"],
                    highest_degree=r["highestDegree"],
                    courses_at_unlp=r["coursesAtUNLP"],
                    position_at_lab=r["positionAtLab"],
                    position_at_unlp=r["positionAtUnlp"],
                    category=r["category"],
                    sicadi_category=r["sicadiCategory"],
                    position_at_cic=r["positionAtCIC"],
                    position_at_conicet=r["positionAtCONICET"],
                    web_page=r["webPage"],
                    orcid=r["orcid"],
                    dblp_profile=r["dblpProfile"],
                    google_research_profile=r["googleResearchProfile"],
                    research_gate_profile=r["researchGateProfile"],
                    short_cv_es=r["shortCvInSpanish"],
                    short_cv_en=r["shortCvInEnglish"],
                    interests_es=r["interestsInSpanish"],
                    interests_en=r["interestsInEnglish"],
                    affiliations=r["affiliations"],
                    avatar_url=r["avatarUrl"],
                    tags=list(r["tags"] or []),
                    updated_at=r["updatedAt"],
                )
                for r in cur.fetchall()
            ]

            cur.execute(_SQL_PUBLICATIONS)
            publications = [
                PublicationRecord(
                    id=r["id"],
                    slug=r["slug"],
                    type=r["type"],
                    title=r["title"],
                    authors=r["authors"],
                    year=r["year"],
                    ranking=r["ranking"],
                    self_archiving_url=r["selfArchivingUrl"],
                    bibtex_data=_parse_bibtex_data(r["bibtexData"]),
                    tags=list(r["tags"] or []),
                    updated_at=r["updatedAt"],
                    member_ids=pub_members.get(r["id"], []),
                    project_ids=pub_projects.get(r["id"], []),
                    thesis_ids=pub_theses.get(r["id"], []),
                )
                for r in cur.fetchall()
            ]

            cur.execute(_SQL_PROJECTS)
            projects = [
                ProjectRecord(
                    id=r["id"],
                    title=r["title"],
                    code=r["code"],
                    slug=r["slug"],
                    start_date=r["startDate"],
                    end_date=r["endDate"],
                    director=r["director"],
                    co_director=r["coDirector"],
                    responsible_group=r["responsibleGroup"],
                    funding_agency=r["fundingAgency"],
                    amount=r["amount"],
                    summary=r["summary"],
                    website=r["website"],
                    tags=list(r["tags"] or []),
                    updated_at=r["updatedAt"],
                    member_ids=proj_members.get(r["id"], []),
                )
                for r in cur.fetchall()
            ]

            cur.execute(_SQL_THESES)
            theses = [
                ThesisRecord(
                    id=r["id"],
                    title=r["title"],
                    slug=r["slug"],
                    career=r["career"],
                    level=r["level"],
                    student=r["student"],
                    director=r["director"],
                    co_director=r["coDirector"],
                    other_advisors=r["otherAdvisors"],
                    start_date=r["startDate"],
                    end_date=r["endDate"],
                    summary=r["summary"],
                    report_url=r["reportUrl"],
                    progress=r["progress"],
                    keywords=r["keywords"],
                    website=r["website"],
                    tags=list(r["tags"] or []),
                    updated_at=r["updatedAt"],
                    member_ids=thesis_members.get(r["id"], []),
                    project_ids=thesis_projects.get(r["id"], []),
                )
                for r in cur.fetchall()
            ]

            cur.execute(_SQL_SCHOLARSHIPS)
            scholarships = [
                ScholarshipRecord(
                    id=r["id"],
                    title=r["title"],
                    slug=r["slug"],
                    type=r["type"],
                    student=r["student"],
                    director=r["director"],
                    co_director=r["coDirector"],
                    funding_agency=r["fundingAgency"],
                    start_date=r["startDate"],
                    end_date=r["endDate"],
                    summary=r["summary"],
                    tags=list(r["tags"] or []),
                    updated_at=r["updatedAt"],
                    member_ids=schol_members.get(r["id"], []),
                    project_ids=schol_projects.get(r["id"], []),
                    thesis_ids=schol_theses.get(r["id"], []),
                )
                for r in cur.fetchall()
            ]

    return ExtractedDataset(
        members=members,
        publications=publications,
        projects=projects,
        theses=theses,
        scholarships=scholarships,
    )
