import json
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[1] / "eval"
sys.path.insert(0, str(EVAL_DIR))

from compare import result_contains, results_match  # noqa: E402

from sqlbot.guard import validate_sql  # noqa: E402


def test_match_ignores_row_order_and_column_names():
    gold = [["Ward 1", 10], ["Ward 2", 5]]
    pred = [["Ward 2", 5], ["Ward 1", 10]]
    assert results_match(gold, pred)


def test_match_allows_extra_columns():
    assert results_match([[48.52]], [[282894, 48.5]])


def test_match_rounds_floats():
    assert results_match([[12.04]], [[12.0]])
    assert not results_match([[12.04]], [[13.0]])


def test_match_requires_same_row_count():
    assert not results_match([["a", 1]], [["a", 1], ["b", 2]])


def test_match_detects_wrong_values():
    assert not results_match([["Ward 4", 92074]], [["Ward 3", 92074]])


@pytest.mark.parametrize("q", json.loads((EVAL_DIR / "questions.json").read_text()), ids=lambda q: q["id"])
def test_gold_queries_pass_the_guard_and_run(q, con):
    con.execute(validate_sql(q["gold_sql"])).fetchall()


def test_contains_accepts_top1_with_runners_up():
    assert result_contains([["Ward 4", 92074]], [["Ward 4", 92074, 1170], ["Ward 5", 79183, 900]])


def test_contains_rejects_wrong_value_and_missing_rows():
    assert not result_contains([["Ward 4", 92074]], [["Ward 4", 9]])
    assert not result_contains([["a", 1], ["b", 2]], [["a", 1]])
    assert not result_contains([[1, 2, 3]], [[1, 2]])
