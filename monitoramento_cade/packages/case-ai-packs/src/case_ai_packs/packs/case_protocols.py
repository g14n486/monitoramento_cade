"""The documents of each case, loaded once per case: a case has many items to ask about, all in a few documents."""

from cade_case_store.case_repository import CaseRepository
from cade_case_store.models import StoredProtocol


class ProtocolsByCase:
    def __init__(self, repository: CaseRepository) -> None:
        self._repository = repository
        self._by_case: dict[str, dict[str, StoredProtocol]] = {}

    def of(self, normalized_number: str, document_ref: str) -> StoredProtocol | None:
        """The protocol a ``protocol:N`` reference names, or None when the case has no such document."""
        if normalized_number not in self._by_case:
            (case,) = self._repository.query_cases(normalized_number=normalized_number)
            self._by_case[normalized_number] = {f"protocol:{p.protocol_number}": p for p in case.protocols}
        return self._by_case[normalized_number].get(document_ref)
