"""Agreement between two producers on the same items: the share of equal labels and Cohen's kappa, which discounts chance.

Without a gold standard this is the cheapest sign of reliability: where two models (or two protocols) disagree, at least one
is wrong, and those items go to a person first. High agreement does not prove correctness: two models can share an error.
"""

from collections import Counter
from itertools import combinations

from case_timeline_ai_filler.reports.answer_labels import labels_by_producer


def cohen_kappa(first: list[str], second: list[str]) -> float:
    """(observed − expected) / (1 − expected); 1 is perfect agreement, 0 what chance alone would give."""
    total = len(first)
    if total == 0:
        return 0.0
    observed = sum(a == b for a, b in zip(first, second, strict=True)) / total
    counts_a, counts_b = Counter(first), Counter(second)
    expected = sum(counts_a[label] * counts_b[label] for label in counts_a) / (total * total)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def pairwise_agreement(proposals: list[dict[str, object]]) -> list[dict[str, object]]:
    labels = labels_by_producer(proposals)
    pairs = []
    for producer_a, producer_b in combinations(sorted(labels), 2):
        shared = sorted(labels[producer_a].keys() & labels[producer_b].keys())
        first, second = [labels[producer_a][i] for i in shared], [labels[producer_b][i] for i in shared]
        pairs.append({"produtor_a": producer_a, "produtor_b": producer_b, "itens": len(shared),
                      "concordancia": sum(a == b for a, b in zip(first, second, strict=True)) / len(shared) if shared else 0.0,
                      "kappa": cohen_kappa(first, second),
                      "divergencias": [{"processo": c, "variavel": v, "fonte": s, "a": a, "b": b}
                                       for (c, v, s), a, b in zip(shared, first, second, strict=True) if a != b]})
    return pairs
