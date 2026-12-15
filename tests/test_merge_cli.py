"""The zpln-merge command, as git runs it."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from zpln_convert.merge_cli import main


def _write_note(path: Path, text: str) -> Path:
    path.write_text(json.dumps({"paragraphs": [{"id": "1", "text": text}]}))
    return path


def test_merge(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _write_note(tmp_path / "base", "x")
    ours = _write_note(tmp_path / "ours", "x ours")
    theirs = _write_note(tmp_path / "theirs", "x")
    assert main([str(base), str(ours), str(theirs)]) == 0
    assert json.loads(ours.read_text())["paragraphs"][0]["text"] == "x ours"
    assert capsys.readouterr().err == ""


def test_merge_conflict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _write_note(tmp_path / "base", "x")
    ours = _write_note(tmp_path / "ours", "x ours")
    theirs = _write_note(tmp_path / "theirs", "x theirs")
    assert main([str(base), str(ours), str(theirs), "-L", "HEAD", "-n", "nb.zpln"]) == 1
    assert "<<<<<<< HEAD\nx ours" in json.loads(ours.read_text())["paragraphs"][0]["text"]
    assert ">>>>>>> theirs" in json.loads(ours.read_text())["paragraphs"][0]["text"]
    assert "zpln-merge: nb.zpln: conflict in the code of 1 paragraph(s)" in capsys.readouterr().err


def test_merge_without_base(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.write_text("")  # git gives an empty file when the note is new on both sides
    ours = _write_note(tmp_path / "ours", "x")
    assert main([str(base), str(ours), str(_write_note(tmp_path / "theirs", "x"))]) == 0


def test_merge_invalid_note_is_left_as_is(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _write_note(tmp_path / "base", "x")
    ours = tmp_path / "ours"
    ours.write_text("<<<<<<< not json")
    assert main([str(base), str(ours), str(base), "-n", "nb.zpln"]) == 2
    assert ours.read_text() == "<<<<<<< not json"
    assert "zpln-merge: error: nb.zpln: not a Zeppelin notebook" in capsys.readouterr().err


def test_merge_too_many_labels(tmp_path: Path) -> None:
    note = _write_note(tmp_path / "note", "x")
    assert main([str(note), str(note), str(note), "-L", "a", "-L", "b", "-L", "c"]) == 2


def test_does_not_load_the_conversion_dependencies() -> None:
    # The merge only needs the standard library
    code = (
        "import sys; from zpln_convert import merge_cli; "
        "print('yaml' in sys.modules, 'markdown' in sys.modules)"
    )
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert loaded.stdout.split() == ["False", "False"]


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.startswith("zpln-merge ")
