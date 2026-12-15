"""The .zpln note: Zeppelin's JSON file of a notebook.

A note is kept as the JSON object Zeppelin wrote (``Note``), not as a model of
its own: Zeppelin's fields are many, change with its versions, and the merge
must keep those it does not know.

- ``parse_note`` validates the JSON text of a note, ``dump_note`` writes one.
- ``format_date`` writes a date as Zeppelin does in its paragraphs.

This module only needs the standard library.
"""

import json
from datetime import datetime
from typing import Any

from zpln_convert.errors import InputError

Note = dict[str, Any]
"""A note, as decoded from its JSON."""

Paragraph = dict[str, Any]
"""A paragraph of a note."""

_DATE_FORMAT = "%Y-%m-%d %H:%M:%S.000"


def format_date(moment: datetime) -> str:
    """Return a date in the format of Zeppelin's paragraph dates."""
    return moment.strftime(_DATE_FORMAT)


def parse_note(text: str) -> Note:
    """Validate the JSON text of a note.

    Raise InputError if it is not a JSON object whose ``paragraphs`` (if any)
    are objects with a string ``text`` and ``id`` (if any).
    """
    try:
        note = json.loads(text)
    except json.JSONDecodeError as error:
        raise InputError(f"not a Zeppelin notebook: invalid JSON ({error})") from error
    if not isinstance(note, dict):
        raise InputError("not a Zeppelin notebook: the JSON is not an object")
    paragraphs = note.get("paragraphs", [])
    if not isinstance(paragraphs, list) or not all(isinstance(p, dict) for p in paragraphs):
        raise InputError("not a Zeppelin notebook: 'paragraphs' is not a list of objects")
    for number, paragraph in enumerate(paragraphs, 1):
        for key in ("text", "id"):
            if not isinstance(paragraph.get(key, ""), str | None):
                raise InputError(f"paragraph {number}: {key!r} is not a string")
    return note


def dump_note(note: Note) -> str:
    """Write a note as Zeppelin does: indented JSON, non-ASCII characters as is."""
    return json.dumps(note, indent=2, ensure_ascii=False) + "\n"
