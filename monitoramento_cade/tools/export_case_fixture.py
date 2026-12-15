"""Export one stored case as an anonymized JSON fixture for the case timeline tests.

Usage: uv run python tools/export_case_fixture.py CONFIG NORMALIZED_NUMBER OUTPUT.json

Personal data is replaced consistently: e-mail addresses become ``pessoa-N@exemplo.adv.br`` and the
names of external users become ``Pessoa Exemplo N``. Company names in titles and in the parties list
are public and kept. See docs/case-timeline-builder/fixtures.md for the procedure and what to review.
"""

import json
import re
import sys
from contextlib import closing
from pathlib import Path

from cade_case_store.case_repository import CaseRepository
from run_toolkit.config import load_config
from cade_case_store.database import open_database

_E_MAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_ACCESS_NAME = re.compile(r"(acesso externo para )(.+?)( \()")
_EXTERNAL_USER = re.compile(r"(O Usuário Externo )(.+?)( efetivou)")
_SIGNER = re.compile(r"( por )([\w.\-]+)$")
_AUTO_CREATED_BY = re.compile(r"(Criado automaticamente por )(.+)$")


class Pseudonyms:
    def __init__(self) -> None:
        self._by_original: dict[str, str] = {}

    def person(self, original: str) -> str:
        return self._by_original.setdefault(original, f"Pessoa Exemplo {len(self._by_original) + 1}")

    def address(self, original: str) -> str:
        return f"pessoa-{self.person(original.lower()).rsplit(' ', 1)[1]}@exemplo.adv.br"


def anonymize(text: str, pseudonyms: Pseudonyms) -> str:
    text = _ACCESS_NAME.sub(lambda m: m[1] + pseudonyms.person(m[2]) + m[3], text)
    text = _EXTERNAL_USER.sub(lambda m: m[1] + pseudonyms.person(m[2]) + m[3], text)
    text = _AUTO_CREATED_BY.sub(lambda m: m[1] + "Pessoa Exemplo", text)
    text = _SIGNER.sub(lambda m: m[1] + "usuario.exemplo", text)
    return _E_MAIL.sub(lambda m: pseudonyms.address(m[0]), text)


def export_case(config_path: Path, normalized_number: str) -> dict[str, object]:
    config = load_config(config_path)
    with closing(open_database(config.paths.data / "cade.sqlite3")) as connection:
        case = CaseRepository(connection).get_case(normalized_number)
    if case is None:
        raise SystemExit(f"Processo {normalized_number} não está na base")
    pseudonyms = Pseudonyms()
    return {
        "case": {
            "normalized_number": case.normalized_number, "formatted_number": case.formatted_number, "case_id": 1,
            "sei_type_label": case.sei_type_label, "registration_date": case.registration_date, "unit": case.unit,
            "case_status": case.case_status, "interested_parties": list(case.interested_parties),
        },
        "protocols": [
            {"protocol_number": p.protocol_number, "sei_document_id": p.sei_document_id, "document_type": anonymize(p.document_type, pseudonyms),
             "document_date": p.document_date, "registration_date": p.registration_date, "unit": p.unit,
             "access_status": p.access_status, "is_cancelled": p.is_cancelled, "current_file_sha256": p.current_file_sha256}
            for p in case.protocols
        ],
        "movements": [
            {"movement_order": m.movement_order, "sei_movement_id": m.sei_movement_id, "occurred_at": m.occurred_at, "unit": m.unit,
             "description": anonymize(m.description, pseudonyms), "referenced_document_id": m.referenced_document_id}
            for m in case.movements
        ],
        "external_accesses": [
            {"recipient_name": pseudonyms.person(a.recipient_name), "email": pseudonyms.address(a.email),
             "email_domain": "exemplo.adv.br", "access_status": a.access_status, "occurred_at": a.occurred_at}
            for a in case.external_accesses
        ],
        "related_cases": [{"normalized_number": r.normalized_number, "formatted_number": r.formatted_number, "relation_type": r.relation_type} for r in case.related_cases],
    }


if __name__ == "__main__":
    config_arg, number_arg, output_arg = sys.argv[1:4]
    Path(output_arg).write_text(json.dumps(export_case(Path(config_arg), number_arg), ensure_ascii=False, indent=1), encoding="utf-8")
