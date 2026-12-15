"""Powers of attorney and sub-powers: who granted powers to which lawyers, read from the instrument itself.

A procuração names its grantor (``Outorgante``) and the lawyers (with OAB number); a substabelecimento names
the lawyers who receive the powers and the grantors the powers come from, and may refer to *another* process,
in which case it is evidence about the lawyers' standing there, not necessarily here (``applies_to_case``).
"""

import re

from case_timeline_builder.domain.dictionaries import KIND_LAW_FIRM, Dictionaries, Entity
from text_tools.text_matching import normalize_for_matching
from case_timeline_builder.extraction.case_documents import CaseDocument
from case_timeline_builder.extraction.parties.parties import ORIGIN_GRANTOR, Party, parties_named_in
from case_timeline_builder.extraction.third_parties.participations import BY_INSTRUMENT, DIRECT, GRANTOR, Participation

INSTRUMENT_KINDS = ("procuracao", "substabelecimento", "renuncia", "revogacao")
RELATION_REPRESENTATION = "representacao"
ROLE_ATTORNEY, ROLE_SUB_ATTORNEY = "outorgado", "substabelecido"
_DOCUSIGN = re.compile(r"Docusign Envelope ID: [\w-]+\s*")
_NAME = r"[A-ZÀ-Ý][\wÀ-ÿ'’-]*\.?(?:\s+(?:(?i:d[aeo]s?|e)|[A-ZÀ-Ý][\wÀ-ÿ'’-]*\.?)){1,7}"
_LAWYER = re.compile(rf"(?P<name>{_NAME})\s*[,(–-]*\s*(?:inscrit[oa]\s+na\s+)?OAB\s*[/-]?\s*(?P<uf>[A-Z]{{2}})\s*(?:sob\s+)?(?:o\s+)?(?:n[º°o.]*\s*)?(?P<number>\d{{1,3}}(?:\.\d{{3}})*)")
# The grantor follows the opening formula ("Pelo presente instrumento particular de mandato, Claro S.A., ..."; "Feio" is how OCR
# reads "Pelo"; English instruments open with "By means of the present Power of Attorney") or, without one, the heading.
_OPENING_FORMULA = (r"(?:(?:pelo|feio)\s+presente\s+instrumento(?:\s+particular)?(?:\s+de\s+mandato)?|por\s+este\s+instrumento(?:\s+particular)?"
                    r"|by\s+means\s+of\s+the\s+present\s+power\s+of\s+attorney),?\s*")
_GRANTOR_NAME = r"\[?(?P<name>[^,(\[\]]{3,140})"
# The formula is the surest anchor: a heading may carry a logo word first ("PROCURAÇÃO CLARO Pelo presente instrumento ..., Claro S.A.").
_GRANTOR_AFTER_FORMULA = re.compile(f"(?={_OPENING_FORMULA}{_GRANTOR_NAME})", re.IGNORECASE)
# Both are lookaheads, so that an anchor swallowed by the candidate of an earlier one is still tried ("Procuração 23 GED - PROCURAÇÃO
# SERCOMTEL"; a bilingual instrument whose English formula runs into the Portuguese one).
_GRANTOR_AFTER_HEADING = re.compile(rf"(?=PROCURA[ÇC][ÃA]O\s+(?:OUTORGANTE:?\s*)?{_GRANTOR_NAME})", re.IGNORECASE)
# What follows "Procuração" in a cover e-mail or a file label is not a name: an attachment list, a file code, the greeting.
_NOT_A_GRANTOR = re.compile(r"\.pdf|\banexos?\b|\bprezad|\bprocesso\s+n|\bboa\s+tarde\b|\bbom\s+dia\b|\binstrumento\b|\bpower\s+of\s+attorney\b", re.IGNORECASE)
_SUBSTITUTED = re.compile(r"(?:poderes\s+que\s+me\s+foram\s+conferidos\s+por)\s+(?P<list>.{3,4000}?)(?:,?\s*nos\s+autos)", re.IGNORECASE | re.DOTALL)
_RECEIVERS = re.compile(r"substabele[cç]o.{0,80}?(?:na\s+pessoa\s+d[oa]s?\s+advogad[oa]s?)\s*(?P<text>.+?)\s+os\s+poderes", re.IGNORECASE | re.DOTALL)
_REFERRED_PROCESS = re.compile(r"nos\s+autos\s+d[oa].{0,160}?(?P<number>\d{5}\.\d{6}/\d{4}-\d{2})", re.IGNORECASE)
_SMALL_WORDS = {"de", "da", "do", "das", "dos", "e"}


