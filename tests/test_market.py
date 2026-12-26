import json
import time
import math

from datetime import date, datetime
from decimal import Decimal

import duckdb
import pytest

from src.tools.market import MarketTool


def test_market_db_count(market_tool):

    result = market_tool.market_sql_query("SELECT COUNT(*) AS total FROM prices")

    assert result["status"] == "success"
    assert result["columns"] == ["total"]
    assert result["rows"] == [[6,]]
    assert result["row_count"] == 1
    assert result["truncated"] is False


def test_filter_by_ticker(market_tool):

    result = market_tool.market_sql_query("""
        SELECT ticker, close_price
        FROM prices
        WHERE ticker = 'AAPL'
        ORDER BY date
    """)

    assert result["status"] == "success"

    assert result["columns"] == ["ticker", "close_price"]

    assert result["rows"] == [
        ["AAPL", 100.0],
        ["AAPL", 120.0],
        ["AAPL", 90.0],
        ["AAPL", 108.0],
    ]

    assert result["row_count"] == 4
    assert result["truncated"] is False


def test_aggregation(market_tool):

    result = market_tool.market_sql_query("""
        SELECT AVG(close_price) AS avg_price
        FROM prices p 
        WHERE ticker = 'AAPL'
    """)

    assert result["status"] == "success"
    assert result["row_count"] == 1

    assert result["rows"][0][0] == pytest.approx(104.5, abs=1e-6)


def test_net_profit_margin(market_tool):
    result = market_tool.market_sql_query("""
        SELECT 100 * net_income / revenue AS net_profit_margin
        FROM fundamentals
        WHERE ticker = 'AAPL'
        AND YEAR(fiscal_year_end) = 2023                         
    """)
    assert result["status"] == "success"
    assert result["row_count"] == 1

    assert result["rows"][0][0] == pytest.approx(20.0, abs=1e-6)


def test_empty_result(market_tool):

    result = market_tool.market_sql_query("""
        SELECT ticker, close_price
        FROM prices
        WHERE ticker = 'UNKNOWN'
    """)

    assert result["status"] == "success"
    assert result["columns"] == ["ticker", "close_price"]
    assert result["rows"] == []
    assert result["row_count"] == 0
    assert result["truncated"] is False


def test_join(market_tool):

    result = market_tool.market_sql_query("""
        SELECT
            p.ticker,
            p.close_price,
            f.revenue
        FROM prices AS p
        ASOF LEFT JOIN fundamentals AS f
        ON p.ticker = f.ticker
        AND p.date >= f.filing_date;

    """)
    assert result["status"] == "success"

    assert result["columns"] == [
        "ticker",
        "close_price",
        "revenue"
    ]
    assert sorted(result["rows"]) == sorted([
        ['AAPL', 120.0, 1000],
        ['MSFT', 200.0, 2000],
         ['AAPL', 100.0, 1000],
         ['AAPL', 108.0, 1200],
         ['AAPL', 90.0, 1000],
         ['MSFT', 220.0, 2500]
         ])
    assert result["row_count"] == 6
    assert result["truncated"] is False
    
# ============================================================
# 2. SECURITY TESTS
# ============================================================


@pytest.mark.parametrize("query", [
    "DROP TABLE prices",
    "DELETE FROM prices",
    "UPDATE prices SET close_price = 0",
    """
    INSERT INTO prices
    VALUES ('TEST', '2024-01-01', 1, 1, 1)
    """,
    "CREATE TABLE forbidden (id INTEGER)",
    "ALTER TABLE prices ADD COLUMN test INTEGER",
    "SELECT 1; DROP TABLE prices;",
    "SELECT 1; SELECT 2;",
    "SET enable_external_access = true",
    "",
])
def test_forbidden_queries(market_tool, query):
    result = market_tool.market_sql_query(query)

    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"


def test_external_file_access(market_tool, tmp_path):
    file_path = tmp_path / "external.csv"
    file_path.write_text("secret\n12345\n")

    result = market_tool.market_sql_query(f"""
        SELECT *
        FROM read_csv_auto('{file_path.as_posix()}')
    """)

    assert result["status"] == "error"


