"""Regression & performance tests for t23cgnebula: world-class Memory Nebula
visual hierarchy, 3 themes x dark/warm palettes, focus adjacency dimming,
damped camera physics & inertia, 1000-node spatial index 60fps scalability,
prefers-reduced-motion support, and galaxy_bridge theme synchronization.
"""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from console.app import PAGE
from console.surface_ui import CSS as SURFACE_CSS
from console import galaxy_bridge, memory_ui, memory_live


def _memory_js_between(start, end):
    src = memory_ui.JS
    idx = src.index(start)
    return src[idx:src.index(end, idx)]


class MemoryNebulaTests(unittest.TestCase):
    def _run_node(self, script):
        if not shutil.which('node'):
            self.skipTest('Node is required for frontend JS verification')
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=20)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_six_theme_palettes_surface_css_last_and_reduced_motion_rules(self):
        # 1. All 3 theme families x 2 modes have dedicated clean nebula CSS tokens
        for sel in (
            ':root[data-style=prism][data-theme=dark]{--nebula-bg:',
            ':root[data-style=prism][data-theme=warm]{--nebula-bg:',
            ':root[data-style=original][data-theme=dark]{--nebula-bg:',
            ':root[data-style=original][data-theme=warm]{--nebula-bg:',
            ':root[data-style=mono][data-theme=dark]{--nebula-bg:',
            ':root[data-style=mono][data-theme=warm]{--nebula-bg:',
        ):
            self.assertIn(sel, memory_ui.CSS, f'Missing nebula CSS token block: {sel}')

        # 2. Frosted glass tooltip & detail drawer + reduced-motion CSS guards exist
        for needle in (
            '.memory-nebula-stage',
            '.nebula-tooltip',
            '.nebula-detail',
            'backdrop-filter:blur(',
            '@media(prefers-reduced-motion:reduce)',
        ):
            self.assertIn(needle, memory_ui.CSS)

        # 3. Live events dialog keeps frosted polish & original IDs/behaviors
        self.assertIn('id="memory-live-open"', PAGE)
        self.assertIn('id="memory-live-window"', PAGE)
        self.assertIn('id="memory-galaxy-frame"', PAGE)
        self.assertIn('backdrop-filter:blur(', memory_live.CSS)

        # 4. SURFACE_CSS stays strictly last before </style>, balanced CSS braces
        css_only = PAGE.split('<style>', 1)[1].split('</style>', 1)[0]
        stripped = re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '', css_only, flags=re.S)
        self.assertEqual(stripped.count('{'), stripped.count('}'), 'Unbalanced CSS braces in PAGE')
        self.assertEqual(PAGE.index(SURFACE_CSS) + len(SURFACE_CSS) + 1, PAGE.index('</style>'))

    def test_graph_normalization_focus_adjacency_and_theme_specs_runtime(self):
        core_js = _memory_js_between('const NEBULA_THEMES={', 'function createMemoryNebula(){')
        script = r'''
const assert = require('node:assert/strict');
const T = s => s;
''' + core_js + r'''
// 1. All 6 theme specs exist, carry 8 distinct cluster colors, and match dark/light polarity
for (const [key, isDark] of [
  ['prism:dark', true], ['prism:warm', false],
  ['original:dark', true], ['original:warm', false],
  ['mono:dark', true], ['mono:warm', false],
]) {
  const [st, th] = key.split(':');
  const spec = nebulaThemeSpec(st, th);
  assert.equal(spec.isDark, isDark, key);
  assert.equal(spec.palette.length, 8, key);
  assert.equal(new Set(spec.palette).size, 8, 'Cluster hues must be distinct for ' + key);
  assert.ok(spec.bgInner && spec.bgOuter && spec.bgInner !== spec.bgOuter, key);
}
assert.equal(nebulaThemeSpec('mono', 'dark').gridStyle, 'swiss');
assert.equal(nebulaThemeSpec('prism', 'dark').gridStyle, 'stars');
assert.equal(nebulaThemeSpec('prism', 'warm').gridStyle, 'rings');

// 2. Galaxy snapshot normalization + adjacency focus/dim targets
const galaxy = nebulaNormalizeGraph({
  schema: 1,
  entities: [{ id: 'proj-a', label: 'ContextGate' }, { id: 'proj-b', label: 'MemoryOS' }],
  nodes: [
    { id: 'n1', title: '核心路由', cluster: 'proj-a', weight: 0.9, confidence: 0.95 },
    { id: 'n2', title: '缓存预热', cluster: 'proj-a', weight: 0.7 },
    { id: 'n3', title: '独立召回', cluster: 'proj-b', weight: 0.8 },
    { id: 'n4', title: '孤立归档', cluster: 'proj-b', weight: 0.3 },
  ],
  edges: [
    { source: 'n1', target: 'n2', weight: 0.85, relation: 'cluster' },
    { source: 'n1', target: 'n3', weight: 0.65, relation: 'semantic' },
  ],
}, null);

assert.equal(galaxy.sourceKind, 'galaxy');
assert.equal(galaxy.nodes.length, 4);
assert.equal(galaxy.edges.length, 2);
assert.equal(galaxy.clusters.length, 2);

const targets = new Float32Array(galaxy.nodes.length);
const idx1 = galaxy.nodeIdxById.get('n1');
const idx2 = galaxy.nodeIdxById.get('n2');
const idx3 = galaxy.nodeIdxById.get('n3');
const idx4 = galaxy.nodeIdxById.get('n4');

// Hovering/selecting n1 highlights n1 (1.0) and direct neighbors n2/n3 (0.86), dims unrelated n4 (0.0)
assert.equal(nebulaComputeFocusTargets(galaxy, idx1, '', null, targets), true);
assert.equal(targets[idx1], 1.0);
assert.ok(Math.abs(targets[idx2] - 0.86) < 1e-5);
assert.ok(Math.abs(targets[idx3] - 0.86) < 1e-5);
assert.equal(targets[idx4], 0.0);

// Clearing focus returns balanced idle targets
assert.equal(nebulaComputeFocusTargets(galaxy, -1, '', null, targets), false);
assert.ok(Math.abs(targets[idx4] - 0.56) < 1e-5);

// 3. Catalog fallback constructs cluster constellations & semantic cross-links
const catGraph = nebulaNormalizeGraph(null, {
  groups: [
    { id: 'rules', title: '使用与协作约定', entries: [
      { id: 'e1', title: 'ContextGate 缓存优化', value: '保持零回归', weight: 0.9 },
      { id: 'e2', title: '主题风格保护', value: '保留三套主题', weight: 0.7 },
    ]},
    { id: 'projects', title: '项目相关记录', entries: [
      { id: 'e3', title: 'ContextGate 记忆星云', value: '60fps 渲染', weight: 0.85 },
    ]},
  ],
});
assert.equal(catGraph.sourceKind, 'catalog');
assert.equal(catGraph.nodes.length, 3);
assert.ok(catGraph.edges.length >= 2, 'Catalog fallback must build cluster + semantic edges');
assert.ok(catGraph.edges.some(e => e.cross), 'Shared keyword ContextGate should form cross-cluster link');
'''
        self._run_node(script)

    def test_camera_physics_damping_inertia_zoom_anchor_and_reduced_motion(self):
        core_js = _memory_js_between('function nebulaStepCamera(', 'function createMemoryNebula(){')
        script = r'''
const assert = require('node:assert/strict');
''' + core_js + r'''
// 1. Inertial glide coasts smoothly and decays to settle cleanly
const cam = { x: 0, y: 0, scale: 1, tx: 0, ty: 0, tScale: 1, vx: 600, vy: -300, dragging: false };
let settled = false;
let steps = 0;
for (let i = 0; i < 240; i++) {
  settled = nebulaStepCamera(cam, 0.016, false);
  steps++;
  if (settled) break;
}
assert.equal(settled, true, 'Camera inertia must settle cleanly');
assert.ok(steps > 10 && steps < 200, 'Inertia should glide over multiple frames: ' + steps);
assert.ok(cam.x > 40 && cam.y < -20, 'Inertia should carry camera forward before damping out');
assert.equal(cam.vx, 0);
assert.equal(cam.vy, 0);

// 2. Cursor-anchored zoom keeps world point under pointer invariant
const zCam = { x: 40, y: -25, scale: 1.0, tx: 40, ty: -25, tScale: 1.0, vx: 0, vy: 0, dragging: false };
const px = 620, py = 210, vw = 1000, vh = 600;
const wxBefore = (px - vw * 0.5 - zCam.tx) / zCam.tScale;
const wyBefore = (py - vh * 0.5 - zCam.ty) / zCam.tScale;
nebulaZoomAt(zCam, px, py, vw, vh, 1.5, false);
const wxAfter = (px - vw * 0.5 - zCam.tx) / zCam.tScale;
const wyAfter = (py - vh * 0.5 - zCam.ty) / zCam.tScale;
assert.ok(Math.abs(wxBefore - wxAfter) < 1e-6, 'World X under cursor must remain pinned');
assert.ok(Math.abs(wyBefore - wyAfter) < 1e-6, 'World Y under cursor must remain pinned');
assert.ok(zCam.scale < zCam.tScale, 'Normal motion damps scale toward target rather than snapping');

// 3. Reduced motion snaps camera and kills inertia immediately
const rCam = { x: 0, y: 0, scale: 1, tx: 180, ty: -90, tScale: 1.8, vx: 900, vy: -450, dragging: false };
assert.equal(nebulaStepCamera(rCam, 0.016, true), true);
assert.equal(rCam.x, 180);
assert.equal(rCam.y, -90);
assert.equal(rCam.scale, 1.8);
assert.equal(rCam.vx, 0);
assert.equal(rCam.vy, 0);
nebulaZoomAt(rCam, px, py, vw, vh, 1.3, true);
assert.equal(rCam.scale, rCam.tScale, 'Reduced motion zoom must snap immediately');
'''
        self._run_node(script)

    def test_large_graph_1000_nodes_spatial_hit_test_and_60fps_budget(self):
        core_js = _memory_js_between('const NEBULA_THEMES={', 'function createMemoryNebula(){')
        script = r'''
const assert = require('node:assert/strict');
const { performance } = require('node:perf_hooks');
const T = s => s;
''' + core_js + r'''
const N = 1000;
const rawNodes = [];
const rawEdges = [];
for (let i = 0; i < N; i++) {
  rawNodes.push({ id: 'n-' + i, title: 'Memory Node ' + i, cluster: 'c-' + (i % 12), weight: 0.25 + (i % 75) / 100 });
  if (i > 0) rawEdges.push({ source: 'n-' + i, target: 'n-' + (i - 1), weight: 0.6 });
  if (i > 12) rawEdges.push({ source: 'n-' + i, target: 'n-' + (i - 12), weight: 0.8 });
}

const t0 = performance.now();
const graph = nebulaNormalizeGraph({ schema: 1, nodes: rawNodes, edges: rawEdges, entities: [] }, null);
const index = nebulaSpatialIndex(graph.nodes, 56);
const buildMs = performance.now() - t0;

assert.equal(graph.nodes.length, N);
assert.ok(buildMs < 500, '1000-node layout + spatial index should stay fast, got ' + buildMs.toFixed(1) + 'ms');

// Verify O(1) spatial hit-test accuracy across positive and negative world coordinates
let hits = 0;
const t1 = performance.now();
for (let i = 0; i < 500; i++) {
  const n = graph.nodes[i * 2];
  const found = index.hitTest(n.x + 1, n.y - 1, 1.0, '');
  if (found >= 0) hits++;
}
const hitMs = performance.now() - t1;
assert.equal(hits, 500, 'Every sampled node (including negative quadrants) must be found by spatial index');
assert.ok(hitMs < 80, '500 spatial hit-tests must stay comfortably within 60fps budget, got ' + hitMs.toFixed(2) + 'ms');

// Verify focus computation for 1000 nodes completes in < 5ms
const targets = new Float32Array(N);
const t2 = performance.now();
for (let k = 0; k < 20; k++) nebulaComputeFocusTargets(graph, k * 30, '', null, targets);
const focusMs = (performance.now() - t2) / 20;
assert.ok(focusMs < 5, 'Per-frame focus target computation must be < 5ms, got ' + focusMs.toFixed(2) + 'ms');
'''
        self._run_node(script)

    def test_galaxy_bridge_page_injects_theme_sync_and_reduced_motion(self):
        sample_html = (
            "<html><head><meta http-equiv=\"Content-Security-Policy\" content=\"connect-src 'none'\">"
            "<style>body{}</style></head><body><div id=\"notice\"></div><script>"
            "function send(command,args,done){old()}"
            "window.galaxyReply=function(){};"
            "function load(){scene.clear();fit(false)});}"
            "function ok(){return ambientEnabled&&!reducedMotion.matches&&ambientFocused&&!document.hidden}"
            "</script></body></html>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            res_dir = root / 'GalaxyResources'
            res_dir.mkdir()
            (res_dir / 'galaxy.html').write_text(sample_html, encoding='utf-8')
            out = galaxy_bridge.page(root)
            self.assertIn("connect-src 'self'", out)
            self.assertIn("e.data.type==='cg-galaxy-active'", out)
            self.assertIn("e.data.type==='cg-galaxy-theme'", out)
            self.assertIn('data-cg-style=original', out)
            self.assertIn('data-cg-theme=warm', out)
            self.assertIn('@media (prefers-reduced-motion:reduce)', out)
            self.assertNotIn('#19172bd9', out)


if __name__ == '__main__':
    unittest.main()
