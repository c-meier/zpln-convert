# Changelog

All notable changes to zpln-convert are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-15

First release.

### Added

- `zpln-convert to-yaml` and `to-zpln`: convert Zeppelin notebooks (`.zpln`) to and from
  a YAML format that keeps only the cells, their code and their settings. Markdown cells
  are rendered for Zeppelin; results, dates and editor settings are dropped.
- `zpln-convert to-md`: export a notebook (YAML or `.zpln`) to Markdown, with its results
  on request (`-r`).
- `to-zpln` keeps the file name, the name and the id of a notebook in step, as Zeppelin
  expects, and builds reproducibly: stable notebook and paragraph ids, and `--date`.
- Validation of the YAML: an unknown key or a value of the wrong type is an error naming
  the cell, e.g. `cell 3: unknown key 'titel'`.
- `notebook.schema.json`, the JSON Schema of the YAML format, for editors (errors,
  completion and documentation as you type). `to-yaml` writes the line that enables it.
- `zpln-merge`, a git merge driver that merges notebooks paragraph by paragraph. It only
  uses Python's standard library.

[Unreleased]: https://github.com/c-meier/zpln-convert/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/c-meier/zpln-convert/releases/tag/v0.1.0
