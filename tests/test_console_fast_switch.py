"""Strict numerical parity, cache invalidation, frontend caching, and switch speed tests."""
import datetime
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import console_data as cd
import console_quota as cq
import prices
from console.app import PAGE, make_server
from token_stats import save, save_comparison


def reference_snapshot(state, period='all', platform='all', now=None, health=True, model=None, day=None, cost_mode=None):
    """Exact pre-optimization full-scan implementation for strict field-by-field parity checks."""
    state = Path(state)
    now = time.time() if now is None else now
    mode = prices.load_mode(state) if cost_mode is None else prices.normalize_mode(cost_mode)
    if period not in ('all', 'today', 'week', 'month'):
        raise ValueError('Unknown period')
    today = datetime.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    since = {'all': 0, 'today': today, 'week': now - 7 * 86400, 'month': now - 30 * 86400}[period]
    day_start = day_end = None
    if day:
        fmt = '%Y-%m' if len(day) == 7 else '%Y-%m-%d'
        datetime.datetime.strptime(day, fmt)
        if len(day) == 7:
            y, m = int(day[:4]), int(day[5:7])
            day_start = datetime.datetime(y, m, 1).timestamp()
            day_end = datetime.datetime(y + 1, 1, 1).timestamp() if m == 12 else datetime.datetime(y, m + 1, 1).timestamp()
        else:
            d = datetime.date(int(day[:4]), int(day[5:7]), int(day[8:10]))
            nxt = d + datetime.timedelta(days=1)
            day_start = datetime.datetime(d.year, d.month, d.day).timestamp()
            day_end = datetime.datetime(nxt.year, nxt.month, nxt.day).timestamp()
    rows = []
    comparisons = []
    db = state / 'tokens.sqlite3'
    if db.exists():
        with sqlite3.connect('file:' + str(db) + '?mode=ro', uri=True, timeout=2) as c:
            c.row_factory = sqlite3.Row
            c.execute('BEGIN')
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'turns' in tables:
                where = "platform<>'generic'"
                params = []
                if day_start is not None:
                    where += ' AND at>=? AND at<?'
                    params = [day_start, day_end]
                rows = [dict(r) for r in c.execute('SELECT * FROM turns WHERE ' + where + ' ORDER BY at DESC', params)]
                timing = {r['id']: dict(r) for r in c.execute('SELECT * FROM request_timings')} if 'request_timings' in tables else {}
                for r in rows:
                    if 'ready' not in r:
                        r['ready'] = r['sent']
                    r.update({k: v for k, v in timing.get(r['id'], {}).items() if k != 'id'})
            if 'comparisons' in tables:
                comparisons = [dict(r) for r in c.execute('SELECT * FROM comparisons')]
    for r in rows:
        cd.display_platform(r)
    rules = prices.load_rules(state, mode)
    rules = {name: prices.price_for(name, rules, mode=mode) for name in {str(r.get('model') or '').lower() for r in rows}}
    for r in rows:
        if 'model' not in r:
            r['model'] = None
        r['status'] = (
            'blocked' if not r.get('ready')
            else 'prepared' if not r['sent']
            else 'pending' if r.get('exit_code') is None
            else 'success' if r['exit_code'] == 0
            else 'failed'
        )
        speed = cd.row_speed(r)
        r['output_tps'] = round(speed[0] * 1000 / speed[1], 1) if speed else None
        if r.get('before_est') is None and r.get('after_est') is None:
            r['saved_estimated'] = None
        else:
            r['saved_estimated'] = (r.get('before_est') or 0) - (r.get('after_est') or 0)
        if r['sent']:
            rule = prices.price_for(r.get('model'), rules, platform=r.get('pricing_platform', r.get('platform')), mode=mode)
            r['_rule'] = rule
            if r.get('actual_input') is not None:
                bd = prices.row_cost_breakdown(
                    r.get('model'), r.get('actual_input'), r.get('actual_output'), r.get('cached'), rules,
                    cache_creation=r.get('cache_creation'),
                    platform=r.get('pricing_platform', r.get('platform')),
                    rule=rule, mode=mode, at=r.get('at'),
                )
                r['_cost'], r['_no_cache_cost'], r['_cache_saved'] = bd if bd is not None else (None, None, None)
    platforms = sorted({r['platform'] for r in rows})
    if platform != 'all':
        rows = [r for r in rows if r['platform'] == platform]
    day_recent = None
    day_total = None
    if day:
        day_total = len(rows)
        day_recent = cd.public_rows(rows[:300])
    chart_rows = {row['id']: row for row in rows}
    series = {}
    for r in (x for x in rows if x['sent']):
        sday = datetime.datetime.fromtimestamp(r['at']).date().isoformat()
        bucket = series.setdefault(sday, {'tokens': 0, 'cost': 0.0, 'cached': 0, 'input': 0})
        bucket['tokens'] += (r.get('actual_input') or 0) + (r.get('actual_output') or 0)
        if r.get('actual_input') is not None:
            bucket['input'] += r.get('actual_input') or 0
            bucket['cached'] += min(r.get('cached') or 0, r.get('actual_input') or 0)
            cost = r.get('_cost')
            if cost:
                bucket['cost'] += cost
    if period != 'all':
        rows = [r for r in rows if r['at'] >= since]
    display_names = {r['platform'] for r in rows}
    comparisons = [
        {**c, 'platform': 'router' if c['platform'] == 'zcode' and 'zcode' not in display_names and 'router' in display_names else c['platform']}
        for c in comparisons
    ]
    ab_tokens, ab_pairs, ab_baseline = cd.ab_by_platform(comparisons)
    groups = []
    platform_rows = {}
    for r in rows:
        platform_rows.setdefault(r['platform'], []).append(r)
    for name, subset in sorted(platform_rows.items()):
        saved = ab_tokens.get(name, 0)
        base = ab_baseline.get(name, 0)
        groups.append({
            'platform': name,
            **cd.summarize(subset),
            **cd.usage_breakdown(subset),
            **cd.group_costs(subset, rules, mode),
            'ab_saved_tokens': saved,
            'ab_pairs': ab_pairs.get(name, 0),
            'ab_reduction_pct': round(100 * saved / base, 2) if base else None,
            'ab_saved_usd': cd.savings_money(subset, saved, rules, mode) if ab_pairs.get(name) else None,
        })
    before = cd.number_sum(comparisons, 'baseline_input')
    after = cd.number_sum(comparisons, 'filtered_input')
    if model is not None:
        rows = [r for r in rows if r.get('model') == model]
        recent = cd.public_rows(rows[:500])
        memory = workbench = audit = tasks_view = None
    elif day:
        recent = cd.public_rows(rows[:300])
        memory = workbench = audit = tasks_view = None
    else:
        recent = cd.public_rows(rows[:300])
        memory = cd.project_rows()
        tasks_view = cd.gate_tasks(state)
        workbench = cd.merge_workbench_roots(memory['rows'], state, tasks_view)
        audit = cd.credential_audit(state)
    bills = cd.backboard_billing(state, platform, max(since, day_start or 0), day_end, model, mode)
    all_bills = cd.backboard_billing(state, platform, day_start or 0, day_end, None, mode)
    summary = {**cd.summarize(rows), **cd.usage_breakdown(rows), **cd.group_costs(rows, rules, mode)}
    summary = cd.merge_backboard_totals(summary, rows, bills, mode)
    models = cd.model_rows(rows, rules, mode)
    group_bills = cd.backboard_billing(state, platform, max(since, day_start or 0), day_end, None, mode)
    router = next((group for group in groups if group['platform'] == 'router'), None)
    if group_bills and router is None:
        router = {
            'platform': 'router',
            **cd.summarize([]),
            **cd.usage_breakdown([]),
            **cd.group_costs([], rules, mode),
            'ab_saved_tokens': 0,
            'ab_pairs': 0,
            'ab_reduction_pct': None,
            'ab_saved_usd': None,
        }
        groups.append(router)
        if 'router' not in platforms:
            platforms.append('router')
    if router is not None:
        cd.merge_backboard_totals(router, platform_rows.get('router', []), group_bills, mode)
    for name in {bill['model'] for bill in bills}:
        model_bills = [bill for bill in bills if bill['model'] == name]
        item = next((item for item in models if item['platform'] == 'router' and item['model'] == name), None)
        if item is None:
            item = {
                'platform': 'router', 'model': name, 'requests': 0, 'measured_requests': 0,
                'before_est': 0, 'after_est': 0, 'actual_input': 0, 'actual_output': 0,
                'cached': 0, 'uncached_input': 0, 'cache_write': 0, 'cache_tokens': 0,
                'cache_hit_pct': None, 'sources': ['router'], 'price_sources': [], 'original_models': [name],
                **cd.group_costs([], rules, mode), **cd.speed_stats([]),
            }
            models.append(item)
        cd.merge_backboard_totals(item, rows, model_bills, mode, model_totals=True)
    for bill in all_bills:
        bucket = series.setdefault(bill['date'], {'tokens': 0, 'cost': 0.0, 'cached': 0, 'input': 0})
        covered = [chart_rows[rid] for rid in bill['covered_ids'] if rid in chart_rows]
        bucket['tokens'] += bill['tokens'] - cd.number_sum(covered, 'actual_input') - cd.number_sum(covered, 'actual_output')
        bucket['input'] += bill['input_tokens'] - cd.number_sum(covered, 'actual_input')
        bucket['cached'] += bill['cached_tokens'] - cd.number_sum(covered, 'cached')
        bucket['cost'] += (bill['cost'] or 0) - sum(row.get('_cost') or 0 for row in covered)
    return {
        'updated_at': now,
        'service': cd.service_status(state) if health else 'offline',
        'state_dir': str(state),
        'period': period,
        'platform': platform,
        'platforms': platforms,
        'cost_mode': mode,
        'summary': summary,
        'by_platform': groups,
        'by_model': models,
        'unpriced_models': sorted({r['model'] for r in rows if r['sent'] and r.get('model') and r.get('_rule') is None}),
        'prices_file': str(prices.config_path(state)),
        'recent': recent,
        'day_recent': day_recent,
        'day_total': day_total,
        'series': [
            {
                'day': sday,
                'tokens': b['tokens'],
                'cost': round(b['cost'], 4),
                'cached': b['cached'],
                'input': b['input'],
                'hitrate': round(100 * b['cached'] / b['input'], 2) if b['input'] else None,
            }
            for sday, b in sorted(series.items())
        ],
        'workbench': workbench,
        'workbench_error': memory['error'] if memory else None,
        'audit': audit,
        'gate_tasks': tasks_view,
        'global_ab': {
            'pairs': len(comparisons),
            'before': before,
            'after': after,
            'saved': before - after,
            'reduction_pct': round(100 * (before - after) / before, 2) if before else None,
        },
        'logs': {'service': cd.safe_log(state, 'service.log'), 'metrics': cd.safe_log(state, 'metrics.jsonl')},
    }


