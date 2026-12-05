"""Regression tests for t21cgaesthetic + t22cgspot: flagship dual-layer pointer
spotlight (1px near-field border reveal + crisp specular glare across all pages),
sidebar branch expand/collapse elastic slider continuity, Swiss 3-tier KPI cards
& site-wide subtitle alignment, staggered choreography, damped chart tooltip,
three-theme preservation, and quota threshold tiers.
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
from console import quota_ui, router_ui, memory_ui


def _script_between(start, end):
    idx = PAGE.index(start)
    return PAGE[idx:PAGE.index(end, idx)]


class ConsoleAestheticTests(unittest.TestCase):
    def _run_node(self, script):
        if not shutil.which('node'):
            self.skipTest('Node is required for frontend JS verification')
        res = subprocess.run(['node'], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_dual_layer_spotlight_near_field_choreography_and_micro_confirm_runtime(self):
        engine_js = _script_between(
            '// ===== Ambient Pointer Spotlight, Staggered Choreography & Tactile Feedback =====',
            'VIEWS.todo=["todo"];',
        )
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
let timers = [];
const setTimeout = (fn, ms) => { const id = timers.length + 1; timers.push({ id, fn, ms, cleared: false }); return id; };
const clearTimeout = id => { const t = timers.find(x => x.id === id); if (t) t.cleared = true; };

let reduceMotion = false;
const matchMedia = () => ({ matches: reduceMotion });

function makeCard(name, rect, visible = true) {
  const vars = {};
  const anims = [];
  const el = {
    name,
    dataset: {},
    offsetParent: visible ? {} : null,
    style: { setProperty: (k, v) => { vars[k] = v; }, getPropertyValue: k => vars[k] || '' },
    getBoundingClientRect: () => rect,
    closest: sel => sel.includes('.card') ? el : null,
    animate: (frames, opts) => { anims.push({ frames, opts }); return { cancel(){} }; },
    _vars: vars,
    _anims: anims
  };
  return el;
}

const cardA = makeCard('A', { left: 100, top: 200, width: 240, height: 120 });
const cardB = makeCard('B', { left: 360, top: 200, width: 240, height: 120 });
const cardFar = makeCard('Far', { left: 900, top: 200, width: 240, height: 120 });
const hiddenCard = makeCard('H', { left: 0, top: 0, width: 0, height: 0 }, false);
const gapTarget = { closest: () => null };
const modalTarget = { closest: sel => sel.includes('.modal-panel') ? {} : null };
const listeners = {};
const winListeners = {};
const document = {
  hidden: false,
  addEventListener: (ev, fn) => { (listeners[ev] = listeners[ev] || []).push(fn); },
  querySelectorAll: () => [cardA, cardB, cardFar, hiddenCard]
};
const window = {
  innerWidth: 1440,
  innerHeight: 900,
  addEventListener: (ev, fn) => { (winListeners[ev] = winListeners[ev] || []).push(fn); }
};
''' + engine_js + r'''
// 1. Dual-layer spotlight throttles via single rAF and lights hovered card ('1') + adjacent card edge ('near')
initAmbientSpotlight();
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 320, clientY: 242, target: cardA }));
assert.equal(cardA.dataset.spot, undefined, 'Must throttle through rAF before touching styles');
flushRaf();
assert.equal(cardA.dataset.spot, '1');
assert.equal(cardA._vars['--mx'], '220.0px');
assert.equal(cardA._vars['--my'], '42.0px');
assert.equal(cardB.dataset.spot, 'near', 'Adjacent card within 220px must activate near-field 1px border reveal');
assert.equal(cardB._vars['--mx'], '-40.0px');
assert.equal(cardB._vars['--my'], '42.0px');
assert.equal(cardFar.dataset.spot, undefined, 'Cards farther than 220px must remain idle');
assert.equal(hiddenCard.dataset.spot, undefined, 'Hidden cards must be skipped');

// 2. Hovering grid gap between cardA and cardB softly lights both facing edges without direct glare
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 350, clientY: 250, target: gapTarget }));
flushRaf();
assert.equal(cardA.dataset.spot, 'near');
assert.equal(cardB.dataset.spot, 'near');
assert.equal(cardFar.dataset.spot, undefined);

// 3. Moving to cardFar clears stale cardA/cardB spotlight cleanly
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 950, clientY: 250, target: cardFar }));
flushRaf();
assert.equal(cardA.dataset.spot, undefined);
assert.equal(cardB.dataset.spot, undefined);
assert.equal(cardFar.dataset.spot, '1');
assert.equal(cardFar._vars['--mx'], '50.0px');
assert.equal(cardFar._vars['--my'], '50.0px');

// 4. Hovering inside a modal/dropdown clears spotlight immediately without conflict
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 950, clientY: 250, target: modalTarget }));
flushRaf();
assert.equal(cardFar.dataset.spot, undefined);

// 5. Touch events ignored; pointerleave & visibilitychange clear active spotlight
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 164, clientY: 242, target: cardA }));
flushRaf();
assert.equal(cardA.dataset.spot, '1');
listeners.pointermove.forEach(fn => fn({ pointerType: 'touch', clientX: 920, clientY: 220, target: cardFar }));
flushRaf();
assert.equal(cardFar.dataset.spot, undefined);
document.hidden = true;
(listeners.visibilitychange || []).forEach(fn => fn());
assert.equal(cardA.dataset.spot, undefined);
document.hidden = false;
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 164, clientY: 242, target: cardA }));
flushRaf();
assert.equal(cardA.dataset.spot, '1');
listeners.pointerleave.forEach(fn => fn());
assert.equal(cardA.dataset.spot, undefined);

// 6. Reduced motion suppresses spotlight and staggered choreography
reduceMotion = true;
listeners.pointermove.forEach(fn => fn({ pointerType: 'mouse', clientX: 150, clientY: 230, target: cardA }));
flushRaf();
assert.equal(cardA.dataset.spot, undefined);
choreographEntrance('overview');
assert.equal(cardA._anims.length, 0, 'Reduced motion must skip staggered entrance');

// 7. Staggered choreography animates visible items at 38ms intervals and skips hidden
reduceMotion = false;
choreographEntrance('overview');
assert.equal(cardA._anims.length, 1);
assert.equal(cardB._anims.length, 1);
assert.equal(cardFar._anims.length, 1);
assert.equal(hiddenCard._anims.length, 0);
assert.equal(cardA._anims[0].opts.delay, 0);
assert.equal(cardB._anims[0].opts.delay, 38);
assert.equal(cardA._anims[0].frames[0].transform, 'translateY(8px) scale(0.992)');

// 8. Micro-confirm flash sets and auto-clears data-flash="ok"
const btn = { dataset: {} };
flashMicroConfirm(btn);
assert.equal(btn.dataset.flash, 'ok');
timers.filter(t => !t.cleared).forEach(t => t.fn());
assert.equal(btn.dataset.flash, undefined);
'''
        self._run_node(script)

    def test_sidebar_branch_expand_collapse_keeps_sliding_animation_alive(self):
        ind_js = _script_between(
            '// ===== Shared-Element Sliding Indicators',
            '// ===== Ambient Pointer Spotlight',
        )
        guide_js = _script_between('function updatePageGuide(view){', '\nconst VIEWS=')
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
const matchMedia = () => ({ matches: false });
const window = { innerWidth: 1280 };
const PAGE_GUIDES = {
  overview: ['总览', '', []],
  bill: ['花费估算', '', []],
  plat: ['平台对比', '', []],
  sys: ['设置与诊断', '', []],
};
const PAGE_TERMS = {};
const T = s => s;
const esc = s => String(s);

function makeEl(tag, rect, dataV) {
  const classes = new Set();
  const attrs = {};
  const children = [];
  const el = {
    tagName: tag.toUpperCase(),
    dataset: dataV ? { v: dataV } : {},
    children,
    style: {},
    scrollTop: 0,
    scrollLeft: 0,
    _rect: rect || { left: 0, top: 0, width: 0, height: 0 },
    get clientWidth() { return this._rect.width; },
    get offsetWidth() { return this._rect.width; },
    get firstChild() { return children[0] || null; },
    get nextSibling() { return null; },
    set className(v) { classes.clear(); String(v).split(/\s+/).filter(Boolean).forEach(c => classes.add(c)); },
    get className() { return [...classes].join(' '); },
    classList: {
      add: c => classes.add(c),
      remove: c => classes.delete(c),
      contains: c => classes.has(c),
      toggle: (c, on) => on ? classes.add(c) : classes.delete(c),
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
      if (sel === ':scope>.nav-ind-pill') return children.find(c => c.classList.contains('nav-ind-pill')) || null;
      if (sel === ':scope>.nav-ind-rail') return children.find(c => c.classList.contains('nav-ind-rail')) || null;
      if (sel === '.nav-item.on') return el._items ? el._items.find(i => i.classList.contains('on')) || null : null;
      if (sel === '.nav-item') return el._branchItems ? el._branchItems[0] : null;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === '.nav-item') return el._branchItems || [];
      return [];
    },
  };
  return el;
}

const navList = makeEl('div', { left: 10, top: 60, width: 196, height: 600 });
const navOverview = makeEl('button', { left: 10, top: 60, width: 196, height: 38 }, 'overview');
const navBill = makeEl('button', { left: 10, top: 340, width: 196, height: 38 }, 'bill');
const navPlat = makeEl('button', { left: 37, top: 382, width: 169, height: 34 }, 'plat');
const navSys = makeEl('button', { left: 10, top: 538, width: 196, height: 38 }, 'sys');
navList._items = [navOverview, navBill, navPlat, navSys];
navOverview.classList.add('on');

const billBranch = makeEl('div', { left: 10, top: 340, width: 196, height: 38 });
billBranch._branchItems = [navBill, navPlat];

const stubNode = () => ({ textContent: '', hidden: false, title: '', style: {} });
const nodes = {
  'refresh-note': stubNode(),
  'page-title': stubNode(),
  'page-help': stubNode(),
  'dd-period': stubNode(),
  'dd-platform': stubNode(),
  'cost-mode': stubNode(),
  'page-toolbar': stubNode(),
  'filterchip': stubNode(),
};
const $ = id => nodes[id] || null;
const document = {
  body: { dataset: {} },
  createElement: tag => makeEl(tag),
  querySelector: sel => sel === '#sidenav .nav-list' ? navList : null,
  querySelectorAll: sel => sel === '.nav-branch' ? [billBranch] : [],
};
''' + guide_js + '\n' + ind_js + r'''
// Simulate the exact ResizeObserver callback from console/app.py
const fireNavResizeObserver = () => {
  if (Date.now() - (navList.__navAnimAt || 0) < 400) return false;
  syncNavIndicator(true);
  return true;
};

// Initial boot snap on overview
assert.equal(syncNavIndicator(true), true);
flushRaf();
const pill = navList.querySelector(':scope>.nav-ind-pill');
assert.equal(navList.classList.contains('nav-ind-no-anim'), false);
assert.ok(pill.style.transform.startsWith('translate3d(0.00px,0.00px,0)'));

// Scenario A: Open branch (overview -> bill) with scrollbar narrowing list.clientWidth (196 -> 181) + ResizeObserver
navOverview.classList.remove('on');
navBill.classList.add('on');
updatePageGuide('bill');
assert.equal(billBranch.classList.contains('is-open'), true);
assert.equal(navBill.classList.contains('is-current-section'), true);
navList._rect.width = 181;
navBill._rect.width = 181;
navPlat._rect.width = 154;
navSys._rect = { left: 10, top: 656, width: 181, height: 38 }; // pushed down by open .nav-sub
assert.equal(fireNavResizeObserver(), false, 'ResizeObserver must stay suppressed during branch open');
assert.equal(navList.classList.contains('nav-ind-no-anim'), false);
assert.equal(syncNavIndicator(false), true);
assert.equal(navList.classList.contains('nav-ind-no-anim'), false, 'Scenario A must never add nav-ind-no-anim');
assert.ok(pill.style.transform.startsWith('translate3d(0.00px,280.00px,0) scale3d('), pill.style.transform);

// Scenario B: Switch inside open branch (bill -> plat)
navBill.classList.remove('on');
navPlat.classList.add('on');
updatePageGuide('plat');
assert.equal(billBranch.classList.contains('is-open'), true);
assert.equal(navBill.classList.contains('is-current-section'), true);
assert.equal(fireNavResizeObserver(), false);
assert.equal(syncNavIndicator(false), true);
assert.equal(navList.classList.contains('nav-ind-no-anim'), false, 'Scenario B must never add nav-ind-no-anim');
assert.ok(pill.style.transform.startsWith('translate3d(27.00px,322.00px,0) scale3d('), pill.style.transform);

// Scenario C1: Close branch moving to item BELOW branch (plat -> sys shifts up 656 -> 538 + scrollbar gone 181 -> 196)
navPlat.classList.remove('on');
navSys.classList.add('on');
updatePageGuide('sys');
assert.equal(billBranch.classList.contains('is-open'), false);
navList._rect.width = 196;
navSys._rect = { left: 10, top: 538, width: 196, height: 38 };
assert.equal(fireNavResizeObserver(), false, 'ResizeObserver must stay suppressed during branch collapse');
assert.equal(syncNavIndicator(false), true);
assert.equal(navList.classList.contains('nav-ind-no-anim'), false, 'Scenario C1 must never add nav-ind-no-anim');
assert.ok(pill.style.transform.startsWith('translate3d(0.00px,478.00px,0) scale3d('), pill.style.transform);

// Scenario C2: Open branch again then close branch moving ABOVE branch (bill -> overview)
navSys.classList.remove('on');
navBill.classList.add('on');
updatePageGuide('bill');
navList._rect.width = 181;
navBill._rect.width = 181;
syncNavIndicator(false);
navBill.classList.remove('on');
navOverview.classList.add('on');
updatePageGuide('overview');
navList._rect.width = 196;
navOverview._rect.width = 196;
assert.equal(fireNavResizeObserver(), false);
assert.equal(syncNavIndicator(false), true);
assert.equal(navList.classList.contains('nav-ind-no-anim'), false, 'Scenario C2 must never add nav-ind-no-anim');
assert.ok(pill.style.transform.startsWith('translate3d(0.00px,0.00px,0) scale3d('), pill.style.transform);
'''
        self._run_node(script)

    def test_damped_chart_tooltip_glides_smoothly_and_respects_reduced_motion(self):
        tip_js = _script_between("const chartEl=$('chart');", '// 单击数据点=')
        script = r'''
const assert = require('node:assert/strict');
let rafQueue = [];
const requestAnimationFrame = fn => { rafQueue.push(fn); return rafQueue.length; };
const cancelAnimationFrame = () => { rafQueue = []; };
const tipEl = { classList: { add(){}, remove(){} }, style: {}, offsetWidth: 160, innerHTML: '' };
const lineEl = { classList: { add(){}, remove(){} }, style: {} };
const dotEl = { classList: { add(){}, remove(){}, toggle(){} }, style: {} };
const chartSvgEl = {
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 244 })
};
const nodes = { chart: chartSvgEl, charttip: tipEl, chartline: lineEl, chartdot: dotEl };
const $ = id => nodes[id];
const T = s => s;
const esc = s => String(s);
const tok = n => String(Math.round(n));
const money = n => '$' + Number(n).toFixed(2);
const matchMedia = () => ({ matches: false });
let chartMetric = 'tokens';
let chartPts = [
  { x: 10, y: 120, label: '01-01', tokens: 1000, cost: 1, missing: false },
  { x: 790, y: 30, label: '01-02', tokens: 9000, cost: 9, missing: false }
];
''' + tip_js + r'''
// First hover snaps immediately to point 0
drawTip({ clientX: 10 });
const firstLine = lineEl.style.transform;
assert.equal(firstLine, 'translate3d(10.0px,0,0)');

// Moving to point 1 starts smooth damped glide rather than jumping straight to 790
drawTip({ clientX: 790 });
assert.ok(rafQueue.length > 0, 'Expected damped rAF step to be scheduled');
const step1 = rafQueue.shift();
step1();
const midMatch = /translate3d\(([\d.]+)px/.exec(lineEl.style.transform);
assert.ok(midMatch, 'Line transform must remain translate3d');
const midX = Number(midMatch[1]);
assert.ok(midX > 10 && midX < 790, `Expected smooth intermediate x between 10 and 790, got ${midX}`);

// Stepping through rAF converges cleanly to 790
for (let i = 0; i < 60 && rafQueue.length; i++) {
  rafQueue.shift()();
}
assert.equal(lineEl.style.transform, 'translate3d(790.0px,0,0)');
'''
        self._run_node(script)

    def test_kpi_subtitles_atomic_segments_and_no_orphan_wrap(self):
        summary_js = _script_between('function renderSummary(d){', 'function renderPlatformTable(d){')
        script = r'''
const assert = require('node:assert/strict');
const els = Object.fromEntries(
  ['c-req','c-req-s','c-act','c-act-s','c-act-free','c-save','c-save-s','c-save-sub','c-ms','c-ms-s','c-tps']
    .map(id => [id, { textContent: '', innerHTML: '' }])
);
const $ = id => els[id];
const T = s => s;
const Tc = (n, zh) => zh;
const compact = n => String(n ?? 0);
const num = n => Number(n ?? 0).toLocaleString('en-US');
const money = n => '$' + Number(n ?? 0).toFixed(2);
const tps = n => Number(n ?? 0).toFixed(1);
const dnA = () => '';
const nsp = (v, f, txt, tag) => `<${tag || 'span'}>${txt}</${tag || 'span'}>`;
const setNum = (el, v, f, fb) => { el.textContent = v == null ? fb : String(v); };
const reconcile = (el, html) => { el.innerHTML = html; };
const groupParts = s => ({
  uncached: s.uncached_input_tokens || 0,
  out: s.output_tokens || 0,
  cached: s.cached_tokens || 0,
  cwrite: s.cache_write_tokens || 0,
  inp: s.input_tokens || 0,
  total: (s.input_tokens || 0) + (s.output_tokens || 0),
  cacheTotal: (s.cached_tokens || 0) + (s.cache_write_tokens || 0),
  hit: 91.2,
});
let isOfficial = true;
const officialMode = () => isOfficial;
''' + summary_js + r'''
renderSummary({
  summary: {
    requests: 12000, pending_requests: 0, failed_requests: 3,
    input_tokens: 1000000, output_tokens: 200000, cached_tokens: 800000,
    cache_write_tokens: 50000, uncached_input_tokens: 150000,
    cost_actual_usd: 123.45, unpriced_tokens: 754000, unpriced_requests: 9922,
    free_tokens: 1200, local_router_tokens: 3400,
    cache_saved_usd: 88.2, cache_cost_saved_pct: 74,
    mean_ms: 4200, timed_requests: 11000, output_tps: 68.4, tps_requests: 9000, tps_median: 54.2,
  }
});
// Card 2 official unpriced requests must stay inside one atomic .kpi-seg span so "请求" never orphans
assert.match(els['c-act-free'].innerHTML, /<span class="kpi-seg"><span>9,922<\/span> 请求<\/span>/);
// All 4 cards use uniform .kpi-row + .kpi-seg structure
for (const id of ['c-req-s', 'c-act-s', 'c-act-free', 'c-save-s', 'c-save-sub', 'c-tps', 'c-ms-s']) {
  assert.ok(els[id].innerHTML.includes('class="kpi-row"'), `${id} missing .kpi-row`);
  assert.ok(els[id].innerHTML.includes('class="kpi-seg"'), `${id} missing .kpi-seg`);
}
'''
        self._run_node(script)

    def test_dual_layer_spotlight_kpi_grid_subtitles_quota_tiers_and_three_themes(self):
        # 1. Elastic bounce token, zero-jitter optical bolding, dual-layer 1px border reveal + specular glare, KPI alignment
        for needle in (
            '--ease-bounce:cubic-bezier(0.34,1.32,0.64,1)',
            '--dur-fast:160ms',
            '--dur-mid:220ms',
            '--dur-slow:280ms',
            'text-shadow:0 0 .45px currentColor',
            'transform:scale(.97)',
            'var(--ease-bounce)',
            'padding:1px',
            '-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0)',
            '-webkit-mask-composite:xor',
            'mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0)',
            'mask-composite:exclude',
            'radial-gradient(165px circle at var(--mx,-999px) var(--my,-999px),var(--spot-b1)',
            'radial-gradient(170px circle at var(--mx,-999px) var(--my,-999px),var(--spot-g)',
            '[data-spot="1"]::before{opacity:1}',
            '[data-spot="near"]::before{opacity:.85}',
            '[data-spot="1"]::after{opacity:1}',
            '.grid>.card .v{padding-bottom:13px;border-bottom:1px solid',
            '.grid>.card .s .kpi-seg{display:inline-flex;align-items:baseline;gap:3px;white-space:nowrap}',
            '.grid>.card .c-tps{display:block;width:auto;padding:0;margin-top:0;border:0;border-radius:0;background:transparent',
            '@keyframes cgLiveHalo',
            '@keyframes cgDotHalo',
            '[data-flash="ok"]',
            '.quota-window.quota-healthy progress',
            '.quota-window.quota-warn progress',
            '.quota-window.quota-low progress',
            '.chart-summary',
            '.cs-pill',
            '.router-badge.speed',
        ):
            self.assertIn(needle, POLISH_MOTION_CSS, f'Missing flagship aesthetic CSS rule: {needle}')

        # 2. Old bloated 300px muddy purple/gray single-layer spotlight is completely gone
        self.assertNotIn('radial-gradient(300px circle', POLISH_MOTION_CSS)
        self.assertNotIn('rgba(155,114,203,.06)', POLISH_MOTION_CSS)

        # 3. Full-site spotlight selectors cover all major cards/panels across ContextGate
        for sel in (
            '.grid>.card', 'section:not([data-view=group])', '.ovhalf', '.quota-card',
            '.tile', '.wb-item', '.scard', '.router-quota-provider', '.router-setting-card',
            '.router-stat', '.memory-topic', '.memory-export', '.git-row', '.ux-advanced',
        ):
            self.assertIn(sel, PAGE, f'Missing full-site spotlight selector: {sel}')

        # 4. 400ms ResizeObserver guard preserved on nav-list, cost-mode, chart-tabs, and memory-tabs
        self.assertGreaterEqual(PAGE.count('__segAnimAt||0)<400'), 3)
        self.assertIn('__navAnimAt||0)<400', PAGE)
        self.assertIn('id="chart-summary"', PAGE)

        # 5. Quota UI emits semantic threshold tier classes
        self.assertIn("quota-healthy", quota_ui.JS)
        self.assertIn("quota-warn", quota_ui.JS)
        self.assertIn("quota-low", quota_ui.JS)

        # 6. All 3 themes x 2 modes keep bespoke dual-layer spotlight tokens (--spot-b1/--spot-b2/--spot-g)
        for theme_sel in (
            ':root[data-style=prism][data-theme=dark]{--spot-b1:',
            ':root[data-style=prism][data-theme=warm]{--spot-b1:',
            ':root[data-style=original][data-theme=dark]{--spot-b1:',
            ':root[data-style=original][data-theme=warm]{--spot-b1:',
            ':root[data-style=mono][data-theme=dark]{--spot-b1:',
            ':root[data-style=mono][data-theme=warm]{--spot-b1:',
        ):
            self.assertIn(theme_sel, POLISH_MOTION_CSS, f'Missing per-theme dual-layer spotlight token: {theme_sel}')

        # 7. Balanced CSS braces and SURFACE_CSS still strictly last before </style>
        css_only = PAGE.split('<style>', 1)[1].split('</style>', 1)[0]
        stripped = re.sub(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '', css_only, flags=re.S)
        self.assertEqual(stripped.count('{'), stripped.count('}'), 'Unbalanced CSS braces in PAGE')
        self.assertEqual(PAGE.index(SURFACE_CSS) + len(SURFACE_CSS) + 1, PAGE.index('</style>'))

        # 8. Zero layout-thrashing transition properties in POLISH_MOTION_CSS
        for forbidden in ('transition:height', 'transition:width', 'transition:top', 'transition:left'):
            self.assertNotIn(forbidden, POLISH_MOTION_CSS)

        # 9. All embedded scripts and standalone UI module scripts pass node --check
        if shutil.which('node'):
            for idx, script in enumerate(re.findall(r'<script>([\s\S]*?)</script>', PAGE), 1):
                res = subprocess.run(['node', '--check'], input=script, text=True, capture_output=True)
                self.assertEqual(res.returncode, 0, f'PAGE <script> #{idx} failed node --check: {res.stderr}')
            for name, mod in (('quota_ui', quota_ui), ('router_ui', router_ui), ('memory_ui', memory_ui)):
                res = subprocess.run(['node', '--check'], input=mod.JS, text=True, capture_output=True)
                self.assertEqual(res.returncode, 0, f'{name}.JS failed node --check: {res.stderr}')


if __name__ == '__main__':
    unittest.main()
