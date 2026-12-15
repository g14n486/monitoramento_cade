"""The rite as blanks (prompt version 4): who speaks of the rite, what they do with it, and which rite.

The pages version (2) asks "in which rite does this document say the case is analysed?" and leaves the model to tell an
adoption from a party's request. Here the model only classifies the sentence; the rule that only the SG or the Tribunal
adopting a rite proves it (P-34, D-16) is applied in code. The cadastral type of today is given as a known fact, marked as
not valid for the document's date, never as an answer.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.domain.author_roles import SUPERINTENDENCE, TRIBUNAL
from case_timeline_ai_filler.cloze.blanks import NOT_STATED, Blank, ClozeSpec, Derivation
from case_timeline_ai_filler.cloze.segments import Segment, segment_pages, segments_around

RITE_VARIABLE = "rito"
DECIDERS = (SUPERINTENDENCE, TRIBUNAL)  # the author roles of the units that decide
AUTHORS = (*DECIDERS, "parte", "outro")
ADOPTS = "adota"
ACTIONS = (ADOPTS, "pede", "cita_anterior", "nega")
RITES = ("sumario", "ordinario")
MAX_SEGMENTS = 30
_NOT_A_DECISION = {"pede": "pedido de parte, não adoção", "cita_anterior": "citação de ato anterior", "nega": "o trecho nega o rito"}


@dataclass(frozen=True, slots=True)
class RiteFacts:
    """What the case already knows when the document is asked about, all of it shown as given."""

    case_number: str
    document_title: str
    document_kind: str
    document_date: str
    document_unit: str
    case_type_today: str
    state_before: dict[str, object] = field(default_factory=dict)


class RiteQuestion:
    variable = RITE_VARIABLE
    prompt_version = "4"  # 4: the deciders are named as the author roles (superintendencia_geral, tribunal)
    decided_fields = {RITE_VARIABLE: RITES}

    def derive(self, values: dict[str, str], candidate: dict[str, object]) -> Derivation:
        if NOT_STATED in values.values():
            return Derivation(None, "o documento não afirma o rito")
        if values["autor"] not in DECIDERS:
            return Derivation(None, f"quem fala é {values['autor']}, que não decide o rito")
        if values["acao"] != ADOPTS:
            return Derivation(None, _NOT_A_DECISION[values["acao"]])
        return Derivation({"rito": values["rito"]})

    def incompatibility(self, values: dict[str, str]) -> str:
        return "uma parte pede um rito, não o adota" if values["autor"] == "parte" and values["acao"] == ADOPTS else ""


def rite_segments(pages: Sequence[str], topic: re.Pattern[str]) -> tuple[Segment, ...]:
    """The segments that mention the rite and their neighbours, at most ``MAX_SEGMENTS`` (the evidence enum stays short)."""
    return segments_around(segment_pages(pages), lambda segment: bool(topic.search(normalize_for_matching(segment.text))), radius=1)[:MAX_SEGMENTS]


def rite_spec(facts: RiteFacts, rite_terms: tuple[str, ...]) -> ClozeSpec:
    return ClozeSpec(
        statement="Neste documento, quem fala do rito é {autor}; o que faz com ele é {acao}; o rito de que fala é {rito}.",
        blanks=(Blank("autor", AUTHORS, f"{SUPERINTENDENCE} = Superintendência-Geral; {TRIBUNAL} = Tribunal do Cade; parte = requerente ou seu advogado"),
                Blank("acao", ACTIONS, "adota = decide ou declara o rito em que o caso é analisado; cita_anterior = menciona decisão de outro documento"),
                Blank("rito", RITES)),
        known={"processo": facts.case_number,
               "documento": {"titulo": facts.document_title, "tipo": facts.document_kind, "data": facts.document_date, "unidade": facts.document_unit}},
        priors={"tipo_no_sei_hoje": f"{facts.case_type_today or 'desconhecido'} (situação na data da coleta; não vale para a data do documento)",
                "provado_antes_deste_documento": facts.state_before},
        anchors=rite_terms,
    )
