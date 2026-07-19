"""
Pure mathematical indicators. No heavy external dependencies (numpy/pandas)
required, rendering it extremely lightning fast and perfect for Android Termux.
Includes SMA, EMA, RSI, ATR, Bollinger Bands, MACD, and SuperTrend.
"""
from __future__ import annotations
import math

def sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return sum(values[-period:]) / period

def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    # Start with SMA
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = v * k + e * (1 - k)
    return e

def rsi(closes: list[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None

    gains = []
    losses = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i-1]
        if diff > 0:
            gains.append(diff)
            losses.append(0.0)
        else:
            gains.append(0.0)
            losses.append(abs(diff))

    # Calculate initial EMA of gains and losses
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    k = 1 / period
    for g, l in zip(gains[period:], losses[period:]):
        avg_gain = g * k + avg_gain * (1 - k)
        avg_loss = l * k + avg_loss * (1 - k)

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None

    trs = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i-1]),
            abs(lows[i] - closes[i-1])
        )
        trs.append(tr)

    # Standard Wilder's smoothing or simple SMA of TRs
    return sum(trs[-period:]) / period

def bollinger_bands(closes: list[float], period: int = 20, mult: float = 2.0) -> tuple[float, float, float] | None:
    if len(closes) < period:
        return None
    m = sma(closes, period)
    if m is None:
        return None
    variance = sum((x - m)**2 for x in closes[-period:]) / period
    std = math.sqrt(variance)
    return m + mult * std, m, m - mult * std

def macd(closes: list[float], fast_period: int = 12, slow_period: int = 26, signal_period: int = 9) -> tuple[float, float, float] | None:
    """Computes MACD, Signal line, and MACD Histogram."""
    if len(closes) < slow_period + signal_period:
        return None

    # Calculate MACD Line = EMA(fast) - EMA(slow)
    macd_line_history = []
    for i in range(slow_period, len(closes) + 1):
        subset = closes[:i]
        f_ema = ema(subset, fast_period)
        s_ema = ema(subset, slow_period)
        if f_ema is not None and s_ema is not None:
            macd_line_history.append(f_ema - s_ema)

    if len(macd_line_history) < signal_period:
        return None

    # Signal Line = EMA of MACD Line
    sig_line = ema(macd_line_history, signal_period)
    if sig_line is None:
        return None
    macd_val = macd_line_history[-1]
    hist_val = macd_val - sig_line
    return macd_val, sig_line, hist_val

def supertrend(highs: list[float], lows: list[float], closes: list[float], period: int = 10, mult: float = 3.0) -> tuple[int, float] | None:
    """Computes SuperTrend. Returns (direction, trend_value). Direction is +1 (bullish) or -1 (bearish)."""
    if len(closes) < period + 1:
        return None

    atr_vals = []
    for i in range(len(closes)):
        if i < period:
            atr_vals.append(None)
            continue
        atr_val = atr(highs[:i+1], lows[:i+1], closes[:i+1], period)
        atr_vals.append(atr_val)

    # Standard SuperTrend calculation
    # basic_upper = (high + low)/2 + mult * atr
    # basic_lower = (high + low)/2 - mult * atr
    upper_band = [0.0] * len(closes)
    lower_band = [0.0] * len(closes)
    in_trend = [1] * len(closes)  # +1 long, -1 short
    super_trend = [0.0] * len(closes)

    for i in range(period, len(closes)):
        atr_val = atr_vals[i]
        if atr_val is None:
            continue

        hl_avg = (highs[i] + lows[i]) / 2
        basic_upper = hl_avg + mult * atr_val
        basic_lower = hl_avg - mult * atr_val

        # Upper band adjustment
        if basic_upper < upper_band[i-1] or closes[i-1] > upper_band[i-1]:
            upper_band[i] = basic_upper
        else:
            upper_band[i] = upper_band[i-1]

        # Lower band adjustment
        if basic_lower > lower_band[i-1] or closes[i-1] < lower_band[i-1]:
            lower_band[i] = basic_lower
        else:
            lower_band[i] = lower_band[i-1]

        # Trend detection
        if closes[i] > upper_band[i-1]:
            in_trend[i] = 1
        elif closes[i] < lower_band[i-1]:
            in_trend[i] = -1
        else:
            in_trend[i] = in_trend[i-1]

        super_trend[i] = lower_band[i] if in_trend[i] == 1 else upper_band[i]

    return in_trend[-1], super_trend[-1]
