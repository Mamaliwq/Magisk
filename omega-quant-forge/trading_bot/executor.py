"""
Advanced Execution Manager. Uses JSON state backend to manage active
trades, executes trailing sequential stops, processes branching orders,
and aggregates/resolves microcap dust balances safely.
"""
from __future__ import annotations
import json
import time
import logging
import threading
from pathlib import Path
from dataclasses import dataclass, asdict, field
from wallex_api import place_order, list_markets
from quantum_memory import is_sellable, should_accumulate_dust, update_dust_inventory

logger = logging.getLogger("omega")
STATE_FILE = Path(__file__).resolve().parent / "data" / "live_positions.json"
STATE_LOCK = threading.Lock()

@dataclass
class Position:
    symbol: str
    strategy: str
    entry_price: float
    qty: float
    stop_loss: float
    take_profit: float
    meta_parameters: dict = field(default_factory=dict)
    opened_at: int = field(default_factory=lambda: int(time.time()))

def load() -> list[Position]:
    if not STATE_FILE.exists():
        return []
    try:
        data = json.loads(STATE_FILE.read_text())
        return [Position(**d) for d in data]
    except Exception as e:
        logger.error(f"Failed to read live positions state: {e}")
        return []

def save(positions: list[Position]):
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps([asdict(p) for p in positions], indent=2))
    except Exception as e:
        logger.error(f"Failed to save live positions state: {e}")

def add_position(dec) -> bool:
    """Submit entry and record state parameters."""
    with STATE_LOCK:
        positions = load()

        # Double-check constraints
        if any(p.symbol == dec.symbol for p in positions):
            return False

        # Burst strategy executes 5 micro-burst orders sequentially
        if dec.strategy == "burst":
            logger.info(f"[BURST-EXECUTION] Dispatching {dec.meta_parameters.get('fragments', 5)} micro-bursts for {dec.symbol}")
            frag_qty = dec.qty / dec.meta_parameters.get('fragments', 5)
            for i in range(dec.meta_parameters.get('fragments', 5)):
                res = place_order(dec.symbol, "BUY", frag_qty)
                time.sleep(dec.meta_parameters.get('randomized_interval', 0.2))
        else:
            res = place_order(dec.symbol, "BUY", dec.qty)

        # Assume successful dry run/submits
        positions.append(Position(
            symbol=dec.symbol,
            strategy=dec.strategy,
            entry_price=dec.entry_price,
            qty=dec.qty,
            stop_loss=dec.stop_loss,
            take_profit=dec.take_profit,
            meta_parameters=dec.meta_parameters
        ))
        save(positions)
        logger.info(f"✅ Position successfully registered: {dec.symbol} via strategy {dec.strategy}")
        return True

