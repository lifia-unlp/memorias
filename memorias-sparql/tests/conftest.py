"""Shared test fixtures for memorias-sparql tests."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from memorias_sparql.etl.models import (
    ExtractedDataset,
    MemberRecord,
    ProjectRecord,
    PublicationRecord,
    ScholarshipRecord,
    ThesisRecord,
)

ONTOLOGY_DIR = Path(__file__).resolve().parents[1] / "ontology"


@pytest.fixture
def sample_dataset() -> ExtractedDataset:
    updated = datetime(2026, 6, 15, 14, 30, 0, tzinfo=UTC)

    member_id = "11111111-1111-4111-8111-111111111111"
    pub_id = "22222222-2222-4222-8222-222222222222"
    proj_id = "33333333-3333-4333-8333-333333333333"
    thesis_id = "44444444-4444-4444-8444-444444444444"
    schol_id = "55555555-5555-4555-8555-555555555555"

    return ExtractedDataset(
        members=[
            MemberRecord(
                id=member_id,
                first_name="Ana",
                last_name="García",
                slug="ana-garcia",
                start_date=date(2018, 3, 1),
                end_date=None,
                highest_degree="Doctora en Ciencias Informáticas",
                courses_at_unlp="Web Semántica",
                position_at_lab="Investigadora Principal",
                position_at_unlp="Profesora Titular",
                category="I",
                sicadi_category="I",
                position_at_cic="Investigadora Independiente",
                position_at_conicet=None,
                web_page="https://lifia.info.unlp.edu.ar/~ana",
                orcid="https://orcid.org/0000-0002-1825-0097",
                dblp_profile="https://dblp.org/pid/12/3456",
                google_research_profile="https://scholar.google.com/citations?user=abc",
                research_gate_profile="not-a-valid-url",
                short_cv_es="Investigadora en Web Semántica e Ingeniería Web.",
                short_cv_en="Researcher in Semantic Web and Web Engineering.",
                interests_es="Linked Data, Ontologías",
                interests_en="Linked Data, Ontologies",
                affiliations="LIFIA, Facultad de Informática, UNLP",
                avatar_url="/uploads/ana.jpg",
                tags=["Semantic Web", "Linked Data"],
                updated_at=updated,
            )
        ],
        publications=[
            PublicationRecord(
                id=pub_id,
                slug="linked-data-lifia-2025",
                type="article",
                title="Publishing Research Lab Activity as Linked Open Data",
                authors="Ana García and External Coauthor",
                year=2025,
                ranking="Q1",
                self_archiving_url="https://sedici.unlp.edu.ar/handle/10915/12345",
                bibtex_data={
                    "doi": "https://doi.org/10.1000/xyz123.",
                    "url": "https://example.org/paper",
                    "journal": "Journal of Web Semantics",
                    "volume": "82",
                    "number": "3",
                    "pages": "101-118",
                    "publisher": "Elsevier",
                    "abstract": "We present a VIVO-ISF based Linked Data pipeline.",
                    "isbn": "978-3-16-148410-0",
                    "issn": "1570-8268",
                    "edition": "1st",
                    "chapter": "4",
                    "editor": "Jane Editor",
                    "series": "LNCS",
                },
                tags=["Semantic Web", "VIVO"],
                updated_at=updated,
                member_ids=[member_id],
                project_ids=[proj_id],
                thesis_ids=[thesis_id],
            )
        ],
        projects=[
            ProjectRecord(
                id=proj_id,
                title="Plataformas de Conocimiento Abierto",
                slug="plataformas-conocimiento-abierto",
                code="PICT-2024-0042",
                start_date=date(2024, 1, 1),
                end_date=date(2027, 12, 31),
                director="Ana García",
                co_director="Carlos Externo",
                responsible_group="Grupo Web Semántica",
                funding_agency="ANPCyT / Agencia I+D+i",
                amount="ARS 15.000.000",
                summary="Desarrollo de grafos de conocimiento abiertos.",
                website="https://lifia.info.unlp.edu.ar/proyectos/conocimiento",
                tags=["Linked Data"],
                updated_at=updated,
                member_ids=[member_id],
            )
        ],
        theses=[
            ThesisRecord(
                id=thesis_id,
                title="Razonamiento RDFS sobre Repositorios Institucionales",
                slug="razonamiento-rdfs-repositorios",
                career="Doctorado en Ciencias Informáticas",
                level="Doctorado",
                student="Lucas Tesista",
                director="Ana García",
                co_director="María Codirectora",
                other_advisors="Dr. Asesor Externo",
                start_date=date(2023, 4, 1),
                end_date=date(2026, 3, 31),
                summary="Estudio de inferencia RDFS en Apache Jena Fuseki.",
                report_url="https://sedici.unlp.edu.ar/handle/10915/99999",
                progress=80,
                keywords="RDFS, Fuseki; SPARQL",
                website="https://example.org/thesis",
                tags=["Semantic Web"],
                updated_at=updated,
                member_ids=[member_id],
                project_ids=[proj_id],
            )
        ],
        scholarships=[
            ScholarshipRecord(
                id=schol_id,
                title="Beca Doctoral en Web Semántica",
                slug="beca-doctoral-web-semantica",
                type="Doctoral",
                student="Lucas Tesista",
                director="Ana García",
                co_director="María Codirectora",
                funding_agency="CONICET",
                start_date=date(2023, 4, 1),
                end_date=date(2028, 3, 31),
                summary="Beca interna doctoral.",
                tags=["Semantic Web"],
                updated_at=updated,
                member_ids=[member_id],
                project_ids=[proj_id],
                thesis_ids=[thesis_id],
            )
        ],
    )