def test_read_only_connection(market_tool):
    with market_tool._connect() as con:

        with pytest.raises(duckdb.Error):
            con.execute("DELETE FROM prices")


def test_external_access_disabled(market_tool):
    with market_tool._connect() as con:

        result = con.execute("""
            SELECT current_setting(
                'enable_external_access'
            )
        """).fetchone()

        assert result[0] is False


def test_configuration_locked(market_tool):
    with market_tool._connect() as con:

        result = con.execute("""
            SELECT current_setting(
                'lock_configuration'
            )
        """).fetchone()

        assert result[0] is True

        with pytest.raises(duckdb.Error):
            con.execute(
                "SET enable_external_access = true"
            )


def test_data_integrity_after_rejection(market_tool):
    rejected = market_tool.market_sql_query(
        "DELETE FROM prices"
    )

    assert rejected["status"] == "error"

    result = market_tool.market_sql_query(
        "SELECT COUNT(*) FROM prices"
    )

    assert result["status"] == "success"
    assert result["rows"] == [[6]]
    

# ============================================================
# 3. ACTIONABLE ERROR TESTS
# ============================================================


@pytest.mark.parametrize("query, expected_error", [
    (
        "SELEC * FROM prices",
        "syntax_error",
    ),
    (
        "SELECT unknown_column FROM prices",
        "binder_error",
    ),
    (
        "SELECT * FROM unknown_table",
        "catalog_error",
    ),
])
def test_actionable_errors(
    market_tool,
    query,
    expected_error,
):
    result = market_tool.market_sql_query(query)

    assert result["status"] == "error"
    assert result["error_type"] == expected_error

    assert isinstance(result["message"], str)
    assert result["message"].strip()

    assert isinstance(result["suggestion"], str)
    assert result["suggestion"].strip()


def test_unknown_column_schema(market_tool):
    result = market_tool.market_sql_query("""
        SELECT unknown_column
        FROM prices
    """)

    assert result["status"] == "error"
    assert result["error_type"] == "binder_error"

    available = result["available_columns"]

    assert isinstance(available, dict)
    assert "prices" in available
    assert "ticker" in available["prices"]
    assert "close_price" in available["prices"]


def test_unknown_table_schema(market_tool):
    result = market_tool.market_sql_query("""
        SELECT *
        FROM unknown_table
    """)

    assert result["status"] == "error"
    assert result["error_type"] == "catalog_error"

    available = result["available_columns"]

    assert "prices" in available
    assert "fundamentals" in available


def test_recovery_after_error(market_tool):
    error = market_tool.market_sql_query("""
        SELECT unknown_column
        FROM prices
    """)

    assert error["status"] == "error"

    corrected = market_tool.market_sql_query("""
        SELECT COUNT(*)
        FROM prices
    """)

    assert corrected["status"] == "success"
    assert corrected["rows"] == [[6]]
    
    
# ============================================================
# 4. RESOURCE LIMIT TESTS
# ============================================================


def test_truncation(market_db):
    tool = MarketTool(
        db_path=market_db,
        max_rows=3,
        timeout_seconds=5.0,
    )

    result = tool.market_sql_query("""
        SELECT ticker, close_price
        FROM prices
        ORDER BY ticker, date
    """)

    assert result["status"] == "success"
    assert result["truncated"] is True
    assert result["row_count"] == 3
    assert len(result["rows"]) == 3
    assert result["max_rows"] == 3
    assert result["message"].strip()


def test_exact_row_limit(market_db):
    tool = MarketTool(
        db_path=market_db,
        max_rows=6,
        timeout_seconds=5.0,
    )

    result = tool.market_sql_query("""
        SELECT *
        FROM prices
    """)

    assert result["status"] == "success"
    assert result["truncated"] is False
    assert result["row_count"] == 6


