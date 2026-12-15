# AGENTS.md

zpln-convert converts Apache Zeppelin notebooks (`.zpln`) to and from YAML and exports
them to Markdown (`zpln-convert`), and merges them in git (`zpln-merge`). Usage: see
[README.md](README.md); setup, architecture and releases: [CONTRIBUTING.md](CONTRIBUTING.md).

## Commands

```sh
uv run pre-commit install            # setup: environment and git hooks
uv run pytest                        # tests
uv run pre-commit run --all-files    # ruff format, ruff check, ty check
uv run zpln-convert ...              # the commands
uv run zpln-merge ...
```

Run the tests and the hooks before considering a change done.

## Architecture in brief

`src/zpln_convert/`: a pure core (`notebook`, `note`, `conversion`, `interpreters`,
`naming`, `markdown_export`, `merge`) and the commands (`cli` for zpln-convert,
`merge_cli` for zpln-merge, `cli_io`), the only modules doing I/O or reading the clock.
Core functions take and return values, and raise `errors.InputError` with a message for
the user. `zpln-merge` must keep to the standard library: `merge_cli` imports no module
that loads PyYAML or Markdown (tested).

## Conventions

- Keep side effects in the command modules; pass the time to the core as a value.
- Keep `notebook.schema.json` in step with `notebook.py` (`tests/test_schema.py` checks
  the keys, the types and a list of valid and invalid notebooks: extend it).
- Full type hints, required by ruff (ANN); `ty check` must pass, tests included.
  `Note`/`Paragraph` stay plain JSON dicts: the merge must keep the fields it does not know.
- A docstring for each module and public function; comments say why, not what.
- A test for each behaviour change, in the test file of the module (`tests/test_<module>.py`).
- Plain code over clever code; no new dependency without a clear need.
- Record user-visible changes in [CHANGELOG.md](CHANGELOG.md) under *Unreleased*.

## Do not

- Change the `.zpln` output (field order, defaults, formatting) without a reason: users
  regenerate notebooks and check them into git, so any change shows as a diff in every
  notebook. The same holds for the YAML output.
- Change the CLI (commands, options, exit statuses) without a major version: build
  scripts and git merge drivers call it.
- Edit `uv.lock` by hand (use `uv lock`), or the release tags.
