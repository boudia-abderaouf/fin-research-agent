# tests/conftest.py

import duckdb
import pytest

from src.tools.market import MarketTool


@pytest.fixture
def market_db(tmp_path):
    db_path = tmp_path / "market.duckdb"

    prices_data = [
        ("AAPL", "2024-01-02", 100, 100, 1000),
        ("AAPL", "2024-01-03", 120, 120, 1500),
        ("AAPL", "2024-01-04", 90, 90, 2000),
        ("AAPL", "2024-03-01", 108, 108, 1200),
        ("MSFT", "2024-01-02", 200, 200, 3000),
        ("MSFT", "2024-03-01", 220, 220, 3500),
    ]

    fundamentals_data = [
        ("AAPL", "2022-12-31", "2023-02-15", 1000, 100),
        ("AAPL", "2023-12-31", "2024-02-15", 1200, 240),
        ("MSFT", "2022-12-31", "2023-02-20", 2000, 400),
        ("MSFT", "2023-12-31", "2024-02-20", 2500, 750),
    ]

    with duckdb.connect(str(db_path)) as con:
        con.execute("""
            CREATE OR REPLACE TABLE prices (
                ticker VARCHAR,
                date DATE,
                close_price DOUBLE,
                adj_close DOUBLE,
                volume BIGINT
            )
        """)

        con.execute("""
            CREATE OR REPLACE TABLE fundamentals (
                ticker VARCHAR,
                fiscal_year_end DATE,
                filing_date DATE,
                revenue BIGINT,
                net_income BIGINT
            )
        """)

        con.executemany(
            """
            INSERT INTO prices
            (ticker, date, close_price, adj_close, volume)
            VALUES (?, ?, ?, ?, ?)
        """,
            prices_data,
        )

        con.executemany(
            """
            INSERT INTO fundamentals
            (ticker, fiscal_year_end, filing_date, revenue, net_income)
            VALUES (?, ?, ?, ?, ?)
        """,
            fundamentals_data,
        )

    return db_path


@pytest.fixture
def market_tool(market_db):

    return MarketTool(db_path=market_db, max_rows=100, timeout_seconds=5.0)
