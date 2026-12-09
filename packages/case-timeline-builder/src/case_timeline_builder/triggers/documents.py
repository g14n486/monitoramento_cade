"""Triggers read from protocol titles. Each names the kind of a document, not what it decided (P-01).

Titles carry numbers, suffixes and party names ("Despacho SG 840", "Petição Exemplo"), so triggers
anchor on the leading type only. Real samples are titles seen in public case 08700.003978/2026-95.
"""

from ..trigger import Trigger
from .factory import document_title_trigger as _document


ACT_TRIGGERS: tuple[Trigger, ...] = (
    _document("formulario_notificacao", r"^formulario de notificacao", "Peça inicial do AC: partes, operação e mercados informados.", real=("Formulário de Notificação de AC",)),
    _document("notificacao", r"^notificacao\b", "Petição de notificação.", real=("Notificação",), negatives=("Recibo de Notificação de AC",)),
    _document("recibo_notificacao", r"^recibo de notificacao", "Comprovante do protocolo da notificação.", real=("Recibo de Notificação de AC",)),
    _document("edital", r"^edital\b", "Ato que dá publicidade à operação; indica o rito adotado.", real=("Edital 487",)),
    _document("despacho", r"^despacho\b", "Despacho genérico; só o conteúdo informa o ato praticado.", synthetic=("Despacho 12",)),
    _document("despacho_sg", r"^despacho sg\b", "Despacho da Superintendência-Geral.", real=("Despacho SG 840",), supersedes=("document_title.despacho",)),
    _document("despacho_decisorio", r"^despacho decisorio", "Pode conter a decisão da SG; o resultado não se lê no título.", premises=("P-19",), real=("Despacho Decisório 412",), supersedes=("document_title.despacho",)),
    _document("despacho_ordinatorio", r"^despacho ordinatorio", "Ato de impulso do processo; não decide mérito.", real=("Despacho Ordinatório",), supersedes=("document_title.despacho",)),
    _document("despacho_instauracao", r"^despacho (?:sg )?instauracao (?P<classe>pp|ia|pa)\b", "Instaura PP, IA ou PA; o escopo está no conteúdo.",
              premises=("P-01", "P-03"), synthetic=("Despacho SG Instauração IA",), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_conversao", r"^despacho (?:sg )?(?:de )?conversao", "Possível conversão de rito; só o conteúdo prova que houve determinação.",
              premises=("P-04",), synthetic=("Despacho SG Conversão de Rito",), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("despacho_complexidade", r"^despacho (?:sg )?(?:de )?complexidade", "Possível declaração de complexidade.",
              premises=("P-05",), synthetic=("Despacho de Complexidade",), supersedes=("document_title.despacho", "document_title.despacho_sg")),
    _document("nota_tecnica", r"^nota tecnica", "Síntese técnica; histórico frequentemente recapitulativo, não necessariamente decisão.", real=("Nota Técnica 9",)),
    _document("parecer", r"^parecer\b", "Parecer; a autoria (SG, DEE, parte) só consta do conteúdo.", real=("Parecer",)),
    _document("parecer_economico", r"\bparecer economico", "Evidência de atuação econômica, inclusive quando o parecer foi juntado como anexo; autoria e beneficiário exigem o conteúdo.",
              premises=("P-14",), real=("Anexo 01 (Parecer Econômico)",), synthetic=("Parecer Econômico Exemplo",),
              supersedes=("document_title.parecer", "document_title.anexo")),
    _document("estudo", r"^estudo\b", "Estudo apresentado nos autos; autoria e método exigem o conteúdo.", premises=("P-14",), synthetic=("Estudo Econômico",)),
    _document("certidao", r"^certidao\b", "Certidão; não substitui a decisão que certifica.", premises=("P-18",), real=("Certidão",)),
    _document("acordao", r"^acordao\b", "Decisão colegiada; o resultado exige o dispositivo.", premises=("P-18", "P-19"), synthetic=("Acórdão",)),
    _document("voto", r"^voto\b", "Voto individual não equivale à decisão colegiada.", premises=("P-18",), synthetic=("Voto Conselheiro",)),
    _document("ata", r"^ata\b", "Ata de reunião ou julgamento.", synthetic=("Ata de Julgamento",)),
    _document("acordo_controle_concentracoes", r"^(?:acc\b|acordo em controle)", "Acordo com remédios e obrigações; alcance só no conteúdo.", premises=("P-19",), synthetic=("ACC Exemplo",)),
    _document("termo_compromisso_cessacao", r"^(?:tcc\b|termo de compromisso)", "TCC não equivale a condenação.", premises=("P-19",), synthetic=("TCC Exemplo",)),
    _document("pedido_ingresso", r"^(?:pedido|peticao) de ingresso", "Pedido de terceiro; o deferimento é outro ato.", premises=("P-16",), synthetic=("Pedido de Ingresso Exemplo",)),
    _document("representacao", r"^representacao\b", "Origem de conduta: denunciante e alegações.", synthetic=("Representação",)),
    _document("denuncia", r"^denuncia\b", "Origem de conduta.", synthetic=("Denúncia",)),
    _document("defesa", r"^defesa\b", "Posição da parte; não prova acolhimento.", synthetic=("Defesa Exemplo",)),
    _document("recurso", r"^recurso\b", "Posição da parte; não prova acolhimento.", synthetic=("Recurso Exemplo",)),
    _document("embargos", r"^embargos\b", "Pedido de esclarecimento ou reforma; não prova acolhimento.", synthetic=("Embargos de Declaração",)),
    _document("memorial", r"^memorial\b", "Posição da parte.", synthetic=("Memorial Exemplo",)),
    _document("proposta", r"^proposta\b", "Proposta apresentada nos autos; natureza e destinatário exigem o conteúdo.", real=("Proposta alteração Condomínio Exemplo",)),
    _document("publicacao_dou", r"^publicacao no dou", "Publicação no Diário Oficial da União.", real=("Publicação no DOU",)),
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
    _document("comprovante", r"^comprovante\b", "Comprovante genérico.", real=("Comprovante", "Comprovante de recebimento")),
    _document("documento_generico", r"^documento\b", "Título genérico; o valor está no conteúdo.", real=("Documento",)),
)

DOCUMENT_TITLE_TRIGGERS: tuple[Trigger, ...] = ACT_TRIGGERS + INSTRUCTION_TRIGGERS + REPRESENTATION_TRIGGERS + ROUTINE_DOCUMENT_TRIGGERS
