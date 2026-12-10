"""``alerta_tipo`` and ``alerta_auditoria``: where a person or an auditing agent should look first, and why.

Each flag is one set-based ``INSERT … SELECT`` over the tables already consolidated (and, for collection gaps, the
collector's documents). A flag is a pointer, not a verdict: the code says what to check (``alerta_tipo.o_que_conferir``).
A value confirmed or contested by a person or a model is no longer flagged by the automatic reading: its deciding state is.
"""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuditFlagType:
    code: str
    severity: str
    stage: str
    description: str
    what_to_check: str
    rows_sql: str  # yields id_case, id_sei_process, id_sei_document, page, item_chave, detalhe, url


_FICHA_URL = "COALESCE((SELECT f.url FROM consolidado.ficha_documento f WHERE f.id_sei_process = {alias}.id_sei_process AND f.id_sei_document = {alias}.id_sei_document), '')"

AUDIT_FLAG_TYPES: tuple[AuditFlagType, ...] = (
    AuditFlagType(
        "documento_sem_arquivo", "media", "coleta", "Documento público, não cancelado, cujo arquivo não foi baixado.",
        "Coletar o documento de novo: a coleta parou ou falhou antes dele.",
        """SELECT pr.id_case, c.formatted_number, p.sei_document_id, 0, '', p.document_type, COALESCE(p.public_url, '')
           FROM case_protocols p JOIN cases c ON c.case_id = p.case_id JOIN consolidado.processo pr ON pr.id_sei_process = c.formatted_number
           WHERE p.access_status = 'public' AND p.is_cancelled = 0 AND p.current_file_sha256 = ''"""),
    AuditFlagType(
        "texto_nao_extraido", "media", "texto", "Documento baixado, de um tipo que é lido, cujo texto não foi extraído (formato não lido, sem camada de texto).",
        "Abrir o arquivo: pode pedir OCR ou um leitor do formato (zip, planilha).",
        """SELECT f.id_case, f.id_sei_process, f.id_sei_document, 0, '', f.text_status, f.url FROM consolidado.ficha_documento f
           WHERE f.file_sha256 <> '' AND f.text_status NOT IN ('ok', 'nao_lido')"""),
    AuditFlagType(
        "regra_hipotese", "media", "processamento", "Valor lido por uma regra que ainda não tem amostra real de um caso coletado.",
        "Ler o trecho; se a regra acertou, juntar o trecho como amostra real em amostras_de_sinais.csv.",
        f"""SELECT pr.id_case, ev.id_sei_process, ev.id_sei_document, ev.pagina, ev.item_chave, e.trigger_id || ': ' || ev.campo || ' = ' || ev.valor,
                  {_FICHA_URL.format(alias="ev")}
           FROM consolidado.evidencia ev JOIN consolidado.processo pr ON pr.id_sei_process = ev.id_sei_process
           JOIN cases c ON c.formatted_number = ev.id_sei_process JOIN case_timeline_events e ON e.case_id = c.case_id AND e.event_key = ev.item_chave
           WHERE ev.item_chave <> '' AND e.trigger_status = 'hypothesis'"""),
    AuditFlagType(
        "contexto_alerta", "media", "processamento", "A leitura automática do contexto achou sinal de que o valor pode não ser deste caso ou desta empresa.",
        "Ler o trecho e confirmar ou contestar (pacote de conferência ou pessoa).",
        f"""SELECT r.id_case, r.id_sei_process, r.id_sei_document, r.pagina, r.item_chave, r.detalhe, {_FICHA_URL.format(alias="r")}
           FROM consolidado.item_conferencia r WHERE r.conferencia = 'com_alerta'"""),
    AuditFlagType(
        "conferencia_contestada", "alta", "conferencia", "Um modelo ou uma pessoa leu o contexto e contestou o valor lido pela regra.",
        "Corrigir a regra (ou juntar o trecho como amostra negativa) e reconstruir.",
        f"""SELECT r.id_case, r.id_sei_process, r.id_sei_document, r.pagina, r.item_chave, r.conferida_por || ': ' || r.detalhe, {_FICHA_URL.format(alias="r")}
           FROM consolidado.item_conferencia r WHERE r.conferencia = 'contestada'"""),
    AuditFlagType(
        "conferencia_incerta", "baixa", "conferencia", "Quem leu o contexto não pôde dizer se o valor está certo.",
        "Ler mais páginas do documento.",
        f"""SELECT r.id_case, r.id_sei_process, r.id_sei_document, r.pagina, r.item_chave, r.conferida_por || ': ' || r.detalhe, {_FICHA_URL.format(alias="r")}
           FROM consolidado.item_conferencia r WHERE r.conferencia = 'incerta'"""),
    AuditFlagType(
        "modelos_divergem", "media", "ia", "Dois produtores (modelos ou versões) responderam diferente ao mesmo pacote.",
        "Ler o documento e confirmar uma das respostas (promote --model).",
        f"""SELECT a.id_case, a.id_sei_process, a.id_sei_document, 0, a.pack_id, a.variavel || ': ' || group_concat(DISTINCT a.answer_json),
                  {_FICHA_URL.format(alias="a")}
           FROM consolidado.proposta_ia a WHERE a.status IN ('valida', 'promovida', 'nome_fora_das_partes') AND a.desatualizada = 0
           GROUP BY a.id_case, a.id_sei_process, a.id_sei_document, a.variavel, a.source_ref, a.pack_id HAVING COUNT(DISTINCT a.answer_json) > 1"""),
    AuditFlagType(
        "proposta_desatualizada", "baixa", "ia", "Resposta feita sobre uma versão anterior do documento (ou, num dossiê, da lógica do construtor).",
        "Gerar o pacote de novo antes de confiar na resposta.",
        f"""SELECT DISTINCT a.id_case, a.id_sei_process, a.id_sei_document, 0, a.pack_id, a.variavel, {_FICHA_URL.format(alias="a")}
           FROM consolidado.proposta_ia a WHERE a.desatualizada = 1"""),
    AuditFlagType(
        "oab_incompleta", "baixa", "processamento", "Número de OAB com menos de três dígitos: provavelmente cortado na leitura.",
        "Ler a procuração e corrigir o padrão do número da OAB.",
        f"""SELECT pr.id_case, x.id_sei_process, x.id_sei_document, x.page, '', x.person_name || ': ' || x.person_oab, {_FICHA_URL.format(alias="x")}
           FROM consolidado.participacao x JOIN consolidado.processo pr ON pr.id_sei_process = x.id_sei_process
           WHERE x.person_oab <> '' AND length(substr(x.person_oab, instr(x.person_oab, '-') + 1)) < 3"""),
    AuditFlagType(
        "rito_adotado_diferente_do_pedido", "baixa", "processamento", "O caso foi analisado em rito diferente do pedido, sem ato de conversão lido.",
        "Conferir se houve conversão em documento não coletado ou não lido.",
        """SELECT t.id_case, pr.id_sei_process, '', 0, '', 'pediu ' || t.rito_pedido || ', adotado ' || t.rito_inicial, pr.url
           FROM consolidado.caso_rito_trajetoria t JOIN consolidado.processo pr ON pr.id_case = t.id_case AND pr.is_principal = 1
           WHERE t.trajetoria = 'adotado_diferente_do_pedido'"""),
)

_INSERT = """
INSERT INTO consolidado.alerta_auditoria (codigo, severidade, id_case, id_sei_process, id_sei_document, page, item_chave, detalhe, url)
SELECT t.codigo, t.severidade, f.* FROM ({rows}) f JOIN consolidado.alerta_tipo t ON t.codigo = ?
"""


def load_audit_flags(source: sqlite3.Connection) -> int:
    """Runs last: the flags read the consolidated tables, views and readings."""
    source.executemany("INSERT INTO consolidado.alerta_tipo (codigo, severidade, etapa, descricao, o_que_conferir) VALUES (?, ?, ?, ?, ?)",
                       [(f.code, f.severity, f.stage, f.description, f.what_to_check) for f in AUDIT_FLAG_TYPES])
    for flag in AUDIT_FLAG_TYPES:
        source.execute(_INSERT.format(rows=flag.rows_sql), (flag.code,))
    return source.execute("SELECT COUNT(*) FROM consolidado.alerta_auditoria").fetchone()[0]
