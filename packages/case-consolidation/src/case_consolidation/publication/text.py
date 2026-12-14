"""Text as the published file needs it: the search column, normalized exactly as the dashboard normalizes a query
(``normalizeSearchTerm``: NFD, no combining marks, lowercase, anything but a-z and 0-9 becomes a space), and the movement
descriptions without the people's logins and e-mails (the consolidated base keeps them whole)."""

import re
import unicodedata

_COMBINING_MARKS = re.compile("[̀-ͯ]")
_NOT_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")
_NOT_DIGIT = re.compile(r"\D")
_SIGNED_BY = re.compile(r"\s+por\s+\S+\s*$")
_EXTERNAL_ACCESS_GRANTEE = re.compile(r"\s+para\s+[^()]+?\s+\([^()]*@[^()]*\)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
OMITTED_EMAIL = "[e-mail omitido]"


def normalize_search(text: str) -> str:
    without_marks = _COMBINING_MARKS.sub("", unicodedata.normalize("NFD", text))
    return _NOT_ALPHANUMERIC.sub(" ", without_marks.lower()).strip()


def search_text(number: str, *texts: str) -> str:
    """The number as typed with or without punctuation, then the other texts (parties, firms, consultancies)."""
    parts = [normalize_search(number), _NOT_DIGIT.sub("", number), *(normalize_search(text) for text in texts)]
    return " ".join(part for part in parts if part)


def redact_movement(description: str) -> str:
    """Leave out who signed (a login) and who was given external access (a name and an e-mail); any other e-mail too."""
    if description.startswith("Assinado Documento"):
        description = _SIGNED_BY.sub("", description)
    if "@" not in description:  # the cheap test first: most movements name nobody (1.5 million at the scale tested)
        return description
    description = _EXTERNAL_ACCESS_GRANTEE.sub("", description, count=1)
    return _EMAIL.sub(OMITTED_EMAIL, description)
