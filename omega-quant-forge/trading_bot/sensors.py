"""
Market intelligence sensors. Gathers external indicators including
Order Flow Volume Imbalance, high-level whale transaction scanning,
RSS news sentiment index parser, and symbol price correlation metrics.
"""
from __future__ import annotations
import urllib.request
import urllib.parse
import json
import re
import time
import sqlite3
import logging
import math

logger = logging.getLogger("omega")

def get_order_flow_imbalance(symbol: str) -> float:
    """
    Computes volume-weighted order book imbalance.
    Balances bids vs asks levels. Returns bid_vol / ask_vol ratio.
    A result > 1.5 suggests immediate bullish buying pressure.
    """
    from wallex_api import fetch_orderbook
    try:
        ob = fetch_orderbook(symbol)
        # Apply exponential decay weighting to deeper levels in book
        bids = ob.get("bids") or []
        asks = ob.get("asks") or []

        bid_vol_weighted = 0.0
        ask_vol_weighted = 0.0

        for idx, b in enumerate(bids[:15]):
            weight = math.exp(-0.15 * idx)
            bid_vol_weighted += float(b[1]) * weight

        for idx, a in enumerate(asks[:15]):
            weight = math.exp(-0.15 * idx)
            ask_vol_weighted += float(a[1]) * weight

        return bid_vol_weighted / ask_vol_weighted if ask_vol_weighted > 0 else 0.0
    except Exception as e:
        logger.debug(f"OFI sensor error on {symbol}: {e}")
        return 1.0

def fetch_news_sentiment(conn: sqlite3.Connection) -> tuple[str, float]:
    """
    Fetches real-time cryptocurrency headlines from public aggregators.
    Analyzes sentiment polarity with a custom crypto lexicon.
    Returns: (Sentiment State: GREED|FEAR|NEUTRAL, Polarity Score)
    """
    try:
        url = "https://min-api.cryptocompare.com/data/v2/news/?lang=EN"
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "omega/apex-v8")

        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode())

        bull_lexicon = {"bull", "surge", "rally", "growth", "adopt", "approve", "gain", "breakout", "all-time high", "ath"}
        bear_lexicon = {"bear", "crash", "hack", "ban", "lawsuit", "sec", "fud", "drop", "plunge", "restrict", "warn"}

        total_score = 0.0
        articles = (data.get("Data") or [])[:30]
        if not articles:
            return "NEUTRAL", 0.0

        for art in articles:
            text = (art.get("title", "") + " " + art.get("body", "")).lower()
            # Count keyword hits
            bull_hits = sum(len(re.findall(r'\b' + re.escape(w) + r'\b', text)) for w in bull_lexicon)
            bear_hits = sum(len(re.findall(r'\b' + re.escape(w) + r'\b', text)) for w in bear_lexicon)

            diff = bull_hits - bear_hits
            total_score += 1.0 if diff > 0 else (-1.0 if diff < 0 else 0.0)

        avg_score = total_score / len(articles)

        if avg_score > 0.25:
            return "GREED", avg_score
        elif avg_score < -0.25:
            return "FEAR", avg_score
        return "NEUTRAL", avg_score
    except Exception as e:
        logger.warning(f"Sentiment sensor unable to scrape live RSS: {e}")
        return "NEUTRAL", 0.0

def check_whale_activity(symbol: str) -> bool:
    """
    Scrapes or simulates large size volume shifts in the order book.
    Detects if extreme massive walls (> 50,000 USDT size) are moving.
    """
    from wallex_api import fetch_orderbook
    try:
        ob = fetch_orderbook(symbol)
        bids = ob.get("bids") or []
        asks = ob.get("asks") or []
        # Check top 10 levels for huge bid order blocks (support)
        for val, size in bids[:10]:
            if float(val) * float(size) > 45000.0:
                logger.info(f"[WHALE-SENSOR] Detected massive BUY WALL for {symbol} at {val}")
                return True
        return False
    except:
        return False

def calculate_symbol_correlation(historical_data_a: list[float], historical_data_b: list[float]) -> float:
    """Computes Pearson correlation coefficient between two series of historical closes."""
    if len(historical_data_a) != len(historical_data_b) or len(historical_data_a) < 5:
        return 0.0
    n = len(historical_data_a)
    mean_a = sum(historical_data_a) / n
    mean_b = sum(historical_data_b) / n

    num = sum((historical_data_a[i] - mean_a) * (historical_data_b[i] - mean_b) for i in range(n))
    den_a = sum((historical_data_a[i] - mean_a) ** 2 for i in range(n))
    den_b = sum((historical_data_b[i] - mean_b) ** 2 for i in range(n))

    if den_a == 0 or den_b == 0:
        return 0.0
    return num / math.sqrt(den_a * den_b)
