"""How a blanks pack is put to the model: two protocols, kept side by side so the same items can be compared.

- ``ORIGINAL`` (protocol 1): the answer comes before the evidence, the options in the order the question wrote them, and the
  facts already supposed (``priors``, e.g. the case type in the SEI today) shown with the known data.
- ``BLIND_EVIDENCE_FIRST`` (protocol 2): the evidence comes first, so the answer is written after the segments were chosen;
  each item gets its own fixed shuffle of the options (``nao_afirma`` always last), so a preference for a position becomes
  noise instead of a bias; and no prior is shown, so nothing anchors the reading. See ``docs/metodologia_ia_lacunas.md``.

A protocol changes the pack's ``prompt_version`` (``<question version>/p2``) and so its ``pack_id``: answers to the two are
stored apart and can be compared.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClozeProtocol:
    number: str
    instructions: str
    evidence_first: bool
    shuffles_options: bool
    shows_priors: bool

    def prompt_version(self, question_version: str) -> str:
        return question_version if self is ORIGINAL else f"{question_version}/p{self.number}"


ORIGINAL = ClozeProtocol(
    "1",
    "Complete as lacunas do enunciado só com o que os trechos numerados dizem, sem conhecimento externo. Para cada lacuna escolha uma das "
    "opções; se os trechos não afirmam, escolha nao_afirma. Em provas, liste os números (F1, F2…) dos trechos que mostram a resposta; "
    "deixe vazio se todas as lacunas forem nao_afirma. Os dados em 'dados' já são conhecidos: não os conteste.",
    evidence_first=False, shuffles_options=False, shows_priors=True)

BLIND_EVIDENCE_FIRST = ClozeProtocol(
    "2",
    "Leia os trechos numerados. Primeiro, em provas, liste os números (F1, F2…) dos trechos que dizem algo sobre o enunciado, no máximo 3; "
    "se nenhum diz, deixe vazio. Depois complete cada lacuna com uma das opções, usando só o que esses trechos dizem, sem conhecimento "
    "externo; se eles não afirmam, escolha nao_afirma. A ordem das opções não tem significado. 'dados' só situa o documento: não é resposta "
    "nem hipótese a confirmar.",
    evidence_first=True, shuffles_options=True, shows_priors=False)

PROTOCOLS = {protocol.number: protocol for protocol in (ORIGINAL, BLIND_EVIDENCE_FIRST)}
