"""Variables: the facts about a case that change over time and are filled from specific source documents.

Each variable names the document kinds that can fill it (``source_document_kinds``) and the profiles it
applies to. A variable with source documents gets one row to fill per matching document; one filled from
movements or the cadastral type gets its rows already filled by the triggers.
"""

from dataclasses import dataclass

from case_timeline_builder.domain.case_profiles import PROFILES

ALL_PROFILES = tuple(PROFILES)
_CONDUCT_PROFILES = ("pp", "ia", "pa", "apac", "desconhecido")


@dataclass(frozen=True, slots=True)
class Variable:
    key: str
    description: str
    expected_value: str
    applies_to: tuple[str, ...]
    premises: tuple[str, ...]
    source_document_kinds: tuple[str, ...] = ()
    filled_from_case_data: bool = False


VARIABLES: tuple[Variable, ...] = (
    Variable("classe_processual", "Classe do processo no SEI.", "classe: AC, PP, IA, PA, APAC ou CONSULTA", ALL_PROFILES, ("P-02", "P-03")),
    Variable("natureza", "Natureza do processo (a classe não a determina).", "natureza: ato_de_concentracao, apac, consulta_concorrencial, ...", ALL_PROFILES, ("P-02", "P-03")),
    Variable("rito", "Rito do AC e as peças que o definem ou o alteram ao longo do tempo (sumário que virou ordinário).", "rito: sumario ou ordinario", ("ac",), ("P-02", "P-04"),
             ("edital", "despacho_sg", "despacho_decisorio", "despacho_conversao")),
    Variable("complexidade", "Declaração de complexidade do AC.", "complexo: sim ou nao", ("ac",), ("P-05",),
             ("despacho_sg", "despacho_decisorio", "despacho_complexidade")),
    Variable("representadas", "Quem são as representadas (e inclusões e exclusões ao longo do processo).", "representadas: lista de nomes, e se são denunciadas ou formalmente investigadas", _CONDUCT_PROFILES, ("P-03",),
             ("representacao", "despacho_instauracao", "despacho_sg", "nota_tecnica")),
    Variable("advogados_e_escritorios", "Procurações, substabelecimentos, renúncias e revogações: quem representa quem.", "outorgante, outorgado, escritorio, poderes", ALL_PROFILES, ("P-22",),
             ("procuracao", "substabelecimento", "renuncia", "revogacao")),
    Variable("consultorias_economicas", "Atuação econômica nos autos (pareceres e estudos).", "consultoria, economistas, beneficiaria", ALL_PROFILES, ("P-14",),
             ("parecer_economico", "estudo")),
    Variable("terceiros_interessados", "Pedidos de ingresso de terceiros e o que foi decidido.", "terceiro, decisao", ALL_PROFILES, ("P-16",), ("pedido_ingresso",)),
    Variable("diligencias", "Ofícios, questionários e dilações de prazo (rodadas ainda não agrupadas, P-23).", "destinatario, tema, prazo", ALL_PROFILES, ("P-16", "P-23"),
             ("oficio", "questionario", "dilacao_prazo_deferida")),
    Variable("reunioes", "Reuniões documentadas por lista de presença ou ata.", "participantes, data", ALL_PROFILES, ("P-17",), ("lista_presenca", "ata")),
    Variable("resultado", "Decisão que encerra ou define o processo e seu resultado, global ou por parte.", "resultado, decisor, partes", ALL_PROFILES, ("P-18", "P-19"),
             ("despacho_decisorio", "acordao", "voto", "acordo_controle_concentracoes", "termo_compromisso_cessacao", "certidao")),
    Variable("partes_interessadas", "Interessados do processo, o papel que o tipo de caso sugere e os CNAEs lidos nos documentos.",
             "nome, papel, papel_base, cnaes, cnaes_origem, cnpj, cnaes_candidatos", ALL_PROFILES, ("P-03", "P-27"), filled_from_case_data=True),
    Variable("situacao_de_tramitacao", "Anexação, desanexação e arquivamento vistos nos andamentos.", "situacao: anexado, desanexado, arquivado", ALL_PROFILES, ("P-07", "P-08")),
    Variable("processos_vinculados", "Processos ligados a este (anexos, apartados, documentos movidos).", "relacao, processo", ALL_PROFILES, ("P-21",)),
    Variable("acesso_restrito", "Sinais de peças ou processos restritos que a lista pública não mostra.", "sinal, processo ou documento", ALL_PROFILES, ("P-13",)),
    Variable("conclusao_e_reabertura_na_unidade", "Conclusões e reaberturas feitas por cada unidade.", "evento: concluido ou reaberto, unidade", ALL_PROFILES, ("P-06", "P-09")),
    Variable("acessos_externos", "Acessos externos concedidos ou cancelados (nome e domínio do e-mail).", "evento, nome, dominio", ALL_PROFILES, ("P-25",)),
    Variable("protocolantes_externos", "Usuários externos que peticionaram.", "nome", ALL_PROFILES, ("P-15",)),
    Variable("documentos_cancelados", "Documentos cancelados, vistos nos andamentos (o portal os retira da lista).", "documento", ALL_PROFILES, ("P-10",)),
    Variable("publicacoes_oficiais", "Peças publicadas em veículo oficial.", "documento, titulo", ALL_PROFILES, ("P-01",), ("publicacao_dou",)),
)

VARIABLES_BY_KEY: dict[str, Variable] = {variable.key: variable for variable in VARIABLES}


def variables_read_from(document_kind: str) -> tuple[Variable, ...]:
    return tuple(variable for variable in VARIABLES if document_kind in variable.source_document_kinds)
