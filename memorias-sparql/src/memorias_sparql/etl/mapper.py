"""RDF mapper transforming ExtractedDataset into a VIVO-ISF / FOAF / BIBO graph."""

import re
import unicodedata
from datetime import UTC, date, datetime
from urllib.parse import quote, urlparse

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, FOAF, OWL, RDF, RDFS, SKOS, XSD

from memorias_sparql.etl.models import (
    ExtractedDataset,
    MemberRecord,
    ProjectRecord,
    PublicationRecord,
    ScholarshipRecord,
    ThesisRecord,
)

VIVO = Namespace("http://vivoweb.org/ontology/core#")
BIBO = Namespace("http://purl.org/ontology/bibo/")

_ORCID_RE = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", re.IGNORECASE)
_DOI_RE = re.compile(r"(10\.\d{4,9}/\S+)", re.IGNORECASE)

_BIBTEX_TYPE_MAP: dict[str, URIRef] = {
    "article": BIBO.AcademicArticle,
    "inproceedings": BIBO.ConferencePaper,
    "conference": BIBO.ConferencePaper,
    "proceedings": BIBO.Proceedings,
    "book": BIBO.Book,
    "inbook": BIBO.BookSection,
    "incollection": BIBO.BookSection,
    "phdthesis": BIBO.Thesis,
    "mastersthesis": BIBO.Thesis,
    "techreport": BIBO.Report,
}

# Patterns matching canonical funding/research organizations in external-orgs.ttl
_CANONICAL_ORG_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bconicet\b", re.IGNORECASE), "conicet"),
    (re.compile(r"\b(cic|cicpba|cic-pba)\b", re.IGNORECASE), "cic"),
    (re.compile(r"\b(unlp|universidad nacional de la plata)\b", re.IGNORECASE), "unlp"),
    (
        re.compile(
            r"\b(anpcyt|agencia\s*i\+d\+i|agencia nacional de promoci[oó]n|foncyt|pict)\b",
            re.IGNORECASE,
        ),
        "agencia-idi",
    ),
    (re.compile(r"\blifia\b", re.IGNORECASE), "lifia"),
]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.strip().lower())
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    return slug or "unnamed"


def _valid_http_uri(raw: str | None, portal_base_url: str | None = None) -> URIRef | None:
    cleaned = _clean_text(raw)
    if not cleaned:
        return None
    if cleaned.startswith("/") and portal_base_url:
        cleaned = f"{portal_base_url.rstrip('/')}{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return URIRef(cleaned)
    return None


def _normalize_orcid(raw: str | None) -> str | None:
    cleaned = _clean_text(raw)
    if not cleaned:
        return None
    match = _ORCID_RE.search(cleaned)
    return match.group(1).upper() if match else None


def _normalize_doi(raw: str | None) -> str | None:
    cleaned = _clean_text(raw)
    if not cleaned:
        return None
    match = _DOI_RE.search(cleaned)
    if not match:
        return None
    # Strip trailing punctuation occasionally present in BibTeX
    return match.group(1).rstrip(".,;}")


def _to_xsd_datetime(dt: datetime | None) -> Literal | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return Literal(dt.isoformat(), datatype=XSD.dateTime)


