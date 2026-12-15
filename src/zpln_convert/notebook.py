"""The YAML notebook, the source format of zpln-convert.

::

    notebook:                    # optional
      name: intro                # optional, see naming
      id: 2ABCDEFGH              # optional, see naming
      defaultInterpreterGroup: spark
      version: 0.12.1            # of Zeppelin
      config: {isZeppelinNotebookCronEnable: false}
    cells:
    - title: Count               # optional
      type: spark                # see interpreters
      enabled: true
      colWidth: 6.0              # optional, default 12
      fontSize: 9.0              # optional, default 9
      id: 20240513-092648_1913578715   # optional, kept in the .zpln
      code: |-
        sc.range(0, 10).count()

- ``parse_notebook`` validates a YAML text into a ``Notebook``.
- ``dump_notebook`` writes a ``Notebook`` back as YAML.

``notebook.schema.json``, beside this module, is the JSON Schema of the format,
for editors: it must accept and reject the same notebooks as
``parse_notebook`` (tests/test_schema.py checks it).

Comments are allowed anywhere (e.g. sct markers): they are not part of the
notebook.
"""

import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import yaml

from zpln_convert.errors import InputError
from zpln_convert.interpreters import DEFAULT_TYPE

DEFAULT_COL_WIDTH = 12.0
DEFAULT_FONT_SIZE = 9.0


def _default_config() -> dict[str, Any]:
    return {"isZeppelinNotebookCronEnable": False}


@dataclass(frozen=True)
class NotebookInfo:
    """The ``notebook:`` section: what Zeppelin stores about the notebook itself."""

    name: str | None = None
    id: str | None = None
    default_interpreter_group: str = "spark"
    version: str = "0.10.1"
    config: Mapping[str, Any] = field(default_factory=_default_config)


@dataclass(frozen=True)
class Cell:
    """A cell, which becomes a Zeppelin paragraph."""

    type: str = DEFAULT_TYPE
    code: str = ""
    title: str = ""
    enabled: bool = True
    col_width: float = DEFAULT_COL_WIDTH
    font_size: float = DEFAULT_FONT_SIZE
    id: str | None = None


@dataclass(frozen=True)
class Notebook:
    """A notebook: its ``notebook:`` section and its cells."""

    info: NotebookInfo = field(default_factory=NotebookInfo)
    cells: tuple[Cell, ...] = ()


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

NOTEBOOK_KEYS = frozenset({"notebook", "cells"})
INFO_KEYS = frozenset({"name", "id", "defaultInterpreterGroup", "version", "config"})
CELL_KEYS = frozenset({"type", "code", "title", "enabled", "colWidth", "fontSize", "id"})

# ASCII only, as in the schema (\w would also accept other letters in Python)
CELL_TYPE_PATTERN = "^[A-Za-z][A-Za-z0-9_.]*$"
_CELL_TYPE = re.compile(CELL_TYPE_PATTERN)

# Zeppelin's grid has 12 columns
MIN_COL_WIDTH = 1.0
MAX_COL_WIDTH = 12.0


def parse_notebook(text: str) -> Notebook:
    """Validate a YAML text into a Notebook.

    Raise InputError, naming the faulty cell and key, for invalid YAML, an
    unknown key or a value of the wrong type.
    """
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise InputError(f"invalid YAML: {error}") from error
    root = _mapping({} if data is None else data, "the notebook")
    _check_keys(root, NOTEBOOK_KEYS, "the notebook")
    # Only a missing or null value is none: an empty mapping is no list of cells
    cells = [] if root.get("cells") is None else root["cells"]
    if not isinstance(cells, list):
        raise InputError("'cells' must be a list of cells")
    return Notebook(
        info=_parse_info({} if root.get("notebook") is None else root["notebook"]),
        cells=tuple(_parse_cell(cell, f"cell {number}") for number, cell in enumerate(cells, 1)),
    )


def _parse_info(data: object) -> NotebookInfo:
    where = "the notebook: section"
    info = _mapping(data, where)
    _check_keys(info, INFO_KEYS, where)
    defaults = NotebookInfo()
    return NotebookInfo(
        name=_string(info, "name", where) or None,
        id=_string(info, "id", where) or None,
        default_interpreter_group=_string(info, "defaultInterpreterGroup", where)
        or defaults.default_interpreter_group,
        # "" is kept: to-yaml writes it for a note without a version
        version=defaults.version if info.get("version") is None else _string(info, "version", where),
        config=defaults.config if info.get("config") is None else _mapping(info["config"], where),
    )


