"""The Zeppelin interpreters a cell can use, and how a paragraph selects one.

A Zeppelin paragraph selects its interpreter with a first line such as ``%md``
or ``%spark.sql``; without one, it uses the notebook's default interpreter
(Spark, for the notebooks this tool targets). The YAML format stores the
interpreter as the cell ``type``, and the code without that line.

- ``read_paragraph_text`` splits a paragraph's text into a type and its code.
- ``paragraph_text`` joins them back.
- ``interpreter`` gives the editor settings Zeppelin uses for a type.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Interpreter:
    """The editor settings Zeppelin gives the paragraphs of an interpreter."""

    editor_mode: str
    """``config.editorMode``: the syntax highlighting."""
    language: str
    """``config.editorSetting.language``, also the language of Markdown code blocks."""
    completion: bool
    """``config.editorSetting.completionSupport``, as in the ``interpreter-setting.json`` of
    the interpreter (Zeppelin sets it again when the paragraph runs)."""


# By cell type, which is also the name after % in the paragraph text
INTERPRETERS: dict[str, Interpreter] = {
    "md": Interpreter("ace/mode/markdown", "markdown", completion=False),
    "spark": Interpreter("ace/mode/scala", "scala", completion=True),
    "spark.sql": Interpreter("ace/mode/sql", "sql", completion=True),
    "sh": Interpreter("ace/mode/sh", "sh", completion=False),
    "pyspark": Interpreter("ace/mode/python", "python", completion=True),
    "r": Interpreter("ace/mode/r", "r", completion=True),
    "text": Interpreter("ace/mode/text", "text", completion=False),
    "flink": Interpreter("ace/mode/scala", "scala", completion=True),
    "flink.ssql": Interpreter("ace/mode/sql", "sql", completion=False),
    "flink.conf": Interpreter("ace/mode/text", "text", completion=False),
    "angular": Interpreter("ace/mode/html", "html", completion=False),
}

# Other names Zeppelin accepts after %
ALIASES = {"sql": "spark.sql"}

# For a type unknown to this table: the settings of the default interpreter,
# without completion
FALLBACK = Interpreter("ace/mode/scala", "scala", completion=False)

# The type of a paragraph without a %line, from its editor mode. Several types
# share an editor mode: the first one in INTERPRETERS wins (spark over flink).
_TYPE_BY_EDITOR_MODE: dict[str, str] = {}
for _type, _interpreter in INTERPRETERS.items():
    _TYPE_BY_EDITOR_MODE.setdefault(_interpreter.editor_mode, _type)

DEFAULT_TYPE = "spark"

_INTERPRETER_LINE = re.compile(r"%(?P<name>[\w.]+)(?=\s|$)")


def interpreter(cell_type: str) -> Interpreter:
    """Return the editor settings of a cell type (``FALLBACK`` if unknown)."""
    return INTERPRETERS.get(cell_type, FALLBACK)


def clean_code(code: str) -> str:
    """Return code without carriage returns, trailing spaces and blank edges.

    Zeppelin keeps whatever the editor sent; the YAML should only change when
    the code does.
    """
    lines = code.replace("\r\n", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines).strip()


def read_paragraph_text(text: str, editor_mode: str) -> tuple[str, str]:
    """Split the text of a paragraph into its cell type and cleaned code.

    The type comes from the ``%name`` at the start of the text, else from the
    editor mode, else it is the default ``spark``. An unknown ``%name`` stays
    in the code, so that it is not lost.
    """
    match = _INTERPRETER_LINE.match(text)
    if match:
        name = ALIASES.get(match["name"], match["name"])
        if name in INTERPRETERS:
            return name, clean_code(text[match.end() :])
    return _TYPE_BY_EDITOR_MODE.get(editor_mode, DEFAULT_TYPE), clean_code(text)


def paragraph_text(cell_type: str, code: str) -> str:
    """Return the text of a paragraph: its ``%type`` line, then its code.

    Spark paragraphs have no ``%spark`` line, as in the notebooks Zeppelin
    creates: Spark is the default interpreter.
    """
    if cell_type == DEFAULT_TYPE:
        return code
    return f"%{cell_type}\n{code}"
