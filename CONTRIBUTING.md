# Contributing to zpln-convert

How to work on the code. For what the commands do, see the [README](README.md); for
coding agents, [AGENTS.md](AGENTS.md) sums this file up.

## Prerequisites

[uv](https://docs.astral.sh/uv/) and git. uv installs the Python version of
[.python-version](.python-version) and the pinned tools ([uv.lock](uv.lock)) by itself.

## Setup

```sh
uv run pre-commit install    # creates .venv with everything, and installs the git hooks
```

The hooks format, lint and type-check the changed files before each commit.

## Everyday commands

```sh
uv run pytest                          # the tests
uv run pre-commit run --all-files      # formatting (ruff), lint (ruff), types (ty)
uv run zpln-convert ...                # the commands, from the checkout
uv run zpln-merge ...
uv lock --upgrade                      # update the development tools (uv.lock)
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the hooks and the tests
on every push and pull request, the tests on the oldest supported Python (3.11) and on
the one of `.python-version`. Dependabot proposes the updates of the dependencies and
of the actions every month.

The runtime dependencies (PyYAML, Markdown) are pinned to exact versions in
[pyproject.toml](pyproject.toml): `uvx` and `uv tool install` ignore `uv.lock`, so that
is what pins them for the users.

## Architecture

The package ([src/zpln_convert](src/zpln_convert)) is a pure core and two commands.
The core modules take and return values, and raise `InputError` for invalid input; only
the command modules (`cli`, `merge_cli`, `cli_io`) read and write files and stdio, and
read the clock. The two commands share no code but `note` and `cli_io`.

Who uses whom (all use `errors`):

```
cli              -> notebook, note, conversion, naming, markdown_export, cli_io    (zpln-convert)
merge_cli        -> merge, note, cli_io                                            (zpln-merge)
conversion       -> notebook, note, interpreters, naming
markdown_export  -> notebook, note, interpreters
notebook         -> interpreters
merge            -> note
```

So `to-zpln` is `parse_notebook` → `naming.resolve_name_and_id` →
`notebook_to_note` → `dump_note`, `to-yaml` is `parse_note` → `note_to_notebook` →
`dump_notebook`, and `zpln-merge` is `parse_note` (×3) → `merge_notes` → `dump_note`
and `report`.

| Module | Role |
| --- | --- |
| `notebook` | The YAML notebook: `Notebook`, `NotebookInfo` and `Cell`, `parse_notebook` (validation) and `dump_notebook`. `notebook.schema.json` is its JSON Schema, kept in step by `tests/test_schema.py`. |
| `note` | The `.zpln` note, kept as Zeppelin's JSON object (`Note`): `parse_note`, `dump_note`, `format_date`. Standard library only. |
| `conversion` | A note to a `Notebook` (`note_to_notebook`) and back (`notebook_to_note`, which renders the Markdown cells). |
| `interpreters` | The interpreters a cell can use, and the `%name` line that selects one in a paragraph. |
| `naming` | Notebook and paragraph ids, and the `<name>_<id>.zpln` file names Zeppelin loads. |
| `markdown_export` | Markdown for display, from a note (with its results) or a notebook. |
| `merge` | The three-way merge of notes, and the report of what to check. Only uses `note`. |
| `cli` | The `zpln-convert` command: argument parsing, I/O, messages, exit status. |
| `merge_cli` | The `zpln-merge` command, run by git. |
| `cli_io` | Files and stdio, and error messages, for the two commands. |

Each module's docstring describes its public interface. The tests
([tests](tests)) follow the modules, one file each; `test_cli.py` and
`test_merge_cli.py` cover the commands end to end.

## Releasing

1. In [CHANGELOG.md](CHANGELOG.md), move the entries of *Unreleased* to a new version,
   numbered with [semantic versioning](https://semver.org/) (a removed option or a
   changed output is a major version).
2. Set the same `version` in [pyproject.toml](pyproject.toml), then `uv lock`.
3. Commit (`Release vX.Y.Z`), tag and push, to GitHub and to the mirror:

   ```sh
   git tag -a vX.Y.Z -m "zpln-convert X.Y.Z"
   git push github master vX.Y.Z && git push origin master vX.Y.Z
   ```

4. Update the users that pin a commit (e.g. the MAC Spark lab: its `Makefile` and
   `.gitconfig`), and the version in the schema URL of their YAML files, if the schema
   changed.

## Proposing a change

Open an issue or a pull request on [GitHub](https://github.com/c-meier/zpln-convert).
Before, run the tests and the hooks (CI runs them too), and record any user-visible
change in [CHANGELOG.md](CHANGELOG.md) under *Unreleased*.
