"""Campos públicos da autuação e identificadores expostos pelo SEI."""
import re
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from cade_shared.html_tree import element_text
from cade_shared.process_numbers import format_process_number


def data_iso(value):
    match = re.search(r"\d{2}/\d{2}/\d{4}", value or "")
    if not match:
        return None
    return datetime.strptime(match[0], "%d/%m/%Y").date().isoformat()


def ler_interessados(element):
    pieces = []
    def append_text(node):
        pieces.append(node.text or "")
        for child in node:
            if child.tag in {"br", "li"}:
                pieces.append("\n")
            append_text(child)
            pieces.append(child.tail or "")
    append_text(element)
    return list(dict.fromkeys(" ".join(piece.split()) for piece in "".join(pieces).splitlines() if piece.strip()))


def ler_autuacao(tree, case, url):
    table = tree.find(".//table[@id='tblCabecalho']")
    processo = dict(numero_processo=format_process_number(case["id"]), id_sei=None,
                    tipo=None, data_registro=None, interessados=[], url=url)
    if table is not None:
        campos = {}
        for row in table.iter("tr"):
            cells = row.findall("td")
            if len(cells) == 2:
                campos[element_text(cells[0]).rstrip(":").strip().casefold()] = cells[1]
        if "tipo" in campos:
            processo["tipo"] = element_text(campos["tipo"])
        if "data de registro" in campos:
            processo["data_registro"] = data_iso(element_text(campos["data de registro"]))
        if "interessados" in campos:
            processo["interessados"] = ler_interessados(campos["interessados"])
    query = parse_qs(urlsplit(url).query)
    processo["id_sei"] = query.get("id_procedimento", [None])[0]
    for control in tree.iter("input"):
        if control.get("name", "").lower() in {"id_procedimento", "hdnidprocedimento"}:
            processo["id_sei"] = control.get("value") or processo["id_sei"]
    return processo
