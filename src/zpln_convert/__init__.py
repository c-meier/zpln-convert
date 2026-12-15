"""Convert Apache Zeppelin notebooks to and from YAML, and merge them in git.

The modules, from the formats to the command line:

- ``interpreters``: the interpreters a cell can use, and the ``%name`` line
  that selects one in a paragraph.
- ``notebook``: the YAML notebook (``Notebook``, ``Cell``), parsed and dumped;
  ``notebook.schema.json`` is its JSON Schema, for editors.
- ``note``: the .zpln note, Zeppelin's JSON, read and written.
- ``conversion``: a note to a ``Notebook`` and back.
- ``naming``: notebook and paragraph ids, and Zeppelin's file names.
- ``markdown_export``: Markdown for display.
- ``merge``: three-way merge of notes, for git. It only uses ``note``.
- ``cli``: the ``zpln-convert`` command (to-yaml, to-zpln, to-md).
- ``merge_cli``: the ``zpln-merge`` command, a git merge driver.
- ``cli_io``: files, stdio and error messages, for the two commands.

All but the last three are pure: they take and return values, and raise
``errors.InputError`` for invalid input.
"""
