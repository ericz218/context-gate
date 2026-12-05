import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import prices
from console_data import snapshot, request_detail
from token_stats import save


class BillingIdentityTests(unittest.TestCase):
    def test_antigravity_efforts_share_one_model_without_losing_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            for effort in ['low','medium','high']:
                save(effort,'antigravity',{'baseline_tokens_estimated':0,'final_tokens_estimated':0},True,{'input_tokens':1000,'output_tokens':100,'cached_input_tokens':200},tmp,exit_code=0,model='gemini-3.8-flash-'+effort)
            result=snapshot(tmp,health=False,platform='antigravity')
            self.assertEqual(len(result['by_model']),1)
            model=result['by_model'][0]
            self.assertEqual(model['model'],'gemini-3.8-flash');self.assertEqual(model['requests'],3)
            self.assertTrue(model['priced']);self.assertGreater(model['cost_actual_usd'],0)
            detail=snapshot(tmp,health=False,platform='antigravity',model='gemini-3.8-flash')
            self.assertEqual({r['reasoning_effort'] for r in detail['recent']},{'low','medium','high'})
            single=request_detail(tmp,'high')['request']
            self.assertEqual(single['original_model'],'gemini-3.8-flash-high')
            with sqlite3.connect(Path(tmp)/'tokens.sqlite3') as c:
                self.assertEqual(c.execute("select model from turns where id='high'").fetchone()[0],'gemini-3.8-flash-high')

    def test_devin_efforts_merge_while_fast_stays_distinct_and_compactor_unpriced(self):
        with tempfile.TemporaryDirectory() as tmp:
            for idx, model in enumerate(('claude-fable-5-2-low', 'claude-fable-5-2-xhigh', 'claude-fable-5-2-max',
                                         'claude-fable-5-2-xhigh-fast', 'swe-2-high', 'compactor')):
                save(f'd{idx}', 'devin', {'baseline_tokens_estimated': 0, 'final_tokens_estimated': 0}, True,
                     {'input_tokens': 1_000_000, 'output_tokens': 100_000, 'cached_input_tokens': 500_000, 'cache_creation_input_tokens': 100_000},
                     tmp, exit_code=0, model=model)
            result = snapshot(tmp, health=False, platform='devin')
            by_model = {m['model']: m for m in result['by_model']}
            self.assertEqual(set(by_model), {'claude-fable-5-2', 'claude-fable-5-2-fast', 'swe-2', 'compactor'})
            self.assertEqual(by_model['claude-fable-5-2']['requests'], 3)
            self.assertTrue(by_model['claude-fable-5-2']['priced'])
            # Standard Fable 5.2 per call: 0.4M*$8 + 0.1M*$10 + 0.5M*$0.2 + 0.1M*$40 = 3.2+1.0+0.1+4.0 = 8.3
            self.assertAlmostEqual(by_model['claude-fable-5-2']['cost_actual_usd'], 24.9, places=6)
            # Fast Fable 5.2 doubles every rate: 16.6
            self.assertAlmostEqual(by_model['claude-fable-5-2-fast']['cost_actual_usd'], 16.6, places=6)
            self.assertTrue(by_model['swe-2']['priced'])
            self.assertGreater(by_model['swe-2']['cost_actual_usd'], 0)
            self.assertFalse(by_model['compactor']['priced'])
            detail = snapshot(tmp, health=False, platform='devin', model='claude-fable-5-2')
            self.assertEqual({r['reasoning_effort'] for r in detail['recent']}, {'low', 'xhigh', 'max'})
            single = request_detail(tmp, 'd3')['request']
            self.assertEqual(single['original_model'], 'claude-fable-5-2-xhigh-fast')
            self.assertEqual(single['reasoning_effort'], 'xhigh')

    def test_local_claude_models_move_but_anthropic_models_stay(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['claude-sonnet-5','qwen2.5-coder:7b','nemotron-3-super-120b-a12b']:
                save(name,'claude',{'baseline_tokens_estimated':0,'final_tokens_estimated':0},True,{'input_tokens':100,'output_tokens':20},tmp,exit_code=0,model=name)
            result=snapshot(tmp,health=False)
            by={m['model']:m for m in result['by_model']}
            self.assertEqual(by['claude-sonnet-5']['platform'],'claude')
            for name in ['qwen2.5-coder:7b','nemotron-3-super-120b-a12b']:
                self.assertEqual(by[name]['platform'],'router');self.assertTrue(by[name]['free'])
                self.assertEqual(by[name]['sources'],['claude'])
            self.assertEqual(result['summary']['requests'],3)

    def test_terra_short_long_and_cache_pricing(self):
        rule=prices.price_for('gpt-6.1-terra')
        self.assertEqual((rule['input'],rule['output'],rule['cache_read']),(1,5,.05))
        # 200k plain + 50k cache + 1k output at standard rates.
        self.assertAlmostEqual(prices.row_cost('gpt-6.1-terra',250000,1000,50000),.2075)
        # Entire 300k prompt uses long-context rates, not only its excess.
        self.assertAlmostEqual(prices.row_cost('gpt-6.1-terra',300000,1000,50000),.5125)
        self.assertEqual(prices.price_for('gpt-6.1-terra',platform='router')['input'],0)

    def test_gemini_verified_promotion_applies_by_request_date(self):
        before=datetime.datetime(2026,12,31,tzinfo=datetime.timezone.utc).timestamp()
        after=datetime.datetime(2027,1,1,tzinfo=datetime.timezone.utc).timestamp()
        self.assertAlmostEqual(prices.row_cost('gemini-3.8-flash',1000000,1000000,100000,at=before),4.4325)
        self.assertAlmostEqual(prices.row_cost('gemini-3.8-flash',1000000,1000000,100000,at=after),8.865)
        self.assertIsNone(prices.price_for('gemini-3.8-flash-tts'))
        self.assertIsNone(prices.price_for('gemini-3.8-flash-lite'))

    def test_antigravity_tiered_and_trial_merge_into_base_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            for idx, model in enumerate(('gemini-4-hydrogen', 'gemini-4-hydrogen-tiered', 'gemini-4-hydrogen-tiered-high')):
                save(f'h{idx}', 'antigravity', {'baseline_tokens_estimated': 0, 'final_tokens_estimated': 0}, True,
                     {'input_tokens': 1_000_000, 'output_tokens': 100_000, 'cached_input_tokens': 500_000},
                     tmp, exit_code=0, model=model)
            result = snapshot(tmp, health=False, platform='antigravity')
            self.assertEqual(len(result['by_model']), 1)
            model = result['by_model'][0]
            self.assertEqual(model['model'], 'gemini-4-hydrogen')
            self.assertEqual(model['requests'], 3)
            self.assertTrue(model['priced'])
            self.assertGreater(model['cost_actual_usd'], 0)
            single = request_detail(tmp, 'h2')['request']
            self.assertEqual(single['original_model'], 'gemini-4-hydrogen-tiered-high')
            self.assertEqual(single['reasoning_effort'], 'high')

    def test_gemini4_effort_suffixes_match_verified_model_ids(self):
        for name in ('gemini-4-neon-high', 'gemini-4-neon-medium', 'gemini-4-neon-low',
                     'gemini-4-neon-tiered-high', 'gemini-4-neon-trial-low'):
            with self.subTest(model=name):
                rule = prices.price_for(name)
                self.assertIsNotNone(rule)
                self.assertEqual(rule['match'], 'gemini-4-neon')
                self.assertEqual((rule['input'], rule['output'], rule['cache_read'], rule['cache_write']), (3, 15, 0.15, 3))
        for name, expected in (('gemini-4-carbon-high', 'gemini-4-carbon'),
                               ('gemini-4-argon-high', 'gemini-4-argon'),
                               ('gemini-4-hydrogen-high', 'gemini-4-hydrogen')):
            with self.subTest(model=name):
                rule = prices.price_for(name)
                self.assertIsNotNone(rule)
                self.assertEqual(rule['match'], expected)
        self.assertIsNone(prices.price_for('gemini-3.8-flash-tts'))
        self.assertIsNone(prices.price_for('gemini-3.8-flash-lite'))
        fast = prices.price_for('claude-fable-5-2-fast')
        self.assertEqual((fast['input'], fast['output']), (16, 80))
        standard = prices.price_for('claude-fable-5-2-xhigh')
        self.assertEqual((standard['input'], standard['output']), (8, 40))
        self.assertIsNone(prices.price_for('gemini-99-unknown-high'))

    def test_gemini4_neon_high_snapshot_pricing_and_unpriced_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            metrics = {'baseline_tokens_estimated': 0, 'final_tokens_estimated': 0}
            usage = {'input_tokens': 1_000_000, 'output_tokens': 100_000, 'cached_input_tokens': 900_000}
            save('neon-high', 'antigravity', metrics, True, usage, tmp, exit_code=0, model='gemini-4-neon-high')
            save('unknown-high', 'antigravity', metrics, True, usage, tmp, exit_code=0, model='gemini-99-unknown-high')
            result = snapshot(tmp, health=False, platform='antigravity')
            by_model = {m['model']: m for m in result['by_model']}
            neon = by_model['gemini-4-neon']
            self.assertTrue(neon['priced'])
            self.assertEqual(neon['requests'], 1)
            self.assertEqual(neon['cost_actual_usd'], 1.935)
            unknown = by_model['gemini-99-unknown']
            self.assertFalse(unknown['priced'])
            self.assertIn('gemini-99-unknown', result['unpriced_models'])
            self.assertEqual(unknown['cost_actual_usd'], 0.0)
            self.assertEqual(result['summary']['cost_actual_usd'], 1.935)


if __name__=='__main__':unittest.main()
