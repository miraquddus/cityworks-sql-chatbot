"""Shared fixtures: a small synthetic database with the same schema as the real one."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

from sqlbot.db import connect_readonly

ROWS = [
    # id, date_key, work_type, ward, lifecycle, status_clean, priority, category, asset_group,
    # is_canceled, cycle_days, age_days
    ("1", "2024-10-05", "POTHOLE STREET REPAIR", "Ward 1", "Closed", "Closed", 2, "DDOT", "TOA", False, 3.0, 700),
    ("2", "2024-10-06", "POTHOLE STREET REPAIR", "Ward 2", "Closed", "Closed", 2, "DDOT", "TOA", False, 10.0, 699),
    ("3", "2025-11-01", "POTHOLE STREET REPAIR", "Ward 1", "Closed", "Closed", None, "DDOT", "TOA", False, 5.0, 373),
    ("4", "2025-11-02", "PRUNING", "Ward 3", "Open", "Assigned", 3, "UFA", "UFA", False, None, 372),
    ("5", "2025-12-01", "PRUNING", None, "Open", "Pending", None, None, "UFA", False, None, 343),
    ("6", "2026-01-15", "VENDOR UTILITY MARKING", "Ward 4", "Completed", "Completed, not closed", None, None, "TOA", False, None, 298),
    ("7", "2026-02-01", "VENDOR UTILITY MARKING", "Ward 4", "Completed", "Completed, not closed", None, None, "TOA", False, None, 281),
    ("8", "2026-03-01", "PRUNING", "Ward 3", "Canceled", "Canceled", 4, "UFA", "UFA", True, None, 253),
]


@pytest.fixture(scope="session")
def db_path(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("db") / "test.duckdb"
    con = duckdb.connect(str(path))
    con.execute("""
        CREATE TABLE workorders (
            workorder_id VARCHAR, date_key DATE, work_type VARCHAR, ward VARCHAR,
            lifecycle VARCHAR, status_clean VARCHAR, priority INTEGER, category VARCHAR,
            asset_group VARCHAR, is_canceled BOOLEAN, cycle_days DOUBLE,
            age_days_at_extract BIGINT, lat DOUBLE, lon DOUBLE,
            dq_category_missing BOOLEAN, dq_priority_missing BOOLEAN, dq_ward_invalid BOOLEAN,
            dq_coords_outside_dc BOOLEAN, dq_completed_never_closed BOOLEAN)
    """)
    for r in ROWS:
        con.execute(
            "INSERT INTO workorders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,38.9,-77.0,?,?,?,false,?)",
            [*r, r[7] is None, r[6] is None, r[3] is None, r[4] == "Completed"],
        )
    con.execute("""
        CREATE TABLE dates AS
        SELECT d::DATE AS date_key, year(d) AS year, month(d) AS month,
               strftime(d, '%b %Y') AS month_label,
               CASE WHEN month(d) >= 10 THEN year(d) + 1 ELSE year(d) END AS fiscal_year,
               dayname(d) AS weekday
        FROM range(DATE '2024-10-01', DATE '2026-10-01', INTERVAL 1 DAY) t(d)
    """)
    con.execute("""
        CREATE TABLE status_codes AS SELECT * FROM (VALUES
            ('CLOSED', 'Closed', 'Closed'), ('OPEN', 'Open', 'Open'),
            ('COMPLETE', 'Completed', 'Completed, not closed'), ('CANCEL', 'Canceled', 'Canceled')
        ) t(status_raw, lifecycle, status_clean)
    """)
    con.close()
    return path


@pytest.fixture()
def con(db_path):
    c = connect_readonly(db_path)
    yield c
    c.close()


# ---- A fake Anthropic client that replays scripted responses -------------------------------

def text_block(text):
    return SimpleNamespace(type="text", text=text)


def tool_block(sql, id_="tu_1", purpose=None):
    payload = {"sql": sql}
    if purpose:
        payload["purpose"] = purpose
    return SimpleNamespace(type="tool_use", id=id_, name="run_sql", input=payload)


def response(*blocks, stop_reason=None):
    if stop_reason is None:
        stop_reason = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
    return SimpleNamespace(
        content=list(blocks),
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=100, output_tokens=20),
    )


class FakeClient:
    """Mimics client.messages.create(); records every request it receives."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.requests = []
        self.messages = self

    def create(self, **kwargs):
        # Snapshot the message list, since the agent keeps appending to it.
        self.requests.append({**kwargs, "messages": [dict(m) for m in kwargs["messages"]]})
        return self._responses.pop(0)
