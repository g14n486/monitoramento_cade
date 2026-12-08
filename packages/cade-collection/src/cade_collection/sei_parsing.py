import re
from urllib.parse import urljoin

from .autuacao import data_iso, ler_autuacao

from cade_shared.html_tree import HtmlTree, element_text, elements_with_class
from cade_shared.process_numbers import format_process_number, normalize_process_number


def parse_search_form(response):
    for form in HtmlTree(response.read()).root.iter("form"):
        fields = {}
        types = []
        case_types = []
        for control in form.iter():
            name = control.get("name")
            if not name or "disabled" in control.attrib:
                continue
            if control.tag == "select":
                options = list(control.iter("option"))
                selected = next((o for o in options if "selected" in o.attrib), None)
                if selected is None and options:
                    selected = options[0]
                fields[name] = selected.get("value", "") if selected is not None else ""
                if name == "selTipoProcedimentoPesquisa":
                    case_types = [{"codigo": o.get("value", ""), "tipo": element_text(o)}
                                  for o in options if o.get("value", "").isdigit()]
                    types = [option["codigo"] for option in case_types]
            elif control.tag == "input":
                kind = control.get("type", "text").lower()
                if kind == "checkbox" and name != "chkSinProcessos":
                    continue
                if kind == "radio" and "checked" not in control.attrib:
                    continue
                if kind == "submit" and name != "sbmPesquisar":
                    continue
                if kind in {"button", "image", "reset"}:
                    continue
                fields[name] = control.get("value", "")
        if {"txtProtocoloPesquisa", "chkSinProcessos"} <= fields.keys():
            return {"url": urljoin(response.url, form.get("action")), "fields": fields, "types": types, "case_types": case_types}
    raise ValueError("Formulário de pesquisa do SEI não reconhecido.")


def parse_search_results(response, expected_first):
    tree = HtmlTree(response.read()).root
    rows = list(tree.iter("tr"))
    cases = []
    for index, row in enumerate(rows):
        if "pesquisaTituloRegistro" not in row.get("class", "").split():
            continue
        link = next((a for a in row.iter("a") if "md_pesq_processo_exibir" in a.get("href", "")
                     and re.fullmatch(r"[\d./-]+", element_text(a))), None)
        if link is None:
            raise ValueError("Registro de pesquisa sem link público de processo.")
        number = element_text(link)
        metadata = rows[index + 1] if index + 1 < len(rows) else row
        unit = next(elements_with_class(metadata, "ancoraSigla"), None)
        date = re.search(r"Inclusão:\s*(\d{2}/\d{2}/\d{4})", element_text(metadata), re.I)
        cases.append(dict(number=number, id=normalize_process_number(number), url=urljoin(response.url, link.get("href")),
                          case_type=re.split(r"\s*n[º°]", element_text(row), maxsplit=1, flags=re.I)[0],
                          unit=element_text(unit) if unit is not None else "", included=date[1] if date else ""))
    if not cases and expected_first == 1 and next(elements_with_class(tree, "sem-resultado"), None) is not None:
        return {"cases": [], "next": "", "total": 0}
    bar = next(elements_with_class(tree, "pesquisaBarraD"), None)
    counter = element_text(bar) if bar is not None else ""
    span = re.search(r"Exibindo\s+(\d+)\s*-\s*(\d+)\s+de\s+(\d+)", counter, re.I)
    simple = re.search(r"(\d+)\s+resultado", counter, re.I)
    if span:
        first, last, total = map(int, span.groups())
    elif simple:
        total = int(simple[1])
        first, last = expected_first, total
    else:
        raise ValueError("Contagem de resultados ausente.")
    if not cases or first != expected_first or last - first + 1 != len(cases) or last > total:
        raise ValueError("Contagem da página diverge dos processos apresentados.")
    next_url = ""
    if last < total:
        href = next((a.get("href", "") for a in tree.iter("a") if element_text(a).lower() == "próxima"), "")
        js = re.fullmatch(r"""javascript:pagina\.ir\(['"]([^'"]+)['"]\);?""", href)
        if js:
            href = js[1]
        if not href or href.startswith("javascript:"):
            raise ValueError("Link para a próxima página ausente ou desconhecido.")
        next_url = urljoin(response.url, href)
    return {"cases": cases, "next": next_url, "total": total}


