import sqlite3, tempfile, unittest
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prices


class MuseCacheEstimateTests(unittest.TestCase):
    def test_muse_uses_ledger_cache_rate_and_ignores_itself(self):
        with tempfile.TemporaryDirectory() as d:
            db = sqlite3.connect(str(Path(d) / 'tokens.sqlite3'))
            db.execute('CREATE TABLE turns (platform TEXT, actual_input INTEGER, cached INTEGER)')
            db.executemany('INSERT INTO turns VALUES (?,?,?)',
                           [('claude', 1000, 900), ('codex', 1000, 700), ('muse', 10**9, None), ('x', 50, None)])
            db.commit(); db.close()
            prices._CACHE_RATE.clear()
            self.assertAlmostEqual(prices.overall_cache_rate(d), 0.8)
            rule = prices.price_for('muse', rules=prices.OFFICIAL_RULES)
            got = prices.row_cost_breakdown('muse', 1_000_000, 0, None, state_dir=d, rule=rule)
            self.assertAlmostEqual(got[0], 0.2 * 1.25 + 0.8 * 0.15)
            self.assertEqual(prices.row_cost_breakdown('muse', 1_000_000, 0, 500_000, state_dir=d, rule=rule)[0],
                             round(0.5 * 1.25 + 0.5 * 0.15, 6))


if __name__ == '__main__': unittest.main()
