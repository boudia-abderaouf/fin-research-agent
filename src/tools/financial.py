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