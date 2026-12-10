"""Blanks packs about one item a rule found in a document (a CNAE, an OAB, a mention of a consultancy) that it could not tie to a party.

The question says which items to ask about and how to ask; this module reads each document once, keeps the segments on
the item's page and the neighbouring pages that contain the item, with their neighbours, and makes the pack. The item is
stored under ``protocol:N#<item key>``: the document part decides when the answer is stale, the item part keeps two items
of the same document apart. Item keys come from the builder's stable keys (``observation_key``) or are made of the item's
own values, never of row ids, which every build rewrites.
"""

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass

from cade_case_store.case_repository import CaseRepository
from case_timeline_ai_filler.cloze.anchors import holds_anchor
from case_timeline_ai_filler.cloze.blanks import ClozeQuestion, ClozeSpec, PackTarget
from case_timeline_ai_filler.cloze.cloze_pack import build_cloze_pack
from case_timeline_ai_filler.cloze.protocols import ORIGINAL, ClozeProtocol
from case_timeline_ai_filler.cloze.segments import Segment, segment_pages, segments_around
from case_timeline_ai_filler.packs.case_protocols import ProtocolsByCase
from case_timeline_ai_filler.packs.check_packs import UnreadItem
from case_timeline_builder.extraction.case_documents import TextReader
from case_timeline_builder.extraction.document_text import OK

ITEM_SEPARATOR = "#"
MAX_SEGMENTS = 20
NEIGHBOUR_RADIUS = 2
NO_SEGMENT_WITH_THE_ITEM = "sem_trecho_com_o_item"


@dataclass(frozen=True, slots=True)
class ItemToAsk:
    normalized_number: str
    case_number: str
    document_ref: str
    page: int
    item_key: str
    spec: ClozeSpec


@dataclass(frozen=True, slots=True)
class ItemPackBatch:
    packs: tuple[dict[str, object], ...]
    unread: tuple[UnreadItem, ...]


def item_source_ref(document_ref: str, item_key: str) -> str:
    return f"{document_ref}{ITEM_SEPARATOR}{item_key}"


def build_item_packs(connection: sqlite3.Connection, read_text: TextReader, question: ClozeQuestion, items: Iterable[ItemToAsk],
                     logic_hash: str, cloze_protocol: ClozeProtocol = ORIGINAL) -> ItemPackBatch:
    protocols = ProtocolsByCase(CaseRepository(connection))
    packs, unread = [], []
    for item in items:
        protocol = protocols.of(item.normalized_number, item.document_ref)
        if protocol is None or protocol.is_cancelled or not protocol.current_file_path:
            unread.append(UnreadItem(item.case_number, item_source_ref(item.document_ref, item.item_key), "sem_arquivo_baixado"))
            continue
        text = read_text(protocol)
        segments = _segments_with_the_item(text.pages, item) if text.status == OK else ()
        if not segments:
            unread.append(UnreadItem(item.case_number, item_source_ref(item.document_ref, item.item_key), f"texto_nao_lido:{text.status}" if text.status != OK else NO_SEGMENT_WITH_THE_ITEM))
            continue
        target = PackTarget(item.case_number, item_source_ref(item.document_ref, item.item_key),
                            {"sei_document_id": protocol.sei_document_id, "title": protocol.document_type, "date": protocol.document_date,
                             "document_ref": item.document_ref, "pages_total": len(text.pages)},
                            protocol.current_file_sha256, logic_hash)
        packs.append(build_cloze_pack(question, target, item.spec, segments, cloze_protocol))
    return ItemPackBatch(tuple(packs), tuple(unread))


def _segments_with_the_item(pages: tuple[str, ...], item: ItemToAsk) -> tuple[Segment, ...]:
    near_pages = range(item.page - 1, item.page + 2)
    return segments_around(segment_pages(pages), lambda segment: segment.page in near_pages
                           and holds_anchor(segment.text, item.spec.anchors, item.spec.anchor_by_digits), NEIGHBOUR_RADIUS)[:MAX_SEGMENTS]
