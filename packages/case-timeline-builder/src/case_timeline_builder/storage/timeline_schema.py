"""DDL of the tables and views owned by this package (the core schema and its ``user_version`` are never touched).

Relational layout, one fact in one place:

    cases ─┬─ case_timeline_documents      every document of the case (kind, title, date, text status)
           ├─ case_timeline_parties        interested parties and the other parties the evidence names
           ├─ case_timeline_events         dated facts (rite, class, decisions) with the document that proves each
           ├─ case_timeline_party_roles    the role each document gives an interested party (denunciante, representada, requerente, advogado)
           ├─ case_timeline_participations who (entity/person) did what (relation, role) for which party, in which document/movement
           ├─ case_timeline_observations   typed values read from document text (subject party optional)
           │    └─ case_timeline_observation_candidates   parties that could own an observation with no proven owner
           └─ case_timeline_entries        the variables over time
    case_timeline_entities                 snapshot of the dictionaries (law firms, consultancies)
    case_timeline_recorded_values          values recorded by hand; never touched by a build

Tables other than ``recorded_values`` are derived and rebuilt. ``v_case_timeline_*`` views answer the usual questions.
"""

from case_timeline_builder.domain.author_roles import AUTHOR_ROLES

AUTHOR_ROLES_SQL = ", ".join(f"'{role}'" for role in AUTHOR_ROLES)

