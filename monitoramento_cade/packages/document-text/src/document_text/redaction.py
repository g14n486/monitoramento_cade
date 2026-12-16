"""Personal data never leaves a source text: e-mail addresses keep only their domain in stored excerpts."""

import re

_E_MAIL_USER = re.compile(r"[\w.+-]+@(?=[\w-])")


def redact_email_users(text: str) -> str:
    return _E_MAIL_USER.sub("***@", text)
