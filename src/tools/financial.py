from pathlib import Path

import pandas as pd
from strands import tool


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@tool
def get_returns(ticker: str) -> float:
    """Calculate the total historical return of a financial asset.

    Use this tool when the user asks about cumulative returns,
    historical performance, percentage gains or losses, or how
    much an asset has appreciated or depreciated.

    The calculation uses the first and last closing prices
    available in the asset's local historical CSV dataset.

    This tool covers the entire available historical period.
    It does not support custom start or end dates, annualized
    returns, or comparisons between multiple assets.

    Args:
        ticker: Asset ticker symbol, for example BTC.
            Must correspond to an available local CSV dataset.
            The ticker is case-insensitive.

    Returns:
        Total historical return expressed as a percentage.
        Positive values indicate gains and negative values
        indicate losses. For example, 15.0 means a 15% gain,
        while -10.0 means a 10% loss.
    """

    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date")

    initial_price = df["close"].iloc[0]
    final_price = df["close"].iloc[-1]

    returns = (final_price / initial_price - 1) * 100

    return float(returns)


@tool
def get_volatility(ticker: str) -> float:
    """Calculate the historical daily volatility of a financial asset.

    Use this tool when the user asks about price fluctuations,
    historical volatility, return variability, or market risk
    measured by the standard deviation of daily returns.

    The calculation uses the sample standard deviation of
    consecutive daily percentage returns derived from closing
    prices.

    This tool assumes that the dataset contains daily prices.
    It covers the entire available historical period and does
    not support custom date ranges or annualized volatility.

    Args:
        ticker: Asset ticker symbol, for example BTC.
            Must correspond to an available local CSV dataset.
            The ticker is case-insensitive.

    Returns:
        Daily historical volatility expressed as a percentage.
        For example, 2.5 means a daily return standard
        deviation of 2.5%.

        Higher values indicate greater return variability.
    """

    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date")

    prices = df["close"]
    daily_returns = (prices / prices.shift(1)) - 1

    volatility = daily_returns.std() * 100

    return float(volatility)


@tool
def get_drawdown(ticker: str) -> float:
    """Calculate the historical maximum drawdown of a financial asset.

    Use this tool when the user asks about maximum drawdown,
    the largest historical peak-to-trough decline, or the
    worst historical loss relative to a previous price peak.

    The calculation compares each closing price with the
    highest closing price observed up to that point and
    identifies the largest percentage decline.

    This tool covers the entire available historical period.
    It does not support custom date ranges, current drawdown,
    drawdown duration, or recovery time.

    Args:
        ticker: Asset ticker symbol, for example BTC.
            Must correspond to an available local CSV dataset.
            The ticker is case-insensitive.

    Returns:
        Maximum historical drawdown expressed as a non-positive
        percentage.

        For example, -25.0 means the asset experienced a
        maximum peak-to-trough decline of 25%.

        A value of 0.0 means no drawdown was observed.
    """

    df = pd.read_csv(DATA_DIR / f"{ticker.upper()}.csv")
    df = df.sort_values("date")

    prices = df["close"]

    running_max = prices.cummax()
    drawdown = (prices / running_max) - 1
    max_drawdown = drawdown.min()

    return float(max_drawdown * 100)
