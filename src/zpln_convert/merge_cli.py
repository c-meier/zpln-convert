"""The ``zpln-merge`` command: a git merge driver for .zpln files.

Reads the three versions git gives, writes the merged note over ours, and
reports what to check on stderr (see the merge module). ``main`` returns the
exit status git expects: 0 merged, 1 conflicts left in the code of some
paragraphs, 2 invalid input (the file is left as is, for git to report a
conflict).
"""

import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

from zpln_convert.cli_io import describe, fail, read_text, write_text
from zpln_convert.errors import InputError
from zpln_convert.merge import Labels, merge_notes, report
from zpln_convert.note import dump_note, parse_note

PROG = "zpln-merge"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command with the given arguments (default: the program's)."""
    args = _parser().parse_args(argv)
    if len(args.label) > 2:
        return fail(PROG, "at most two -L labels: ours, then theirs")
    labels = Labels(*args.label)
    name = args.name or str(args.ours)
    try:
        # Empty when the file does not exist on that side (e.g. no common ancestor)
        base, ours, theirs = (parse_note(read_text(p) or "{}") for p in (args.base, args.ours, args.theirs))
        result = merge_notes(base, ours, theirs, labels)
        write_text(args.ours, dump_note(result.note))
    except InputError as error:
        return fail(PROG, f"{name}: {error}; the file is left as is, merge it by hand")
    except OSError as error:
        return fail(PROG, describe(error))
    for message in report(result, name, labels):
        print(f"{PROG}: {message}", file=sys.stderr)
    return 1 if result.conflicts else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Merge two versions of an Apache Zeppelin notebook (.zpln) paragraph by "
        "paragraph, as a git merge driver. The code is merged, the results come from the side\n"
        "whose code changed, or from the last run. A paragraph whose code changed on both\n"
        "sides gets both versions, between conflict markers, and the exit status is 1.\n"
        "Invalid notebooks are left as is, with exit status 2.",
        epilog="as git's merge driver for the .zpln files of a repository:\n"
        "  echo '*.zpln merge=zpln' >> .gitattributes\n"
        "  git config merge.zpln.driver 'zpln-merge %O %A %B -L %X -L %Y -n %P'\n\n"
        "See https://github.com/c-meier/zpln-convert",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('zpln-convert')}")
    parser.add_argument("base", type=Path, help="the common ancestor (git: %%O)")
    parser.add_argument("ours", type=Path, help="our version, replaced by the result (git: %%A)")
    parser.add_argument("theirs", type=Path, help="their version (git: %%B)")
    parser.add_argument(
        "-L",
        "--label",
        action="append",
        default=[],
        metavar="LABEL",
        help="name of our side, then of theirs, in the conflict markers (git: -L %%X -L %%Y)",
    )
    parser.add_argument("-n", "--name", help="file name for the messages (git: %%P)")
    return parser
