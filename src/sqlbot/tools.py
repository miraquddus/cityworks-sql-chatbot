"""The single tool the model can call: run a read-only SQL query."""

from __future__ import annotations

import datetime as dt
import decimal
import math
from typing import Any

import duckdb

from .guard import MAX_ROWS, UnsafeSQLError, validate_sql

RUN_SQL_TOOL = {
    "name": "run_sql",
    "description": (
        "Run one read-only DuckDB SELECT query against the work-order database and get the "
        f"result rows back (at most {MAX_ROWS} rows). Use aggregate queries rather than pulling "
        "raw rows. If the query fails, read the error, fix the SQL and try again."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sql": {"type": "string", "description": "A single DuckDB SELECT statement."},
            "purpose": {
                "type": "string",
                "description": "One short sentence on what this query checks.",
            },
        },
        "required": ["sql"],
    },
}


def run_sql(con: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    """Validate and run a query. Never raises: errors come back as {"error": ...} for the model."""
    try:
        safe_sql = validate_sql(sql)
    except UnsafeSQLError as err:
        return {"error": f"Query rejected: {err}", "sql": sql}

    try:
        cur = con.execute(safe_sql)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(MAX_ROWS + 1)
    except duckdb.Error as err:
        return {"error": f"Query failed: {err}", "sql": safe_sql}

    truncated = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    return {
        "sql": safe_sql,
        "columns": columns,
        "rows": [[_jsonable(v) for v in row] for row in rows],
        "row_count": len(rows),
        "truncated": truncated,
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, (dt.date, dt.datetime, dt.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 4)
    return value
