"""Each producer against the gold standard: how often it is right, and how it is wrong.

- ``acuracia``: equal labels over the items of the gold standard the producer answered, with Wilson's 95% interval
  (honest for small samples and for rates near 0 or 1).
- ``precisao_dos_fatos``: of the facts it gave, how many are right.
- ``recall_dos_fatos``: of the facts in the gold standard **among the items it answered**, how many it gave right;
  ``recall_dos_fatos_no_gabarito``: the same over **every** item of the gold standard, so a fact that never got a pack (the
  segment selector found nothing) counts as missed. The gap between the two is the selector's share of the losses.
- The errors, by kind: ``abstencoes_indevidas`` (said nothing where there was a fact: the cost of being cautious),
  ``fatos_sem_base`` (gave a fact where there was none: the error that matters most) and ``fatos_trocados`` (a fact,
  but the wrong one). An answer the code refused counts as giving no fact.

Two producers (two models, or protocol 1 and 2) are compared on the same items by McNemar's exact test: only the items
where exactly one of them is right carry information, and the test says whether that split could be chance.
"""

import math
from itertools import combinations

from case_timeline_ai_filler.reports.answer_labels import ItemKey, is_fact, labels_by_producer

Z_95 = 1.959964


def score_against_gold(proposals: list[dict[str, object]], gold: dict[ItemKey, str]) -> list[dict[str, object]]:
    return [_score(producer, labels, gold) for producer, labels in sorted(labels_by_producer(proposals).items())]


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    if total == 0:
        return (0.0, 1.0)
    rate = successes / total
    centre = (rate + Z_95 ** 2 / (2 * total)) / (1 + Z_95 ** 2 / total)
    margin = Z_95 * math.sqrt(rate * (1 - rate) / total + Z_95 ** 2 / (4 * total ** 2)) / (1 + Z_95 ** 2 / total)
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _score(producer: str, labels: dict[ItemKey, str], gold: dict[ItemKey, str]) -> dict[str, object]:
    pairs = [(labels[item], expected) for item, expected in gold.items() if item in labels]
    right = sum(given == expected for given, expected in pairs)
    facts_given = [(g, e) for g, e in pairs if is_fact(g)]
    facts_expected = [(g, e) for g, e in pairs if is_fact(e)]
    all_facts = sum(is_fact(expected) for expected in gold.values())
    return {"produtor": producer, "itens": len(pairs), "itens_do_gabarito_sem_resposta": len(gold) - len(pairs), "acertos": right,
            "acuracia": right / len(pairs) if pairs else 0.0, "acuracia_ic95": wilson_interval(right, len(pairs)),
            "precisao_dos_fatos": sum(g == e for g, e in facts_given) / len(facts_given) if facts_given else 0.0,
            "recall_dos_fatos": sum(g == e for g, e in facts_expected) / len(facts_expected) if facts_expected else 0.0,
            "recall_dos_fatos_no_gabarito": sum(g == e for g, e in facts_expected) / all_facts if all_facts else 0.0,
            "abstencoes_indevidas": sum(not is_fact(g) for g, _ in facts_expected),
            "fatos_sem_base": sum(not is_fact(e) for _, e in facts_given),
            "fatos_trocados": sum(is_fact(e) and g != e for g, e in facts_given)}


def paired_comparisons(proposals: list[dict[str, object]], gold: dict[ItemKey, str]) -> list[dict[str, object]]:
    labels = labels_by_producer(proposals)
    comparisons = []
    for producer_a, producer_b in combinations(sorted(labels), 2):
        shared = [item for item in gold if item in labels[producer_a] and item in labels[producer_b]]
        right_a = [labels[producer_a][item] == gold[item] for item in shared]
        right_b = [labels[producer_b][item] == gold[item] for item in shared]
        only_a = sum(a and not b for a, b in zip(right_a, right_b, strict=True))
        only_b = sum(b and not a for a, b in zip(right_a, right_b, strict=True))
        comparisons.append({"produtor_a": producer_a, "produtor_b": producer_b, "itens": len(shared), "so_a_acerta": only_a, "so_b_acerta": only_b,
                            "p_valor_mcnemar": exact_mcnemar_p(only_a, only_b)})
    return comparisons


def exact_mcnemar_p(only_a: int, only_b: int) -> float:
    """Two-sided exact test: under "no difference", each discordant item is a fair coin toss."""
    discordant = only_a + only_b
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(only_a, only_b) + 1)) / 2 ** discordant
    return min(1.0, 2 * tail)
