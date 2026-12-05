"""Regression tests for t20cguimax: monotone spline chart, null-gap bridging,
GPU shared-element sliding indicators, three-theme craft, and relaxed motion rhythm.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from console.app import PAGE, POLISH_MOTION_CSS
from console.surface_ui import CSS as SURFACE_CSS


def _script_between(start, end):
    idx = PAGE.index(start)
    return PAGE[idx:PAGE.index(end, idx)]


class ConsoleUIMaxTests(unittest.TestCase):
    def _run_node(self, script):
        if not shutil.which('node'):
            self.skipTest('Node is required for frontend JS verification')
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_hitrate_null_gap_splits_segments_and_never_drops_to_zero(self):
        chart_js = _script_between('function chartBuckets(', 'let chartResizeTimer;')
        tip_js = _script_between('const chartEl=$(\'chart\');', '// 单击数据点=')
        script = r'''
const assert = require('node:assert/strict');
let svgHtml = '', maxText = '', labelsHtml = '';
const tipClasses = new Set(), lineClasses = new Set(), dotClasses = new Set();
const tipEl = {
  classList: { add: c => tipClasses.add(c), remove: c => tipClasses.delete(c), contains: c => tipClasses.has(c) },
  style: {}, offsetWidth: 160, innerHTML: ''
};
const lineEl = {
  classList: { add: c => lineClasses.add(c), remove: c => lineClasses.delete(c), contains: c => lineClasses.has(c) },
  style: {}
};
const dotEl = {
  classList: {
    add: c => dotClasses.add(c),
    remove: c => dotClasses.delete(c),
    toggle: (c, on) => on ? dotClasses.add(c) : dotClasses.delete(c),
    contains: c => dotClasses.has(c)
  },
  style: {}
};
const noopClassList = { add(){}, remove(){} };
const chartSvgEl = {
  classList: noopClassList,
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 170 }),
  addEventListener(){}, setAttribute(){}
};
const nodes = {
  chart: chartSvgEl,
  chartmax: { classList: noopClassList, get textContent(){ return maxText; }, set textContent(v){ maxText = v; } },
  'chart-labels': { classList: noopClassList, clientWidth: 640 },
  'chart-note': { classList: noopClassList },
  charttip: tipEl,
  chartline: lineEl,
  chartdot: dotEl
};
const $ = id => nodes[id];
const T = s => s;
const esc = s => String(s);
const tok = n => String(Math.round(n));
const money = n => '$' + Number(n).toFixed(2);
const setSvg = (el, html) => { svgHtml = html; };
const reconcile = (el, html) => { labelsHtml = html; };
const window = { matchMedia: () => ({ matches: true }) };
const matchMedia = window.matchMedia;
const requestAnimationFrame = fn => { fn(0); return 1; };
const cancelAnimationFrame = () => {};
let chartMode = 'total';
let lastData = {
  updated_at: new Date('2026-10-15T12:00:00Z').getTime() / 1000,
  series: [
    { day: '2026-06-10', tokens: 1000, cost: 1, cached: 600, input: 1000, hitrate: 60 },
    { day: '2026-07-10', tokens: 1000, cost: 1, cached: 800, input: 1000, hitrate: 80 },
    // 2026-08 intentionally absent -> hitrate === null (no input)
    { day: '2026-09-10', tokens: 1000, cost: 1, cached: 900, input: 1000, hitrate: 90 },
    { day: '2026-10-10', tokens: 1000, cost: 1, cached: 700, input: 1000, hitrate: 70 }
  ]
};
''' + chart_js + '\n' + tip_js + r'''
chartMetric = 'hitrate';
renderChart();

// 1. Upgraded from polyline/polygon to smooth spline paths
assert.ok(!svgHtml.includes('<polyline'), 'Legacy polyline must be replaced by smooth cubic path');
assert.ok(!svgHtml.includes('<polygon'), 'Legacy polygon must be replaced by smooth area path');

// 2. Two separate contiguous valid runs ([06,07] and [09,10]) + 1 dashed gap bridge across 2026/08
const lineMatches = [...svgHtml.matchAll(/class="chart-line"[^>]*d="([^"]+)"/g)].map(m => m[1]);
const areaMatches = [...svgHtml.matchAll(/class="chart-area"[^>]*d="([^"]+)"/g)].map(m => m[1]);
const gapMatches = [...svgHtml.matchAll(/class="chart-gap"[^>]*d="([^"]+)"/g)].map(m => m[1]);
assert.equal(lineMatches.length, 2, 'Expected 2 disjoint line paths around missing 2026/08');
assert.equal(areaMatches.length, 2, 'Expected 2 disjoint area paths around missing 2026/08');
assert.equal(gapMatches.length, 1, 'Expected 1 subtle dashed bridge across 2026/08');
assert.ok(svgHtml.includes('stroke-dasharray="4 4"'), 'Gap bridge must use dashed stroke');

// 3. 2026/08 (middle x = 400.0) must NEVER drop to baseline y = 162.0 (0%) in line/area/dots
assert.equal(chartPts.length, 5);
assert.equal(chartPts[2].day, '2026-08');
assert.equal(chartPts[2].hitrate, null);
assert.equal(chartPts[2].missing, true);
assert.ok(chartPts[2].y < 50, 'Missing month hover anchor should sit on bridge between 80% and 90%, not at 0% (162)');
for (const d of lineMatches) {
  assert.ok(!d.includes('400.0,162.0'), 'Null month must never pull curve down to 0% baseline');
}
const dotIdx = [...svgHtml.matchAll(/class="chart-dot" data-idx="(\d+)"/g)].map(m => Number(m[1]));
assert.deepEqual(dotIdx, [0, 1, 3, 4], 'No solid dot should be placed for missing 2026/08');

// 4. Hovering missing 2026/08 still shows "无输入", vertical hairline, and hollow dot on bridge
drawTip({ clientX: 400 });
assert.ok(tipClasses.has('show'));
assert.ok(lineClasses.has('show'));
assert.ok(dotClasses.has('show'));
assert.ok(dotClasses.has('is-missing'), 'Hover dot should switch to hollow missing state');
assert.ok(tipEl.innerHTML.includes('2026/08') && tipEl.innerHTML.includes('无输入'));
assert.ok(tipEl.style.transform.startsWith('translate3d('));
assert.ok(lineEl.style.transform.startsWith('translate3d('));

// 5. Hovering a valid month clears is-missing and displays hitrate %
drawTip({ clientX: 8 });
assert.ok(!dotClasses.has('is-missing'));
assert.ok(tipEl.innerHTML.includes('60.0%'));

// 6. Genuine 0% hitrate (input > 0, cached === 0) IS plotted at baseline y = 162.0 (not treated as missing)
const builtZero = chartBuildPaths([10, 110, 210], [0.8, 0, 0.6], 170, 8);
assert.equal(builtZero.runs.length, 1);
assert.equal(builtZero.bridges.length, 0);
assert.equal(builtZero.ys[1], 162);

// 7. Single isolated point surrounded by nulls renders cleanly without dropping to 0%
lastData = {
  updated_at: new Date('2026-09-15T12:00:00Z').getTime() / 1000,
  series: [
    { day: '2026-07-10', tokens: 0, cost: 0, cached: 0, input: 0, hitrate: null },
    { day: '2026-08-10', tokens: 500, cost: 0.5, cached: 375, input: 500, hitrate: 75 },
    { day: '2026-09-10', tokens: 0, cost: 0, cached: 0, input: 0, hitrate: null }
  ]
};
renderChart();
assert.ok(!svgHtml.includes('class="chart-line"'), 'Single isolated point has no fake line to 0%');
assert.equal([...svgHtml.matchAll(/class="chart-dot"/g)].length, 1);
'''
        self._run_node(script)

    def test_monotone_cubic_spline_strictly_bounded_no_overshoot(self):
        spline_js = _script_between('function monotoneCubicPath(', 'function paintChart(')
        script = spline_js + r'''
const assert = require('node:assert/strict');
const pad = 8, H = 170, minY = pad, maxY = H - pad;

// Evaluate every cubic Bezier segment of an SVG path and verify strict monotonicity & [minY, maxY] bounds
function verifySpline(fs) {
  const xs = fs.map((_, i) => pad + i * (800 - 2 * pad) / (fs.length - 1));
  const built = chartBuildPaths(xs, fs, H, pad);
  assert.equal(built.lines.length, 1);
  const d = built.lines[0];
  assert.ok(d.startsWith('M '), 'Path must start with M');
  if (fs.length >= 3) assert.ok(d.includes(' C '), '3+ points must generate cubic Bezier spline');
  const tokens = d.trim().split(/\s+/);
  let i = 0, cur = null;
  const segs = [];
  while (i < tokens.length) {
    const cmd = tokens[i++];
    if (cmd === 'M') {
      cur = tokens[i++].split(',').map(Number);
    } else if (cmd === 'C') {
      const c1 = tokens[i++].split(',').map(Number);
      const c2 = tokens[i++].split(',').map(Number);
      const p2 = tokens[i++].split(',').map(Number);
      segs.push([cur, c1, c2, p2]);
      cur = p2;
    } else if (cmd === 'L') {
      const p2 = tokens[i++].split(',').map(Number);
      segs.push([cur, cur, p2, p2]);
      cur = p2;
    }
  }
  assert.equal(segs.length, fs.length - 1);
  for (const [p0, c1, c2, p3] of segs) {
    const lo = Math.min(p0[1], p3[1]) - 0.15;
    const hi = Math.max(p0[1], p3[1]) + 0.15;
    for (let k = 0; k <= 50; k++) {
      const t = k / 50, mt = 1 - t;
      const y = mt*mt*mt*p0[1] + 3*mt*mt*t*c1[1] + 3*mt*t*t*c2[1] + t*t*t*p3[1];
      assert.ok(y >= minY - 0.05 && y <= maxY + 0.05, `Spline overshot chart bounds: y=${y} not in [${minY}, ${maxY}]`);
      assert.ok(y >= lo && y <= hi, `Spline broke monotonicity: y=${y} outside [${lo}, ${hi}]`);
    }
  }
}

// Extreme step transitions that break naive Catmull-Rom splines
verifySpline([0, 0, 1, 1, 0, 0, 1, 0]);
verifySpline([0.98, 1.0, 0.99, 0.0, 0.0, 0.02, 0.95, 1.0]);
verifySpline([0, 0.5, 1, 0.5, 0]);
verifySpline([0.4, 0.8]);
'''
        self._run_node(script)

    def test_sliding_indicators_nav_and_segmented_controls_gpu_zero_flicker(self):
        start_marker = '// ===== Shared-Element Sliding Indicators'
        end_marker = "document.querySelectorAll('.memory-tabs').forEach(el=>syncSegThumb(el,':scope>button.on',instant));\n}"
        idx = PAGE.index(start_marker)
        ind_js = PAGE[idx:PAGE.index(end_marker, idx) + len(end_marker)]
        script = r'''
const assert = require('node:assert/strict');
let rafQueue = [];
const requestAnimationFrame = fn => { rafQueue.push(fn); return rafQueue.length; };
const flushRaf = () => {
  for (let guard = 0; guard < 10 && rafQueue.length; guard++) {
    const q = rafQueue; rafQueue = [];
    q.forEach(fn => fn());
  }
};
let reduceMotion = false;
const matchMedia = () => ({ matches: reduceMotion });
const window = { innerWidth: 1280 };
const getComputedStyle = el => ({ borderLeftWidth: el._bl || '1px', borderTopWidth: el._bt || '1px' });

function makeEl(tag, rect) {
  const classes = new Set();
  const attrs = {};
  const children = [];
  const el = {
    tagName: tag.toUpperCase(),
    children,
    style: {},
    scrollTop: 0,
    scrollLeft: 0,
    _rect: rect || { left: 0, top: 0, width: 0, height: 0 },
    get clientWidth() { return this._rect.width; },
    get firstChild() { return children[0] || null; },
    get nextSibling() { return null; },
    set className(v) { classes.clear(); String(v).split(/\s+/).filter(Boolean).forEach(c => classes.add(c)); },
    get className() { return [...classes].join(' '); },
    classList: {
      add: c => classes.add(c),
      remove: c => classes.delete(c),
      contains: c => classes.has(c),
      toggle: (c, on) => on ? classes.add(c) : classes.delete(c)
    },
    setAttribute: (k, v) => { attrs[k] = String(v); },
    getAttribute: k => attrs[k],
    getBoundingClientRect: () => el._rect,
    insertBefore(node, ref) {
      const idx = ref ? children.indexOf(ref) : -1;
      if (idx >= 0) children.splice(idx, 0, node); else children.unshift(node);
      return node;
    },
    querySelector(sel) {
      if (sel === ':scope>.seg-thumb') return children.find(c => c.classList.contains('seg-thumb')) || null;
      if (sel === ':scope>.nav-ind-pill') return children.find(c => c.classList.contains('nav-ind-pill')) || null;
      if (sel === ':scope>.nav-ind-rail') return children.find(c => c.classList.contains('nav-ind-rail')) || null;
      if (sel === '.nav-item.on') return el._active || null;
      if (sel === ':scope>button[aria-pressed="true"]') return children.find(c => c.tagName === 'BUTTON' && c.getAttribute('aria-pressed') === 'true') || null;
      if (sel === ':scope>button.on') return children.find(c => c.tagName === 'BUTTON' && c.classList.contains('on')) || null;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === ':scope>button') return children.filter(c => c.tagName === 'BUTTON');
      return [];
    }
  };
  return el;
}

const navList = makeEl('div', { left: 10, top: 60, width: 196, height: 600 });
const navOverview = makeEl('button', { left: 10, top: 60, width: 196, height: 38 });
const navSubPlat = makeEl('button', { left: 37, top: 210, width: 169, height: 34 });
navList._active = navOverview;

const costModeEl = makeEl('div', { left: 500, top: 100, width: 220, height: 36 });
const cmActual = makeEl('button', { left: 504, top: 104, width: 104, height: 28 });
const cmOfficial = makeEl('button', { left: 610, top: 104, width: 104, height: 28 });
cmActual.setAttribute('aria-pressed', 'true');
cmOfficial.setAttribute('aria-pressed', 'false');
costModeEl.children.push(cmActual, cmOfficial);

const chartTabsEl = makeEl('div', { left: 40, top: 300, width: 260, height: 34 });
const tab7d = makeEl('button', { left: 44, top: 303, width: 52, height: 28 });
const tab30d = makeEl('button', { left: 98, top: 303, width: 64, height: 28 });
const tabYear = makeEl('button', { left: 164, top: 303, width: 60, height: 28 });
const tabTotal = makeEl('button', { left: 226, top: 303, width: 66, height: 28 });
tab7d.classList.add('on');
chartTabsEl.children.push(tab7d, tab30d, tabYear, tabTotal);

const document = {
  createElement: tag => makeEl(tag),
  querySelector: sel => sel === '#sidenav .nav-list' ? navList : null,
  querySelectorAll: sel => sel === '.memory-tabs' ? [] : []
};
const $ = id => ({ 'cost-mode': costModeEl, 'chart-tabs': chartTabsEl }[id] || null);
''' + ind_js + r'''
// 1. Initial placement snaps without fly-in animation, then re-enables transitions on rAF
assert.equal(syncAllSlidingIndicators(true), undefined);
assert.ok(navList.classList.contains('has-indicator'));
assert.ok(navList.classList.contains('nav-ind-no-anim'), 'First paint must suppress transition to prevent flicker');
const pill = navList.querySelector(':scope>.nav-ind-pill');
const rail = navList.querySelector(':scope>.nav-ind-rail');
assert.ok(pill.style.transform.includes('translate3d(0.00px,0.00px,0)'));
assert.equal(pill.style.opacity, '1');
flushRaf();
assert.ok(!navList.classList.contains('nav-ind-no-anim'), 'Transitions must re-enable after initial paint');

// 2. Switching to indented sub-item animates smoothly (no-anim NOT added) with GPU translate3d + scale3d
navList._active = navSubPlat;
assert.equal(syncNavIndicator(false), true);
assert.ok(!navList.classList.contains('nav-ind-no-anim'), 'Normal nav click must animate smoothly');
assert.ok(pill.style.transform.startsWith('translate3d(27.00px,150.00px,0) scale3d('));
assert.ok(rail.style.transform.startsWith('translate3d(27.00px,'));

// 3. Narrow horizontal mode moves rail to bottom edge and scales horizontally
window.innerWidth = 640;
assert.equal(syncNavIndicator(false), true);
assert.ok(rail.style.transform.includes(',1,1)'), 'Horizontal rail must scaleX cleanly');
window.innerWidth = 1280;

// 4. Cost-mode segmented thumb slides from left button to right button via GPU translate3d
assert.ok(costModeEl.classList.contains('seg-hosted'));
const cmThumb = costModeEl.querySelector(':scope>.seg-thumb');
assert.ok(cmThumb.style.transform.startsWith('translate3d(3.00px,3.00px,0)'));
cmActual.setAttribute('aria-pressed', 'false');
cmOfficial.setAttribute('aria-pressed', 'true');
assert.equal(syncSegThumb(costModeEl, ':scope>button[aria-pressed="true"]', false), true);
assert.ok(!costModeEl.classList.contains('seg-no-anim'));
assert.ok(cmThumb.style.transform.startsWith('translate3d(109.00px,3.00px,0)'));

// 5. Chart-tabs segmented thumb adapts dynamically across variable button widths (52px -> 64px)
assert.ok(chartTabsEl.classList.contains('seg-hosted'));
const ctThumb = chartTabsEl.querySelector(':scope>.seg-thumb');
const t0 = ctThumb.style.transform;
tab7d.classList.remove('on');
tab30d.classList.add('on');
assert.equal(syncSegThumb(chartTabsEl, ':scope>button.on', false), true);
const t1 = ctThumb.style.transform;
assert.notEqual(t0, t1);
assert.ok(t1.startsWith('translate3d(57.00px,2.00px,0) scale3d('));

// 6. Hidden container (width 0) safely returns false without breaking thumb state
const hiddenEl = makeEl('div', { left: 0, top: 0, width: 0, height: 0 });
const hiddenBtn = makeEl('button', { left: 0, top: 0, width: 0, height: 0 });
hiddenBtn.classList.add('on');
hiddenEl.children.push(hiddenBtn);
assert.equal(syncSegThumb(hiddenEl, ':scope>button.on', false), false);

// 7. Reduced motion snaps cleanly
reduceMotion = true;
tab30d.classList.remove('on');
tabTotal.classList.add('on');
syncSegThumb(chartTabsEl, ':scope>button.on', false);
assert.ok(chartTabsEl.classList.contains('seg-no-anim'));
flushRaf();
assert.ok(!chartTabsEl.classList.contains('seg-no-anim'));
'''
        self._run_node(script)

    def test_three_themes_relaxed_motion_rhythm_and_surface_css_invariants(self):
        # 1. Relaxed motion tokens & exact user-confirmed durations preserved
        for needle in (
            '--ease-spring:cubic-bezier(0.22,1,0.36,1)',
            '--ease-snappy:cubic-bezier(0.2,0,0,1)',
            '--dur-fast:160ms',
            '--dur-mid:220ms',
            '--dur-slow:280ms',
            'const t=(now-t0)/260;',
            'const t0=performance.now(),dur=280,',
            'duration:240,delay:Math.min(rise++,4)*24',
            "duration:280,easing:'cubic-bezier(0.22,1,0.36,1)'",
            "duration:220,easing:'cubic-bezier(0.22,1,0.36,1)'",
            "duration:170,easing:'cubic-bezier(0.2,0,0,1)'",
            'prefers-reduced-motion:reduce',
        ):
            self.assertIn(needle, PAGE, f'Relaxed motion rhythm token missing: {needle}')

        # 2. All 3 theme families x 2 modes keep distinct bespoke craft in POLISH_MOTION_CSS
        for needle in (
            ':root[data-style=prism][data-theme=dark] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=prism][data-theme=warm] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=prism] #sidenav .nav-list .nav-ind-rail',
            ':root[data-style=original][data-theme=dark] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=original][data-theme=warm] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=mono][data-theme=dark] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=mono][data-theme=warm] #sidenav .nav-list .nav-ind-pill',
            ':root[data-style=prism] .seg-thumb',
            ':root[data-style=original][data-theme=dark] .seg-thumb',
            ':root[data-style=original][data-theme=warm] .seg-thumb',
            ':root[data-style=mono][data-theme=dark] .seg-thumb',
            ':root[data-style=mono][data-theme=warm] .seg-thumb',
            ':root[data-theme] #chartdot',
            ':root[data-theme] #charttip',
        ):
            self.assertIn(needle, POLISH_MOTION_CSS, f'Missing theme/component craft selector: {needle}')

        # 3. GPU-only discipline: no layout-thrashing transition properties in POLISH_MOTION_CSS
        for forbidden in ('transition:height', 'transition:width', 'transition:top', 'transition:left'):
            self.assertNotIn(forbidden, POLISH_MOTION_CSS)

        # 4. SURFACE_CSS remains the exact last style block before </style>
        self.assertEqual(PAGE.index(SURFACE_CSS) + len(SURFACE_CSS) + 1, PAGE.index('</style>'))

        # 5. All embedded <script> blocks parse cleanly in Node
        if shutil.which('node'):
            for idx, script in enumerate(re.findall(r'<script>([\s\S]*?)</script>', PAGE), 1):
                res = subprocess.run(['node', '--check'], input=script, text=True, capture_output=True)
                self.assertEqual(res.returncode, 0, f'Embedded script #{idx} syntax error: {res.stderr}')


if __name__ == '__main__':
    unittest.main()
