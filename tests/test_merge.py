import copy
from typing import Any

import pytest

from zpln_convert.errors import InputError
from zpln_convert.merge import Labels, merge_notes, report


def _note(*paragraphs: dict[str, Any]) -> dict[str, Any]:
    return {"paragraphs": [copy.deepcopy(p) for p in paragraphs], "name": "n", "id": "2ABCDEFGH"}


def _para(pid: str, text: str, run: str | None = None, **fields: Any) -> dict[str, Any]:
    paragraph: dict[str, Any] = {"id": pid, "text": text, "config": {}, "status": "READY", **fields}
    if run:
        paragraph.update(status="FINISHED", dateFinished=run, results={"msg": [{"data": f"out {run}"}]})
    return paragraph


def test_same_code_run_on_both_sides() -> None:
    base = _note(_para("1", "import x"), _para("2", "a"), _para("3", "b"))
    ours = _note(
        _para("1", "import x", run="2026-01-02"), _para("2", "a ours", run="2026-01-02"), _para("3", "b")
    )
    theirs = _note(
        _para("1", "import x", run="2026-01-03"), _para("2", "a"), _para("3", "b theirs", run="2026-01-03")
    )
    result = merge_notes(base, ours, theirs)
    assert result.conflicts == ()
    p1, p2, p3 = result.note["paragraphs"]
    assert p1["dateFinished"] == "2026-01-03"  # the last run
    assert (p2["text"], p2["dateFinished"]) == ("a ours", "2026-01-02")  # the run of the changed code
    assert (p3["text"], p3["dateFinished"]) == ("b theirs", "2026-01-03")


def test_conflict_keeps_the_interpreter_line() -> None:
    base = _note(_para("1", "%spark\nbase"))
    ours = _note(_para("1", "%spark\nours"))
    theirs = _note(_para("1", "%spark\ntheirs"))
    result = merge_notes(base, ours, theirs, Labels("HEAD", "branch"))
    assert result.conflicts == ("1",)
    assert (
        result.note["paragraphs"][0]["text"] == "%spark\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> branch"
    )


def test_conflict_without_a_common_interpreter_line() -> None:
    result = merge_notes(_note(_para("1", "a")), _note(_para("1", "%md\nb")), _note(_para("1", "%sh\nc")))
    assert result.note["paragraphs"][0]["text"] == "<<<<<<< ours\n%md\nb\n=======\n%sh\nc\n>>>>>>> theirs"


def test_added_and_deleted_paragraphs() -> None:
    base = _note(_para("1", "a"), _para("2", "b"), _para("3", "c"))
    ours = _note(_para("1", "a"), _para("3", "c"), _para("4", "ours new"))  # deletes 2
    theirs = _note(_para("5", "theirs first"), _para("1", "a"), _para("6", "theirs new"), _para("2", "b"))
    result = merge_notes(base, ours, theirs)  # theirs deletes 3
    # Our order, with their new paragraphs after the paragraph they follow
    assert [p["id"] for p in result.note["paragraphs"]] == ["5", "1", "6", "4"]


def test_deleted_but_changed_on_the_other_side_is_kept() -> None:
    base = _note(_para("1", "a"), _para("2", "b"))
    ours = _note(_para("1", "a"))
    theirs = _note(_para("1", "a"), _para("2", "b changed"))
    result = merge_notes(base, ours, theirs)
    assert [p["text"] for p in result.note["paragraphs"]] == ["a", "b changed"]


def test_added_on_both_sides() -> None:
    result = merge_notes({}, _note(_para("1", "ours")), _note(_para("1", "theirs")))
    assert result.note["paragraphs"][0]["text"] == "ours"
    assert result.paragraph_warnings == {"1": ("paragraph added on both sides",)}
    assert merge_notes({}, _note(_para("1", "x")), _note(_para("1", "x"))).paragraph_warnings == {}


def test_settings_key_by_key() -> None:
    base = _note(
        _para("1", "a", config={"editorHide": False, "colWidth": 12, "results": {"0": {"mode": "table"}}})
    )
    ours, theirs = copy.deepcopy(base), copy.deepcopy(base)
    our, their = ours["paragraphs"][0], theirs["paragraphs"][0]
    our["config"].update(editorHide=True, colWidth=6, enabled=True, newKey=1)
    their["config"].update(colWidth=4, results={"0": {"mode": "pieChart"}}, enabled=False, newKey=2)
    our["title"], their["title"] = "Ours", "Theirs"
    ours["name"], theirs["name"] = "ours name", "theirs name"
    ours["info"], theirs["info"] = {"running": True}, {"running": False}
    result = merge_notes(base, ours, theirs)
    assert result.conflicts == ()
    paragraph = result.note["paragraphs"][0]
    assert paragraph["config"] == {
        "editorHide": True,
        "colWidth": 6,
        "results": {"0": {"mode": "pieChart"}},
        "enabled": True,
        "newKey": 1,
    }
    assert (paragraph["title"], result.note["name"]) == ("Ours", "ours name")
    # Not the display (colWidth) nor the runtime info; unknown fields warn
    assert result.paragraph_warnings == {"1": ("title", "config.enabled", "config.newKey")}
    assert result.note_warnings == ("name",)


def test_deleted_field() -> None:
    base = _note(_para("1", "a", title="T"))
    ours = _note(_para("1", "a"))
    result = merge_notes(base, ours, base)
    assert "title" not in result.note["paragraphs"][0]


def test_note_keys_keep_our_order() -> None:
    ours = _note(_para("1", "a"))
    result = merge_notes(ours, ours, {**ours, "extra": 1})
    assert list(result.note) == ["paragraphs", "name", "id", "extra"]
    assert merge_notes({}, {}, {}).note == {"paragraphs": []}


@pytest.mark.parametrize(
    ("paragraphs", "message"),
    [
        ([{"text": "a"}], "paragraph 1 has no id"),
        ([{"id": "1"}, {"id": "1"}], "two paragraphs have the id '1'"),
    ],
)
def test_invalid_ids(paragraphs: list[dict[str, Any]], message: str) -> None:
    with pytest.raises(InputError, match=message):
        merge_notes({}, {"paragraphs": paragraphs}, {})


def test_report() -> None:
    base = _note(_para("1", "%spark\nval a = 1"), _para("2", "b", title="Second"))
    ours = _note(_para("1", "%spark\nval a = 2"), _para("2", "b", title="Ours"))
    theirs = _note(_para("1", "%spark\nval a = 3"), _para("2", "b", title="Theirs"))
    ours["name"], theirs["name"] = "x", "y"
    labels = Labels("HEAD", "branch")
    assert report(merge_notes(base, ours, theirs, labels), "nb.zpln", labels) == [
        "nb.zpln: changed on both sides, the version of HEAD is kept:\n  - notebook: name\n  - Ours: title",
        "nb.zpln: conflict in the code of 1 paragraph(s), marked with <<<<<<< ======= >>>>>>> "
        "in the notebook:\n  - val a = 2",
    ]
    assert report(merge_notes(base, base, base), "nb.zpln") == []
