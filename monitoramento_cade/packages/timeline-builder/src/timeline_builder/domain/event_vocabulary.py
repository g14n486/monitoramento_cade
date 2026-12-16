"""The names of the events and attributes the state of a case is read from (class, rite, complexity).

One place, so that a trigger or a text rule that declares an event and the modules that derive a state from it
cannot drift apart: renaming one name here renames it everywhere, and a test checks that every name is produced.
"""

ATTRIBUTE_CLASS, ATTRIBUTE_RITE, ATTRIBUTE_COMPLEXITY = "classe", "rito", "complexidade"

CLASS_INSTALLED = "instauracao"
CLASS_CHANGED = "classe_convertida"
RITE_REQUESTED = "rito_pedido"
RITE_ADOPTED = "rito_adotado"
RITE_CHANGED = "rito_convertido"
COMPLEXITY_DECLARED = "complexidade_declarada"
ARCHIVED = "arquivamento"
PHASE_CLOSED = "encerramento"
FINAL_JUDGMENT = "transito_em_julgado"
CASE_TYPE_AT_COLLECTION = "tipo_cadastral_na_coleta"
# The dispositive part of a decision (the outcome), read from the text: the SG's despacho or the "Decisão:" field of the
# Plenary's certidão de julgamento. A session with no decision (a request to review, an adjournment) says the title's
# "julgado_pelo_tribunal" did not happen in that session.
# The decision events name the deciding body in the words of the author roles (superintendencia_geral, tribunal).
SG_DECISION = "decisao_superintendencia_geral"
PLENARY_DECISION = "decisao_tribunal"
SESSION_WITHOUT_DECISION = "sessao_sem_decisao"
JUDGED_BY_TITLE = "julgado_pelo_tribunal"
OUTCOME_EVENTS = (SG_DECISION, PLENARY_DECISION)
# The closed list of outcomes a decision rule may give; a new outcome is added here first (a typo in the catalogue is refused).
OUTCOMES = ("aprovado_sem_restricoes", "impugnado_ao_tribunal", "aprovado_com_acc", "condenacao", "tcc_homologado", "embargos_julgados")
NO_DECISION = "pedido_de_vista_ou_adiamento"  # the only value of a session without decision
OUTCOMES_OF_EVENT = {SG_DECISION: OUTCOMES, PLENARY_DECISION: OUTCOMES, SESSION_WITHOUT_DECISION: (NO_DECISION,)}

RITES = ("sumario", "ordinario")
# The stage of an AC on a document's date, from what earlier documents decided (adoption or conversion), never from the cadastral
# type: that is read at collection, after any conversion, and would hide it. A rule may be limited to the stages where its fact can happen.
RITE_NOT_PROVEN = "sem_prova"
RITE_STAGES = (RITE_NOT_PROVEN, *RITES)
CLOSING_BASES = (ARCHIVED, PHASE_CLOSED, FINAL_JUDGMENT)

# What each attribute's state is read from, strongest evidence first.
CLASS_EVIDENCE = ((CLASS_INSTALLED, CLASS_CHANGED), (CASE_TYPE_AT_COLLECTION,))
RITE_DECIDED = (RITE_ADOPTED, RITE_CHANGED)  # a request is not a decision: it never sets the stage
RITE_EVIDENCE = (RITE_DECIDED, (RITE_REQUESTED,), (CASE_TYPE_AT_COLLECTION,))
COMPLEXITY_EVIDENCE = ((COMPLEXITY_DECLARED,),)

# Events that close the phase the case was in; an instauração opens one.
PHASE_OPENING = (CLASS_INSTALLED,)
PHASE_CLOSING = (ARCHIVED, PHASE_CLOSED)

# What a text rule may declare: a rule in the catalogue naming anything else is a typo, refused when the catalogue loads.
TEXT_RULE_EVENT_TYPES = (RITE_REQUESTED, RITE_ADOPTED, RITE_CHANGED, COMPLEXITY_DECLARED, CLASS_INSTALLED, ARCHIVED, PHASE_CLOSED, FINAL_JUDGMENT,
                         SG_DECISION, PLENARY_DECISION, SESSION_WITHOUT_DECISION)
TEXT_RULE_ATTRIBUTES = ("", ATTRIBUTE_CLASS, ATTRIBUTE_RITE, ATTRIBUTE_COMPLEXITY)
