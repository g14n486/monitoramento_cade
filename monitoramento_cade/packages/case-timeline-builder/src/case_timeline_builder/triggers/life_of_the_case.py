"""Triggers read from movements about the life of the case: units, links, attachments, cancellations (P-06 to P-10, P-21).

Real samples come from public case 08700.003978/2026-95 with personal names removed. A trigger without
a real sample is a hypothesis from the reference: it fills, but is flagged so on every row it produces.
"""

from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers.factory import fill, movement_trigger

_NUMBER = r"\d{5}\.\d{6}/\d{4}-\d{2}"
_APPENDIX_NUMBER = rf"(?:sob|de)\s+(?:o\s+)?n\.?[º°o]\.?\s*(?P<destino>{_NUMBER})"
_UNIT = "conclusao_e_reabertura_na_unidade"
_STATUS = "situacao_de_tramitacao"
_LINKS = "processos_vinculados"
_RESTRICTED = "acesso_restrito"

LIFE_OF_THE_CASE_TRIGGERS: tuple[Trigger, ...] = (
    movement_trigger("unit_concluded", r"^conclusao do processo na unidade", "Conclusão feita por uma unidade; não encerra o processo (outras unidades podem seguir).",
                     ("P-06",), (fill(_UNIT, {"evento": "concluido"}, unit_as="unidade"),),
                     real=("Conclusão do processo na unidade",), negatives=("Processo recebido na unidade",)),
    movement_trigger("unit_reopened", r"^reabertura do processo na unidade", "Reabertura local numa unidade; confirmar atos posteriores antes de concluir retomada.",
                     ("P-09",), (fill(_UNIT, {"evento": "reaberto"}, unit_as="unidade"),),
                     real=("Reabertura do processo na unidade",), negatives=("Conclusão do processo na unidade",)),
    movement_trigger("attached", rf"anexado ao processo (?P<destino>{_NUMBER})", "O andamento prova a anexação e o destino; motivo e vigência dependem de outros atos.",
                     ("P-07", "P-08"), (fill(_STATUS, {"situacao": "anexado"}, {"destino": "destino"}), fill(_LINKS, {"relacao": "anexado_a"}, {"processo": "destino"})),
                     synthetic=("Anexado ao processo 08700.001354/2020-48",), negatives=("Desanexado do processo 08700.001354/2020-48",)),
    movement_trigger("detached", rf"desanexad[oa] (?:do|ao|de) processo (?P<origem>{_NUMBER})", "Reverte uma anexação: reavaliar a autonomia do processo.",
                     ("P-07",), (fill(_STATUS, {"situacao": "desanexado"}, {"origem": "origem"}), fill(_LINKS, {"relacao": "desanexado_de"}, {"processo": "origem"})),
                     synthetic=("Desanexado do processo 08700.001354/2020-48",)),
    movement_trigger("attachment_received", rf"^processo (?P<anexo>{_NUMBER}) anexado", "Outro processo foi anexado a este; motivo e vigência dependem de outros atos.",
                     ("P-07", "P-08"), (fill(_LINKS, {"relacao": "anexo_recebido"}, {"processo": "anexo"}),),
                     real=("Processo 08700.000271/2022-01 anexado",), negatives=("Processo 08700.000271/2022-01 desanexado. erro técnico",)),
    movement_trigger("attachment_removed", rf"^processo (?P<anexo>{_NUMBER}) desanexado", "Reverte uma anexação; o motivo costuma vir depois do ponto.",
                     ("P-07",), (fill(_LINKS, {"relacao": "anexo_retirado"}, {"processo": "anexo"}),),
                     real=("Processo 08700.000271/2022-01 desanexado. erro técnico", "Processo 08700.000271/2022-01 desanexado. processo restrito")),
    movement_trigger("archived", r"processo (?:foi )?arquivado|arquivamento do processo|arquivad[oa] o processo|concluid[oa] e arquivad[oa]",
                     "Possível encerramento; o fundamento e o alcance só constam do despacho.", ("P-18",), (fill(_STATUS, {"situacao": "arquivado"}),),
                     synthetic=("Processo arquivado",), negatives=("Conclusão do processo na unidade", "Reabertura do processo na unidade")),
    movement_trigger("related", rf"\brelacionado ao processo (?P<processo>{_NUMBER})", "Vínculo entre autos; não presume encerramento nem compartilha atores.",
                     ("P-21",), (fill(_LINKS, {"relacao": "relacionado"}, {"processo": "processo"}),),
                     synthetic=("Relacionado ao processo 08700.001354/2020-48",), negatives=("Desrelacionado do processo 08700.001354/2020-48",)),
    movement_trigger("unrelated", rf"desrelacionado (?:do|ao|de) processo (?P<processo>{_NUMBER})", "Remove um vínculo registrado antes.",
                     ("P-21",), (fill(_LINKS, {"relacao": "desrelacionado"}, {"processo": "processo"}),),
                     synthetic=("Desrelacionado do processo 08700.001354/2020-48",)),
    movement_trigger("split", r"\bdesmembr", "Separação: os autos resultantes precisam ser identificados.", ("P-21",),
                     (fill(_LINKS, {"relacao": "desmembramento"}),), synthetic=("Desmembramento do processo",)),
    movement_trigger("restricted_appendix_created", rf"^(?:gerado )?apartado.*?{_APPENDIX_NUMBER}", "Vínculo documental com um apartado de acesso restrito; registra os limites de acesso.",
                     ("P-21", "P-13"), (fill(_LINKS, {"relacao": "apartado_restrito"}, {"processo": "destino"}), fill(_RESTRICTED, {"sinal": "apartado_restrito"}, {"processo": "destino"})),
                     real=("Gerado apartado de acesso à Empresa Exemplo Ltda. de nº 08700.005426/2019-45", "Apartado de acesso às requerentes de nº 08700.005428/2019-81",
                           "Gerado apartado de acesso restrito ao Cade e às Requerentes sob nº 08700.004007/2026-62",
                           "Gerado apartado de acesso restrito à Empresa Exemplo S.A sob o n.º 08700.008683/2026-13.")),
    movement_trigger("restricted_case_generated", r"^processo restrito gerado", "O próprio processo foi gerado como de acesso restrito.", ("P-13",),
                     (fill(_RESTRICTED, {"sinal": "processo_restrito"}),),
                     real=("Processo restrito gerado, AC de Acesso Restrito - RICADE (Art. 110, §2º, RICADE)",)),
    movement_trigger("restricted_document_moved", r"movido (?:para o|do) processo (?P<processo>" + _NUMBER + r").*restrit", "Peça restrita deslocada entre processos: some da lista pública deste processo.",
                     ("P-13", "P-21"), (fill(_RESTRICTED, {"sinal": "documento_restrito_movido"}, {"processo": "processo"}),),
                     real=("Documento 1745526 (Formulário de Notificação de AC) movido para o processo 08700.004007/2026-62. docs restritos",),
                     negatives=("Documento 1746057 (Solicitação de Acesso ao Processo Restrito) movido do processo 08700.004024/2026-08. Doc ref. aos Requerentes",)),
    movement_trigger("document_moved_out", rf"movido para o processo (?P<destino>{_NUMBER})", "Peça deslocada para outro processo; a cobertura documental deste processo diminui.",
                     ("P-21",), (fill(_LINKS, {"relacao": "documento_movido_para"}, {"processo": "destino"}),),
                     real=("Documento 1745526 (Formulário de Notificação de AC) movido para o processo 08700.004007/2026-62. docs restritos",)),
    movement_trigger("document_moved_in", rf"movido do processo (?P<origem>{_NUMBER})", "Peça vinda de outro processo; mantém a identidade dos autos de origem.",
                     ("P-21",), (fill(_LINKS, {"relacao": "documento_movido_de"}, {"processo": "origem"}),),
                     real=("Documento 1746057 (Solicitação de Acesso ao Processo Restrito) movido do processo 08700.004024/2026-08. Doc ref. aos Requerentes",)),
    movement_trigger("joined_to_appendix", r"^juntado .* em apartado", "Peças juntadas num apartado de acesso restrito: não estão disponíveis neste processo.",
                     ("P-13", "P-21"), (fill(_RESTRICTED, {"sinal": "juntada_em_apartado"}),),
                     real=("Juntado E-mail e Anexo SEI 1745719 e 1745722 em apartado de acesso restrito aos Requerentes",)),
    movement_trigger("document_cancelled", r"cancelad[oa] documento (?P<document_id>\d+)", "Invalida o documento e as linhas derivadas dele; a própria linha de cancelamento nunca é invalidada.",
                     ("P-10",), (fill("documentos_cancelados", captured={"documento": "document_id"}),),
                     real=("Cancelado documento 1796923 (Lista de Presença). Conforme solicitado no e-mail 1845705",)),
)
