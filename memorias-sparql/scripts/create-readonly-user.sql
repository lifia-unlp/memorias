-- Create a dedicated least-privilege read-only PostgreSQL role for memorias-sparql.
-- Run as a PostgreSQL superuser against the `memorias` database:
--   docker exec -i memorias-db psql -U postgres -d memorias < scripts/create-readonly-user.sql
--
-- IMPORTANT: Replace 'CHANGE_ME_STRONG_PASSWORD' before executing in production.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'memorias_ro') THEN
        CREATE ROLE memorias_ro LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
    END IF;
END
$$;

REVOKE ALL ON DATABASE memorias FROM memorias_ro;
GRANT CONNECT ON DATABASE memorias TO memorias_ro;
GRANT USAGE ON SCHEMA public TO memorias_ro;

-- Member: column-level SELECT strictly excluding personalEmail, institutionalEmail, phone, notes
REVOKE ALL ON TABLE "Member" FROM memorias_ro;
GRANT SELECT (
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
) ON TABLE "Member" TO memorias_ro;

-- Public entity tables
GRANT SELECT ON TABLE "Publication" TO memorias_ro;
GRANT SELECT ON TABLE "Project" TO memorias_ro;
GRANT SELECT ON TABLE "Thesis" TO memorias_ro;
GRANT SELECT ON TABLE "Scholarship" TO memorias_ro;

-- Prisma implicit M:N join tables
GRANT SELECT ON TABLE "_PublicationMembers" TO memorias_ro;
GRANT SELECT ON TABLE "_ProjectPublications" TO memorias_ro;
GRANT SELECT ON TABLE "_ThesisPublications" TO memorias_ro;
GRANT SELECT ON TABLE "_ProjectMembers" TO memorias_ro;
GRANT SELECT ON TABLE "_ThesisMembers" TO memorias_ro;
GRANT SELECT ON TABLE "_ProjectTheses" TO memorias_ro;
GRANT SELECT ON TABLE "_ScholarshipMembers" TO memorias_ro;
GRANT SELECT ON TABLE "_ProjectScholarships" TO memorias_ro;
GRANT SELECT ON TABLE "_ThesisScholarships" TO memorias_ro;
