from typing import Any

from zpln_convert.conversion import note_to_notebook, notebook_to_note, render_markdown
from zpln_convert.naming import paragraph_id
from zpln_convert.notebook import Cell, Notebook, NotebookInfo

NOTE: dict[str, Any] = {
    "paragraphs": [
        {
            "title": "",
            "text": "%md\n# Title\n\nSome *text*.  ",
            "config": {"editorMode": "ace/mode/markdown", "enabled": True},
            "id": "p1",
            "results": {"code": "SUCCESS", "msg": [{"type": "HTML", "data": "<h1>Title</h1>"}]},
        },
        {
            "title": "Count",
            "text": "val n = sc.range(0, 10).count()",
            "config": {"editorMode": "ace/mode/scala", "colWidth": 6, "fontSize": 9.0},
            "id": "p2",
        },
        {"text": "%sh\nls /data", "config": {"enabled": False}, "id": "p3"},
    ],
    "name": "example",
    "id": "2ABCDEFGH",
    "defaultInterpreterGroup": "spark",
    "version": "0.12.1",
    "config": {"isZeppelinNotebookCronEnable": False},
}


def test_note_to_notebook() -> None:
    assert note_to_notebook(NOTE) == Notebook(
        info=NotebookInfo(name="example", id="2ABCDEFGH", version="0.12.1"),
        cells=(
            Cell(type="md", code="# Title\n\nSome *text*.", id="p1"),
            Cell(type="spark", code="val n = sc.range(0, 10).count()", title="Count", col_width=6.0, id="p2"),
            Cell(type="sh", code="ls /data", enabled=False, id="p3"),
        ),
    )


def test_note_to_notebook_without_fields() -> None:
    notebook = note_to_notebook({})
    assert notebook == Notebook(info=NotebookInfo(version="", config={}))


def _note(notebook: Notebook) -> dict[str, Any]:
    return notebook_to_note(notebook, name="intro", note_id="ID", date="2026-01-01 00:00:00.000")


def test_notebook_to_note() -> None:
    note = _note(note_to_notebook(NOTE))
    assert (note["name"], note["id"], note["version"]) == ("intro", "ID", "0.12.1")
    md, spark, sh = note["paragraphs"]
    assert [p["text"] for p in note["paragraphs"]] == [
        "%md\n# Title\n\nSome *text*.",
        "val n = sc.range(0, 10).count()",  # the default interpreter: no %spark line
        "%sh\nls /data",
    ]
    assert [p["id"] for p in note["paragraphs"]] == ["p1", "p2", "p3"]
    assert {(p["dateCreated"], p["dateUpdated"]) for p in note["paragraphs"]} == {
        ("2026-01-01 00:00:00.000", "2026-01-01 00:00:00.000")
    }
    # Markdown is rendered, so that it displays without being run
    assert md["status"] == "FINISHED"
    assert md["config"]["editorHide"]
    assert "<h1>Title</h1>" in md["results"]["msg"][0]["data"]
    assert spark["status"] == "READY"
    assert "results" not in spark
    assert spark["title"] == "Count"
    assert spark["config"]["title"] is True
    assert spark["config"]["colWidth"] == 6.0
    assert spark["config"]["editorSetting"] == {
        "language": "scala",
        "editOnDblClick": False,
        "completionKey": "TAB",
        "completionSupport": True,
    }
    assert sh["config"]["enabled"] is False
    assert sh["config"]["editorSetting"]["completionSupport"] is False


def test_derived_paragraph_ids() -> None:
    note = _note(Notebook(cells=(Cell(code="a"), Cell(code="b", id="kept"), Cell(code="c"))))
    assert [p["id"] for p in note["paragraphs"]] == [paragraph_id("ID", 1), "kept", paragraph_id("ID", 3)]
    assert note["paragraphs"][0]["jobName"] == paragraph_id("ID", 1)


def test_empty_markdown_has_no_result() -> None:
    assert "results" not in _note(Notebook(cells=(Cell(type="md"),)))["paragraphs"][0]


def test_render_markdown() -> None:
    html = render_markdown('"Quotes" -- and a table:\n\n| a |\n|---|\n| 1 |\n\n```\ncode\n```')
    assert html.startswith('<div class="markdown-body">\n')
    assert html.endswith("\n\n</div>")
    assert "&ldquo;Quotes&rdquo; &ndash;" in html  # smarty
    assert "<table>" in html
    assert "<code>code" in html
