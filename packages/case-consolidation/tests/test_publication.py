"""``publish``: the file the dashboard downloads, built from the consolidated base only.

The database holds what the dashboard shows first (``report``, ``cases`` with the columns it filters on, ``case_tags``); the
dossier of each case (documents and timeline) is a file of its own, so the browser never parses a JSON to filter, never builds
a timeline itself, and downloads a dossier only when it opens.
"""

import json
import sqlite3
import tempfile
import unittest
import zlib
from pathlib import Path

from case_consolidation.publication.archive import ARCHIVE_CONTRACT, write_archive
from case_consolidation.publication.text import redact_movement, search_text
from test_consolidation import PROCESS, ConsolidationTestCase
from test_painel import MOVEMENTS


class SearchTextTests(unittest.TestCase):
    def test_search_text_normalizes_as_the_dashboard_does_and_keeps_the_number_searchable(self) -> None:
        self.assertEqual(search_text("08700.000001/2026-01", "Ação São João S.A."), "08700 000001 2026 01 08700000001202601 acao sao joao s a")

    def test_the_login_of_who_signed_is_left_out(self) -> None:
        self.assertEqual(redact_movement("Assinado Documento 0210947 (Nota Técnica 24) por fulano.tal"), "Assinado Documento 0210947 (Nota Técnica 24)")

    def test_the_name_and_e_mail_of_who_got_external_access_are_left_out(self) -> None:
        self.assertEqual(redact_movement("Disponibilizado acesso externo para Fulana de Tal (fulana@banca.com.br) até 19/10/2034 (5000 dias)."),
                         "Disponibilizado acesso externo até 19/10/2034 (5000 dias).")

    def test_any_other_e_mail_is_left_out(self) -> None:
        self.assertEqual(redact_movement("Resposta enviada a contato@empresa.com.br"), "Resposta enviada a [e-mail omitido]")


