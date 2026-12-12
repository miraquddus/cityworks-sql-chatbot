"""Execution-accuracy check: does the bot's final query return the same values as the gold query?

The comparison is column-wise and order-insensitive, so the bot may name columns differently,
order rows differently or return extra columns (for example a count next to a percentage).
It must return the same number of rows, and every gold column must match one of its columns.
"""

from __future__ import annotations

from collections import Counter
from typing import Any


def _norm(value: Any, decimals: int) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), decimals)
    return None if value is None else str(value).strip()


def results_match(gold_rows: list[list[Any]], pred_rows: list[list[Any]], decimals: int = 1) -> bool:
    if len(gold_rows) != len(pred_rows):
        return False
    if not gold_rows:
        return True
    gold_cols = [Counter(_norm(r[i], decimals) for r in gold_rows) for i in range(len(gold_rows[0]))]
    pred_cols = [Counter(_norm(r[i], decimals) for r in pred_rows) for i in range(len(pred_rows[0]))]
    unused = list(pred_cols)
    for col in gold_cols:
        if col in unused:
            unused.remove(col)
        else:
            return False
    return True
