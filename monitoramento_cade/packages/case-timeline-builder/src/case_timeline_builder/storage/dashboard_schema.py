"""The derived analytical tables: the per-case summary, state intervals, party companies, citations, topic passages and the reference tables (CNAE sections, legal deadlines)."""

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
