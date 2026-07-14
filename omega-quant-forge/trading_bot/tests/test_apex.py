import sys
import os
import sqlite3
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from quantum_memory import is_sellable, should_accumulate_dust, classify_tier, connect, strategy_weight, update_bayes
from indicators import rsi, atr, ema, sma, bollinger_bands, macd, supertrend
from apex_brain import evaluate_symbol, run_pilot_strategy, run_tree_strategy, run_train_strategy, run_burst_strategy, run_herd_strategy

class TestOmegaQuantumApex(unittest.TestCase):

    def test_indicators(self):
        closes = [10.0 + i * 0.5 for i in range(50)]
        self.assertIsNotNone(sma(closes, 10))
        self.assertIsNotNone(ema(closes, 10))
        self.assertIsNotNone(rsi(closes, 14))

        highs = [12.0 + i * 0.5 for i in range(50)]
        lows = [8.0 + i * 0.5 for i in range(50)]
        self.assertIsNotNone(atr(highs, lows, closes, 14))

        bb = bollinger_bands(closes, 20, 2.0)
        self.assertIsNotNone(bb)
        self.assertEqual(len(bb), 3)

        mac = macd(closes)
        self.assertIsNotNone(mac)
        self.assertEqual(len(mac), 3)

        st = supertrend(highs, lows, closes, 10, 3.0)
        self.assertIsNotNone(st)
        self.assertEqual(len(st), 2)

    def test_dust_logic(self):
        # 0.001 qty at $1000.0 is 1.0 USDT notional (which is dust, threshold is 5.0)
        is_dust, buy_qty = should_accumulate_dust(0.001, 1000.0)
        self.assertTrue(is_dust)
        self.assertGreater(buy_qty, 0.0)

        # 0.01 qty at $1000.0 is 10.0 USDT (which is well above $5, not dust)
        is_dust, buy_qty = should_accumulate_dust(0.01, 1000.0)
        self.assertFalse(is_dust)
        self.assertEqual(buy_qty, 0.0)

    def test_tier_classification(self):
        self.assertEqual(classify_tier(0.5), "microcap")
        self.assertEqual(classify_tier(55.0), "swing")
        self.assertEqual(classify_tier(1500.0), "experience")

    def test_bayesian_updates(self):
        conn = connect()
        # Clean existing bayes data
        conn.execute("DELETE FROM bayes")
        conn.commit()

        # Initial weight should start at neutral (0.5)
        initial_weight = strategy_weight(conn, "pilot")
        self.assertEqual(initial_weight, 0.5)

        # Win scenario should increase the strategy expected probability weight
        update_bayes(conn, "pilot", True, 0.05)
        win_weight = strategy_weight(conn, "pilot")
        self.assertGreater(win_weight, 0.5)

        # Loss scenario should reduce expectation weight
        update_bayes(conn, "pilot", False, 0.15)
        loss_weight = strategy_weight(conn, "pilot")
        self.assertLess(loss_weight, win_weight)

    def test_strategies_metadata(self):
        # Validate that the 5 strategies return proper schemas
        ok, p_meta = run_pilot_strategy("BTCUSDT", 60000.0, 1500.0)
        self.assertTrue(ok)
        self.assertEqual(p_meta["execution_mode"], "pilot")

        ok, t_meta = run_tree_strategy("BTCUSDT", 60000.0, 1500.0)
        self.assertTrue(ok)
        self.assertEqual(t_meta["execution_mode"], "tree")
        self.assertEqual(len(t_meta["branches"]), 3)

        ok, tr_meta = run_train_strategy("BTCUSDT", 60000.0, 1500.0)
        self.assertTrue(ok)
        self.assertEqual(tr_meta["execution_mode"], "train")
        self.assertEqual(len(tr_meta["train_cars"]), 3)

        ok, b_meta = run_burst_strategy("BTCUSDT", 60000.0, 1500.0)
        self.assertTrue(ok)
        self.assertEqual(b_meta["execution_mode"], "burst")
        self.assertEqual(b_meta["fragments"], 5)

        ok, h_meta = run_herd_strategy("BTCUSDT", [10.0]*50, "NEUTRAL")
        self.assertTrue(ok)
        self.assertEqual(h_meta["execution_mode"], "herd")

if __name__ == '__main__':
    unittest.main()
