"""The self-contained HTML story page.

No CDN, no webfont, no network request: one file you can email or attach to a
ticket. Every chart is inline SVG generated from the same numbers the CLI
prints, so the page and the terminal can never disagree.

A small inline script adds progressive enhancement on top of a page that is
complete without it: a dark/light theme toggle, a theme filter and a search box
for the timeline, per-month expand buttons and a scroll-spy table of contents.
The script makes no network request and stores nothing except the chosen theme
in ``localStorage``.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
from collections import Counter
from dataclasses import dataclass

from . import __version__
from .classify import classify
from .history import History
from .metrics import (
    HOTSPOT_HIGH,
    Coupling,
    Hotspot,
    MonthPoint,
    bus_factor,
    cochange,
    findings,
    hotspots,
    knowledge_concentration,
    monthly,
    size_distribution,
)
from .onboard import onboard

THEMES = ("auto", "dark", "light")
STACK_KEYS = ("feature", "fix", "refactor", "other")
STACK_LABELS = {"feature": "Feature", "fix": "Fix", "refactor": "Refactor", "other": "Other"}
QUADRANT_LEGEND = (
    ("danger", "high churn + high complexity", "fix"),
    ("churny", "high churn only", "docs"),
    ("fragile", "high complexity only", "refactor"),
    ("stable", "low on both axes", "other"),
)
TIMELINE_VISIBLE = 8
TIMELINE_LIMIT = 30
# Under this many commits the timeline embeds up to TIMELINE_LIMIT commits per
# month so every commit can be expanded in place; bigger histories keep the page
# small and embed only what is visible by default.
TIMELINE_FULL_THRESHOLD = 500

_LIGHT_TOKENS = """
  color-scheme: light;
  --bg:#f3f6fb; --panel:#ffffff; --panel-2:#f1f5f9;
  --line:#d9e2ee; --line-soft:rgba(148,163,184,.28);
  --text:#0f172a; --muted:#526074; --dim:#8595ab;
  --accent:#0e7490; --accent-2:#2563eb;
  --c-feature:#16a34a; --c-fix:#dc2626; --c-refactor:#2563eb; --c-docs:#b45309;
  --c-test:#7c3aed; --c-build:#0891b2; --c-release:#334155; --c-chore:#64748b;
  --c-other:#94a3b8;
"""

_CSS = """
:root { color-scheme: dark;
  --bg:#0b0f17; --panel:#121826; --panel-2:#0f1622;
  --line:#263042; --line-soft:rgba(38,48,66,.55);
  --text:#e5e7eb; --muted:#8b9bb4; --dim:#5b6b82;
  --accent:#22d3ee; --accent-2:#60a5fa;
  --c-feature:#4ade80; --c-fix:#ff5f5f; --c-refactor:#60a5fa; --c-docs:#fbbf24;
  --c-test:#c084fc; --c-build:#67e8f9; --c-release:#e5e7eb; --c-chore:#6b7280;
  --c-other:#6b7280;
  --radius:14px;
}
@media (prefers-color-scheme: light) { :root:not([data-theme="dark"]) { __LIGHT__ } }
:root[data-theme="light"] { __LIGHT__ }
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin:0; background:var(--bg); color:var(--text);
  font:15px/1.55 ui-sans-serif,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased; }
a { color:var(--accent); text-decoration:none; }
.wrap { max-width:1180px; margin:0 auto; padding:0 28px 80px; }
.topline { position:sticky; top:0; z-index:20; display:flex; align-items:center; gap:16px;
  padding:12px 0; background:var(--bg); background:color-mix(in srgb,var(--bg) 86%,transparent);
  backdrop-filter:blur(10px); border-bottom:1px solid var(--line); }
.brand { display:flex; align-items:center; gap:8px; font-weight:700; letter-spacing:-.01em; }
.brand .logo { color:var(--accent); font-size:12px; }
.toc { display:flex; flex-wrap:wrap; gap:2px; flex:1; }
.toc a { color:var(--muted); font-size:12.5px; padding:5px 9px; border-radius:8px; }
.toc a:hover { color:var(--text); background:var(--panel); }
.toc a.active { color:var(--text); background:var(--panel); box-shadow:inset 0 0 0 1px var(--line); }
.ghost { background:var(--panel); color:var(--muted); border:1px solid var(--line);
  border-radius:999px; padding:6px 12px; font:inherit; font-size:12px; cursor:pointer;
  white-space:nowrap; }
.ghost:hover { color:var(--text); }
.hero { padding:40px 0 4px; }
.hero h1 { margin:0 0 10px; font-size:36px; line-height:1.12; letter-spacing:-.025em; }
.hero .sub { margin:0; color:var(--muted); font-size:14px; }
.hero .sub strong { color:var(--text); font-weight:600; }
.tags { display:flex; flex-wrap:wrap; gap:6px; margin-top:16px; }
.tag { display:inline-flex; align-items:center; gap:7px; font-size:11.5px;
  font-family:ui-monospace,Consolas,monospace; padding:3px 10px; border-radius:999px;
  border:1px solid var(--line); background:var(--panel); }
