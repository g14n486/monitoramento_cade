"""Shared helpers of the extraction and relation tests: a synthetic case whose documents carry given page texts."""

from dataclasses import replace

from case_timeline_builder.domain.dictionaries import Dictionaries
from cade_case_store.models import StoredProtocol
from case_timeline_builder.analysis.case_analysis import analyze_case
from case_timeline_builder.extraction.document_text import NO_TEXT_LAYER, OK, DocumentText
from case_timeline_fixtures import AC_ORDINARIO_LABEL, synthetic_case

FFU = "Futebol Forte União"
SPORTS = "Sports Media Entertainment S.A."


TEST_EXTRACTOR = "extrator de teste v1"


def case_with(titles, texts=None, parties=(FFU, SPORTS), type_label=AC_ORDINARIO_LABEL, movements=(), **case_options):
    """A case whose documents 1000, 1001… have the given titles and, by position, the given page texts."""
    case = synthetic_case(type_label=type_label, titles=titles, movements=movements, **case_options)
    case = replace(case, interested_parties=parties,
                   protocols=tuple(replace(p, current_file_path=f"f{i}.pdf", current_file_format="pdf") for i, p in enumerate(case.protocols)))
    by_path = {f"f{i}.pdf": text for i, text in enumerate(texts or [])}

    def read_text(protocol: StoredProtocol) -> DocumentText:
        text = by_path.get(protocol.current_file_path)
        return DocumentText(OK, tuple(text), TEST_EXTRACTOR) if text else DocumentText(NO_TEXT_LAYER, (), TEST_EXTRACTOR)
    return case, read_text


def analyze(titles, texts=None, dictionaries: Dictionaries | None = None, **options):
    case, read_text = case_with(titles, texts, **options)
    return analyze_case(case, dictionaries or Dictionaries(), read_text)
