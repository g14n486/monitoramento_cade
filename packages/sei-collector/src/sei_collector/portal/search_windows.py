"""Planning of search windows: process types crossed with fixed-size date ranges."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

from sei_collector.portal.search_parser import ParsedSearchForm


@dataclass(frozen=True, slots=True)
class SearchWindow:
    """One unit of resumable search work: a process type within a date range (or one process number)."""

    type_code: str = ""
    start_date: date | None = None
    end_date: date | None = None
    number: str = ""

    @property
    def key(self) -> str:
        if self.number:
            return f"lookup|{self.number}"
        start = self.start_date.isoformat() if self.start_date else ""
        end = self.end_date.isoformat() if self.end_date else ""
        return f"{self.type_code}|{start}|{end}"


def plan_search_windows(
    form: ParsedSearchForm,
    *,
    requested_type: str | None,
    type_aliases: dict[str, str],
    start_date: date | None,
    end_date: date | None,
    window_days: int,
) -> list[SearchWindow]:
    type_codes = select_case_types(form, requested_type, type_aliases)
    periods = (
        list(split_date_range(start_date, end_date, window_days))
        if start_date and end_date
        else [(None, None)]
    )
    return [SearchWindow(code, start, end) for code in type_codes for start, end in periods]


def split_date_range(start: date, end: date, window_days: int) -> Iterator[tuple[date, date]]:
    while start <= end:
        last = min(end, start + timedelta(days=window_days - 1))
        yield start, last
        start = last + timedelta(days=1)


def select_case_types(form: ParsedSearchForm, requested_type: str | None, aliases: dict[str, str]) -> list[str]:
    if not requested_type:
        return [option.code for option in form.case_types]
    target = aliases.get(requested_type, requested_type)
    selected = [
        option.code for option in form.case_types
        if option.code == target or target.casefold() in option.label.casefold()
    ]
    if not selected:
        raise ValueError(f"Tipo de processo ausente do formulário: {requested_type}")
    return selected
