"""The reading by document from end to end, on a synthetic base: export the packs, answer them with a fake CLI, import the folders,
consolidate, and read the process ficha and its views. No model, no network, no real document (plan_fichas_leitura_por_documento.md)."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from case_store.database import initialize_schema, open_database
from consolidation.build import ReadingInputs, write_consolidated
from consolidation.ficha_markdown import write_fichas
from ai_reading.by_document.pack_export import build_reading_batch
from ai_reading.by_document.folder_import import import_readings
from ai_reading.storage.pack_files import write_jsonl
from ai_reading.storage.proposal_tables import ensure_ai_tables
from ai_reading.runner.model_call import CallResult
from ai_reading.runner.run import run_packs
from document_text.reader import OK, DocumentText
from timeline_builder.storage.tables import ensure_timeline_tables
from run_toolkit.reading_settings import ReadingSettings

PROCESS = "08700.000001/2026-01"
TEXTS = {
    "sha-ed": ("Edital de notificação publicado. Ato de Concentração nº 08700.000001/2026-01. Requerentes: Empresa A S.A. e Empresa B Ltda.\n\n"
               "Natureza da operação: aquisição de controle de B por A."),
    "sha-pa": ("Parecer da Superintendência-Geral. Trata-se de ato de concentração entre Empresa A S.A. e Empresa B Ltda.\n\n"
               "A operação foi declarada complexa por despacho fundamentado.\n\nAprovo sem restrições a operação."),
    "sha-pe": "Petição de juntada. Empresa A S.A., por seus advogados de Banca Exemplo (OAB/SP 123.456, Fulano de Tal), requer juntada.",
    "sha-em": "E-mail de encaminhamento.",
}
_DOCUMENTS = (("10", "edital", "Edital 1", "2026-01-05", "superintendencia_geral", "sha-ed"), ("11", "parecer", "Parecer 5", "2026-02-01", "superintendencia_geral", "sha-pa"),
              ("12", "peticao", "Petição 2", "2026-01-20", "externo", "sha-pe"), ("13", "email", "E-mail", "2026-01-21", "externo", "sha-em"))


def seed(connection: sqlite3.Connection) -> None:
    initialize_schema(connection)
    ensure_timeline_tables(connection)
    ensure_ai_tables(connection)
    connection.execute("INSERT INTO cases (case_id, normalized_number, formatted_number, public_url, first_seen_at, updated_at, sei_type_label)"
                       f" VALUES (1, '08700000001202601', '{PROCESS}', '', '', '', 'Ato de Concentração Ordinário')")
    connection.executemany("INSERT INTO case_interested_parties (case_id, position, party_name) VALUES (1, ?, ?)", [(0, "Empresa A S.A."), (1, "Empresa B Ltda.")])
    for position, (number, kind, title, day, role, sha) in enumerate(_DOCUMENTS):
        connection.execute("INSERT INTO case_protocols (case_id, position, protocol_number, sei_document_id, document_type, document_date, unit, access_status, is_cancelled,"
                           " current_file_sha256, current_file_path, current_file_format, first_seen_at) VALUES (1, ?, ?, ?, ?, ?, 'CGAA2', 'public', 0, ?, ?, 'html', '')",
                           (position, number, number, title, day, sha, f"sei/{number}.html"))
        connection.execute("INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role,"
                           " text_extractor) VALUES (1, ?, ?, ?, ?, ?, 'ok', 1, ?, 'html v1')", (f"protocol:{number}", number, kind, title, day, role))
    connection.execute("INSERT INTO case_timeline_case_summary (case_id, case_class, case_class_basis, rite, rite_basis, class_change_count, rite_change_count, complexo,"
                       " complexity_declared_on, phase, phase_since, opened_on, closed_on, closing_basis, days_to_closing, protocol_count, movement_count,"
                       " meeting_document_count, dee_involved, economic_advisor_count, law_firm_count, interested_party_count, declared_sector_cnae, operation_nature,"
                       " last_movement_at, last_movement_unit, state_as_of) VALUES (1, 'AC', 'x', 'ordinario', 'x', 0, 0, NULL, NULL, 'aberta', NULL, '2026-01-05', NULL, NULL,"
                       " NULL, 4, 0, 0, 0, 0, 0, 2, NULL, '', NULL, NULL, '2026-12-10')")
    connection.execute("INSERT INTO case_timeline_builds (build_id, started_at, finished_at, logic_hash, logic_version, dictionaries_hash, git_commit, code_modified)"
                       " VALUES ('b1', '2026-12-10T00:00:00', '2026-12-10T00:01:00', 'h1', '1', 'd1', '', 0)")
    connection.execute("INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES ('Banca Exemplo Advogados', 'escritorio_de_direito', 'Banca Exemplo', '', '')")
    connection.commit()


def text_of(path: Path, file_format: str, sha256: str) -> DocumentText:
    return DocumentText(OK, (TEXTS[sha256],), "html v1")


def proved(segment: int, proof: str, context: str, **values: object) -> dict[str, object]:
    return {**values, "trecho_id": segment, "prova": proof, "contexto": context}


ANSWERS = {  # by SEI document: what a fake model answers, each item with the segment, the words copied from it and what they show
    "10": {"categoria": "publicacao", "categoria_prova": {"trecho_id": 1, "prova": "Edital de notificação"}, "descricao": "Edital da notificação.",
           "atos": [proved(1, "Edital de notificação publicado", "o edital da notificação foi publicado", ato="edital_publicado", data="2026-01-05")],
           "afirmacoes": [proved(5, "aquisição de controle de B por A", "a operação é a aquisição do controle de B por A", campo="natureza_operacao",
                                 valor="aquisicao_de_controle")],
           "partes": [proved(4, "Empresa A S.A.", "Empresa A S.A. é requerente", nome="Empresa A S.A.", papel="requerente"),
                      proved(4, "Empresa B Ltda.", "Empresa B Ltda. é requerente", nome="Empresa B Ltda.", papel="requerente")]},
    "11": {"categoria": "parecer", "categoria_prova": {"trecho_id": 1, "prova": "Parecer da Superintendência-Geral"}, "descricao": "Parecer que aprova sem restrições.",
           "motivo": "Dispositivo no trecho 4.",
           "atos": [proved(4, "Aprovo sem restrições", "a SG aprovou a operação sem restrições", ato="aprovacao_sem_restricoes_sg", data="2026-02-01", orgao="SG")],
           "afirmacoes": [proved(4, "Aprovo sem restrições a operação", "a SG aprovou a operação sem restrições", campo="decisao_resultado",
                                 valor="aprovado_sem_restricoes"),
                          proved(3, "declarada complexa por despacho fundamentado", "a operação foi declarada complexa", campo="declarado_complexo", valor="sim"),
                          proved(99, "rito ordinário", "o rito mudou de sumário para ordinário", campo="rito", valor="ordinario")]},
    "12": {"categoria": "manifestacao_das_partes", "categoria_prova": {"trecho_id": 1, "prova": "Petição de juntada"}, "descricao": "Pedido de juntada.",
           "partes": [proved(2, "Empresa C S.A., por seus advogados", "Empresa C S.A. é terceira interessada", nome="Empresa C S.A.",
                             papel="terceiro_interessado")],  # a proof not in the text: Empresa C is named nowhere
           "representacao": [proved(2, "por seus advogados de Banca Exemplo", "Banca Exemplo representa Empresa A S.A.", parte="Empresa A S.A.",
                                    escritorio="Banca Exemplo", advogado="Fulano de Tal", oab="SP-123456")]},
}


def fake_cli(pack: dict, model: str, workdir: str, effort: str) -> CallResult:
    metrics = {"modelo_usado": model, "tokens": {"entrada": 900, "saida": 120, "cache_lido": 3000, "cache_criado_5m": 0, "cache_criado_1h": 0, "raciocinio": 0},
               "custo_usd": 0.001, "base_custo": "list", "duracao_ms": 1000, "turnos": 2, "stop_reason": "tool_use"}
    return CallResult(ANSWERS[pack["documento"]["sei"]], {"input_tokens": 900}, 0.001, "", metrics, {"subtype": "success"})


class ReadingByDocumentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.connection = open_database(self.root / "cade.sqlite3")
        seed(self.connection)
        self.batch = build_reading_batch(self.connection, text_of, self.root)
        write_jsonl(self.root / "leituras.jsonl", self.batch.packs)
        self.readings = self.root / "leituras"
        self.run = run_packs(self.root / "leituras.jsonl", self.root / "respostas.jsonl", model="claude-haiku-5-5", effort="medium", workers=1,
                             caller=fake_cli, readings_root=self.readings)
        self.imported = import_readings(self.connection, self.readings)
        self.target = self.root / "consolidado.sqlite3"
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), None, self.root / "fichas"))
        self.consolidated = sqlite3.connect(self.target)

    def tearDown(self) -> None:
        self.consolidated.close()
        self.connection.close()
        self.directory.cleanup()

    def rows(self, sql: str) -> list[tuple]:
        return [tuple(row) for row in self.consolidated.execute(sql)]

    def test_an_email_never_goes_to_the_model_and_the_others_get_the_schema_of_their_level(self) -> None:
        self.assertEqual(self.batch.skipped["metadados"], 1)
        levels = {p["documento"]["sei"]: p["leitura"]["nivel"] for p in self.batch.packs}
        self.assertEqual(levels, {"10": "completo", "11": "completo", "12": "partes"})

    def test_an_sg_piece_in_an_ac_cannot_offer_restrictions_or_a_tribunal_decision(self) -> None:
        pack = next(p for p in self.batch.packs if p["documento"]["sei"] == "11")
        options = {json.dumps(o, ensure_ascii=False) for o in pack["response_schema"]["properties"]["afirmacoes"]["items"]["anyOf"]}
        decision = next(json.loads(o) for o in options if '"decisao_resultado"' in o)["properties"]["valor"]["enum"]
        self.assertEqual(decision, ["aprovado_sem_restricoes", "impugnado_ao_tribunal"])

    def test_each_reading_is_a_folder_with_its_files_and_a_second_run_calls_nothing(self) -> None:
        folders = sorted(path.parent for path in self.readings.glob("*/*/meta.json"))
        self.assertEqual(len(folders), 3)
        self.assertEqual(sorted(p.name for p in folders[0].iterdir()), ["cli.json", "entrada.md", "meta.json", "pacote.json", "resposta.json"])
        again = run_packs(self.root / "leituras.jsonl", self.root / "outras.jsonl", model="claude-haiku-5-5", effort="medium", caller=fake_cli,
                          readings_root=self.readings)
        self.assertEqual(again["metrics"]["pendentes_no_inicio"], 0)
        self.assertFalse((self.root / "respostas.jsonl").exists() and (self.root / "respostas.jsonl").read_text(encoding="utf-8").strip())  # the folder is the record

    def test_import_keeps_the_measured_use_and_marks_a_segment_outside_the_pack(self) -> None:
        self.assertEqual((self.imported.imported, self.imported.with_errors), (3, 2))
        self.assertEqual(self.rows("SELECT SUM(tokens_cache_lido), COUNT(*) FROM leitura"), [(9000, 3)])
        self.assertEqual(self.rows("SELECT campo, verificado FROM afirmacao WHERE campo = 'rito'"), [("rito", 0)])

    def test_every_value_reaches_the_base_with_its_proof_its_context_and_whether_the_proof_is_in_the_text(self) -> None:
        self.assertEqual(self.rows("SELECT campo, prova, contexto, prova_conferida FROM afirmacao WHERE id_sei_document = '11' ORDER BY campo"),
                         [("decisao_resultado", "Aprovo sem restrições a operação", "a SG aprovou a operação sem restrições", 1),
                          ("declarado_complexo", "declarada complexa por despacho fundamentado", "a operação foi declarada complexa", 1),
                          ("rito", "rito ordinário", "o rito mudou de sumário para ordinário", 0)])  # its segment 99 is not in the pack
        self.assertEqual(self.rows("SELECT nome, trecho, prova_conferida FROM parte_citada ORDER BY nome"),
                         [("Empresa A S.A.", "Empresa A S.A. e Empresa B Ltda.", 1), ("Empresa B Ltda.", "Empresa A S.A. e Empresa B Ltda.", 1),
                          ("Empresa C S.A.", TEXTS["sha-pe"].split(". ", 1)[1], 0)])
        self.assertEqual(self.rows("SELECT entidade_tipo, prova_conferida FROM representacao"), [("escritorio_de_direito", 1)])
        self.assertEqual(self.rows("SELECT id_sei_document, categoria, categoria_prova, categoria_prova_conferida FROM leitura ORDER BY id_sei_document"),
                         [("10", "publicacao", "Edital de notificação", 1), ("11", "parecer", "Parecer da Superintendência-Geral", 1),
                          ("12", "manifestacao_das_partes", "Petição de juntada", 1)])
        errors = self.connection.execute("SELECT erros_conferencia FROM case_ai_readings WHERE sei_document_id = '12'").fetchone()[0]
        self.assertEqual(errors, "partes[0]: a prova não está, palavra por palavra, no trecho 2")

    def test_only_what_is_proved_makes_the_process_ficha(self) -> None:
        self.assertNotIn("empresa c", [key for (key,) in self.rows("SELECT nome_key FROM ficha_lista")])  # its proof is not in the text
        self.assertIn("empresa a", [key for (key,) in self.rows("SELECT nome_key FROM ficha_lista")])
        self.assertNotIn(("rito",), self.rows("SELECT campo FROM afirmacao_vigente"))  # its segment is not in the pack
        self.assertEqual(self.rows("SELECT entidade FROM ficha_vinculo"), [("Banca Exemplo Advogados",)])  # proved, so it stays

    def test_the_process_ficha_comes_from_the_rules_of_aggregation(self) -> None:
        self.assertEqual(self.rows("SELECT natureza_operacao, decisao_resultado, declarado_complexo, rito FROM ficha_processo"),
                         [("aquisicao_de_controle", "aprovado_sem_restricoes", "", "")])

    def test_complexity_without_the_act_is_a_conflict_not_a_value(self) -> None:
        self.assertEqual(self.rows("SELECT campo, motivo FROM caso_campo_conflito"), [("declarado_complexo", "sem_ato_que_prove")])

    def test_the_firm_is_matched_to_the_dictionary_by_key_and_is_a_row(self) -> None:
        self.assertEqual(self.rows("SELECT entidade, entidade_tipo, pessoa, origem FROM representacao"),
                         [("Banca Exemplo Advogados", "escritorio_de_direito", "Fulano de Tal", "dicionario")])
        self.assertIn(("requerente", "empresa a"), self.rows("SELECT lista, nome_key FROM ficha_lista"))

    def test_the_timeline_orders_the_acts_and_the_use_views_answer(self) -> None:
        self.assertEqual(self.rows("SELECT ato FROM caso_linha_do_tempo ORDER BY ordem"), [("edital_publicado",), ("aprovacao_sem_restricoes_sg",)])
        self.assertEqual(self.rows("SELECT chamadas, afirmacoes_validas FROM uso_por_execucao"), [(3, 3)])
        self.assertEqual(self.rows("SELECT chamadas FROM tela_custo_ia"), [(3,)])

    def test_a_person_s_correction_wins_over_the_reading(self) -> None:
        corrections = self.root / "correcoes.csv"
        corrections.write_text(f"processo;campo;valor;autor;data;motivo\n{PROCESS};natureza_operacao;fusao;Revisora;2026-12-12;conferido no edital\n", encoding="utf-8")
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), corrections, None))
        with closing(sqlite3.connect(self.target)) as base:
            self.assertEqual(base.execute("SELECT natureza_operacao FROM ficha_processo").fetchone(), ("fusao",))

    def test_a_person_s_correction_also_wins_over_a_field_proved_by_an_act(self) -> None:
        corrections = self.root / "correcoes.csv"
        corrections.write_text(f"processo;campo;valor;autor;data;motivo\n{PROCESS};declarado_complexo;nao;Revisora;2026-12-12;sem despacho de complexidade\n",
                               encoding="utf-8")
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), corrections, None))
        with closing(sqlite3.connect(self.target)) as base:
            self.assertEqual(base.execute("SELECT declarado_complexo FROM ficha_processo").fetchone(), ("nao",))
            self.assertEqual(base.execute("SELECT valor, metodo FROM caso_campo_vigente WHERE campo = 'declarado_complexo'").fetchall(), [("nao", "humano")])
            self.assertEqual(base.execute("SELECT COUNT(*) FROM caso_campo_conflito WHERE campo = 'declarado_complexo'").fetchone(), (0,))

    def test_two_models_on_the_same_packs_are_two_arms_each_with_its_valid_assertions(self) -> None:
        run_packs(self.root / "leituras.jsonl", self.root / "sonnet.jsonl", model="claude-sonnet-5-5", effort="medium", workers=1, caller=fake_cli,
                  readings_root=self.readings)
        self.assertEqual(import_readings(self.connection, self.readings).imported, 3)
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), None, None))
        with closing(sqlite3.connect(self.target)) as base:
            arms = base.execute("SELECT modelo_usado, chamadas, afirmacoes_validas FROM uso_por_execucao ORDER BY modelo_usado").fetchall()
            current = base.execute("SELECT COUNT(*), COUNT(DISTINCT modelo_usado) FROM leitura WHERE vigente = 1").fetchone()
        self.assertEqual(arms, [("claude-haiku-5-5", 3, 3), ("claude-sonnet-5-5", 3, 3)])
        self.assertEqual(current, (3, 1))  # one way counts in the ficha; both are measured

    def test_a_null_answer_is_asked_again_and_the_new_folder_replaces_the_imported_reading(self) -> None:
        def out_of_shape(pack: dict, model: str, workdir: str, effort: str) -> CallResult:
            return CallResult({"answer": None, "reason": "resposta fora do formato pedido"}) if pack["documento"]["sei"] == "12" else fake_cli(pack, model, workdir, effort)
        run_packs(self.root / "leituras.jsonl", self.root / "opus.jsonl", model="claude-opus-5-5", effort="low", workers=1, caller=out_of_shape, readings_root=self.readings)
        self.assertEqual(import_readings(self.connection, self.readings).without_answer, 1)
        again = run_packs(self.root / "leituras.jsonl", self.root / "opus.jsonl", model="claude-opus-5-5", effort="low", workers=1, caller=fake_cli,
                          readings_root=self.readings)
        self.assertEqual(again["metrics"]["pendentes_no_inicio"], 1)
        self.assertEqual(import_readings(self.connection, self.readings).imported, 1)
        rows = self.connection.execute("SELECT COUNT(*), SUM(categoria = '') FROM case_ai_readings WHERE modelo_pedido = 'claude-opus-5-5'").fetchone()
        self.assertEqual(tuple(rows), (3, 0))

    def test_a_base_still_at_ai_schema_5_consolidates_without_readings(self) -> None:
        for table in ("case_ai_reading_assertions", "case_ai_reading_acts", "case_ai_reading_parties", "case_ai_reading_representation",
                      "case_ai_reading_citations", "case_ai_readings"):
            self.connection.execute(f"DROP TABLE {table}")
        self.connection.execute("UPDATE case_ai_meta SET value = '5' WHERE key = 'schema_version'")
        self.connection.commit()
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), None, None))
        with closing(sqlite3.connect(self.target)) as base:
            self.assertEqual(base.execute("SELECT (SELECT COUNT(*) FROM leitura), (SELECT COUNT(*) FROM ficha_processo)").fetchone(), (0, 0))

    def test_a_base_still_at_ai_schema_6_consolidates_its_readings_with_empty_proofs(self) -> None:
        from ai_reading.storage.reading_tables import COLUMNS_ADDED_IN_7
        for table, columns in COLUMNS_ADDED_IN_7.items():
            for column in columns:
                self.connection.execute(f"ALTER TABLE {table} DROP COLUMN {column.split()[0]}")
        self.connection.execute("UPDATE case_ai_meta SET value = '6' WHERE key = 'schema_version'")
        self.connection.commit()
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), None, None))
        with closing(sqlite3.connect(self.target)) as base:
            self.assertEqual(base.execute("SELECT COUNT(*), SUM(prova = '' AND contexto = '' AND prova_conferida = 0) FROM afirmacao").fetchone(), (4, 4))
            self.assertEqual(base.execute("SELECT COUNT(*), SUM(categoria_prova = '') FROM leitura").fetchone(), (3, 3))
            self.assertEqual(base.execute("SELECT COUNT(*), SUM(trecho = '') FROM parte_citada").fetchone(), (3, 3))

    def test_a_reading_made_before_proofs_were_asked_still_counts_by_its_segment(self) -> None:
        self.connection.execute("UPDATE case_ai_readings SET schema_version = replace(schema_version, '/2.', '/1.')")  # as revision 1 recorded them
        self.connection.commit()
        write_consolidated(self.connection, self.target, readings=ReadingInputs(ReadingSettings(), None, None))
        with closing(sqlite3.connect(self.target)) as base:
            self.assertIn(("empresa c",), base.execute("SELECT nome_key FROM ficha_lista").fetchall())  # no proof was asked then, so none is required

    def test_ficha_md_is_written_from_the_base(self) -> None:
        self.assertEqual(write_fichas(self.consolidated, self.root / "fichas", "2026-12-16T00:00:00Z"), 1)
        text = next((self.root / "fichas").glob("*/ficha.md")).read_text(encoding="utf-8")
        self.assertIn('decisao_resultado: "aprovado_sem_restricoes"', text)
        self.assertIn("| Empresa A S.A. | requerente |", text)
        self.assertIn("declarado_complexo", text.split("## Observações")[1])


if __name__ == "__main__":
    unittest.main()
