# zpln-convert

Convert [Apache Zeppelin](https://zeppelin.apache.org) notebooks (`.zpln`) to and from
YAML, export them to Markdown (`zpln-convert`), and merge them in git (`zpln-merge`).

A `.zpln` file is JSON with the code of each paragraph in a single escaped string, plus
results, dates and editor settings: it diffs badly and is hard to edit outside Zeppelin.
The YAML format keeps only what matters, so it can be the source of truth in git:

```yaml
notebook:
  name: spark_RDDs
  id: 2KGA3B52T
  defaultInterpreterGroup: spark
  version: 0.12.1
cells:
- type: md                     # md | spark | spark.sql | sh | pyspark | r | text | flink | ...
  enabled: true
  id: 20240513-092648_143829024
  code: |-
    #### Ex1 - Print the movies whose title contains "City"
- type: spark
  title: Optional title
  colWidth: 6.0                # only when not the default (12)
  id: 20240513-092648_1913578715
  code: |-
    rddMovies.filter(_.title contains "City")
```

- Line-based diffs, and `#` comments for notes (or
  [sct](https://github.com/c-meier/sct) markers holding a solution and a student version
  of a cell).
- Markdown cells are rendered when converting to `.zpln`, so they display in Zeppelin
  without being run.
- Results, dates and editor settings are dropped: the generated notebook is clean, ready
  to give to students.
- Unknown keys and values of the wrong type are errors that name the cell, so a typo
  (`titel:`) does not go unnoticed. A [JSON Schema](#editing-the-yaml) shows them in the
  editor, as you type.

## Install

Requires [uv](https://docs.astral.sh/uv/).

```sh
# the zpln-convert and zpln-merge commands, everywhere (add @vX.Y.Z for a given version)
uv tool install git+https://github.com/c-meier/zpln-convert
```

Without installing, e.g. in a build script (pin a version, or a commit so that uv uses its
cache instead of fetching the tag each time):

```sh
uvx --from git+https://github.com/c-meier/zpln-convert@v0.1.0 zpln-convert --help
uvx --from git+https://github.com/c-meier/zpln-convert@v0.1.0 zpln-merge --help
```

## Usage

```sh
zpln-convert to-yaml notebook.zpln              # -> notebook.yaml
zpln-convert to-zpln notebook.yaml              # -> <name>_<id>.zpln, beside it
zpln-convert to-md   notebook.yaml              # -> notebook.md (also from a .zpln)
zpln-convert to-md   notebook.zpln -r           # with the results of the paragraphs
zpln-merge BASE OURS THEIRS                     # see "Merging notebooks with git"
```

`zpln-convert COMMAND --help` lists the options, with examples. Every command reads stdin
when no file is given, and writes stdout with `-o -` (or when reading stdin), so it can be
combined with other tools, e.g. generating the student and the solution notebooks from
one source with sct:

```sh
sct -so notebook.yaml | zpln-convert to-zpln --name notebook > notebook.zpln
sct -co notebook.yaml | zpln-convert to-zpln --name notebook_solution > notebook_solution.zpln
```

Invalid input or options exit with status 2 and a message on stderr.

### Notebook name and id

Zeppelin loads the notebooks of its notebook directory from files named
`<name>_<id>.zpln`, and takes their name and id from the file name. So `to-zpln` keeps
the two in step:

- `-o <name>_<ID>.zpln`, where `ID` is 9 uppercase letters or digits (Zeppelin's form):
  the name and id come from the file name. `--name`, `--id` or a `notebook:` section
  giving another name or id is an error.
- Otherwise the name and id come from `--name` and `--id`, else from the `notebook:`
  section of the YAML. Without them, the name is the stem of the input file (`Untitled`
  from stdin), and the id is derived from the name: the first 9 hexadecimal digits of
  its SHA-256, in uppercase, so it is stable. Without `-o`, the output is
  `<name>_<id>.zpln` beside the input file.
- Any other `-o` file name is used as is, e.g. for a file to import in Zeppelin's UI.

So a YAML source can leave out its name and id, and give two notebooks (a solution and
a student version). A build script can compute the file name, the name and id then come
from it:

```sh
id=$(printf %s spark_RDDs | sha256sum | cut -c1-9 | tr a-f A-F)    # D0D559FFF
sct -so spark_RDDs.yaml | zpln-convert to-zpln -o notebooks/spark_RDDs_$id.zpln
```

### Paragraph dates

`to-zpln` sets the `dateCreated` and `dateUpdated` of every paragraph to the current
time. For reproducible builds (the same source always gives the same `.zpln`), set a
fixed date, as `YYYY-MM-DD`, `YYYY-MM-DD HH:MM[:SS]` or ISO 8601:

```sh
zpln-convert to-zpln notebook.yaml --date 2026-01-01
```

A cell without an `id` gets one derived from the notebook id and the position of the
cell, so it is stable too, as long as the cell does not move. Give an id to the cells
that may move (`to-yaml` keeps those of the notebook): git merges match paragraphs by id.

### Editing the YAML

[notebook.schema.json](src/zpln_convert/notebook.schema.json) is the JSON Schema of the
YAML format: in an editor using the
[YAML language server](https://github.com/redhat-developer/yaml-language-server) (e.g.
VS Code with the Red Hat YAML extension), it reports unknown keys and wrong values as you
type, completes the keys and cell types, and documents them on hover. `to-yaml` writes
the line that enables it at the top of the file; add it to a YAML written by hand:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/c-meier/zpln-convert/v0.1.0/src/zpln_convert/notebook.schema.json
```

`to-zpln` checks the same rules, so the schema is only a help: a file without that line
is checked when converted.

## Merging notebooks with git

Git merges a `.zpln` file line by line: when two people run the same paragraphs (e.g.
the imports at the top of a notebook), their results, dates and Spark job links differ,
and the merge fails, even if they wrote code in different paragraphs.

`zpln-merge` merges two versions of a notebook paragraph by paragraph:

- The code, title and settings of each paragraph are merged three-way, the settings
  one by one: changes to different settings (e.g. the hidden editor and the chart type)
  are all kept.
- Its results, status and dates come from the side whose code changed or, when both
  ran the same code, from the last run.
- Paragraphs added or deleted on one side are added or deleted (a paragraph deleted on
  one side but changed on the other is kept).
- A paragraph whose code changed differently on both sides gets both versions, with
  git's conflict markers, inside its code: the notebook stays valid, and the conflict
  can be resolved in Zeppelin. The command then exits with 1, so git reports a conflict.
- A title, a setting or a field of the notebook (e.g. its name) changed differently on
  both sides keeps our version, with a warning (conflict markers there would break the
  notebook). The settings that only affect the display (width, hidden editor, chart...)
  or that Zeppelin rewrites itself keep ours without a warning; any other field, even one
  unknown to `zpln-merge`, warns.
- A file that is not a valid notebook is left as is, with exit status 2: git reports a
  conflict, to resolve by hand.

To use it as git's merge driver for the `.zpln` files of a repository:

```sh
echo '*.zpln merge=zpln' >> .gitattributes    # versioned, for everyone
git config merge.zpln.name "Zeppelin notebooks"  # local config, in each clone
git config merge.zpln.driver "zpln-merge %O %A %B -L %X -L %Y -n %P"
```

Without the local config, git merges the files line by line as usual. The local config
can also be versioned in a file that each clone includes once (`git config include.path
../.gitconfig`), with `uvx --from git+https://github.com/c-meier/zpln-convert@<commit>
zpln-merge` as command, so that nothing needs to be installed but uv. `zpln-merge` only
uses Python's standard library: it does not load the converter's dependencies.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md): setup, everyday commands, architecture and
releases.

## License

[MIT](LICENSE)
