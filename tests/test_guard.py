import pytest

from sqlbot.guard import MAX_ROWS, UnsafeSQLError, validate_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT count(*) FROM workorders",
        "select work_type, avg(cycle_days) from workorders where lifecycle = 'Closed' group by 1",
        "WITH t AS (SELECT * FROM workorders) SELECT count(*) FROM t",
        "SELECT w.ward, d.fiscal_year FROM workorders w JOIN dates d USING (date_key)",
        "SELECT lifecycle FROM workorders UNION SELECT lifecycle FROM status_codes",
    ],
)
def test_allows_read_only_selects(sql):
    assert validate_sql(sql)


@pytest.mark.parametrize(
    "sql, reason",
    [
        ("DROP TABLE workorders", "SELECT"),
        ("DELETE FROM workorders", "SELECT"),
        ("UPDATE workorders SET ward = 'x'", "SELECT"),
        ("INSERT INTO workorders SELECT * FROM workorders", "SELECT"),
        ("CREATE TABLE x AS SELECT 1", "SELECT"),
        ("COPY workorders TO 'out.csv'", "SELECT"),
        ("ATTACH 'other.db'", "SELECT"),
        ("SELECT 1; DROP TABLE workorders", "one statement"),
        ("SELECT * FROM read_csv('/etc/passwd')", "read_csv"),
        ("SELECT * FROM read_parquet('x.parquet')", "read_parquet"),
        ("SELECT * FROM 'secrets.csv'", "Unknown table"),
        ("SELECT * FROM users", "Unknown table"),
        ("SELECT * FROM information_schema.tables", "Unknown table"),
        ("", "Empty"),
        ("SELEKT nonsense FROM", None),
    ],
)
def test_blocks_unsafe_or_invalid_sql(sql, reason):
    with pytest.raises(UnsafeSQLError, match=reason):
        validate_sql(sql)


def test_adds_row_limit_when_missing():
    assert f"LIMIT {MAX_ROWS}" in validate_sql("SELECT * FROM workorders")


def test_keeps_existing_limit():
    out = validate_sql("SELECT * FROM workorders LIMIT 5")
    assert "LIMIT 5" in out and f"LIMIT {MAX_ROWS}" not in out


def test_wraps_union_in_limited_subquery():
    out = validate_sql("SELECT ward FROM workorders UNION SELECT 'x'")
    assert out.upper().endswith(f"LIMIT {MAX_ROWS}")
