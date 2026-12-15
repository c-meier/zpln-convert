from typing import Any

import pytest

from zpln_convert.markdown_export import detect_format, note_to_markdown, notebook_to_markdown
from zpln_convert.notebook import Cell, Notebook, NotebookInfo


def _paragraph(text: str, messages: list[dict[str, Any]] | None = None, **config: Any) -> dict[str, Any]:
    paragraph: dict[str, Any] = {"text": text, "config": config}
    if messages is not None:
        paragraph["results"] = {"code": "SUCCESS", "msg": messages}
    return paragraph


NOTE: dict[str, Any] = {
    "name": "example",
    "paragraphs": [
        _paragraph("%md\n# Intro", [{"type": "HTML", "data": "<h1>Intro</h1>"}]),
        dict(_paragraph("val n = 1", [{"type": "TEXT", "data": "n: Int = 1\n"}]), title="Count"),
        _paragraph("%sh\nls", [{"type": "TEXT", "data": "secret"}], enabled=False),
        _paragraph(
            "%spark.sql\nselect word, count",
            [
                {"type": "TABLE", "data": "word\tcount\na|b\t3\n"},
                {"type": "IMG", "data": "AAAA"},
                {"type": "HTML", "data": "<b>bold</b>\n"},
                {"type": "TEXT", "data": "   "},
            ],
            results={
                "0": {
                    "graph": {
                        "mode": "multiBarChart",
                        "keys": [{"name": "word"}],
                        "values": [{"name": "count", "aggr": "sum"}],
                    }
                }
            },
        ),
        _paragraph("val colored = 1", [{"type": "TEXT", "data": "\x1b[31mred\x1b[0m"}]),
        {"text": "val failed = 1", "results": {"code": "ERROR", "msg": [{"type": "TEXT", "data": "boom"}]}},
    ],
}


def test_note_without_results() -> None:
    assert note_to_markdown(NOTE, with_results=False) == (
        "# example\n\n"
        "# Intro\n\n"
        "### Count\n\n```scala\nval n = 1\n```\n\n"
        "```sql\nselect word, count\n```\n\n"
        "```scala\nval colored = 1\n```\n\n"
        "```scala\nval failed = 1\n```\n"
    )


def test_note_with_results() -> None:
    markdown = note_to_markdown(NOTE, with_results=True)
    assert "```scala\nval n = 1\n```\n<details><summary>Output</summary>\n\n```\nn: Int = 1\n```" in markdown
    assert "> Display: **Bar Chart** · Keys: word · Values: count (sum)\n\n" in markdown
    assert "| word | count |\n| --- | --- |\n| a\\|b | 3 |" in markdown  # the | of a cell escaped
    assert "<b>bold</b>" in markdown
    assert "AAAA" not in markdown  # images are skipped
    assert "```ansi\n\x1b[31mred" in markdown
    assert "secret" not in markdown  # disabled paragraph
    assert "boom" not in markdown  # failed run
    assert "<h1>Intro</h1>" not in markdown  # Markdown: the source, not its rendering


def test_notebook() -> None:
    notebook = Notebook(
        info=NotebookInfo(name="intro"),
        cells=(Cell(type="md", code="Hello"), Cell(type="jdbc", code="select 1"), Cell(enabled=False)),
    )
    assert notebook_to_markdown(notebook) == "# intro\n\nHello\n\n```jdbc\nselect 1\n```\n"


@pytest.mark.parametrize(
    ("suffix", "content", "expected"),
    [
        (".zpln", "", "zpln"),
        (".yaml", "{", "yaml"),
        (None, '  {"paragraphs": []}', "zpln"),
        (None, "cells:", "yaml"),
    ],
)
def test_detect_format(suffix: str | None, content: str, expected: str) -> None:
    assert detect_format(suffix, content) == expected