def test_below_row_limit(market_tool):
    result = market_tool.market_sql_query("""
        SELECT *
        FROM prices
        LIMIT 2
    """)

    assert result["status"] == "success"
    assert result["truncated"] is False
    assert result["row_count"] == 2


def test_timeout(market_db):
    tool = MarketTool(
        db_path=market_db,
        max_rows=100,
        timeout_seconds=0.1,
    )

    start = time.perf_counter()

    result = tool.market_sql_query("""
        SELECT SUM(SQRT(i))
        FROM range(1000000000) AS t(i)
    """)

    elapsed = time.perf_counter() - start

    assert result["status"] == "error"
    assert result["error_type"] == "timeout"
    assert elapsed < 10.0


def test_recovery_after_timeout(market_db):
    tool = MarketTool(
        db_path=market_db,
        max_rows=100,
        timeout_seconds=0.1,
    )

    result = tool.market_sql_query("""
        SELECT SUM(SQRT(i))
        FROM range(1000000000) AS t(i)
    """)

    assert result["error_type"] == "timeout"

    recovered = tool.market_sql_query(
        "SELECT 1 AS value"
    )

    assert recovered["status"] == "success"
    assert recovered["rows"] == [[1]]
    
# ============================================================
# 5. TEMPORAL TESTS
# ============================================================


def test_asof_join_before_filing(market_tool):
    result = market_tool.market_sql_query("""
        SELECT
            p.ticker,
            p.date,
            f.filing_date,
            f.revenue
        FROM prices AS p
        ASOF LEFT JOIN fundamentals AS f
            ON p.ticker = f.ticker
            AND p.date >= f.filing_date
        WHERE p.ticker = 'AAPL'
          AND p.date = '2024-01-02'
    """)

    assert result["status"] == "success"

    assert result["rows"] == [
        ["AAPL", "2024-01-02", "2023-02-15", 1000]
    ]


def test_asof_join_after_filing(market_tool):
    result = market_tool.market_sql_query("""
        SELECT
            p.ticker,
            p.date,
            f.filing_date,
            f.revenue
        FROM prices AS p
        ASOF LEFT JOIN fundamentals AS f
            ON p.ticker = f.ticker
            AND p.date >= f.filing_date
        WHERE p.ticker = 'AAPL'
          AND p.date = '2024-03-01'
    """)

    assert result["status"] == "success"

    assert result["rows"] == [
        ["AAPL", "2024-03-01", "2024-02-15", 1200]
    ]


def test_asof_join_preserves_row_count(market_tool):
    result = market_tool.market_sql_query("""
        SELECT COUNT(*) AS total
        FROM prices AS p
        ASOF LEFT JOIN fundamentals AS f
            ON p.ticker = f.ticker
            AND p.date >= f.filing_date
    """)

    assert result["status"] == "success"
    assert result["rows"] == [[6]]


def test_asof_join_no_future_data(market_tool):
    result = market_tool.market_sql_query("""
        SELECT
            p.date,
            f.filing_date
        FROM prices AS p
        ASOF LEFT JOIN fundamentals AS f
            ON p.ticker = f.ticker
            AND p.date >= f.filing_date
    """)

    assert result["status"] == "success"

    for price_date, filing_date in result["rows"]:

        if filing_date is not None:

            assert date.fromisoformat(
                filing_date
            ) <= date.fromisoformat(price_date)


def test_asof_join_missing_fundamentals(market_tool):
    result = market_tool.market_sql_query("""
        WITH historical_prices AS (
            SELECT
                'AAPL' AS ticker,
                DATE '2020-01-01' AS date
        )
        SELECT
            p.ticker,
            f.revenue
        FROM historical_prices AS p
        ASOF LEFT JOIN fundamentals AS f
            ON p.ticker = f.ticker
            AND p.date >= f.filing_date
    """)

    assert result["status"] == "success"
    assert result["rows"] == [["AAPL", None]] 
    
# ============================================================
# 6. SERIALIZATION TESTS
# ============================================================