.tag .d { color:var(--dim); }
.muted { color:var(--muted); }
.cards { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin:26px 0 4px; }
.card { background:var(--panel); border:1px solid var(--line); border-radius:var(--radius);
  padding:14px 16px; }
.card-k { color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.09em; }
.card-v { font-size:24px; font-weight:650; margin-top:2px; letter-spacing:-.01em;
  font-variant-numeric:tabular-nums; }
.card-s { color:var(--muted); font-size:12px; white-space:nowrap; overflow:hidden;
  text-overflow:ellipsis; }
section { scroll-margin-top:70px; }
h2 { display:flex; align-items:baseline; flex-wrap:wrap; gap:10px; font-size:19px;
  margin:44px 0 12px; letter-spacing:-.01em; }
h2 .num { font:600 11px/1 ui-monospace,Consolas,monospace; color:var(--accent);
  letter-spacing:.08em; padding:4px 7px; border:1px solid color-mix(in srgb,var(--accent) 35%,transparent);
  border-radius:7px; }
h2 .hint { color:var(--muted); font-weight:400; font-size:13px; }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:var(--radius);
  padding:16px 18px; }
.chart { width:100%; height:auto; display:block; }
.ax { fill:var(--muted); font-size:11px; font-family:ui-monospace,Consolas,monospace; }
.ax.dim { fill:var(--dim); }
.legend { display:flex; flex-wrap:wrap; gap:14px; margin:0 0 10px; font-size:12px;
  color:var(--muted); }
.legend span { display:inline-flex; align-items:center; gap:6px; }
.sw { width:9px; height:9px; border-radius:3px; display:inline-block; }
.grid2 { display:grid; grid-template-columns:1.12fr .88fr; gap:14px; align-items:start; }
.tbl { width:100%; border-collapse:collapse; font-size:13px; }
.tbl th { text-align:left; color:var(--muted); font-weight:500; font-size:11px;
  text-transform:uppercase; letter-spacing:.08em; padding:7px 8px;
  border-bottom:1px solid var(--line); white-space:nowrap; }
.tbl td { padding:7px 8px; border-bottom:1px solid var(--line-soft); vertical-align:top; }
.tbl tr:last-child td { border-bottom:0; }
.tbl tbody tr:hover { background:color-mix(in srgb,var(--accent) 6%,transparent); }
.num { text-align:right; font-variant-numeric:tabular-nums;
  font-family:ui-monospace,Consolas,monospace; }
.mono { font-family:ui-monospace,Consolas,monospace; }
.bad { color:var(--c-fix); font-weight:700; }
.pill { display:inline-block; font-size:10.5px; font-weight:600; letter-spacing:.05em;
  text-transform:uppercase; padding:2px 8px; border-radius:999px; border:1px solid transparent;
  white-space:nowrap; }
.pill.critical { color:var(--c-fix); background:color-mix(in srgb,var(--c-fix) 14%,transparent);
  border-color:color-mix(in srgb,var(--c-fix) 35%,transparent); }
.pill.high { color:var(--c-docs); background:color-mix(in srgb,var(--c-docs) 14%,transparent);
  border-color:color-mix(in srgb,var(--c-docs) 35%,transparent); }
.pill.medium { color:var(--accent); background:color-mix(in srgb,var(--accent) 14%,transparent);
  border-color:color-mix(in srgb,var(--accent) 35%,transparent); }
.pill.ok { color:var(--c-feature); background:color-mix(in srgb,var(--c-feature) 14%,transparent);
  border-color:color-mix(in srgb,var(--c-feature) 35%,transparent); }
.pill.info, .pill.low { color:var(--muted); background:var(--panel-2); border-color:var(--line); }
.facts { list-style:none; margin:0; padding:0; }
.fact { display:grid; grid-template-columns:auto 1fr; gap:3px 10px; padding:11px 0;
  border-bottom:1px solid var(--line-soft); font-size:13.5px; }
.fact:last-child { border-bottom:0; }
.fact strong { font-weight:600; }
.fact .detail { grid-column:2; color:var(--muted); font-size:12.5px; }
.who-list { display:flex; flex-direction:column; gap:11px; }
.who-row { display:grid; grid-template-columns:30px 1fr auto; gap:12px; align-items:center; }
.avatar { width:30px; height:30px; border-radius:50%; display:grid; place-items:center;
  font-size:11px; font-weight:700; color:var(--accent);
  background:color-mix(in srgb,var(--accent) 18%,transparent);
  border:1px solid color-mix(in srgb,var(--accent) 32%,transparent); }
.who-name { font-size:13px; line-height:1.2; }
.who-bar { height:6px; border-radius:4px; background:var(--panel-2); margin-top:5px;
  overflow:hidden; }
.who-bar i { display:block; height:100%; border-radius:4px;
  background:linear-gradient(90deg,var(--accent),var(--accent-2)); }
.who-count { font-size:12.5px; white-space:nowrap; }
.dist { display:flex; align-items:center; gap:10px; font-size:12px; padding:3px 0; }
.dk { width:26px; color:var(--muted); font-family:ui-monospace,Consolas,monospace; }
.dv { width:34px; text-align:right; font-variant-numeric:tabular-nums; }
.db { height:9px; border-radius:4px;
  background:linear-gradient(90deg,var(--accent),var(--accent-2)); }
