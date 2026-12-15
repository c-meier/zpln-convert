import pytest

from zpln_convert.interpreters import FALLBACK, clean_code, interpreter, paragraph_text, read_paragraph_text


@pytest.mark.parametrize(
    ("text", "editor_mode", "expected"),
    [
        ("%md\n# Title", "", ("md", "# Title")),
        ("%md # Title", "", ("md", "# Title")),
        ("%spark.sql\nselect 1", "", ("spark.sql", "select 1")),
        ("%sql\nselect 1", "", ("spark.sql", "select 1")),  # an alias
        ("%sh echo hi", "", ("sh", "echo hi")),
        ("%sh\r\nls", "", ("sh", "ls")),
        ("%text\nplain", "ace/mode/text", ("text", "plain")),
        ("%md", "", ("md", "")),
        # No %line: from the editor mode, else Spark
        ("val x = 1", "ace/mode/scala", ("spark", "val x = 1")),
        ("print(1)", "ace/mode/python", ("pyspark", "print(1)")),
        ("val x = 1", "", ("spark", "val x = 1")),
        # An unknown interpreter stays in the code
        ("%jdbc\nselect 1", "ace/mode/sql", ("spark.sql", "%jdbc\nselect 1")),
        ("%mdx\nhello", "", ("spark", "%mdx\nhello")),
    ],
)
def test_read_paragraph_text(text: str, editor_mode: str, expected: tuple[str, str]) -> None:
    assert read_paragraph_text(text, editor_mode) == expected


def test_shared_editor_mode_gives_the_first_type() -> None:
    assert read_paragraph_text("x", "ace/mode/sql") == ("spark.sql", "x")
    assert read_paragraph_text("x", "ace/mode/text") == ("text", "x")
    assert read_paragraph_text("<b>x</b>", "ace/mode/html") == ("angular", "<b>x</b>")


def test_clean_code() -> None:
    assert clean_code("\n  a = 1  \r\n\tb = 2\t\n\n") == "a = 1\n\tb = 2"


@pytest.mark.parametrize(
    ("cell_type", "expected"),
    [("spark", "val x = 1"), ("md", "%md\nval x = 1"), ("spark.sql", "%spark.sql\nval x = 1")],
)
def test_paragraph_text(cell_type: str, expected: str) -> None:
    assert paragraph_text(cell_type, "val x = 1") == expected


@pytest.mark.parametrize("cell_type", ["md", "spark", "spark.sql", "sh", "text", "flink.conf"])
def test_round_trip(cell_type: str) -> None:
    editor_mode = interpreter(cell_type).editor_mode
    assert read_paragraph_text(paragraph_text(cell_type, "code"), editor_mode) == (cell_type, "code")


def test_interpreter() -> None:
    assert interpreter("spark").completion
    assert not interpreter("md").completion
    assert interpreter("jdbc") == FALLBACK