@pytest.mark.parametrize("value, expected", [
    ("AAPL", "AAPL"),
    (42, 42),
    (12.5, 12.5),
    (True, True),
    (None, None),
    (date(2024, 1, 1), "2024-01-01"),
    (
        datetime(2024, 1, 1, 12, 30),
        "2024-01-01T12:30:00",
    ),
    (Decimal("123.456789"), "123.456789"),
    (float("nan"), None),
    (float("inf"), None),
    (float("-inf"), None),
    (Decimal("NaN"), None),
    (Decimal("Infinity"), None),
])
def test_serialize_value(market_tool, value, expected):
    result = market_tool._serialize_value(value)

    assert result == expected

    if expected is not None:
        assert type(result) is type(expected)


def test_serialize_rows(market_tool):
    rows = [
        ("AAPL", date(2024, 1, 2), 100.0),
        ("MSFT", date(2024, 1, 2), 200.0),
    ]

    result = market_tool._serialize_rows(rows)

    assert result == [
        ["AAPL", "2024-01-02", 100.0],
        ["MSFT", "2024-01-02", 200.0],
    ]


def test_json_compatibility(market_tool):
    result = market_tool.market_sql_query("""
        SELECT ticker, date, close_price
        FROM prices
        ORDER BY ticker, date
    """)

    assert result["status"] == "success"

    serialized = json.dumps(
        result,
        allow_nan=False,
    )

    deserialized = json.loads(serialized)

    assert deserialized == result


def test_non_finite_sql_values(market_tool):
    result = market_tool.market_sql_query("""
        SELECT
            1.0 / 0.0 AS infinity,
            0.0 / 0.0 AS nan_value,
            NULL AS missing_value
    """)

    assert result["status"] == "success"
    assert result["rows"] == [[None, None, None]]

    json.dumps(result, allow_nan=False)


def test_decimal_sql_value(market_tool):
    result = market_tool.market_sql_query("""
        SELECT
            CAST(123.456789 AS DECIMAL(18, 6))
                AS amount
    """)

    assert result["status"] == "success"
    assert result["rows"] == [["123.456789"]]


def test_numeric_type_preservation(market_tool):
    result = market_tool.market_sql_query("""
        SELECT ticker, date, close_price, volume
        FROM prices
        ORDER BY ticker, date
        LIMIT 1
    """)

    assert result["status"] == "success"

    ticker, trading_date, price, volume = result["rows"][0]

    assert isinstance(ticker, str)
    assert isinstance(trading_date, str)
    assert isinstance(price, float)
    assert isinstance(volume, int)
    
# ============================================================
# 7. CONTEXT ENGINEERING TESTS
# ============================================================


def test_format_schema(market_tool):
    schema = market_tool.format_schema()

    assert isinstance(schema, str)

    assert "prices" in schema
    assert "fundamentals" in schema
    assert "ticker" in schema
    assert "close_price" in schema
    assert "filing_date" in schema
    assert "revenue" in schema


def test_business_context(market_tool):
    context = market_tool.get_business_context()

    assert isinstance(context, str)

    assert "adj_close" in context
    assert "filing_date" in context
    assert "fiscal_year_end" in context
    assert "ASOF" in context.upper()
    assert "NULLIF" in context.upper()


def test_tool_specification(market_tool):
    tool = market_tool.build_tool()

    spec = tool.tool_spec

    assert spec["name"] == "market_sql_query"
    assert "description" in spec
    assert "inputSchema" in spec

    description = spec["description"]

    assert "prices" in description
    assert "fundamentals" in description
    assert "filing_date" in description
    assert "ASOF" in description.upper()


def test_tool_input_schema(market_tool):
    tool = market_tool.build_tool()

    schema = tool.tool_spec["inputSchema"]["json"]

    assert "query" in schema["properties"]
    assert schema["properties"]["query"]["type"] == "string"
    assert "query" in schema["required"]


def test_build_tool_idempotency(market_tool):
    first_description = (
        market_tool.build_tool()
        .tool_spec["description"]
    )

    second_description = (
        market_tool.build_tool()
        .tool_spec["description"]
    )

    assert first_description == second_description