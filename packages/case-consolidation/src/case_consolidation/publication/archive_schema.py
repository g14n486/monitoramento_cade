"""The file the dashboard downloads whole and queries in the browser (sql.js).

The dashboard's read contract (``report``, ``cases``, ``documents``) widened so that the browser does no work it can avoid:
- every field a filter reads is a column of ``cases``; a list (sectors, firms, consultancies) is ``case_tags``, one row per name;
- a case record holds only what a row of the case table shows; the dossier (documents and timeline) of each case is a file of
  its own beside the database (``dossies/<number>.bin``), downloaded only when the dossier opens.
Indexes are few on purpose: every byte is downloaded. They are created after the rows are in.
"""

ARCHIVE_CONTRACT = "2"

ARCHIVE_TABLES_DDL = """
CREATE TABLE meta (key TEXT NOT NULL PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE report (
    section TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    label TEXT NOT NULL,
    value TEXT NOT NULL,              -- JSON
    PRIMARY KEY (section, ordinal)
) WITHOUT ROWID;
CREATE TABLE cases (
    number TEXT NOT NULL PRIMARY KEY, -- the formatted number of the principal process
    year INTEGER,
    search TEXT NOT NULL,             -- normalized as the dashboard normalizes a query
    classe TEXT NOT NULL,             -- lowercase: ac, pa, ia, pp, tcc; empty when unknown
    rito TEXT NOT NULL,
    situacao TEXT NOT NULL,           -- encerrado, em_tramitacao, or empty (nothing proves either)
    status TEXT NOT NULL,
    declarado_complexo INTEGER,       -- 1 or NULL: never 0, an undeclared complexity is unknown
    com_parecer_economico INTEGER,    -- 1 or NULL
    tem_terceiro_interessado INTEGER, -- NULL: no source yet
    dee INTEGER NOT NULL,
    record TEXT NOT NULL              -- JSON: the fields of a row of the case table
);
CREATE TABLE case_tags (
    kind TEXT NOT NULL,               -- setor, escritorio, consultoria
    value TEXT NOT NULL,
    number TEXT NOT NULL,
    PRIMARY KEY (kind, value, number)
) WITHOUT ROWID;
"""
ARCHIVE_INDEXES_DDL = """
CREATE INDEX cases_by_recency ON cases (year DESC, number DESC);
"""