.caption { margin:10px 2px 0; font-size:12.5px; color:var(--muted); }
.tl-tools { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin:0 0 6px; }
.tl-search { flex:1; min-width:200px; background:var(--panel-2); border:1px solid var(--line);
  color:var(--text); border-radius:10px; padding:8px 11px; font:inherit; font-size:13px; }
.tl-search::placeholder { color:var(--dim); }
.tl-search:focus { outline:2px solid color-mix(in srgb,var(--accent) 50%,transparent);
  outline-offset:1px; }
.filters { display:flex; flex-wrap:wrap; gap:6px; }
.filter { display:inline-flex; align-items:center; gap:5px; font-size:11.5px; padding:4px 10px;
  border-radius:999px; border:1px solid var(--line); background:var(--panel-2);
  color:var(--muted); cursor:pointer; font-family:inherit; }
.filter:hover { color:var(--text); }
.filter[aria-pressed="true"] { color:var(--text);
  background:color-mix(in srgb,var(--accent) 16%,transparent);
  border-color:color-mix(in srgb,var(--accent) 45%,transparent); }
.filter .n { color:var(--dim); }
.tl-status { color:var(--muted); font-size:12px; margin-left:auto; white-space:nowrap; }
.month { padding:16px 0; border-top:1px solid var(--line); }
.month:first-child { border-top:0; }
.month.hide { display:none; }
.month-head { display:flex; align-items:baseline; flex-wrap:wrap; gap:12px; }
.month-head h3 { margin:0; font-size:15.5px; }
.month-head .muted { font-size:12px; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:8px 0 10px; }
.chip { font-size:11px; padding:2px 8px; border-radius:999px; color:var(--c);
  background:color-mix(in srgb,var(--c) 13%,transparent);
  border:1px solid color-mix(in srgb,var(--c) 32%,transparent);
  font-family:ui-monospace,Consolas,monospace; }
.events { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:2px; }
.ev { display:grid; grid-template-columns:8px 64px 1fr auto; gap:10px; align-items:baseline;
  font-size:13px; line-height:1.4; padding:3px 6px; border-radius:6px; }
.ev:hover { background:var(--panel-2); }
.ev.hide { display:none; }
.ev .dot { width:7px; height:7px; border-radius:50%; background:var(--c,var(--c-other)); }
.ev .sha { color:var(--dim); font-family:ui-monospace,Consolas,monospace; font-size:11.5px; }
.ev .subj { overflow-wrap:anywhere; }
.ev .who { color:var(--muted); font-size:11.5px; white-space:nowrap; }
.month:not(.open) .ev.extra { display:none; }
.tl.searching .ev.extra:not(.hide) { display:grid; }
.more-btn { margin:8px 0 0 88px; font:inherit; font-size:12px; color:var(--accent);
  background:none; border:0; cursor:pointer; padding:2px 0; }
.more-btn:hover { text-decoration:underline; }
.month.open .more-btn { margin-bottom:4px; }
.files { display:flex; flex-wrap:wrap; gap:6px; margin-top:10px; }
.file { font-size:11px; color:var(--muted); background:var(--panel-2);
  border:1px solid var(--line); border-radius:6px; padding:2px 7px;
  font-family:ui-monospace,Consolas,monospace; }
.file .n { color:var(--accent); margin-left:4px; }
footer { margin-top:46px; color:var(--dim); font-size:12px; border-top:1px solid var(--line);
  padding-top:14px; }
