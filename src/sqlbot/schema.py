"""Describe the database to the model: columns, types, example values and business rules."""

from __future__ import annotations

import duckdb

TABLES = ("workorders", "dates", "status_codes")

# Columns with few distinct values are listed in full so the model uses exact spellings.
MAX_LISTED_VALUES = 25

BUSINESS_NOTES = """\
Business rules (follow these exactly):
- One row in `workorders` is one work order. Join `dates` on workorders.date_key = dates.date_key
  (date_key is the day the order was initiated). Fiscal years run Oct-Sep: FY2026 = Oct 2025-Sep 2026.
- `lifecycle` has 5 states: Open, Completed, Closed, Canceled, Unknown.
  "Completed" means work was marked complete but the order was never formally closed.
- `cycle_days` (days from initiation to close) exists only for Closed orders. Use it for
  "time to close" questions and filter lifecycle = 'Closed'. Never use age_days_at_extract for that.
- `age_days_at_extract` is how old the order was on the extract date (9 Nov 2026). Use it for backlog aging
  of Open orders.
- The open backlog is lifecycle = 'Open'. Exclude canceled orders (is_canceled) from performance metrics.
- About 35% of orders are VENDOR UTILITY MARKING, and nearly all of them stop at Completed.
  Mention this when it affects an answer about closure rates.
- `priority` is 1 (highest) to 5 and is missing on about half of orders; `ward` is NULL when invalid.
- Columns starting with dq_ are data-quality flags (TRUE = problem found).
- Comparing wards on raw days-to-close is misleading because wards have different work mixes.
  If asked to compare ward performance, say so and compare within work type where possible.
"""


def describe_schema(con: duckdb.DuckDBPyConnection) -> str:
    """Return a plain-text schema description for the system prompt."""
    lines = ["Database: DuckDB. Tables you can query:"]
    for table in TABLES:
        n_rows = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        lines.append(f"\nTable {table} ({n_rows:,} rows)")
        for col, dtype in con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = ? ORDER BY ordinal_position",
            [table],
        ).fetchall():
            lines.append(f"  - {col} {dtype}{_value_hint(con, table, col, dtype)}")
    lines.append("")
    lines.append(BUSINESS_NOTES)
    return "\n".join(lines)


def _value_hint(con: duckdb.DuckDBPyConnection, table: str, col: str, dtype: str) -> str:
    if col.endswith("_id"):
        return " -- unique identifier"
    if dtype == "VARCHAR":
        n_distinct = con.execute(f'SELECT count(DISTINCT "{col}") FROM {table}').fetchone()[0]
        if n_distinct <= MAX_LISTED_VALUES:
            values = [
                r[0]
                for r in con.execute(
                    f'SELECT DISTINCT "{col}" FROM {table} WHERE "{col}" IS NOT NULL ORDER BY 1'
                ).fetchall()
            ]
            return f" -- values: {', '.join(repr(v) for v in values)}"
        top = [
            r[0]
            for r in con.execute(
                f'SELECT "{col}" FROM {table} WHERE "{col}" IS NOT NULL '
                f'GROUP BY 1 ORDER BY count(*) DESC LIMIT 8'
            ).fetchall()
        ]
        return f" -- {n_distinct} distinct; most common: {', '.join(repr(v) for v in top)}"
    if dtype in ("DATE", "TIMESTAMP", "INTEGER", "BIGINT", "DOUBLE"):
        lo, hi = con.execute(f'SELECT min("{col}"), max("{col}") FROM {table}').fetchone()
        return f" -- range {lo} to {hi}"
    return ""
