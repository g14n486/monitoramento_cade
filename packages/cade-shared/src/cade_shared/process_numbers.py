"""Canonical identities and display formatting for Brazilian case numbers."""
import re


def normalize_process_number(number):
    if not re.fullmatch(r"\d{5}\.?\d{6}[/\-]?\d{4}-?\d{2}", number):
        raise ValueError(f"Número de processo inválido: {number}")
    return re.sub(r"\D", "", number)


def format_process_number(number):
    digits = normalize_process_number(number)
    return f"{digits[:5]}.{digits[5:11]}/{digits[11:15]}-{digits[15:]}"
