"""Check packs: one per thing a rule extracted (``v_case_timeline_checkable_items``), so a model or a person reads it in its context.

The pack shows the page the rule read and its neighbours, and says what the rule concluded; it does not show the
automatic context checks, so the reading is independent of them. The answer is a verdict (confirma, contesta,
incerto) with a literal quote, checked like any other answer. The proposal is stored against the item's key: it
goes stale when the item is no longer extracted or its document changed.
"""

import hashlib
import sqlite3
from dataclasses import dataclass

from cade_case_store.case_repository import CaseRepository
from cade_case_store.models import StoredProtocol
from case_timeline_ai_filler.answers.answer_schemas import CHECK_SCHEMA, CHECK_VARIABLE
from case_timeline_ai_filler.packs.page_selection import DEFAULT_BUDGET_CHARS
from case_timeline_builder.extraction.case_documents import TextReader
from case_timeline_builder.extraction.document_text import OK
from case_timeline_builder.extraction.redaction import redact_email_users

CHECK_PROMPT_VERSION = "k1"
CHECK_INSTRUCTIONS = (
    "Responda somente com o que as páginas abaixo dizem, sem usar conhecimento externo. Devolva um JSON "
    "{\"answer\": {\"veredito\": ...}, \"quote\": \"trecho literal\", \"page\": N}: o veredito é um dos permitidos em answer_schema e o trecho, "
    "copiado sem alteração da página N, é o que mostra por que o documento confirma ou contesta. Se as páginas não bastam, use incerto, com o trecho "
    "mais próximo. Não responda datas, números de documento SEI nem páginas como valores."
)
NEIGHBOUR_PAGES = 1

_ITEMS_SQL = """
SELECT i.*, c.formatted_number, c.normalized_number, d.sei_document_id, d.title, d.document_kind, d.document_date
FROM v_case_timeline_checkable_items i JOIN cases c USING (case_id)
JOIN case_timeline_documents d ON d.case_id = i.case_id AND d.source_ref = i.document_ref
WHERE (? = '' OR c.normalized_number = ?) ORDER BY c.normalized_number, d.sei_document_id, i.page, i.item_kind, i.item_key
"""


@dataclass(frozen=True, slots=True)
class UnreadItem:
    case_number: str
    item_key: str
    reason: str


@dataclass(frozen=True, slots=True)
class CheckPackBatch:
    packs: tuple[dict[str, object], ...]
    unread: tuple[UnreadItem, ...]


def build_check_packs(connection: sqlite3.Connection, read_text: TextReader, *, normalized_number: str = "", logic_hash: str = "",
                      budget_chars: int = DEFAULT_BUDGET_CHARS) -> CheckPackBatch:
    """A pack per item whose document has text; the others, with the reason."""
    protocols = _ProtocolsByCase(CaseRepository(connection))
    packs, unread = [], []
    for row in connection.execute(_ITEMS_SQL, (normalized_number, normalized_number)).fetchall():
        item = dict(row)
        protocol = protocols.of(str(item["normalized_number"]), str(item["document_ref"]))
        if protocol is None or protocol.is_cancelled or not protocol.current_file_path:
            unread.append(UnreadItem(str(item["formatted_number"]), str(item["item_key"]), "sem_arquivo_baixado"))
            continue
        text = read_text(protocol)
        if text.status != OK:
            unread.append(UnreadItem(str(item["formatted_number"]), str(item["item_key"]), f"texto_nao_lido:{text.status}"))
            continue
        packs.append(_pack(item, protocol.current_file_sha256, text.pages, logic_hash, budget_chars))
    return CheckPackBatch(tuple(packs), tuple(unread))


class _ProtocolsByCase:
    """The documents of each case, loaded once per case (a case has many items)."""

    def __init__(self, repository: CaseRepository) -> None:
        self._repository = repository
        self._by_case: dict[str, dict[str, StoredProtocol]] = {}

    def of(self, normalized_number: str, document_ref: str) -> StoredProtocol | None:
        if normalized_number not in self._by_case:
            (case,) = self._repository.query_cases(normalized_number=normalized_number)
            self._by_case[normalized_number] = {f"protocol:{p.protocol_number}": p for p in case.protocols}
        return self._by_case[normalized_number].get(document_ref)


def describe_item(item: dict[str, object]) -> str:
    if item["item_kind"] == "observacao":
        return f"CNAE {item['value']} é atividade de {item['subject']}"
    field = f"{item['field']} = {item['value']}" if item["field"] else "sem valor"
    return f"{item['item_type']}: {field}"


def _pack(item: dict[str, object], sha256: str, pages: tuple[str, ...], logic_hash: str, budget_chars: int) -> dict[str, object]:
    shown = _pages_around(pages, int(item["page"]), budget_chars)  # type: ignore[arg-type]
    return {
        "pack_id": check_pack_id(str(item["formatted_number"]), str(item["item_key"]), sha256, budget_chars),
        "prompt_version": CHECK_PROMPT_VERSION,
        "instructions": CHECK_INSTRUCTIONS,
        "variable": CHECK_VARIABLE,
        "question": CHECK_SCHEMA.question,
        "answer_schema": CHECK_SCHEMA.describe(),
        "case": {"number": item["formatted_number"]},
        "document": {"sei_document_id": item["sei_document_id"], "title": item["title"], "kind": item["document_kind"], "date": item["document_date"],
                     "source_ref": item["item_key"], "document_ref": item["document_ref"], "sha256": sha256, "pages_total": len(pages)},
        "conferir": {"tipo": item["item_kind"], "o_que": describe_item(item), "pagina": item["page"], "trecho": redact_email_users(str(item["passage"])),
                     "regra": item["rule"]},
        "builder_logic_hash": logic_hash,
        "pages": [{"page": number, "text": redact_email_users(pages[number - 1])} for number in shown],
        "truncated": len(shown) < min(len(pages), 2 * NEIGHBOUR_PAGES + 1),
    }


def _pages_around(pages: tuple[str, ...], page: int, budget_chars: int) -> list[int]:
    """The page the rule read, then its neighbours while they fit the budget."""
    chosen = [page]
    for neighbour in (page - NEIGHBOUR_PAGES, page + NEIGHBOUR_PAGES):
        if 1 <= neighbour <= len(pages) and sum(len(pages[n - 1]) for n in chosen) + len(pages[neighbour - 1]) <= budget_chars:
            chosen.append(neighbour)
    return sorted(chosen)


def check_pack_id(case_number: str, item_key: str, sha256: str, budget_chars: int) -> str:
    """Changes with the item (its key names rule, page and value), the document or the prompt; not with unrelated builder logic."""
    key = "|".join((case_number, CHECK_VARIABLE, item_key, sha256, CHECK_PROMPT_VERSION, str(budget_chars)))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