def _populate_rich_ledger(state_dir, now, count=1200, seed=42):
    rng = random.Random(seed)
    db = Path(state_dir) / 'tokens.sqlite3'
    conn = sqlite3.connect(db)
    conn.execute(
        'CREATE TABLE turns (id TEXT PRIMARY KEY, at REAL, platform TEXT, sent INTEGER, '
        'before_est INTEGER, after_est INTEGER, jev_est INTEGER, actual_input INTEGER, '
        'actual_output INTEGER, cached INTEGER, exit_code INTEGER, ready INTEGER, '
        'jev_actual_input INTEGER, jev_actual_output INTEGER, model TEXT, cache_creation INTEGER, '
        'duration_ms REAL, provider_id TEXT, account TEXT)'
    )
    conn.execute(
        'CREATE TABLE request_timings (id TEXT PRIMARY KEY, endpoint TEXT, prepare_ms REAL, '
        'upstream_headers_ms REAL, first_response_byte_ms REAL, upstream_total_ms REAL, '
        'total_ms REAL, upstream_status INTEGER, stream_completed INTEGER)'
    )
    conn.execute(
        'CREATE TABLE comparisons (id TEXT PRIMARY KEY, platform TEXT, baseline_input INTEGER, filtered_input INTEGER)'
    )
    specs = [
        ('claude', 'claude-opus-5-5', None, 'a@claude.test'),
        ('claude', 'claude-sonnet-5-5', None, 'b@claude.test'),
        ('anthropic', 'claude-haiku-5-5', None, None),
        ('claude', 'nvidia/nemotron-3:free', None, None),
        ('codex', 'gpt-6.1-sol', None, 'a@codex.test'),
        ('codex', 'gpt-6.2-terra', None, 'b@codex.test'),
        ('openai', 'gpt-6-luna', None, None),
        ('zcode', 'GLM-5.3-Flash', 'account:zai-start-plan', None),
        ('zcode', 'GLM-5.3', 'local-model-router', None),
        ('router', 'backboard/claude-opus-5-5', 'local-model-router', None),
        ('router', 'deepseek-v4-flash', None, None),
        ('antigravity', 'Gemini 4 Neon (High)', None, None),
        ('antigravity', 'gemini-4-argon-tiered', None, None),
        ('antigravity', 'gemini-pro-orchestrator-neon', None, None),
        ('antigravity', 'antigravity-unknown', None, None),
        ('devin', 'swe-2-max-lightning', None, None),
        ('deepai', 'gpt-6.1-sol', 'codex', None),
        ('deepai', 'claude-opus-5-5', 'cursor', None),
        ('deepai', 'claude-sonnet-5-5', 'direct', None),
        ('generic', 'ignored-model', None, None),
        ('claude', None, None, None),
    ]
    rows = []
    timings = []
    covered_id = None
    for i in range(count):
        plat, model, prov, acct = rng.choice(specs)
        # Cluster timestamps across today, 7d boundary, 30d boundary, and 45d history
        if i % 10 == 0:
            at = now - rng.uniform(60, 3600 * 6)
        elif i % 10 == 1:
            at = now - 7 * 86400 + rng.uniform(-1800, 1800)
        elif i % 10 == 2:
            at = now - 30 * 86400 + rng.uniform(-1800, 1800)
        else:
            at = now - rng.uniform(0, 45 * 86400)
        sent = 0 if i % 29 == 0 else 1
        ready = 0 if i % 43 == 0 else (1 if sent else 1)
        code = None if (sent and i % 37 == 0) else (502 if (sent and i % 23 == 0) else 0)
        before_est = rng.randint(500, 50000) if i % 3 == 0 else None
        after_est = rng.randint(100, before_est) if before_est is not None else None
        if sent and i % 17 != 0:
            actual_input = rng.randint(1000, 350000) if model == 'gpt-6.2-terra' else rng.randint(200, 80000)
            actual_output = rng.randint(0, 4000)
            cached = rng.randint(0, actual_input)
            cwrite = rng.randint(0, max(0, actual_input - cached)) if plat in ('claude', 'anthropic') else 0
        else:
            actual_input = actual_output = cached = cwrite = None
        dur = round(rng.uniform(120, 8000), 1) if (sent and i % 2 == 0) else None
        jev_in = rng.randint(10, 500) if i % 11 == 0 else None
        jev_out = rng.randint(5, 100) if jev_in is not None else None
        rid = f'r-{i:06d}'
        if plat == 'router' and model == 'backboard/claude-opus-5-5' and sent and actual_input and covered_id is None:
            covered_id = rid
            at = now - 3600
        rows.append((
            rid, at, plat, sent, before_est, after_est, 0, actual_input, actual_output,
            cached, code, ready, jev_in, jev_out, model, cwrite, dur, prov, acct,
        ))
        if i % 15 == 0:
            timings.append((rid, '/v1/messages', 2.0, 50.0, 120.0, 800.0, 810.0, 200, 1))
    conn.executemany('INSERT INTO turns VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
    conn.executemany('INSERT INTO request_timings VALUES (?,?,?,?,?,?,?,?,?)', timings)
    conn.executemany(
        'INSERT INTO comparisons VALUES (?,?,?,?)',
        [('ab1', 'claude', 100000, 45000), ('ab2', 'zcode', 80000, 32000), ('ab3', 'codex', 60000, 25000)],
    )
    conn.commit()
    conn.close()
    if covered_id:
        bill_date = datetime.datetime.fromtimestamp(now - 3600).date().isoformat()
        bill = {
            'date': bill_date, 'model': 'backboard/claude-opus-5-5', 'usd': 9.5, 'requests': 1,
            'tokens': 5100000, 'input_tokens': 5000000, 'output_tokens': 100000,
            'cached_tokens': 4000000, 'cache_creation_tokens': 0, 'covered_ids': [covered_id],
        }
        (Path(state_dir) / 'backboard-billing.json').write_text(json.dumps([bill]))


class FastSwitchConsistencyAndPerfTests(unittest.TestCase):
    def test_exact_field_parity_across_all_platforms_periods_modes_and_drilldowns(self):
        fixed_now = datetime.datetime(2026, 12, 4, 15, 30, 0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            _populate_rich_ledger(tmp, fixed_now, count=900, seed=101)
            base = reference_snapshot(tmp, 'all', 'all', now=fixed_now, health=False, cost_mode='actual')
            platforms = ['all'] + list(base['platforms'])
            periods = ('all', 'today', 'week', 'month')

            for mode in ('actual', 'official'):
                for plat in platforms:
                    for period in periods:
                        expected = reference_snapshot(tmp, period, plat, now=fixed_now, health=False, cost_mode=mode)
                        actual = cd.snapshot(tmp, period, plat, now=fixed_now, health=False, cost_mode=mode)
                        self.assertEqual(actual, expected, f'Mismatch for mode={mode} plat={plat} period={period}')

            # Model drill-down parity
            sample_model = base['by_model'][0]['model']
            for plat in ('all', base['by_model'][0]['platform']):
                for period in ('all', 'week'):
                    self.assertEqual(
                        cd.snapshot(tmp, period, plat, now=fixed_now, health=False, model=sample_model, cost_mode='actual'),
                        reference_snapshot(tmp, period, plat, now=fixed_now, health=False, model=sample_model, cost_mode='actual'),
                    )

            # Day and month drill-down parity
            sample_day = base['series'][-1]['day']
            sample_month = sample_day[:7]
            for dval in (sample_day, sample_month):
                for plat in ('all', 'claude'):
                    self.assertEqual(
                        cd.snapshot(tmp, 'today', plat, now=fixed_now, health=False, day=dval, cost_mode='actual'),
                        reference_snapshot(tmp, 'today', plat, now=fixed_now, health=False, day=dval, cost_mode='actual'),
                    )

    def test_cache_invalidation_on_insert_update_delete_wal_and_config_changes(self):
        fixed_now = datetime.datetime(2026, 12, 4, 16, 0, 0).timestamp()
        for journal_mode in ('DELETE', 'WAL'):
            with self.subTest(journal_mode=journal_mode), tempfile.TemporaryDirectory() as tmp:
                state = Path(tmp)
                db = state / 'tokens.sqlite3'
                with sqlite3.connect(db) as c:
                    c.execute(f'PRAGMA journal_mode={journal_mode}')
                save('t1', 'claude', {'baseline_tokens_estimated': 100, 'final_tokens_estimated': 50},
                     True, {'input_tokens': 1000, 'output_tokens': 200}, state, exit_code=0, model='claude-sonnet-5-5')
                with sqlite3.connect(db) as c:
                    c.execute('UPDATE turns SET at=? WHERE id=?', (fixed_now - 60, 't1'))

                s1 = cd.snapshot(state, 'all', 'all', now=fixed_now, health=False)
                self.assertEqual(s1['summary']['requests'], 1)
                self.assertEqual(s1['summary']['input_tokens'], 1000)
                v1 = cd.stats_version_token(state, 'actual')

                # 1. INSERT new turn -> immediate invalidation, never returns stale count
                save('t2', 'codex', {'baseline_tokens_estimated': 200, 'final_tokens_estimated': 80},
                     True, {'input_tokens': 5000, 'output_tokens': 500}, state, exit_code=0, model='gpt-6.1-sol')
                with sqlite3.connect(db) as c:
                    c.execute('UPDATE turns SET at=? WHERE id=?', (fixed_now - 30, 't2'))
                s2 = cd.snapshot(state, 'all', 'all', now=fixed_now, health=False)
                self.assertEqual(s2['summary']['requests'], 2)
                self.assertEqual(s2['summary']['input_tokens'], 6000)
                self.assertIn('codex', s2['platforms'])
                v2 = cd.stats_version_token(state, 'actual')
                self.assertNotEqual(v1, v2)

                # 2. In-place UPDATE (same COUNT(*) and same MAX(rowid)!) -> immediate invalidation
                with sqlite3.connect(db) as c:
                    c.execute('UPDATE turns SET actual_input=9999 WHERE id=?', ('t2',))
                s3 = cd.snapshot(state, 'all', 'all', now=fixed_now, health=False)
                self.assertEqual(s3['summary']['input_tokens'], 10999)

                # 3. DELETE row -> immediate invalidation
                with sqlite3.connect(db) as c:
                    c.execute('DELETE FROM turns WHERE id=?', ('t2',))
                s4 = cd.snapshot(state, 'all', 'all', now=fixed_now, health=False)
                self.assertEqual(s4['summary']['requests'], 1)
                self.assertEqual(s4['summary']['input_tokens'], 1000)

                # 4. prices.json modification -> immediate invalidation
                (state / 'prices.json').write_text(json.dumps({
                    'rules': [{'match': 'claude-sonnet-5-5', 'input': 100.0, 'output': 200.0}]
                }))
                s5 = cd.snapshot(state, 'all', 'all', now=fixed_now, health=False)
                self.assertAlmostEqual(s5['summary']['cost_actual_usd'], 0.14, places=6)

    def test_quota_usage_consistency_and_invalidation(self):
        fixed_now = datetime.datetime(2026, 12, 4, 16, 0, 0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            _populate_rich_ledger(state, fixed_now, count=600, seed=77)
            q_cached = cq.Quotas(state, ledger=state / 'tokens.sqlite3', clock=lambda: fixed_now, readers={})
            q_cached.states['codex']['windows'] = [{'window': 'weekly', 'remaining': 50, 'resets_at': fixed_now + 86400}]
            q_cached.states['claude']['windows'] = [{'window': 'weekly', 'remaining': 50, 'resets_at': fixed_now + 86400}]
            try:
                for plat in ('codex', 'claude'):
                    for rng_name in ('all', 'day', 'week', 'month', 'year'):
                        for tier in ('5h', 'week'):
                            first = q_cached.usage(plat, 'all', rng_name, tier)
                            second = q_cached.usage(plat, 'all', rng_name, tier)
                            self.assertEqual(first, second)
                # Insert a new attributed turn and verify immediate invalidation
                before = q_cached.usage('codex', 'all', 'all', '5h')
                before_tokens = sum(w['tokens'] for w in before['windows'])
                with sqlite3.connect(state / 'tokens.sqlite3') as c:
                    c.execute(
                        'INSERT INTO turns (id, at, platform, sent, actual_input, actual_output, cached, cache_creation, model, account) '
                        'VALUES (?,?,?,?,?,?,?,?,?,?)',
                        ('new-q-row', fixed_now - 10, 'codex', 1, 12345, 655, 0, 0, 'gpt-6.1-sol', 'a@codex.test'),
                    )
                after = q_cached.usage('codex', 'all', 'all', '5h')
                after_tokens = sum(w['tokens'] for w in after['windows'])
                self.assertEqual(after_tokens, before_tokens + 13000)
            finally:
                q_cached.close()

    def test_http_stats_version_header_and_client_cache_abort_prefetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            save('h1', 'claude', {'baseline_tokens_estimated': 100, 'final_tokens_estimated': 50},
                 True, {'input_tokens': 1000, 'output_tokens': 100}, tmp, exit_code=0, model='claude-sonnet-5-5')
            server = make_server(0, tmp)
            threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()
            base = f'http://127.0.0.1:{server.server_port}/{server.local_token}'
            try:
                with urllib.request.urlopen(base + '/v1/stats?period=all&platform=all', timeout=5) as r:
                    ver1 = r.headers.get('X-Stats-Version')
                    d1 = json.load(r)
                self.assertTrue(ver1 and len(ver1) == 16)
                self.assertEqual(d1['summary']['requests'], 1)
                save('h2', 'codex', {'baseline_tokens_estimated': 100, 'final_tokens_estimated': 50},
                     True, {'input_tokens': 2000, 'output_tokens': 200}, tmp, exit_code=0, model='gpt-6.1-sol')
                with urllib.request.urlopen(base + '/v1/stats?period=all&platform=codex', timeout=5) as r:
                    ver2 = r.headers.get('X-Stats-Version')
                    d2 = json.load(r)
                self.assertNotEqual(ver1, ver2)
                self.assertEqual(d2['summary']['requests'], 1)
            finally:
                server.shutdown()
                server.server_close()

        # Verify client-side JS cache hit, version invalidation, and rapid-switch AbortController in Node
        if not shutil.which('node'):
            self.skipTest('Node unavailable')
        refresh_js = PAGE[PAGE.index('let refreshController='):PAGE.index('function showReconnect(')]
        script = r'''
const assert=require('node:assert/strict');
global.document={hidden:false};
const nodes={period:{value:'all'},platform:{value:'all'},refresh:{getAttribute:()=>null,setAttribute(){},removeAttribute(){}},banner:{style:{}},'refresh-note':{dataset:{}}};
const $=id=>nodes[id],T=s=>s,LOCALE=()=>'en',modelDetail={key:''};
let curView='overview',costMode='actual';
const platItems=[{v:'all',l:'All'},{v:'claude',l:'Claude'},{v:'codex',l:'Codex'}];
const rendered=[],fetched=[];
function render(d){rendered.push(d.period+'|'+d.platform+'|'+d.v);}
function schedule(){}
function showReconnect(){throw Error('unexpected');}
let serverVer='v1';
global.fetch=async(url,opts)=>{
  fetched.push({url,signal:opts&&opts.signal});
  const p=new URLSearchParams(url.split('?')[1]);
  return {ok:true,status:200,headers:{get:k=>k==='X-Stats-Version'?serverVer:null},
          json:async()=>({period:p.get('period'),platform:p.get('platform'),cost_mode:costMode,updated_at:Date.now()/1000,v:serverVer})};
};
''' + refresh_js + r'''
(async()=>{
  // 1. Cold filter switch fetches and populates cache
  await refresh({fromFilter:true});
  assert.equal(fetched.length,1);
  assert.equal(rendered[rendered.length-1],'all|all|v1');
  // 2. Switch to claude -> fetches claude
  nodes.platform.value='claude';
  await refresh({fromFilter:true});
  assert.equal(fetched.length,2);
  // 3. Switch back to all within fresh window -> 0 network calls, instant cache render!
  nodes.platform.value='all';
  await refresh({fromFilter:true});
  assert.equal(fetched.length,2);
  assert.equal(rendered[rendered.length-1],'all|all|v1');
  // 4. Backend version moves -> automatic poll clears stale cache so next switch fetches v2
  serverVer='v2';
  await refresh({automatic:true});
  assert.equal(statsClientVersion,'v2');
  nodes.platform.value='claude';
  await refresh({fromFilter:true});
  assert.equal(rendered[rendered.length-1],'all|claude|v2');
  // 5. Adjacent prefetch warms unvisited period/platform in background
  await new Promise(r=>setTimeout(r,130));
  assert.ok(statsReadCache('today','claude'), 'adjacent period should be prefetched');
  assert.ok(statsReadCache('all','codex'), 'adjacent platform should be prefetched');
  // 6. Rapid concurrent switches abort stale in-flight requests and ignore late responses
  const pending=[];
  global.fetch=(url,opts)=>new Promise(resolve=>pending.push({url,opts,resolve}));
  statsClientCache.clear();
  nodes.period.value='week';nodes.platform.value='codex';
  const p1=refresh({fromFilter:true});
  nodes.period.value='month';nodes.platform.value='claude';
  const p2=refresh({fromFilter:true});
  assert.equal(pending[0].opts.signal.aborted,true);
  pending[1].resolve({ok:true,status:200,headers:{get:()=>'v2'},json:async()=>({period:'month',platform:'claude',cost_mode:'actual',updated_at:2,v:'v2'})});
  await p2;
  pending[0].resolve({ok:true,status:200,headers:{get:()=>'v2'},json:async()=>({period:'week',platform:'codex',cost_mode:'actual',updated_at:1,v:'v2'})});
  await p1;
  assert.equal(rendered[rendered.length-1],'month|claude|v2');
  statsCancelPrefetch();
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
        res = subprocess.run(['node'], input=script, capture_output=True, text=True, timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_switch_performance_before_vs_after(self):
        fixed_now = datetime.datetime(2026, 12, 4, 17, 0, 0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            _populate_rich_ledger(tmp, fixed_now, count=10000, seed=2026)
            first = cd.snapshot(tmp, 'all', 'all', now=fixed_now, health=False, cost_mode='actual')
            platforms = ['all'] + list(first['platforms'])
            periods = ('all', 'today', 'week', 'month')

            # Measure reference (unoptimized) over representative subset (all platforms x 2 periods)
            ref_times = []
            for plat in platforms[:4]:
                for per in ('all', 'week'):
                    t0 = time.perf_counter()
                    reference_snapshot(tmp, per, plat, now=fixed_now, health=False, cost_mode='actual')
                    ref_times.append((time.perf_counter() - t0) * 1000.0)

            # Measure optimized snapshot() cold & warm across ALL platforms x ALL periods
            opt_cold = []
            for plat in platforms:
                for per in periods:
                    t0 = time.perf_counter()
                    cd.snapshot(tmp, per, plat, now=fixed_now, health=False, cost_mode='actual')
                    opt_cold.append((time.perf_counter() - t0) * 1000.0)
            opt_warm = []
            for plat in platforms:
                for per in periods:
                    t0 = time.perf_counter()
                    cd.snapshot(tmp, per, plat, now=fixed_now, health=False, cost_mode='actual')
                    opt_warm.append((time.perf_counter() - t0) * 1000.0)

            # Measure snapshot_cached() hot sweep
            cd._snapshot_cache.clear()
            for plat in platforms:
                for per in periods:
                    cd.snapshot_cached(tmp, per, plat)
            cached_hot = []
            for plat in platforms:
                for per in periods:
                    t0 = time.perf_counter()
                    cd.snapshot_cached(tmp, per, plat)
                    cached_hot.append((time.perf_counter() - t0) * 1000.0)

            ref_p50 = statistics.median(ref_times)
            cold_p50 = statistics.median(opt_cold)
            warm_p50 = statistics.median(opt_warm)
            hot_p50 = statistics.median(cached_hot)
            print(
                f'\n[Perf 10k rows] Ref p50={ref_p50:.2f}ms | '
                f'Opt cold p50={cold_p50:.3f}ms ({ref_p50 / max(cold_p50, 1e-6):.0f}x) | '
                f'Opt warm p50={warm_p50:.3f}ms ({ref_p50 / max(warm_p50, 1e-6):.0f}x) | '
                f'Cached hot p50={hot_p50:.4f}ms ({ref_p50 / max(hot_p50, 1e-6):.0f}x)'
            )
            self.assertLess(warm_p50, 5.0)
            self.assertLess(hot_p50, 1.0)
            self.assertGreater(ref_p50 / max(warm_p50, 1e-6), 50.0)

    def test_startup_prewarm_and_stats_bundle_make_first_switch_sub_5ms(self):
        import gzip
        fixed_now = datetime.datetime(2026, 12, 4, 19, 0, 0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            _populate_rich_ledger(tmp, fixed_now, count=6000, seed=1818)
            cd._LEDGER_INDEX_CACHE.clear()
            cd._snapshot_cache.clear()
            server = make_server(0, tmp, launch_schedules=False, prewarm=True)
            threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()
            base = f'http://127.0.0.1:{server.server_port}/{server.local_token}'
            try:
                self.assertTrue(server._prewarm_done.wait(timeout=15.0), 'Startup prewarm did not finish in time')
                # Verify _LedgerIndex and _snapshot_cache are already hot before any user request arrives
                self.assertTrue(any(k[0] == str(Path(tmp)) for k in cd._LEDGER_INDEX_CACHE))
                cached_keys = [k for k in cd._snapshot_cache if k[0] == str(Path(tmp))]
                self.assertGreaterEqual(len(cached_keys), 4 * 5)

                # First-ever snapshot_cached() switch (never called by client) must be < 0.5ms
                first_cached_ms = []
                for period, plat in (('today', 'all'), ('week', 'claude'), ('month', 'codex'), ('all', 'antigravity')):
                    t0 = time.perf_counter()
                    snap = cd.snapshot_cached(tmp, period, plat)
                    first_cached_ms.append((time.perf_counter() - t0) * 1000.0)
                    self.assertEqual(snap['period'], period)
                    self.assertEqual(snap['platform'], plat)
                self.assertLess(max(first_cached_ms), 0.5, f'Expected <0.5ms cache hit, got {first_cached_ms}')

                # First-ever HTTP switches to non-default period/platform must be < 5ms
                first_http_ms = []
                # Warm TCP/Python urllib handler once on health endpoint (not stats)
                with urllib.request.urlopen(base + '/v1/console/health', timeout=5) as r:
                    self.assertEqual(r.status, 200)
                for period, plat in (('today', 'all'), ('week', 'claude'), ('month', 'codex'), ('all', 'devin')):
                    t0 = time.perf_counter()
                    with urllib.request.urlopen(f'{base}/v1/stats?period={period}&platform={plat}', timeout=5) as r:
                        body = json.load(r)
                    elapsed = (time.perf_counter() - t0) * 1000.0
                    first_http_ms.append(elapsed)
                    self.assertEqual(body['period'], period)
                    self.assertEqual(body['platform'], plat)
                self.assertLess(statistics.median(first_http_ms), 5.0, f'First HTTP switch p50 >= 5ms: {first_http_ms}')

                # /v1/stats_bundle parity (plain + gzip) with /v1/stats
                with urllib.request.urlopen(base + '/v1/stats_bundle', timeout=5) as r:
                    bundle_ver = r.headers.get('X-Stats-Version')
                    bundle = json.load(r)
                req_gz = urllib.request.Request(base + '/v1/stats_bundle', headers={'Accept-Encoding': 'gzip'})
                with urllib.request.urlopen(req_gz, timeout=5) as r:
                    self.assertEqual(r.headers.get('Content-Encoding'), 'gzip')
                    raw_gz = r.read()
                    bundle_gz = json.loads(gzip.decompress(raw_gz).decode('utf-8'))
                self.assertEqual(bundle_gz, bundle)
                self.assertTrue(bundle_ver and len(bundle_ver) == 16)
                self.assertIn('today|all', bundle['items'])
                self.assertIn('week|claude', bundle['items'])
                merged = {**bundle['shared'], **bundle['items']['week|claude']}
                with urllib.request.urlopen(base + '/v1/stats?period=week&platform=claude', timeout=5) as r:
                    direct = json.load(r)
                self.assertEqual(merged, direct)
            finally:
                server.shutdown()
                server.server_close()

    def test_frontend_first_paint_bundle_prefetch_eliminates_first_switch_roundtrip(self):
        if not shutil.which('node'):
            self.skipTest('Node unavailable')
        refresh_js = PAGE[PAGE.index('let refreshController='):PAGE.index('function showReconnect(')]
        script = r'''
const assert=require('node:assert/strict');
global.document={hidden:false};
const nodes={period:{value:'all'},platform:{value:'all'},refresh:{getAttribute:()=>null,setAttribute(){},removeAttribute(){}},banner:{style:{}},'refresh-note':{dataset:{}}};
const $=id=>nodes[id],T=s=>s,LOCALE=()=>'en',modelDetail={key:''};
let curView='overview',costMode='actual';
const platItems=[{v:'all',l:'All'},{v:'claude',l:'Claude'},{v:'codex',l:'Codex'}];
const rendered=[],fetched=[];
function render(d){rendered.push(d.period+'|'+d.platform);}
function schedule(){}
function showReconnect(){throw Error('unexpected');}
global.fetch=async(url,opts)=>{
  fetched.push(url);
  if(url.startsWith('v1/stats_bundle?')){
    const items={};
    for(const p of ['all','today','week','month']){
      for(const pl of ['all','claude','codex']){
        items[p+'|'+pl]={period:p,platform:pl,updated_at:100,summary:{requests:1}};
      }
    }
    return {ok:true,status:200,headers:{get:k=>k==='X-Stats-Version'?'ver-bundle-0001':null},
            json:async()=>({version:'ver-bundle-0001',cost_mode:'actual',shared:{cost_mode:'actual',platforms:['claude','codex']},items})};
  }
  const p=new URLSearchParams(url.split('?')[1]);
  return {ok:true,status:200,headers:{get:k=>k==='X-Stats-Version'?'ver-bundle-0001':null},
          json:async()=>({period:p.get('period'),platform:p.get('platform'),cost_mode:'actual',updated_at:100,summary:{requests:1}})};
};
''' + refresh_js + r'''
(async()=>{
  // 1. Initial automatic page boot fetch (all|all)
  await refresh({automatic:true});
  assert.equal(fetched.length,1);
  assert.equal(rendered[rendered.length-1],'all|all');
  // 2. Wait for post-first-paint idle/80ms bundle prewarm (single request)
  await new Promise(r=>setTimeout(r,140));
  assert.equal(fetched.length,2);
  assert.ok(fetched[1].startsWith('v1/stats_bundle?'), 'expected single bundle prefetch');
  // 3. User's VERY FIRST switches across periods & platforms hit client cache synchronously with 0 network calls!
  for(const [per,plat] of [['today','all'],['today','claude'],['week','codex'],['month','claude']]){
    nodes.period.value=per;nodes.platform.value=plat;
    const t0=performance.now();
    await refresh({fromFilter:true});
    const dt=performance.now()-t0;
    assert.ok(dt<5.0, `Expected <5ms client switch, got ${dt}ms`);
    assert.equal(rendered[rendered.length-1], per+'|'+plat);
  }
  assert.equal(fetched.length,2, 'First switches must make 0 additional network calls');
  statsCancelPrefetch();
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
        res = subprocess.run(['node'], input=script, capture_output=True, text=True, timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_three_themes_motion_tokens_and_surface_css_constraints_preserved(self):
        from console.app import POLISH_MOTION_CSS
        from console.surface_ui import CSS as SURFACE_CSS
        # 1. All 3 theme styles (prism, original, mono) x 2 modes (dark, warm) preserved with original base palette tokens
        for needle in (
            ':root[data-theme=dark]{color-scheme:dark;--bg:#0B0D10;',
            ':root[data-theme=warm]{color-scheme:light;--bg:#FAF9F7;',
            ':root[data-style=prism][data-theme=dark]{color-scheme:dark;--bg:#0E0E11;',
            ':root[data-style=prism][data-theme=warm]{color-scheme:light;--bg:#F4F6FA;',
            ':root[data-style=mono][data-theme=dark]{--bg:#191A1D;',
            ':root[data-style=mono][data-theme=warm]{--bg:#FFFFFF;',
            'data-theme-style="prism" data-theme-mode="warm"',
            'data-theme-style="prism" data-theme-mode="dark"',
            'data-theme-style="original" data-theme-mode="warm"',
            'data-theme-style="original" data-theme-mode="dark"',
            'data-theme-style="mono" data-theme-mode="warm"',
            'data-theme-style="mono" data-theme-mode="dark"',
        ):
            self.assertIn(needle, PAGE, f'Missing preserved theme token/control: {needle}')
        # 2. Motion tokens, tabular-nums, anchored dropdown keyframes, reduced-motion, GPU tooltip transform
        for needle in (
            '--ease-spring:cubic-bezier(0.22,1,0.36,1)',
            '--ease-snappy:cubic-bezier(0.2,0,0,1)',
            '--dur-fast:160ms',
            '--dur-mid:220ms',
            '--dur-slow:280ms',
            'font-variant-numeric:tabular-nums',
            '@keyframes cgDdIn{from{opacity:0;transform:translateY(-4px) scale(.97)}to{opacity:1;transform:translateY(0) scale(1)}}',
            'prefers-reduced-motion:reduce',
            "tip.style.transform='translate3d('",
            "vline.style.transform='translate3d('",
        ):
            self.assertIn(needle, PAGE, f'Missing polish motion requirement: {needle}')
        # 3. Polish CSS never animates layout-thrashing height/width/top/left properties
        for forbidden in ('transition:height', 'transition:width', 'transition:top', 'transition:left'):
            self.assertNotIn(forbidden, POLISH_MOTION_CSS)
        # 4. SURFACE_CSS remains the exact last style block before </style>
        self.assertEqual(PAGE.index(SURFACE_CSS) + len(SURFACE_CSS) + 1, PAGE.index('</style>'))


if __name__ == '__main__':
    unittest.main()
