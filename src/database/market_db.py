# market_db.py
import duckdb
from pathlib import Path


DATADIR = Path(__file__).resolve().parents[2] / "data"


MARKET_DBPATH = DATADIR / "market.duckdb"
FUNDAMENTALS_PATH = DATADIR / "market" / "fundamentals.csv"
PRICES_PATH = DATADIR / "market" / "prices.csv"


def init_db_market():
    with duckdb.connect(str(MARKET_DBPATH)) as con:
        con.execute(
            """
                    CREATE OR REPLACE TABLE prices AS
                    SELECT * 
                    from read_csv_auto(?, normalize_names=True)
                    """,
            [str(PRICES_PATH)],
        )

        con.execute(
            """
                    CREATE OR REPLACE TABLE fundamentals AS
                    SELECT * 
                    from read_csv_auto(?, normalize_names=True)
                    """,
            [str(FUNDAMENTALS_PATH)],
        )

        con.execute("""
            ALTER TABLE fundamentals
            RENAME COLUMN symbol TO ticker
            """)

        con.execute("""
            ALTER TABLE fundamentals
            RENAME COLUMN _name TO company_name
            """)

        con.execute("""
            ALTER TABLE fundamentals
            RENAME COLUMN _10k_filed TO filing_date
            """)

        con.execute("""
            ALTER TABLE prices
            RENAME COLUMN _close TO close_price
            """)

        tables = con.execute("SHOW TABLES").fetchall()

        print(tables)


def analyse():
    with duckdb.connect(str(MARKET_DBPATH)) as con:
        queries = [
            "DESCRIBE prices;",
            "DESCRIBE fundamentals;",
            "SELECT * FROM prices LIMIT 5;",
            "SELECT * FROM fundamentals LIMIT 5;",
        ]
        for query in queries:
            print(f"\n--- {query} ---\n")
            tables = con.execute(query).fetchall()
            print(tables)


if __name__ == "__main__":
    init_db_market()
