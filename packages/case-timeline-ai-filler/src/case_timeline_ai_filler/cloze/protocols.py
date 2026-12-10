"""How a blanks pack is put to the model: three protocols, kept side by side so the same items can be compared.

Each protocol adds one change to the one before, so a difference between two of them has a single cause:

- ``ORIGINAL`` (1): the answer before the evidence, the options in the order the question wrote them, and the facts
  already supposed (``priors``, e.g. the case type in the SEI today) shown with the known data.
- ``EVIDENCE_FIRST`` (2): the evidence is asked before the answer (in the instruction and in the order of the schema's
  properties) and each item gets its own fixed shuffle of the options, ``nao_afirma`` always last, so a preference for a
  position becomes noise instead of a bias. The priors are still shown.
- ``BLIND_EVIDENCE_FIRST`` (3): as 2, without the priors, so nothing anchors the reading.

Evidence first assumes the model writes the properties in the schema's order; the first authorized run must check it in
the raw output. The instruction asks for that order anyway. See ``docs/metodologia_ia_lacunas.md``.

A protocol changes the pack's ``prompt_version`` (``<question version>/p<n>``) and so its ``pack_id``: answers to each are
stored apart and can be compared.
"""

from dataclasses import dataclass

_EVIDENCE_FIRST_STEPS = (
    "Leia os trechos numerados. Primeiro, em provas, liste os números (F1, F2…) dos trechos que dizem algo sobre o enunciado, no máximo 3; "
    "se nenhum diz, deixe vazio. Depois complete cada lacuna com uma das opções, usando só o que esses trechos dizem, sem conhecimento "
    "externo; se eles não afirmam, escolha nao_afirma. A ordem das opções não tem significado. ")


@dataclass(frozen=True, slots=True)
class ClozeProtocol:
    number: str
    instructions: str
    evidence_first: bool
    shuffles_options: bool
    shows_priors: bool

    def prompt_version(self, question_version: str) -> str:
        return question_version if self.number == "1" else f"{question_version}/p{self.number}"


ORIGINAL = ClozeProtocol(
    "1",
    "Complete as lacunas do enunciado só com o que os trechos numerados dizem, sem conhecimento externo. Para cada lacuna escolha uma das "
    "opções; se os trechos não afirmam, escolha nao_afirma. Em provas, liste os números (F1, F2…) dos trechos que mostram a resposta; "
    "deixe vazio se todas as lacunas forem nao_afirma. Os dados em 'dados' já são conhecidos: não os conteste.",
    evidence_first=False, shuffles_options=False, shows_priors=True)

EVIDENCE_FIRST = ClozeProtocol(
    "2",
    _EVIDENCE_FIRST_STEPS + "'dados' situa o documento e o caso; não substitui o que os trechos dizem.",
    evidence_first=True, shuffles_options=True, shows_priors=True)

BLIND_EVIDENCE_FIRST = ClozeProtocol(
    "3",
    _EVIDENCE_FIRST_STEPS + "'dados' só situa o documento: não é resposta nem hipótese a confirmar.",
    evidence_first=True, shuffles_options=True, shows_priors=False)

PROTOCOLS = {protocol.number: protocol for protocol in (ORIGINAL, EVIDENCE_FIRST, BLIND_EVIDENCE_FIRST)}
