"""Parser for SEI public case pages (autuação, protocol list, movements) and document sniffing."""

import hashlib
import re
from dataclasses import replace
from urllib.parse import parse_qs, urljoin, urlsplit
from xml.etree.ElementTree import Element

from sei_collector.errors import CasePageMismatchError, HtmlParseError, InvalidDocumentError
from text_tools.html_tree import COMMENT_ID_ATTRIBUTE, HtmlTree, element_text, elements_with_class
from sei_collector.portal.http_models import HttpResponse
from cade_case_store.identifiers import format_process_number, normalize_process_number
from cade_case_store.models import ParsedCasePage, ParsedMovement, ParsedProtocol, RelatedCaseRef
from sei_collector.portal.movement_analyzer import analyze_movements
from sei_collector.portal.sei_dates import parse_br_date, parse_br_datetime

RELATION_LINKED_ROW = "linked"
_PROCESS_NUMBER = re.compile(r"\d{5}\.\d{6}/\d{4}-\d{2}")
_RECORD_COUNT = re.compile(r"\((\d+) registros?\)")
_DOCUMENT_LINK = re.compile(r"""['"]([^'"]*md_pesq_documento_consulta_externa\.php\?[^'"]+)['"]""")
_CASE_ID_IN_SCRIPT = re.compile(r"idProcedimento=(\d+)")
_HEADER_FIELDS = {"tipo", "data de registro", "interessados", "especificação", "assuntos", "processo"}


def parse_case_page(page_url: str, body: bytes, expected_normalized_number: str, charset: str = "") -> ParsedCasePage:
    """Parse autuação, interested parties, protocols, and movements from a SEI case HTML page."""
    tree = HtmlTree(body, charset).root
    formatted = format_process_number(expected_normalized_number)
    header_table, docs_table = _require_case_tables(tree, formatted, expected_normalized_number)

    header = _read_header_fields(header_table)
    protocols = _parse_protocols(docs_table, page_url)
    movements = _parse_movements(tree)
    analysis = analyze_movements(movements)
    return ParsedCasePage(
        normalized_number=expected_normalized_number,
        formatted_number=formatted,
        sei_case_id=_extract_sei_case_id(tree, page_url),
        sei_type_label=_field_text(header, "tipo"),
        registration_date=parse_br_date(_field_text(header, "data de registro")),
        public_url=page_url,
        interested_parties=_extract_interested_parties(header["interessados"]) if "interessados" in header else (),
        protocols=tuple(
            _with_cancellation(protocol, analysis.cancelled_document_ids) for protocol in protocols
        ),
        movements=analysis.movements,
        specification=_field_text(header, "especificação"),
        subjects=_field_text(header, "assuntos"),
        attributes=tuple(
            (name, element_text(cell)) for name, cell in header.items() if name not in _HEADER_FIELDS
        ),
        related_cases=_merge_related_cases(_related_rows(protocols), analysis.related_cases),
        external_accesses=analysis.external_accesses,
        case_status=analysis.case_status,
    )


def _require_case_tables(tree: Element, formatted: str, normalized: str) -> tuple[Element, Element]:
    if formatted not in element_text(tree) and normalized not in element_text(tree):
        raise CasePageMismatchError("Página do caso não identifica o processo solicitado.")
    header_table = tree.find(".//table[@id='tblCabecalho']")
    if header_table is None:
        raise CasePageMismatchError("Cabeçalho de autuação ausente.")
    docs_table = tree.find(".//table[@id='tblDocumentos']")
    if docs_table is None:
        raise CasePageMismatchError("Tabela de documentos ausente.")
    return header_table, docs_table


def _read_header_fields(header_table: Element) -> dict[str, Element]:
    fields: dict[str, Element] = {}
    for row in header_table.iter("tr"):
        cells = row.findall("td")
        if len(cells) == 2:
            fields[element_text(cells[0]).rstrip(":").strip().casefold()] = cells[1]
    return fields


def _field_text(fields: dict[str, Element], name: str) -> str:
    return element_text(fields[name]) if name in fields else ""


def _extract_interested_parties(element: Element) -> tuple[str, ...]:
    pieces: list[str] = []

    def walk(node: Element) -> None:
        pieces.append(node.text or "")
        for child in node:
            if child.tag in {"br", "li"}:
                pieces.append("\n")
            walk(child)
            pieces.append(child.tail or "")

    walk(element)
    cleaned = [" ".join(part.split()) for part in "".join(pieces).splitlines() if part.strip()]
    return tuple(dict.fromkeys(cleaned))


def _extract_sei_case_id(tree: Element, page_url: str) -> str:
    for node in tree.iter():
        match = _CASE_ID_IN_SCRIPT.search(node.get("onclick", ""))
        if match:
            return match[1]
    return parse_qs(urlsplit(page_url).query).get("id_procedimento", [""])[0]


def _parse_protocols(docs_table: Element, base_url: str) -> tuple[ParsedProtocol, ...]:
    protocols: list[ParsedProtocol] = []
    for row in docs_table.iter("tr"):
        cells = row.findall("td")
        if cells:
            protocols.append(_parse_protocol_row(row, cells, len(protocols) + 1, base_url))
    _require_listed_count(docs_table, len(protocols), "protocolos")
    return tuple(protocols)


