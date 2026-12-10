"""Premises: the interpretive claims every trigger and variable rests on, each traceable to the reference.

Source: "Processos do CADE: funcionamento, evolução e fontes documentais" (referência documental v2).
``coverage`` says how a premise is honoured: by triggers, by the variable catalogue, by a design
constraint, or not yet (``PENDING``, listed as a gap in the generated documentation).
"""

from dataclasses import dataclass
from enum import StrEnum


class Coverage(StrEnum):
    TRIGGERS = "triggers"
    VARIABLES = "variables"
    DESIGN = "design"
    PENDING = "pending"


@dataclass(frozen=True, slots=True)
class Premise:
    premise_id: str
    text: str
    reference_section: str
    coverage: Coverage


PREMISES: tuple[Premise, ...] = (
    Premise("P-01", "O tipo ou título documental é gatilho de investigação; o conteúdo da peça é que confirma o fato. Por isso uma linha 'a preencher' aponta a peça-fonte, e o valor só entra depois de lida a peça.", "§10", Coverage.TRIGGERS),
    Premise("P-02", "Natureza, classe processual, subtipo, rito, complexidade e etapa são dimensões distintas e vivem em variáveis separadas.", "§1", Coverage.VARIABLES),
    Premise("P-03", "A classe (IA, PP, PA, APAC) não determina a natureza: IA não significa conduta unilateral, APAC não significa necessariamente gun jumping.", "§1", Coverage.VARIABLES),
    Premise("P-04", "O rito cadastrado não prova o rito adotado: só o ato de conversão documenta a mudança, e um parecer recente que diz ordinário não prova que começou ordinário. O histórico do rito se lê nas peças que o definem ou alteram.", "§2.1", Coverage.VARIABLES),
    Premise("P-05", "Complexidade exige declaração expressa e não é um terceiro rito.", "§2.1", Coverage.VARIABLES),
    Premise("P-06", "'Processo concluído na unidade' é conclusão local, não do processo: é preciso verificar as demais unidades e os eventos posteriores.", "§6", Coverage.TRIGGERS),
    Premise("P-07", "Um andamento explícito de anexação comprova a ocorrência e o destino, mas não o motivo nem o resultado de mérito; a vigência depende de eventuais reversões.", "§6, §10", Coverage.TRIGGERS),
    Premise("P-08", "Anexação cessa a tramitação autônoma e caracteriza encerramento por anexação, não arquivamento por mérito.", "§6", Coverage.VARIABLES),
    Premise("P-09", "Reabertura é possível retomada; a etapa seguinte exige a confirmação de atos posteriores.", "§6", Coverage.TRIGGERS),
    Premise("P-10", "Cancelamento e retificação invalidam as evidências anteriores e as linhas derivadas delas; as linhas permanecem na tabela, marcadas como invalidadas.", "§7, §10", Coverage.TRIGGERS),
    Premise("P-11", "Data efetiva, data do documento, data de juntada, data do andamento e data da coleta são conceitos distintos; cada linha diz em qual deles se apoia.", "§7", Coverage.DESIGN),
    Premise("P-12", "A cronologia ordena por data efetiva, não pela ordem de leitura; uma peça recente pode relatar um evento antigo sem comprová-lo na mesma data.", "§7, §10", Coverage.DESIGN),
    Premise("P-13", "A ausência de documento público não prova a inexistência do fato: peças restritas e apartados não aparecem na lista pública e são registrados como sinais de acesso restrito.", "§11", Coverage.VARIABLES),
    Premise("P-14", "Atuação econômica observada não comprova vigência contratual: primeira e última aparição documental não equivalem a início e fim de contrato.", "§4", Coverage.VARIABLES),
    Premise("P-15", "Remetente/protocolante, autor, signatário e parte são papéis distintos.", "§4", Coverage.VARIABLES),
    Premise("P-16", "Agentes consultados (ofício, questionário) não são terceiros habilitados; o questionário indica tema de investigação, não conclusão.", "§4, §5", Coverage.VARIABLES),
    Premise("P-17", "Lista de presença prova participação observada, não mandato nem contratação.", "§9", Coverage.VARIABLES),
    Premise("P-18", "Julgamento, definitividade e arquivamento são marcos distintos; a certidão não substitui a decisão.", "§8, §9", Coverage.VARIABLES),
    Premise("P-19", "O resultado depende do conteúdo da decisão: o título de uma peça de desfecho não revela o resultado, por parte ou global.", "§5, §9", Coverage.VARIABLES),
    Premise("P-20", "Uma variável que não se aplica ao perfil do processo não recebe linhas; a falta de linha não afirma que o fato não existe.", "§8, §11", Coverage.DESIGN),
    Premise("P-21", "Processos vinculados mantêm identidades distintas: atores e resultados não são compartilhados automaticamente.", "§6", Coverage.TRIGGERS),
    Premise("P-22", "Procuração, substabelecimento, renúncia e revogação alteram a representação; poderes, outorgante e escritório exigem o texto da peça.", "§4, §9", Coverage.VARIABLES),
    Premise("P-23", "Rodadas DIAP agrupam ofícios, questionários, respostas e andamentos da mesma diligência; não se conta cada destinatário como uma rodada.", "§11", Coverage.PENDING),
    Premise("P-24", "Etapas futuras são condicionais: a tabela registra o que já aconteceu e não calcula percentual de conclusão nem prazo restante.", "§3, §11", Coverage.DESIGN),
    Premise("P-25", "Peças de acesso externo, listas de presença e e-mails são evidência indiciária de afiliação ou participação, nunca de cliente ou representação.", "§4, §9", Coverage.TRIGGERS),
    Premise("P-26", "Um valor lido do texto de uma peça é gravado à parte (valor registrado), ligado à peça-fonte e a quem o registrou; reconstruir a tabela nunca o apaga.", "§3, §10", Coverage.DESIGN),
    Premise("P-27", "O papel de um interessado depende do tipo de caso e, sem leitura do conteúdo, é hipótese; o CNAE vem só do texto dos documentos, e um valor sem dono provado é guardado com os candidatos em vez de descartado.", "§4, §10", Coverage.VARIABLES),
    Premise("P-28", "Participação de consultoria ou escritório se prova pelo documento ou andamento em que aparece; domínio de e-mail e acesso externo são indício, nome no título ou no texto de peça relevante ao tipo de caso é evidência direta; a parte beneficiada só se afirma quando compartilha o parágrafo, o título ou o documento.", "§4, §9", Coverage.DESIGN),
    Premise("P-29", "Um fato datado (evento) tem a data do documento ou do andamento que o prova; a data de coleta só vale como último recurso e é marcada como tal. Evento de título prova que o ato existe, não o que ele decidiu.", "§3, §11", Coverage.TRIGGERS),
    Premise("P-30", "A mudança de classe (PP para IA para PA) é derivada da ordem das instaurações datadas; cada mudança aponta o documento que a prova e nunca é inventada quando falta a instauração anterior.", "§3, §5", Coverage.DESIGN),
    Premise("P-31", "O rito só é lido do texto: pedido da parte (formulário), adoção pela SG (parecer, despacho, voto) e conversão explícita. Mudança de rito é derivada de dois valores adotados diferentes ou de conversão explícita; sem texto lido, só resta o tipo cadastral, datado da coleta.", "§5, §6", Coverage.DESIGN),
    Premise("P-32", "Todo interessado do cabeçalho do SEI é mantido como parte, inclusive pessoas e nomes repetidos; o cabeçalho não diz o papel. O papel só é afirmado quando a legenda de uma peça (Representantes, Representadas, Requerentes, Advogados) nomeia a parte, e cada papel aponta a peça, a página e o trecho.", "decisão do projeto (D-19)", Coverage.DESIGN),
    Premise("P-33", "Uma menção a um termo (rito ordinário, complexo, instauração) não prova um fato: a camada de auditoria lista as menções com contexto e diz se alguma regra as lê; só regra com amostra real e negativos vira evento.", "decisão do projeto", Coverage.DESIGN),
    Premise("P-34", "Quem escreveu o trecho decide o que ele prova: pedido de parte, ementa da SG e citação de ato anterior são fatos diferentes, e anexo ou petição de terceiro não afirmam o rito adotado.", "decisão do projeto (D-18)", Coverage.DESIGN),
    Premise("P-35", "Resposta de modelo ou de pessoa a uma pergunta sobre um documento é proposta: confere-se em código (campos, lista fechada, trecho literal na página) e só vira valor do processo com a confirmação de quem a revisou, guardando quem respondeu e quem confirmou.", "decisão do projeto", Coverage.DESIGN),
)

PREMISE_IDS = frozenset(premise.premise_id for premise in PREMISES)