class ArchiveTestCase(ConsolidationTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.rebuild_after(*MOVEMENTS)
        self.archive_path = Path(tempfile.mkdtemp()) / "archive.db"
        self.archive_summary = write_archive(self.target, self.archive_path, extracted_on="2026-12-10")
        self.archive = sqlite3.connect(self.archive_path)
        self.addCleanup(self.archive.close)

    def record(self, number: str) -> dict:
        return json.loads(self.archive.execute("SELECT record FROM cases WHERE number = ?", (number,)).fetchone()[0])

    def section(self, name: str) -> dict:
        return {label: json.loads(value) for label, value in self.archive.execute("SELECT label, value FROM report WHERE section = ? ORDER BY ordinal", (name,))}


class ArchiveContractTests(ArchiveTestCase):
    def test_the_database_is_one_file_without_journal_left_behind_beside_the_dossier_folder(self) -> None:
        self.assertEqual(sorted(p.name for p in self.archive_path.parent.iterdir()), ["archive.db", "dossies"])
        self.assertEqual(self.archive.execute("PRAGMA journal_mode").fetchone()[0], "delete")

    def test_the_file_says_which_contract_it_follows_and_when_the_data_was_collected(self) -> None:
        meta = dict(self.archive.execute("SELECT key, value FROM meta"))
        self.assertEqual((meta["contrato"], meta["data_extracao"]), (ARCHIVE_CONTRACT, "2026-12-10"))

    def test_the_columns_the_dashboard_filters_on_are_real_columns(self) -> None:
        row = self.archive.execute("SELECT year, classe, rito, situacao, declarado_complexo, com_parecer_economico, tem_terceiro_interessado, dee"
                                   " FROM cases WHERE number = ?", (PROCESS,)).fetchone()
        self.assertEqual(row, (2026, "ac", "ordinario", "em_tramitacao", 1, 1, None, 0))

    def test_lists_are_tags_one_per_row(self) -> None:
        tags = self.archive.execute("SELECT kind, value FROM case_tags WHERE number = ? ORDER BY kind, value", (PROCESS,)).fetchall()
        self.assertEqual(tags, [("consultoria", "LCA Consultores"), ("consultoria", "Outra Consultoria"), ("escritorio", "Banca Exemplo"),
                                ("setor", "Artes, cultura, esporte e recreação")])

    def test_the_case_record_has_the_fields_of_a_case_row_and_null_where_nothing_says(self) -> None:
        record = self.record(PROCESS)
        self.assertEqual((record["classe"], record["status"], record["duracao_dias"], record["no_prazo"], record["resumo"], record["indexed_documents"]),
                         ("ac", "Em tramitação", None, None, None, 3))
        self.assertEqual(record["partes"], ["Empresa A", "Empresa B"])

    def test_the_search_column_holds_the_number_and_the_parties(self) -> None:
        search = self.archive.execute("SELECT search FROM cases WHERE number = ?", (PROCESS,)).fetchone()[0]
        self.assertIn("08700 000001 2026 01 08700000001202601", search)
        self.assertIn("empresa a", search)


class ArchiveDossierTests(ArchiveTestCase):
    """The dossier of a case is a file of its own, fetched only when the dossier opens: the database the dashboard downloads first stays small."""

    def dossier(self) -> dict:
        return json.loads(zlib.decompress((self.archive_path.parent / self.record(PROCESS)["dossie"]).read_bytes()))

    def test_each_case_names_its_dossier_file(self) -> None:
        self.assertEqual(self.record(PROCESS)["dossie"], "dossies/08700000001202601.bin")

    def test_documents_come_with_their_category_label(self) -> None:
        self.assertEqual([(d["sei"], d["category"]) for d in self.dossier()["documentos"]],
                         [("10", "Manifestação das partes"), ("11", "Parecer"), ("12", "Não classificado")])

    def test_the_timeline_carries_the_real_movements_newest_first_and_the_dated_stages(self) -> None:
        dossier = self.dossier()
        self.assertEqual([a["data"] for a in dossier["andamentos"]], ["2026-03-03T08:00:00", "2026-01-10T10:00:00", "2026-01-10T09:00:00"])
        stages = dossier["etapas"]
        self.assertEqual((stages[0]["title"], stages[0]["date"], stages[0]["status"]), ("Autuação", "2026-01-10", "alcancada"))
        self.assertEqual((stages[1]["title"], stages[1]["date"], stages[1]["status"]), ("Edital publicado", None, "sem_registro"))

    def test_an_unchanged_dossier_is_not_written_again_and_one_of_a_case_gone_is_removed(self) -> None:
        folder = self.archive_path.parent / "dossies"
        kept = folder / "08700000001202601.bin"
        written_at = kept.stat().st_mtime_ns
        (folder / "08700000999202699.bin").write_bytes(b"old")
        summary = write_archive(self.target, self.archive_path, extracted_on="2026-12-10")
        self.assertEqual((kept.stat().st_mtime_ns, summary.dossiers_written), (written_at, 0))
        self.assertFalse((folder / "08700000999202699.bin").exists())


class ArchiveReportTests(ArchiveTestCase):
    def test_the_base_counts_processes_and_listed_documents_with_the_extraction_date(self) -> None:
        self.assertEqual(self.section("base"), {"processos": 2, "linhas": 4, "data_extracao": "2026-12-10"})

    def test_cases_by_year_and_class_count_the_collected_base(self) -> None:
        self.assertEqual(self.section("universo"), {"2026": {"total": 2, "ac_sumario": 0, "ac_ordinario": 1, "ia": 0, "pa": 0, "complexos": 1, "outros": 1}})

    def test_the_situation_by_class_keeps_the_cases_nothing_proves_apart(self) -> None:
        self.assertEqual(self.section("situacao_classe")["2026"]["ac_ordinario"], {"encerrado": 0, "em_tramitacao": 1, "sem_prova": 0})

    def test_each_consultancy_counts_the_cases_it_advised_in_the_year(self) -> None:
        annual = self.section("atuacao_filtros")["todos__todos"]["anual"]
        self.assertEqual(annual, {"2026": {"n_processos": 1, "atores": [{"ator": "LCA Consultores", "n": 1}, {"ator": "Outra Consultoria", "n": 1}]}})

    def test_durations_are_given_with_their_number_and_never_a_deadline_rate(self) -> None:
        overall = self.section("prazos_analise")["indicadores"]["todos_todos"]
        self.assertEqual((overall["n_total"], overall["n_com_decisao"], overall["mediana_dias"], overall["taxa_no_prazo"]), (2, 1, 31, None))

    def test_the_method_explains_what_the_counts_cover(self) -> None:
        self.assertIn("universo", self.section("metodologia_contagem"))


if __name__ == "__main__":
    unittest.main()
