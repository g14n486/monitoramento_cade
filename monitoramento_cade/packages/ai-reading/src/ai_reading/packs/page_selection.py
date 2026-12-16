"""Which pages of one document go into a pack: the first (who and what), the last (decision and signature) and those that mention the topic."""

import re
from dataclasses import dataclass

DEFAULT_BUDGET_CHARS = 12_000


@dataclass(frozen=True, slots=True)
class SelectedPages:
    pages: tuple[tuple[int, str], ...]  # (page number starting at 1, text)
    truncated: bool


def select_pages(pages: tuple[str, ...], normalized_pages: tuple[str, ...], topic: re.Pattern[str] | None,
                 budget_chars: int = DEFAULT_BUDGET_CHARS) -> SelectedPages:
    """Pages in document order, first and last always, then the ones with most topic hits, while they fit in the budget."""
    if not pages:
        return SelectedPages((), False)
    hits = [len(topic.findall(page)) if topic else 0 for page in normalized_pages]
    order = [0, len(pages) - 1] + sorted((i for i in range(1, len(pages) - 1) if hits[i]), key=lambda i: (-hits[i], i))
    chosen, used = [], 0
    for index in dict.fromkeys(order):
        if chosen and used + len(pages[index]) > budget_chars:
            continue
        chosen.append(index)
        used += len(pages[index])
    wanted = {i for i in range(len(pages)) if i in (0, len(pages) - 1) or hits[i]}
    return SelectedPages(tuple((i + 1, pages[i]) for i in sorted(chosen)), truncated=wanted != set(chosen))
