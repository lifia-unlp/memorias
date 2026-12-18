"""Typed records representing the public subset extracted from PostgreSQL."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class MemberRecord:
    id: str
    first_name: str
    last_name: str
    slug: str
    start_date: date | None = None
    end_date: date | None = None
    highest_degree: str | None = None
    courses_at_unlp: str | None = None
    position_at_lab: str | None = None
    position_at_unlp: str | None = None
    category: str | None = None
    sicadi_category: str | None = None
    position_at_cic: str | None = None
    position_at_conicet: str | None = None
    web_page: str | None = None
    orcid: str | None = None
    dblp_profile: str | None = None
    google_research_profile: str | None = None
    research_gate_profile: str | None = None
    short_cv_es: str | None = None
    short_cv_en: str | None = None
    interests_es: str | None = None
    interests_en: str | None = None
    affiliations: str | None = None
    avatar_url: str | None = None
    tags: list[str] = field(default_factory=list)
    updated_at: datetime | None = None


@dataclass(frozen=True)
class PublicationRecord:
    id: str
    slug: str
    type: str
    title: str
    authors: str
    year: int
    ranking: str | None = None
    self_archiving_url: str | None = None
    bibtex_data: dict[str, Any] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    updated_at: datetime | None = None
    member_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)
    thesis_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProjectRecord:
    id: str
    title: str
    slug: str
    code: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    director: str | None = None
    co_director: str | None = None
    responsible_group: str | None = None
    funding_agency: str | None = None
    amount: str | None = None
    summary: str | None = None
    website: str | None = None
    tags: list[str] = field(default_factory=list)
    updated_at: datetime | None = None
    member_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ThesisRecord:
    id: str
    title: str
    slug: str
    career: str | None = None
    level: str | None = None
    student: str | None = None
    director: str | None = None
    co_director: str | None = None
    other_advisors: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    summary: str | None = None
    report_url: str | None = None
    progress: int | None = None
    keywords: str | None = None
    website: str | None = None
    tags: list[str] = field(default_factory=list)
    updated_at: datetime | None = None
    member_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ScholarshipRecord:
    id: str
    title: str
    slug: str
    type: str | None = None
    student: str | None = None
    director: str | None = None
    co_director: str | None = None
    funding_agency: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    summary: str | None = None
    tags: list[str] = field(default_factory=list)
    updated_at: datetime | None = None
    member_ids: list[str] = field(default_factory=list)
    project_ids: list[str] = field(default_factory=list)
    thesis_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExtractedDataset:
    members: list[MemberRecord] = field(default_factory=list)
    publications: list[PublicationRecord] = field(default_factory=list)
    projects: list[ProjectRecord] = field(default_factory=list)
    theses: list[ThesisRecord] = field(default_factory=list)
    scholarships: list[ScholarshipRecord] = field(default_factory=list)
