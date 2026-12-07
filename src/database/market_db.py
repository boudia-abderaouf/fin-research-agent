# market_db.py
import duckdb
from pathlib import Path



DATADIR = Path(__file__).resolve().parents[2] / "data"


MARKET_DBPATH = DATADIR / "market.duckdb"
FUNDAMENTALS_PATH = DATADIR / "market" / "fundamentals.csv"
PRICES_PATH = DATADIR / "market" / "prices.csv" 


def init_db_market():
    with duckdb.connect(str(MARKET_DBPATH)) as con:

        con.execute("""
                    CREATE OR REPLACE TABLE prices AS
                    SELECT * 
                    from read_csv_auto(?, normaitze_name=True)
                    """,[str(PRICES_PATH)])


        con.execute("""
                    CREATE OR REPLACE TABLE fundamentals AS
                    SELECT * 
                    from read_csv_auto(?, normaitze_name=True)
                    """,[str(FUNDAMENTALS_PATH)]) 


        tables = con.execute("SHOW TABLES").fetchall()

        print(tables)
        


def analyse():
    with duckdb.connect(str(MARKET_DBPATH)) as con:
        
        queries= ["DESCRIBE prices;",
                   "DESCRIBE fundamentals;",
                   "SELECT * FROM prices LIMIT 5;",
                   "SELECT * FROM fundamentals LIMIT 5;"]
        for query in queries:             
            print(f"\n--- {query} ---\n")
            tables = con.execute(query).fetchall()
            print(tables)
if __name__ == "__main__":
    analyse()