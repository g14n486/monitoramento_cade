import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from cade_case_store.database import initialize_schema, open_database
from case_consolidation.case_grouping import BY_ANNEXATION, ONE_PROCESS_PER_CASE, CaseGrouping, ProcessLink
from case_consolidation.consolidated_build import write_consolidated
from case_consolidation.consolidated_schema import CONSOLIDATED_DDL, CONSOLIDATED_TABLES
from case_consolidation.screen.schema import SCREEN_INDEXES_DDL, SCREEN_TABLES, SCREEN_TABLES_DDL
from case_consolidation.contract import EXPECTED_AI_SCHEMA, EXPECTED_TIMELINE_SCHEMA, ContractError
from case_consolidation.evidence_vocabulary import COMPLEXITY_EVENT_TYPES, RITE_EVENT_TYPES
from case_timeline_ai_filler.storage.proposal_tables import AI_SCHEMA_VERSION, ensure_ai_tables
from case_timeline_builder.domain.event_vocabulary import CASE_TYPE_AT_COLLECTION, COMPLEXITY_EVIDENCE, RITE_EVIDENCE
from case_timeline_builder.storage.timeline_tables import TIMELINE_SCHEMA_VERSION, ensure_timeline_tables

PROCESS, OTHER_PROCESS = "08700.000001/2026-01", "08700.000002/2026-02"
LCA, BANCA = "LCA Consultores", "Banca Exemplo"
RITE_KEY, COMPLEXITY_KEY = "evento:t:protocol:11:1:ordinario", "evento:t:protocol:11:3:sim"
CNAE_KEY = "observacao:cnae:protocol:11:4:9319-1/01:Empresa A"
_PARTICIPATION = ("INSERT INTO case_timeline_participations (case_id, entity_name, person_name, person_oab, relation, role, party_name, party_basis, matched_by,"
                  " matched_text, evidence_strength, document_ref, page, effective_date, referenced_process, applies_to_case, context)"
                  " VALUES (1, ?, 'p', '', ?, ?, ?, 'titulo', 'x', 'x', 'direto', ?, 2, '2026-02-01', '', ?, ?)")
_EVENT = ("INSERT INTO case_timeline_events (case_id, event_type, occurred_on, date_basis, attribute, from_value, to_value, source_kind, document_ref, page, excerpt,"
          " trigger_id, trigger_status, evidence_strength, invalidated_by, invalidated_at) VALUES (1, ?, ?, 'documento', ?, ?, ?, 'texto_do_documento', ?, ?, ?, 't', 'observado', 'direto', '', '')")