def _parse_cell(data: object, where: str) -> Cell:
    cell = _mapping(data, where)
    _check_keys(cell, CELL_KEYS, where)
    cell_type = _string(cell, "type", where) or DEFAULT_TYPE
    if not _CELL_TYPE.match(cell_type):
        raise InputError(f"{where}: invalid type {cell_type!r}")
    enabled = cell.get("enabled", True)
    if not isinstance(enabled, bool):
        raise InputError(f"{where}: 'enabled' must be true or false, not {enabled!r}")
    col_width = _number(cell, "colWidth", DEFAULT_COL_WIDTH, where)
    if not MIN_COL_WIDTH <= col_width <= MAX_COL_WIDTH:
        raise InputError(f"{where}: 'colWidth' must be between 1 and 12, not {col_width:g}")
    font_size = _number(cell, "fontSize", DEFAULT_FONT_SIZE, where)
    if font_size <= 0:
        raise InputError(f"{where}: 'fontSize' must be positive, not {font_size:g}")
    return Cell(
        type=cell_type,
        code=_string(cell, "code", where),
        title=_string(cell, "title", where),
        enabled=enabled,
        col_width=col_width,
        font_size=font_size,
        id=_string(cell, "id", where) or None,
    )


def _mapping(data: object, where: str) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise InputError(f"{where} must be a mapping of keys to values")
    return data


def _check_keys(data: Mapping[str, Any], allowed: frozenset[str], where: str) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise InputError(
            f"{where}: unknown key {sorted(map(str, unknown))[0]!r} "
            f"(expected one of: {', '.join(sorted(allowed))})"
        )


def _string(data: Mapping[str, Any], key: str, where: str) -> str:
    """Return the value of key, a string, or "" if missing or empty."""
    value = data.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        # e.g. version: 0.12 is read as a number
        raise InputError(f"{where}: {key!r} must be a string (quote it), not {value!r}")
    return value


def _number(data: Mapping[str, Any], key: str, default: float, where: str) -> float:
    value = data.get(key, default)
    # bool is a subclass of int, but true is no width
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise InputError(f"{where}: {key!r} must be a number, not {value!r}")
    return float(value)


# ---------------------------------------------------------------------------
# Dumping
# ---------------------------------------------------------------------------

_HEADER = """\
# yaml-language-server: $schema={schema}
# =============================================================
# Zeppelin Notebook — YAML source of truth
# Generated from: {source}
# Date: {date}
#
# CELL TYPES: md | spark | spark.sql | sh | pyspark | r | text
#             flink | flink.ssql | flink.conf
# =============================================================

"""


def dump_notebook(notebook: Notebook, source: str, date: str, schema: str) -> str:
    """Write a notebook as YAML, after a header naming its source and date.

    The first line of the header points editors to the JSON Schema of the
    format, at the URL ``schema``.

    Only the non-default layout of a cell is written, to keep the YAML tidy.
    The code is always a block scalar (``|-``), so that it diffs line by line.
    """
    info = notebook.info
    document = {
        "notebook": {
            "name": info.name or "",
            "id": info.id or "",
            "defaultInterpreterGroup": info.default_interpreter_group,
            "version": info.version,
            "config": dict(info.config),
        },
        "cells": [_cell_document(cell) for cell in notebook.cells],
    }
    body = yaml.dump(
        document,
        Dumper=_Dumper,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
        width=sys.maxsize,  # no folding of long lines
    )
    return _HEADER.format(schema=schema, source=source, date=date) + body


def _cell_document(cell: Cell) -> dict[str, object]:
    document: dict[str, object] = {}
    if cell.title:
        document["title"] = cell.title
    document["type"] = cell.type
    document["enabled"] = cell.enabled
    if cell.col_width != DEFAULT_COL_WIDTH:
        document["colWidth"] = cell.col_width
    if cell.font_size != DEFAULT_FONT_SIZE:
        document["fontSize"] = cell.font_size
    if cell.id:
        document["id"] = cell.id
    document["code"] = _BlockStr(cell.code) if cell.code else ""
    return document


class _BlockStr(str):
    """A string always written as a block scalar, even on a single line."""

    __slots__ = ()


class _Dumper(yaml.SafeDumper):
    """Write multi-line strings as block scalars instead of quoted ones."""


def _represent_str(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


def _represent_block_str(dumper: yaml.SafeDumper, data: _BlockStr) -> yaml.ScalarNode:
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")


_Dumper.add_representer(str, _represent_str)
_Dumper.add_representer(_BlockStr, _represent_block_str)
