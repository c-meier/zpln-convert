"""The ``zpln-convert`` command: to-yaml, to-zpln and to-md.

With merge_cli, the only modules with side effects: it reads the files or
stdin, writes the files or stdout, and gives the core the current time.
``main`` returns the exit status: 0 on success, 2 for invalid input or options.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from zpln_convert.cli_io import describe, fail, read_text, write_text
from zpln_convert.conversion import note_to_notebook, notebook_to_note
from zpln_convert.errors import InputError
from zpln_convert.markdown_export import detect_format, note_to_markdown, notebook_to_markdown
from zpln_convert.naming import file_name, resolve_name_and_id
from zpln_convert.note import dump_note, format_date, parse_note
from zpln_convert.notebook import dump_notebook, parse_notebook

PROG = "zpln-convert"

# The schema of this version of the format, for the editors (see notebook)
SCHEMA_URL = (
    "https://raw.githubusercontent.com/c-meier/zpln-convert/"
    f"v{version('zpln-convert')}/src/zpln_convert/notebook.schema.json"
)

_STDIO = "-"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command with the given arguments (default: the program's)."""
    args = _parser().parse_args(argv)
    try:
        status: int = args.run(args)
    except InputError as error:
        return fail(PROG, str(error))
    except OSError as error:
        return fail(PROG, describe(error))
    return status


def _to_yaml(args: argparse.Namespace) -> int:
    source = _path(args.input)
    notebook = note_to_notebook(parse_note(read_text(source)))
    output = _output(args.output, source, ".yaml")
    date = datetime.now().strftime("%Y-%m-%d %H:%M")
    write_text(output, dump_notebook(notebook, source.name if source else "stdin", date, SCHEMA_URL))
    _done(output, f"{len(notebook.cells)} cells")
    return 0


def _to_zpln(args: argparse.Namespace) -> int:
    source = _path(args.input)
    notebook = parse_notebook(read_text(source))
    output = _path(args.output) if args.output is not None else None
    name, note_id = resolve_name_and_id(
        name=args.name or notebook.info.name,
        note_id=args.note_id or notebook.info.id,
        output_file_name=output.name if output else None,
        default_name=source.stem if source else "Untitled",
    )
    if args.output is None and source is not None:
        output = source.parent / file_name(name, note_id)
    note = notebook_to_note(
        notebook,
        name=name,
        note_id=note_id,
        date=args.date or format_date(datetime.now()),
    )
    write_text(output, dump_note(note))
    _done(output, f"{len(notebook.cells)} paragraphs")
    return 0


def _to_md(args: argparse.Namespace) -> int:
    source = _path(args.input)
    text = read_text(source)
    if (args.fmt or detect_format(source.suffix if source else None, text)) == "zpln":
        markdown = note_to_markdown(parse_note(text), with_results=args.with_results)
    else:
        markdown = notebook_to_markdown(parse_notebook(text))
    output = _output(args.output, source, ".md")
    write_text(output, markdown)
    _done(output, "Markdown")
    return 0


# ---------------------------------------------------------------------------
# Input and output
# ---------------------------------------------------------------------------


def _path(argument: str) -> Path | None:
    """Return the path of a file argument, None for - (stdin or stdout)."""
    return None if argument == _STDIO else Path(argument)


def _output(argument: str | None, source: Path | None, suffix: str) -> Path | None:
    """Return the output file: -o if given, else the input file with suffix, else stdout."""
    if argument is not None:
        return _path(argument)
    return source.with_suffix(suffix) if source else None


def _done(path: Path | None, what: str) -> None:
    # Only for a file: on stdout, the output speaks for itself
    if path is not None:
        print(f"✓ Wrote {path} ({what})", file=sys.stderr)


# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------


def _date(value: str) -> str:
    try:
        return format_date(datetime.fromisoformat(value))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}: expected YYYY-MM-DD, YYYY-MM-DD HH:MM[:SS] or ISO 8601"
        ) from None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Convert Apache Zeppelin notebooks (.zpln) to and from YAML, and export "
        "them to Markdown. To merge them in git, see zpln-merge. "
        "See https://github.com/c-meier/zpln-convert",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('zpln-convert')}")
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")

    def command(name: str, summary: str, description: str, examples: str) -> argparse.ArgumentParser:
        return commands.add_parser(
            name,
            help=summary,
            description=description,
            epilog="examples:\n" + examples,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

    to_yaml = command(
        "to-yaml",
        ".zpln -> .yaml",
        "Keep the code and layout of a notebook's paragraphs as YAML, to edit and version it.",
        "  zpln-convert to-yaml notebook.zpln            # -> notebook.yaml\n"
        "  zpln-convert to-yaml notebook.zpln -o -       # to stdout",
    )
    _input_argument(to_yaml, ".zpln")
    to_yaml.add_argument(
        "-o", "--output", metavar="FILE", help="output file, - for stdout (default: INPUT.yaml, or stdout)"
    )
    to_yaml.set_defaults(run=_to_yaml)

    to_zpln = command(
        "to-zpln",
        ".yaml -> .zpln",
        "Build a notebook Zeppelin can load: no results, Markdown paragraphs rendered.\n\n"
        "Zeppelin loads <name>_<id>.zpln files, and takes the name and id from the file name.\n"
        "With -o NAME_ID.zpln (ID: 9 uppercase letters or digits), they come from there.\n"
        "Otherwise: --name and --id, else the notebook: section of the YAML, else the input\n"
        "file name and an id derived from the name.",
        "  zpln-convert to-zpln intro.yaml                    # -> intro_<id>.zpln, beside it\n"
        "  zpln-convert to-zpln intro.yaml -o notebooks/intro_2ABCDEFGH.zpln\n"
        "  sct -so intro.yaml | zpln-convert to-zpln --name intro --date 2026-01-01 > intro.zpln",
    )
    _input_argument(to_zpln, ".yaml")
    to_zpln.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="output file, - for stdout (default: <name>_<id>.zpln beside INPUT, or stdout)",
    )
    to_zpln.add_argument(
        "--date",
        type=_date,
        help="creation and update date of the paragraphs, for reproducible builds "
        "(YYYY-MM-DD[ HH:MM[:SS]]; default: now)",
    )
    to_zpln.add_argument("--name", help="notebook name")
    to_zpln.add_argument("--id", dest="note_id", metavar="ID", help="notebook id")
    to_zpln.set_defaults(run=_to_zpln)

    to_md = command(
        "to-md",
        ".zpln or .yaml -> .md",
        "Write a notebook as Markdown, for display. Disabled paragraphs are left out.",
        "  zpln-convert to-md notebook.yaml               # -> notebook.md\n"
        "  zpln-convert to-md notebook.zpln -r -o -       # with the results, to stdout",
    )
    _input_argument(to_md, ".zpln or .yaml")
    to_md.add_argument(
        "-o", "--output", metavar="FILE", help="output file, - for stdout (default: INPUT.md, or stdout)"
    )
    to_md.add_argument(
        "-r", "--with-results", action="store_true", help="include the results of the paragraphs (.zpln only)"
    )
    to_md.add_argument(
        "--from",
        dest="fmt",
        choices=["zpln", "yaml"],
        help="input format (default: from the file extension, or the content of stdin)",
    )
    to_md.set_defaults(run=_to_md)

    return parser


def _input_argument(parser: argparse.ArgumentParser, kind: str) -> None:
    parser.add_argument(
        "input", nargs="?", default=_STDIO, metavar="INPUT", help=f"{kind} file, - for stdin (default: -)"
    )
