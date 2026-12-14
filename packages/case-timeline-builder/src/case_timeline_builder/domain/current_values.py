"""What each variable is worth on a date: the latest valid filled row up to that date, with its history."""

from collections.abc import Iterable

from case_timeline_builder.domain.timeline_entry import TO_FILL


def current_values_as_of(rows: Iterable[dict[str, object]], as_of: str) -> dict[str, dict[str, object]]:
    """Per variable: the current value, since when, how many filled rows, how many rows still wait for a document.

    ``as_of`` is AAAA-MM-DD; rows are compared by the date part. Invalidated rows (cancelled documents) and
    rows without a date never become the current value; they still count as history or as pending.
    """
    summary: dict[str, dict[str, object]] = {}
    for row in sorted(rows, key=lambda r: (str(r["effective_date"]), str(r["source_ref"]))):
        variable = summary.setdefault(str(row["variable"]), {"current": None, "since": "", "source_ref": "", "filled_rows": 0, "to_fill_rows": 0})
        if row["status"] == TO_FILL:
            variable["to_fill_rows"] = int(variable["to_fill_rows"]) + 1
            continue
        variable["filled_rows"] = int(variable["filled_rows"]) + 1
        if _can_be_current(row, as_of):
            variable.update(current=row["value"], since=row["effective_date"], source_ref=row["source_ref"])
    return summary


def _can_be_current(row: dict[str, object], as_of: str) -> bool:
    date = str(row["effective_date"])[:10]
    return bool(date) and date <= as_of and not row["invalidated_by"]
