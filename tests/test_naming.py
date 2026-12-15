import shutil
import subprocess

import pytest

from zpln_convert.errors import InputError
from zpln_convert.naming import file_name, notebook_id, paragraph_id, parse_file_name, resolve_name_and_id


def test_notebook_id() -> None:
    assert notebook_id("spark_RDDs") == "D0D559FFF"


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="needs sha256sum")
def test_notebook_id_matches_the_documented_shell_command() -> None:
    shell = subprocess.run(
        ["sh", "-c", 'printf %s "$1" | sha256sum | cut -c1-9 | tr a-f A-F', "sh", "intro é"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert notebook_id("intro é") == shell.stdout.strip()


def test_paragraph_id() -> None:
    assert paragraph_id("2ABCDEFGH", 1) == "paragraph_2b0a880cae2d02cc"  # stable
    assert len({paragraph_id(n, p) for n in ("A", "B") for p in (1, 2)}) == 4


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("intro_2ABCDEFGH.zpln", ("intro", "2ABCDEFGH")),
        ("my_intro_2ABCDEFGH.zpln", ("my_intro", "2ABCDEFGH")),
        ("spark_RDDs.zpln", None),  # RDDs is no Zeppelin id
        ("intro_2abcdefgh.zpln", None),
        ("intro_2ABCDEFGH.json", None),
    ],
)
def test_parse_file_name(name: str, expected: tuple[str, str] | None) -> None:
    assert parse_file_name(name) == expected


def test_file_name() -> None:
    assert file_name("intro", "2ABCDEFGH") == "intro_2ABCDEFGH.zpln"


@pytest.mark.parametrize(
    ("name", "note_id"), [("../intro", "ID"), ("a/b", "ID"), ("..", "ID"), ("x", "a\\b")]
)
def test_file_name_is_no_path(name: str, note_id: str) -> None:
    with pytest.raises(InputError, match="cannot be part of a file name"):
        file_name(name, note_id)


def test_resolve_defaults() -> None:
    assert resolve_name_and_id(name=None, note_id=None, output_file_name=None, default_name="intro") == (
        "intro",
        notebook_id("intro"),
    )
    assert resolve_name_and_id(
        name="other", note_id=None, output_file_name="x.zpln", default_name="intro"
    ) == (
        "other",
        notebook_id("other"),
    )
    assert resolve_name_and_id(name="other", note_id="ID", output_file_name=None, default_name="intro") == (
        "other",
        "ID",
    )


def test_resolve_from_the_output_file() -> None:
    expected = ("my_intro", "2ABCDEFGH")
    for name, note_id in ((None, None), ("my_intro", "2ABCDEFGH")):
        assert (
            resolve_name_and_id(
                name=name, note_id=note_id, output_file_name="my_intro_2ABCDEFGH.zpln", default_name="x"
            )
            == expected
        )


@pytest.mark.parametrize(("name", "note_id"), [("other", None), (None, "3ABCDEFGH")])
def test_resolve_clash_with_the_output_file(name: str | None, note_id: str | None) -> None:
    with pytest.raises(InputError, match=r"does not match the output file intro_2ABCDEFGH\.zpln"):
        resolve_name_and_id(
            name=name, note_id=note_id, output_file_name="intro_2ABCDEFGH.zpln", default_name="x"
        )
