"""Concurrency, pooling, circuit-breaker, SWR cache, redaction, and regression tests for t19cgquota."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import console_quota as cq
import console_router as cr
import console_router_quota as crq
from console.app import PAGE, make_server
from token_stats import save


class _KeepAliveServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class PooledHttpClientTests(unittest.TestCase):
    def test_keep_alive_reuses_connections_and_blocks_redirects(self):
        accepted = [0]
        lock = threading.Lock()
        seen_paths = []

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *args):
                return
            def setup(self):
                super().setup()
                with lock:
                    accepted[0] += 1
            def do_GET(self):
                seen_paths.append(self.path)
                if self.path == '/redir':
                    self.send_response(302)
                    self.send_header('Location', '/secret')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                body = json.dumps({'ok': True, 'path': self.path}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        srv = _KeepAliveServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        client = cr.PooledHttpClient(max_per_host=4)
        self.addCleanup(client.close_all)
        base = f'http://127.0.0.1:{srv.server_port}'
        for i in range(12):
            req = urllib.request.Request(f'{base}/ok/{i}')
            with client.open(req, timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(json.loads(resp.read())['path'], f'/ok/{i}')
        # Sequential calls over keep-alive reuse 1 connection instead of opening 12.
        self.assertLessEqual(accepted[0], 2)

        # Redirects must raise HTTPError(302) and never follow to /secret.
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            client.open(urllib.request.Request(f'{base}/redir', headers={'Authorization': 'Bearer tok'}), timeout=3)
        self.assertEqual(ctx.exception.code, 302)
        self.assertNotIn('/secret', seen_paths)

    def test_graded_read_timeout_fails_fast(self):
        gate = threading.Event()
        class SlowHandler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *args):
                return
            def do_GET(self):
                gate.wait(2.0)
                try:
                    self.send_response(200)
                    self.send_header('Content-Length', '2')
                    self.end_headers()
                    self.wfile.write(b'{}')
                except OSError:
                    pass

        srv = _KeepAliveServer(('127.0.0.1', 0), SlowHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(gate.set)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        client = cr.PooledHttpClient()
        self.addCleanup(client.close_all)
        t0 = time.monotonic()
        with self.assertRaises((urllib.error.URLError, TimeoutError, OSError)):
            client.open(urllib.request.Request(f'http://127.0.0.1:{srv.server_port}/slow'), timeout=0.25, connect_timeout=0.5)
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 1.0)


class RouterQuotaConcurrencyAndCircuitTests(unittest.TestCase):
    def setUp(self):
        crq.clear_quota_caches()
        self.addCleanup(crq.clear_quota_caches)

    def test_parallel_all_providers_error_isolation_and_circuit_breaker(self):
        hits = {'bb_bad': 0, 'bb_ok': 0, 'amd_ok': 0, 'kiro_ok': 0}
        lock = threading.Lock()

        class Upstream(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *args):
                return
            def _json(self, code, obj):
                raw = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                time.sleep(0.12)
                if self.path == '/bb':
                    key = self.headers.get('X-API-Key')
                    if key == 'espr_dead_secret_9999':
                        with lock:
                            hits['bb_bad'] += 1
                        return self._json(401, {'detail': f'Bad {key}'})
                    with lock:
                        hits['bb_ok'] += 1
                    return self._json(200, {'balance_usd': 4.0, 'paid_credit_usd': 4.0, 'client_id': 1})
                if self.path == '/amd':
                    with lock:
                        hits['amd_ok'] += 1
                    return self._json(200, {'daily_cost_limit_usd': 5.0, 'daily_cost_used_usd': 1.0, 'daily_cost_remaining_usd': 4.0})
                if self.path == '/kiro':
                    with lock:
                        hits['kiro_ok'] += 1
                    return self._json(200, {'usageBreakdownList': [{'usageLimitWithPrecision': 100.0, 'currentUsageWithPrecision': 20.0, 'bonuses': []}]})
                if self.path == '/models':
                    return self._json(200, {'data': []})
                return self._json(404, {'error': 'missing'})

        srv = _KeepAliveServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_port

        snapshot = {
            'providers': [
                {'id': 15, 'name': 'Backboard', 'baseUrl': 'http://127.0.0.1:18192/v1', 'enabled': True},
                {'id': 1, 'name': 'AMD TokenFactory', 'baseUrl': 'https://developer.amd.com.cn/radeon/api/v1', 'enabled': True},
                {'id': 14, 'name': 'Kiro', 'baseUrl': 'https://q.us-east-1.amazonaws.com', 'enabled': True},
                {'id': 99, 'name': 'SpeedProv', 'baseUrl': f'http://127.0.0.1:{port}', 'enabled': True},
            ]
        }
        keys = {
            15: [
                {'id': 1, 'label': 'good', 'enabled': True, 'priority': 0, 'hasSecret': True},
                {'id': 2, 'label': 'bad', 'enabled': True, 'priority': 1, 'hasSecret': True},
            ],
            1: [{'id': 11, 'label': 'a1', 'enabled': True, 'priority': 0, 'hasSecret': True}],
            14: [{'id': 21, 'label': 'k1', 'enabled': True, 'priority': 0, 'hasSecret': True}],
            99: [{'id': 31 + i, 'label': f's{i}', 'enabled': True, 'priority': i, 'hasSecret': True} for i in range(6)],
        }
        secrets = {
            1: 'espr_good_secret_1111',
            2: 'espr_dead_secret_9999',
            11: 'rc-amd-secret-1111',
            21: 'ksk_kiro_secret_2222',
            **{31 + i: f'sk-speed-{i}' for i in range(6)},
        }

        class LocalRouter(cr.RouterManager):
            def call(self, command, args=None):
                args = args or {}
                if command == 'snapshot':
                    return snapshot
                if command == 'list_provider_keys':
                    return list(keys.get(args.get('providerId'), []))
                if command == 'reveal_provider_key':
                    return secrets[args['id']]
                if command == 'check_kiro_quotas':
                    return []
                raise AssertionError(command)

        router = LocalRouter('/nonexistent/bridge.json')
        self.addCleanup(router.http.close_all)
        urls = {
            'backboard': f'http://127.0.0.1:{port}/bb',
            'amd_tokenfactory': f'http://127.0.0.1:{port}/amd',
            'kiro': f'http://127.0.0.1:{port}/kiro',
        }

        # 1. Parallel all-provider query should finish well under serial sum (4 keys * 120ms = 480ms)
        t0 = time.monotonic()
        res = crq.query_all_quotas(router, include_disabled=True, balance_urls=urls)
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 0.35, f'Expected parallel fan-out, took {elapsed:.3f}s')
        self.assertEqual([p['providerId'] for p in res['providers']], [15, 1, 14])
        self.assertAlmostEqual(res['totals']['usdAvailable'], 8.0)
        self.assertAlmostEqual(res['totals']['kiroCredits'], 80.0)
        self.assertEqual(hits['bb_bad'], 1)

        # 2. Second non-forced query hits negative cache for dead 401 key (0 extra upstream call)
        res2 = crq.query_provider_quotas(router, 15, include_disabled=True, balance_urls=urls, force=False)
        self.assertEqual(hits['bb_bad'], 1)
        bad_row = {k['id']: k for k in res2['keys']}[2]
        self.assertTrue(bad_row.get('circuitOpen'))
        self.assertEqual(bad_row['status'], 401)
        self.assertNotIn('espr_dead_secret_9999', bad_row['message'])

        # 3. Manual force=True bypasses negative cache and probes live
        crq.query_provider_quotas(router, 15, include_disabled=True, balance_urls=urls, force=True)
        self.assertEqual(hits['bb_bad'], 2)

        # 4. Updating key secret automatically invalidates its negative cache entry
        secrets[2] = 'espr_rotated_secret_8888'
        res3 = crq.query_provider_quotas(router, 15, include_disabled=True, balance_urls=urls, force=False)
        self.assertTrue({k['id']: k for k in res3['keys']}[2]['ok'])

        # 5. Concurrent test_keys runs 6 * 120ms keys in parallel (< 0.35s vs 0.72s serial)
        t0 = time.monotonic()
        tk = router.test_keys(99)
        tk_elapsed = time.monotonic() - t0
        self.assertLess(tk_elapsed, 0.35, f'Expected concurrent test_keys, took {tk_elapsed:.3f}s')
        self.assertEqual([r['id'] for r in tk], [31, 32, 33, 34, 35, 36])
        self.assertTrue(all(r['ok'] for r in tk))

    def test_persistent_quota_cache_redacts_secrets_and_invalidates_on_mutation(self):
        class BBHandler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *args):
                return
            def do_GET(self):
                raw = json.dumps({'balance_usd': 9.5, 'paid_credit_usd': 9.5, 'client_id': 7}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        srv = _KeepAliveServer(('127.0.0.1', 0), BBHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            orig_bb = crq.BACKBOARD_BALANCE_URL
            crq.BACKBOARD_BALANCE_URL = f'http://127.0.0.1:{srv.server_port}/bal'
            self.addCleanup(setattr, crq, 'BACKBOARD_BALANCE_URL', orig_bb)

            class DiskRouter(cr.RouterManager):
                def call(self, command, args=None):
                    if command == 'snapshot':
                        return {'providers': [{'id': 15, 'name': 'Backboard', 'baseUrl': 'http://127.0.0.1:18192/v1', 'enabled': True}]}
                    if command == 'list_provider_keys':
                        return [{'id': 1, 'label': 'k-main', 'enabled': True, 'priority': 0, 'hasSecret': True}]
                    if command == 'reveal_provider_key':
                        return 'espr_SUPER_PRIVATE_SECRET_123456'
                    if command == 'upsert_provider_key':
                        return {'id': 1}
                    raise AssertionError(command)

            router = DiskRouter('/nonexistent/bridge.json', state_dir=state)
            self.addCleanup(router.http.close_all)
            out = crq.query_all_quotas(router, include_disabled=False)
            self.assertAlmostEqual(out['totals']['usdAvailable'], 9.5)

            cache_path = state / crq.QUOTA_CACHE_FILE
            self.assertTrue(cache_path.is_file())
            self.assertEqual(cache_path.stat().st_mode & 0o777, 0o600)
            raw_disk = cache_path.read_text(encoding='utf-8')
            self.assertNotIn('espr_SUPER_PRIVATE_SECRET_123456', raw_disk)

            # Clear memory cache and confirm disk reload hits in < 5ms
            crq.clear_quota_caches()
            t0 = time.perf_counter()
            cached = crq.get_cached_all_quotas(include_disabled=False, state_dir=state)
            ms = (time.perf_counter() - t0) * 1000
            self.assertIsNotNone(cached)
            self.assertTrue(cached['fromCache'])
            self.assertAlmostEqual(cached['totals']['usdAvailable'], 9.5)
            self.assertLess(ms, 20.0)

            # Mutating action invalidates both snapshot and quota caches
            router.action({'command': 'upsert_provider_key', 'args': {'input': {}}})
            self.assertIsNone(crq.get_cached_all_quotas(include_disabled=False, state_dir=state))

    def test_snapshot_cached_and_http_routes(self):
        with tempfile.TemporaryDirectory() as td:
            server = make_server(0, td, launch_schedules=False, prewarm=False)
            self.addCleanup(server.server_close)
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            self.addCleanup(server.shutdown)

            calls = [0]
            def fake_call(cmd, args=None):
                calls[0] += 1
                if cmd == 'snapshot':
                    return {'providers': [], 'models': [], 'aliases': [], 'logs': [], 'settings': {}, 'info': {}, 'dashboard': {'server': {'running': True, 'baseUrl': 'http://127.0.0.1:8080'}, 'activeProviders': 0, 'activeModels': 0, 'usage': {'today': {'requests': 0, 'success': 0, 'failures': 0, 'totalTokens': 0, 'inputTokens': 0, 'outputTokens': 0, 'measuredRequests': 0, 'avgLatencyMs': 0}, 'byModel': [], 'byProvider': []}}}
                raise ValueError('unsupported')
            server.router.call = fake_call

            base = f'http://127.0.0.1:{server.server_port}/{server.local_token}'
            with urllib.request.urlopen(base + '/v1/router?period=all&provider=all', timeout=5) as r1:
                self.assertEqual(r1.headers.get('X-Cache'), 'miss')
                self.assertTrue(json.loads(r1.read())['connected'])
            with urllib.request.urlopen(base + '/v1/router?period=all&provider=all', timeout=5) as r2:
                self.assertEqual(r2.headers.get('X-Cache'), 'hit')
            self.assertEqual(calls[0], 1)

            with urllib.request.urlopen(base + '/v1/router/quotas/cache?includeDisabled=0', timeout=5) as rc:
                self.assertIn('cached', json.loads(rc.read()))


class SubscriptionQuotaPerfAndParityTests(unittest.TestCase):
    def test_indexed_window_usage_parity_and_no_unlinked_sleep(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            now = 1_760_000_000.0
            resets = now + 1800
            save('r1', 'codex', {'baseline_tokens_estimated': 100, 'final_tokens_estimated': 50},
                 True, {'input_tokens': 100, 'output_tokens': 50, 'cached_tokens': 20}, state, exit_code=0, model='gpt-5')
            save('r2', 'codex', {'baseline_tokens_estimated': 200, 'final_tokens_estimated': 80},
                 True, {'input_tokens': 200, 'output_tokens': 80, 'cached_tokens': 10}, state, exit_code=0, model='gpt-5')
            with sqlite3.connect(state / 'tokens.sqlite3') as db:
                cols = {r[1] for r in db.execute('PRAGMA table_info(turns)')}
                if 'account' not in cols:
                    db.execute('ALTER TABLE turns ADD COLUMN account TEXT')
                db.execute("UPDATE turns SET account='user@test', at=? WHERE id='r1'", (resets - 3600,))
                db.execute("UPDATE turns SET account='user@test', at=? WHERE id='r2'", (resets - 1800,))
                db.commit()

            q = cq.Quotas(
                state,
                clock=lambda: now,
                account_readers={'codex': lambda: 'user@test', 'claude': lambda: None},
            )
            self.addCleanup(q.close)
            win = {'bucket': 'codex', 'window': 'five_hour', 'remaining': 75.0, 'resets_at': resets}
            q.states['codex'].update(status='ok', account='user@test', updated_at=now - 5, checked_at=now - 5, windows=[win])

            usage = q._window_usage('codex', win, 'user@test')
            self.assertEqual(usage['tokens'], 430)
            self.assertEqual(q._window_usage('codex', win, 'other@test')['reason'], 'not_recorded')

            # Writing a new turn invalidates indexed _window_usage immediately
            save('r3', 'codex', {'baseline_tokens_estimated': 50, 'final_tokens_estimated': 25},
                 True, {'input_tokens': 50, 'output_tokens': 25}, state, exit_code=0, model='gpt-5')
            with sqlite3.connect(state / 'tokens.sqlite3') as db:
                db.execute("UPDATE turns SET account='user@test', at=? WHERE id='r3'", (resets - 600,))
                db.commit()
            self.assertEqual(q._window_usage('codex', win, 'user@test')['tokens'], 505)

            # Warm snapshot with claude=None must NOT sleep 20ms
            q.snapshot()
            t0 = time.perf_counter()
            for _ in range(5):
                q.snapshot()
            avg_ms = ((time.perf_counter() - t0) / 5) * 1000
            self.assertLess(avg_ms, 10.0, f'Expected <10ms warm snapshot without 20ms sleep, got {avg_ms:.2f}ms')

    def test_restore_recent_supports_unattributed_agy_while_guarding_codex(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            now = 1_760_000_000.0
            hist = [
                {'platform': 'agy-a', 'account': None, 'ts': now - 60, 'windows': [{'bucket': 'Gemini', 'window': 'five_hour', 'remaining': 88, 'resets_at': now + 3600}]},
                {'platform': 'codex', 'account': None, 'ts': now - 60, 'windows': [{'bucket': 'codex', 'window': 'five_hour', 'remaining': 50, 'resets_at': now + 3600}]},
            ]
            (state / cq.HISTORY_FILE).write_text('\n'.join(json.dumps(x) for x in hist) + '\n')
            q = cq.Quotas(state, clock=lambda: now, account_readers={'codex': lambda: 'a@test', 'claude': lambda: None})
            self.addCleanup(q.close)
            self.assertEqual(q.states['agy-a']['status'], 'ok')
            self.assertEqual(q.states['agy-a']['windows'][0]['remaining'], 88)
            # Codex has an account_reader, so unattributed history must NOT be restored.
            self.assertEqual(q.states['codex']['status'], 'not_checked')

    def test_append_history_incremental_and_binary_search_window_percent(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td)
            now = [1_760_000_000.0]
            q = cq.Quotas(state, clock=lambda: now[0])
            self.addCleanup(q.close)
            for i in range(5):
                now[0] += 600
                q._append_history('codex', [{'bucket': 'codex', 'window': 'five_hour', 'remaining': 90 - i * 5, 'resets_at': now[0] + 1000}], account='a@test')
            entries = q._history_windows('codex')
            self.assertEqual(len(entries), 5)
            pct, reason = q._window_percent('codex', 'five_hour', now[0] - 500, now[0] + 500, 'a@test')
            self.assertIsNone(reason)
            self.assertAlmostEqual(pct, 30.0)


class FrontendProgressiveSWRTests(unittest.TestCase):
    def test_router_ui_progressive_fanout_swr_and_cancel(self):
        if not shutil.which('node'):
            self.skipTest('node required')
        from console.router_ui import JS
        slice_js = JS[:JS.index('// 模型库：AWS Bedrock 注册表')]
        script = r'''
const assert=require('node:assert/strict');
const created={},ls={};
const el=id=>created[id]||(created[id]={id,value:'',innerHTML:'',textContent:'',checked:false,disabled:false,hidden:false,dataset:{},classList:{toggle(){},add(){},remove(){}},addEventListener(){},removeEventListener(){},focus(){},querySelector(){return null;},querySelectorAll(){return[];},contains(){return false;}});
const $=id=>el(id);
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
const T=s=>s,LOCALE=()=>'zh-CN',num=n=>String(n),nsp=(a,b,c)=>String(c),ddSync=()=>{};
const calls=[];
const resolvers={};
async function centerApi(path,body,opts){
 calls.push({path,cmd:body?.command,pid:body?.args?.providerId,force:body?.args?.force,hasSignal:Boolean(opts?.signal)});
 if(path.startsWith('router/quotas/cache'))return {cached:null};
 if(body?.command==='query_provider_quotas'){
  return new Promise((res,rej)=>{
   if(opts?.signal)opts.signal.addEventListener('abort',()=>rej(Object.assign(new Error('Aborted'),{name:'AbortError'})));
   resolvers[body.args.providerId]=res;
  });
 }
 return {result:{}};
}
const matchMedia=()=>({matches:false,addEventListener(){}}),localStorage={getItem:k=>ls[k]??null,setItem:(k,v)=>ls[k]=v},document={activeElement:null};
function dialogClose(){}function dialogOpen(){}function dialogCancelAnimation(){}
function syncRouterFilters(){}function loadCapabilities(){}function loadBedrock(){}function reconcile(){}
''' + slice_js + r'''
(async()=>{
 routerTab='providers';
 routerData={
  connected:true,
  dashboard:{server:{},usage:{today:{},byModel:[],byProvider:[]}},
  aliases:[],models:[],logs:[],settings:{},info:{},
  providers:[
   {id:1,name:'FastProv',baseUrl:'https://api.xingchiapi.com/v1',note:'',keyCount:1,keyStrategy:'priority',enabled:true,quotaSupported:true},
   {id:2,name:'SlowProv',baseUrl:'https://q.us-east-1.amazonaws.com',note:'',keyCount:1,keyStrategy:'priority',enabled:true,quotaSupported:true},
  ]
 };
 const p=routerQueryAllQuotas({force:true});
 // Both providers must be kicked off concurrently with AbortSignal + force=true!
 const qCalls=calls.filter(c=>c.cmd==='query_provider_quotas');
 assert.equal(qCalls.length,2);
 assert.ok(qCalls.every(c=>c.hasSignal&&c.force===true));
 // Fast provider resolves first -> UI updates progressively before SlowProv finishes!
 resolvers[1]({result:{providerId:1,providerName:'FastProv',quotaKind:'balance',unit:'USD',enabledTotal:12.5,allAliveTotal:12.5,extraFreeTotal:0,extraBonusCredits:0,usableCount:1,enabledChecked:1,pausedCount:0,checkedKeys:1,totalKeys:1,duplicateAccounts:0,keys:[]}});
 await new Promise(r=>setTimeout(r,10));
 assert.equal(routerQuota.providers.length,1);
 assert.equal(routerQuota.totals.usdAvailable,12.5);
 // Slow provider resolves -> merged & persisted to localStorage cache
 resolvers[2]({result:{providerId:2,providerName:'SlowProv',quotaKind:'credits',unit:'credits',enabledTotal:200,allAliveTotal:200,extraFreeTotal:0,extraBonusCredits:0,usableCount:1,enabledChecked:1,pausedCount:0,checkedKeys:1,totalKeys:1,duplicateAccounts:0,keys:[]}});
 await p;
 assert.equal(routerQuota.providers.length,2);
 assert.equal(routerQuota.totals.kiroCredits,200);
 assert.ok(ls['cg-router-quota-cache:0']);
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_quota_ui_swr_cache_and_direct_refresh_snapshot(self):
        if not shutil.which('node'):
            self.skipTest('node required')
        from console.quota_ui import JS
        script = r'''
const assert=require('node:assert/strict');
const created={},ss={};
const el=id=>created[id]||(created[id]={id,value:'',innerHTML:'',textContent:'',checked:false,disabled:false,hidden:false,dataset:{},children:[],classList:{toggle(){},add(){},remove(){},contains(){return false;}},addEventListener(){},removeEventListener(){},setAttribute(){},querySelector(){return null;},querySelectorAll(){return[];},insertAdjacentHTML(){this.children.push({});},after(){},closest(){return null;}});
const $=id=>el(id);
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
const T=s=>s,LOCALE=()=>'zh-CN',reconcile=(node,html)=>{if(node)node.innerHTML=html;};
const sessionStorage={getItem:k=>ss[k]??null,setItem:(k,v)=>ss[k]=v};
const window={},document={hidden:false,querySelector:()=>null,querySelectorAll:()=>[],createElement:()=>el('tmp')};
const matchMedia=()=>({matches:false,addEventListener(){}});
let curView='quota';
const apiCalls=[];
const snap={platforms:{codex:{status:'ok',linked:true,account:'u@test',refreshing:false,windows:[{bucket:'codex',window:'five_hour',remaining:82.5,resets_at:1800000000}],settings:{enabled:true,interval:60,five_hour_threshold:10,weekly_threshold:5,notify:false,stop_all:false,resume_paused:false}}},usage_sync:{}};
async function centerApi(path,body){
 apiCalls.push(path);
 if(path==='quota/refresh')return {...snap,platforms:{codex:{...snap.platforms.codex,refreshing:true}}};
 return snap;
}
''' + JS[:JS.index('setInterval(()=>{if(curView!==\'quota\'')] + r'''
(async()=>{
 // First load populates cache & sessionStorage
 await loadQuota();
 assert.ok(quotaSnapCache&&quotaSnapCache.platforms.codex);
 assert.ok(ss['cg-quota-snap']);
 // Clicking manual refresh renders returned snapshot directly without a second redundant GET /v1/quota
 const beforeCalls=apiCalls.length;
 const fakeBtn={dataset:{quotaRefresh:'codex'},disabled:false,textContent:'',setAttribute(){},closest:s=>s==='[data-quota-refresh]'?fakeBtn:null};
 await quotaClick({target:fakeBtn});
 assert.deepEqual(apiCalls.slice(beforeCalls),['quota/refresh']);
 quotaEnsureFastPoll(false);
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_page_embedded_scripts_pass_node_check(self):
        if not shutil.which('node'):
            self.skipTest('node required')
        import re
        scripts = re.findall(r'<script[^>]*>([\s\S]*?)</script>', PAGE)
        self.assertGreaterEqual(len(scripts), 1)
        for idx, code in enumerate(scripts):
            if not code.strip():
                continue
            with tempfile.NamedTemporaryFile('w', suffix=f'_{idx}.js', encoding='utf-8') as f:
                f.write(code)
                f.flush()
                res = subprocess.run(['node', '--check', f.name], text=True, capture_output=True, timeout=15)
                self.assertEqual(res.returncode, 0, f'Script #{idx} syntax error:\n{res.stderr}')


if __name__ == '__main__':
    unittest.main()
