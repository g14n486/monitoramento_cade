"""Immutable domain value objects shared across CADE stages."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DiscoveredCase:
    """A case found in a source search listing (before its case page is read)."""

    normalized_number: str
    formatted_number: str
    public_url: str
    sei_type_code: str = ""
    sei_type_label: str = ""
    inclusion_date: str = ""
    unit: str = ""
    unit_name: str = ""
    search_url: str = ""


@dataclass(frozen=True, slots=True)
class RelatedCaseRef:
    normalized_number: str
    formatted_number: str
    relation_type: str
    public_url: str = ""


@dataclass(frozen=True, slots=True)
class ExternalAccessRecord:
    """Access granted to (or revoked from) an external user, read from the movements."""

    recipient_name: str
    email: str
    email_domain: str
    access_status: str
    occurred_at: str


@dataclass(frozen=True, slots=True)
class ParsedProtocol:
    position: int
    protocol_number: str
    sei_document_id: str
    document_type: str
    document_date: str
    registration_date: str
    unit: str
    access_status: str
    public_url: str
    unit_name: str = ""
    access_detail: str = ""
    is_cancelled: bool = False


@dataclass(frozen=True, slots=True)
class ParsedMovement:
    """One row of the SEI "Lista de Andamentos". ``occurred_at`` is ISO-8601 local time."""

    movement_order: int
    sei_movement_id: str
    occurred_at: str
    unit: str
    description: str
    unit_name: str = ""
    event_category: str = ""
    referenced_document_id: str = ""


@dataclass(frozen=True, slots=True)
class ParsedCasePage:
    normalized_number: str
    formatted_number: str
    sei_case_id: str
    sei_type_label: str
    registration_date: str
    public_url: str
    interested_parties: tuple[str, ...]
    protocols: tuple[ParsedProtocol, ...]
    movements: tuple[ParsedMovement, ...]
    specification: str = ""
    subjects: str = ""
    attributes: tuple[tuple[str, str], ...] = ()
    related_cases: tuple[RelatedCaseRef, ...] = ()
    external_accesses: tuple[ExternalAccessRecord, ...] = ()
    case_status: str = "active"


@dataclass(frozen=True, slots=True)
class StoredProtocol:
    protocol_number: str
    sei_document_id: str
    document_type: str
    document_date: str
    registration_date: str
    unit: str
    access_status: str
    public_url: str
    current_file_sha256: str
    current_file_path: str
    current_file_format: str
    downloaded_at: str
    first_seen_at: str
    unit_name: str = ""
    access_detail: str = ""
    is_cancelled: bool = False


@dataclass(frozen=True, slots=True)
class StoredMovement:
    movement_order: int
    sei_movement_id: str
    occurred_at: str
    unit: str
    unit_name: str
    description: str
    event_category: str
    referenced_document_id: str
    first_seen_at: str


@dataclass(frozen=True, slots=True)
class StoredCase:
    case_id: int
    normalized_number: str
    formatted_number: str
    sei_case_id: str
    sei_type_code: str
    sei_type_label: str
    registration_date: str
    inclusion_date: str
    unit: str
    public_url: str
    is_case_page_collected: bool
    case_page_cache_path: str
    case_page_captured_at: float
    interested_parties: tuple[str, ...]
    protocols: tuple[StoredProtocol, ...]
    movements: tuple[StoredMovement, ...]
    unit_name: str = ""
    specification: str = ""
    subjects: str = ""
    case_status: str = "active"
    attributes: tuple[tuple[str, str], ...] = ()
    related_cases: tuple[RelatedCaseRef, ...] = ()
    external_accesses: tuple[ExternalAccessRecord, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "numero_processo": self.formatted_number,
            "id_sei": self.sei_case_id,
            "codigo_tipo": self.sei_type_code,
            "tipo": self.sei_type_label,
            "especificacao": self.specification,
            "assuntos": self.subjects,
            "status_caso": self.case_status,
            "data_registro": self.registration_date,
            "data_inclusao": self.inclusion_date,
            "unidade": self.unit,
            "unidade_nome": self.unit_name,
            "url": self.public_url,
            "autuacao_coletada": self.is_case_page_collected,
            "pagina_cache": self.case_page_cache_path,
            "interessados": list(self.interested_parties),
            "atributos": [{"nome": k, "valor": v} for k, v in self.attributes],
            "processos_relacionados": [
                {"numero": r.formatted_number, "relacao": r.relation_type, "url": r.public_url}
                for r in self.related_cases
            ],
            "acessos_externos": [
                {"nome": e.recipient_name, "email": e.email, "dominio": e.email_domain, "status": e.access_status, "data": e.occurred_at}
                for e in self.external_accesses
            ],
            "protocolos": [_protocol_to_dict(p) for p in self.protocols],
            "andamentos": [_movement_to_dict(m) for m in self.movements],
        }


def _protocol_to_dict(protocol: StoredProtocol) -> dict[str, object]:
    return {
        "numero_protocolo": protocol.protocol_number,
        "id_documento_sei": protocol.sei_document_id,
        "tipo": protocol.document_type,
        "data_documento": protocol.document_date,
        "data_registro": protocol.registration_date,
        "unidade": protocol.unit,
        "unidade_nome": protocol.unit_name,
        "acesso": protocol.access_status,
        "detalhe_acesso": protocol.access_detail,
        "cancelado": protocol.is_cancelled,
        "url": protocol.public_url,
        "sha256": protocol.current_file_sha256,
        "caminho_arquivo": protocol.current_file_path,
        "formato": protocol.current_file_format,
        "visto_pela_primeira_vez_em": protocol.first_seen_at,
    }


def _movement_to_dict(movement: StoredMovement) -> dict[str, object]:
    return {
        "ordem": movement.movement_order,
        "id_andamento": movement.sei_movement_id,
        "data_hora": movement.occurred_at,
        "unidade": movement.unit,
        "categoria": movement.event_category,
        "documento_sei": movement.referenced_document_id,
        "descricao": movement.description,
        "visto_pela_primeira_vez_em": movement.first_seen_at,
    }


@dataclass(frozen=True, slots=True)
class SearchCheckpoint:
    run_id: str
    window_key: str
    next_first_index: int
    next_url: str
    expected_total: int
    discovered_count: int
    status: str
    last_error: str


@dataclass(frozen=True, slots=True)
class SourceControl:
    source_name: str
    host: str
    next_allowed_epoch: float
    suspended_reason: str
