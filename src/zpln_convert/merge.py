"""Three-way merge of .zpln notes, paragraph by paragraph: a git merge driver.

Git merges a .zpln file line by line: when two people run the same paragraphs
(e.g. the imports), their results and dates differ and the merge fails, even
if they wrote code in different paragraphs. ``merge_notes`` merges by
paragraph id instead:

- The code of a paragraph is merged three-way; changed differently on both
  sides, it gets both versions between git's conflict markers, inside the code:
  the note stays valid, and the conflict can be fixed in Zeppelin.
- Its title and settings are merged three-way too, the settings key by key.
  Changed differently on both sides, ours is kept, with a warning unless the
  key only affects the display or is rewritten by Zeppelin (``QUIET_*``):
  conflict markers there would break the note.
- Its results, status and dates (the run) come from the side whose code
  changed, else from the last run: running the same code on both sides is
  no conflict.
- A paragraph added on one side is added; deleted on one side, it is deleted,
  unless the other side changed it.
- The other fields of the note are merged like the settings.

``report`` gives the messages telling the user what to check.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from zpln_convert.errors import InputError
from zpln_convert.note import Note, Paragraph

# The fields of a paragraph written by the user; the others record its last run
SOURCE_FIELDS = ("text", "title", "config", "settings")

# Fields changed on both sides keep our value with a warning, except these (and
# what they contain), which only affect the display or are rewritten by Zeppelin.
# Any other field, known or not, warns.
QUIET_PARAGRAPH_FIELDS = (
    "config.colWidth",
    "config.fontSize",
    "config.lineNumbers",
    "config.editorHide",
    "config.tableHide",
    "config.title",  # whether the title is shown
    "config.results",  # how each result is shown (table, chart...)
    "config.editorSetting",  # set from the interpreter
    "config.editorMode",
    "settings.forms",  # the dynamic forms, parsed from the code at each run
)
QUIET_NOTE_FIELDS = (
    "version",  # of the Zeppelin that saved it
    "info",  # runtime state
    "angularObjects",
    "config.looknfeel",  # display
)


@dataclass(frozen=True)
class Labels:
    """The names of the two sides, for the conflict markers and the messages."""

    ours: str = "ours"
    theirs: str = "theirs"


@dataclass(frozen=True)
class MergeResult:
    """A merged note, and what the user should check in it."""

    note: Note
    conflicts: tuple[str, ...]
    """The ids of the paragraphs whose code has conflict markers."""
    paragraph_warnings: Mapping[str, tuple[str, ...]]
    """By paragraph id: the fields changed on both sides, where ours was kept."""
    note_warnings: tuple[str, ...]
    """The fields of the note changed on both sides, where ours was kept."""


def merge_notes(base: Note, ours: Note, theirs: Note, labels: Labels = Labels()) -> MergeResult:
    """Merge two versions of a note, given their common ancestor (see the module).

    ``base`` is ``{}`` when the note was added on both sides. Raise InputError
    if a paragraph has no id, or two have the same.
    """
    base_paragraphs, our_paragraphs, their_paragraphs = (
        _paragraphs_by_id(note) for note in (base, ours, theirs)
    )
    merged: dict[str, Paragraph] = {}
    conflicts: list[str] = []
    warnings: dict[str, tuple[str, ...]] = {}
    for pid in [*our_paragraphs, *(p for p in their_paragraphs if p not in our_paragraphs)]:
        our, their, base_paragraph = (
            our_paragraphs.get(pid),
            their_paragraphs.get(pid),
            base_paragraphs.get(pid),
        )
        if our is not None and their is not None:
            if base_paragraph is not None:
                fields: list[str] = []
                merged[pid], conflict = _merge_paragraph(base_paragraph, our, their, labels, fields)
                if conflict:
                    conflicts.append(pid)
            else:  # added on both sides with the same id
                merged[pid] = our
                fields = [] if _same_source(our, their) else ["paragraph added on both sides"]
            loud = tuple(f for f in fields if not _is_quiet(f, QUIET_PARAGRAPH_FIELDS))
            if loud:
                warnings[pid] = loud
        else:
            kept = our if our is not None else their
            assert kept is not None  # pid comes from one of the two sides
            # Added on one side, or deleted on one side but changed on the other
            if base_paragraph is None or not _same_source(kept, base_paragraph):
                merged[pid] = kept

    paragraphs = [merged[pid] for pid in _order(ours, theirs, merged)]
    note_fields: list[str] = []
    note: Note = {}
    for key in _keys(ours, theirs):
        if key == "paragraphs":  # at its place in our note (first, in Zeppelin's notes)
            note[key] = paragraphs
        else:
            value = _merge_value(base.get(key), ours.get(key), theirs.get(key), key, note_fields)
            if value is not None:  # None: deleted
                note[key] = value
    note.setdefault("paragraphs", paragraphs)
    return MergeResult(
        note=note,
        conflicts=tuple(conflicts),
        paragraph_warnings=warnings,
        note_warnings=tuple(f for f in note_fields if not _is_quiet(f, QUIET_NOTE_FIELDS)),
    )


def report(result: MergeResult, file_name: str, labels: Labels = Labels()) -> list[str]:
    """Return the messages telling the user what to check in a merged note.

    Each message is a line about ``file_name``, followed by the fields or
    paragraphs concerned, one per line.
    """
    paragraphs = result.note["paragraphs"]
    messages = []
    if result.note_warnings or result.paragraph_warnings:
        items = [f"notebook: {', '.join(result.note_warnings)}"] if result.note_warnings else []
        items += [
            f"{_label(p)}: {', '.join(result.paragraph_warnings[p['id']])}"
            for p in paragraphs
            if p["id"] in result.paragraph_warnings
        ]
        messages.append(
            _message(f"{file_name}: changed on both sides, the version of {labels.ours} is kept:", items)
        )
    if result.conflicts:
        messages.append(
            _message(
                f"{file_name}: conflict in the code of {len(result.conflicts)} paragraph(s), "
                "marked with <<<<<<< ======= >>>>>>> in the notebook:",
                [_label(p) for p in paragraphs if p["id"] in result.conflicts],
            )
        )
    return messages


def _message(header: str, items: Iterable[str]) -> str:
    return "\n".join([header, *(f"  - {item}" for item in items)])


def _paragraphs_by_id(note: Note) -> dict[str, Paragraph]:
    paragraphs: dict[str, Paragraph] = {}
    for number, paragraph in enumerate(note.get("paragraphs", []), 1):
        pid = paragraph.get("id")
        if not isinstance(pid, str) or not pid:
            raise InputError(f"paragraph {number} has no id")
        if pid in paragraphs:
            raise InputError(f"two paragraphs have the id {pid!r}")
        paragraphs[pid] = paragraph
    return paragraphs


def _is_quiet(path: str, quiet_fields: Iterable[str]) -> bool:
    """Tell whether a field path is one of quiet_fields, or inside one."""
    return any(path == quiet or path.startswith(quiet + ".") for quiet in quiet_fields)


def _same_source(paragraph: Paragraph, other: Paragraph) -> bool:
    return all(paragraph.get(f) == other.get(f) for f in SOURCE_FIELDS)


def _merge_paragraph(
    base: Paragraph, ours: Paragraph, theirs: Paragraph, labels: Labels, warnings: list[str]
) -> tuple[Paragraph, bool]:
    """Merge a paragraph present on all sides: (merged paragraph, conflict in its code)."""
    ours_changed = not _same_source(ours, base)
    theirs_changed = not _same_source(theirs, base)
    if ours_changed != theirs_changed:
        run = ours if ours_changed else theirs
    else:
        run = ours if _last_run(ours) >= _last_run(theirs) else theirs
    merged = dict(run)
    text, conflict = _merge3(base.get("text"), ours.get("text"), theirs.get("text"))
    if conflict:
        text = _conflict_text(ours.get("text") or "", theirs.get("text") or "", labels)
    sources: dict[str, object] = {"text": text}
    for name in SOURCE_FIELDS[1:]:
        sources[name] = _merge_value(base.get(name), ours.get(name), theirs.get(name), name, warnings)
    for name, value in sources.items():
        if value is None:
            merged.pop(name, None)
        else:
            merged[name] = value
    return merged, conflict


def _last_run(paragraph: Paragraph) -> str:
    # Zeppelin's dates (2026-01-01 10:00:00.000) sort as strings
    return str(paragraph.get("dateFinished") or paragraph.get("dateUpdated") or "")


def _merge3(base: object, ours: object, theirs: object) -> tuple[object, bool]:
    """Three-way merge of a value: (merged value, conflict). On a conflict, ours."""
    if ours == theirs or theirs == base:
        return ours, False
    if ours == base:
        return theirs, False
    return ours, True


def _merge_value(base: object, ours: object, theirs: object, path: str, warnings: list[str]) -> object:
    """Merge a value three-way, key by key if it is a mapping.

    Changes to different keys are all kept. A key changed differently on both
    sides keeps ours, and its path (e.g. ``config.colWidth``) is added to
    warnings.
    """
    if isinstance(ours, dict) and isinstance(theirs, dict) and isinstance(base, dict | None):
        return _merge_mapping(base or {}, ours, theirs, path, warnings)
    value, conflict = _merge3(base, ours, theirs)
    if conflict:
        warnings.append(path)
    return value


def _merge_mapping(
    base: Mapping[str, Any],
    ours: Mapping[str, Any],
    theirs: Mapping[str, Any],
    path: str,
    warnings: list[str],
) -> dict[str, Any]:
    merged = {}
    for key in _keys(ours, theirs):
        value = _merge_value(base.get(key), ours.get(key), theirs.get(key), f"{path}.{key}", warnings)
        if value is not None:  # None: deleted
            merged[key] = value
    return merged


def _keys(ours: Mapping[str, Any], theirs: Mapping[str, Any]) -> list[str]:
    """Our keys, then the keys only they have, in their order."""
    return [*ours, *(key for key in theirs if key not in ours)]


def _order(ours: Note, theirs: Note, merged: Mapping[str, Paragraph]) -> list[str]:
    """Our order, with their new paragraphs after the paragraph they follow."""
    order = [p["id"] for p in ours.get("paragraphs", []) if p["id"] in merged]
    previous = None
    for paragraph in theirs.get("paragraphs", []):
        pid = paragraph["id"]
        if pid in merged and pid not in order:
            order.insert(order.index(previous) + 1 if previous in order else 0, pid)
        if pid in order:
            previous = pid
    return order


def _conflict_text(ours: str, theirs: str, labels: Labels) -> str:
    """Return both versions of a paragraph's code, between git's conflict markers.

    A common interpreter line (%spark...) stays first, so that the paragraph
    keeps its interpreter and Zeppelin highlights the code.
    """
    head = ""
    our_first, _, our_rest = ours.partition("\n")
    their_first, _, their_rest = theirs.partition("\n")
    if our_first == their_first and our_first.startswith("%"):
        head, ours, theirs = our_first + "\n", our_rest, their_rest
    return f"{head}<<<<<<< {labels.ours}\n{ours}\n=======\n{theirs}\n>>>>>>> {labels.theirs}"


def _label(paragraph: Paragraph) -> str:
    """Return the title of a paragraph, else its first line of code, else its id."""
    lines: Iterable[str] = (paragraph.get("text") or "").splitlines()
    first = next((line for line in lines if line.strip() and not line.startswith(("%", "<<<<<<<"))), "")
    return str(paragraph.get("title") or first[:60] or paragraph["id"])
