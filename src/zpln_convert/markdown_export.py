"""Markdown for display, from a note or a YAML notebook.

- ``note_to_markdown``: from a .zpln note, optionally with the results of its
  paragraphs (text, tables and HTML; images are skipped).
- ``notebook_to_markdown``: from a YAML notebook, which has no results.
- ``detect_format``: whether an input is a .zpln note or a YAML notebook.

Markdown cells are written as their source, other cells as code blocks;
disabled cells are left out.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from zpln_convert.interpreters import INTERPRETERS, read_paragraph_text
from zpln_convert.note import Note
from zpln_convert.notebook import Notebook

Format = Literal["zpln", "yaml"]

_CHART_LABELS = {
    "table": "Table",
    "multiBarChart": "Bar Chart",
    "pieChart": "Pie Chart",
    "lineChart": "Line Chart",
    "scatterChart": "Scatter Chart",
    "stackedAreaChart": "Stacked Area Chart",
}


@dataclass(frozen=True)
class _Cell:
    """What the export needs of a cell, from a note or a notebook."""

    type: str
    code: str
    title: str
    enabled: bool
    results: tuple[Mapping[str, Any], ...] = ()
    """The result messages of the last successful run: ``{"type": ..., "data": ...}``."""
    charts: Mapping[str, Any] = field(default_factory=dict)
    """``config.results`` of the paragraph: how each result is displayed, by index."""


def detect_format(file_suffix: str | None, content: str) -> Format:
    """Return the format of an input: from its file suffix, else its content."""
    if file_suffix is not None:
        return "zpln" if file_suffix == ".zpln" else "yaml"
    return "zpln" if content.lstrip().startswith("{") else "yaml"


def note_to_markdown(note: Note, *, with_results: bool) -> str:
    """Return the Markdown of a note, with the results of its paragraphs if asked."""
    cells = []
    for paragraph in note.get("paragraphs", []):
        config = paragraph.get("config") or {}
        cell_type, code = read_paragraph_text(paragraph.get("text") or "", config.get("editorMode", ""))
        results = paragraph.get("results") or {}
        cells.append(
            _Cell(
                type=cell_type,
                code=code,
                title=paragraph.get("title") or "",
                enabled=config.get("enabled", True),
                results=tuple(results.get("msg", [])) if results.get("code") == "SUCCESS" else (),
                charts=config.get("results", {}),
            )
        )
    return _markdown(note.get("name") or "", cells, with_results=with_results)


def notebook_to_markdown(notebook: Notebook) -> str:
    """Return the Markdown of a YAML notebook."""
    cells = [_Cell(cell.type, cell.code, cell.title, cell.enabled) for cell in notebook.cells]
    return _markdown(notebook.info.name or "", cells, with_results=False)


def _markdown(name: str, cells: Iterable[_Cell], *, with_results: bool) -> str:
    parts = [f"# {name}\n"] if name else []
    for cell in cells:
        if not cell.enabled:
            continue
        if cell.title:
            parts.append(f"### {cell.title}\n")
        if cell.type == "md":
            # The source: the result is only its HTML rendering
            parts.append(cell.code)
        else:
            language = INTERPRETERS[cell.type].language if cell.type in INTERPRETERS else cell.type
            parts.append(f"```{language}\n{cell.code}\n```")
            results = _results(cell.results, cell.charts) if with_results else ""
            if results:
                parts.append(f"<details><summary>Output</summary>\n\n{results}\n\n</details>")
        parts.append("")  # a blank line between cells
    return "\n".join(parts).rstrip() + "\n"


def _results(messages: Iterable[Mapping[str, Any]], charts: Mapping[str, Any]) -> str:
    """Return the Markdown of the result messages of a paragraph.

    TEXT gives a code block (``ansi`` if colored), TABLE a table after its
    chart settings, HTML is kept as is. IMG is skipped: its base64 data would
    be huge.
    """
    parts = []
    for index, message in enumerate(messages):
        data: str = message.get("data") or ""
        if not data.strip():
            continue
        match message.get("type", "TEXT"):
            case "TEXT":
                language = "ansi" if "\x1b[" in data else ""
                parts.append(f"```{language}\n{data.rstrip()}\n```")
            case "TABLE":
                chart = _chart(charts.get(str(index), {}).get("graph", {}))
                parts.append((f"{chart}\n\n" if chart else "") + _table(data))
            case "HTML":
                parts.append(data.strip())
    return "\n\n".join(parts)


def _table(data: str) -> str:
    """Return a TABLE result (tab-separated, header first) as a Markdown table."""
    rows = [line.split("\t") for line in data.strip().splitlines()]
    if not rows:
        return ""
    header, body = rows[0], rows[1:]
    lines = [_table_row(header), _table_row(["---"] * len(header))]
    lines += [_table_row(row) for row in body]
    return "\n".join(lines)


def _table_row(cells: list[str]) -> str:
    return "| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |"


def _chart(graph: Mapping[str, Any]) -> str:
    """Return the chart settings of a TABLE result as a short quote, if any."""
    if not graph:
        return ""
    mode = graph.get("mode", "table")
    parts = [f"Display: **{_CHART_LABELS.get(mode, mode)}**"]
    keys = [key["name"] for key in graph.get("keys", []) if key.get("name")]
    values = [f"{v['name']} ({v.get('aggr', 'sum')})" for v in graph.get("values", []) if v.get("name")]
    groups = [group["name"] for group in graph.get("groups", []) if group.get("name")]
    if keys:
        parts.append("Keys: " + ", ".join(keys))
    if values:
        parts.append("Values: " + ", ".join(values))
    if groups:
        parts.append("Groups: " + ", ".join(groups))
    return "> " + " · ".join(parts)