def _parse_protocol_row(row: Element, cells: list[Element], position: int, base_url: str) -> ParsedProtocol:
    if len(cells) < 6:
        raise HtmlParseError("Linha de protocolo não reconhecida na página do caso.")
    protocol_text = element_text(cells[1])
    is_related_case = _PROCESS_NUMBER.fullmatch(protocol_text) is not None
    if not is_related_case and not protocol_text.isdigit():
        raise HtmlParseError("Linha de protocolo não reconhecida na página do caso.")
    url = _find_document_url(cells[1], base_url)
    if is_related_case:
        access_status = "related_case"
    else:
        access_status = "public" if url else ("restricted" if _row_is_restricted(row) else "missing_url")
    unit_node = next(elements_with_class(cells[5], "ancoraSigla"), None)
    return ParsedProtocol(
        position=position,
        protocol_number=protocol_text,
        sei_document_id="" if is_related_case else protocol_text,
        document_type=element_text(cells[2]),
        document_date=parse_br_date(element_text(cells[3])),
        registration_date=parse_br_date(element_text(cells[4])),
        unit=element_text(cells[5]),
        unit_name=(unit_node.get("alt") or unit_node.get("title") or "") if unit_node is not None else "",
        access_status=access_status,
        public_url=url,
    )


def _require_listed_count(table: Element, parsed_count: int, label: str) -> None:
    """The caption states how many rows the portal lists; a mismatch means the layout drifted."""
    caption = next(table.iter("caption"), None)
    declared = _RECORD_COUNT.search(element_text(caption)) if caption is not None else None
    if declared and int(declared[1]) != parsed_count:
        raise HtmlParseError(f"A página declara {declared[1]} {label}, mas {parsed_count} foram lidos.")


def _row_is_restricted(row: Element) -> bool:
    combined = element_text(row) + " " + " ".join(f"{node.get('title', '')} {node.get('alt', '')}" for node in row.iter())
    return "restrit" in combined.lower()


def _find_document_url(cell: Element, base_url: str) -> str:
    for link in cell.iter("a"):
        href = link.get("href", "")
        if href and not href.startswith(("#", "javascript:")):
            return urljoin(base_url, href)
        match = _DOCUMENT_LINK.search(f"{link.get('onclick', '')} {href}")
        if match:
            return urljoin(base_url, match[1])
    return ""


def _with_cancellation(protocol: ParsedProtocol, cancelled_ids: frozenset[str]) -> ParsedProtocol:
    if protocol.sei_document_id and protocol.sei_document_id in cancelled_ids:
        return replace(protocol, is_cancelled=True)
    return protocol


def _related_rows(protocols: tuple[ParsedProtocol, ...]) -> tuple[RelatedCaseRef, ...]:
    return tuple(
        RelatedCaseRef(
            normalized_number=normalize_process_number(p.protocol_number),
            formatted_number=p.protocol_number,
            relation_type=RELATION_LINKED_ROW,
            public_url=p.public_url,
        )
        for p in protocols
        if p.access_status == "related_case"
    )


def _merge_related_cases(*groups: tuple[RelatedCaseRef, ...]) -> tuple[RelatedCaseRef, ...]:
    return tuple(dict.fromkeys(ref for group in groups for ref in group))


def _parse_movements(tree: Element) -> tuple[ParsedMovement, ...]:
    table = tree.find(".//table[@id='tblHistorico']")
    if table is None:
        table = tree.find(".//table[@id='tblAndamentos']")
    if table is None:
        return ()
    movements: list[ParsedMovement] = []
    for row in table.iter("tr"):
        cells = row.findall("td")
        if len(cells) >= 3:
            movements.append(_parse_movement_row(row, cells, order=len(movements)))
    _require_listed_count(table, len(movements), "andamentos")
    return tuple(movements)


def _parse_movement_row(row: Element, cells: list[Element], order: int) -> ParsedMovement:
    occurred_at = parse_br_datetime(element_text(cells[0]))
    unit = element_text(cells[1])
    description = " ".join(element_text(cell) for cell in cells[2:])
    unit_node = next(elements_with_class(cells[1], "ancoraSigla"), None)
    return ParsedMovement(
        movement_order=order,
        sei_movement_id=row.get(COMMENT_ID_ATTRIBUTE) or _fallback_movement_id(occurred_at, unit, description),
        occurred_at=occurred_at,
        unit=unit,
        unit_name=(unit_node.get("alt") or unit_node.get("title") or "") if unit_node is not None else "",
        description=description,
    )


def _fallback_movement_id(occurred_at: str, unit: str, description: str) -> str:
    digest = hashlib.sha1(f"{occurred_at}|{unit}|{description}".encode()).hexdigest()
    return f"h-{digest[:16]}"


def detect_document_format(response: HttpResponse) -> str:
    """Validate downloaded bytes against expected document formats and return short format name."""
    prefix = response.read(4096).lstrip()
    if prefix.startswith(b"%PDF-"):
        return "pdf"
    if prefix.startswith(b"PK\x03\x04"):
        return "zip"
    if prefix.startswith(b"<") and response.media in {"text/html", "application/xhtml+xml"}:
        return "html"
    if prefix and response.media not in {"text/html", "application/pdf", "application/xhtml+xml"}:
        return response.media.split("/")[-1][:16] or "bin"
    raise InvalidDocumentError("Documento vazio ou incompatível com o formato informado.")
