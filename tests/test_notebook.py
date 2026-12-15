import re

import pytest

from zpln_convert.errors import InputError
from zpln_convert.notebook import Cell, Notebook, NotebookInfo, dump_notebook, parse_notebook

SOURCE = """\
notebook:
  name: intro
  id: 2ABCDEFGH
  defaultInterpreterGroup: spark
  version: 0.12.1
  config:
    isZeppelinNotebookCronEnable: false
cells:
- title: Count
  type: spark
  enabled: true
  colWidth: 6.0
  id: p1
  code: |-
    val n = 1
    println(n)
- type: md
  enabled: false
  code: '# Title'
"""


def test_parse() -> None:
    assert parse_notebook(SOURCE) == Notebook(
        info=NotebookInfo(name="intro", id="2ABCDEFGH", version="0.12.1"),
        cells=(
            Cell(type="spark", code="val n = 1\nprintln(n)", title="Count", col_width=6.0, id="p1"),
            Cell(type="md", code="# Title", enabled=False),
        ),
    )


def test_parse_defaults() -> None:
    assert parse_notebook("") == Notebook()
    assert parse_notebook("cells:\n- code:\n") == Notebook(cells=(Cell(),))


def test_comments_are_ignored() -> None:
    # e.g. sct markers, holding a solution and a student version of a cell
    source = "cells:\n- type: spark\n  ##![\n  code: solution()\n  ##!-\n  #code: ???\n  ##!]\n"
    assert parse_notebook(source).cells[0].code == "solution()"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("cells: [", "invalid YAML"),
        ("- a\n- b\n", "the notebook must be a mapping"),
        ("cell: []\n", "unknown key 'cell'"),
        ("cells: {}\n", "'cells' must be a list"),
        ("notebook: []\n", "the notebook: section must be a mapping"),
        ("[]\n", "the notebook must be a mapping"),
        ("cells:\n- titel: x\n", "cell 1: unknown key 'titel'"),
        ("cells:\n- code: x\n- enabled: yes please\n", "cell 2: 'enabled' must be true or false"),
        ("cells:\n- colWidth: wide\n", "cell 1: 'colWidth' must be a number"),
        ("cells:\n- colWidth: true\n", "cell 1: 'colWidth' must be a number"),
        ("cells:\n- type: 'md\nevil'\n", "cell 1: invalid type"),
        ("cells:\n- code: 12\n", "cell 1: 'code' must be a string"),
        ("notebook:\n  version: 0.12\n", "'version' must be a string (quote it)"),
        ("notebook:\n  owner: me\n", "the notebook: section: unknown key 'owner'"),
    ],
)
def test_parse_errors(source: str, message: str) -> None:
    with pytest.raises(InputError, match=re.escape(message)):
        parse_notebook(source)


def test_dump() -> None:
    text = dump_notebook(parse_notebook(SOURCE), "intro.zpln", "2026-01-01 10:00", "schema.json")
    header, _, body = text.partition("\n\n")
    assert "# Generated from: intro.zpln\n# Date: 2026-01-01 10:00" in header
    # Only the non-default layout; the code always as a block
    assert body == SOURCE.replace("code: '# Title'", "code: |-\n    # Title")


def test_dump_parse_round_trip() -> None:
    notebook = Notebook(
        info=NotebookInfo(version=""),
        cells=(
            Cell(type="sh", code="echo 'a: b'\nls", title="multi\nline", font_size=12.0),
            Cell(code=""),
        ),
    )
    assert parse_notebook(dump_notebook(notebook, "stdin", "now", "schema.json")) == notebook
