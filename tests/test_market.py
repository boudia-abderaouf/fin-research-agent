import pytest


def test_market_db_count(market_tool):

    result = market_tool.market_sql_query("SELECT COUNT(*) AS total FROM prices")

    assert result["status"] == "success"
    assert result["columns"] == ["total"]
    assert result["rows"] == [(6,)]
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
        ("AAPL", 100.0),
        ("AAPL", 120.0),
        ("AAPL", 90.0),
        ("AAPL", 108.0),
    ]

    assert result["row_count"] == 4
    assert result["truncated"] is False


def test_aggregation(market_tool):

    result = market_tool.market_sql_query("""
        SELECT AVG(close_price) AS avg_price
        FROM prices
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
    pass # to be continued

