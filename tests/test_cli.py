"""The command line: files, stdin and stdout, exit status and messages."""

import io
import json
from pathlib import Path

import pytest

from zpln_convert.cli import main
from zpln_convert.naming import notebook_id

SOURCE = """\
notebook:
  name: intro
cells:
- type: md
  id: p1
  code: '# Hello'
- type: spark
  id: p2
  code: val n = 1
"""


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "intro.yaml"
    path.write_text(SOURCE)
    return path


def _stdin(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def test_to_zpln_beside_the_input(source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["to-zpln", str(source)]) == 0
    output = source.parent / f"intro_{notebook_id('intro')}.zpln"
    note = json.loads(output.read_text())
    assert [p["id"] for p in note["paragraphs"]] == ["p1", "p2"]
    assert capsys.readouterr().err == f"✓ Wrote {output} (2 paragraphs)\n"


def test_to_zpln_name_and_id_from_the_output_file(source: Path) -> None:
    output = source.parent / "my_intro_2ABCDEFGH.zpln"
    assert main(["to-zpln", str(source), "-o", str(output), "--name", "my_intro"]) == 0
    note = json.loads(output.read_text())
    assert (note["name"], note["id"]) == ("my_intro", "2ABCDEFGH")


def test_to_zpln_clash(source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = source.parent / "other_2ABCDEFGH.zpln"  # the YAML says intro
    assert main(["to-zpln", str(source), "-o", str(output)]) == 2
    assert "error: notebook name 'intro' does not match the output file" in capsys.readouterr().err
    assert not output.exists()


def test_to_zpln_stdin_to_stdout(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _stdin(monkeypatch, "cells:\n- code: x\n")
    assert main(["to-zpln", "--date", "2026-01-01", "--id", "2ABCDEFGH"]) == 0
    out, err = capsys.readouterr()
    note = json.loads(out)
    assert (note["name"], note["id"]) == ("Untitled", "2ABCDEFGH")
    assert note["paragraphs"][0]["dateCreated"] == "2026-01-01 00:00:00.000"
    assert note["paragraphs"][0]["id"].startswith("paragraph_")
    assert err == ""


def test_to_zpln_fixed_date_is_reproducible(source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    outputs = []
    for _ in range(2):
        main(["to-zpln", str(source), "-o", "-", "--date", "2026-01-01 08:15"])
        outputs.append(capsys.readouterr().out)
    assert outputs[0] == outputs[1]
    assert '"dateUpdated": "2026-01-01 08:15:00.000"' in outputs[0]


def test_invalid_date(source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["to-zpln", str(source), "--date", "soon"])
    assert exit_info.value.code == 2
    assert "invalid date 'soon'" in capsys.readouterr().err


def test_invalid_yaml(source: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source.write_text("cells:\n- titel: x\n")
    assert main(["to-zpln", str(source)]) == 2
    assert capsys.readouterr().err.startswith("zpln-convert: error: cell 1: unknown key 'titel'")


def test_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["to-yaml", str(tmp_path / "missing.zpln")]) == 2
    assert "missing.zpln: No such file or directory" in capsys.readouterr().err


def test_to_yaml_round_trip(source: Path) -> None:
    main(["to-zpln", str(source), "-o", str(source.parent / "back.zpln")])
    assert main(["to-yaml", str(source.parent / "back.zpln")]) == 0
    yaml_text = (source.parent / "back.yaml").read_text()
    assert "# Generated from: back.zpln" in yaml_text
    assert "  id: p2\n  code: |-\n    val n = 1\n" in yaml_text


def test_to_md(source: Path) -> None:
    assert main(["to-md", str(source)]) == 0
    assert (source.parent / "intro.md").read_text() == "# intro\n\n# Hello\n\n```scala\nval n = 1\n```\n"


def test_to_md_detects_a_note_on_stdin(
    source: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    note = source.parent / "n.zpln"
    main(["to-zpln", str(source), "-o", str(note)])
    _stdin(monkeypatch, note.read_text())
    capsys.readouterr()
    assert main(["to-md", "-r"]) == 0
    assert capsys.readouterr().out == "# intro\n\n# Hello\n\n```scala\nval n = 1\n```\n"


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.startswith("zpln-convert ")
