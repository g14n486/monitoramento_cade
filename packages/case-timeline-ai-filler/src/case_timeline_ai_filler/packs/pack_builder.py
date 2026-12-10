"""From the builder's rows still to fill to context packs (one row, one document, one pack), plus one citation dossier per cited process.

Reads the database; sends nothing anywhere.
"""

import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from cade_case_store.case_repository import CaseRepository
from case_timeline_builder.domain.dictionaries import Dictionaries
from cade_case_store.identifiers import normalize_process_number
from cade_case_store.models import StoredCase, StoredProtocol
from text_tools.text_matching import normalize_for_matching
from case_timeline_ai_filler.answers.answer_schemas import CHECK_VARIABLE, CITATION_VARIABLE, SCHEMAS, AnswerSchema, schema_for
from case_timeline_ai_filler.packs.check_packs import build_check_packs
from case_timeline_ai_filler.packs.citation_packs import build_citation_packs
from case_timeline_ai_filler.packs.context_pack import PackSource, build_pack
from case_timeline_ai_filler.packs.page_selection import DEFAULT_BUDGET_CHARS
from case_timeline_builder.extraction.term_pattern import term_pattern
from case_timeline_builder.events.state_as_of import state_as_of
from case_timeline_builder.extraction.case_documents import TextReader
from case_timeline_builder.extraction.document_text import OK
from case_timeline_builder.storage.entry_storage import list_rows
from case_timeline_builder.storage.extraction_storage import list_events
from case_timeline_builder.domain.timeline_entry import TO_FILL


@dataclass(frozen=True, slots=True)
class Skipped:
    case_number: str
    variable: str
    source_ref: str
    reason: str


@dataclass(frozen=True, slots=True)
class PackBatch:
    packs: tuple[dict[str, object], ...]
    skipped: tuple[Skipped, ...]


def build_packs(connection: sqlite3.Connection, dictionaries: Dictionaries, read_text: TextReader, *, normalized_number: str = "", variable: str = "",
                budget_chars: int = DEFAULT_BUDGET_CHARS) -> PackBatch:
    logic_hash = _latest_logic_hash(connection)
    if variable == CHECK_VARIABLE:  # asked for by name only: never part of the default export
        checks = build_check_packs(connection, read_text, normalized_number=normalized_number, logic_hash=logic_hash, budget_chars=budget_chars)
        return PackBatch(checks.packs, tuple(Skipped(u.case_number, CHECK_VARIABLE, u.item_key, u.reason) for u in checks.unread))
    if variable == CITATION_VARIABLE:
        return PackBatch(build_citation_packs(connection, normalized_number=normalized_number, logic_hash=logic_hash), ())
    schemas = (schema_for(variable),) if variable else SCHEMAS
    packs: list[dict[str, object]] = [] if variable else list(build_citation_packs(connection, normalized_number=normalized_number, logic_hash=logic_hash))
    skipped = []
    for schema in schemas:
        rows_by_case = _rows_to_fill(connection, schema.variable, normalized_number)
        for number, rows in rows_by_case.items():
            case = _stored_case(connection, number)
            context = _CaseContext(case, _party_names(connection, case.case_id), list_events(connection, normalized_number=case.normalized_number))
            for row in rows:
                source = _pack_source(context, schema, row, read_text, dictionaries, logic_hash, budget_chars)
                if isinstance(source, str):
                    skipped.append(Skipped(case.formatted_number, schema.variable, str(row["source_ref"]), source))
                else:
                    packs.append(build_pack(source))
    return PackBatch(tuple(packs), tuple(skipped))


@dataclass(frozen=True, slots=True)
class _CaseContext:
    case: StoredCase
    parties: tuple[str, ...]
    events: list[dict[str, object]]


def _pack_source(context: _CaseContext, schema: AnswerSchema, row: dict[str, object], read_text: TextReader, dictionaries: Dictionaries,
                 logic_hash: str, budget_chars: int) -> PackSource | str:
    protocol = _protocol_of(context.case, str(row["source_ref"]))
    if protocol is None:
        return "origem_nao_e_documento"
    if protocol.is_cancelled or not protocol.current_file_path:
        return "sem_arquivo_baixado"
    if _already_read_by_a_rule(context.events, schema, protocol.sei_document_id):
        return "ja_lido_por_regra"
    text = read_text(protocol)
    if text.status != OK:
        return f"texto_nao_lido:{text.status}"
    day = str(row["effective_date"])[:10]
    state = state_as_of([e for e in context.events if e["sei_document_id"] != protocol.sei_document_id], day) if day else {}
    if _already_proved_in_the_case(schema, state):
        return "caso_ja_provado_por_regra"
    return PackSource(schema, context.case.formatted_number, protocol.sei_document_id, protocol.document_type, str(row["document_kind"]), day,
                      protocol.current_file_sha256, str(row["source_ref"]), text.pages, context.parties, state, logic_hash,
                      _topic_pattern(schema, dictionaries, context.parties), budget_chars)


def _already_read_by_a_rule(events: list[dict[str, object]], schema: AnswerSchema, sei_document_id: str) -> bool:
    return any(e["sei_document_id"] == sei_document_id and e["event_type"] in schema.covered_by_events and not e["invalidated_by"] for e in events)


def _already_proved_in_the_case(schema: AnswerSchema, state: dict[str, object]) -> bool:
    """A rule already proved this attribute on a document before this one (by the strong evidence, not a mere request), so asking again only repeats it."""
    current = state.get(schema.state_attribute) if schema.state_attribute else None
    return isinstance(current, dict) and current.get("pelo_evento") in schema.covered_by_events


def _topic_pattern(schema: AnswerSchema, dictionaries: Dictionaries, parties: tuple[str, ...]):
    terms = [term for topic in dictionaries.topics if topic.subject in schema.topic_subjects for term in topic.terms]
    if schema.uses_party_names:
        terms += [name for name in parties if len(normalize_for_matching(name).split()) >= 2]
    return term_pattern(tuple(terms)) if terms else None


def _rows_to_fill(connection: sqlite3.Connection, variable: str, normalized_number: str) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in list_rows(connection, normalized_number=normalized_number, variable=variable, status=TO_FILL):
        if not row["invalidated_by"]:
            grouped[normalize_process_number(str(row["case_number"]))].append(row)
    return grouped


def _protocol_of(case: StoredCase, source_ref: str) -> StoredProtocol | None:
    return next((p for p in case.protocols if f"protocol:{p.protocol_number}" == source_ref), None)


def _stored_case(connection: sqlite3.Connection, normalized_number: str) -> StoredCase:
    return CaseRepository(connection).query_cases(normalized_number=normalized_number)[0]


def _party_names(connection: sqlite3.Connection, case_id: int) -> tuple[str, ...]:
    return tuple(r[0] for r in connection.execute("SELECT name FROM case_timeline_parties WHERE case_id = ? ORDER BY name", (case_id,)))


def _latest_logic_hash(connection: sqlite3.Connection) -> str:
    row = connection.execute("SELECT logic_hash FROM case_timeline_builds WHERE finished_at <> '' ORDER BY finished_at DESC LIMIT 1").fetchone()
    return row[0] if row else ""
