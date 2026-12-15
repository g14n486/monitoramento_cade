"""Builds the SEI public-search request exactly as the portal's own page script does.

The form posts a Solr filter in the hidden ``partialfields`` field; the portal's
``partialFields()`` (``solr/js/sistema.js``) assembles it from the visible inputs.
Without it the server ignores type, period and number and lists every protocol.
"""

import re
from datetime import date

from sei_collector.portal.http_models import HttpRequest
from sei_collector.portal.search_parser import ParsedSearchForm

PROCESS_STATUS_FILTER = "sta_prot:P"
NO_TYPE_FILTER = "null"


def build_partial_fields(*, type_code: str = "", start_date: date | None = None, end_date: date | None = None, number: str = "") -> str:
    """Port of ``partialFields()``: number, process type, protocol kind, then date range."""
    clauses: list[str] = []
    digits_and_letters = re.sub(r"[^0-9a-zA-Z]", "", number)
    if digits_and_letters:
        clauses.append(f"prot_pesq:*{digits_and_letters}*")
    if type_code and type_code != NO_TYPE_FILTER:
        clauses.append(f"id_tipo_proc:{type_code}")
    clauses.append(PROCESS_STATUS_FILTER)
    if start_date and end_date:
        clauses.append(f"dta_ger:[{start_date.isoformat()}T00:00:00Z TO {end_date.isoformat()}T00:00:00Z]")
    return " AND ".join(clauses)


def build_search_request(
    form: ParsedSearchForm,
    *,
    submit_count: int,
    type_code: str = "",
    start_date: date | None = None,
    end_date: date | None = None,
    number: str = "",
    action_url: str = "",
) -> HttpRequest:
    """Build the form POST for one search or for one of its result pages.

    The portal pages through results by re-submitting the whole form to the next-page
    URL (``pagina.ir`` in ``sistema.js`` sets the form action and submits), so the
    filter travels in every request. ``submit_count`` mirrors the page's ``click`` counter.
    """
    fields = dict(form.fields)
    fields.update(
        {
            "selTipoProcedimentoPesquisa": type_code or NO_TYPE_FILTER,
            "txtProtocoloPesquisa": number,
            "txtDataInicio": start_date.strftime("%d/%m/%Y") if start_date else "",
            "txtDataFim": end_date.strftime("%d/%m/%Y") if end_date else "",
            "partialfields": build_partial_fields(
                type_code=type_code, start_date=start_date, end_date=end_date, number=number,
            ),
            "click": str(submit_count),
        }
    )
    return HttpRequest(action_url or form.action_url, fields)
