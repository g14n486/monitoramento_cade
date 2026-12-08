import json

from contextlib import closing
from urllib.error import HTTPError

from . import sei_parsing
from cade_shared.process_numbers import format_process_number, normalize_process_number
from cade_shared.http_models import HttpRequest
from .snapshot_capture import SnapshotCapture
from .exceptions import SourcePaused


class SeiCaseCollection:
    def __init__(self, evidence_repository, sei_session, search_url, observation, inventory_hours=24, revisit=False, acervo=None):
        self.acervo = acervo
        self.evidence_repository = evidence_repository
        self.sei_session = sei_session
        self.search_url = search_url
        self.observation = observation
        self.inventory_age = inventory_hours * 3600
        self.revisit = revisit
        self.snapshots = SnapshotCapture(evidence_repository, sei_session, observation)

    def listar_tipos_processos(self):
        return self.ler_formulario()["case_types"]

    def ler_formulario(self):
        with closing(self.sei_session.fetch(HttpRequest(self.search_url))) as response:
            return sei_parsing.parse_search_form(response)

    def preparar_pesquisa(self, filters):
        form = self.ler_formulario()
        case_type = filters["selTipoProcedimentoPesquisa"]
        if case_type and case_type not in form["types"]:
            raise ValueError(f"Tipo {case_type} ausente do formulário.")
        fields = form["fields"] | filters
        if filters["txtDataInicio"]:
            fields["rdoData"] = "0"
        return HttpRequest(form["url"], fields)

    def coletar_autuacao(self, case):
        inventory = self.read_inventory(case)
        if self.acervo is not None:
            self.acervo.registrar_autuacao(case, inventory)
        return inventory

    def discover_cases(self, case_type="", start="", end="", number=""):
        filters = dict(selTipoProcedimentoPesquisa=case_type, txtDataInicio=start,
                       txtDataFim=end, txtProtocoloPesquisa=number)
        scope = "search/" + "/".join((case_type, start, end, number))
        self.evidence_repository.record_coverage(self.observation, scope, "incompleta")
        try:
            found = self.collect_search_pages(scope, filters)
        except (OSError, ValueError) as exc:
            self.evidence_repository.record_coverage(self.observation, scope, "incompleta", str(exc))
            raise
        self.evidence_repository.record_coverage(self.observation, scope, "completa" if found else "vazia_confirmada")
        return found

    def collect_search_pages(self, scope, filters):
        self.sei_session.session(self.observation + "/" + scope)
        case_type = filters["selTipoProcedimentoPesquisa"]
        request = None
        first = 1
        found = {}
        expected_total = None
        while True:
            def parse_page(response):
                page = sei_parsing.parse_search_results(response, first)
                if expected_total is not None and page["total"] != expected_total:
                    raise ValueError("Total de resultados mudou durante a paginação.")
                ids = [case["id"] for case in page["cases"]]
                if ids and all(number in found for number in ids):
                    raise ValueError("Página de processos repetida.")
                return page

            item = f"{scope}/page/{first}"
            checkpoint = self.evidence_repository.ler_resultado_pesquisa(self.observation, item)
            if checkpoint is None:
                request = request or self.preparar_pesquisa(filters)
                with closing(self.sei_session.fetch(request)) as response:
                    page = parse_page(response)
                for case in page["cases"]:
                    case.update(codigo_tipo=case_type, url_pesquisa=request.url, pagina_pesquisa=first)
                self.evidence_repository.salvar_resultado_pesquisa(self.observation, item, page)
            else:
                page = checkpoint
            if self.acervo is not None:
                self.acervo.registrar_processos(page["cases"])
            found.update((case["id"], case) for case in page["cases"])
            if not page["next"]:
                return list(found.values())
            expected_total = page["total"]
            first += len(page["cases"])
            request = HttpRequest(page["next"])

    def find_case_by_number(self, number, *, search=False):
        number_id = normalize_process_number(number)
        row = self.evidence_repository.db.execute("SELECT metadata FROM cases WHERE number_id=?", (number_id,)).fetchone()
        if row and not search:
            return json.loads(row[0])
        for case in self.discover_cases(number=format_process_number(number_id)):
            if case["id"] == number_id:
                return case
        raise ValueError(f"Processo não encontrado na pesquisa pública: {number}")

    def read_inventory(self, case):
        item = "case/" + case["id"] + "/inventory"

        def fetch(record):
            return self.snapshots.capture_snapshot(item, HttpRequest(record["url"]), lambda response: sei_parsing.parse_case_inventory(response, record),
                                 max_age=0 if self.revisit else self.inventory_age)

        try:
            return fetch(case)
        except SourcePaused:
            raise
        except HTTPError as exc:
            exc.close()
            if exc.code not in {404, 410}:
                raise
        except sei_parsing.InventoryMismatch:
            pass
        refreshed = self.find_case_by_number(case["number"], search=True)
        if refreshed["url"] == case["url"]:
            raise ValueError("O SEI ainda apresenta um link de inventário inválido.")
        return fetch(refreshed)

    def collect_case(self, case):
        scope = "case/" + case["id"]
        self.evidence_repository.record_coverage(self.observation, scope, "incompleta")
        try:
            inventory = self.coletar_autuacao(case)
            failures = []
            for piece in inventory["documents"]:
                if piece["access"] == "restrito":
                    continue
                if not piece["url"]:
                    failures.append(f'{piece["sei"]}: peça sem link ou restrição explícita')
                    continue
                try:
                    self.capture_piece(scope, piece)
                except SourcePaused:
                    raise
                except (OSError, ValueError) as exc:
                    failures.append(f'{piece["sei"]}: {exc}')
            if failures:
                raise ValueError(" | ".join(failures))
        except (OSError, ValueError) as exc:
            self.evidence_repository.record_coverage(self.observation, scope, "incompleta", str(exc))
            if self.acervo is not None:
                self.acervo.exportar_processo(case["number"])
            raise
        if self.acervo is not None:
            self.acervo.exportar_processo(case["number"])
        self.evidence_repository.record_coverage(self.observation, scope, "completa")

    def capture_piece(self, scope, piece):
        item = f'{scope}/document/{piece["sei"]}'
        previous = self.evidence_repository.find_latest_snapshot(item)
        unchanged = previous and json.loads(previous["parsed"]).get("metadata") == piece
        self.snapshots.capture_snapshot(item, HttpRequest(piece["url"]), lambda response: sei_parsing.detect_document_format(response) | {"metadata": piece},
                      max_age=float("inf") if unchanged and not self.revisit else 0)
        if self.acervo is not None:
            snapshot = self.evidence_repository.find_snapshot(self.observation, item)
            self.acervo.registrar_original(format_process_number(scope.split("/")[1]), piece["sei"],
                                           self.evidence_repository.original_path(snapshot["sha256"]))

