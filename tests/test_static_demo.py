import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import build_static_demo as builder


class StaticDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="cg-test-static-demo-")
        cls.out_dir = Path(cls._tmp.name) / "dist-demo"
        cls.summary = builder.build_static_demo(cls.out_dir)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_build_outputs_complete_pure_static_site(self):
        required = ["index.html", "demo-mock.js", "_headers", "README_DEPLOY.md"]
        for name in required:
            p = self.out_dir / name
            self.assertTrue(p.is_file(), f"Missing output file: {name}")
            self.assertGreater(p.stat().st_size, 0, f"Empty output file: {name}")

        # Must remain 100% pure static: no Workers / Pages Functions
        for forbidden in ("_worker.js", "wrangler.toml", "functions"):
            self.assertFalse((self.out_dir / forbidden).exists(), f"Unexpected backend artifact: {forbidden}")

        html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        mock_tag = '<script src="./demo-mock.js"></script>'
        mock_idx = html.find(mock_tag)
        head_idx = html.lower().find("<head")
        head_end = html.lower().find("</head>")
        first_inline_script = html.find("<script>", mock_idx + len(mock_tag))
        self.assertGreater(mock_idx, head_idx, "demo-mock.js must be inside <head>")
        self.assertLess(mock_idx, head_end, "demo-mock.js must be before </head>")
        self.assertGreater(first_inline_script, mock_idx, "demo-mock.js must precede all inline scripts")

        # SURFACE_CSS must remain inside the last <style> block
        styles = re.findall(r"<style[^>]*>([\s\S]*?)</style>", html, flags=re.IGNORECASE)
        self.assertGreater(len(styles), 0)
        import console.app as console_app
        self.assertIn(console_app.SURFACE_CSS.strip()[:80], styles[-1])

        headers = (self.out_dir / "_headers").read_text(encoding="utf-8")
        self.assertIn("connect-src 'none'", headers)
        self.assertIn("X-Content-Type-Options: nosniff", headers)

        readme = (self.out_dir / "README_DEPLOY.md").read_text(encoding="utf-8")
        self.assertIn("npx wrangler pages deploy dist-demo", readme)

        mock_js = (self.out_dir / "demo-mock.js").read_text(encoding="utf-8")
        self.assertIn("演示版 · 模拟数据", mock_js)
        self.assertIn("Interactive Demo · Sample Data", mock_js)

    def test_privacy_redlines_and_scanner_detection(self):
        self.assertEqual(builder.scan_privacy(self.out_dir), [])
        for path in self.out_dir.rglob("*"):
            if not path.is_file():
                continue
            txt = path.read_text(encoding="utf-8", errors="ignore")
            self.assertIsNone(re.search(r"/Users/[A-Za-z0-9._-]+/", txt))
            self.assertIsNone(re.search(r"\bsk-[A-Za-z0-9_-]{16,}\b", txt))
            self.assertIsNone(re.search(r"\bghp_[A-Za-z0-9]{16,}\b", txt))
            self.assertIsNone(re.search(r"\bAIza[0-9A-Za-z_-]{20,}\b", txt))

        # Negative test: confirm scan_privacy catches planted leaks
        with tempfile.TemporaryDirectory(prefix="cg-test-leak-") as td:
            leak_dir = Path(td)
            (leak_dir / "bad.txt").write_text(
                "path=/Users/demo-user/secret key=" + "sk-" + "1234567890abcdef1234 mail=owner@privatecorp.io\n",
                encoding="utf-8",
            )
            hits = builder.scan_privacy(leak_dir)
            labels = {h.split(":")[1] for h in hits}
            self.assertIn("local_user_path", labels)
            self.assertIn("openai_like_key", labels)
            self.assertIn("real_email", labels)

    def test_all_scripts_pass_node_syntax_check(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available in PATH")
        r_mock = subprocess.run([node, "--check", str(self.out_dir / "demo-mock.js")], capture_output=True, text=True)
        self.assertEqual(r_mock.returncode, 0, r_mock.stderr)

        html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", html, flags=re.IGNORECASE)
        inline_checked = 0
        with tempfile.TemporaryDirectory(prefix="cg-node-check-") as td:
            for idx, body in enumerate(scripts):
                if not body.strip():
                    continue
                inline_checked += 1
                p = Path(td) / f"script_{idx}.js"
                p.write_text(body, encoding="utf-8")
                res = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, f"Inline script #{idx} failed node --check:\n{res.stderr}")
        self.assertGreaterEqual(inline_checked, 2)

    def test_mock_routes_interactivity_gap_month_and_nebula(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available in PATH")

        js_test = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const outDir = process.argv[1];
const demo = require(outDir + '/demo-mock.js');
const html = fs.readFileSync(outDir + '/index.html', 'utf8');

(async () => {
  // 1. Verify all key v1/* routes return HTTP 200 JSON with zero 403/404
  const getRoutes = [
    'v1/stats?period=all&platform=all',
    'v1/stats?period=today&platform=all',
    'v1/stats?period=week&platform=claude',
    'v1/stats?period=month&platform=router',
    'v1/stats_bundle?periods=all,today,week,month&platforms=all,claude,codex,gemini,deepseek,router',
    'v1/quota',
    'v1/quota/usage?platform=claude&account=studio-team@acme.example&range=all&tier=5h',
    'v1/quota/usage?platform=codex&account=demo-pro@acme.example&range=all&tier=week',
    'v1/router?period=all&provider=all',
    'v1/router/quotas/cache?includeDisabled=0',
    'v1/router/capabilities',
    'v1/router/zcode',
    'v1/router/quick-shim',
    'v1/router/chatgpt-shim',
    'v1/memory',
    'v1/memory/live',
    'v1/memory/queue-status',
    'v1/center/tasks',
    'v1/center/schedules',
    'v1/center/templates',
    'v1/center/usage-alert',
    'v1/center/diagnostics',
    'v1/search?q=Acme&offset=0',
    'v1/search-detail?id=mem-01',
    'v1/gate-task-log?id=a4f91c20-8b11-4d9a-9e01-7c2f9001a101',
    'v1/gate-task-output?id=a4f91c20-8b11-4d9a-9e01-7c2f9001a101',
    'v1/settings/butler',
    'v1/groups',
    'v1/todos',
    'v1/imports',
    'v1/imports/preview?id=imp-acme-spec',
    'v1/git-sync?limit=200',
    'v1/wallet/bootstrap',
    'v1/wallet/ledger',
    'v1/wallet/reservations',
    'v1/console/health',
    'v1/nonexistent-future-route',
  ];
  for (const r of getRoutes) {
    const resp = await demo.mockFetch(r);
    assert.strictEqual(resp.status, 200, 'Expected 200 for ' + r);
    const data = await resp.json();
    assert(data && typeof data === 'object', 'Expected JSON object for ' + r);
  }

  // 2. Verify interactive filtering, cost-mode switching, day log & request detail
  const sAll = await (await demo.mockFetch('v1/stats?period=all&platform=all')).json();
  const sToday = await (await demo.mockFetch('v1/stats?period=today&platform=all')).json();
  const sClaude = await (await demo.mockFetch('v1/stats?period=all&platform=claude')).json();
  assert(sAll.summary.requests > sToday.summary.requests);
  assert(sClaude.summary.requests > 0 && sClaude.summary.requests < sAll.summary.requests);
  assert.strictEqual(sAll.service, 'online');

  const actualUsd = sAll.summary.cost_actual_usd;
  const cmResp = await demo.mockFetch('v1/settings/cost-mode', {
    method: 'POST',
    body: JSON.stringify({ mode: 'official' }),
  });
  assert.strictEqual(cmResp.status, 200);
  const sOfficial = await (await demo.mockFetch('v1/stats?period=all&platform=all')).json();
  assert(sOfficial.summary.cost_actual_usd > actualUsd);
  await demo.mockFetch('v1/settings/cost-mode', {
    method: 'POST',
    body: JSON.stringify({ mode: 'actual' }),
  });

  const latestDay = sAll.series[sAll.series.length - 1].day;
  const sDay = await (await demo.mockFetch('v1/stats?day=' + latestDay + '&platform=all')).json();
  assert(sDay.day_total > 0 && sDay.day_recent.length > 0);
  const det = await (await demo.mockFetch('v1/request-detail?id=' + encodeURIComponent(sDay.day_recent[0].id))).json();
  assert.strictEqual(det.request.id, sDay.day_recent[0].id);

  // 3. Verify write operations succeed cleanly without network
  const writeChecks = [
    ['v1/quota/refresh', { platform: 'claude' }],
    ['v1/quota/settings', { claude: { interval: 600 } }],
    ['v1/router/action', { command: 'query_all_quotas', args: { includeDisabled: false } }],
    ['v1/router/action', { command: 'test_keys', args: { providerId: 1 } }],
    ['v1/memory/process', {}],
    ['v1/memory/sync', {}],
    ['v1/center/create', { platform: 'claude', goal: 'Demo test task' }],
    ['v1/open-app', { app: 'claude' }],
    ['v1/settings/butler', { provider: 'claude', model: 'claude-sonnet-4-5' }],
  ];
  for (const [url, payload] of writeChecks) {
    const resp = await demo.mockFetch(url, { method: 'POST', body: JSON.stringify(payload) });
    assert.strictEqual(resp.status, 200, 'Expected 200 for POST ' + url);
    await resp.json();
  }

  // 4. Verify external URLs are blocked locally
  const extResp = await demo.mockFetch('https://api.external.invalid/v1/test');
  const extJson = await extResp.json();
  assert.strictEqual(extJson.blocked_external, true);

  // 5. Verify live index.html chartBuckets gap month + nebulaNormalizeGraph
  const cbIdx = html.indexOf('function chartBuckets(');
  const cbEnd = html.indexOf('\nfunction ', cbIdx + 30);
  const nhIdx = html.indexOf('function nebulaHash(');
  const ngEnd = html.indexOf('\nfunction nebulaSpatialIndex', nhIdx);

  const ctx = {
    Date, Math, Map, Set, Array, Object, Number, String, Boolean, RegExp, JSON,
    Float32Array, Int32Array, Uint32Array, isFinite, isNaN,
    T: s => s,
    memoryGroupTitle: g => g.title || g.id,
  };
  vm.createContext(ctx);
  vm.runInContext(html.slice(cbIdx, cbEnd), ctx);
  vm.runInContext(html.slice(nhIdx, ngEnd), ctx);

  const totalPts = ctx.chartBuckets('total', sAll.series, sAll.updated_at * 1000);
  const nullTotal = totalPts.filter(p => p.hitrate === null);
  assert.strictEqual(nullTotal.length, 1, 'Expected exactly 1 gap month in total chart');
  assert.strictEqual(nullTotal[0].day, demo.GAP_MONTH_KEY);

  const yearPts = ctx.chartBuckets('year', sAll.series, sAll.updated_at * 1000);
  const nullYear = yearPts.filter(p => p.hitrate === null);
  assert(nullYear.length >= 28 && nullYear.length <= 31);
  assert(nullYear.every(p => p.day.startsWith(demo.GAP_MONTH_KEY)));

  const galSnap = await (await demo.mockFetch('v1/memory/galaxy-data', {
    method: 'POST',
    body: JSON.stringify({ command: 'snapshot', args: [] }),
  })).json();
  const memSnap = await (await demo.mockFetch('v1/memory')).json();
  const norm = ctx.nebulaNormalizeGraph(galSnap, memSnap.catalog);
  assert.strictEqual(norm.sourceKind, 'galaxy');
  assert.strictEqual(norm.nodes.length, 32);
  assert.strictEqual(norm.edges.length, 58);
  assert.strictEqual(norm.clusters.length, 6);
  for (const n of norm.nodes) {
    assert(Number.isFinite(n.x) && Number.isFinite(n.y));
  }
  console.log('NODE_VERIFICATION_OK');
})();
"""
        res = subprocess.run([node, "-e", js_test, str(self.out_dir)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node test failed:\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}")
        self.assertIn("NODE_VERIFICATION_OK", res.stdout)

    def test_dist_demo_artifact_directory_is_built_and_sanitized(self):
        dist_dir = ROOT / "dist-demo"
        self.assertTrue(dist_dir.is_dir(), "dist-demo/ must be generated by scripts/build_static_demo.py")
        for name in ("index.html", "demo-mock.js", "_headers", "README_DEPLOY.md"):
            self.assertTrue((dist_dir / name).is_file(), f"Missing {name} in dist-demo/")
        self.assertEqual(builder.scan_privacy(dist_dir), [])


if __name__ == "__main__":
    unittest.main()
