"""
Quantum SQLite Engine. Manages trades history, Bayesian expectations
per strategy, advanced dust aggregation levels, and dynamic asset tier classifications.
"""
from __future__ import annotations
import sqlite3
import time
import json
import os
from pathlib import Path

DB = Path(__file__).resolve().parent / "data" / "apex_memory.db"
DUST_NOTIONAL = 5.0  # Wallex order minimum in USDT

def connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=20.0)
    # Enable Write-Ahead Logging for faster parallel writes on Termux
    conn.execute("PRAGMA journal_mode=WAL")

    # Tables creation
    conn.execute("""
    CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts INTEGER,
        symbol TEXT,
        strategy TEXT,
        entry REAL,
        exit REAL,
        qty REAL,
        pnl_pct REAL,
        reason TEXT,
        fee REAL DEFAULT 0.0,
        slippage REAL DEFAULT 0.0
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS bayes (
        strategy TEXT PRIMARY KEY,
        alpha REAL,
        beta REAL,
        total_profit REAL DEFAULT 0.0,
        total_loss REAL DEFAULT 0.0
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS dust_inventory (
        symbol TEXT PRIMARY KEY,
        qty REAL,
        last_updated INTEGER
    )""")

    conn.commit()
    return conn

def record_trade(conn: sqlite3.Connection, **kw):
    kw.setdefault("ts", int(time.time()))
    cols = ",".join(kw.keys())
    qs = ",".join("?" for _ in kw)
    conn.execute(f"INSERT INTO trades ({cols}) VALUES ({qs})", tuple(kw.values()))
    conn.commit()

def update_bayes(conn: sqlite3.Connection, strategy: str, won: bool, pnl_pct: float = 0.0):
    row = conn.execute("SELECT alpha, beta, total_profit, total_loss FROM bayes WHERE strategy=?", (strategy,)).fetchone()
    if not row:
        a, b, tp, tl = 2.0, 2.0, 0.0, 0.0
    else:
        a, b, tp, tl = row

    if won:
        a += 1.0
        tp += abs(pnl_pct)
    else:
        b += 1.0
        tl += abs(pnl_pct)

    conn.execute("""
        INSERT INTO bayes (strategy, alpha, beta, total_profit, total_loss)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(strategy) DO UPDATE SET
            alpha=excluded.alpha,
            beta=excluded.beta,
            total_profit=excluded.total_profit,
            total_loss=excluded.total_loss
    """, (strategy, a, b, tp, tl))
    conn.commit()

def strategy_weight(conn: sqlite3.Connection, strategy: str) -> float:
    """Computes Thompson Sampling expectation (Bayesian expectation) for strategy weights."""
    row = conn.execute("SELECT alpha, beta, total_profit, total_loss FROM bayes WHERE strategy=?", (strategy,)).fetchone()
    if not row:
        return 0.50  # Start neutral
    a, b, tp, tl = row

    # Bayesian win expectation
    win_expectation = a / (a + b)

    # Risk-Adjusted Sharp Expectation
    avg_win = (tp / (a - 1.99)) if a > 2 else 0.01
    avg_loss = (tl / (b - 1.99)) if b > 2 else 0.01
    profit_factor = avg_win / avg_loss if avg_loss > 0 else 1.0

    # Blend win rate and profit factor to derive weight
    final_weight = win_expectation * (1.0 if profit_factor > 1.0 else max(0.2, profit_factor))
    return float(max(0.1, min(0.95, final_weight)))

def classify_tier(price: float) -> str:
    """Classify token into dynamic structural brackets for custom risk allocation."""
    if price < 1.0:
        return "microcap"     # High risk, high volatility, smaller fractional position sizes
    if price < 100.0:
        return "swing"        # Mid range stability
    return "experience"       # Large established coins (BTC/ETH classes)

def is_sellable(qty: float, price: float) -> bool:
    """Check if the position value meets Wallex order book minimum requirements."""
    return (qty * price) >= DUST_NOTIONAL * 1.05

def should_accumulate_dust(qty: float, price: float) -> tuple[bool, float]:
    """If position is too small to sell, calculate exact purchase qty needed to reach sellable threshold."""
    notional = qty * price
    if notional < DUST_NOTIONAL:
        needed_usdt = (DUST_NOTIONAL * 1.1) - notional
        needed_qty = needed_usdt / price if price > 0 else 0.0
        return True, float(needed_qty)
    return False, 0.0

def update_dust_inventory(conn: sqlite3.Connection, symbol: str, qty: float):
    conn.execute("""
        INSERT INTO dust_inventory (symbol, qty, last_updated)
        VALUES (?, ?, ?)
        ON CONFLICT(symbol) DO UPDATE SET qty=excluded.qty, last_updated=excluded.last_updated
    """, (symbol, qty, int(time.time())))
    conn.commit()
