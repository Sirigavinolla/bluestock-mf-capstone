"""Run every query in sql/queries.sql against bluestock_mf.db and print results.

    python scripts/run_queries.py          # all queries
    python scripts/run_queries.py 4        # only Q4
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    text = (ROOT / "sql" / "queries.sql").read_text(encoding="utf-8")
    blocks = re.split(r"^-- (Q\d+[^\n]*)\n", text, flags=re.M)[1:]
    queries = list(zip(blocks[0::2], blocks[1::2]))
    wanted = {f"Q{a}" for a in sys.argv[1:]}
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)
    with sqlite3.connect(ROOT / "bluestock_mf.db") as conn:
        for title, sql in queries:
            if wanted and title.split(":")[0] not in wanted:
                continue
            df = pd.read_sql_query(sql.strip().rstrip(";"), conn)
            print("=" * 80)
            print(title, f"({len(df)} rows)")
            print(df.head(15).to_string(index=False))


if __name__ == "__main__":
    main()
