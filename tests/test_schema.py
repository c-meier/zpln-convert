"""notebook.schema.json, for editors, must agree with parse_notebook."""

import json
from importlib.resources import files
from typing import Any

import jsonschema
import pytest
import yaml

from zpln_convert import notebook
from zpln_convert.errors import InputError
from zpln_convert.interpreters import INTERPRETERS
from zpln_convert.notebook import dump_notebook, parse_notebook

SCHEMA: dict[str, Any] = json.loads(files("zpln_convert").joinpath("notebook.schema.json").read_text())
VALIDATOR = jsonschema.Draft202012Validator(SCHEMA)
CELL = SCHEMA["$defs"]["cell"]

VALID = [
    "",
    "cells:\n",
    "notebook:\ncells: []\n",
    "notebook:\n  name: intro\n  version: '0.12'\n  config: {looknfeel: default}\ncells:\n"
    "- {type: md, code: '# Hi', title: T, enabled: false, colWidth: 6, fontSize: 10.5, id: p1}\n"
    "- {type: jdbc, code: null}\n"
    "- {}\n",
]

INVALID = [
    "- a\n",
    "cell: []\n",
    "cells: {}\n",
    "notebook: []\n",
    "notebook:\n  owner: me\n",
    "notebook:\n  version: 0.12\n",
    "cells:\n- titel: x\n",
    "cells:\n- enabled: yes please\n",
    "cells:\n- enabled: null\n",
    "cells:\n- colWidth: wide\n",
    "cells:\n- colWidth: true\n",
    "cells:\n- colWidth: 0\n",
    "cells:\n- colWidth: 13\n",
    "cells:\n- fontSize: 0\n",
    "cells:\n- type: 'md evil'\n",
    "cells:\n- type: étude\n",
    "cells:\n- code: 12\n",
    "cells:\n- id: [1]\n",
]


def test_schema_is_valid() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


def test_same_keys_as_the_parser() -> None:
    assert set(SCHEMA["properties"]) == notebook.NOTEBOOK_KEYS
    assert set(SCHEMA["properties"]["notebook"]["properties"]) == notebook.INFO_KEYS
    assert set(CELL["properties"]) == notebook.CELL_KEYS


def test_same_types_as_the_parser() -> None:
    known, pattern, _ = CELL["properties"]["type"]["anyOf"]
    assert known["enum"] == list(INTERPRETERS)
    assert pattern["pattern"] == notebook.CELL_TYPE_PATTERN


@pytest.mark.parametrize("source", VALID)
def test_valid(source: str) -> None:
    parse_notebook(source)
    VALIDATOR.validate(yaml.safe_load(source) or {})


@pytest.mark.parametrize("source", INVALID)
def test_invalid(source: str) -> None:
    with pytest.raises(InputError):
        parse_notebook(source)
    assert not VALIDATOR.is_valid(yaml.safe_load(source))


def test_dumped_notebooks_are_valid() -> None:
    text = dump_notebook(parse_notebook(VALID[-1]), "x.zpln", "now", "https://example.org/schema.json")
    assert text.startswith("# yaml-language-server: $schema=https://example.org/schema.json\n")
    VALIDATOR.validate(yaml.safe_load(text))
