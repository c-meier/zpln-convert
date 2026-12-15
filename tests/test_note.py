import json
from datetime import datetime

import pytest

from zpln_convert.errors import InputError
from zpln_convert.note import dump_note, format_date, parse_note


def test_format_date() -> None:
    assert format_date(datetime(2026, 3, 15, 10, 30, 5, 123456)) == "2026-03-15 10:30:05.000"


def test_parse_and_dump_note() -> None:
    text = dump_note({"name": "café", "paragraphs": []})
    assert text == '{\n  "name": "café",\n  "paragraphs": []\n}\n'
    assert parse_note(text) == json.loads(text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "invalid JSON"),
        ("[]", "not an object"),
        ('{"paragraphs": {}}', "not a list of objects"),
        ('{"paragraphs": [1]}', "not a list of objects"),
        ('{"paragraphs": [{"text": 1}]}', "paragraph 1: 'text' is not a string"),
    ],
)
def test_parse_note_errors(text: str, message: str) -> None:
    with pytest.raises(InputError, match=message):
        parse_note(text)
