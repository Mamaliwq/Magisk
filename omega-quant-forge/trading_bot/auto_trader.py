"""
Autonomous Multi-threaded Engine Core.
Runs indefinitely, scans the Iranian Wallex exchange, evaluates market signals,
executes high-level risk logic, and refines trading strategies with Bayesian updates.
"""
from __future__ import annotations
import time
import logging
import sys
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

# Resolve base directories cleanly regardless of current working directory
BOT_DIR = Path(__file__).resolve().parent
LOG_FILE = BOT_DIR / "logs" / "apex.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] (%(filename)s:%(lineno)d) %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("omega")

from wallex_api import list_markets, fetch_candles
from quantum_memory import connect, record_trade, update_bayes, strategy_weight, classify_tier
from sensors import fetch_news_sentiment
from apex_brain import evaluate_symbol, Decision
from executor import manage_positions, load, add_position

EQUITY_USDT = 1000.0  # Dynamic balance tracking
CYCLE_SLEEP = 60      # Dynamic adaptive cycle length
THREAD_POOL_SIZE = 4  # Termux resource preservation limits

def print_dashboard(regime: str, score: float, active_count: int):
    """Draw a professional ASCII Dashboard tracking robot health."""
    os.system('clear') if os.name == 'posix' and 'TERMUX_VERSION' in os.environ else None
    print("=" * 80)
    print("      ★ OMEGA QUANTUM APEX BOT v8 (THE AUTONOMOUS BAYESIAN BRAIN) ★")
    print("=" * 80)
    print(f"  [MARKET PULSE] Regime: {regime:<8} | Polarity Score: {score:+.3f}")
    print(f"  [PORTFOLIO]    Active Positions: {active_count:<4} | Base Asset: {EQUITY_USDT:.2f} USDT")
    print("-" * 80)
    print("  [BAYESIAN STRATEGY PERFORMANCE WEIGHTS]")

    conn = None
    try:
        conn = connect()
        strategies = ["pilot", "tree", "train", "burst", "herd"]
        for s in strategies:
            weight = strategy_weight(conn, s)
            bar = "█" * int(weight * 20)
            print(f"    - {s:<10} [{weight*100:5.1f}%] : {bar}")
    except Exception as e:
        logger.error(f"Dashboard stats error: {e}")
    finally:
        if conn:
            conn.close()

    print("=" * 80)
    print("  System status: Scanning Wallex live engine safely...")

def analyze_and_execute(sym: str, candles_1h: list, candles_4h: list, regime: str, multi_data: dict) -> bool:
    """Analyze single market. Thread-safe execution logic with thread-local connection."""
    conn = None
    try:
        decision = evaluate_symbol(sym, candles_1h, candles_4h, EQUITY_USDT, regime, multi_data)
        if not decision:
            return False

        # Instantiate separate thread-local SQLite connection safely
        conn = connect()
        weight = strategy_weight(conn, decision.strategy)
        if weight < 0.35:
            logger.info(f"Block strategy {decision.strategy} on {sym} due to low Bayesian score: {weight:.2f}")
            return False

        # Add position successfully
        return add_position(decision)
    except Exception as e:
        logger.error(f"Error executing analysis thread on {sym}: {e}")
        return False
    finally:
        if conn:
            conn.close()

def run_cycle():
    global CYCLE_SLEEP
    logger.info("🧠 APEX SYSTEM CONVERGENT SCAN STARTED 🧠")

    # Touch heartbeat relative to bot directory
    (BOT_DIR / "data" / "heartbeat").parent.mkdir(parents=True, exist_ok=True)
    (BOT_DIR / "data" / "heartbeat").touch()

    # 1. Position supervision (Stop Losses / Take Profits) on the main thread
    conn = None
    try:
        conn = connect()
        closed = manage_positions(conn)
        for c in closed:
            won = c["pnl_pct"] > 0
            update_bayes(conn, c["strategy"], won, c["pnl_pct"])
            record_trade(conn, symbol=c["symbol"], strategy=c["strategy"], entry=c["entry"], exit=c["exit"], qty=c["qty"], pnl_pct=c["pnl_pct"], reason=c["reason"])
            logger.info(f"Bayesian engine refined. {c['strategy']} expected probability recalculated.")

        # 2. Fetch Global sentiment pulse
        regime, score = fetch_news_sentiment(conn)
    finally:
        if conn:
            conn.close()

    # 3. Scan active markets
    markets = list_markets()
    candidates = [m for m in markets if m["symbol"].endswith("USDT") and m["volume_24h"] > 10000]

    open_positions = load()
    open_symbols = [p.symbol for p in open_positions]

    # Visual Output update
    print_dashboard(regime, score, len(open_positions))

    # Adjust cycle sleep length based on overall market momentum
    if regime == "FEAR":
        CYCLE_SLEEP = 120  # Trade slower and conserve capital during bearish structures
    else:
        CYCLE_SLEEP = 45   # Capitalize on active trends fast

    # Build Multi symbol index for the Herd Swarm Strategy
    multi_symbol_data = {}
    scan_targets = candidates[:10]  # Focus computational assets on top 10 liquid markets

    # Pre-fetch candidates candles to populate herd matrix
    for target in scan_targets:
        sym = target["symbol"]
        try:
            cand_1h = fetch_candles(sym, 60, 100)
            if cand_1h:
                multi_symbol_data[sym] = [c[4] for c in cand_1h]
        except Exception as e:
            continue

    # Process scan targets using a Thread Pool Executor
    with ThreadPoolExecutor(max_workers=THREAD_POOL_SIZE) as executor:
        for m in scan_targets:
            sym = m["symbol"]
            if sym in open_symbols:
                continue

            try:
                candles_1h = fetch_candles(sym, 60, 250)
                candles_4h = fetch_candles(sym, 240, 250)

                if len(candles_1h) < 50:
                    continue

                executor.submit(analyze_and_execute, sym, candles_1h, candles_4h, regime, multi_symbol_data)
            except Exception as e:
                logger.error(f"Failed scanning sym {sym}: {e}")

    logger.info(f"Autonomous cycle completed cleanly. Hibernate state sleep {CYCLE_SLEEP}s.")

def main():
    logger.info("🚀 OMEGA QUANTUM APEX v8 MULTI-STRATEGY ENGINE ONLINE")
    while True:
        try:
            run_cycle()
            time.sleep(CYCLE_SLEEP)
        except KeyboardInterrupt:
            logger.info("Deactivation requested by administrator. System offline.")
            break
        except Exception as e:
            logger.critical(f"FATAL SYSTEM FAILURE: {e}. Auto-rejuvenation in 20 seconds...")
            time.sleep(20)

if __name__ == "__main__":
    main()
