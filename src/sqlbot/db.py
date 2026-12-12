"""Build and open the DuckDB database the chatbot queries.

The data are the cleaned Cityworks work-order exports from
https://github.com/miraquddus/cityworks-work-order-analytics (powerbi/ folder):
583,011 District of Columbia DOT work orders, FY2023-FY2027.
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

import duckdb

SOURCE_REPO_RAW = (
    "https://raw.githubusercontent.com/miraquddus/cityworks-work-order-analytics/main/powerbi"
)
SOURCE_FILES = ("fact_workorder.parquet", "dim_date.csv", "dim_status.csv")
DEFAULT_DB = Path("data/cityworks.duckdb")


def download_sources(data_dir: Path) -> None:
    """Download the three source files into data_dir if they are not already there."""
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in SOURCE_FILES:
        target = data_dir / name
        if target.exists():
            continue
        print(f"Downloading {name} ...")
        urllib.request.urlretrieve(f"{SOURCE_REPO_RAW}/{name}", target)


def build_database(data_dir: Path, db_path: Path = DEFAULT_DB) -> Path:
    """Create the three tables the chatbot is allowed to query."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        con.execute(
            "CREATE OR REPLACE TABLE workorders AS SELECT * FROM read_parquet(?)",
            [str(data_dir / "fact_workorder.parquet")],
        )
        con.execute(
            "CREATE OR REPLACE TABLE dates AS SELECT * FROM read_csv_auto(?)",
            [str(data_dir / "dim_date.csv")],
        )
        con.execute(
            "CREATE OR REPLACE TABLE status_codes AS SELECT * FROM read_csv_auto(?)",
            [str(data_dir / "dim_status.csv")],
        )
    finally:
        con.close()
    return db_path


def connect_readonly(db_path: Path = DEFAULT_DB) -> duckdb.DuckDBPyConnection:
    """Open the database read-only, so no query the model writes can change data."""
    if not Path(db_path).exists():
        raise FileNotFoundError(
            f"{db_path} not found. Run `python -m sqlbot.db` first to build it."
        )
    con = duckdb.connect(str(db_path), read_only=True)
    # Block reading or writing files outside the database from inside SQL.
    con.execute("SET enable_external_access = false")
    return con


def main() -> None:
    parser = argparse.ArgumentParser(description="Download the data and build the DuckDB file.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    download_sources(args.data_dir)
    path = build_database(args.data_dir, args.db)
    con = connect_readonly(path)
    n = con.execute("SELECT count(*) FROM workorders").fetchone()[0]
    print(f"Built {path} with {n:,} work orders.")


if __name__ == "__main__":
    main()
