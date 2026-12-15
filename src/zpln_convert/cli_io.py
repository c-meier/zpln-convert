"""Files and stdio, and error reporting, for the two commands (cli, merge_cli)."""

import sys
from pathlib import Path


def read_text(path: Path | None) -> str:
    """Return the text of a file, or of stdin for None, without a byte order mark."""
    text = path.read_text(encoding="utf-8-sig") if path else sys.stdin.read()
    return text.removeprefix("﻿")


def write_text(path: Path | None, text: str) -> None:
    """Write text to a file, or to stdout for None."""
    if path is None:
        sys.stdout.write(text)
    else:
        path.write_text(text, encoding="utf-8")


def describe(error: OSError) -> str:
    """Return the message of a file error, e.g. ``x.zpln: No such file or directory``."""
    return f"{error.filename}: {error.strerror}" if error.filename else str(error)


def fail(program: str, message: str) -> int:
    """Report an error on stderr and return the exit status of invalid input, 2."""
    print(f"{program}: error: {message}", file=sys.stderr)
    return 2
