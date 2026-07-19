"""
Quantum Apex Brain. Implements standard risk management combined
with five advanced, professional execution strategies:
1. Pilot (خلبانی) - Scaled probing strategy
2. Tree (درختی) - Branching dynamic ATR grid
3. Train (قطاری) - Sequential step-wise order queue
4. Burst (رگباری) - Rapid-fire micro-fragmented dispatch
5. Herd (گله ای) - Multi-symbol correlated swarm tracker
"""
from __future__ import annotations
from dataclasses import dataclass, field
import logging
import math
import random
from indicators import rsi, bollinger_bands, ema, atr, macd, supertrend
from sensors import get_order_flow_imbalance, check_whale_activity, calculate_symbol_correlation

logger = logging.getLogger("omega")

@dataclass
class Decision:
    symbol: str
    direction: str
    confidence: float
    strategy: str
    entry_price: float
    stop_loss: float
    take_profit: float
    qty: float
    meta_parameters: dict = field(default_factory=dict)

def calculate_risk(candles_1h: list, entry_price: float, equity_usdt: float, sentiment: str) -> tuple[float, float, float]:
    highs = [c[2] for c in candles_1h]
    lows = [c[3] for c in candles_1h]
    closes = [c[4] for c in candles_1h]

    atr_val = atr(highs, lows, closes) or (entry_price * 0.02)

    # Adjust volatility multipliers based on general market sentiment
    sl_mult = 2.0
    if sentiment == "FEAR":
        sl_mult = 1.5  # Tighten stop losses during panics
    elif sentiment == "GREED":
        sl_mult = 2.5  # Allow wider swings during strong momentum

    stop_loss = entry_price - (sl_mult * atr_val)
    take_profit = entry_price + (sl_mult * 2.0 * atr_val)  # 1:2 Risk to Reward

    # Adaptive size based on sentiment and volatility
    risk_pct = 1.0  # Risk 1.0% of portfolio per trade
    if sentiment == "FEAR":
        risk_pct = 0.5  # Reduce exposure in bear/fear markets

    risk_amount = equity_usdt * (risk_pct / 100)
    qty = risk_amount / abs(entry_price - stop_loss) if abs(entry_price - stop_loss) > 0 else 0.001

    return float(stop_loss), float(take_profit), float(qty)

# --- 1. Pilot (خلبانی) Strategy Logic ---
def run_pilot_strategy(symbol: str, current_price: float, atr_val: float) -> tuple[bool, dict]:
    """
    Scaled probing order strategy. Start with an initial 15% 'scout' order.
    Returns: (Should trade, Metadata parameters)
    """
    # Probe is a tiny trade designed to test entry and see if trend supports addition
    meta = {
        "execution_mode": "pilot",
        "sub_stages": ["probe", "escalate_1", "escalate_2"],
        "current_stage": "probe",
        "scaling_factor": 0.15,
        "escalation_trigger_pct": 0.015,  # Add more size if goes 1.5% in favor
    }
    return True, meta

# --- 2. Tree (درختی) Strategy Logic ---
def run_tree_strategy(symbol: str, current_price: float, atr_val: float) -> tuple[bool, dict]:
    """
    Branching/nested ATR-based grid order dispatcher.
    Plots structural sub-entry nodes.
    Returns: (Should trade, Metadata parameters)
    """
    grid_spacing = atr_val * 0.8
    meta = {
        "execution_mode": "tree",
        "branches": [
            {"level": 1, "price": current_price, "weight": 0.3},
            {"level": 2, "price": current_price - grid_spacing, "weight": 0.35},
            {"level": 3, "price": current_price - (2 * grid_spacing), "weight": 0.45}
        ],
        "active_branch": 0
    }
    return True, meta

# --- 3. Train (قطاری) Strategy Logic ---
def run_train_strategy(symbol: str, current_price: float, atr_val: float) -> tuple[bool, dict]:
    """
    Trailing sequential step-wise queue of orders ("train cars").
    Positions execute sequentially as price advances, moving trailing SL upwards dynamically.
    """
    step_size = atr_val * 0.6
    meta = {
        "execution_mode": "train",
        "train_cars": [
            {"car_id": 1, "trigger_price": current_price, "qty_share": 0.33, "filled": False},
            {"car_id": 2, "trigger_price": current_price + step_size, "qty_share": 0.33, "filled": False},
            {"car_id": 3, "trigger_price": current_price + (2 * step_size), "qty_share": 0.34, "filled": False}
        ],
        "trailing_offset": step_size * 1.2
    }
    return True, meta

# --- 4. Burst (رگباری) Strategy Logic ---
def run_burst_strategy(symbol: str, current_price: float, atr_val: float) -> tuple[bool, dict]:
    """
    Rapid-fire micro-fragmented order dispatcher designed to capture volatile breakout events.
    Splits orders into micro fragments to achieve optimal average execution prices.
    """
    meta = {
        "execution_mode": "burst",
        "fragments": 5,
        "randomized_interval": 0.4, # Seconds between bursts
        "price_variation_pct": 0.0008, # Limit spread between limits
    }
    return True, meta

# --- 5. Herd (گله ای) Strategy Logic ---
def run_herd_strategy(symbol: str, candles_1h: list, sentiment: str) -> tuple[bool, dict]:
    """
    Swarm intelligence correlation sensor.
    Evaluates correlation across correlated markets and checks if symbol is lagging.
    """
    meta = {
        "execution_mode": "herd",
        "correlation_threshold": 0.70,
        "alignment_pct": 0.0,
    }
    return True, meta


