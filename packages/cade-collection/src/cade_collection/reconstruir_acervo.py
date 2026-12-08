"""Reconstrói os registros de negócio a partir das páginas já preservadas."""
import json

from cade_shared.http_models import HttpResponse
from .sei_parsing import parse_case_inventory


def reconstruir_acervo(acervo, catalog):
    cases = [json.loads(row[0]) for row in catalog.db.execute("SELECT metadata FROM cases")]
    conhecidos = {row[0] for row in acervo.db.execute("SELECT numero_processo FROM processos")}
    acervo.registrar_processos([case for case in cases if case["number"] not in conhecidos])
    reconstruidos = []
    for case in cases:
        existing = acervo.db.execute("SELECT autuacao_coletada FROM processos WHERE numero_processo=?",
                                     (case["number"],)).fetchone()
        if existing and existing[0]:
            continue
        snapshot = catalog.find_latest_snapshot("case/" + case["id"] + "/inventory")
        if snapshot is None:
            continue
        original = catalog.original_path(snapshot["sha256"])
        if not original.is_file():
            continue
        inventory = parse_case_inventory(HttpResponse(snapshot["url"], original, snapshot["media"]), case)
        acervo.registrar_autuacao(case, inventory)
        reconstruidos.extend(acervo.consultar_processos(numero=case["number"]))
    for processo in reconstruidos:
        for protocolo in processo["protocolos"]:
            snapshot = catalog.find_latest_snapshot(
                "case/" + "".join(c for c in processo["numero_processo"] if c.isdigit()) +
                "/document/" + protocolo["numero_protocolo"])
            if snapshot is not None and catalog.original_path(snapshot["sha256"]).is_file():
                acervo.registrar_original(processo["numero_processo"], protocolo["id_documento_sei"],
                                          catalog.original_path(snapshot["sha256"]))
        acervo.exportar_processo(processo["numero_processo"])
