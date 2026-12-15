"""Notebook and paragraph ids, and the ``<name>_<id>.zpln`` files Zeppelin loads.

Zeppelin loads the notes of its notebook directory from files named
``<name>_<id>.zpln``, and takes their name and id from the file name, whatever
the JSON says. ``resolve_name_and_id`` keeps the two in step.

The ids derived here (``notebook_id``, ``paragraph_id``) are stable: the same
source always gives the same .zpln.
"""

import hashlib
import re

from zpln_convert.errors import InputError

_FILE_NAME = re.compile(r"(?P<name>.+)_(?P<id>[A-Z0-9]{9})\.zpln")


def notebook_id(name: str) -> str:
    """Return a stable id derived from a notebook name.

    The first 9 hexadecimal digits of its SHA-256, in uppercase: the length and
    alphabet of Zeppelin's ids, and easy to compute in a build script::

        printf %s NAME | sha256sum | cut -c1-9 | tr a-f A-F
    """
    return hashlib.sha256(name.encode()).hexdigest()[:9].upper()


def paragraph_id(note_id: str, position: int) -> str:
    """Return a stable id for the paragraph at a position (from 1) of a notebook.

    For the cells without an id: ``paragraph_`` and 16 hexadecimal digits of
    the SHA-256 of ``<note id>/<position>``. It changes if the cell moves, so
    a cell that must keep its id (e.g. for git merges across versions of the
    notebook) needs an explicit one.
    """
    digest = hashlib.sha256(f"{note_id}/{position}".encode()).hexdigest()
    return f"paragraph_{digest[:16]}"


def parse_file_name(file_name: str) -> tuple[str, str] | None:
    """Return the (name, id) of a ``<name>_<id>.zpln`` file name, else None.

    The id must have Zeppelin's form, 9 uppercase letters or digits, so that
    ``spark_RDDs.zpln`` is not read as name spark and id RDDs.
    """
    match = _FILE_NAME.fullmatch(file_name)
    return (match["name"], match["id"]) if match else None


def file_name(name: str, note_id: str) -> str:
    """Return the file name Zeppelin loads a notebook from.

    Raise InputError if the name or id would make it a path, rather than
    writing outside the output directory.
    """
    for what, value in (("name", name), ("id", note_id)):
        if any(character in value for character in "/\\\0") or value in (".", ".."):
            raise InputError(f"notebook {what} {value!r} cannot be part of a file name")
    return f"{name}_{note_id}.zpln"


def resolve_name_and_id(
    *,
    name: str | None,
    note_id: str | None,
    output_file_name: str | None,
    default_name: str,
) -> tuple[str, str]:
    """Return the name and id of the notebook to write.

    - ``name`` and ``note_id``: given by the user or the YAML, if any.
    - ``output_file_name``: the file written, if any. When it has Zeppelin's
      ``<name>_<id>.zpln`` form, the name and id come from it, as Zeppelin
      takes them from there: another given name or id is an error.
    - ``default_name``: the name when none is given, e.g. the stem of the input
      file. The default id is derived from the name (see notebook_id), so it
      is stable.
    """
    from_file = parse_file_name(output_file_name) if output_file_name else None
    if from_file:
        for what, given, expected in (("name", name, from_file[0]), ("id", note_id, from_file[1])):
            if given and given != expected:
                raise InputError(
                    f"notebook {what} {given!r} does not match the output file "
                    f"{output_file_name} (Zeppelin would load it with {what} {expected!r})"
                )
        return from_file
    name = name or default_name
    return name, note_id or notebook_id(name)
