-- Create a dedicated least-privilege read-only PostgreSQL role for memorias-sparql.
-- Works on any target database (uses current_database() dynamically).
-- Run as a PostgreSQL superuser against your Memorias database:
--   docker exec -i postgres-db psql -U postgres -d new_memorias < create-readonly-user.sql
--
-- IMPORTANT: Replace 'CHANGE_ME_STRONG_PASSWORD' before executing in production.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'memorias_ro') THEN
        CREATE ROLE memorias_ro LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
    END IF;
    EXECUTE format('REVOKE ALL ON DATABASE %I FROM memorias_ro', current_database());
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO memorias_ro', current_database());
END
$$;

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
