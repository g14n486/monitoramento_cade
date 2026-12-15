"""Triggers read from protocol titles. Each names the kind of a document, not what it decided (P-01).

Titles carry numbers, suffixes and party names ("Despacho SG 840", "Petição Exemplo"), so triggers
anchor on the leading type only. Real samples are titles seen in public case 08700.003978/2026-95.
"""

from case_timeline_builder.domain.event_vocabulary import ATTRIBUTE_CLASS, CLASS_INSTALLED, FINAL_JUDGMENT
from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers.factory import document_title_trigger as _document, event


ACT_TRIGGERS: tuple[Trigger, ...] = (
    _document("formulario_notificacao", r"^formulario de notificacao", "Peça inicial do AC: partes, operação e mercados informados.", premises=("P-01", "P-29"), real=("Formulário de Notificação de AC",),
              events=(event("notificacao_protocolada"),)),
    _document("notificacao", r"^notificacao\b", "Petição de notificação.", real=("Notificação",), negatives=("Recibo de Notificação de AC",)),
    _document("recibo_notificacao", r"^recibo de notificacao", "Comprovante do protocolo da notificação.", real=("Recibo de Notificação de AC",)),
    _document("edital", r"^edital\b", "Ato que dá publicidade à operação; o título não diz o rito (o texto do edital também não).", premises=("P-01", "P-29"),
              real=("Edital 487", "Edital 402", "Edital 149"), events=(event("edital_publicado"),)),
    _document("despacho", r"^despacho\b", "Despacho genérico; só o conteúdo informa o ato praticado.", synthetic=("Despacho 12",)),
    _document("despacho_sg", r"^despacho sg\b", "Despacho da Superintendência-Geral.", real=("Despacho SG 840",), supersedes=("document_title.despacho",)),
    _document("despacho_decisorio", r"^despacho decisorio", "Pode conter a decisão da SG; o resultado não se lê no título.", premises=("P-19",), real=("Despacho Decisório 412",), supersedes=("document_title.despacho",)),
    _document("despacho_ordinatorio", r"^despacho ordinatorio", "Ato de impulso do processo; não decide mérito.", real=("Despacho Ordinatório",), supersedes=("document_title.despacho",)),
    _document("despacho_instauracao", r"^despacho (?:sg )?instauracao (?P<classe>pp|ia|pa)\b", "Instaura PP, IA ou PA; o escopo está no conteúdo. A classe instaurada vem do título.",
              premises=("P-01", "P-03", "P-29", "P-30"), real=("Despacho SG Instauração PP 7", "Despacho SG Instauração IA 8", "Despacho SG Instauração PA 24"),
              events=(event(CLASS_INSTALLED, ATTRIBUTE_CLASS, to_group="classe", uppercase=True),), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_arquivamento", r"^despacho (?:sg )?arquivamento (?P<classe>pp|ia|pa)\b", "Arquiva PP, IA ou PA; os fundamentos estão no conteúdo.",
              premises=("P-01", "P-29"), real=("Despacho SG Arquivamento PP 8",), events=(event("arquivamento", "classe", to_group="classe", uppercase=True),),
              supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_encerramento", r"^despacho (?:sg )?encerramento (?P<classe>pa|ia|pp)\b(?: - (?P<resultado>[a-z]+))?", "Encerra a fase da SG; o resultado vem depois do hífen no título.",
              premises=("P-01", "P-19", "P-29"), real=("Despacho SG Encerramento PA - Condenação 12",), events=(event("encerramento", "resultado", to_group="resultado"),),
              supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_novas_alegacoes", r"^despacho (?:sg )?novas alegacoes", "Abre prazo para novas alegações.", premises=("P-01", "P-29"),
              real=("Despacho SG Novas Alegações 9",), events=(event("novas_alegacoes_abertas"),), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_conversao", r"^despacho (?:sg )?(?:de )?conversao", "Possível conversão de rito; só o conteúdo prova que houve determinação.",
              premises=("P-04",), synthetic=("Despacho SG Conversão de Rito",), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_complexidade", r"^despacho (?:sg )?(?:de )?complexidade", "Possível declaração de complexidade.",
              premises=("P-05",), synthetic=("Despacho de Complexidade",), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("relatorio", r"^relatorio\b", "Relatório (do Conselheiro, da SG ou de área técnica); a autoria e o conteúdo exigem leitura.", real=("Relatório Ato de Concentração",)),
    _document("retificacao", r"^retificacao\b", "Retifica peça anterior.", real=("Retificação",)),
    _document("informacao", r"^informacao\b", "Informação interna; exige leitura.", real=("Informação 1",)),
    _document("nota_tecnica", r"^nota tecnica", "Síntese técnica; histórico frequentemente recapitulativo, não necessariamente decisão.", real=("Nota Técnica 9",)),
    _document("parecer", r"^parecer\b", "Parecer; a autoria (SG, DEE, parte) só consta do conteúdo.", real=("Parecer",)),
    _document("parecer_economico", r"\bparecer economico", "Evidência de atuação econômica, inclusive quando o parecer foi juntado como anexo; autoria e beneficiário exigem o conteúdo.",
              premises=("P-14",), real=("Anexo 01 (Parecer Econômico)",), synthetic=("Parecer Econômico Exemplo",),
              supersedes=("document_title.parecer", "document_title.anexo")),
    _document("estudo", r"^estudo\b", "Estudo apresentado nos autos; autoria e método exigem o conteúdo.", premises=("P-14",), synthetic=("Estudo Econômico",)),
    _document("certidao_julgamento", r"^certidao de julgamento", "Certifica o julgamento pelo Tribunal; o resultado exige o texto.", premises=("P-18", "P-29"),
              real=("Certidão de Julgamento",), events=(event("julgado_pelo_tribunal"),), supersedes=("document_title.certidao",)),
    _document("certidao_distribuicao", r"^certidao de distribuicao", "Distribuição do processo a Conselheiro-Relator: o caso chegou ao Tribunal.", premises=("P-18", "P-29"),
              real=("Certidão de Distribuição de Processo",), events=(event("distribuido_ao_relator"),), supersedes=("document_title.certidao",)),
    _document("certidao_pauta", r"^certidao de inclusao de processo em pauta", "Inclusão em pauta de sessão de julgamento.", premises=("P-18", "P-29"),
              real=("Certidão de Inclusão de Processo em Pauta",), events=(event("incluido_em_pauta"),), supersedes=("document_title.certidao",)),
    _document("certidao_transito_julgado", r"^certidao de transito em julgado", "Decisão sem recurso pendente; encerra a fase decisória.", premises=("P-18", "P-29"),
              real=("Certidão de Trânsito em Julgado",), events=(event(FINAL_JUDGMENT),), supersedes=("document_title.certidao",)),
    _document("certidao", r"^certidao\b", "Certidão; não substitui a decisão que certifica.", premises=("P-18",), real=("Certidão", "Certidão de Ciência de Notificação")),
    _document("acordao", r"^acordao\b", "Decisão colegiada; o resultado exige o dispositivo.", premises=("P-18", "P-19"), synthetic=("Acórdão",)),
    _document("voto", r"^voto\b", "Voto individual não equivale à decisão colegiada.", premises=("P-18", "P-29"), real=("Voto Ato de Concentração", "Voto Embargos de Declaração"),
              events=(event("voto_juntado"),)),
    _document("ata", r"^ata\b", "Ata de reunião ou julgamento.", synthetic=("Ata de Julgamento",)),
    _document("acordo_controle_concentracoes", r"^(?:acc\b|acordo em controle)", "Acordo com remédios e obrigações; alcance só no conteúdo.", premises=("P-19", "P-29"), real=("Acordo em Controle de Concentrações (ACC)",),
              events=(event("acordo_firmado", "acordo", "ACC"),)),
    _document("termo_compromisso_cessacao", r"^(?:tcc\b|termo de compromisso)", "TCC não equivale a condenação.", premises=("P-19", "P-29"), synthetic=("TCC Exemplo",), events=(event("acordo_firmado", "acordo", "TCC"),)),
    _document("pedido_ingresso", r"^(?:pedido|peticao) de ingresso", "Pedido de terceiro; o deferimento é outro ato.", premises=("P-16",), synthetic=("Pedido de Ingresso Exemplo",)),
    _document("representacao", r"^representacao\b", "Origem de conduta: denunciante e alegações.", premises=("P-01", "P-29"), real=("Representação",),
              negatives=("Recibo de Peticionamento Representação",), events=(event("representacao_protocolada"),)),
    _document("denuncia", r"^denuncia\b", "Origem de conduta.", synthetic=("Denúncia",)),
    _document("defesa", r"^defesa\b", "Posição da parte; não prova acolhimento.", synthetic=("Defesa Exemplo",)),
    _document("recurso", r"^recurso\b", "Posição da parte; não prova acolhimento.", synthetic=("Recurso Exemplo",)),
    _document("embargos", r"^embargos\b", "Pedido de esclarecimento ou reforma; não prova acolhimento.", synthetic=("Embargos de Declaração",)),
    _document("memorial", r"^memorial\b", "Posição da parte.", synthetic=("Memorial Exemplo",)),
    _document("proposta", r"^proposta\b", "Proposta apresentada nos autos; natureza e destinatário exigem o conteúdo.", real=("Proposta alteração Condomínio Exemplo",)),
    _document("publicacao_dou", r"^publicacao no dou", "Publicação no Diário Oficial da União.", premises=("P-01", "P-29"), real=("Publicação no DOU",), events=(event("publicado_no_dou"),)),
    _document("solicitacao_acesso_restrito", r"^solicitacao de acesso ao processo restrito", "Pedido de acesso a autos restritos; não prova habilitação.", premises=("P-25",), real=("Solicitação de Acesso ao Processo Restrito",)),
)

INSTRUCTION_TRIGGERS: tuple[Trigger, ...] = (
    _document("questionario", r"^questionario\b", "Peça intitulada questionário: pode ser o questionário enviado ou a resposta preenchida (no caso de referência foram juntadas como documentos externos, o que sugere respostas). Indica tema, não conclusão, e não conta rodadas (P-23).", premises=("P-16", "P-23"), real=("Questionário Exemplo S.A.",)),
    _document("oficio", r"^oficio\b", "Ofício a agente consultado; não o torna terceiro habilitado.", premises=("P-16",), real=("Ofício 5772",)),
    _document("lista_presenca", r"^lista de presenca", "Participação observada em reunião; não prova mandato nem contratação.", premises=("P-17",), real=("Lista de Presença de reunião realizada em",)),
    _document("dilacao_prazo_deferida", r"^e-mail cade \(def\w*\.? dilacao prazo", "E-mail do órgão deferindo dilação de prazo de uma diligência.", premises=("P-16",),
              real=("E-mail Cade (Def. Dilação Prazo Quest. Dig - Exemplo)",), negatives=("E-mail (Exemplo FC",), supersedes=("document_title.email",)),
)

REPRESENTATION_TRIGGERS: tuple[Trigger, ...] = (
    _document("procuracao", r"^procuracao", "Outorga de poderes; poderes e outorgante exigem o texto.", premises=("P-22",), real=("Procuração", "Procuração (Exemplo)")),
    _document("substabelecimento", r"^substabelecimento", "Transferência de poderes; mudança de representação.", premises=("P-22",), real=("Substabelecimento", "Substabelecimento (Exemplo FC")),
    _document("renuncia", r"^renuncia", "Renúncia ao mandato; confirmar a quem se refere.", premises=("P-22",), real=("Renúncia",)),
    _document("revogacao", r"^revogacao", "Revogação de mandato.", premises=("P-22",), synthetic=("Revogação de Procuração",)),
)

ROUTINE_DOCUMENT_TRIGGERS: tuple[Trigger, ...] = (
    _document("peticao", r"^peticao\b", "Petição de parte ou terceiro; a posição exige o conteúdo.", premises=("P-15",), real=("Petição Exemplo", "Petição Requerentes")),
    _document("anexo", r"^anexo\b", "Anexo de outra peça; título genérico não significa irrelevância, mas o valor está no conteúdo.", real=("Anexo Doc. 10", "Anexo 08 (Consolidação das debêntures)")),
    _document("email", r"^e-mail\b", "Correspondência eletrônica juntada.", real=("E-mail", "E-mail Cade")),
    _document("recibo_protocolo", r"^recibo eletronico de protocolo", "Comprovante do peticionamento; identifica o protocolante, não o autor.", premises=("P-15",), real=("Recibo Eletrônico de Protocolo",)),
    _document("recibo_peticionamento", r"^recibo de peticionamento", "Comprovante de peticionamento (ex.: de representação); identifica o protocolante, não o autor.", premises=("P-15",),
              real=("Recibo de Peticionamento Representação",), supersedes=("document_title.representacao",)),
    _document("comprovante", r"^comprovante\b", "Comprovante genérico.", real=("Comprovante", "Comprovante de recebimento")),
    _document("guia_recolhimento", r"^guia de recolhimento", "Guia de taxa processual (GRU); indica pagamento, não decisão.", real=("Guia de Recolhimento da União (GRU)",)),
    _document("aviso_recebimento", r"^aviso de recebimento", "Aviso de recebimento (AR) de correspondência; prova a ciência, não o conteúdo.", real=("Aviso de Recebimento (AR)",)),
    _document("planilha", r"^planilha\b", "Planilha juntada; exige leitura.", real=("Planilha",)),
    _document("correspondencia", r"^correspondencia\b", "Correspondência juntada.", real=("Correspondência",)),
    _document("processo_finalistico_vinculado", r"^finalistico:", "Processo vinculado listado entre os documentos (ex.: representação que deu origem ao caso); não é peça.", real=("Finalístico: Representação",)),
    _document("lista_generica", r"^lista$", "Lista juntada sem tipo; exige leitura.", real=("Lista",)),
    _document("documento_generico", r"^documento\b", "Título genérico; o valor está no conteúdo.", real=("Documento",)),
)

DOCUMENT_TITLE_TRIGGERS: tuple[Trigger, ...] = ACT_TRIGGERS + INSTRUCTION_TRIGGERS + REPRESENTATION_TRIGGERS + ROUTINE_DOCUMENT_TRIGGERS