def parse_instrument(document: CaseDocument, dictionaries: Dictionaries, parties: tuple[Party, ...], case_number: str) -> tuple[list[Participation], list[Party]]:
    """Participations the instrument proves, and the grantor parties it introduces (those not already known)."""
    if document.kind not in INSTRUMENT_KINDS or not document.pages:
        return [], []
    text = _DOCUSIGN.sub("", " ".join(" ".join(document.pages).split()))
    grantors = _substitution_grantors(text) if document.kind == "substabelecimento" else _grantor(text)
    lawyers = _receivers(text) if document.kind == "substabelecimento" else _lawyers(text)
    process = _referred_process(text) if document.kind == "substabelecimento" else ""
    firm = _only_firm_named(text, dictionaries)
    resolved = [(_known_party(name, parties) or _new_grantor(name)) for name in grantors]
    role = ROLE_SUB_ATTORNEY if document.kind == "substabelecimento" else ROLE_ATTORNEY
    rows = [_row(document, lawyer, _entity_of(lawyer[0], dictionaries) or firm, party.name, role, process, case_number)
            for party in resolved for lawyer in lawyers]
    return rows, [party for party in resolved if party.origin == ORIGIN_GRANTOR and party not in parties]


def _grantor(text: str) -> list[str]:
    """The name after the opening formula, else after the first heading that has one; none when every "Procuração" is a file label or an attachment."""
    matches = (*_GRANTOR_AFTER_FORMULA.finditer(text), *_GRANTOR_AFTER_HEADING.finditer(text))
    candidates = (_clean(match["name"]) for match in matches)
    return next(([name] for name in candidates if _is_grantor_name(name)), [])


def _is_grantor_name(candidate: str) -> bool:
    """A name starts with a capital letter ("e Acesso SEI", "23 GED" and "anexa" do not) and carries no file or e-mail words."""
    return candidate[:1].isalpha() and candidate[:1].isupper() and not _NOT_A_GRANTOR.search(candidate)


def _substitution_grantors(text: str) -> list[str]:
    match = _SUBSTITUTED.search(text)
    if not match:
        return []
    parts = (_clean(part) for part in re.split(r",\s*|\s+e\s+(?=[A-ZÀ-Ý])", match["list"]))
    return [part for part in parts if len(part.split()) >= 2]  # a single token ("A.C") is a fragment, not a party name


def _referred_process(text: str) -> str:
    match = _REFERRED_PROCESS.search(text)
    return match["number"] if match else ""


def _lawyers(text: str) -> list[tuple[str, str]]:
    return _oab_names(text)


def _receivers(text: str) -> list[tuple[str, str]]:
    match = _RECEIVERS.search(text)
    return _oab_names(match["text"]) if match else []


def _oab_names(text: str) -> list[tuple[str, str]]:
    seen: dict[str, tuple[str, str]] = {}
    for match in _LAWYER.finditer(text):
        name = _person_name(match["name"])
        seen.setdefault(normalize_for_matching(name), (name, f"{match['uf']}-{match['number'].replace('.', '')}"))
    return list(seen.values())


def _person_name(raw: str) -> str:
    words = raw.split()
    if raw.isupper():
        words = [w.lower() if w.lower() in _SMALL_WORDS else w.capitalize() for w in words]
    return " ".join(words)


def _clean(raw: str) -> str:
    return re.sub(r"\s+", " ", raw).strip(" .;:–-[]")


def _known_party(name: str, parties: tuple[Party, ...]) -> Party | None:
    named = parties_named_in(normalize_for_matching(name), parties)
    return next((p for p in parties if p.name == named[0]), None) if named else None


def _new_grantor(name: str) -> Party:
    return Party(name, re.compile(re.escape(normalize_for_matching(name))), origin=ORIGIN_GRANTOR)


def _entity_of(person: str, dictionaries: Dictionaries) -> Entity | None:
    wanted = normalize_for_matching(person)
    return next((e for e in dictionaries.entities if e.kind == KIND_LAW_FIRM and wanted in {normalize_for_matching(p) for p in e.people}), None)


def _only_firm_named(text: str, dictionaries: Dictionaries) -> Entity | None:
    normalized = normalize_for_matching(text)
    named = [e for e in dictionaries.entities if e.kind == KIND_LAW_FIRM and any(normalize_for_matching(n) in normalized for n in (e.name, *e.aliases))]
    return named[0] if len(named) == 1 else None


def _row(document: CaseDocument, lawyer: tuple[str, str], entity: Entity | None, party: str, role: str, process: str, case_number: str) -> Participation:
    return Participation(
        entity_name=entity.name if entity else None, entity_kind=entity.kind if entity else None, person_name=lawyer[0], person_oab=lawyer[1],
        relation=RELATION_REPRESENTATION, role=role, party_name=party, party_basis=GRANTOR, matched_by=BY_INSTRUMENT, matched_text=lawyer[0],
        evidence_strength=DIRECT, source_kind="texto_do_documento", source_ref=document.source_ref, sei_document_id=document.sei_document_id,
        source_title=document.title, effective_date=document.date, page=1, context=f"{role} {lawyer[0]} (OAB/{lawyer[1]}) por {party}",
        referenced_process=process, applies_to_case=not process or process == case_number)
