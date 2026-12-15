"""Conversion between a .zpln note and a YAML Notebook.

- ``note_to_notebook`` keeps what the YAML holds: the code and layout of the
  paragraphs, and the ``notebook:`` section.
- ``notebook_to_note`` builds a clean note, ready to give to students: no
  results, except the HTML of the Markdown paragraphs, rendered here so that
  they display without being run.
"""

import markdown

from zpln_convert.interpreters import interpreter, paragraph_text, read_paragraph_text
from zpln_convert.naming import paragraph_id
from zpln_convert.note import Note, Paragraph
from zpln_convert.notebook import (
    DEFAULT_COL_WIDTH,
    DEFAULT_FONT_SIZE,
    Cell,
    Notebook,
    NotebookInfo,
)

_MARKDOWN_EXTENSIONS = ["smarty", "tables", "fenced_code"]


def note_to_notebook(note: Note) -> Notebook:
    """Keep the code and layout of a note's paragraphs, and its notebook fields."""
    info = NotebookInfo(
        name=note.get("name") or None,
        id=note.get("id") or None,
        default_interpreter_group=note.get("defaultInterpreterGroup", "spark"),
        version=note.get("version", ""),
        config=note.get("config") or {},
    )
    return Notebook(info=info, cells=tuple(_paragraph_to_cell(p) for p in note.get("paragraphs", [])))


def _paragraph_to_cell(paragraph: Paragraph) -> Cell:
    config = paragraph.get("config") or {}
    cell_type, code = read_paragraph_text(paragraph.get("text") or "", config.get("editorMode", ""))
    return Cell(
        type=cell_type,
        code=code,
        title=paragraph.get("title") or "",
        enabled=config.get("enabled", True),
        col_width=float(config.get("colWidth", DEFAULT_COL_WIDTH)),
        font_size=float(config.get("fontSize", DEFAULT_FONT_SIZE)),
        id=paragraph.get("id") or None,
    )


def notebook_to_note(
    notebook: Notebook,
    *,
    name: str,
    note_id: str,
    date: str,
) -> Note:
    """Build the note of a notebook, ready to be loaded by Zeppelin.

    ``date`` is the creation and update date of every paragraph (see
    note.format_date). The cells without an id get one derived from the
    notebook id and their position (see naming.paragraph_id).
    """
    info = notebook.info
    return {
        "paragraphs": [
            _cell_to_paragraph(cell, date, cell.id or paragraph_id(note_id, position))
            for position, cell in enumerate(notebook.cells, 1)
        ],
        "name": name,
        "id": note_id,
        "defaultInterpreterGroup": info.default_interpreter_group,
        "version": info.version,
        "noteParams": {},
        "noteForms": {},
        "angularObjects": {},
        "config": dict(info.config),
        "info": {},
    }


def _cell_to_paragraph(cell: Cell, date: str, paragraph_id: str) -> Paragraph:
    settings = interpreter(cell.type)
    is_markdown = cell.type == "md"
    paragraph: Paragraph = {
        "title": cell.title,
        "text": paragraph_text(cell.type, cell.code),
        "user": "anonymous",
        "dateUpdated": date,
        "progress": 0,
        "config": {
            "colWidth": cell.col_width,
            "fontSize": cell.font_size,
            "enabled": cell.enabled,
            "results": {},
            "editorSetting": {
                "language": settings.language,
                "editOnDblClick": is_markdown,
                "completionKey": "TAB",
                "completionSupport": settings.completion,
            },
            "editorMode": settings.editor_mode,
            # Markdown paragraphs show their rendering, not their source
            "editorHide": is_markdown,
            "title": bool(cell.title),
        },
        "settings": {"params": {}, "forms": {}},
        "apps": [],
        "runtimeInfos": {},
        "progressUpdateIntervalMs": 500,
        "jobName": paragraph_id,
        "id": paragraph_id,
        "dateCreated": date,
        "status": "FINISHED" if is_markdown else "READY",
    }
    if is_markdown and cell.code:
        paragraph["results"] = {
            "code": "SUCCESS",
            "msg": [{"type": "HTML", "data": render_markdown(cell.code)}],
        }
    return paragraph


def render_markdown(text: str) -> str:
    """Render Markdown to HTML, as Zeppelin's Markdown interpreter does."""
    html = markdown.markdown(text, extensions=_MARKDOWN_EXTENSIONS)
    return f'<div class="markdown-body">\n{html}\n\n</div>'