class MemoriasRdfMapper:
    """Converts ExtractedDataset into an RDFLib Graph following docs/mapping.md."""

    def __init__(
        self,
        base_uri: str = "https://sw.lifia.ar/memorias/",
        portal_base_url: str = "https://memorias.lifia.ar",
    ) -> None:
        self.base_uri = base_uri.rstrip("/") + "/"
        self.portal_base_url = portal_base_url.rstrip("/")
        self.mem = Namespace(f"{self.base_uri}ontology#")
        self.res = Namespace(f"{self.base_uri}resource/")

    def _new_graph(self) -> Graph:
        g = Graph()
        g.bind("mem", self.mem)
        g.bind("res", self.res)
        g.bind("vivo", VIVO)
        g.bind("foaf", FOAF)
        g.bind("bibo", BIBO)
        g.bind("dcterms", DCTERMS)
        g.bind("skos", SKOS)
        g.bind("owl", OWL)
        g.bind("rdfs", RDFS)
        g.bind("xsd", XSD)
        return g

    def _member_uri(self, member_id: str) -> URIRef:
        return self.res[f"member/{member_id}"]

    def _publication_uri(self, pub_id: str) -> URIRef:
        return self.res[f"publication/{pub_id}"]

    def _project_uri(self, proj_id: str) -> URIRef:
        return self.res[f"project/{proj_id}"]

    def _thesis_uri(self, thesis_id: str) -> URIRef:
        return self.res[f"thesis/{thesis_id}"]

    def _scholarship_uri(self, schol_id: str) -> URIRef:
        return self.res[f"scholarship/{schol_id}"]

    def _org_uri(self, org_key: str) -> URIRef:
        return self.res[f"organization/{org_key}"]

    def _add_topic(self, g: Graph, subject: URIRef, predicate: URIRef, label: str) -> None:
        cleaned = _clean_text(label)
        if not cleaned:
            return
        topic_uri = self.res[f"topic/{_slugify(cleaned)}"]
        g.add((topic_uri, RDF.type, SKOS.Concept))
        g.add((topic_uri, SKOS.prefLabel, Literal(cleaned, datatype=XSD.string)))
        g.add((subject, predicate, topic_uri))

    def _add_interval(
        self,
        g: Graph,
        subject: URIRef,
        entity_type: str,
        entity_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> None:
        if start_date is None and end_date is None:
            return
        interval_uri = self.res[f"interval/{entity_type}-{entity_id}"]
        g.add((interval_uri, RDF.type, VIVO.DateTimeInterval))
        if start_date is not None:
            g.add((interval_uri, VIVO.start, Literal(start_date.isoformat(), datatype=XSD.date)))
        if end_date is not None:
            g.add((interval_uri, VIVO.end, Literal(end_date.isoformat(), datatype=XSD.date)))
        g.add((subject, VIVO.dateTimeInterval, interval_uri))

    def _resolve_funding_org(self, g: Graph, agency_name: str) -> URIRef | None:
        cleaned = _clean_text(agency_name)
        if not cleaned:
            return None
        for pattern, org_key in _CANONICAL_ORG_PATTERNS:
            if pattern.search(cleaned):
                return self._org_uri(org_key)
        ext_uri = self._org_uri(f"ext-{_slugify(cleaned)}")
        g.add((ext_uri, RDF.type, VIVO.FundingOrganization))
        g.add((ext_uri, RDF.type, FOAF.Organization))
        g.add((ext_uri, FOAF.name, Literal(cleaned, datatype=XSD.string)))
        g.add((ext_uri, RDFS.label, Literal(cleaned, datatype=XSD.string)))
        return ext_uri

    def _add_position(
        self,
        g: Graph,
        member_uri: URIRef,
        member_id: str,
        org_key: str,
        position_label: str | None,
    ) -> None:
        cleaned = _clean_text(position_label)
        if not cleaned:
            return
        pos_uri = self.res[f"position/{member_id}-{org_key}"]
        org_uri = self._org_uri(org_key)
        g.add((pos_uri, RDF.type, VIVO.Position))
        g.add((pos_uri, RDFS.label, Literal(cleaned, datatype=XSD.string)))
        g.add((pos_uri, VIVO.relates, member_uri))
        g.add((pos_uri, VIVO.relates, org_uri))
        g.add((member_uri, VIVO.relatedBy, pos_uri))

    def _map_member(self, g: Graph, m: MemberRecord) -> None:
        uri = self._member_uri(m.id)
        full_name = f"{m.first_name.strip()} {m.last_name.strip()}".strip()

        g.add((uri, RDF.type, self.mem.ResearchMember))
        g.add((uri, RDF.type, FOAF.Person))
        g.add((uri, FOAF.givenName, Literal(m.first_name.strip(), datatype=XSD.string)))
        g.add((uri, FOAF.familyName, Literal(m.last_name.strip(), datatype=XSD.string)))
        g.add((uri, FOAF.name, Literal(full_name, datatype=XSD.string)))
        g.add((uri, RDFS.label, Literal(full_name, datatype=XSD.string)))
        g.add(
            (
                uri,
                FOAF.isPrimaryTopicOf,
                URIRef(f"{self.portal_base_url}/members/{quote(m.slug)}"),
            )
        )

        self._add_interval(g, uri, "member", m.id, m.start_date, m.end_date)

        self._add_position(g, uri, m.id, "lifia", m.position_at_lab)
        self._add_position(g, uri, m.id, "unlp", m.position_at_unlp)
        self._add_position(g, uri, m.id, "cic", m.position_at_cic)
        self._add_position(g, uri, m.id, "conicet", m.position_at_conicet)

        for prop, val in (
            (self.mem.highestDegree, m.highest_degree),
            (self.mem.coursesAtUNLP, m.courses_at_unlp),
            (self.mem.incentivesCategory, m.category),
            (self.mem.sicadiCategory, m.sicadi_category),
            (self.mem.affiliationsText, m.affiliations),
        ):
            if cleaned := _clean_text(val):
                g.add((uri, prop, Literal(cleaned, datatype=XSD.string)))

        if homepage := _valid_http_uri(m.web_page):
            g.add((uri, FOAF.homepage, homepage))
        if avatar := _valid_http_uri(m.avatar_url, portal_base_url=self.portal_base_url):
            g.add((uri, FOAF.depiction, avatar))

        if orcid := _normalize_orcid(m.orcid):
            g.add((uri, VIVO.orcidId, Literal(orcid, datatype=XSD.string)))
            g.add((uri, OWL.sameAs, URIRef(f"https://orcid.org/{orcid}")))

        for profile in (m.dblp_profile, m.google_research_profile, m.research_gate_profile):
            if profile_uri := _valid_http_uri(profile):
                g.add((uri, RDFS.seeAlso, profile_uri))

        if cv_es := _clean_text(m.short_cv_es):
            g.add((uri, VIVO.overview, Literal(cv_es, lang="es")))
        if cv_en := _clean_text(m.short_cv_en):
            g.add((uri, VIVO.overview, Literal(cv_en, lang="en")))
        if int_es := _clean_text(m.interests_es):
            g.add((uri, VIVO.researchOverview, Literal(int_es, lang="es")))
        if int_en := _clean_text(m.interests_en):
            g.add((uri, VIVO.researchOverview, Literal(int_en, lang="en")))

        for tag in m.tags:
            self._add_topic(g, uri, VIVO.hasResearchArea, tag)

        if modified := _to_xsd_datetime(m.updated_at):
            g.add((uri, DCTERMS.modified, modified))

    def _map_publication(self, g: Graph, p: PublicationRecord) -> None:
        uri = self._publication_uri(p.id)
        bibo_class = _BIBTEX_TYPE_MAP.get(p.type.strip().lower(), BIBO.Document)

        g.add((uri, RDF.type, bibo_class))
        g.add((uri, DCTERMS.title, Literal(p.title.strip(), datatype=XSD.string)))
        g.add((uri, RDFS.label, Literal(p.title.strip(), datatype=XSD.string)))
        g.add((uri, DCTERMS.issued, Literal(str(p.year), datatype=XSD.gYear)))
        g.add((uri, self.mem.bibtexType, Literal(p.type.strip().lower(), datatype=XSD.string)))
        g.add(
            (
                uri,
                FOAF.isPrimaryTopicOf,
                URIRef(f"{self.portal_base_url}/publications/{quote(p.slug)}"),
            )
        )

        if authors := _clean_text(p.authors):
            g.add((uri, self.mem.authorListText, Literal(authors, datatype=XSD.string)))
        if ranking := _clean_text(p.ranking):
            g.add((uri, self.mem.ranking, Literal(ranking, datatype=XSD.string)))
        if archiving_uri := _valid_http_uri(p.self_archiving_url):
            g.add((uri, self.mem.selfArchivingUrl, archiving_uri))

        # BibTeX rich metadata (case-insensitive key lookup)
        bib = {str(k).lower(): str(v) for k, v in p.bibtex_data.items() if v is not None}

        if doi := _normalize_doi(bib.get("doi")):
            g.add((uri, BIBO.doi, Literal(doi, datatype=XSD.string)))
            g.add((uri, OWL.sameAs, URIRef(f"https://doi.org/{doi}")))
        if bib_url := _valid_http_uri(bib.get("url")):
            g.add((uri, RDFS.seeAlso, bib_url))

        venue = _clean_text(bib.get("journal")) or _clean_text(bib.get("booktitle"))
        if venue:
            g.add((uri, DCTERMS.isPartOf, Literal(venue, datatype=XSD.string)))

        for bib_key, prop in (
            ("volume", BIBO.volume),
            ("number", BIBO.issue),
            ("pages", BIBO.pages),
            ("publisher", DCTERMS.publisher),
            ("abstract", DCTERMS.abstract),
            ("isbn", BIBO.isbn),
            ("issn", BIBO.issn),
            ("edition", BIBO.edition),
            ("chapter", BIBO.chapter),
            ("editor", self.mem.editorText),
            ("series", self.mem.series),
        ):
            if val := _clean_text(bib.get(bib_key)):
                g.add((uri, prop, Literal(val, datatype=XSD.string)))

        for tag in p.tags:
            self._add_topic(g, uri, DCTERMS.subject, tag)

        for member_id in p.member_ids:
            member_uri = self._member_uri(member_id)
            g.add((uri, DCTERMS.creator, member_uri))
            auth_uri = self.res[f"authorship/{p.id}-{member_id}"]
            g.add((auth_uri, RDF.type, VIVO.Authorship))
            g.add((auth_uri, VIVO.relates, uri))
            g.add((auth_uri, VIVO.relates, member_uri))
            g.add((uri, VIVO.relatedBy, auth_uri))
            g.add((member_uri, VIVO.relatedBy, auth_uri))

        for project_id in p.project_ids:
            g.add((uri, self.mem.relatedProject, self._project_uri(project_id)))

        for thesis_id in p.thesis_ids:
            g.add((uri, self.mem.relatedThesis, self._thesis_uri(thesis_id)))

        if modified := _to_xsd_datetime(p.updated_at):
            g.add((uri, DCTERMS.modified, modified))

    def _map_project(self, g: Graph, proj: ProjectRecord) -> None:
        uri = self._project_uri(proj.id)
        g.add((uri, RDF.type, VIVO.Project))
        g.add((uri, DCTERMS.title, Literal(proj.title.strip(), datatype=XSD.string)))
        g.add((uri, RDFS.label, Literal(proj.title.strip(), datatype=XSD.string)))
        g.add(
            (
                uri,
                FOAF.isPrimaryTopicOf,
                URIRef(f"{self.portal_base_url}/projects/{quote(proj.slug)}"),
            )
        )

        self._add_interval(g, uri, "project", proj.id, proj.start_date, proj.end_date)

        for prop, val in (
            (self.mem.projectCode, proj.code),
            (self.mem.directorText, proj.director),
            (self.mem.coDirectorText, proj.co_director),
            (self.mem.responsibleGroup, proj.responsible_group),
            (self.mem.fundingAmount, proj.amount),
            (DCTERMS.abstract, proj.summary),
        ):
            if cleaned := _clean_text(val):
                g.add((uri, prop, Literal(cleaned, datatype=XSD.string)))

        if website := _valid_http_uri(proj.website):
            g.add((uri, FOAF.homepage, website))

        if proj.funding_agency and (org_uri := self._resolve_funding_org(g, proj.funding_agency)):
            g.add((uri, RDF.type, VIVO.Grant))
            g.add((uri, VIVO.assignedBy, org_uri))

        for tag in proj.tags:
            self._add_topic(g, uri, DCTERMS.subject, tag)

        for member_id in proj.member_ids:
            g.add((uri, DCTERMS.contributor, self._member_uri(member_id)))

        if modified := _to_xsd_datetime(proj.updated_at):
            g.add((uri, DCTERMS.modified, modified))

    def _map_thesis(self, g: Graph, t: ThesisRecord) -> None:
        uri = self._thesis_uri(t.id)
        g.add((uri, RDF.type, BIBO.Thesis))
        g.add((uri, DCTERMS.title, Literal(t.title.strip(), datatype=XSD.string)))
        g.add((uri, RDFS.label, Literal(t.title.strip(), datatype=XSD.string)))
        g.add(
            (
                uri,
                FOAF.isPrimaryTopicOf,
                URIRef(f"{self.portal_base_url}/theses/{quote(t.slug)}"),
            )
        )

        self._add_interval(g, uri, "thesis", t.id, t.start_date, t.end_date)

        for prop, val in (
            (self.mem.academicCareer, t.career),
            (self.mem.thesisLevel, t.level),
            (self.mem.studentText, t.student),
            (self.mem.directorText, t.director),
            (self.mem.coDirectorText, t.co_director),
            (self.mem.otherAdvisorsText, t.other_advisors),
            (DCTERMS.abstract, t.summary),
        ):
            if cleaned := _clean_text(val):
                g.add((uri, prop, Literal(cleaned, datatype=XSD.string)))

        if t.progress is not None and 0 <= t.progress <= 100:
            g.add((uri, self.mem.progressPercentage, Literal(t.progress, datatype=XSD.integer)))
        if report_uri := _valid_http_uri(t.report_url):
            g.add((uri, self.mem.selfArchivingUrl, report_uri))
        if website := _valid_http_uri(t.website):
            g.add((uri, FOAF.homepage, website))

        for tag in t.tags:
            self._add_topic(g, uri, DCTERMS.subject, tag)

        if keywords := _clean_text(t.keywords):
            for kw in re.split(r"[,;]+", keywords):
                self._add_topic(g, uri, DCTERMS.subject, kw)

        for member_id in t.member_ids:
            g.add((uri, DCTERMS.contributor, self._member_uri(member_id)))

        for project_id in t.project_ids:
            g.add((uri, self.mem.relatedProject, self._project_uri(project_id)))

        if modified := _to_xsd_datetime(t.updated_at):
            g.add((uri, DCTERMS.modified, modified))

    def _map_scholarship(self, g: Graph, s: ScholarshipRecord) -> None:
        uri = self._scholarship_uri(s.id)
        g.add((uri, RDF.type, self.mem.Scholarship))
        g.add((uri, DCTERMS.title, Literal(s.title.strip(), datatype=XSD.string)))
        g.add((uri, RDFS.label, Literal(s.title.strip(), datatype=XSD.string)))
        g.add(
            (
                uri,
                FOAF.isPrimaryTopicOf,
                URIRef(f"{self.portal_base_url}/scholarships/{quote(s.slug)}"),
            )
        )

        self._add_interval(g, uri, "scholarship", s.id, s.start_date, s.end_date)

        for prop, val in (
            (self.mem.scholarshipType, s.type),
            (self.mem.studentText, s.student),
            (self.mem.directorText, s.director),
            (self.mem.coDirectorText, s.co_director),
            (DCTERMS.abstract, s.summary),
        ):
            if cleaned := _clean_text(val):
                g.add((uri, prop, Literal(cleaned, datatype=XSD.string)))

        if s.funding_agency and (org_uri := self._resolve_funding_org(g, s.funding_agency)):
            g.add((uri, VIVO.assignedBy, org_uri))

        for tag in s.tags:
            self._add_topic(g, uri, DCTERMS.subject, tag)

        for member_id in s.member_ids:
            g.add((uri, DCTERMS.contributor, self._member_uri(member_id)))

        for project_id in s.project_ids:
            g.add((uri, self.mem.relatedProject, self._project_uri(project_id)))

        for thesis_id in s.thesis_ids:
            g.add((uri, self.mem.relatedThesis, self._thesis_uri(thesis_id)))

        if modified := _to_xsd_datetime(s.updated_at):
            g.add((uri, DCTERMS.modified, modified))

    def build_graph(self, dataset: ExtractedDataset) -> Graph:
        """Transform all extracted entities into a single RDFLib Graph."""
        g = self._new_graph()
        for member in dataset.members:
            self._map_member(g, member)
        for publication in dataset.publications:
            self._map_publication(g, publication)
        for project in dataset.projects:
            self._map_project(g, project)
        for thesis in dataset.theses:
            self._map_thesis(g, thesis)
        for scholarship in dataset.scholarships:
            self._map_scholarship(g, scholarship)
        return g
