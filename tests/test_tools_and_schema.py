import duckdb
import pytest

from sqlbot.schema import describe_schema
from sqlbot.tools import run_sql


def test_run_sql_returns_rows_and_columns(con):
    out = run_sql(con, "SELECT lifecycle, count(*) AS n FROM workorders GROUP BY 1 ORDER BY 1")
    assert out["columns"] == ["lifecycle", "n"]
    assert ["Closed", 3] in out["rows"]
    assert out["truncated"] is False


def test_run_sql_reports_rejection_instead_of_raising(con):
    out = run_sql(con, "DROP TABLE workorders")
    assert out["error"].startswith("Query rejected")


def test_run_sql_reports_database_errors(con):
    out = run_sql(con, "SELECT no_such_column FROM workorders")
    assert out["error"].startswith("Query failed")


def test_run_sql_serializes_dates(con):
    out = run_sql(con, "SELECT min(date_key) AS d FROM workorders")
    assert out["rows"] == [["2024-10-05"]]


def test_connection_is_read_only(con):
    with pytest.raises(duckdb.Error):
        con.execute("DELETE FROM workorders")


def test_external_file_access_is_disabled(con):
    with pytest.raises(duckdb.Error):
        con.execute("SELECT * FROM read_csv('/etc/hosts')")


def test_schema_lists_tables_values_and_rules(con):
    text = describe_schema(con)
    for name in ("workorders", "dates", "status_codes", "cycle_days", "Business rules"):
        assert name in text
    assert "'Completed'" in text           # low-cardinality values are listed exactly
    assert "unique identifier" in text      # id columns are not dumped