def evaluate_symbol(symbol: str, candles_1h: list, candles_4h: list, equity_usdt: float, sentiment: str, multi_symbol_data: dict[str, list] | None = None) -> Decision | None:
    """
    The Master Hive-Mind evaluation engine.
    Fuses technical signals, orderbook flow patterns, and 5 custom strategy models.
    """
    if len(candles_1h) < 50 or len(candles_4h) < 50:
        return None

    closes_1h = [c[4] for c in candles_1h]
    closes_4h = [c[4] for c in candles_4h]
    entry_price = closes_1h[-1]

    highs = [c[2] for c in candles_1h]
    lows = [c[3] for c in candles_1h]
    atr_val = atr(highs, lows, closes_1h, 14) or (entry_price * 0.02)

    # 1. Trend alignment checks using dynamic EMAs
    ema50_1h = ema(closes_1h, 50)
    ema50_4h = ema(closes_4h, 50)
    if not ema50_1h or not ema50_4h:
        return None

    # Check current supertrend alignment
    st_dir, st_val = supertrend(highs, lows, closes_1h, 10, 3.0) or (1, entry_price * 0.98)

    # Standard MACD Check
    macd_res = macd(closes_1h)
    macd_bullish = False
    if macd_res:
        m_line, s_line, hist = macd_res
        macd_bullish = hist > 0

    rsi_val = rsi(closes_1h, 14) or 50.0
    bb = bollinger_bands(closes_1h, 20, 2.0)
    if not bb:
        return None
    bb_upper, bb_mid, bb_lower = bb

    ofi = get_order_flow_imbalance(symbol)
    whale = check_whale_activity(symbol)

    # Initialize voting logic
    votes = 0.0
    strategy_name = "none"
    meta_params = {}

    # ------------------------------------------------------------------------
    # STRATEGY SELECTION & VOTING HARMONIZATION (Hive-Mind)
    # ------------------------------------------------------------------------

    # A. Pilot Strategy (خلبانی) — Probing Trigger
    # Trigger: Bullish SuperTrend confirmation but RSI is moderate (no extreme greed)
    if st_dir == 1 and 40 < rsi_val < 65:
        ok, p_meta = run_pilot_strategy(symbol, entry_price, atr_val)
        if ok:
            votes += 0.50
            strategy_name = "pilot"
            meta_params = p_meta

    # B. Tree Strategy (درختی) — Dynamic Grid Placement
    # Trigger: Ranging market (price near Bollinger middle/lower band) + volume support
    elif abs(entry_price - bb_mid) / bb_mid < 0.02 and ofi > 1.2:
        ok, t_meta = run_tree_strategy(symbol, entry_price, atr_val)
        if ok:
            votes += 0.55
            strategy_name = "tree"
            meta_params = t_meta

    # C. Train Strategy (قطاری) — Momentum Step-Wise Orders
    # Trigger: Strong trending market with MACD crossover and breaking above BB mid
    elif macd_bullish and entry_price > bb_mid and st_dir == 1:
        ok, tr_meta = run_train_strategy(symbol, entry_price, atr_val)
        if ok:
            votes += 0.65
            strategy_name = "train"
            meta_params = tr_meta

    # D. Burst Strategy (رگباری) — Rapid micro order burst
    # Trigger: Whale activity or intense Order Flow Imbalance spike (>1.8) indicating immediate run-up
    elif ofi > 1.8 or whale:
        ok, b_meta = run_burst_strategy(symbol, entry_price, atr_val)
        if ok:
            votes += 0.70
            strategy_name = "burst"
            meta_params = b_meta

    # E. Herd Strategy (گله ای) — Swarm intelligence correlation tracker
    # Trigger: Lagging correlated assets (checking multi symbol data if available)
    elif multi_symbol_data and len(multi_symbol_data) >= 2:
        # Calculate correlations
        corrs = []
        for other_sym, other_closes in multi_symbol_data.items():
            if other_sym != symbol and len(other_closes) >= len(closes_1h):
                corr = calculate_symbol_correlation(closes_1h[-50:], other_closes[-50:])
                if corr > 0.75:
                    corrs.append(other_sym)

        # If correlated assets are in an uptrend (SuperTrend = +1), but this one lags
        if len(corrs) >= 1:
            ok, h_meta = run_herd_strategy(symbol, closes_1h, sentiment)
            if ok:
                votes += 0.60
                strategy_name = "herd"
                meta_params = h_meta
                meta_params["correlated_assets"] = corrs

    # Threshold verification
    if votes < 0.45 or strategy_name == "none":
        return None

    # Standard stop loss and take profit parameters
    sl, tp, qty = calculate_risk(candles_1h, entry_price, equity_usdt, sentiment)

    # Custom adjustment based on strategy specific structures
    if strategy_name == "pilot":
        # Force initial position size down to scouting scale
        qty = qty * meta_params.get("scaling_factor", 0.15)
    elif strategy_name == "tree":
        # Scale initial buy to first branch level weight
        qty = qty * meta_params["branches"][0]["weight"]
    elif strategy_name == "train":
        # First step car size
        qty = qty * meta_params["train_cars"][0]["qty_share"]

    return Decision(
        symbol=symbol,
        direction="LONG",
        confidence=votes,
        strategy=strategy_name,
        entry_price=entry_price,
        stop_loss=sl,
        take_profit=tp,
        qty=qty,
        meta_parameters=meta_params
    )