footer code { font-family:ui-monospace,Consolas,monospace; color:var(--muted); }
@media (max-width:900px) {
  .cards { grid-template-columns:repeat(2,1fr); }
  .grid2 { grid-template-columns:1fr; }
  .hero h1 { font-size:28px; }
  .ev { grid-template-columns:8px 58px 1fr; }
  .ev .who { grid-column:3; }
  .tl-status { margin-left:0; }
}
@media print {
  .topline, .tl-tools, .more-btn { display:none; }
  .ev.extra { display:grid !important; }
  .month.hide, .ev.hide { display:block !important; }
}
"""

_SCRIPT = """
(function () {
  var root = document.documentElement;
  var KEY = 'git-story-theme';
  var btn = document.getElementById('theme-toggle');
  function systemTheme() {
    return (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches)
      ? 'light' : 'dark';
  }
  function effective() { return root.getAttribute('data-theme') || systemTheme(); }
  function label() {
    if (!btn) { return; }
    var dark = effective() === 'dark';
    btn.textContent = dark ? '\\u25d1 Dark' : '\\u2600 Light';
    btn.title = 'Switch the page between the dark and light palette';
  }
  try {
    var saved = window.localStorage.getItem(KEY);
    if (saved === 'dark' || saved === 'light') { root.setAttribute('data-theme', saved); }
  } catch (e) { /* storage blocked: the toggle still works for this view */ }
  if (btn) {
    label();
    btn.addEventListener('click', function () {
      var next = effective() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { window.localStorage.setItem(KEY, next); } catch (e) { /* ignore */ }
      label();
    });
  }

  var list = document.getElementById('timeline-list');
  var search = document.getElementById('timeline-search');
  var status = document.getElementById('timeline-status');
  var filters = [].slice.call(document.querySelectorAll('.filter[data-filter]'));
  var active = 'all';
  function apply() {
    if (!list) { return; }
    var q = (search && search.value ? search.value : '').trim().toLowerCase();
    var filtering = active !== 'all' || q.length > 0;
    list.classList.toggle('searching', filtering);
    var total = 0, shown = 0;
    var months = [].slice.call(list.querySelectorAll('.month'));
    months.forEach(function (month) {
      var visible = 0;
      [].slice.call(month.querySelectorAll('.ev')).forEach(function (li) {
        var theme = li.getAttribute('data-theme') || '';
        var hit = (active === 'all' || theme === active)
          && (!q || li.textContent.toLowerCase().indexOf(q) >= 0);
        li.classList.toggle('hide', !hit);
        total += 1;
        if (hit) { visible += 1; }
      });
      month.classList.toggle('hide', visible === 0);
      shown += visible;
    });
    if (status) {
      status.textContent = filtering
        ? shown + ' of ' + total + ' rendered commits match'
        : total + ' commits in ' + months.length + ' months';
    }
  }
  filters.forEach(function (chip) {
    chip.addEventListener('click', function () {
      active = chip.getAttribute('data-filter') || 'all';
      filters.forEach(function (other) {
        other.setAttribute('aria-pressed', other === chip ? 'true' : 'false');
      });
      apply();
    });
  });
  if (search) { search.addEventListener('input', apply); }
  [].slice.call(document.querySelectorAll('.more-btn[data-more]')).forEach(function (button) {
    button.addEventListener('click', function () {
      var month = button.closest('.month');
      if (!month) { return; }
      var open = month.classList.toggle('open');
      button.textContent = open ? 'Show fewer' : (button.getAttribute('data-label') || 'Show all');
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  apply();

  if ('IntersectionObserver' in window) {
    var links = [].slice.call(document.querySelectorAll('.toc a[href^="#"]'));
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute('href').slice(1)] = a; });
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) { return; }
        links.forEach(function (a) { a.classList.remove('active'); });
        var link = byId[entry.target.id];
        if (link) { link.classList.add('active'); }
      });
    }, { rootMargin: '-20% 0px -70% 0px' });
    links.forEach(function (a) {
      var target = document.getElementById(a.getAttribute('href').slice(1));
      if (target) { observer.observe(target); }
    });
  }
})();
"""


def esc(value: object) -> str:
    return _html.escape(str(value), quote=True)


@dataclass(frozen=True)
class StoryOptions:
    title: str | None = None
    since: str | None = None
    max_months: int = 24
    include_charts: bool = True
    theme: str = "auto"


def _fmt_month(month: str) -> str:
    try:
        year, mon = month.split("-")
        return _dt.date(int(year), int(mon), 1).strftime("%b %Y")
    except (ValueError, TypeError):
        return month


def _fmt_tag_date(timestamp: int) -> str:
    return _dt.datetime.fromtimestamp(timestamp, _dt.timezone.utc).strftime("%Y-%m-%d")


def _theme_var(theme: str) -> str:
    """CSS variable suffix for a theme name; unknown themes share ``other``."""
    known = ("feature", "fix", "refactor", "docs", "test", "build", "release", "chore", "other")
    return theme if theme in known else "other"


def _stat_card(label: str, value: str, sub: str = "") -> str:
    return (
        '<div class="card"><div class="card-k">'
        + esc(label)
        + '</div><div class="card-v">'
        + esc(value)
        + "</div>"
        + ('<div class="card-s">' + esc(sub) + "</div>" if sub else "")
        + "</div>"
    )


def _legend(items: list[tuple[str, str]]) -> str:
    """Legend rows: (CSS colour variable suffix, label)."""
    return '<div class="legend">' + "".join(
        f'<span><i class="sw" style="background:var(--c-{esc(var)})"></i>{esc(label)}</span>'
        for var, label in items
    ) + "</div>"


def _stacked_chart(months: list[MonthPoint], width: int = 1100, height: int = 240) -> str:
    if not months:
        return '<p class="muted">no commits in range</p>'
    totals = [sum(getattr(m, k) for k in STACK_KEYS) for m in months]
    peak = max(totals) or 1
    pad_l, pad_r, pad_t, pad_b = 36, 12, 14, 48
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    slot = inner_w / len(months)
    bar_w = max(4.0, min(46.0, slot * 0.6))
    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
        'aria-label="Commits per month stacked by theme">'
    ]
    for i in range(5):
        y = pad_t + inner_h * i / 4
        value = round(peak * (4 - i) / 4)
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            'style="stroke:var(--line)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" class="ax">{value}</text>'
        )
    label_step = max(1, len(months) // 12)
    for idx, month in enumerate(months):
        x = pad_l + slot * idx + (slot - bar_w) / 2
        cursor = pad_t + inner_h
        for key in STACK_KEYS:
            count = getattr(month, key)
            if count <= 0:
                continue
            h = inner_h * count / peak
            cursor -= h
            parts.append(
                f'<rect x="{x:.1f}" y="{cursor:.1f}" width="{bar_w:.1f}" '
                f'height="{max(h, 0.8):.1f}" rx="2" style="fill:var(--c-{key})" '
                f'fill-opacity="0.9"><title>{esc(STACK_LABELS[key])}: {count} in '
                f"{esc(_fmt_month(month.month))}</title></rect>"
            )
        if idx % label_step == 0 or idx == len(months) - 1:
            parts.append(
                f'<text x="{x + bar_w / 2:.1f}" y="{height - pad_b + 18}" '
                f'text-anchor="middle" class="ax">{esc(_fmt_month(month.month))}</text>'
            )
            parts.append(
                f'<text x="{x + bar_w / 2:.1f}" y="{height - pad_b + 34}" '
                f'text-anchor="middle" class="ax dim">{month.commits}</text>'
            )
    parts.append(
        f'<text x="{pad_l}" y="{height - 4}" class="ax dim">'
        "commits per month, stacked by theme; the number under each bar is the monthly total"
        "</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def _concentration_chart(points, width: int = 1100, height: int = 190) -> str:
    if len(points) < 2:
        return '<p class="muted">not enough history for a trend</p>'
    pad_l, pad_r, pad_t, pad_b = 42, 18, 16, 30
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    step = inner_w / (len(points) - 1)
    coords = [
        (pad_l + step * i, pad_t + inner_h * (1 - p.hhi)) for i, p in enumerate(points)
    ]
    parts = [
        f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
        'aria-label="Knowledge concentration over time">',
        '<defs><linearGradient id="hhi-fill" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" style="stop-color:var(--accent)" stop-opacity=".26"/>'
        '<stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/></linearGradient></defs>',
    ]
    for frac in (0.0, 0.5, 1.0):
        y = pad_t + inner_h * (1 - frac)
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            'style="stroke:var(--line)" stroke-width="1" stroke-dasharray="3 4"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" class="ax">{frac:.1f}</text>'
        )
    bottom = pad_t + inner_h
    area = (
        "M"
        + " L".join(f"{x:.1f} {y:.1f}" for x, y in coords)
        + f" L{coords[-1][0]:.1f} {bottom:.1f} L{coords[0][0]:.1f} {bottom:.1f} Z"
    )
    parts.append(f'<path d="{area}" fill="url(#hhi-fill)"/>')
    parts.append(
        '<polyline points="'
        + " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        + '" fill="none" style="stroke:var(--accent)" stroke-width="2.4" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
    )
    for (x, y), point in zip(coords, points, strict=True):
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" style="fill:var(--panel);stroke:var(--accent)" '
            f'stroke-width="2"><title>HHI {point.hhi:.3f}, top author {point.top_share:.0%}, '
            f"{point.authors} authors, {esc(point.label)}</title></circle>"
        )
    parts.append(
        f'<text x="{coords[0][0]:.1f}" y="{height - 8}" class="ax dim">{esc(points[0].label)}</text>'
    )
    parts.append(
        f'<text x="{coords[-1][0]:.1f}" y="{height - 8}" text-anchor="end" class="ax dim">'
        f"{esc(points[-1].label)}</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def _quadrant_chart(spots: list[Hotspot], width: int = 560, height: int = 350) -> str:
    if not spots:
        return '<p class="muted">no hotspots</p>'
    pad_l, pad_r, pad_t, pad_b = 40, 16, 14, 42
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    left = pad_l + HOTSPOT_HIGH * inner_w
    top = pad_t + inner_h * (1 - HOTSPOT_HIGH)
    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
        'aria-label="Hotspot quadrants: churn against complexity">'
    ]
    parts.append(
        f'<rect x="{left:.1f}" y="{pad_t}" width="{pad_l + inner_w - left:.1f}" '
        f'height="{top - pad_t:.1f}" rx="6" style="fill:var(--c-fix);fill-opacity:.07;'
        'stroke:var(--c-fix);stroke-opacity:.35" stroke-dasharray="4 3"/>'
    )
    parts.append(
        f'<line x1="{left:.1f}" y1="{pad_t}" x2="{left:.1f}" y2="{pad_t + inner_h}" '
        'style="stroke:var(--line)" stroke-dasharray="2 5"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{top:.1f}" x2="{pad_l + inner_w}" y2="{top:.1f}" '
        'style="stroke:var(--line)" stroke-dasharray="2 5"/>'
    )
    corner = [
        (left + 8, pad_t + 16, "start", "danger", "fix"),
        (pad_l + 8, pad_t + 16, "start", "fragile", "refactor"),
        (pad_l + inner_w - 8, pad_t + inner_h - 8, "end", "churny", "docs"),
        (pad_l + 8, pad_t + inner_h - 8, "start", "stable", "other"),
    ]
    for x, y, anchor, label, var in corner:
        parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="ax" '
            f'style="fill:var(--c-{var})">{label}</text>'
        )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + inner_h}" x2="{width - pad_r}" '
        f'y2="{pad_t + inner_h}" style="stroke:var(--line)"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + inner_h}" '
        'style="stroke:var(--line)"/>'
    )
    for spot in spots:
        cx = pad_l + spot.churn_score * inner_w
        cy = pad_t + inner_h * (1 - spot.complexity_score)
        radius = 3 + min(6, spot.commits ** 0.5)
        var = {"danger": "fix", "churny": "docs", "fragile": "refactor"}.get(spot.quadrant, "other")
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" '
            f'style="fill:var(--c-{var})" fill-opacity="0.78">'
            f"<title>{esc(spot.path)}: {spot.commits} commits, {spot.authors} authors, "
            f"{spot.lines} lines, {spot.quadrant}</title></circle>"
        )
    parts.append(
        f'<text x="{pad_l + inner_w / 2:.1f}" y="{height - 10}" text-anchor="middle" '
        'class="ax dim">churn percentile &#8594;</text>'
    )
    parts.append(
        f'<text transform="translate(14 {pad_t + inner_h / 2:.1f}) rotate(-90)" '
        'text-anchor="middle" class="ax dim">complexity percentile &#8594;</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _quadrant_legend() -> str:
    return _legend([(var, label) for _quadrant, label, var in QUADRANT_LEGEND])


def _theme_counts(commits) -> list[tuple[str, int]]:
    counts = Counter(classify(commit).theme for commit in commits)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def _top_files(commits, limit: int) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for commit in commits:
        for change in commit.files:
            counts[change.path] = counts.get(change.path, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:limit]


def _timeline(history: History, months: list[MonthPoint],
              limit: int = TIMELINE_LIMIT) -> str:
    by_month: dict[str, list] = {}
    for commit in history.commits:
        by_month.setdefault(commit.month, []).append(commit)
    blocks: list[str] = []
    for point in reversed(months):
        commits = by_month.get(point.month, [])
        chips = "".join(
            f'<span class="chip" style="--c:var(--c-{_theme_var(theme)})">'
            f"{esc(theme)} {count}</span>"
            for theme, count in _theme_counts(commits)
        )
        items: list[str] = []
        for index, commit in enumerate(commits[:limit]):
            info = classify(commit)
            extra = " extra" if index >= TIMELINE_VISIBLE else ""
            items.append(
                f'<li class="ev{extra}" data-theme="{esc(info.theme)}" '
                f'style="--c:var(--c-{_theme_var(info.theme)})">'
                '<span class="dot"></span>'
                f'<span class="sha">{esc(commit.sha[:7])}</span>'
                f'<span class="subj">{esc(commit.subject[:120])}</span>'
                f'<span class="who">{esc(commit.author)}</span></li>'
            )
        embedded = min(len(commits), limit)
        hidden = embedded - TIMELINE_VISIBLE
        more = ""
        if hidden > 0:
            label = f"Show {hidden} more commit{'s' if hidden != 1 else ''}"
            more = (
                f'<button class="more-btn" type="button" data-more data-label="{esc(label)}" '
                f'aria-expanded="false">{esc(label)}</button>'
            )
        unembedded = len(commits) - embedded
        if unembedded > 0:
            more += (
                f'<p class="caption">+{unembedded} more commit'
                f"{'s' if unembedded != 1 else ''} in this month are not embedded "
                "in the page; run <code>git-story chronicle</code> for the full list.</p>"
            )
        files_html = "".join(
            f'<span class="file">{esc(path)}<span class="n">{n}</span></span>'
            for path, n in _top_files(commits, 5)
        )
        blocks.append(
            f'<section class="month" data-month="{esc(point.month)}">'
            f'<div class="month-head"><h3>{esc(_fmt_month(point.month))}</h3>'
            f'<span class="muted">{len(commits)} commits &middot; {point.authors} authors '
            f"&middot; {point.insertions + point.deletions} lines changed</span></div>"
            f'<div class="chips">{chips}</div>'
            f'<ul class="events">{"".join(items)}</ul>'
            f"{more}"
            f'<div class="files">{files_html}</div>'
            "</section>"
        )
    return "".join(blocks)


def _coupling_table(pairs: list[Coupling]) -> str:
    if not pairs:
        return '<p class="muted">no strong coupling found</p>'
    rows = "".join(
        "<tr>"
        f"<td class='mono'>{esc(pair.left)}</td><td class='mono'>{esc(pair.right)}</td>"
        f"<td class='num'>{pair.together}</td>"
        f"<td class='num'>{pair.confidence:.0%}</td>"
        "</tr>"
        for pair in pairs[:8]
    )
    return (
        '<table class="tbl"><thead><tr><th>file</th><th>changes with</th>'
        '<th class="num">times</th><th class="num">confidence</th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
    )


def _initials(name: str) -> str:
    parts = [p for p in name.replace("_", " ").replace(".", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _contributors(top_authors: list[tuple[str, int]], total: int, limit: int = 8) -> str:
    if not top_authors:
        return '<p class="muted">no authors in range</p>'
    rows: list[str] = []
    for name, count in top_authors[:limit]:
        share = count / (total or 1)
        rows.append(
            '<div class="who-row">'
            f'<span class="avatar">{esc(_initials(name))}</span>'
            f'<div><div class="who-name">{esc(name)}</div>'
            f'<div class="who-bar"><i style="width:{max(2.0, share * 100):.1f}%"></i></div></div>'
            f'<div class="num who-count">{count}<span class="muted"> &middot; {share:.0%}</span></div>'
            "</div>"
        )
    return '<div class="who-list">' + "".join(rows) + "</div>"


def render_story(history: History, opts: StoryOptions | None = None,
                 sources: dict[str, str] | None = None) -> str:
    """Render the complete HTML page as a string."""
    opts = opts or StoryOptions()
    if opts.theme not in THEMES:
        raise ValueError(f"unknown theme {opts.theme!r}: expected one of {', '.join(THEMES)}")
    months = monthly(history)
    if opts.max_months > 0:
        months = months[-opts.max_months:]
        cutoff = months[0].month if months else None
    else:
        cutoff = None
    recent = [c for c in history.commits if cutoff is None or c.month >= cutoff]
    display = _clone_history(history, recent)

    title = opts.title or f"{history.name}: an engineering story"
    span = history.span
    span_text = (
        f"{span[0].isoformat()} to {span[1].isoformat()}" if span else "no commits"
    )
    days = (span[1] - span[0]).days if span else 0
    merged = history.merges()
    bf = bus_factor(display, top=8)
    spots = hotspots(display, sources=sources, top=40)
    pairs = cochange(display, top=10, min_together=2)
    guide = onboard(display, sources=sources, top=10)
    facts = findings(display)
    dist = size_distribution(display)
    concentration = knowledge_concentration(display, bins=10)
    top_authors = _author_counts(history)
    theme_mix = _theme_counts(recent)
    since_note = f" &middot; since {esc(opts.since)}" if opts.since else ""
    theme_attr = "" if opts.theme == "auto" else f' data-theme="{opts.theme}"'

    stats = "".join(
        [
            _stat_card("commits", f"{len(history.commits):,}", f"{len(recent):,} in timeline"),
            _stat_card("authors", str(len(top_authors)),
                       f"top: {top_authors[0][0]}" if top_authors else "-"),
            _stat_card("files touched", f"{len(history.file_commits()):,}",
                       f"{len(history.head_files()):,} at HEAD"),
            _stat_card("merge commits", f"{len(merged):,}", f"{len(history.tags)} tags"),
            _stat_card("span", f"{days:,} days", span_text),
        ]
    )

    if facts:
        fact_html = "".join(
            f'<li class="fact"><span class="pill {esc(f.severity)}">{esc(f.severity)}</span>'
            f"<strong>{esc(f.headline)}</strong>"
            f'<span class="detail">{esc(f.detail)}</span></li>'
            for f in facts[:5]
        )
    else:
        fact_html = (
            '<li class="fact"><span class="detail">No findings: the history is small '
            "or evenly distributed.</span></li>"
        )

    bus_rows = "".join(
        f"<tr><td class='mono'>{esc(row.directory)}</td><td class='num'>{row.commits}</td>"
        f"<td class='num'>{row.authors}</td>"
        f"<td class='num{' bad' if row.bus_factor <= 1 and row.commits >= 5 else ''}'>"
        f"{row.bus_factor}</td>"
        f"<td>{esc(row.top_author)}</td><td class='num'>{row.top_share:.0%}</td>"
        f"<td><span class='pill {esc(row.risk)}'>{esc(row.risk)}</span></td></tr>"
        for row in bf
    ) or "<tr><td colspan='7' class='muted'>no directories to analyse</td></tr>"

    guide_html = "".join(
        f"<tr><td class='num'>{entry.rank}</td><td class='mono'>{esc(entry.path)}</td>"
        f"<td class='num'>{entry.importers}</td><td class='num'>{entry.commits}</td>"
        f"<td class='muted'>{esc(', '.join(entry.reasons))}</td></tr>"
        for entry in guide
    ) or "<tr><td colspan='5' class='muted'>no source files found at HEAD</td></tr>"

    dist_html = "".join(
        f'<div class="dist"><span class="dk">{esc(b.bucket)}</span>'
        f'<span class="dv">{b.count}</span>'
        f'<span class="db" style="width:{max(2, b.share * 100):.1f}%"></span></div>'
        for b in dist
    )

    danger = [spot for spot in spots if spot.quadrant == "danger"]
    danger_caption = (
        "Danger quadrant: " + ", ".join(spot.path for spot in danger[:5])
        if danger else "Nothing sits in the danger quadrant."
    )

    tag_html = ""
    if history.tags:
        tag_html = '<div class="tags">' + "".join(
            f'<span class="tag">{esc(tag.name)}'
            f'<span class="d">{esc(_fmt_tag_date(tag.timestamp))}</span></span>'
            for tag in history.tags[-8:]
        ) + "</div>"

    theme_legend = _legend([(key, STACK_LABELS[key]) for key in STACK_KEYS])
    filters = (
        '<button class="filter" type="button" data-filter="all" aria-pressed="true">All'
        f'<span class="n">{len(recent)}</span></button>'
        + "".join(
            f'<button class="filter" type="button" data-filter="{esc(theme)}" aria-pressed="false">'
            f'<span class="sw" style="background:var(--c-{_theme_var(theme)})"></span>'
            f'{esc(theme)}<span class="n">{count}</span></button>'
            for theme, count in theme_mix
        )
    )
    status_text = f"{len(recent)} commits in {len(months)} months"
    timeline_limit = (
        TIMELINE_LIMIT if len(history.commits) <= TIMELINE_FULL_THRESHOLD else TIMELINE_VISIBLE
    )

    return f"""<!doctype html>
