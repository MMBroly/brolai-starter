from decimal import Decimal
import json

import pytest

from result_parser import parse_results, parse_score


@pytest.mark.parametrize(
    "text, expected",
    [
        ("12,345", "12345"),
        ("1.2k", "1200"),
        ("3.4M", "3400000"),
        ("2B", "2000000000"),
        (" 0 ", "0"),
        ("1,234.50 K", "1234500"),
        ("0.125", "0.125"),
        ("9,999,999,999.999999999B", "9999999999" "999999999"),
    ],
)
def test_scores(text, expected):
    assert parse_score(text) == Decimal(expected)


@pytest.mark.parametrize("value", ["-1", "NaN", "Infinity", "1e3", "1,2", "3z", 12, None])
def test_invalid_scores(value):
    assert parse_score(value) is None


@pytest.mark.parametrize("output", ["bad JSON", "[]", "{}", '{"rows": {}}', None])
def test_invalid_response(output):
    with pytest.raises(ValueError):
        parse_results(output)


def test_fences_and_skipped_rows():
    output = '''```JSON
{"rows":[{"name":"  Player   One  ","score":"3.4M"},
{"name":"","score":"12"},{"name":"Player Two","score":"?"},null]}
```'''
    rows, skipped = parse_results(output)
    assert [(row.key, row.name, row.score) for row in rows] == [
        ("player one", "Player One", Decimal("3400000"))
    ]
    assert skipped == 3


def test_row_and_name_limits():
    output = json.dumps({"rows": [{"name": "x" * 41, "score": "5"}] + [
        {"name": "x" * 40, "score": "5"}
    ] * 100})
    rows, skipped = parse_results(output)
    assert len(rows) == 99
    assert skipped == 2
