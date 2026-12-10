"""What a named person or firm is doing where it is named: authoring a document, being cited, or just mentioned.

Decided from the words right before the name (normalized text, same offsets as the original), so that
"Parecer ... elaborado pelo Professor X" and "como assentou o Conselheiro X" do not count the same.
"""

import re

AUTHOR = "autor_do_parecer"
CITED = "citado"
MENTIONED = "mencionado"
_TITLES = r"(?:(?:ilustrissim[oa]|excelentissim[oa]|prof\w*\.?|professor[a]?|dr[a]?\.?|economista|consultoria|empresa)\s+)*"
_AUTHORING = re.compile(
    r"(?:(?:elaborad|lavrad|assinad|apresentad|preparad|produzid|subscrit)[oa]s?\s+(?:pel[oa]s?|por|do|da|de)?|lavra\s+(?:do|da|de)?|autoria\s+(?:do|da|de)?"
    r"|(?:parecer|estudo|laudo|relatorio)\s+(?:economico\s+)?(?:\([^)]{0,40}\)\s*)?(?:do|da|de|pelo|pela)?)\s*" + _TITLES + r"$")
_CITING = re.compile(
    r"(?:conselheir[oa]|ministr[oa]|desembargador[a]?|juiz[a]?|relator[a]?|doutrina de|segundo|conforme|assentou|esclarece|nos termos d[oa]s?)\s*(?:o|a|os|as)?\s*(?:i\.|ilustre)?\s*" + _TITLES + r"$")
_LOOKBACK_CHARS = 90


def role_of_mention(normalized_text: str, start: int) -> str:
    """The role of the name that starts at ``start`` in the normalized text."""
    prefix = normalized_text[max(0, start - _LOOKBACK_CHARS):start]
    if _CITING.search(prefix):
        return CITED
    if _AUTHORING.search(prefix):
        return AUTHOR
    return MENTIONED