TABLES_DDL = """
CREATE TABLE IF NOT EXISTS case_timeline_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;

CREATE TABLE IF NOT EXISTS case_timeline_builds (
    build_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL DEFAULT '',
    logic_hash TEXT NOT NULL,
    logic_version TEXT NOT NULL,
    dictionaries_hash TEXT NOT NULL DEFAULT '',
    git_commit TEXT NOT NULL DEFAULT '',
    code_modified INTEGER NOT NULL DEFAULT 0 CHECK (code_modified IN (0, 1)),
    cases_built INTEGER NOT NULL DEFAULT 0,
    cases_skipped INTEGER NOT NULL DEFAULT 0
) STRICT;

CREATE TABLE IF NOT EXISTS case_timeline_entities (
    name TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    aliases TEXT NOT NULL,
    domains TEXT NOT NULL,
    people TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS case_timeline_documents (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    source_ref TEXT NOT NULL,
    sei_document_id TEXT NOT NULL,
    document_kind TEXT NOT NULL,
    title TEXT NOT NULL,
    document_date TEXT NOT NULL,
    text_status TEXT NOT NULL,
    pages INTEGER NOT NULL,
    author_role TEXT NOT NULL DEFAULT 'desconhecido' CHECK (author_role IN ({AUTHOR_ROLES_SQL})),
    text_extractor TEXT NOT NULL DEFAULT '',  -- program, version and options that read the text; empty when not read
    PRIMARY KEY (case_id, source_ref)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_documents_sei ON case_timeline_documents(sei_document_id);

CREATE TABLE IF NOT EXISTS case_timeline_parties (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    origin TEXT NOT NULL,
    role TEXT NOT NULL,
    role_basis TEXT NOT NULL,
    name_key TEXT NOT NULL DEFAULT '',  -- the same company under its different spellings (parties.party_key); filled by every build
    PRIMARY KEY (case_id, name)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_parties_key ON case_timeline_parties(name_key);

-- Which role a document gives an interested party (caption labels: Representantes, Representadas, Requerentes, Advogados); one row per document.
CREATE TABLE IF NOT EXISTS case_timeline_party_roles (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    party_name TEXT NOT NULL,
    role TEXT NOT NULL,
    document_ref TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    page INTEGER NOT NULL,
    excerpt TEXT NOT NULL,
    PRIMARY KEY (case_id, party_name, document_ref, role),
    FOREIGN KEY (case_id, party_name) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE,
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;

CREATE TABLE IF NOT EXISTS case_timeline_participations (
    participation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    entity_name TEXT REFERENCES case_timeline_entities(name),
    person_name TEXT NOT NULL,
    person_oab TEXT NOT NULL,
    relation TEXT NOT NULL CHECK (relation IN ('representacao', 'assessoria_economica', 'mencao')),
    role TEXT NOT NULL,
    party_name TEXT,
    party_basis TEXT NOT NULL,
    matched_by TEXT NOT NULL,
    matched_text TEXT NOT NULL,
    evidence_strength TEXT NOT NULL CHECK (evidence_strength IN ('direto', 'indicio')),
    document_ref TEXT,
    movement_ref TEXT,
    page INTEGER NOT NULL,
    effective_date TEXT NOT NULL,
    referenced_process TEXT NOT NULL,
    applies_to_case INTEGER NOT NULL CHECK (applies_to_case IN (0, 1)),
    context TEXT NOT NULL,
    FOREIGN KEY (case_id, party_name) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE,
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE,
    CHECK (document_ref IS NOT NULL OR movement_ref IS NOT NULL)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_participations_entity ON case_timeline_participations(entity_name, case_id);
CREATE INDEX IF NOT EXISTS idx_case_timeline_participations_party ON case_timeline_participations(case_id, party_name);
CREATE INDEX IF NOT EXISTS idx_case_timeline_participations_document ON case_timeline_participations(case_id, document_ref);

CREATE TABLE IF NOT EXISTS case_timeline_observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    document_ref TEXT NOT NULL,
    page INTEGER NOT NULL,
    subject_party TEXT,
    subject_basis TEXT NOT NULL,
    candidates_scope TEXT NOT NULL,
    matched_text TEXT NOT NULL,
    context TEXT NOT NULL,
    extractor_id TEXT NOT NULL,
    extractor_status TEXT NOT NULL,
    observation_key TEXT NOT NULL DEFAULT '',  -- names the observation across builds (kind, document, page, value, owner)
    FOREIGN KEY (case_id, subject_party) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE,
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_observations_kind ON case_timeline_observations(kind, case_id);
CREATE INDEX IF NOT EXISTS idx_case_timeline_observations_document ON case_timeline_observations(case_id, document_ref);


CREATE TABLE IF NOT EXISTS case_timeline_observation_candidates (
    observation_id INTEGER NOT NULL REFERENCES case_timeline_observations(observation_id) ON DELETE CASCADE,
    case_id INTEGER NOT NULL,
    party_name TEXT NOT NULL,
    PRIMARY KEY (observation_id, party_name),
    FOREIGN KEY (case_id, party_name) REFERENCES case_timeline_parties(case_id, name) ON DELETE CASCADE
) STRICT, WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS case_timeline_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    occurred_on TEXT NOT NULL,
    date_basis TEXT NOT NULL,
    attribute TEXT NOT NULL,
    from_value TEXT NOT NULL,
    to_value TEXT NOT NULL,
    source_kind TEXT NOT NULL CHECK (source_kind IN ('titulo_do_documento', 'andamento', 'tipo_cadastral', 'texto_do_documento', 'derivado')),
    document_ref TEXT,
    movement_ref TEXT,
    page INTEGER NOT NULL,
    excerpt TEXT NOT NULL,
    trigger_id TEXT NOT NULL,
    trigger_status TEXT NOT NULL,
    evidence_strength TEXT NOT NULL CHECK (evidence_strength IN ('direto', 'indicio')),
    invalidated_by TEXT NOT NULL DEFAULT '',
    invalidated_at TEXT NOT NULL DEFAULT '',
    event_key TEXT NOT NULL DEFAULT '',  -- names the event across builds (rule, document, page, value): checks and verdicts point at it
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE,
    CHECK (document_ref IS NOT NULL OR movement_ref IS NOT NULL OR source_kind = 'tipo_cadastral')
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_events_case_date ON case_timeline_events(case_id, occurred_on);
CREATE INDEX IF NOT EXISTS idx_case_timeline_events_type ON case_timeline_events(event_type, attribute);

CREATE TABLE IF NOT EXISTS case_timeline_entries (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    variable TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    build_id TEXT NOT NULL REFERENCES case_timeline_builds(build_id),
    status TEXT NOT NULL CHECK (status IN ('preenchido', 'a_preencher')),
    value_json TEXT,
    effective_date TEXT NOT NULL,
    date_basis TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    source_document_id TEXT NOT NULL,
    source_title TEXT NOT NULL,
    document_kind TEXT NOT NULL,
    trigger_id TEXT NOT NULL,
    trigger_status TEXT NOT NULL,
    matched_text TEXT NOT NULL,
    filled_by TEXT NOT NULL,
    invalidated_by TEXT NOT NULL DEFAULT '',
    invalidated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (case_id, variable, source_ref)
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_entries_variable ON case_timeline_entries(variable, document_kind);

CREATE TABLE IF NOT EXISTS case_timeline_recorded_values (
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    variable TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    value_json TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (case_id, variable, source_ref)
) STRICT;
"""