def manage_positions(conn) -> list[dict]:
    """
    Checks active thresholds, dynamically updates trailing parameters,
    branches grid trees, structures sequential train steps, and resolves dust.
    """
    with STATE_LOCK:
        positions = load()
        if not positions:
            return []

        try:
            markets = list_markets()
            prices = {m["symbol"]: m["last_price"] for m in markets}
        except Exception as e:
            logger.error(f"Could not scan market prices during execution round: {e}")
            return []

        still_open = []
        closed_trades = []

        for p in positions:
            curr_price = prices.get(p.symbol, 0.0)
            if curr_price == 0.0:
                still_open.append(p)
                continue

            # --------------------------------------------------------------------
            # STRATEGY-SPECIFIC RUNTIME ADAPTATIONS
            # --------------------------------------------------------------------

            # A. Trailing Train Sequential Order Lock
            if p.strategy == "train":
                cars = p.meta_parameters.get("train_cars", [])
                offset = p.meta_parameters.get("trailing_offset", 0.0)

                # Check if we can trigger next consecutive sequential train cars
                for idx, car in enumerate(cars):
                    if not car["filled"] and curr_price >= car["trigger_price"]:
                        logger.info(f"[TRAIN-STEP] Filling Sequential Car #{car['car_id']} for {p.symbol}")
                        res = place_order(p.symbol, "BUY", p.qty * car["qty_share"])
                        car["filled"] = True
                        # Lock & Shift Trailing SL upwards
                        p.stop_loss = curr_price - offset

            # B. Branching Tree Grid Execution
            elif p.strategy == "tree":
                branches = p.meta_parameters.get("branches", [])
                active_b = p.meta_parameters.get("active_branch", 0)

                # If price drops to next branching level, trigger order and compound position
                for idx, branch in enumerate(branches):
                    if idx > active_b and curr_price <= branch["price"]:
                        logger.info(f"[TREE-BRANCH] Branch Level {branch['level']} hit for {p.symbol}. Compounding.")
                        # Double buy size weight
                        res = place_order(p.symbol, "BUY", p.qty * branch["weight"])
                        p.qty += p.qty * branch["weight"]
                        p.meta_parameters["active_branch"] = idx

            # C. Probing Pilot Escalation
            elif p.strategy == "pilot":
                stage = p.meta_parameters.get("current_stage", "probe")
                trigger_pct = p.meta_parameters.get("escalation_trigger_pct", 0.015)

                # If price moves significantly in favor, escalate the scale of entry
                p_gain = (curr_price - p.entry_price) / p.entry_price
                if stage == "probe" and p_gain >= trigger_pct:
                    logger.info(f"[PILOT-ESCALATION] Price moved {p_gain*100:.2f}% in favor. Escalating position scale.")
                    res = place_order(p.symbol, "BUY", p.qty * 2.0)  # Add 2x of scout order
                    p.qty += p.qty * 2.0
                    p.meta_parameters["current_stage"] = "escalate_1"

            # --------------------------------------------------------------------
            # GENERAL SL/TP MONITORING
            # --------------------------------------------------------------------
            hit_sl = curr_price <= p.stop_loss
            hit_tp = curr_price >= p.take_profit

            if hit_sl or hit_tp:
                # High safety dust prevention guard
                if is_sellable(p.qty, curr_price):
                    res = place_order(p.symbol, "SELL", p.qty)
                    pnl = (curr_price - p.entry_price) / p.entry_price
                    closed_trades.append({
                        "symbol": p.symbol,
                        "strategy": p.strategy,
                        "pnl_pct": pnl,
                        "reason": "SL" if hit_sl else "TP",
                        "entry": p.entry_price,
                        "exit": curr_price,
                        "qty": p.qty
                    })
                    logger.info(f"🚨 CLOSED {p.symbol} ({p.strategy}) via {'StopLoss' if hit_sl else 'TakeProfit'} @ {curr_price:.4f} PnL: {pnl*100:.2f}%")
                else:
                    # Target is too small to be sold directly (Dust Asset issue)
                    logger.warning(f"⚠️ DUST LOCK on {p.symbol} (Val: {p.qty * curr_price:.2f} USDT). Triggering auto-aggregation.")
                    is_dust, needed_qty = should_accumulate_dust(p.qty, curr_price)
                    if is_dust and needed_qty > 0:
                        logger.info(f"[DUST-RESOLVER] Buying {needed_qty:.5f} more to exceed Wallex trade limits.")
                        place_order(p.symbol, "BUY", needed_qty)
                        p.qty += needed_qty
                        # Sell combined amount immediately
                        time.sleep(0.5)
                        place_order(p.symbol, "SELL", p.qty)
                        pnl = (curr_price - p.entry_price) / p.entry_price
                        closed_trades.append({
                            "symbol": p.symbol,
                            "strategy": p.strategy,
                            "pnl_pct": pnl,
                            "reason": "SL" if hit_sl else "TP",
                            "entry": p.entry_price,
                            "exit": curr_price,
                            "qty": p.qty
                        })
                        logger.info(f"✅ Dust resolved and position liquidated successfully.")
                    else:
                        still_open.append(p)
            else:
                still_open.append(p)

        save(still_open)
        return closed_trades
