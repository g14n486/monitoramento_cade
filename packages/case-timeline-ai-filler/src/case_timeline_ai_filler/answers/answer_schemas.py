"""What may be asked about a document and what an answer may look like: the closed lists the answers are checked against.

One schema per variable of the timeline builder. A field with ``allowed`` values only accepts one of them; a
``party_list`` field only accepts names of parties the case already has. Dates, SEI numbers and pages are never
fields: they come from the document's metadata, not from an answer.
"""

from dataclasses import dataclass

from case_timeline_ai_filler.cloze.item_variables import ITEM_VARIABLES
from case_timeline_builder.domain.event_vocabulary import ATTRIBUTE_COMPLEXITY, ATTRIBUTE_RITE, COMPLEXITY_DECLARED, RITE_ADOPTED, RITE_CHANGED


@dataclass(frozen=True, slots=True)
class AnswerField:
    name: str
    allowed: tuple[str, ...] = ()
    party_list: bool = False


@dataclass(frozen=True, slots=True)
class AnswerSchema:
    variable: str
    question: str
    fields: tuple[AnswerField, ...]
    topic_subjects: tuple[str, ...]  # subjects of dict/termos_*.csv that point at the pages worth reading
    covered_by_events: tuple[str, ...] = ()  # a document where a text rule already found one of these events needs no pack
    state_attribute: str = ""  # the attribute of the case's state this variable answers; once a rule proved it (by one of the events above), later documents need no pack

    @property
    def field_names(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.fields)

    @property
    def uses_party_names(self) -> bool:
        return any(f.party_list for f in self.fields)

    def describe(self) -> dict[str, object]:
        return {f.name: list(f.allowed) if f.allowed else "lista de nomes de partes do caso" for f in self.fields}


SCHEMAS: tuple[AnswerSchema, ...] = (
    AnswerSchema("rito", "Em que rito este documento diz que o ato de concentração é analisado? Responda só se o próprio documento o afirma "
                 "(não se apenas cita outro documento ou o pedido das partes).",
                 (AnswerField("rito", ("sumario", "ordinario")),), ("rito_ordinario", "rito_sumario", "conversao_de_rito"),
                 (RITE_ADOPTED, RITE_CHANGED), ATTRIBUTE_RITE),
    AnswerSchema("complexidade", "Este documento declara o caso complexo? Responda sim só se o próprio documento o declara; nao se afirma que não é complexo.",
                 (AnswerField("complexo", ("sim", "nao")),), ("complexidade",), (COMPLEXITY_DECLARED,), ATTRIBUTE_COMPLEXITY),
    AnswerSchema("representadas", "Quem este documento aponta como representadas (investigadas, denunciadas ou requeridas)? Use só nomes das partes do caso.",
                 (AnswerField("representadas", party_list=True),), ("instauracao",)),
)

# Not a timeline variable: one dossier per (citing case, cited process), built from the precedent signals, never from a row to fill.
CITATION_VARIABLE = "jurisprudencia"
CITATION_FUNCTIONS = ("precedente_de_merito", "precedente_procedimental", "processo_conexo", "referencia_factual", "indeterminado")
CITATION_SUBJECTS = ("mercado_relevante", "efeitos_concorrenciais", "remedios_e_acordos", "procedimento_e_rito", "terceiros_interessados",
                     "conduta_investigada", "outra")
CITATION_USES = ("segue", "distingue", "apenas_menciona")
CITATION_SCHEMA = AnswerSchema(
    CITATION_VARIABLE,
    "Nos trechos abaixo, para que o documento cita o processo indicado em 'citacao'? É precedente (decisão anterior usada como "
    "fundamento: de mérito ou de procedimento), processo conexo (o mesmo caso, um apartado ou um caso ligado às mesmas partes) ou só "
    "referência factual? Sobre que matéria, e o documento segue o entendimento, o distingue ou apenas o menciona?",
    (AnswerField("funcao", CITATION_FUNCTIONS), AnswerField("materia", CITATION_SUBJECTS), AnswerField("uso", CITATION_USES)), ())

# Not a timeline variable: the reading, in its context, of something a rule extracted (``v_case_timeline_checkable_items``).
CHECK_VARIABLE = "conferencia"
CONFIRMS, CONTESTS, UNCERTAIN = "confirma", "contesta", "incerto"
CHECK_SCHEMA = AnswerSchema(
    CHECK_VARIABLE,
    "Uma regra automática leu o que está em 'conferir.o_que' no trecho de 'conferir.trecho' (página 'conferir.pagina'). Pelas páginas abaixo, "
    "o próprio documento afirma isso sobre o processo de 'case.number'? confirma: afirma, sobre este processo; contesta: o trecho é citação de outro "
    "processo, pedido ou hipótese de uma parte, negação, ou atribui o valor a outra empresa; incerto: as páginas não bastam para dizer.",
    (AnswerField("veredito", (CONFIRMS, CONTESTS, UNCERTAIN)),), ())

SCHEMAS_BY_VARIABLE: dict[str, AnswerSchema] = {schema.variable: schema for schema in (*SCHEMAS, CITATION_SCHEMA, CHECK_SCHEMA)}
# Built from their own sources, not from a row to fill; confirming one marks the proposal and writes no value of the timeline.
VARIABLES_WITHOUT_TIMELINE_VALUE = (CITATION_VARIABLE, CHECK_VARIABLE, *ITEM_VARIABLES)


def schema_for(variable: str) -> AnswerSchema:
    """A timeline variable's schema (citation dossiers and checks are built elsewhere, so they are not offered here)."""
    if variable not in SCHEMAS_BY_VARIABLE or variable in VARIABLES_WITHOUT_TIMELINE_VALUE:
        raise ValueError(f"Variável sem esquema de resposta: {variable}. Disponíveis: {', '.join(SCHEMAS_BY_VARIABLE)}.")
    return SCHEMAS_BY_VARIABLE[variable]
