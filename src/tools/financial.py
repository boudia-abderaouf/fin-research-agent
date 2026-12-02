from pathlib import Path 
import pandas as pd
from strands import tool 


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@tool
def get_returns(ticker: str) -> float:
    """Calculate the total historical return of an asset.

    Args:
        ticker: Asset ticker symbol, for example BTC.

    Returns:
        Total return expressed as a percentage.
    """

    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date")

    initial_price = df["close"].iloc[0]
    final_price = df["close"].iloc[-1]

    returns = (final_price / initial_price - 1) * 100

    return float(returns)


@tool 
def get_volatility(ticker: str) -> float: 
    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date")

    prices = df['close']
    daily_returns = (prices / prices.shift(1)) - 1 
    volatility = daily_returns.std() * 100
    
    return float(volatility)

@tool 
def get_drawdown(ticker:str)-> float:
    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date") 
    
    prices = df['close']
    
    running_max = prices.cummax()
    drawdown = (prices/running_max)-1
    max_drawdown = drawdown.min()

    return float(max_drawdown * 100)
    