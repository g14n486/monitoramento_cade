import tempfile
import unittest
from pathlib import Path

from cade_collection.acervo_processos import AcervoProcessos
from cade_collection.sei_parsing import parse_case_inventory
from cade_shared.http_models import HttpResponse
from test_collection import NUMBER, INVENTORY, CASE

AUTUACAO = f"""<input name="id_procedimento" value="9001">
<table id="tblCabecalho">
<tr><th colspan="2">Autuação</th></tr>
<tr><td>Processo:</td><td>{NUMBER}</td></tr>
<tr><td>Tipo:</td><td>Finalístico: Ato de Concentração Sumário</td></tr>
<tr><td>Data de Registro:</td><td>02/12/2026</td></tr>
<tr><td>Interessados:</td><td>Empresa Alfa<br>Empresa Beta &amp; Filhos</td></tr>
</table>"""


class ProcessosTests(unittest.TestCase):
    def test_autuacao_and_all_protocol_rows_are_structured(self):
        response = HttpResponse("https://sei.cade.gov.br" + CASE, (AUTUACAO + INVENTORY[INVENTORY.index("<h1>"):]).encode(), "text/html")
        parsed = parse_case_inventory(response, {"number": NUMBER, "id": "08700001234202612"})
        self.assertEqual(parsed["processo"]["id_sei"], "9001")
        self.assertEqual(parsed["processo"]["data_registro"], "2026-12-02")
        self.assertEqual(parsed["processo"]["interessados"], ["Empresa Alfa", "Empresa Beta & Filhos"])
        self.assertEqual([row["id_documento_sei"] for row in parsed["protocolos"]], ["123", "124"])
        self.assertEqual(parsed["protocolos"][1]["acesso"], "restrito")

    def test_acervo_can_filter_by_interested_party_type_and_registration_date(self):
        with tempfile.TemporaryDirectory() as directory:
            acervo = AcervoProcessos(Path(directory))
            self.addCleanup(acervo.close)
            response = HttpResponse("https://sei.cade.gov.br" + CASE, (AUTUACAO + INVENTORY[INVENTORY.index("<h1>"):]).encode(), "text/html")
            case = {"number": NUMBER, "id": "08700001234202612", "url": response.url}
            parsed = parse_case_inventory(response, case)
            acervo.registrar_autuacao(case, parsed)
            acervo.registrar_autuacao(case, parsed)
            found = acervo.consultar_processos(interessado="Beta", tipo="Sumário", inicio="2026-12-01")
            tables = acervo.db.execute("SELECT name FROM sqlite_schema WHERE type='table'").fetchall()
            self.assertEqual([row[0] for row in tables], ["processos"])
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["numero_processo"], NUMBER)
            self.assertEqual(len(found[0]["protocolos"]), 2)
            self.assertEqual(acervo.consultar_processos(interessado="Ausente"), [])