<html lang="en"{theme_attr}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="generator" content="git-story {esc(__version__)}">
<title>{esc(title)}</title>
<style>{_CSS}</style>
</head>
<body>
<div class="wrap">
<div class="topline">
  <span class="brand"><span class="logo">&#9670;</span>git-story</span>
  <nav class="toc" aria-label="Sections">
    <a href="#findings">Findings</a>
    <a href="#activity">Activity</a>
    <a href="#ownership">Ownership</a>
    <a href="#risk">Risk</a>
    <a href="#reading">Reading path</a>
    <a href="#timeline">Timeline</a>
  </nav>
  <button id="theme-toggle" class="ghost" type="button">Theme</button>
</div>
<header class="hero">
  <h1>{esc(title)}</h1>
  <p class="sub"><strong>{esc(history.name)}</strong> &middot; {esc(span_text)} &middot;
  {days:,} days &middot; {len(history.commits):,} commits{since_note}</p>
  {tag_html}
</header>
<div class="cards">{stats}</div>

<section id="findings">
  <h2><span class="num">01</span>Findings<span class="hint">computed from this history, not templated</span></h2>
  <div class="panel"><ul class="facts">{fact_html}</ul></div>
</section>

<section id="activity">
  <h2><span class="num">02</span>Commit themes per month<span class="hint">classified from message + diff shape</span></h2>
  <div class="panel">{theme_legend}{_stacked_chart(months)}</div>
  <h2><span class="num">03</span>Knowledge concentration<span class="hint">HHI over ten equal commit buckets, 1.0 = one person</span></h2>
  <div class="panel">{_concentration_chart(concentration)}</div>