class InventoryMismatch(ValueError):
    """The case URL no longer presents the expected inventory."""


def parse_case_inventory(response, case):
    tree = HtmlTree(response.read()).root
    if format_process_number(case["id"]) not in element_text(tree) and case["number"] not in element_text(tree):
        raise InventoryMismatch("Inventário não identifica o processo solicitado.")
    if tree.find(".//table[@id='tblCabecalho']") is None:
        raise InventoryMismatch("Cabeçalho de autuação ausente.")
    table = tree.find(".//table[@id='tblDocumentos']")
    if table is None:
        raise InventoryMismatch("Tabela de documentos ausente.")
    documents = []
    protocols = []
    protocolos = []
    for row in table.iter("tr"):
        cells = row.findall("td")
        if not cells:
            continue
        if len(cells) >= 6 and re.fullmatch(r"\d{5}\.\d{6}/\d{4}-\d{2}", element_text(cells[1])):
            protocols.append([element_text(td) for td in cells])
            protocolos.append(dict(id_documento_sei=None, numero_protocolo=element_text(cells[1]),
                                    tipo=element_text(cells[2]), data_documento=data_iso(element_text(cells[3])),
                                    data_registro=data_iso(element_text(cells[4])), unidade=element_text(cells[5]),
                                    url=find_document_url(cells[1], response.url), acesso="processo_relacionado"))
            continue
        if len(cells) < 6 or not element_text(cells[1]).isdigit():
            raise ValueError("Linha de inventário não reconhecida.")
        url = find_document_url(cells[1], response.url)
        restricted = "restrit" in (element_text(row) + " " + " ".join(
            n.get("title", "") + n.get("alt", "") for n in row.iter())).lower()
        protocolos.append(dict(id_documento_sei=element_text(cells[1]), numero_protocolo=element_text(cells[1]),
                                tipo=element_text(cells[2]), data_documento=data_iso(element_text(cells[3])),
                                data_registro=data_iso(element_text(cells[4])), unidade=element_text(cells[5]),
                                url=url, acesso="publico" if url else ("restrito" if restricted else "sem_link")))
        documents.append(dict(sei=element_text(cells[1]), title=element_text(cells[2]), date=element_text(cells[3]),
                              unit=element_text(cells[5]), url=url, access="publico" if url else
                              ("restrito" if restricted else "sem_link")))
    if not documents and not protocols:
        raise ValueError("Inventário sem linhas de peças confirmadas.")
    events = tree.find(".//table[@id='tblHistorico']")
    if events is None:
        events = tree.find(".//table[@id='tblAndamentos']")
    movements = [] if events is None else [[element_text(td) for td in row.findall("td")]
                                           for row in events.iter("tr") if row.findall("td")]
    andamentos = [dict(data_hora=row[0], unidade=row[1], descricao=" ".join(row[2:]))
                  for row in movements if len(row) >= 3]
    return {"processo": ler_autuacao(tree, case, response.url), "protocolos": protocolos,
            "andamentos": andamentos, "documents": documents, "movements": movements, "protocols": protocols}


def find_document_url(row, base):
    for link in row.iter("a"):
        href = link.get("href", "")
        if href and not href.startswith(("#", "javascript:")):
            return urljoin(base, href)
        match = re.search(r"""['"]([^'"]*md_pesq_documento_consulta_externa\.php\?[^'"]+)['"]""",
                          link.get("onclick", "") + " " + href)
        if match:
            return urljoin(base, match[1])
    return ""


def detect_document_format(response):
    body = response.read(4096).lstrip()
    if body.startswith(b"%PDF-"):
        return {"format": "pdf"}
    if body.startswith(b"PK\x03\x04"):
        return {"format": "zip"}
    if body.startswith(b"<") and response.media in {"text/html", "application/xhtml+xml"}:
        return {"format": "html"}
    if body and response.media not in {"text/html", "application/pdf", "application/xhtml+xml"}:
        return {"format": response.media}
    raise ValueError("Documento vazio ou incompatível com o formato informado.")
