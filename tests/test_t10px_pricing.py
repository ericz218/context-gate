"""Display-label merging, speed tiers and newly verified vendor prices."""
import datetime
from pathlib import Path
import sqlite3
import tempfile
import unittest

import prices
from console_data import snapshot, request_detail
from token_stats import save

M={'baseline_tokens_estimated':0,'final_tokens_estimated':0}
USAGE={'input_tokens':1_000_000,'output_tokens':100_000,'cached_input_tokens':500_000}


def iso_ts(text):
    return datetime.datetime.fromisoformat(text.replace('Z','+00:00')).timestamp()


def seed(rid, platform, model, state, at=None):
    save(rid,platform,M,True,USAGE,state,exit_code=0,model=model)
    if at is not None:
        with sqlite3.connect(Path(state)/'tokens.sqlite3') as db:
            db.execute('update turns set at=? where id=?',(iso_ts(at),rid))


def ledger_model(state, rid):
    with sqlite3.connect(Path(state)/'tokens.sqlite3') as db:
        return db.execute('select model from turns where id=?',(rid,)).fetchone()[0]


class T10pxPricingTests(unittest.TestCase):
    def test_gemini_display_labels_merge_with_suffix_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            models=['Gemini 4 Neon (High)','gemini-4-neon-high','gemini-4-neon-low','gemini-4-neon']
            for index,model in enumerate(models):
                seed('g'+str(index),'antigravity',model,tmp)
            result=snapshot(tmp,health=False,cost_mode='actual',platform='antigravity')
            self.assertEqual(len(result['by_model']),1)
            card=result['by_model'][0]
            self.assertEqual(card['model'],'gemini-4-neon')
            self.assertEqual(card['requests'],4)
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],12.3,places=6)
            self.assertIn('Gemini 4 Neon (High)',card['original_models'])
            detail=snapshot(tmp,health=False,cost_mode='actual',platform='antigravity',model='gemini-4-neon')
            labelled=next(r for r in detail['recent'] if r.get('original_model')=='Gemini 4 Neon (High)')
            self.assertEqual(labelled['reasoning_effort'],'high')
            single=request_detail(tmp,'g0')['request']
            self.assertEqual(single['original_model'],'Gemini 4 Neon (High)')
            self.assertEqual(ledger_model(tmp,'g0'),'Gemini 4 Neon (High)')

    def test_gemini_hydrogen_display_label_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed('hyd','antigravity','Gemini 4 Hydrogen (Low)',tmp)
            result=snapshot(tmp,health=False,cost_mode='actual',platform='antigravity')
            card={m['model']:m for m in result['by_model']}['gemini-4-hydrogen']
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],1.5375,places=6)
            detail=snapshot(tmp,health=False,cost_mode='actual',platform='antigravity',model='gemini-4-hydrogen')
            self.assertEqual(detail['recent'][0]['reasoning_effort'],'low')
            self.assertEqual(ledger_model(tmp,'hyd'),'Gemini 4 Hydrogen (Low)')

    def test_display_label_identity_and_price_lookup(self):
        self.assertEqual(prices.display_label_identity('Gemini 4 Neon (High)'),('gemini-4-neon','high'))
        self.assertEqual(prices.display_label_identity('Gemini 4 Hydrogen (XHigh)'),('gemini-4-hydrogen','xhigh'))
        self.assertEqual(prices.display_label_identity('Claude Opus 5.5 (Max)'),('claude-opus-5-5','max'))
        self.assertEqual(prices.display_label_identity('GPT-6.2 Astra (High)'),('gpt-6.2-astra','high'))
        self.assertEqual(prices.display_label_identity('SWE-2.1 (Max)'),('swe-2.1','max'))
        self.assertIsNone(prices.display_label_identity('gemini-4-neon-high'))
        self.assertIsNone(prices.display_label_identity('Foo (Bar)'))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(prices.price_for('Gemini 4 Neon (High)',state_dir=tmp)['match'],'gemini-4-neon')

    def test_opus55_fast_mode_prices_separately_from_standard(self):
        with tempfile.TemporaryDirectory() as tmp:
            fast=prices.price_for('claude-opus-5-5-xhigh-fast',state_dir=tmp)
            self.assertEqual(fast['match'],'claude-opus-5-5-fast')
            self.assertEqual((fast['input'],fast['output'],fast['cache_read'],fast['cache_write']),(8,40,0.4,10))
            self.assertEqual(prices.price_for('claude-opus-5-5-low-fast',state_dir=tmp)['match'],'claude-opus-5-5-fast')
            self.assertEqual(prices.price_for('claude-opus-5-5-high',state_dir=tmp)['input'],4)
            seed('opus-xhigh-fast','devin','claude-opus-5-5-xhigh-fast',tmp)
            seed('opus-low-fast','devin','claude-opus-5-5-low-fast',tmp)
            seed('opus-high','devin','claude-opus-5-5-high',tmp)
            by_model={m['model']:m for m in snapshot(tmp,health=False,platform='devin')['by_model']}
            self.assertEqual(set(by_model),{'claude-opus-5-5-fast','claude-opus-5-5'})
            fast_card=by_model['claude-opus-5-5-fast']
            self.assertEqual(fast_card['requests'],2)
            self.assertAlmostEqual(fast_card['cost_actual_usd'],16.4,places=6)
            standard=by_model['claude-opus-5-5']
            self.assertEqual(standard['requests'],1)
            self.assertAlmostEqual(standard['cost_actual_usd'],4.1,places=6)

    def test_orchestrator_aliases_bill_as_gemini4_variants(self):
        expected=(
            ('gemini-pro-orchestrator-neon','gemini-4-neon'),
            ('gemini-pro-orchestrator-argon','gemini-4-argon'),
            ('gemini-pro-orchestrator','gemini-4-carbon'),
            ('gemini-pro-orchestrator-g1-pro','gemini-4-argon'),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for model,match in expected:
                with self.subTest(model=model):
                    self.assertEqual(prices.price_for(model,state_dir=tmp)['match'],match)

    def test_orchestrator_models_merge_into_gemini4_display_rows(self):
        rows=(
            ('orch-neon','antigravity','gemini-pro-orchestrator-neon'),
            ('plain-neon','antigravity','gemini-4-neon'),
            ('orch-argon','antigravity','gemini-pro-orchestrator-argon'),
            ('orch-g1-pro','antigravity','gemini-pro-orchestrator-g1-pro'),
            ('plain-argon','antigravity','gemini-4-argon'),
            ('orch-carbon','antigravity','gemini-pro-orchestrator'),
            ('orch-neon-high','antigravity','gemini-pro-orchestrator-neon-high'),
        )
        originals={rid:model for rid,platform,model in rows if 'orchestrator' in model}
        with tempfile.TemporaryDirectory() as tmp:
            for rid,platform,model in rows:
                seed(rid,platform,model,tmp)
            result=snapshot(tmp,health=False,cost_mode='actual',platform='antigravity')
            by_model={m['model']:m for m in result['by_model']}
            self.assertEqual(set(by_model),{'gemini-4-neon','gemini-4-argon','gemini-4-carbon'})
            self.assertFalse(any('orchestrator' in model for model in by_model))
            self.assertEqual(by_model['gemini-4-neon']['requests'],3)
            self.assertEqual(by_model['gemini-4-argon']['requests'],3)
            self.assertEqual(by_model['gemini-4-carbon']['requests'],1)
            self.assertTrue(all(card['priced'] for card in by_model.values()))
            for rid,model in originals.items():
                with self.subTest(rid=rid):
                    self.assertEqual(request_detail(tmp,rid)['request']['original_model'],model)
                    self.assertEqual(ledger_model(tmp,rid),model)
            seed('devin-orch-neon','devin','gemini-pro-orchestrator-neon',tmp)
            devin=snapshot(tmp,health=False,cost_mode='actual',platform='devin')
            self.assertEqual({m['model'] for m in devin['by_model']},{'gemini-pro-orchestrator-neon'})

    def test_swe21_efforts_merge_before_price_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index,model in enumerate(('swe-2-1-max','swe-2-1-high','swe-2-1-medium')):
                seed('s21-'+str(index),'devin',model,tmp,at='2026-12-15T00:00Z')
            result=snapshot(tmp,health=False,cost_mode='actual',platform='devin')
            by_model={m['model']:m for m in result['by_model']}
            self.assertEqual(set(by_model),{'swe-2-1'})
            card=by_model['swe-2-1']
            self.assertEqual(card['requests'],3)
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],1.575,places=6)
            detail=snapshot(tmp,health=False,cost_mode='actual',platform='devin',model='swe-2-1')
            self.assertEqual({r['reasoning_effort'] for r in detail['recent']},{'max','high','medium'})
            self.assertEqual(request_detail(tmp,'s21-0')['request']['original_model'],'swe-2-1-max')
            self.assertEqual(ledger_model(tmp,'s21-0'),'swe-2-1-max')

    def test_swe21_price_after_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed('s21-after','devin','swe-2-1-max',tmp,at='2027-02-01T00:00Z')
            card=snapshot(tmp,health=False,cost_mode='actual',platform='devin')['by_model'][0]
            self.assertEqual(card['model'],'swe-2-1')
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],2.1,places=6)

    def test_swe2_efforts_merge_before_and_after_price_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            for index,model in enumerate(('swe-2-max','swe-2-medium','swe-2-high')):
                seed('s2-'+str(index),'devin',model,tmp,at='2026-12-15T00:00Z')
            by_model={m['model']:m for m in snapshot(tmp,health=False,cost_mode='actual',platform='devin')['by_model']}
            self.assertEqual(set(by_model),{'swe-2'})
            self.assertEqual(by_model['swe-2']['requests'],3)
            self.assertTrue(by_model['swe-2']['priced'])
            self.assertAlmostEqual(by_model['swe-2']['cost_actual_usd'],1.575,places=6)
        with tempfile.TemporaryDirectory() as tmp:
            seed('s2-after','devin','swe-2-max',tmp,at='2027-01-02T00:00Z')
            card=snapshot(tmp,health=False,cost_mode='actual',platform='devin')['by_model'][0]
            self.assertEqual(card['model'],'swe-2')
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],3.15,places=6)

    def test_swe_lightning_speed_tiers_stay_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed('s2l','devin','swe-2-max-lightning',tmp,at='2026-12-15T00:00Z')
            seed('s21l','devin','swe-2-1-max-lightning',tmp,at='2026-12-15T00:00Z')
            by_model={m['model']:m for m in snapshot(tmp,health=False,cost_mode='actual',platform='devin')['by_model']}
            self.assertEqual(set(by_model),{'swe-2-lightning','swe-2-1-lightning'})
            self.assertTrue(by_model['swe-2-lightning']['priced'])
            self.assertAlmostEqual(by_model['swe-2-lightning']['cost_actual_usd'],0.525,places=6)
            self.assertTrue(by_model['swe-2-1-lightning']['priced'])
            self.assertAlmostEqual(by_model['swe-2-1-lightning']['cost_actual_usd'],5.25,places=6)
            detail=snapshot(tmp,health=False,cost_mode='actual',platform='devin',model='swe-2-lightning')
            self.assertEqual(detail['recent'][0]['reasoning_effort'],'max')
            self.assertEqual(request_detail(tmp,'s2l')['request']['original_model'],'swe-2-max-lightning')
            self.assertEqual(ledger_model(tmp,'s2l'),'swe-2-max-lightning')
            self.assertEqual(ledger_model(tmp,'s21l'),'swe-2-1-max-lightning')

    def test_swe_price_for_exact_identities_and_unpriced_neighbours(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ('actual','official'):
                with self.subTest(mode=mode):
                    self.assertEqual(prices.price_for('swe-2-1-xhigh',state_dir=tmp,mode=mode)['match'],'swe-2-1')
                    self.assertEqual(prices.price_for('swe-2.1',state_dir=tmp,mode=mode)['match'],'swe-2-1')
                    self.assertEqual(prices.price_for('swe-2-1-low-lightning',state_dir=tmp,mode=mode)['match'],'swe-2-1-lightning')
                    for model in ('swe-2-flash-medium','swe-2-flash','swe-1-7','compactor'):
                        with self.subTest(model=model,mode=mode):
                            self.assertIsNone(prices.price_for(model,state_dir=tmp,mode=mode))

    def test_fable_fast_speed_candidate_regression(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(prices.price_for('claude-fable-5-2-xhigh-fast',state_dir=tmp)['input'],16)
            seed('fable-fast','devin','claude-fable-5-2-xhigh-fast',tmp)
            by_model={m['model']:m for m in snapshot(tmp,health=False,cost_mode='actual',platform='devin')['by_model']}
            self.assertEqual(set(by_model),{'claude-fable-5-2-fast'})
            self.assertTrue(by_model['claude-fable-5-2-fast']['priced'])

    def test_router_channel_prefixes_official_and_actual_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            hunyuan=prices.price_for('chun/Hunyuan3',platform='router',mode='official',state_dir=tmp)
            self.assertEqual(hunyuan['input'],0.132)
            self.assertEqual(prices.price_for('Hunyuan3',platform='router',mode='official',state_dir=tmp)['input'],0.132)
            longcat=prices.price_for('chun/Longcat-2.5',platform='router',mode='official',state_dir=tmp)
            self.assertEqual(longcat['input'],0.3)
            self.assertEqual(longcat['cache_read'],0.006)
            for model in ('chun/Hunyuan3','Hunyuan3','chun/Longcat-2.5'):
                rule=prices.price_for(model,platform='router',mode='actual',state_dir=tmp)
                self.assertTrue(prices.is_free(rule))
                self.assertEqual((rule['input'],rule['output']),(0.0,0.0))

            seed('router-longcat','router','chun/Longcat-2.5',tmp)
            official=snapshot(tmp,health=False,cost_mode='official')
            card={m['model']:m for m in official['by_model']}['chun/Longcat-2.5']
            self.assertTrue(card['priced'])
            self.assertAlmostEqual(card['cost_actual_usd'],0.273,places=6)
            self.assertNotIn('chun/Longcat-2.5',official['unpriced_models'])
            actual=snapshot(tmp,health=False,cost_mode='actual')
            actual_card={m['model']:m for m in actual['by_model']}['chun/Longcat-2.5']
            self.assertTrue(actual_card['free'])
            self.assertEqual(actual_card['cost_actual_usd'],0.0)

    def test_unpriced_models_stay_unpriced_not_free_in_official_snapshot(self):
        rows=(
            ('u-deepai','deepai','deepai-cyber'),
            ('u-glyph','router','glyph-cluster'),
            ('u-compactor','devin','compactor'),
            ('u-agy','antigravity','antigravity-unknown'),
            ('u-qwen','router','qwen14b'),
            ('u-minicpm','router','MiniCPM5-2B'),
            ('u-gemini','router','gemini-web/gemini-pro'),
            ('u-gpt','router','gpt-flash'),
            ('u-probe','router','probe-mantle-oss'),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for rid,platform,model in rows:
                seed(rid,platform,model,tmp)
            result=snapshot(tmp,health=False,cost_mode='official')
            by_model={m['model']:m for m in result['by_model']}
            for rid,platform,model in rows:
                with self.subTest(model=model):
                    self.assertIn(model,result['unpriced_models'])
                    self.assertFalse(by_model[model]['priced'])
                    self.assertEqual(by_model[model]['cost_actual_usd'],0.0)
                    self.assertFalse(by_model[model]['free'])


if __name__=='__main__':unittest.main()