</section>

<section id="ownership">
  <h2><span class="num">04</span>Bus factor by directory<span class="hint">people who own 50% of the commits</span></h2>
  <div class="grid2">
    <div class="panel"><table class="tbl">
      <thead><tr><th>directory</th><th class="num">commits</th><th class="num">authors</th>
      <th class="num">bus</th><th>top author</th><th class="num">share</th><th>risk</th></tr></thead>
      <tbody>{bus_rows}</tbody></table></div>
    <div>
      <div class="panel"><div class="muted" style="font-size:12px;margin-bottom:10px">Top contributors across the whole history</div>
      {_contributors(top_authors, len(history.commits))}</div>
    </div>
  </div>
</section>

<section id="risk">
  <h2><span class="num">05</span>Hotspots &amp; coupling<span class="hint">churn &times; complexity, and the files that move together</span></h2>
  <div class="grid2">
    <div>
      <div class="panel">{_quadrant_legend()}{_quadrant_chart(spots)}</div>
      <p class="caption">{esc(danger_caption)}</p>
    </div>
    <div>
      <div class="panel">
        <div class="muted" style="font-size:12px;margin-bottom:8px">Commit size &middot; XS &lt; 10 &hellip; XL &ge; 1000 lines</div>
        {dist_html}
      </div>
      <h2 style="margin-top:28px"><span class="num">06</span>Hidden coupling<span class="hint">files that change together</span></h2>
      <div class="panel">{_coupling_table(pairs)}</div>
    </div>
  </div>
