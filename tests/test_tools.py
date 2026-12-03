import pytest
import pandas as pd


from src.tools import financial


@pytest.fixture 
def finance_tools(tmp_path, monkeypatch):
    df = pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=4),
        "close": [100, 120, 90, 108]
        }
    )
    df.to_csv(tmp_path / "BTC.csv", index=False)
    monkeypatch.setattr(financial, "DATA_DIR", tmp_path)
    return financial


def test_get_return(finance_tools):
    
    result = finance_tools.get_returns("BTC")
    
    assert result == pytest.approx(8.0)
    
def test_get_volatility(finance_tools):
    
    result = finance_tools.get_volatility("BTC")
    
    assert result == pytest.approx(25.980762, abs=0.0001)
    
def test_get_drawdown(finance_tools):
    
    result = finance_tools.get_drawdown("BTC")
    
    assert result == pytest.approx(-25.0)