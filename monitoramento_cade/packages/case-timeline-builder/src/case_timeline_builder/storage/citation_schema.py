"""Citation mentions (one row per time a document writes another process's number) and the precedent signals derived from them.

The signals are counts and labels a rule can prove; whether a cited case works as case law for the citing one is
left to a reading (a person, or a checked model proposal in ``case_ai_proposals``).
"""

from case_timeline_builder.domain.case_profiles import CLASS_TO_PROFILE
from case_timeline_builder.extraction.search_scope import DECISION_DOCUMENT_KINDS
from case_timeline_builder.extraction.values.citation_mentions import UNKNOWN_CLASS

CITED_CLASSES = tuple(dict.fromkeys((*CLASS_TO_PROFILE, "TCC", UNKNOWN_CLASS)))
_CLASSES_SQL = ", ".join(f"'{value}'" for value in CITED_CLASSES)
_DECISION_KINDS_SQL = ", ".join(f"'{kind}'" for kind in DECISION_DOCUMENT_KINDS)

CITATION_TABLES_DDL = f"""
CREATE TABLE IF NOT EXISTS case_timeline_citation_mentions (
    case_id INTEGER NOT NULL,
    cited_process TEXT NOT NULL,
    document_ref TEXT NOT NULL,
    page INTEGER NOT NULL,
    position INTEGER NOT NULL,
    in_footnote INTEGER NOT NULL CHECK (in_footnote IN (0, 1)),
    footnote_number INTEGER,
    cited_class TEXT NOT NULL CHECK (cited_class IN ({_CLASSES_SQL})),
    class_basis TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    marker_excerpt TEXT NOT NULL,
    PRIMARY KEY (case_id, document_ref, page, position),
    FOREIGN KEY (case_id, document_ref) REFERENCES case_timeline_documents(case_id, source_ref) ON DELETE CASCADE
) STRICT;
CREATE INDEX IF NOT EXISTS idx_case_timeline_citation_mentions_cited ON case_timeline_citation_mentions(cited_process, case_id);
"""

CITATION_VIEWS_DDL = f"""
DROP VIEW IF EXISTS v_case_timeline_precedent_signals;
CREATE VIEW v_case_timeline_precedent_signals AS
WITH per_pair AS (
    SELECT m.case_id, m.cited_process, COUNT(*) AS mentions, SUM(m.in_footnote) AS footnote_mentions,
           COUNT(DISTINCT m.document_ref) AS documents,
           SUM(d.document_kind IN ({_DECISION_KINDS_SQL})) AS mentions_in_decision_documents,
           SUM(m.in_footnote AND d.document_kind = 'nota_tecnica') AS footnote_mentions_in_technical_notes,
           group_concat(DISTINCT d.document_kind) AS document_kinds,
           MIN(NULLIF(d.document_date, '')) AS first_cited_on
    FROM case_timeline_citation_mentions m
    JOIN case_timeline_documents d ON d.case_id = m.case_id AND d.source_ref = m.document_ref
    GROUP BY m.case_id, m.cited_process
), class_votes AS (
    SELECT case_id, cited_process, cited_class, COUNT(*) AS votes,
           ROW_NUMBER() OVER (PARTITION BY case_id, cited_process ORDER BY COUNT(*) DESC, cited_class) AS rank
    FROM case_timeline_citation_mentions WHERE cited_class <> '{UNKNOWN_CLASS}' GROUP BY case_id, cited_process, cited_class
), citing_cases AS (
    SELECT cited_process, COUNT(DISTINCT case_id) AS cases_citing FROM case_timeline_citation_mentions GROUP BY cited_process
)
SELECT c.formatted_number AS case_number, s.case_class AS citing_class, p.cited_process,
       COALESCE(cs.case_class, v.cited_class, '{UNKNOWN_CLASS}') AS cited_class,
       CASE WHEN cs.case_class IS NOT NULL THEN 'base' WHEN v.cited_class IS NOT NULL THEN 'rotulo_no_texto' ELSE 'nenhuma' END AS cited_class_basis,
       COALESCE(cs.case_class, v.cited_class) = s.case_class AS same_class,
       EXISTS (SELECT 1 FROM case_timeline_case_citations k WHERE k.case_id = p.case_id AND k.cited_process = p.cited_process AND k.kind = 'relacionado') AS related,
       cited.case_id IS NOT NULL AS cited_case_in_base,
       p.mentions, p.footnote_mentions, p.documents, p.mentions_in_decision_documents, p.footnote_mentions_in_technical_notes, p.document_kinds,
       p.first_cited_on, cc.cases_citing
FROM per_pair p
JOIN cases c ON c.case_id = p.case_id
LEFT JOIN case_timeline_case_summary s ON s.case_id = p.case_id
LEFT JOIN class_votes v ON v.case_id = p.case_id AND v.cited_process = p.cited_process AND v.rank = 1
LEFT JOIN cases cited ON cited.formatted_number = p.cited_process
LEFT JOIN case_timeline_case_summary cs ON cs.case_id = cited.case_id
JOIN citing_cases cc ON cc.cited_process = p.cited_process;
"""
