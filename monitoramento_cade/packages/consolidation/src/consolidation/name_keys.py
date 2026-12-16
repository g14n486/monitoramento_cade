"""The key that groups one company under its spellings ("TIM S A", "Tim S.A." -> "tim"): a copy of the builder's ``party_key``, because the
consolidation may not import the builder. tests/test_vocabulary_between_packages.py says when the copy drifts."""

import re
import unicodedata

_LEGAL_SUFFIX_TOKENS = (("s", "a"), ("sa",), ("ltda",), ("eireli",), ("me",), ("epp",))


def name_key(name: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if not unicodedata.combining(c))
    tokens = re.sub(r"[^0-9a-z]+", " ", plain).split()
    for suffix in _LEGAL_SUFFIX_TOKENS:
        if len(tokens) > len(suffix) and tuple(tokens[-len(suffix):]) == suffix:
            tokens = tokens[:-len(suffix)]
            break
    return " ".join(tokens)


def cnpj_root(cnpj: str) -> str:
    digits = re.sub(r"\D", "", cnpj)
    return digits[:8] if len(digits) >= 8 else ""