</section>

<section id="reading">
  <h2><span class="num">07</span>Read these first<span class="hint">reverse imports + churn + co-change centrality</span></h2>
  <div class="panel"><table class="tbl">
    <thead><tr><th class="num">#</th><th>file</th><th class="num">imported by</th>
    <th class="num">commits</th><th>why</th></tr></thead>
    <tbody>{guide_html}</tbody></table></div>
</section>

<section id="timeline">
  <h2><span class="num">08</span>Timeline<span class="hint">newest month first &middot; filter, search or expand any month</span></h2>
  <div class="panel tl">
    <div class="tl-tools">
      <input id="timeline-search" class="tl-search" type="search"
        placeholder="Search commits, authors or shas&hellip;" aria-label="Search commits">
      <div class="filters" role="group" aria-label="Filter by theme">{filters}</div>
      <span id="timeline-status" class="tl-status">{esc(status_text)}</span>
    </div>
    <div id="timeline-list">{_timeline(display, months, limit=timeline_limit)}</div>
  </div>
</section>

<footer>git-story v{esc(__version__)} &middot; every number on this page was computed from
<code>git log</code> of {esc(history.name)} &middot; regenerate with
<code>git-story story --format html --out story.html</code></footer>
</div>
<script>{_SCRIPT}</script>
</body></html>
"""


def _author_counts(history: History) -> list[tuple[str, int]]:
    counts = Counter(commit.author for commit in history.commits)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def _clone_history(history: History, commits: list) -> History:
    """A sub-history sharing the repo and tags, used for the timeline window."""
    from .history import History as _History

    return _History(history.repo, list(commits), history.tags)


_CSS = _CSS.replace("__LIGHT__", _LIGHT_TOKENS)