def seed_processing_database(connection: sqlite3.Connection) -> None:
    """Process 1: a petition (no text read; the law firm acts for Empresa A), an opinion (ordinary rite, complex, LCA advises Empresa A, CNAEs, market, citations)
    and a letter that only mentions LCA. Process 2: a closed procedure with no phase."""
    initialize_schema(connection)
    ensure_timeline_tables(connection)
    ensure_ai_tables(connection)
    connection.executescript(
        "INSERT INTO cases (case_id, normalized_number, formatted_number, public_url, first_seen_at, updated_at, sei_type_label)"
        f" VALUES (1, '08700000001202601', '{PROCESS}', 'https://sei/processo/1', '', '', 'Ato de Concentração Ordinário'),"
        f" (2, '08700000002202602', '{OTHER_PROCESS}', 'https://sei/processo/2', '', '', 'Procedimento Preparatório');"
        "INSERT INTO case_protocols (case_id, position, protocol_number, sei_document_id, document_type, document_date, access_status, is_cancelled, current_file_sha256, first_seen_at,"
        " public_url) VALUES (1, 0, '10', '10', 'Petição', '2026-01-10', 'public', 0, 'sha-10', '', 'https://sei/documento/10'),"
        " (1, 1, '11', '11', 'Parecer', '2026-02-01', 'public', 0, 'sha-11', '', 'https://sei/documento/11'),"
        " (1, 2, '12', '12', 'Carta', '2026-02-05', 'public', 0, '', '', ''), (2, 0, '20', '20', 'Despacho', '2026-03-01', 'public', 0, '', '', '');"
        "INSERT INTO case_timeline_entities (name, kind, aliases, domains, people) VALUES ('LCA Consultores', 'consultoria_economica', '', '', ''),"
        " ('Outra Consultoria', 'consultoria_economica', '', '', ''), ('Banca Exemplo', 'escritorio_de_direito', '', '', '');"
        "INSERT INTO case_timeline_parties (case_id, name, origin, role, role_basis, name_key) VALUES (1, 'Empresa A', 'interessado', 'requerente', 'x', 'empresa a'),"
        " (1, 'Empresa B', 'interessado', 'requerente', 'x', 'empresa b'), (2, 'EMPRESA A S.A.', 'interessado', '', '', 'empresa a');"
        "INSERT INTO case_timeline_party_companies (case_id, party_name, cnpj_root) VALUES (1, 'Empresa A', '12345678');"
        "INSERT INTO case_timeline_cnae_sections (section, name, division_from, division_to) VALUES ('R', 'Artes, cultura, esporte e recreação', 90, 93);"
        f"INSERT INTO related_cases (case_id, related_normalized_number, related_formatted_number, relation_type, public_url) VALUES"
        f" (1, '08700000002202602', '{OTHER_PROCESS}', 'restricted_appendix', 'https://sei/processo/2'),"
        " (1, '08700000777202501', '08700.000777/2025-01', 'document_moved', '');"
        "INSERT INTO case_timeline_builds (build_id, started_at, finished_at, logic_hash, logic_version, dictionaries_hash, git_commit, code_modified)"
        " VALUES ('antiga', '2026-12-01T00:00:00', '2026-12-01T00:01:00', 'h0', '1', 'd0', '', 0), ('recente', '2026-12-10T00:00:00', '2026-12-10T00:01:00', 'h1', '1', 'd1', 'c0ffee', 1);"
        "INSERT INTO case_timeline_documents (case_id, source_ref, sei_document_id, document_kind, title, document_date, text_status, pages, author_role, text_extractor)"
        " VALUES (1, 'protocol:10', '10', 'peticao', 'Petição', '2026-01-10', 'nao_lido', 0, 'externo', ''),"
        " (1, 'protocol:11', '11', 'parecer', 'Parecer 5', '2026-02-01', 'ok', 12, 'superintendencia_geral', 'pdftotext version 26.11.0 -enc UTF-8 -layout'),"
        " (1, 'protocol:12', '12', 'carta', 'Carta', '2026-02-05', 'ok', 1, 'externo', 'html v1'),"
        " (2, 'protocol:20', '20', 'despacho_sg', 'Despacho SG 1', '2026-03-01', 'ok', 2, 'superintendencia_geral', 'html v1');"
        "INSERT INTO case_timeline_case_summary (case_id, case_class, case_class_basis, rite, rite_basis, class_change_count, rite_change_count, complexo,"
        " complexity_declared_on, phase, phase_since, opened_on, closed_on, closing_basis, days_to_closing, protocol_count, movement_count, meeting_document_count,"
        " dee_involved, economic_advisor_count, law_firm_count, interested_party_count, declared_sector_cnae, operation_nature, last_movement_at, last_movement_unit,"
        " state_as_of) VALUES (1, 'AC', 'perfil_do_tipo_cadastral', 'ordinario', 'rito_adotado', 0, 0, 1, '2026-02-01', 'aberta', '2026-02-01', '2026-01-10',"
        " NULL, NULL, NULL, 3, 0, 0, 0, 1, 0, 2, NULL, 'aquisição de controle', NULL, NULL, '2026-12-10'),"
        " (2, 'AC', 'perfil_do_tipo_cadastral', NULL, NULL, 0, 0, NULL, NULL, NULL, NULL, '2026-03-01', '2026-04-01', 'transito_em_julgado', 31, 1, 0, 0, 0, 0, 0, 0,"
        " NULL, NULL, NULL, NULL, '2026-12-10');"
        "INSERT INTO case_timeline_observations (case_id, kind, value, document_ref, page, subject_party, subject_basis, candidates_scope, matched_text, context, extractor_id, extractor_status)"
        " VALUES (1, 'cnae', '9319-1/01', 'protocol:11', 4, 'Empresa A', 'mesmo_paragrafo', 'x', 'CNAE 93.19-1-01', 'atividade da Empresa A (CNAE 93.19-1-01)', 'cnae', 'ok'),"
        " (1, 'cnae', '7490-1/04', 'protocol:11', 4, NULL, 'nenhuma', 'x', 'CNAE 7490-1/04', 'atividade (CNAE 7490-1/04)', 'cnae', 'ok'),"
        " (1, 'cnae', '4711-3/02', 'protocol:12', 1, NULL, 'nenhuma', 'x', 'CNAE 4711-3/02', 'de um terceiro', 'cnae', 'ok'),"
        " (1, 'setor_declarado', '9319-1/01', 'protocol:11', 2, NULL, 'nenhuma', 'x', 'CNAE 93.19-1-01', 'setor econômico declarado: 93.19-1-01', 'setor', 'ok');"
        "INSERT INTO case_timeline_topic_passages (case_id, document_ref, page, subject, hits) VALUES (1, 'protocol:11', 7, 'mercado_relevante', 3), (1, 'protocol:11', 8, 'mercado_relevante', 1);"
        "INSERT INTO case_timeline_citation_mentions (case_id, cited_process, document_ref, page, position, in_footnote, footnote_number, cited_class, class_basis, excerpt, marker_excerpt)"
        " VALUES (1, '08700.009999/2020-09', 'protocol:11', 5, 10, 0, 0, 'AC', 'rotulo', 'como no AC 08700.009999/2020-09', ''),"
        " (1, '08700.009999/2020-09', 'protocol:11', 6, 20, 1, 3, 'AC', 'rotulo', 'nota 3: AC 08700.009999/2020-09', '');"
        "INSERT INTO case_timeline_case_citations (case_id, cited_process, document_ref, kind, first_page, mentions) VALUES (1, '08700.009999/2020-09', 'protocol:11', 'citado', 5, 2);"
        "INSERT INTO case_timeline_document_signatures (case_id, sei_document_id, position, signed_at, unit, signer, role) VALUES"
        " (1, '11', 1, '2026-02-01T10:00:00', 'CGAA4', 'servidor.cgaa', 'superintendencia_geral'), (1, '11', 2, '2026-02-02T09:00:00', 'GAB2', 'conselheiro.dois', 'tribunal');")
    for event in (("rito_adotado", "2026-02-01", "rito", "", "ordinario", "protocol:11", 1, "EMENTA: Procedimento Ordinário"),
                  ("complexidade_declarada", "2026-02-01", "complexidade", "", "sim", "protocol:11", 3, "declarar complexo")):
        connection.execute(_EVENT, event)
    # (entity, relation, role, party, document, applies to the case, context)
    for row in ((LCA, "assessoria_economica", "autor_do_parecer", "Empresa A", "protocol:11", 1, "parecer da LCA para a Empresa A"),
                (LCA, "mencao", "mencionado", "Empresa A", "protocol:12", 1, "contexto da LCA"),
                ("Outra Consultoria", "assessoria_economica", "autor_do_parecer", "Empresa B", "protocol:10", 1, "outra"),
                (BANCA, "representacao", "outorgado", "Empresa A", "protocol:10", 1, "procuração a Banca Exemplo"),
                (BANCA, "representacao", "outorgado", "Empresa B", "protocol:10", 0, "procuração em outro processo citado"),
                (BANCA, "mencao", "mencionado", None, "protocol:12", 1, "citada sem parte")):
        connection.execute(_PARTICIPATION, (row[0], row[1], row[2], row[3], row[4], row[5], row[6]))
    # A lawyer from a power of attorney whose firm is in no dictionary: kept by name and OAB.
    connection.execute(_PARTICIPATION.replace("'p', ''", "'Fulana Advogada', 'SP-123456'"),
                       (None, "representacao", "outorgado", "Empresa B", "protocol:10", 1, "outorgado Fulana Advogada (OAB/SP-123456) por Empresa B"))
    # Item keys as the builder writes them, the automatic context checks, and a model's verdict on the complexity read by a rule.
    connection.executescript(
        "UPDATE case_timeline_events SET event_key = 'evento:t:' || document_ref || ':' || page || ':' || to_value;"
        f"UPDATE case_timeline_observations SET observation_key = '{CNAE_KEY}' WHERE subject_party = 'Empresa A';"
        "INSERT INTO case_timeline_checks (case_id, item_kind, item_key, document_ref, page, check_id, result, detail) VALUES"
        f" (1, 'evento', '{RITE_KEY}', 'protocol:11', 1, 'contexto.processo_no_trecho', 'apoia', 'o trecho cita este processo'),"
        f" (1, 'observacao', '{CNAE_KEY}', 'protocol:11', 4, 'contexto.outra_empresa_no_trecho', 'alerta', 'o trecho também nomeia: Empresa C Ltda.');"
        "INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, model_id, effort, runner_version,"
        " prompt_version, document_sha256, builder_logic_hash, imported_at) VALUES"
        f" (1, 'conferencia', '{COMPLEXITY_KEY}', 'k1', 'valida', '{{\"veredito\": \"contesta\"}}', 'como declarado no caso anterior', 3, '', 'claude-haiku-5-5',"
        " 'claude-haiku-5-5', 'medium', 'runner 0.2', 'k1', 'sha-11', 'h1', '2026-12-10T02:00:00');")
    connection.executescript(
        "INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, model_id, effort, runner_version,"
        " prompt_version, document_sha256, builder_logic_hash, imported_at, promoted_by, promoted_at) VALUES"
        " (1, 'rito', 'protocol:11', 'p1', 'valida', '{\"rito\": \"ordinario\"}', 'Procedimento Ordinário', 1, '', 'claude-haiku-5-5', 'claude-haiku-5-5', 'medium', 'runner 0.1', '2', 'sha-11', 'h1', '2026-12-10T01:00:00', '', ''),"
        " (1, 'complexidade', 'protocol:11', 'p2', 'sem_resposta', NULL, '', 0, 'não diz', 'claude-sonnet-5-5 (nesta sessão)', '', '', '', '1', 'sha-11', 'h0', '2026-12-09T01:00:00', '', '');")
    connection.commit()


