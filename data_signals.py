import pandas as pd
import numpy as np
import yfinance as yf

# -----------------------------
# 1. Fetch OHLCV data
# -----------------------------
def get_ohlcv(symbol: str, interval: str = "1h", lookback: str = "30d"):
    """
    Download historical OHLCV data using yfinance.
    symbol: e.g. "AAPL", "BTC-USD", "EURUSD=X", "GC=F"
    interval: "1h", "4h", "1d", etc.
    lookback: how far back to fetch, e.g. "30d", "90d"
    """
    df = yf.download(
        tickers=symbol,
        period=lookback,
        interval=interval,
        auto_adjust=False,  # keep raw OHLC prices
        progress=False,
    )
    df = df.dropna()
    if df.empty:
        raise ValueError("No data returned — symbol or interval may be wrong.")
    return df


# -----------------------------
# 2. Indicator Calculations
# -----------------------------

def ema(series: pd.Series, length: int) -> pd.Series:
    """Exponential Moving Average"""
    return series.ewm(span=length, adjust=False).mean()


def rsi(series: pd.Series, length: int = 14) -> pd.Series:
    """Relative Strength Index"""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(length).mean()
    avg_loss = loss.rolling(length).mean()

    rs = avg_gain / avg_loss
    rsi_val = 100 - (100 / (1 + rs))
    return rsi_val


def macd(series: pd.Series):
    """MACD line, signal, histogram"""
    ema12 = ema(series, 12)
    ema26 = ema(series, 26)
    macd_line = ema12 - ema26
    signal = ema(macd_line, 9)
    histogram = macd_line - signal
    return macd_line, signal, histogram


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add EMA, RSI, MACD, support, resistance columns."""
    df = df.copy()

    # EMA
    df["ema_fast"] = ema(df["Close"], 9)
    df["ema_slow"] = ema(df["Close"], 21)

    # RSI
    df["rsi"] = rsi(df["Close"])

    # MACD
    df["macd"], df["macd_signal"], df["macd_hist"] = macd(df["Close"])

    # Support / Resistance (simple rolling low/high)
    df["support"] = df["Low"].rolling(20).min()
    df["resistance"] = df["High"].rolling(20).max()

    # Drop rows with NaN from indicator warm-up period
    df = df.dropna()
    return df


# -----------------------------
# 3. Generate trading signal
# -----------------------------

def generate_signal(df: pd.DataFrame) -> dict:
    """
    Use the LAST row of indicators to create a simple BUY/SELL/HOLD signal.
    Also suggests stop_loss and take_profit based on support/resistance.
    """

    # Take last row as a 1-row DataFrame (not a Series)
    row = df.tail(1)

    price = float(row["Close"].iloc[0])
    ema_fast = float(row["ema_fast"].iloc[0])
    ema_slow = float(row["ema_slow"].iloc[0])
    rsi_val = float(row["rsi"].iloc[0])
    macd_hist = float(row["macd_hist"].iloc[0])

    support_raw = row["support"].iloc[0]
    resistance_raw = row["resistance"].iloc[0]

    support = None if pd.isna(support_raw) else float(support_raw)
    resistance = None if pd.isna(resistance_raw) else float(resistance_raw)

    # Default
    signal = "HOLD"

    # Trend / momentum logic
    if (
        ema_fast > ema_slow
        and macd_hist > 0
        and 40 < rsi_val < 70
    ):
        signal = "BUY"
    elif (
        ema_fast < ema_slow
        and macd_hist < 0
        and 30 < rsi_val < 60
    ):
        signal = "SELL"
    else:
        signal = "HOLD"

    # Stop loss / Take profit
    if signal == "BUY":
        stop_loss = support if support is not None else price * 0.98
        take_profit = resistance if resistance is not None else price * 1.02
    elif signal == "SELL":
        stop_loss = resistance if resistance is not None else price * 1.02
        take_profit = support if support is not None else price * 0.98
    else:
        stop_loss = None
        take_profit = None

    return {
        "signal": signal,
        "price": price,
        "ema_fast": ema_fast,
        "ema_slow": ema_slow,
        "rsi": rsi_val,
        "macd_hist": macd_hist,
        "support": support,
        "resistance": resistance,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
    }


if __name__ == "__main__":
    # quick test when you run: python data_signals.py
    df = get_ohlcv("AAPL", "1h", "60d")
    df = add_indicators(df)
    sig = generate_signal(df)
    print(sig)
