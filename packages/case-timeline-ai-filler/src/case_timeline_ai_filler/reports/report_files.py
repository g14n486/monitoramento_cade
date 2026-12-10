"""Writes a report as JSON (for programs) and Markdown (for reading), side by side."""

import json
from pathlib import Path

from case_timeline_ai_filler.reports.report_markdown import render_markdown


def write_report(stem: Path, report: dict[str, object]) -> tuple[Path, Path]:
    """``<stem>.report.json`` and ``<stem>.report.md``; returns both paths."""
    stem.parent.mkdir(parents=True, exist_ok=True)
    json_path, markdown_path = stem.with_name(stem.name + ".report.json"), stem.with_name(stem.name + ".report.md")
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path
