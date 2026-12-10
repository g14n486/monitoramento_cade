"""What feeds the dashboard: the per-case summary table and the views that aggregate it with the other derived tables (nothing stored twice)."""

from collections.abc import Iterable

from case_timeline_builder.domain.case_profiles import CLASS_TO_PROFILE
from case_timeline_builder.domain.event_vocabulary import CLOSING_BASES, RITES
from case_timeline_builder.events.state_intervals import STATE_ATTRIBUTES
from case_timeline_builder.extraction.values.citations import CITATION_KINDS


def _in_list(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


DASHBOARD_TABLES_DDL = f"""
-- Reference snapshots of dict/setores_cnae.csv and dict/prazos_legais.csv, rewritten on every build.
CREATE TABLE IF NOT EXISTS case_timeline_cnae_sections (
    section TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    division_from INTEGER NOT NULL,
    division_to INTEGER NOT NULL CHECK (division_to >= division_from)
) STRICT;

CREATE TABLE IF NOT EXISTS case_timeline_legal_deadlines (
    key TEXT PRIMARY KEY,
    days INTEGER NOT NULL CHECK (days > 0),
    legal_basis TEXT NOT NULL CHECK (legal_basis <> '')
) STRICT;

-- One row per case for dashboards: counted facts and the state on the build date, each with the evidence it rests on; unknown stays NULL.
-- The state of a case over time (class, rite, complexity, phase) as half-open intervals [valid_from, valid_to); written from state_as_of on every build.
CREATE TABLE IF NOT EXISTS case_timeline_state_intervals (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    attribute TEXT NOT NULL CHECK (attribute IN ({_in_list(STATE_ATTRIBUTES)})),
    value TEXT NOT NULL,
    valid_from TEXT NOT NULL,
    valid_to TEXT CHECK (valid_to IS NULL OR valid_to > valid_from),
    basis_event TEXT NOT NULL,
    sei_document_id TEXT NOT NULL,
    PRIMARY KEY (case_id, attribute, valid_from)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_state_intervals_lookup ON case_timeline_state_intervals(attribute, value, valid_from, valid_to);

-- The company a party is, by the root of its CNPJ; absent when no CNPJ was attributed to the party or the attributed ones disagree.
CREATE TABLE IF NOT EXISTS case_timeline_party_companies (
    case_id INTEGER NOT NULL,
    party_name TEXT NOT NULL,
    cnpj_root TEXT NOT NULL CHECK (length(cnpj_root) = 8),
    PRIMARY KEY (case_id, party_name),
    FOREIGN KEY (case_id, party_name) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_party_companies_root ON case_timeline_party_companies(cnpj_root);

-- Other processes a case's documents cite (one row per cited process and document). A citation is a number in a text, not a precedent.
CREATE TABLE IF NOT EXISTS case_timeline_case_citations (
    case_id INTEGER NOT NULL,
    cited_process TEXT NOT NULL,
    document_ref TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ({_in_list(CITATION_KINDS)})),
    first_page INTEGER NOT NULL,
    mentions INTEGER NOT NULL CHECK (mentions > 0),
    PRIMARY KEY (case_id, cited_process, document_ref),
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_case_citations_cited ON case_timeline_case_citations(cited_process);

-- Where a case's documents discuss an analytic topic (dict/termos_de_analise.csv), page by page. It locates the discussion; it does not read an argument.
CREATE TABLE IF NOT EXISTS case_timeline_topic_passages (
    case_id INTEGER NOT NULL,
    document_ref TEXT NOT NULL,
    page INTEGER NOT NULL,
    subject TEXT NOT NULL,
    hits INTEGER NOT NULL CHECK (hits > 0),
    PRIMARY KEY (case_id, document_ref, page, subject),
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_topic_passages_subject ON case_timeline_topic_passages(subject, case_id);

CREATE TABLE IF NOT EXISTS case_timeline_case_summary (
    case_id INTEGER PRIMARY KEY REFERENCES cases(case_id) ON DELETE CASCADE,
    case_class TEXT CHECK (case_class IS NULL OR case_class IN ({_in_list(CLASS_TO_PROFILE)})),
    case_class_basis TEXT,
    rite TEXT CHECK (rite IS NULL OR rite IN ({_in_list(RITES)})),
    rite_basis TEXT,
    class_change_count INTEGER NOT NULL,
    rite_change_count INTEGER NOT NULL,
    complexo INTEGER CHECK (complexo IS NULL OR complexo = 1),
    complexity_declared_on TEXT,
    phase TEXT CHECK (phase IS NULL OR phase IN ('aberta', 'encerrada')),
    phase_since TEXT,
    opened_on TEXT NOT NULL,
    closed_on TEXT,
    closing_basis TEXT CHECK (closing_basis IS NULL OR closing_basis IN ({_in_list(CLOSING_BASES)})),
    days_to_closing INTEGER,
    protocol_count INTEGER NOT NULL,
    movement_count INTEGER NOT NULL,
    meeting_document_count INTEGER NOT NULL,
    dee_involved INTEGER NOT NULL CHECK (dee_involved IN (0, 1)),
    economic_advisor_count INTEGER NOT NULL,
    law_firm_count INTEGER NOT NULL,
    interested_party_count INTEGER NOT NULL,
    declared_sector_cnae TEXT,
    operation_nature TEXT,
    last_movement_at TEXT,
    last_movement_unit TEXT,
    state_as_of TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_case_summary_rite ON case_timeline_case_summary(rite, opened_on);
CREATE INDEX IF NOT EXISTS idx_case_timeline_case_summary_opened ON case_timeline_case_summary(opened_on);
"""

DASHBOARD_VIEWS_DDL = """
-- Dashboard views. They only read the derived tables above; a "partnership" is a law firm and an economic advisor acting for the SAME party in the SAME case.
CREATE VIEW IF NOT EXISTS v_dash_case_header AS
SELECT c.formatted_number AS case_number, c.public_url, s.*, sec.section AS sector_section, sec.name AS sector_name, d.days AS legal_deadline_days
FROM case_timeline_case_summary s
JOIN cases c USING (case_id)
LEFT JOIN case_timeline_cnae_sections sec ON CAST(substr(s.declared_sector_cnae, 1, 2) AS INTEGER) BETWEEN sec.division_from AND sec.division_to
LEFT JOIN case_timeline_legal_deadlines d ON d.key = s.rite;

CREATE VIEW IF NOT EXISTS v_dash_sector_by_year AS
SELECT substr(opened_on, 1, 4) AS year, sector_section, sector_name, COUNT(*) AS cases
FROM v_dash_case_header WHERE sector_section IS NOT NULL GROUP BY 1, 2, 3;

CREATE VIEW IF NOT EXISTS v_dash_state_timeline AS
SELECT c.formatted_number AS case_number, i.case_id, i.attribute, i.value, i.valid_from, i.valid_to, i.basis_event, i.sei_document_id
FROM case_timeline_state_intervals i JOIN cases c USING (case_id);

CREATE VIEW IF NOT EXISTS v_dash_citation_graph AS
SELECT c.formatted_number AS case_number, k.cited_process, k.kind, COUNT(*) AS documents, SUM(k.mentions) AS mentions, cited.case_id IS NOT NULL AS cited_case_in_base
FROM case_timeline_case_citations k
JOIN cases c USING (case_id)
LEFT JOIN cases cited ON cited.formatted_number = k.cited_process
GROUP BY c.formatted_number, k.cited_process, k.kind;

CREATE VIEW IF NOT EXISTS v_dash_topic_timeline AS
SELECT t.subject, substr(d.document_date, 1, 7) AS month, d.document_kind, COUNT(DISTINCT t.case_id || '|' || t.document_ref) AS documents,
       COUNT(*) AS pages, SUM(t.hits) AS hits
FROM case_timeline_topic_passages t
JOIN case_timeline_documents d ON d.case_id = t.case_id AND d.source_ref = t.document_ref
WHERE d.document_date <> ''
GROUP BY t.subject, substr(d.document_date, 1, 7), d.document_kind;

CREATE VIEW IF NOT EXISTS v_dash_case_flow AS
SELECT substr(opened_on, 1, 4) AS year, COALESCE(rite, case_class) AS segment, COUNT(*) AS cases, SUM(complexo = 1) AS complex_cases,
       SUM(dee_involved) AS cases_with_dee, SUM(economic_advisor_count > 0) AS cases_with_economic_advice, SUM(phase = 'encerrada') AS closed_cases
FROM case_timeline_case_summary GROUP BY 1, 2;

CREATE VIEW IF NOT EXISTS v_dash_duration_by_rite AS
WITH ranked AS (
    SELECT rite, days_to_closing AS days, ROW_NUMBER() OVER (PARTITION BY rite ORDER BY days_to_closing) AS position, COUNT(*) OVER (PARTITION BY rite) AS total
    FROM case_timeline_case_summary WHERE rite IS NOT NULL AND days_to_closing IS NOT NULL
)
SELECT rite, MAX(total) AS cases, MIN(days) AS min_days, AVG(days) AS mean_days,
       AVG(CASE WHEN position IN ((total + 1) / 2, (total + 2) / 2) THEN days END) AS median_days, MAX(days) AS max_days
FROM ranked GROUP BY rite;

CREATE VIEW IF NOT EXISTS v_dash_partnership AS
SELECT f.entity_name AS law_firm, a.entity_name AS economic_advisor, COUNT(DISTINCT f.case_id) AS cases
FROM case_timeline_participations f
JOIN case_timeline_participations a ON a.case_id = f.case_id AND a.party_name = f.party_name
WHERE f.relation = 'representacao' AND a.relation = 'assessoria_economica' AND f.applies_to_case = 1 AND a.applies_to_case = 1
  AND f.entity_name IS NOT NULL AND a.entity_name IS NOT NULL
GROUP BY f.entity_name, a.entity_name;

CREATE VIEW IF NOT EXISTS v_dash_consultancy_activity AS
SELECT p.entity_name AS economic_advisor, COUNT(DISTINCT p.case_id) AS cases, COUNT(DISTINCT p.case_id || '|' || p.document_ref) AS documents,
       COUNT(DISTINCT CASE WHEN d.document_kind = 'lista_presenca' THEN p.case_id || '|' || p.document_ref END) AS meeting_documents
FROM case_timeline_participations p
LEFT JOIN case_timeline_documents d ON d.case_id = p.case_id AND d.source_ref = p.document_ref
WHERE p.relation = 'assessoria_economica' AND p.entity_name IS NOT NULL AND p.applies_to_case = 1
  AND p.entity_name IN (SELECT name FROM case_timeline_entities WHERE kind = 'consultoria_economica')
GROUP BY p.entity_name;

CREATE VIEW IF NOT EXISTS v_dash_engagement_by_case AS
SELECT p.case_id, p.entity_name AS economic_advisor, MIN(p.effective_date) AS first_seen_on, MAX(p.effective_date) AS last_seen_on,
       CAST(julianday(MIN(p.effective_date)) - julianday(s.opened_on) AS INTEGER) AS entry_days_after_opening,
       CAST(julianday(MAX(p.effective_date)) - julianday(MIN(p.effective_date)) AS INTEGER) AS days_present
FROM case_timeline_participations p JOIN case_timeline_case_summary s USING (case_id)
WHERE p.relation = 'assessoria_economica' AND p.applies_to_case = 1 AND p.entity_name IS NOT NULL AND p.effective_date <> ''
GROUP BY p.case_id, p.entity_name;

CREATE VIEW IF NOT EXISTS v_dash_requerente_cases AS
SELECT COALESCE(pc.cnpj_root, pa.name) AS company_key, pc.cnpj_root, MIN(pa.name) AS requerente, pa.case_id, s.rite
FROM case_timeline_parties pa
LEFT JOIN case_timeline_party_companies pc ON pc.case_id = pa.case_id AND pc.party_name = pa.name
JOIN case_timeline_case_summary s ON s.case_id = pa.case_id
WHERE pa.role = 'requerente'
GROUP BY COALESCE(pc.cnpj_root, pa.name), pa.case_id;

CREATE VIEW IF NOT EXISTS v_dash_requerentes AS
SELECT company_key, cnpj_root, MIN(requerente) AS requerente, COUNT(*) AS cases, SUM(rite = 'sumario') AS summary_cases, SUM(rite = 'ordinario') AS ordinary_cases
FROM v_dash_requerente_cases GROUP BY company_key;

CREATE VIEW IF NOT EXISTS v_dash_requerentes_by_firm AS
SELECT rc.company_key, rc.cnpj_root, MIN(rc.requerente) AS requerente, f.law_firm, COUNT(*) AS cases
FROM v_dash_requerente_cases rc
JOIN (SELECT DISTINCT case_id, party_name, entity_name AS law_firm FROM case_timeline_participations
      WHERE relation = 'representacao' AND applies_to_case = 1 AND entity_name IS NOT NULL) f ON f.case_id = rc.case_id
JOIN case_timeline_parties pa ON pa.case_id = rc.case_id AND pa.name = f.party_name AND pa.role = 'requerente'
LEFT JOIN case_timeline_party_companies pc ON pc.case_id = pa.case_id AND pc.party_name = pa.name
WHERE COALESCE(pc.cnpj_root, pa.name) = rc.company_key
GROUP BY rc.company_key, f.law_firm;

CREATE VIEW IF NOT EXISTS v_dash_meetings_monthly AS
SELECT substr(document_date, 1, 7) AS month, COUNT(*) AS meeting_documents, COUNT(DISTINCT case_id) AS cases
FROM case_timeline_documents WHERE document_kind = 'lista_presenca' AND document_date <> '' GROUP BY 1;

CREATE VIEW IF NOT EXISTS v_dash_firm_portfolio AS
SELECT p.entity_name AS law_firm, COUNT(DISTINCT p.case_id) AS portfolio,
       COUNT(DISTINCT CASE WHEN s.economic_advisor_count > 0 THEN p.case_id END) AS with_economic_advice
FROM case_timeline_participations p JOIN case_timeline_case_summary s USING (case_id)
WHERE p.relation = 'representacao' AND p.applies_to_case = 1 AND p.entity_name IS NOT NULL
GROUP BY p.entity_name;

CREATE VIEW IF NOT EXISTS v_dash_consultancy_by_year AS
SELECT substr(s.opened_on, 1, 4) AS year, p.entity_name AS economic_advisor, COUNT(DISTINCT p.case_id) AS cases
FROM case_timeline_participations p JOIN case_timeline_case_summary s USING (case_id)
WHERE p.relation = 'assessoria_economica' AND p.applies_to_case = 1 AND p.entity_name IS NOT NULL
GROUP BY 1, 2;
"""
