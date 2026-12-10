"""Rules that read an event from the text of a document: the rite asked for or adopted, complexity, conversion.

A rule says in which kinds of document to look (so the search stays cheap and relevant), the phrase that proves the
fact and the value it gives. Patterns are written for ``normalize_for_matching`` text. Like triggers, a rule is
OBSERVED only while a real (anonymized) sample from a collected case matches it; synthetic samples never promote it.
"""

import re
from dataclasses import dataclass

from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.domain.event_vocabulary import ATTRIBUTE_COMPLEXITY, ATTRIBUTE_RITE, COMPLEXITY_DECLARED, RITE_ADOPTED, RITE_CHANGED, RITE_REQUESTED
from text_tools.text_matching import normalize_for_matching


@dataclass(frozen=True, slots=True)
class TextEventRule:
    rule_id: str
    event_type: str
    attribute: str
    document_kinds: tuple[str, ...]
    pattern: re.Pattern[str]
    rationale: str
    to_group: str = ""
    to_value: str = ""
    from_value: str = ""
    premises: tuple[str, ...] = ("P-29", "P-31")
    real_samples: tuple[str, ...] = ()
    synthetic_positives: tuple[str, ...] = ()
    negatives: tuple[str, ...] = ()

    @property
    def status(self) -> TriggerStatus:
        return TriggerStatus.OBSERVED if self.real_samples else TriggerStatus.HYPOTHESIS

    def find(self, normalized_page: str) -> re.Match[str] | None:
        return self.pattern.search(normalized_page)

    def new_value(self, match: re.Match[str]) -> str:
        return match.group(self.to_group) if self.to_group else self.to_value

    def matches_sample(self, sample: str) -> bool:
        return self.find(normalize_for_matching(sample)) is not None


def _rule(rule_id: str, event_type: str, attribute: str, kinds: tuple[str, ...], regex: str, rationale: str, **options) -> TextEventRule:
    return TextEventRule(rule_id, event_type, attribute, kinds, re.compile(regex), rationale, **options)


_REQUESTING_PARTY = ("formulario_notificacao", "notificacao")
_SG_AND_TRIBUNAL = ("parecer", "despacho_sg", "despacho_decisorio", "nota_tecnica", "voto", "relatorio")
_SG_DECISIONS = ("despacho_sg", "despacho_decisorio")

RITE_RULES: tuple[TextEventRule, ...] = (
    _rule("rito_pedido.frase", RITE_REQUESTED, ATTRIBUTE_RITE, _REQUESTING_PARTY,
          r"(?:requer\w*|entend\w*|elegivel|enquadr\w*|cabivel)[^.]{0,160}?\brito\s+(?P<rito>sumario|ordinario)\b",
          "As requerentes dizem em que rito a operação deve correr; é pedido, não decisão.", to_group="rito",
          real_samples=("as Partes, respeitosamente, requerem a aprovação sem restrições da Operação Proposta sob o rito sumário, nos termos do artigo 8º",
                        "as Requerentes respeitosamente entendem que a Operação é elegível ao rito ordinário, por não preencher os requisitos"),
          negatives=("O rito sumário aplica-se às operações descritas no art. 8º da Resolução.",)),
    _rule("rito_pedido.recibo", RITE_REQUESTED, ATTRIBUTE_RITE, ("recibo_notificacao",),
          r"hipotese procedimento (?P<rito>sumario)\s*:\s*\S",
          "O recibo da notificação traz a hipótese de procedimento sumário que a parte invocou.", to_group="rito",
          real_samples=("Hipotese Procedimento Sumário: \n  Baixa participação de mercado com sobreposição horizontal",),
          negatives=("Natureza da Operacao: Aquisição de controle",)),
    _rule("rito_adotado.ementa", RITE_ADOPTED, ATTRIBUTE_RITE, _SG_AND_TRIBUNAL,
          r"\bato de concentracao\.(?:\s*lei n\w{0,2}\W{0,3}\s*12\.529/2011\.)?\s*(?:rito|procedimento)\s+(?P<rito>sumario|ordinario)\b",
          "A ementa do parecer, do relatório ou do voto diz o rito em que o caso foi analisado.", to_group="rito",
          real_samples=("EMENTA: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Oi S.A., Claro S.A.",
                        "Ementa: Ato de Concentração. Lei nº 12.529/2011. Procedimento Sumário. Requerentes: Seara Alimentos"),
          negatives=("Ato de Concentração. Lei nº 12.529/2011. Requerentes: Exemplo S.A.",)),
    _rule("rito_adotado.frase", RITE_ADOPTED, ATTRIBUTE_RITE, _SG_AND_TRIBUNAL,
          r"(?:aprovad\w+|analisad\w+|processad\w+|tramit\w+|julgad\w+)[^.]{0,100}?\brito\s+(?P<rito>sumario|ordinario)\b",
          "A SG ou o Tribunal diz em que rito o caso é aprovado, analisado ou julgado.", to_group="rito",
          real_samples=("esta SG entende que a presente Operação pode ser aprovada sob o rito sumário",),
          negatives=("O rito sumário aplica-se às operações descritas no art. 8º.",)),
    _rule("complexidade.declaracao", COMPLEXITY_DECLARED, ATTRIBUTE_COMPLEXITY, _SG_DECISIONS,
          r"\bdeclar(?:ar|o|a)\s+(?:o\s+|a\s+)?(?:presente\s+)?(?:ato de concentracao|operacao|caso)[\s\S]{0,140}?\bcomplex[oa]\b",
          "Despacho da SG que declara o caso complexo; o próprio despacho, não a citação dele em outra peça.", to_value="sim",
          real_samples=("declarar o Ato de Concentração nº 08700.000726/2021-08 complexo, e determinar a realização das diligências",),
          negatives=("que declarou o caso complexo e determinou a realização de diligências adicionais",)),
    _rule("rito_conversao.explicita", RITE_CHANGED, ATTRIBUTE_RITE, (*_SG_DECISIONS, "despacho_conversao", "parecer"),
          r"(?:convers\w+|convert\w+)[^.]{0,80}?\brito\s+sumario\s+(?:em|para)\s+(?:o\s+)?(?:rito\s+)?ordinario",
          "Conversão declarada de sumário para ordinário (hipótese: nenhum caso coletado a traz ainda).", from_value="sumario", to_value="ordinario",
          synthetic_positives=("determino a conversão do rito sumário para o ordinário", "converter o presente Ato de Concentração do rito sumário em rito ordinário"),
          negatives=("O rito sumário foi mantido.",)),
)

RULE_DOCUMENT_KINDS = frozenset(kind for rule in RITE_RULES for kind in rule.document_kinds)
