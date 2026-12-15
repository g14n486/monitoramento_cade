"""Parsers for the SEI public search form and paginated results."""

import re
from dataclasses import dataclass
from urllib.parse import urljoin
from xml.etree.ElementTree import Element

from sei_collector.errors import HtmlParseError
from text_tools.html_tree import HtmlTree, element_text, elements_with_class
from cade_case_store.identifiers import normalize_process_number
from cade_case_store.models import DiscoveredCase
from sei_collector.portal.sei_dates import parse_br_date


@dataclass(frozen=True, slots=True)
class SeiCaseTypeOption:
    code: str
    label: str


@dataclass(frozen=True, slots=True)
class ParsedSearchForm:
    action_url: str
    fields: dict[str, str]
    case_types: tuple[SeiCaseTypeOption, ...]


@dataclass(frozen=True, slots=True)
class ParsedSearchResultsPage:
    cases: tuple[DiscoveredCase, ...]
    next_url: str
    total: int


def parse_search_form(base_url: str, body: bytes, charset: str = "") -> ParsedSearchForm:
    """Parse the SEI public search form and its available process type options."""
    for form in HtmlTree(body, charset).root.iter("form"):
        fields: dict[str, str] = {}
        case_types: list[SeiCaseTypeOption] = []
        for control in form.iter():
            name = control.get("name")
            if not name or "disabled" in control.attrib:
                continue
            if control.tag == "select":
                fields[name] = _selected_option_value(control)
                if name == "selTipoProcedimentoPesquisa":
                    case_types = _extract_case_types(control)
            elif control.tag == "input":
                value = _extract_input_value(control, name)
                if value is not None:
                    fields[name] = value
        if {"txtProtocoloPesquisa", "chkSinProcessos"} <= fields.keys():
            action = urljoin(base_url, form.get("action") or "")
            return ParsedSearchForm(action_url=action, fields=fields, case_types=tuple(case_types))
    raise HtmlParseError("Formulário de pesquisa do SEI não reconhecido.")


def _selected_option_value(select_element: Element) -> str:
    options = list(select_element.iter("option"))
    selected = next((o for o in options if "selected" in o.attrib), None)
    if selected is None and options:
        selected = options[0]
    return selected.get("value", "") if selected is not None else ""


def _extract_case_types(select_element: Element) -> list[SeiCaseTypeOption]:
    return [
        SeiCaseTypeOption(code=option.get("value", ""), label=element_text(option))
        for option in select_element.iter("option")
        if option.get("value", "").isdigit()
    ]


def _extract_input_value(control: Element, name: str) -> str | None:
    kind = control.get("type", "text").lower()
    if kind == "checkbox" and name != "chkSinProcessos":
        return None
    if kind == "radio" and "checked" not in control.attrib:
        return None
    if kind == "submit" and name != "sbmPesquisar":
        return None
    if kind in {"button", "image", "reset"}:
        return None
    return control.get("value", "")


def parse_search_results_page(
    page_url: str,
    body: bytes,
    *,
    expected_first: int,
    sei_type_code: str = "",
    charset: str = "",
) -> ParsedSearchResultsPage:
    """Parse one page of SEI search results and validate result counts."""
    tree = HtmlTree(body, charset).root
    rows = list(tree.iter("tr"))
    cases = [
        _parse_result_row(row, _record_rows_after(rows, index), page_url, sei_type_code)
        for index, row in enumerate(rows)
        if _is_record_title_row(row)
    ]

    if not cases and expected_first == 1 and next(elements_with_class(tree, "sem-resultado"), None) is not None:
        return ParsedSearchResultsPage(cases=(), next_url="", total=0)

    first, last, total = _parse_result_counter(tree, expected_first)
    if not cases or first != expected_first or last - first + 1 != len(cases) or last > total:
        raise HtmlParseError("Contagem da página diverge dos processos apresentados.")

    next_url = _extract_next_page_url(tree, page_url) if last < total else ""
    return ParsedSearchResultsPage(cases=tuple(cases), next_url=next_url, total=total)


def _is_record_title_row(row: Element) -> bool:
    return "pesquisaTituloRegistro" in row.get("class", "").split()


def _record_rows_after(rows: list[Element], title_index: int) -> list[Element]:
    """Rows that belong to one result record: from its title row up to the next title row."""
    following = rows[title_index + 1 :]
    next_title = next((i for i, row in enumerate(following) if _is_record_title_row(row)), len(following))
    return following[:next_title]


def _parse_result_row(
    row: Element,
    record_rows: list[Element],
    page_url: str,
    sei_type_code: str,
) -> DiscoveredCase:
    link = next(
        (
            a
            for a in row.iter("a")
            if "md_pesq_processo_exibir" in a.get("href", "") and re.fullmatch(r"[\d./-]+", element_text(a))
        ),
        None,
    )
    if link is None:
        raise HtmlParseError("Registro de pesquisa sem link público de processo.")
    formatted = element_text(link)
    metadata = next((r for r in record_rows if next(elements_with_class(r, "ancoraSigla"), None) is not None), None)
    unit_node = next(elements_with_class(metadata, "ancoraSigla"), None) if metadata is not None else None
    inclusion = re.search(r"Inclusão:\s*(\d{2}/\d{2}/\d{4})", element_text(metadata), re.I) if metadata is not None else None
    type_label = re.split(r"\s*n[º°]", element_text(row), maxsplit=1, flags=re.I)[0]
    return DiscoveredCase(
        normalized_number=normalize_process_number(formatted),
        formatted_number=formatted,
        public_url=urljoin(page_url, link.get("href", "")),
        sei_type_code=sei_type_code,
        sei_type_label=type_label,
        inclusion_date=parse_br_date(inclusion[1]) if inclusion else "",
        unit=element_text(unit_node) if unit_node is not None else "",
        unit_name=(unit_node.get("alt") or unit_node.get("title") or "") if unit_node is not None else "",
        search_url=page_url,
    )


def _parse_result_counter(tree: Element, expected_first: int) -> tuple[int, int, int]:
    bar = next(elements_with_class(tree, "pesquisaBarraD"), None)
    counter = element_text(bar) if bar is not None else ""
    span = re.search(r"Exibindo\s+(\d+)\s*-\s*(\d+)\s+de\s+(\d+)", counter, re.I)
    if span:
        return int(span[1]), int(span[2]), int(span[3])
    simple = re.search(r"(\d+)\s+resultado", counter, re.I)
    if simple:
        total = int(simple[1])
        return expected_first, total, total
    raise HtmlParseError("Contagem de resultados ausente.")


def _extract_next_page_url(tree: Element, page_url: str) -> str:
    href = next((a.get("href", "") for a in tree.iter("a") if element_text(a).lower() == "próxima"), "")
    js_match = re.fullmatch(r"""javascript:pagina\.ir\(['"]([^'"]+)['"]\);?""", href)
    if js_match:
        href = js_match[1]
    if not href or href.startswith("javascript:"):
        raise HtmlParseError("Link para a próxima página ausente ou desconhecido.")
    return urljoin(page_url, href)
