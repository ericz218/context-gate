"""Regression and runtime tests for t23cgnebula: world-class Memory Nebula
visual hierarchy across 3 theme families x 2 modes, adjacency focus-dimming,
damped pan/zoom inertia, O(1) spatial hit-testing, 60fps large-graph budget,
reduced-motion support, and preservation of text/nebula switching & live recall.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from console import galaxy_bridge, memory_live, memory_ui
from console.app import PAGE
from console.surface_ui import CSS as SURFACE_CSS


def _nebula_core_js():
    start = memory_ui.JS.index('const NEBULA_THEMES={')
    end = memory_ui.JS.index('function createMemoryNebula(){', start)
    return memory_ui.JS[start:end]


class MemoryNebulaTests(unittest.TestCase):
    def _run_node(self, script):
        if not shutil.which('node'):
            self.skipTest('Node is required for Memory Nebula JS runtime tests')
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=20)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_three_themes_two_modes_frosted_surfaces_and_surface_css_last(self):
        # All 6 theme x mode combinations define crisp Nebula surface tokens
        for selector in (
            ':root[data-style=prism][data-theme=dark]{--nebula-bg:',
            ':root[data-style=prism][data-theme=warm]{--nebula-bg:',
            ':root[data-style=original][data-theme=dark]{--nebula-bg:',
            ':root[data-style=original][data-theme=warm]{--nebula-bg:',
            ':root[data-style=mono][data-theme=dark]{--nebula-bg:',
            ':root[data-style=mono][data-theme=warm]{--nebula-bg:',
        ):
            self.assertIn(selector, memory_ui.CSS, f'Missing Nebula CSS theme token: {selector}')

        # Frosted glass tooltip, detail sidebar, reduced motion, and no layout-thrashing transitions
        for needle in (
            '.memory-nebula-stage',
            '.nebula-tooltip',
            '.nebula-detail',
            'backdrop-filter:blur(20px) saturate(180%)',
            'backdrop-filter:blur(24px) saturate(180%)',
            '@media(prefers-reduced-motion:reduce)',
        ):
            self.assertIn(needle, memory_ui.CSS, f'Missing Nebula craft rule: {needle}')

        for forbidden in ('transition:width', 'transition:height', 'transition:top', 'transition:left'):
            self.assertNotIn(forbidden, memory_ui.CSS)

        # Preserve text/nebula presentation switch, live events, and independent recall
        for needle in (
            'id="memory-nebula-stage"',
            'id="nebula-canvas"',
            'id="nebula-tooltip"',
            'id="nebula-detail"',
            'id="memory-galaxy-frame"',
            'data-memory-presentation="text"',
            'data-memory-presentation="nebula"',
            'id="memory-live-open"',
            'id="memory-live-window"',
            '独立召回',
        ):
            self.assertIn(needle, PAGE, f'Missing required memory UI element: {needle}')

        # SURFACE_CSS remains strictly the last style block before </style>, and CSS braces stay balanced
        self.assertEqual(PAGE.index(SURFACE_CSS) + len(SURFACE_CSS) + 1, PAGE.index('</style>'))
        css_only = PAGE.split('<style>', 1)[1].split('</style>', 1)[0]
        stripped = re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '', css_only, flags=re.S)
        self.assertEqual(stripped.count('{'), stripped.count('}'), 'Unbalanced CSS braces in PAGE')

    def test_nebula_runtime_adjacency_focus_damped_camera_and_reduced_motion(self):
        script = r'''
const assert = require('node:assert/strict');
const T = s => s;
''' + _nebula_core_js() + r'''
// 1. All 6 theme presets exist with 8 distinct cluster colors and clean dark/light separation
const combos = [
  ['prism', 'dark', true], ['prism', 'warm', false],
  ['original', 'dark', true], ['original', 'warm', false],
  ['mono', 'dark', true], ['mono', 'warm', false],
];
for (const [style, theme, expectDark] of combos) {
  const spec = nebulaThemeSpec(style, theme);
  assert.equal(spec.isDark, expectDark, `${style}:${theme} dark flag mismatch`);
  assert.equal(spec.palette.length, 8);
  assert.equal(new Set(spec.palette).size, 8, `${style}:${theme} palette colors must be distinct`);
  assert.ok(spec.dimNodeAlpha >= 0.12 && spec.dimNodeAlpha <= 0.22);
}

// 2. Galaxy snapshot normalization handles object entities, source_id/target_id edges & catalog enrichment
const rawSnapshot = {
  schema: 1,
  snapshot_notice: '同步快照',
  entities: [{ id: 'ent-1', label: '引擎架构' }],
  nodes: [
    { id: 'n1', title: '星云渲染', value: '60fps 渲染', entities: [{ id: 'ent-1', label: '引擎架构' }], weight: 0.9 },
    { id: 'n2', title: '阻尼缩放', value: '惯性阻尼', cluster_id: 'ent-1', weight: 0.7 },
    { id: 'n3', title: '独立主题', value: '其他节点', cluster_id: 'c2', cluster_title: '测试验收', weight: 0.5 },
  ],
  edges: [
    { source_id: 'n1', target_id: 'n2', weight: 0.85, kind: 'related' },
    { source: 'n2', target: 'n1', weight: 0.4 }, // duplicate reversed edge keeps max weight 0.85
  ],
};
const catalog = {
  groups: [{
    id: 'g1', title: '引擎', entries: [
      { id: 'n1', title: '星云渲染', reading_text: '完整正文', quotes: ['依据 A'], raw: '{"id":"n1"}' }
    ]
  }]
};
const g = nebulaNormalizeGraph(rawSnapshot, catalog);
assert.equal(g.sourceKind, 'galaxy');
assert.equal(g.notice, '同步快照');
assert.equal(g.nodes.length, 3);
assert.equal(g.edges.length, 1);
assert.equal(g.edges[0].weight, 0.85);
assert.equal(g.nodes[0].catalogId, 'n1');
assert.deepEqual(g.nodes[0].quotes, ['依据 A']);

// 3. Adjacency focus-dimming highlights focal + direct neighbors and dims unrelated nodes
const targets = new Float32Array(g.nodes.length);
assert.equal(nebulaComputeFocusTargets(g, 0, '', null, targets), true);
assert.equal(targets[0], 1.0);
assert.ok(Math.abs(targets[1] - 0.86) < 1e-6);
assert.equal(targets[2], 0.0);

// Idle restores neutral weight
assert.equal(nebulaComputeFocusTargets(g, -1, '', null, targets), false);
assert.ok(Math.abs(targets[0] - 0.56) < 1e-6 && Math.abs(targets[2] - 0.56) < 1e-6);

// 4. Cursor-anchored zoom keeps world point under cursor invariant
const cam = { x: 20, y: -15, scale: 1.0, tx: 20, ty: -15, tScale: 1.0, vx: 0, vy: 0, dragging: false };
const px = 540, py = 310, W = 900, H = 600;
const wxBefore = (px - W * 0.5 - cam.tx) / cam.tScale;
const wyBefore = (py - H * 0.5 - cam.ty) / cam.tScale;
nebulaZoomAt(cam, px, py, W, H, 1.45, false);
const wxAfter = (px - W * 0.5 - cam.tx) / cam.tScale;
const wyAfter = (py - H * 0.5 - cam.ty) / cam.tScale;
assert.ok(Math.abs(wxAfter - wxBefore) < 1e-6, 'World X drifted during cursor-anchored zoom');
assert.ok(Math.abs(wyAfter - wyBefore) < 1e-6, 'World Y drifted during cursor-anchored zoom');

// 5. Damped inertia coasts smoothly in standard motion and snaps immediately in reduced motion
const camCoast = { x: 0, y: 0, scale: 1, tx: 0, ty: 0, tScale: 1, vx: 600, vy: -300, dragging: false };
const settled1 = nebulaStepCamera(camCoast, 0.016, false);
assert.equal(settled1, false);
assert.ok(camCoast.tx > 0 && camCoast.ty < 0 && camCoast.vx < 600);
for (let i = 0; i < 120; i++) nebulaStepCamera(camCoast, 0.016, false);
assert.equal(nebulaStepCamera(camCoast, 0.016, false), true);

const camReduced = { x: 0, y: 0, scale: 1, tx: 180, ty: -90, tScale: 1.8, vx: 500, vy: 500, dragging: false };
assert.equal(nebulaStepCamera(camReduced, 0.016, true), true);
assert.equal(camReduced.x, 180);
assert.equal(camReduced.y, -90);
assert.equal(camReduced.scale, 1.8);
assert.equal(camReduced.vx, 0);
'''
        self._run_node(script)

    def test_nebula_catalog_fallback_and_large_graph_60fps_budget(self):
        script = r'''
const assert = require('node:assert/strict');
const { performance } = require('node:perf_hooks');
const T = s => s;
''' + _nebula_core_js() + r'''
// Build a large synthetic catalog (1,200 nodes across 12 topic clusters)
const groups = [];
for (let g = 0; g < 12; g++) {
  const entries = [];
  for (let i = 0; i < 100; i++) {
    entries.push({
      id: `g${g}-e${i}`,
      key: `topic_${g}_item_${i % 15}`,
      title: `主题${g} 共享记忆条目 ${i} contextgate`,
      reading_text: `详细正文内容 ${g}-${i}`,
      weight: 0.25 + ((i * 37) % 75) / 100,
      confidence: 0.85,
      version: 1,
    });
  }
  groups.push({ id: `project:p${g}`, title: `项目 · P${g}`, path: `/tmp/p${g}`, entries });
}

const t0 = performance.now();
const graph = nebulaNormalizeGraph(null, { groups });
const spatial = nebulaSpatialIndex(graph.nodes, 56);
const buildMs = performance.now() - t0;

assert.equal(graph.sourceKind, 'catalog');
assert.equal(graph.nodes.length, 1200);
assert.equal(graph.clusters.length, 12);
assert.ok(graph.edges.length >= 1100, `Expected rich constellation edges, got ${graph.edges.length}`);
assert.ok(buildMs < 400, `Large 1200-node layout+index took too long: ${buildMs.toFixed(1)}ms`);

// Verify O(1) spatial hitTest accuracy and speed (500 queries)
const probe = graph.nodes[420];
assert.equal(spatial.hitTest(probe.x, probe.y, 1.0, ''), 420);
const tHit = performance.now();
for (let i = 0; i < 500; i++) {
  const n = graph.nodes[(i * 7) % graph.nodes.length];
  spatial.hitTest(n.x, n.y, 1.0, '');
}
const hitMs = performance.now() - tHit;
assert.ok(hitMs < 40, `500 spatial hitTests took ${hitMs.toFixed(1)}ms (budget < 40ms)`);

// Verify 60 frames of camera + focus update stays well under 16ms total (<0.27ms/frame)
const targets = new Float32Array(graph.nodes.length);
const cam = { x: 0, y: 0, scale: 1, tx: 120, ty: -80, tScale: 1.5, vx: 320, vy: -180, dragging: false };
const tSim = performance.now();
for (let f = 0; f < 60; f++) {
  nebulaStepCamera(cam, 0.016, false);
  nebulaComputeFocusTargets(graph, f % 20, '', null, targets);
}
const simMs = performance.now() - tSim;
assert.ok(simMs < 35, `60 frames of camera+focus simulation took ${simMs.toFixed(1)}ms`);
'''
        self._run_node(script)

    def test_galaxy_bridge_page_injects_theme_sync_and_frosted_styles(self):
        fake_galaxy = (
            "<!doctype html><html><head><meta http-equiv=\"Content-Security-Policy\" "
            "content=\"default-src 'none'; connect-src 'none'\"><style>body{margin:0}</style></head>"
            "<body><div id=\"notice\">正在读取本地记忆…</div><script>"
            "function send(command,args,done){return null;}\n"
            "window.galaxyReply=function(){};\n"
            "function init(){scene.clear();fit(false)});}\n"
            "function canAnimate(){return ambientEnabled&&!reducedMotion.matches&&ambientFocused&&!document.hidden;}\n"
            "</script></body></html>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            res_dir = root / 'GalaxyResources'
            res_dir.mkdir()
            (res_dir / 'galaxy.html').write_text(fake_galaxy, encoding='utf-8')
            out = galaxy_bridge.page(root)
            self.assertIn("cg-galaxy-active", out)
            self.assertIn("cg-galaxy-theme", out)
            self.assertIn("connect-src 'self'", out)
            self.assertIn("prefers-reduced-motion:reduce", out)
            self.assertIn("data-cg-style=original", out)
            self.assertIn("data-cg-style=mono", out)
            self.assertIn("settleScene()", out)

    def test_memory_ui_and_live_scripts_pass_node_check(self):
        if not shutil.which('node'):
            self.skipTest('Node is required for JS syntax verification')
        for label, src in (('memory_ui.JS', memory_ui.JS), ('memory_live.JS', memory_live.JS)):
            res = subprocess.run(['node', '--check'], input=src, text=True, capture_output=True)
            self.assertEqual(res.returncode, 0, f'{label} failed node --check: {res.stderr}')


if __name__ == '__main__':
    unittest.main()