def _copy_database(source: Path, target: Path) -> None:
    """A consistent copy (the backup API, so a WAL file is never left behind)."""
    with closing(sqlite3.connect(source)) as origin, closing(sqlite3.connect(target)) as copy:
        origin.backup(copy)


class _BuiltBases:
    """The seeded processing base and its consolidated file, built once per set of changes and copied into each test.

    Building takes about 0.3 s; a copy, a few milliseconds. The template is never handed to a test, so no test sees another's changes."""

    def __init__(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self._built: dict[tuple, tuple[Path, object]] = {}

    def copy_into(self, directory: Path, changes: tuple) -> object:
        if changes not in self._built:
            self._built[changes] = self._build(changes)
        template, summary = self._built[changes]
        for name in ("cade.sqlite3", "consolidado.sqlite3"):
            _copy_database(template / name, directory / name)
        return summary

    def _build(self, changes: tuple) -> tuple[Path, object]:
        template = Path(self._directory.name) / str(len(self._built))
        template.mkdir()
        with closing(open_database(template / "cade.sqlite3")) as source:
            seed_processing_database(source)
            for statement in changes:
                source.execute(*statement)
            source.commit()
            return template, write_consolidated(source, template / "consolidado.sqlite3")


_BASES = _BuiltBases()


class ConsolidationTestCase(unittest.TestCase):
    # Statements run on the seeded processing base before it is consolidated, for every test of the class.
    SEED_CHANGES: tuple = ()

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "consolidado.sqlite3"
        self.summary = _BASES.copy_into(Path(directory.name), self.SEED_CHANGES)
        self.consolidated = sqlite3.connect(self.target)
        self.consolidated.row_factory = sqlite3.Row
        self.addCleanup(self.consolidated.close)

    def rebuild_after(self, *statements: tuple) -> None:
        """Change the processing base, rebuild the consolidated file and reopen it."""
        source = open_database(self.target.parent / "cade.sqlite3")
        self.addCleanup(source.close)
        for statement in statements:
            source.execute(*statement)
        source.commit()
        write_consolidated(source, self.target)
        self.consolidated.close()
        self.consolidated = sqlite3.connect(self.target)
        self.consolidated.row_factory = sqlite3.Row

    def rows(self, query: str, *parameters: object) -> list[tuple]:
        return [tuple(row) for row in self.consolidated.execute(query, parameters)]

    def ficha(self, document: str, columns: str) -> tuple:
        return self.rows(f"SELECT {columns} FROM ficha_documento WHERE id_sei_document = ?", document)[0]


class DocumentFichaTests(ConsolidationTestCase):
    def test_every_document_has_one_ficha_even_without_a_read_text(self) -> None:
        self.assertEqual(self.rows("SELECT id_sei_document FROM ficha_documento ORDER BY id_sei_document"), [("10",), ("11",), ("12",), ("20",)])
        self.assertEqual(self.ficha("10", "text_status, pages, file_sha256"), ("nao_lido", 0, "sha-10"))

    def test_the_ficha_says_which_extractor_read_the_text_so_a_search_or_an_embedding_can_be_reproduced(self) -> None:
        self.assertEqual((self.ficha("11", "text_extractor"), self.ficha("10", "text_extractor")), (("pdftotext version 26.11.0 -enc UTF-8 -layout",), ("",)))

    def test_the_ficha_carries_process_type_date_and_author(self) -> None:
        self.assertEqual(self.ficha("11", "id_case, id_sei_process, document_type, document_kind, document_date, author_role"),
                         ("08700000001202601", PROCESS, "Parecer 5", "parecer", "2026-02-01", "superintendencia_geral"))

    def test_the_ficha_says_who_drafted_and_who_approved_from_the_signatures(self) -> None:
        self.assertEqual(self.ficha("11", "signatures, drafting_unit, drafting_role, approving_unit, approving_role"),
                         (2, "CGAA4", "superintendencia_geral", "GAB2", "tribunal"))
        self.assertEqual(self.ficha("10", "signatures, drafting_unit, drafting_role, approving_unit, approving_role"), (0, "", "", "", ""))

    def test_rito_and_complexidade_are_set_only_on_the_document_that_asserts_them(self) -> None:
        self.assertEqual(self.ficha("11", "rito, rito_basis, complexidade"), ("ordinario", "adotado", "sim"))
        for other in ("10", "12", "20"):
            self.assertEqual(self.ficha(other, "rito, rito_basis, complexidade"), ("", "", ""), other)

    def test_no_column_is_named_after_one_firm_because_a_firm_is_a_row_not_a_column(self) -> None:
        columns = {row[1] for table in CONSOLIDATED_TABLES for row in self.consolidated.execute(f"PRAGMA table_info({table})")}
        self.assertFalse({c for c in columns if "lca" in c.lower() or "consultoria" in c.lower()})

    def test_relevant_market_is_a_flag_on_the_ficha_and_the_pages_are_evidence(self) -> None:
        self.assertEqual((self.ficha("11", "mercado_relevante"), self.ficha("12", "mercado_relevante")), ((1,), (0,)))
        self.assertEqual(self.rows("SELECT pagina FROM evidencia WHERE campo = 'mercado_relevante' ORDER BY pagina"), [(7,), (8,)])

    def test_cited_processes_count_their_mentions_per_document(self) -> None:
        self.assertEqual(self.rows("SELECT cited_process, mentions, footnote_mentions FROM ficha_documento_processo_citado"), [("08700.009999/2020-09", 2, 1)])


class ParticipationTests(ConsolidationTestCase):
    def test_each_participation_names_the_entity_the_relation_and_the_party_it_acts_for(self) -> None:
        self.assertEqual(self.rows("SELECT entity_name, entity_kind, relation, role, party_name, applies_to_case FROM participacao WHERE id_sei_document = '10' ORDER BY entity_name, party_name"),
                         [("", "", "representacao", "outorgado", "Empresa B", 1),
                          (BANCA, "escritorio_de_direito", "representacao", "outorgado", "Empresa A", 1),
                          (BANCA, "escritorio_de_direito", "representacao", "outorgado", "Empresa B", 0),
                          ("Outra Consultoria", "consultoria_economica", "assessoria_economica", "autor_do_parecer", "Empresa B", 1)])

    def test_a_mention_that_proves_no_party_lists_its_candidates_and_has_no_party(self) -> None:
        mention = _PARTICIPATION.replace("'titulo'", "'candidatas'")
        candidate = ("INSERT INTO case_timeline_participation_candidates SELECT max(participation_id), 1, ?, 'mesmo_paragrafo' FROM case_timeline_participations",)
        self.rebuild_after((mention, (LCA, "mencao", "citado", None, "protocol:12", 1, "a LCA, a Empresa A e a Empresa B")),
                           (*candidate, ("Empresa A",)), (*candidate, ("Empresa B",)))
        self.assertEqual(self.rows("SELECT party_name, candidatas FROM participacao WHERE trecho = 'a LCA, a Empresa A e a Empresa B'"),
                         [("", "Empresa A | Empresa B")])

    def test_a_participation_keeps_page_quote_and_the_execution_that_found_it(self) -> None:
        self.assertEqual(self.rows("SELECT page, trecho, id_execucao FROM participacao WHERE entity_name = ? AND relation = 'assessoria_economica'", LCA),
                         [(2, "parecer da LCA para a Empresa A", "recente")])

    def test_the_case_lists_who_each_entity_defends_advised_or_only_was_mentioned_with_and_when(self) -> None:
        self.assertEqual(self.rows("SELECT entity_name, relation, party_name, documents, first_document_date, last_document_date FROM caso_participacao"
                                   " WHERE id_case = '08700000001202601' ORDER BY entity_name, relation, party_name"),
                         [("", "representacao", "Empresa B", 1, "2026-01-10", "2026-01-10"),
                          (BANCA, "mencao", "", 1, "2026-02-05", "2026-02-05"), (BANCA, "representacao", "Empresa A", 1, "2026-01-10", "2026-01-10"),
                          (LCA, "assessoria_economica", "Empresa A", 1, "2026-02-01", "2026-02-01"), (LCA, "mencao", "Empresa A", 1, "2026-02-05", "2026-02-05"),
                          ("Outra Consultoria", "assessoria_economica", "Empresa B", 1, "2026-01-10", "2026-01-10")])

    def test_a_representation_that_concerns_another_process_does_not_count_for_the_case(self) -> None:
        self.assertEqual(self.rows("SELECT COUNT(*) FROM caso_participacao WHERE entity_name = ? AND relation = 'representacao' AND party_name = 'Empresa B'", BANCA), [(0,)])

    def test_whether_a_firm_took_part_is_a_question_to_the_relation_not_a_column(self) -> None:
        self.assertEqual(self.rows("SELECT DISTINCT id_case FROM caso_participacao WHERE entity_name = ? AND relation = 'assessoria_economica'", LCA), [("08700000001202601",)])


class SectorTests(ConsolidationTestCase):
    def test_the_sector_sits_on_the_process_with_only_what_is_declared_or_has_a_proven_owner(self) -> None:
        self.assertEqual(self.rows("SELECT id_sei_process, cnae, origem, subject_party, documents FROM processo_cnae ORDER BY origem"),
                         [(PROCESS, "9319-1/01", "declarado_no_edital", "", 1), (PROCESS, "9319-1/01", "dono_provado", "Empresa A", 1)])

    def test_a_cnae_nobody_owns_is_not_a_sector_of_the_case(self) -> None:
        self.assertEqual(self.rows("SELECT COUNT(*) FROM processo_cnae WHERE cnae IN ('7490-1/04', '4711-3/02')"), [(0,)])

    def test_the_case_view_lists_the_sector_of_its_processes(self) -> None:
        self.assertEqual(self.rows("SELECT DISTINCT id_case, cnae FROM caso_cnae"), [("08700000001202601", "9319-1/01")])

    def test_there_is_no_cnae_table_per_document(self) -> None:
        self.assertNotIn("ficha_documento_cnae", CONSOLIDATED_TABLES)


class EvidenceAndExecutionTests(ConsolidationTestCase):
    def test_each_proved_value_has_page_quote_and_the_execution_that_found_it(self) -> None:
        self.assertEqual(self.rows("SELECT campo, valor, pagina, trecho, id_execucao FROM evidencia WHERE campo IN ('rito', 'complexidade') ORDER BY campo"),
                         [("complexidade", "sim", 3, "declarar complexo", "recente"), ("rito", "ordinario", 1, "EMENTA: Procedimento Ordinário", "recente")])

    def test_the_rule_execution_names_the_commit_whether_the_code_was_modified_and_the_hashes(self) -> None:
        self.assertEqual(self.rows("SELECT metodo, git_commit, code_modified, logic_hash, dictionaries_hash FROM execucao WHERE id_execucao = 'recente'"),
                         [("regra", "c0ffee", 1, "h1", "d1")])

    def test_a_model_answer_is_an_execution_with_its_exact_model_effort_prompt_and_runner(self) -> None:
        self.assertEqual(self.rows("SELECT metodo, model_id, effort, runner_version, prompt_version FROM execucao WHERE metodo = 'llm' ORDER BY prompt_version"),
                         [("llm", "claude-haiku-5-5", "medium", "runner 0.1", "2"), ("llm", "claude-haiku-5-5", "medium", "runner 0.2", "k1")])

    def test_an_answer_without_a_model_id_is_undefined_and_keeps_its_old_free_text_label(self) -> None:
        self.assertEqual(self.rows("SELECT metodo, model_label FROM execucao WHERE metodo = 'indefinido'"), [("indefinido", "claude-sonnet-5-5 (nesta sessão)")])

    def test_the_code_that_asked_the_model_is_part_of_its_execution(self) -> None:
        with closing(open_database(self.target.parent / "cade.sqlite3")) as source:
            source.execute("UPDATE case_ai_proposals SET git_commit = 'abc123', code_modified = 1 WHERE pack_id = 'p1'")
            source.commit()
            write_consolidated(source, self.target)
        with closing(sqlite3.connect(self.target)) as again:
            self.assertEqual(again.execute("SELECT git_commit, code_modified FROM execucao WHERE metodo = 'llm' AND prompt_version = '2'").fetchall(), [("abc123", 1)])

    def test_two_models_answering_the_same_pack_are_two_proposals_of_two_executions_to_compare(self) -> None:
        self.rebuild_after(("INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, model_id, effort,"
                            " runner_version, prompt_version, document_sha256, builder_logic_hash, imported_at) VALUES (1, 'rito', 'protocol:11', 'p1', 'sem_resposta',"
                            " NULL, '', 0, 'não diz', 'claude-sonnet-5-5', 'claude-sonnet-5-5', 'high', 'runner 0.2', '2', 'sha-11', 'h1', '2026-12-11T01:00:00')",))
        rows = self.rows("SELECT e.model_id, p.status FROM proposta_ia p JOIN execucao e USING (id_execucao) WHERE p.pack_id = 'p1' ORDER BY e.model_id")
        self.assertEqual(rows, [("claude-haiku-5-5", "valida"), ("claude-sonnet-5-5", "sem_resposta")])

    def test_proposals_point_to_their_execution_and_document(self) -> None:
        self.assertEqual(self.rows("SELECT id_sei_document, variavel, status, quote FROM proposta_ia WHERE id_execucao <> '' AND variavel = 'rito'"),
                         [("11", "rito", "valida", "Procedimento Ordinário")])
        self.assertEqual(self.rows("SELECT variavel, COUNT(*) FROM proposta_ia GROUP BY variavel ORDER BY variavel"),
                         [("complexidade", 1), ("conferencia", 1), ("rito", 1)])

    def test_the_other_kinds_of_evidence_also_name_their_origin(self) -> None:
        origins = {row[0] for row in self.rows("SELECT DISTINCT origem FROM evidencia")}
        self.assertEqual(origins, {"rito_adotado", "complexidade_declarada", "observacao:cnae", "observacao:setor_declarado", "passagem_do_tema", "mencao_de_citacao"})


class RiteConversionTests(ConsolidationTestCase):
    def convert_in_document_12(self) -> None:
        self.rebuild_after((_EVENT, ("rito_convertido", "2026-02-05", "rito", "sumario", "ordinario", "protocol:12", 1, "converte o rito")),
                           (_EVENT, ("rito_pedido", "2026-02-05", "rito", "", "sumario", "protocol:12", 2, "pede o sumario")))

    def test_a_conversion_in_a_document_beats_a_request_in_the_same_document_and_is_not_lost(self) -> None:
        self.convert_in_document_12()
        self.assertEqual(self.ficha("12", "rito, rito_basis"), ("ordinario", "convertido"))

    def test_the_evidence_of_a_rite_says_which_kind_of_event_proved_it(self) -> None:
        self.convert_in_document_12()
        self.assertEqual(self.rows("SELECT valor, origem FROM evidencia WHERE campo = 'rito' AND id_sei_document = '12' ORDER BY origem"),
                         [("ordinario", "rito_convertido"), ("sumario", "rito_pedido")])
        self.assertEqual(self.rows("SELECT origem FROM evidencia WHERE campo = 'rito' AND id_sei_document = '11'"), [("rito_adotado",)])

    def test_every_event_type_of_the_builder_that_a_document_can_prove_is_handled_here(self) -> None:
        """The consolidation reads the builder's tables, not its code, so its list of event types must be kept in step by this test."""
        document_types = {event for tier in RITE_EVIDENCE for event in tier if event != CASE_TYPE_AT_COLLECTION}
        self.assertEqual(document_types, set(RITE_EVENT_TYPES))
        self.assertEqual({event for tier in COMPLEXITY_EVIDENCE for event in tier}, set(COMPLEXITY_EVENT_TYPES))


class ContractTests(unittest.TestCase):
    def test_the_expected_schema_versions_follow_the_stages_that_own_the_tables(self) -> None:
        self.assertEqual((EXPECTED_TIMELINE_SCHEMA, EXPECTED_AI_SCHEMA), (str(TIMELINE_SCHEMA_VERSION), str(AI_SCHEMA_VERSION)))

    def test_a_base_the_builder_has_not_migrated_is_refused_with_a_clear_message(self) -> None:
        with tempfile.TemporaryDirectory() as directory, closing(open_database(Path(directory) / "cade.sqlite3")) as source:
            seed_processing_database(source)
            source.execute("UPDATE case_timeline_meta SET value = '11' WHERE key = 'schema_version'")
            with self.assertRaisesRegex(ContractError, f"versão 11.*esperado {TIMELINE_SCHEMA_VERSION}"):
                write_consolidated(source, Path(directory) / "consolidado.sqlite3")
            self.assertFalse((Path(directory) / "consolidado.sqlite3").exists())


class CaseAndNavigationTests(ConsolidationTestCase):
    def test_processes_not_annexed_to_each_other_are_separate_cases_and_the_rule_says_so(self) -> None:
        """An appendix or a moved document does not join processes; only annexation does (provisional rule)."""
        self.assertEqual(self.rows("SELECT id_case, id_sei_process, case_class FROM processo ORDER BY id_sei_process"),
                         [("08700000001202601", PROCESS, "AC"), ("08700000002202602", OTHER_PROCESS, "AC")])
        self.assertEqual({r[0] for r in self.rows("SELECT grouping_rule FROM caso")}, {BY_ANNEXATION.rule})

    def test_a_process_annexed_to_another_in_the_base_joins_its_case_as_a_secondary_process(self) -> None:
        self.rebuild_after(("INSERT INTO related_cases (case_id, related_normalized_number, related_formatted_number, relation_type) VALUES (2, '08700000001202601', ?, 'annexed')",
                            (PROCESS,)),)
        self.assertEqual(self.rows("SELECT id_sei_process, id_case, is_principal FROM processo ORDER BY id_sei_process"),
                         [(PROCESS, "08700000002202602", 0), (OTHER_PROCESS, "08700000002202602", 1)])
        self.assertEqual(self.rows("SELECT id_case, id_sei_process_principal FROM caso"), [("08700000002202602", OTHER_PROCESS)])

    def test_another_grouping_rule_names_itself_on_every_case(self) -> None:
        with closing(open_database(self.target.parent / "cade.sqlite3")) as source:
            write_consolidated(source, self.target, CaseGrouping("teste", lambda numbers, links: dict.fromkeys(numbers, "mesmo")))
        with closing(sqlite3.connect(self.target)) as again:
            self.assertEqual(again.execute("SELECT id_case, grouping_rule, id_sei_process_principal, document_count FROM caso").fetchall(), [("mesmo", "teste", PROCESS, 4)])

    def test_the_case_ficha_aggregates_the_document_fichas_and_the_summary(self) -> None:
        self.assertEqual(self.rows("SELECT rito, complexidade, opened_on, document_count FROM caso WHERE id_case = '08700000001202601'"), [("ordinario", "sim", "2026-01-10", 3)])

    def test_a_closed_case_with_no_phase_is_still_closed_and_says_why(self) -> None:
        """The phase only follows instauração and arquivamento (a PP, IA or PA); a merger has none, so its closure comes from the final judgment."""
        self.assertEqual(self.rows("SELECT phase, situacao, situacao_basis, closed_on FROM caso WHERE id_case = '08700000002202602'"), [("", "encerrado", "transito_em_julgado", "2026-04-01")])

    def test_an_open_phase_is_in_progress_and_no_proof_either_way_is_not_guessed(self) -> None:
        self.assertEqual(self.rows("SELECT situacao, situacao_basis FROM caso WHERE id_case = '08700000001202601'"), [("em_tramitacao", "fase_aberta")])
        with closing(open_database(self.target.parent / "cade.sqlite3")) as source:
            source.execute("UPDATE case_timeline_case_summary SET phase = NULL WHERE case_id = 1")
            source.commit()
            write_consolidated(source, self.target)
        with closing(sqlite3.connect(self.target)) as again:
            self.assertEqual(again.execute("SELECT situacao, situacao_basis FROM caso WHERE id_case = '08700000001202601'").fetchall(), [("", "sem_prova")])

    def test_the_consolidated_file_holds_only_the_consolidated_and_the_screen_tables(self) -> None:
        names = {row[0] for row in self.consolidated.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
        self.assertEqual(names, {*CONSOLIDATED_TABLES, *SCREEN_TABLES})
        self.assertFalse(any(name.startswith(("case_timeline_", "collection_", "case_protocols")) for name in names))

    def test_the_consolidated_ddl_uses_only_plain_sql_so_it_can_move_to_postgres(self) -> None:
        for sqlite_only in ("STRICT", "json_extract", "julianday", "strftime", "group_concat", "INSERT OR", "AUTOINCREMENT", "WITHOUT ROWID"):
            self.assertNotIn(sqlite_only, CONSOLIDATED_DDL)
            self.assertNotIn(sqlite_only, SCREEN_TABLES_DDL + SCREEN_INDEXES_DDL)

    def test_a_new_run_replaces_the_file_whole_and_leaves_no_temporary_file(self) -> None:
        with closing(open_database(self.target.parent / "cade.sqlite3")) as source:
            source.execute("DELETE FROM case_timeline_documents WHERE sei_document_id = '20'")
            source.commit()
            write_consolidated(source, self.target)
        with closing(sqlite3.connect(self.target)) as again:
            self.assertEqual([r[0] for r in again.execute("SELECT id_sei_document FROM ficha_documento ORDER BY 1")], ["10", "11", "12"])
        self.assertEqual([p.name for p in self.target.parent.glob("consolidado*.tmp")], [])

    def test_the_previous_base_is_kept_as_a_snapshot_so_two_methods_can_be_compared(self) -> None:
        snapshots = self.target.parent / "anteriores"
        with closing(open_database(self.target.parent / "cade.sqlite3")) as source:
            source.execute("DELETE FROM case_timeline_documents WHERE sei_document_id = '20'")
            source.commit()
            write_consolidated(source, self.target, snapshots=snapshots)
        (kept,) = snapshots.glob("consolidado_*.sqlite3")
        with closing(sqlite3.connect(kept)) as previous, closing(sqlite3.connect(self.target)) as current:
            counts = [connection.execute("SELECT COUNT(*) FROM ficha_documento").fetchone()[0] for connection in (previous, current)]
        self.assertEqual(counts, [4, 3])

    def test_without_a_snapshots_folder_the_previous_base_is_replaced(self) -> None:
        self.assertEqual(list(self.target.parent.glob("consolidado_*")), [])

    def test_the_summary_counts_what_was_written(self) -> None:
        self.assertEqual((self.summary.cases, self.summary.processes, self.summary.document_fichas), (2, 2, 4))


class LawyerTests(ConsolidationTestCase):
    def test_a_lawyer_whose_firm_is_unknown_is_kept_with_name_and_oab(self) -> None:
        self.assertEqual(self.rows("SELECT entity_name, person_name, person_oab, party_name FROM participacao WHERE person_oab <> ''"),
                         [("", "Fulana Advogada", "SP-123456", "Empresa B")])

    def test_the_case_lists_each_lawyer_with_the_party_they_represent(self) -> None:
        self.assertEqual(self.rows("SELECT person_name, person_oab, party_name FROM caso_participacao WHERE relation = 'representacao' AND person_oab <> ''"),
                         [("Fulana Advogada", "SP-123456", "Empresa B")])


class NavigationTests(ConsolidationTestCase):
    def test_a_process_and_a_document_carry_the_link_to_their_page_on_the_portal(self) -> None:
        self.assertEqual(self.rows("SELECT url FROM processo WHERE id_sei_process = ?", PROCESS), [("https://sei/processo/1",)])
        self.assertEqual(self.ficha("11", "url"), ("https://sei/documento/11",))
        self.assertEqual(self.ficha("12", "url"), ("",))

    def test_a_tooltip_can_show_the_document_that_proves_a_participation(self) -> None:
        """"LCA advised Empresa A": the document, its link, the page and the quote, from one join."""
        self.assertEqual(self.rows("SELECT f.document_type, f.url, x.page, x.trecho FROM participacao x JOIN ficha_documento f"
                                   " ON f.id_sei_process = x.id_sei_process AND f.id_sei_document = x.id_sei_document"
                                   " WHERE x.entity_name = ? AND x.relation = 'assessoria_economica' AND x.party_name = 'Empresa A'", LCA),
                         [("Parecer 5", "https://sei/documento/11", 2, "parecer da LCA para a Empresa A")])


class PartyTests(ConsolidationTestCase):
    def test_each_party_of_a_process_has_its_role_its_key_and_the_root_of_its_cnpj_when_known(self) -> None:
        self.assertEqual(self.rows("SELECT party_name, party_key, role, cnpj_root FROM parte WHERE id_sei_process = ? ORDER BY party_name", PROCESS),
                         [("Empresa A", "empresa a", "requerente", "12345678"), ("Empresa B", "empresa b", "requerente", "")])

    def test_processes_with_the_same_company_are_found_by_its_key_whatever_the_spelling(self) -> None:
        self.assertEqual(self.rows("SELECT id_sei_process, party_name FROM parte WHERE party_key = 'empresa a' ORDER BY id_sei_process"),
                         [(PROCESS, "Empresa A"), (OTHER_PROCESS, "EMPRESA A S.A.")])

    def test_every_cnae_of_a_company_in_a_case_with_its_division_and_section(self) -> None:
        self.assertEqual(self.rows("SELECT c.cnae, c.cnae_divisao, c.cnae_secao, c.cnae_secao_nome FROM processo_cnae c JOIN parte p"
                                   " ON p.id_sei_process = c.id_sei_process AND p.party_name = c.subject_party WHERE p.party_key = 'empresa a'"),
                         [("9319-1/01", "93", "R", "Artes, cultura, esporte e recreação")])


class CaseTypeTests(ConsolidationTestCase):
    def test_the_case_and_its_process_say_the_nature_of_the_operation(self) -> None:
        self.assertEqual(self.rows("SELECT natureza_operacao FROM caso WHERE id_case = '08700000001202601'"), [("aquisição de controle",)])
        self.assertEqual(self.rows("SELECT natureza_operacao FROM processo WHERE id_sei_process = ?", OTHER_PROCESS), [("",)])


class ProcessRelationTests(ConsolidationTestCase):
    def test_links_from_the_portal_and_citations_in_the_text_are_kept_with_their_source(self) -> None:
        self.assertEqual(self.rows("SELECT related_process, relation_type, fonte, id_sei_document, page, related_in_base FROM processo_relacao"
                                   " WHERE id_sei_process = ? ORDER BY fonte, related_process", PROCESS),
                         [(OTHER_PROCESS, "restricted_appendix", "portal", "", 0, 1), ("08700.000777/2025-01", "document_moved", "portal", "", 0, 0),
                          ("08700.009999/2020-09", "citado", "texto", "11", 5, 0)])

    def test_no_relation_is_called_an_incorporation_without_reading_the_act_that_did_it(self) -> None:
        self.assertFalse(self.rows("SELECT 1 FROM processo_relacao WHERE relation_type LIKE '%incorpor%'"))


class RiteTrajectoryTests(ConsolidationTestCase):
    def test_the_history_lists_each_document_that_asserts_a_rite_with_the_one_before(self) -> None:
        self.rebuild_after((_EVENT, ("rito_pedido", "2026-01-10", "rito", "", "sumario", "protocol:10", 1, "requer o rito sumário")))
        self.assertEqual(self.rows("SELECT document_date, id_sei_document, rito, rito_basis, rito_anterior FROM caso_rito_historico"
                                   " WHERE id_case = '08700000001202601' ORDER BY document_date"),
                         [("2026-01-10", "10", "sumario", "pedido", None), ("2026-02-01", "11", "ordinario", "adotado", "sumario")])

    def test_a_case_that_asked_for_a_rite_and_got_it_kept_it(self) -> None:
        self.rebuild_after((_EVENT, ("rito_pedido", "2026-01-10", "rito", "", "ordinario", "protocol:10", 1, "requer o rito ordinário")))
        self.assertEqual(self.rows("SELECT rito_pedido, rito_inicial, rito_atual, conversoes, trajetoria FROM caso_rito_trajetoria WHERE id_case = '08700000001202601'"),
                         [("ordinario", "ordinario", "ordinario", 0, "manteve")])

    def test_a_case_that_asked_for_summary_and_was_adopted_as_ordinary_from_the_start_says_so(self) -> None:
        self.rebuild_after((_EVENT, ("rito_pedido", "2026-01-10", "rito", "", "sumario", "protocol:10", 1, "requer o rito sumário")))
        self.assertEqual(self.rows("SELECT rito_pedido, rito_inicial, rito_atual, conversoes, trajetoria FROM caso_rito_trajetoria WHERE id_case = '08700000001202601'"),
                         [("sumario", "ordinario", "ordinario", 0, "adotado_diferente_do_pedido")])

    def test_a_summary_case_converted_to_ordinary_started_summary_and_changed(self) -> None:
        """The way CADE converts: asked and run as summary, then a dispatch converts it; no document adopted a rite before the conversion."""
        self.rebuild_after(("DELETE FROM case_timeline_events WHERE document_ref = 'protocol:11' AND event_type = 'rito_adotado'",),
                           (_EVENT, ("rito_pedido", "2026-01-10", "rito", "", "sumario", "protocol:10", 1, "requer o rito sumário")),
                           (_EVENT, ("rito_convertido", "2026-02-05", "rito", "sumario", "ordinario", "protocol:12", 1, "converte para o ordinário")))
        self.assertEqual(self.ficha("12", "rito, rito_basis, rito_de"), ("ordinario", "convertido", "sumario"))
        self.assertEqual(self.rows("SELECT rito_pedido, rito_inicial, rito_atual, conversoes, trajetoria FROM caso_rito_trajetoria WHERE id_case = '08700000001202601'"),
                         [("sumario", "sumario", "ordinario", 1, "mudou")])

    def test_two_documents_adopting_different_rites_is_a_change_even_without_a_conversion_act(self) -> None:
        self.rebuild_after((_EVENT, ("rito_adotado", "2026-02-05", "rito", "", "sumario", "protocol:12", 1, "analisada sob o rito sumário")))
        self.assertEqual(self.rows("SELECT rito_inicial, rito_atual, conversoes, trajetoria FROM caso_rito_trajetoria WHERE id_case = '08700000001202601'"),
                         [("ordinario", "sumario", 0, "mudou")])

    def test_a_case_with_no_document_asserting_a_rite_is_not_given_one(self) -> None:
        self.assertEqual(self.rows("SELECT rito_inicial, trajetoria FROM caso_rito_trajetoria WHERE id_case = '08700000002202602'"), [(None, "sem_prova")])


class CaseGroupingTests(unittest.TestCase):
    """The rule alone, without a base: which processes are one case and which one leads it."""

    def test_a_chain_of_annexations_is_one_case_led_by_the_process_that_received_the_others(self) -> None:
        links = (ProcessLink("a", "b", "annexed"), ProcessLink("b", "c", "annexed"))
        self.assertEqual(BY_ANNEXATION.case_of_processes(("a", "b", "c", "d"), links), {"a": "a", "b": "a", "c": "a", "d": "d"})

    def test_a_link_to_a_process_outside_the_base_joins_nothing(self) -> None:
        self.assertEqual(BY_ANNEXATION.case_of_processes(("a",), (ProcessLink("a", "x", "annexed"),)), {"a": "a"})

    def test_other_kinds_of_link_join_nothing(self) -> None:
        links = (ProcessLink("a", "b", "restricted_appendix"), ProcessLink("a", "c", "document_moved"), ProcessLink("a", "d", "linked"))
        self.assertEqual(BY_ANNEXATION.case_of_processes(("a", "b", "c", "d"), links), {"a": "a", "b": "b", "c": "c", "d": "d"})

    def test_a_cycle_of_annexations_ends_in_one_case_without_looping(self) -> None:
        links = (ProcessLink("a", "b", "annexed"), ProcessLink("b", "a", "annexed"))
        self.assertEqual(BY_ANNEXATION.case_of_processes(("a", "b"), links), {"a": "a", "b": "a"})

    def test_one_process_per_case_ignores_every_link(self) -> None:
        self.assertEqual(ONE_PROCESS_PER_CASE.case_of_processes(("a", "b"), (ProcessLink("a", "b", "annexed"),)), {"a": "a", "b": "b"})


class OutcomeTests(ConsolidationTestCase):
    """The outcome is read from the decision's dispositive part, never from a title; a session with no decision decides nothing."""

    def test_the_ficha_carries_the_outcome_only_on_the_document_that_decides(self) -> None:
        self.rebuild_after((_EVENT, ("decisao_superintendencia_geral", "2026-02-05", "", "", "impugnado_ao_tribunal", "protocol:12", 1, "decido pela impugnação")))
        self.assertEqual((self.ficha("12", "resultado, decisor"), self.ficha("11", "resultado, decisor")), (("impugnado_ao_tribunal", "superintendencia_geral"), ("", "")))

    def test_the_case_outcome_is_the_latest_decision_with_every_decision_listed(self) -> None:
        self.rebuild_after((_EVENT, ("decisao_superintendencia_geral", "2026-02-01", "", "", "impugnado_ao_tribunal", "protocol:11", 1, "decido pela impugnação")),
                           (_EVENT, ("decisao_tribunal", "2026-02-05", "", "", "aprovado_com_acc", "protocol:12", 1, "Decisão: aprovou-a condicionada")))
        self.assertEqual(self.rows("SELECT id_sei_document, decisor, resultado, ordem_desc FROM caso_resultado WHERE id_case = '08700000001202601' ORDER BY document_date"),
                         [("11", "superintendencia_geral", "impugnado_ao_tribunal", 2), ("12", "tribunal", "aprovado_com_acc", 1)])

    def test_a_ruling_on_motions_for_clarification_does_not_replace_the_merits(self) -> None:
        self.rebuild_after((_EVENT, ("decisao_tribunal", "2026-02-01", "", "", "aprovado_com_acc", "protocol:11", 1, "Decisão: aprovou-a condicionada")),
                           (_EVENT, ("decisao_tribunal", "2026-02-05", "", "", "embargos_julgados", "protocol:12", 1, "Decisão: embargos de declaração")))
        self.assertEqual(self.rows("SELECT resultado, merito, ordem_desc FROM caso_resultado WHERE id_case = '08700000001202601' ORDER BY document_date"),
                         [("aprovado_com_acc", 1, 1), ("embargos_julgados", 0, None)])

    def test_each_process_keeps_its_own_outcome_even_inside_one_case(self) -> None:
        """P-21: a TCC homologated in an appendix grouped into the case does not become the outcome of the main process."""
        self.rebuild_after((_EVENT, ("decisao_tribunal", "2026-02-01", "", "", "aprovado_com_acc", "protocol:11", 1, "Decisão: aprovou-a condicionada")),
                           (_EVENT.replace("VALUES (1,", "VALUES (2,"), ("decisao_tribunal", "2026-03-01", "", "", "tcc_homologado", "protocol:20", 1, "Decisão: homologou")))
        self.assertEqual(self.rows("SELECT id_sei_process, resultado, ordem_desc FROM caso_resultado ORDER BY id_sei_process"),
                         [(PROCESS, "aprovado_com_acc", 1), (OTHER_PROCESS, "tcc_homologado", 1)])

    def test_an_invalidated_decision_is_not_an_outcome(self) -> None:
        self.rebuild_after((_EVENT, ("decisao_tribunal", "2026-02-05", "", "", "condenacao", "protocol:12", 1, "Decisão: condenação")),
                           ("UPDATE case_timeline_events SET invalidated_by = 'cancelado' WHERE event_type = 'decisao_tribunal'",))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM caso_resultado"), [(0,)])


class ConferenceTests(ConsolidationTestCase):
    """What was checked, how and by whom: the flags an auditing agent starts from."""

    def evidence_check(self, field: str) -> tuple:
        return self.rows("SELECT conferencia, conferida_por FROM evidencia WHERE campo = ? AND origem <> 'observacao:setor_declarado'", field)[0]

    def test_a_value_a_model_contested_is_contested_by_that_model(self) -> None:
        self.assertEqual(self.evidence_check("complexidade"), ("contestada", "modelo:claude-haiku-5-5"))

    def test_a_value_whose_passage_raised_an_alert_and_no_one_read_is_flagged_not_confirmed(self) -> None:
        self.assertEqual(self.evidence_check("cnae"), ("com_alerta", "contexto"))

    def test_a_value_the_automatic_reading_found_nothing_wrong_with_is_only_without_alert(self) -> None:
        self.assertEqual(self.evidence_check("rito"), ("sem_alerta", "contexto"))

    def test_a_value_no_stage_checks_says_so(self) -> None:
        self.assertEqual(self.rows("SELECT conferencia, conferida_por FROM evidencia WHERE origem = 'observacao:setor_declarado'"), [("nao_conferida", "")])

    def test_a_person_confirming_a_verdict_outranks_the_model(self) -> None:
        self.rebuild_after(("UPDATE case_ai_proposals SET status = 'promovida', promoted_by = 'revisora', answer_json = '{\"veredito\": \"confirma\"}'"
                            " WHERE pack_id = 'k1'",))
        self.assertEqual(self.evidence_check("complexidade"), ("confirmada", "pessoa:revisora"))

    def test_every_reading_of_an_item_is_kept_with_its_method(self) -> None:
        self.assertEqual(self.rows("SELECT item_tipo, metodo, resultado, conferido_por FROM conferencia ORDER BY item_chave, metodo"),
                         [("evento", "contexto", "apoia", "contexto.processo_no_trecho"), ("evento", "modelo", "contesta", "claude-haiku-5-5"),
                          ("observacao", "contexto", "alerta", "contexto.outra_empresa_no_trecho")])

    def test_a_verdict_on_an_older_version_of_the_document_is_kept_but_not_current(self) -> None:
        self.rebuild_after(("UPDATE case_protocols SET current_file_sha256 = 'sha-11-novo' WHERE protocol_number = '11'",))
        self.assertEqual(self.rows("SELECT atual FROM conferencia WHERE metodo = 'modelo'"), [(0,)])
        self.assertEqual(self.evidence_check("complexidade"), ("sem_alerta", "contexto"))

    def test_an_answer_says_whether_it_is_still_current(self) -> None:
        self.rebuild_after(("UPDATE case_protocols SET current_file_sha256 = 'sha-11-novo' WHERE protocol_number = '11'",))
        self.assertEqual(self.rows("SELECT pack_id, desatualizada FROM proposta_ia ORDER BY pack_id"), [("k1", 1), ("p1", 1), ("p2", 1)])


class AuditFlagTests(ConsolidationTestCase):
    def flags(self, code: str) -> list[tuple]:
        return self.rows("SELECT id_sei_process, id_sei_document, item_chave, detalhe FROM alerta_auditoria WHERE codigo = ? ORDER BY id_sei_document, item_chave", code)

    def test_every_flag_uses_a_code_of_the_documented_vocabulary(self) -> None:
        self.assertEqual(self.rows("SELECT DISTINCT codigo FROM alerta_auditoria WHERE codigo NOT IN (SELECT codigo FROM alerta_tipo)"), [])
        self.assertTrue(all(row[0] in ("alta", "media", "baixa") for row in self.rows("SELECT severidade FROM alerta_tipo")))

    def test_a_contested_value_is_flagged_with_its_document_and_page(self) -> None:
        self.assertEqual(self.rows("SELECT id_sei_document, page, severidade FROM alerta_auditoria WHERE codigo = 'conferencia_contestada'"), [("11", 3, "alta")])

    def test_an_alert_of_the_automatic_reading_is_flagged(self) -> None:
        self.assertEqual(self.flags("contexto_alerta"), [(PROCESS, "11", CNAE_KEY, "o trecho também nomeia: Empresa C Ltda.")])

    def test_a_public_document_never_downloaded_is_a_collection_flag(self) -> None:
        self.assertEqual([r[1] for r in self.flags("documento_sem_arquivo")], ["12", "20"])

    def test_a_downloaded_document_whose_text_was_not_extracted_is_flagged_but_one_outside_the_reading_scope_is_not(self) -> None:
        self.assertEqual(self.flags("texto_nao_extraido"), [])
        self.rebuild_after(("UPDATE case_timeline_documents SET text_status = 'formato_nao_suportado' WHERE source_ref = 'protocol:10'",))
        self.assertEqual([(r[1], r[3]) for r in self.flags("texto_nao_extraido")], [("10", "formato_nao_suportado")])

    def test_a_value_from_a_rule_still_a_hypothesis_is_flagged(self) -> None:
        self.rebuild_after(("UPDATE case_timeline_events SET trigger_status = 'hipotese' WHERE event_type = 'rito_adotado'",))
        self.assertEqual([r[2] for r in self.flags("regra_hipotese")], [RITE_KEY])

    def test_two_models_that_disagree_on_the_same_pack_are_flagged(self) -> None:
        self.rebuild_after(("INSERT INTO case_ai_proposals (case_id, variable, source_ref, pack_id, status, answer_json, quote, quote_page, reason, model, model_id,"
                            " effort, runner_version, prompt_version, document_sha256, builder_logic_hash, imported_at) VALUES (1, 'rito', 'protocol:11', 'p1', 'valida',"
                            " '{\"rito\": \"sumario\"}', 'x', 1, '', 'claude-sonnet-5-5', 'claude-sonnet-5-5', 'high', 'runner 0.2', '2', 'sha-11', 'h1', '2026-12-10T03:00:00')",))
        self.assertEqual([(r[1], r[2]) for r in self.flags("modelos_divergem")], [("11", "p1")])

    def test_an_answer_on_an_older_document_is_flagged(self) -> None:
        self.rebuild_after(("UPDATE case_protocols SET current_file_sha256 = 'sha-11-novo' WHERE protocol_number = '11'",))
        self.assertEqual(sorted(r[2] for r in self.flags("proposta_desatualizada")), ["k1", "p1", "p2"])

    def test_an_oab_number_too_short_to_be_whole_is_flagged(self) -> None:
        self.rebuild_after((_PARTICIPATION.replace("'p', ''", "'Enrico Exemplo', 'SP-2'"),
                            (None, "representacao", "outorgado", "Empresa B", "protocol:10", 1, "outorgado Enrico Exemplo (OAB/SP-2")))
        self.assertEqual([(r[1], r[3]) for r in self.flags("oab_incompleta")], [("10", "Enrico Exemplo: SP-2")])

    def test_a_case_that_got_another_rite_than_it_asked_for_is_flagged(self) -> None:
        self.rebuild_after((_EVENT, ("rito_pedido", "2026-01-10", "rito", "", "sumario", "protocol:10", 1, "requer o rito sumário")))
        self.assertEqual([r[0] for r in self.flags("rito_adotado_diferente_do_pedido")], [PROCESS])


if __name__ == "__main__":
    unittest.main()