TABLES_DDL = TABLES_DDL.replace("{AUTHOR_ROLES_SQL}", AUTHOR_ROLES_SQL)

_PARTICIPATION_COLUMNS = """
    c.formatted_number AS case_number, p.party_name, p.entity_name, p.person_name, p.person_oab, p.role, p.party_basis, p.evidence_strength,
    p.referenced_process, p.applies_to_case, d.sei_document_id, d.document_kind, d.title AS document_title, d.document_date, p.page,
    p.movement_ref, p.context
"""

VIEWS_DDL = f"""
CREATE VIEW IF NOT EXISTS v_case_timeline_representation AS
SELECT {_PARTICIPATION_COLUMNS}
FROM case_timeline_participations p
JOIN cases c USING (case_id)
LEFT JOIN case_timeline_documents d ON d.case_id = p.case_id AND d.source_ref = p.document_ref
WHERE p.relation = 'representacao';

CREATE VIEW IF NOT EXISTS v_case_timeline_economic_advice AS
SELECT {_PARTICIPATION_COLUMNS}
FROM case_timeline_participations p
JOIN cases c USING (case_id)
LEFT JOIN case_timeline_documents d ON d.case_id = p.case_id AND d.source_ref = p.document_ref
WHERE p.relation = 'assessoria_economica';

CREATE VIEW IF NOT EXISTS v_case_timeline_chronology AS
SELECT c.formatted_number AS case_number, e.occurred_on, e.date_basis, e.event_type, e.attribute, e.from_value, e.to_value, e.source_kind,
       COALESCE(d.sei_document_id, '') AS sei_document_id, COALESCE(d.title, e.movement_ref, '') AS document_title, e.page, e.evidence_strength,
       e.trigger_status, e.invalidated_by, e.excerpt
FROM case_timeline_events e
JOIN cases c USING (case_id)
LEFT JOIN case_timeline_documents d ON d.case_id = e.case_id AND d.source_ref = e.document_ref
ORDER BY c.formatted_number, CASE WHEN e.occurred_on = '' THEN 1 ELSE 0 END, e.occurred_on, d.sei_document_id, e.event_id;

CREATE VIEW IF NOT EXISTS v_case_timeline_rite_history AS
SELECT * FROM v_case_timeline_chronology
WHERE attribute IN ('rito', 'complexidade') OR event_type IN ('rito_convertido', 'complexidade_declarada');

CREATE VIEW IF NOT EXISTS v_case_timeline_class_history AS
SELECT * FROM v_case_timeline_chronology
WHERE attribute = 'classe' OR event_type IN ('encerramento', 'arquivamento', 'instauracao', 'transito_em_julgado');

CREATE VIEW IF NOT EXISTS v_case_timeline_party_roles AS
SELECT c.formatted_number AS case_number, r.party_name, r.role, r.effective_date, d.sei_document_id, d.title AS document_title, r.page, r.excerpt
FROM case_timeline_party_roles r
JOIN cases c USING (case_id)
JOIN case_timeline_documents d ON d.case_id = r.case_id AND d.source_ref = r.document_ref
ORDER BY c.formatted_number, r.party_name, r.effective_date;

CREATE VIEW IF NOT EXISTS v_case_timeline_participants AS
SELECT c.formatted_number AS case_number, 'parte' AS participant_type, pa.name AS name, pa.role AS detail, pa.origin AS evidence
FROM case_timeline_parties pa JOIN cases c USING (case_id)
UNION
SELECT c.formatted_number, CASE p.relation WHEN 'representacao' THEN 'representante' WHEN 'assessoria_economica' THEN 'consultoria' ELSE 'mencionado' END,
       COALESCE(p.entity_name, p.person_name), p.role, p.evidence_strength
FROM case_timeline_participations p JOIN cases c USING (case_id) WHERE p.applies_to_case = 1 AND p.relation <> 'mencao';
"""
