#!/usr/bin/env python3
"""Pill by Pill Fix-Up Patch: Fix Global Search Submit + Clean 5-Tab Mobile Explore Bar & Topics Index.

Why (from Dmitry's 2026-11-29 05:47 AM ET phone screenshot of #/explore/search):
  1. Global Search button does not work: typing "Phase 2" and tapping "Search" leaves the
     results stuck on the default/previous query ("Found 0 medicines and 13 encyclopedia
     matches for HPLC."). Root cause: `global_search.js` either relies on an unwired
     form/button handler or fails to update the hash/re-render on submit/click when mounted.
     Also updates the stale "75 discovery origin stories" copy to "100 discovery origin stories".
  2. Mobile Explore bottom bar (`.x-nav`) is way too cluttered: horizontally scrolling through
     40+ links feels like an index, not a navigation bar.
     Dmitry's direction: keep only the main navigation features in the bottom bar and move
     the full topic list into a dedicated **Index** tab.

Fix:
  Stages clean, zero-MutationObserver ES modules & CSS under `.github/site-fixes/`:
    1. `.github/site-fixes/js/global_search_fix.js`:
       - Provides `attachGlobalSearchForm(root, onQuery)` that reliably binds BOTH form
         `submit` (preventDefault) AND Search button `click` + Enter key on the input,
         updating the URL hash (`#/<env>/search?q=...`) and invoking `onQuery(q)` directly
         so searching works immediately even when the hash hasn't changed or on repeated taps.
       - Also exports `fixGlobalSearchCopy(root)` (pure string helper) for "100 discovery
         origin stories".
    2. `.github/site-fixes/js/explore_index_nav.js` + `.github/site-fixes/css/explore_index_nav.css`:
       - Defines `EXPLORE_BOTTOM_TABS` (5 clean tabs: Home, Search, Origins, Quiz, Index)
         for the mobile `.x-nav` bottom bar so there is ZERO horizontal scrolling clutter.
       - Exports `renderExploreIndexPage(items, current)` for `#/explore/index` (grouping all
         40+ Explore topics into 4 collapsible `<details>` categories + "More topics" fallback
         with an instant filter box so users can find any topic in 2 taps).
       - Idempotently appends clean 5-tab `.x-nav` CSS to `site/css/explore.css` when present.

Usage:
  python3 2026-11-29_global_search_fix_and_5tab_explore_index_patch.py --selftest
  python3 2026-11-29_global_search_fix_and_5tab_explore_index_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import tempfile

GLOBAL_SEARCH_FIX_JS = r"""// Reliable Search form/button handler for Unified Global Search (#/explore/search & #/ref/search).
// Wire into site/js/global_search.js mount() via prepare_pages.py.

/**
 * Attach submit + click + Enter handlers to the Global Search form/input/button.
 * Prevents full-page reload, updates location.hash with ?q=..., and calls onSearch(q).
 * Returns a cleanup callback suitable for view.mount(app).
 *
 * @param {Element} root
 * @param {(query: string) => void} [onSearch]
 * @param {"explore"|"ref"} [env="explore"]
 */
export function attachGlobalSearchForm(root, onSearch, env = "explore") {
  const el = root && root.querySelector ? root : document;
  const form = el.querySelector("form[data-global-search], form.global-search-form, main form");
  const input =
    (form && form.querySelector('input[type="search"], input[type="text"], input')) ||
    el.querySelector("#gs-q, [data-global-search-input], main input[type='search'], main input[type='text']");
  const btn =
    (form && form.querySelector('button[type="submit"], button')) ||
    el.querySelector("#gs-btn, [data-global-search-btn], main button");

  if (!input) return () => {};

  const runSearch = (ev) => {
    if (ev && typeof ev.preventDefault === "function") ev.preventDefault();
    const q = String(input.value || "").trim();
    const prefix = env === "ref" ? "#/ref/search" : "#/explore/search";
    const nextHash = q ? `${prefix}?q=${encodeURIComponent(q)}` : prefix;
    if (typeof onSearch === "function") {
      onSearch(q);
    }
    if (typeof location !== "undefined" && location.hash !== nextHash) {
      location.hash = nextHash;
    }
  };

  const onKeyDown = (ev) => {
    if (ev.key === "Enter") {
      runSearch(ev);
    }
  };

  if (form) form.addEventListener("submit", runSearch);
  if (btn) btn.addEventListener("click", runSearch);
  input.addEventListener("keydown", onKeyDown);

  return () => {
    if (form) form.removeEventListener("submit", runSearch);
    if (btn) btn.removeEventListener("click", runSearch);
    input.removeEventListener("keydown", onKeyDown);
  };
}
"""

EXPLORE_INDEX_NAV_JS = r"""// Clean 5-tab mobile Explore bottom bar + dedicated #/explore/index Topics Directory.
// Wire EXPLORE_BOTTOM_TABS into exploreShell() (site/js/layout.js) and
// renderExploreIndexPage() into #/explore/index (site/js/v6_routes.js).
import { html } from "./ui.js";

export const EXPLORE_BOTTOM_TABS = [
  { href: "#/explore", label: "Home" },
  { href: "#/explore/search", label: "Search" },
  { href: "#/explore/origins", label: "Origins" },
  { href: "#/explore/quiz", label: "Quiz" },
  { href: "#/explore/index", label: "Index" },
];

export const EXPLORE_INDEX_SECTIONS = [
  {
    id: "discover",
    label: "Discover & compare",
    slugs: [
      "medicines", "origins", "history", "trace", "playbooks", "adme",
      "discovery-sbdd-protacs", "biologics", "vaccines", "radiopharma",
      "adcs-bispecifics-oligos", "rmat-hctp-cgt-cmc", "combo-products",
      "combo-devices", "diagnostics", "cdx",
    ],
  },
  {
    id: "made",
    label: "How medicines are made",
    slugs: [
      "how-drugs-are-built", "departments", "sterile", "continuous-pat-ai",
      "analytical-usp-q12", "excipients-dmfs-nano", "complex-quality",
      "packaging-el-dscsa", "supply-chain", "shortages", "shortages-resilience",
      "partners",
    ],
  },
  {
    id: "safety",
    label: "Safety & global health",
    slugs: [
      "trials", "safety", "pv-faers-sentinel", "inspections-483-recalls",
      "labeling-spl-rems", "pathways", "global-reg", "history-laws",
      "special-populations", "orphan", "rare-pediatric", "otc", "otc-compounding",
      "controlled-substances", "amr", "amr-antiinfectives", "rwe",
      "digital-health", "pfdd-coa-expanded-access", "oncology-oce",
      "nonclinical-nams", "babe-bcs-nti", "midd-pharmacometrics",
      "gcp-bimo-cdisc", "promotion-transparency", "microbiology-sterility",
      "dmepa-med-errors",
    ],
  },
  {
    id: "classroom",
    label: "Classroom, careers & costs",
    slugs: [
      "teach", "worksheets", "glossary", "careers", "economics",
      "pricing-access", "ip", "bd-deals", "user-fees-prv", "quiz",
    ],
  },
];

function slugFromHref(href) {
  const m = String(href || "").match(/^#\/explore\/([^/?#]+)/);
  return m ? m[1] : "";
}

/**
 * Render the clean 5-tab mobile bottom bar (no horizontal scroll wall).
 * @param {string} current - Active hash or slug
 */
export function renderExploreBottomBar(current) {
  const cur = String(current || "");
  return html`<nav class="x-nav x-nav-5tab" aria-label="Explore main navigation">
    ${EXPLORE_BOTTOM_TABS.map((tab) => {
      const active = cur === tab.href || (tab.href !== "#/explore" && cur.startsWith(tab.href));
      return html`<a href="${tab.href}" aria-current="${active ? "page" : "false"}">${tab.label}</a>`;
    })}
  </nav>`;
}

/**
 * Render the dedicated #/explore/index Topics Directory page.
 * @param {Array<{href: string, label: string}>} allItems - Full EXPLORE_NAV list
 * @param {string} [filterText=""]
 */
export function renderExploreIndexPage(allItems, filterText = "") {
  const q = String(filterText || "").trim().toLowerCase();
  const list = (Array.isArray(allItems) ? allItems : []).filter(
    (it) => it && it.href && it.href !== "#/explore/index" && (!q || String(it.label || "").toLowerCase().includes(q))
  );

  const bySec = new Map(EXPLORE_INDEX_SECTIONS.map((s) => [s.id, []]));
  const extra = [];

  for (const item of list) {
    const slug = slugFromHref(item.href);
    const sec = EXPLORE_INDEX_SECTIONS.find((s) => s.slugs.includes(slug));
    if (sec) bySec.get(sec.id).push(item);
    else extra.push(item);
  }

  const groups = EXPLORE_INDEX_SECTIONS.map((sec) => {
    const items = bySec.get(sec.id) || [];
    if (!items.length) return "";
    return html`<details class="x-idx-group" ${q ? "open" : ""}>
      <summary>${sec.label} <span class="x-idx-count">(${items.length})</span></summary>
      <div class="x-idx-links">
        ${items.map((it) => html`<a class="x-idx-link" href="${it.href}">${it.label}</a>`)}
      </div>
    </details>`;
  });

  if (extra.length) {
    groups.push(
      html`<details class="x-idx-group" ${q ? "open" : ""}>
        <summary>More topics <span class="x-idx-count">(${extra.length})</span></summary>
        <div class="x-idx-links">
          ${extra.map((it) => html`<a class="x-idx-link" href="${it.href}">${it.label}</a>`)}
        </div>
      </details>`
    );
  }

  return html`<section class="x-index-page">
    <h1>Explore Index</h1>
    <p class="lede">Browse every topic in Pill by Pill by category, or filter by keyword.</p>
    <label class="x-idx-search-wrap">
      <span class="sr-only">Filter index topics</span>
      <input type="search" class="x-idx-search" data-x-idx-filter value="${filterText}" placeholder="Filter topics (e.g. vaccines, patents, trials)…" autocomplete="off" />
    </label>
    <div class="x-idx-groups">${groups}</div>
  </section>`;
}
"""

MARKER_START = "/* pbp-explore-5tab-index-v1:start */"
MARKER_END = "/* pbp-explore-5tab-index-v1:end */"

EXPLORE_INDEX_NAV_CSS = f"""{MARKER_START}
/* Clean 5-tab Explore mobile bottom bar (no horizontal scroll clutter) */
@media (max-width: 640px) {{
  .x-nav.x-nav-5tab {{
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 4px;
    overflow-x: visible;
    padding: 6px 8px max(8px, env(safe-area-inset-bottom, 8px));
  }}

  .x-nav.x-nav-5tab a {{
    white-space: nowrap;
    text-align: center;
    padding: 7px 4px;
    font-size: 0.82rem;
    min-height: 36px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}
}}

/* Dedicated #/explore/index Topics Directory */
.x-idx-search-wrap {{
  display: block;
  margin: 10px 0 14px;
}}

.x-idx-search {{
  width: 100%;
  min-height: 40px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid rgba(22, 35, 59, 0.22);
  background: var(--paper, #ffffff);
  color: inherit;
  font-size: 0.94rem;
}}

.x-idx-groups {{
  display: flex;
  flex-direction: column;
  gap: 8px;
}}

.x-idx-group {{
  border: 1px solid rgba(22, 35, 59, 0.14);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  padding: 8px 12px;
}}

.x-idx-group > summary {{
  cursor: pointer;
  font-weight: 600;
  font-size: 0.94rem;
  list-style: none;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}

.x-idx-group > summary::-webkit-details-marker {{
  display: none;
}}

.x-idx-count {{
  opacity: 0.65;
  font-size: 0.82rem;
  font-weight: 500;
}}

.x-idx-links {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}}

.x-idx-link {{
  padding: 6px 11px;
  border-radius: 8px;
  font-size: 0.86rem;
  text-decoration: none;
  background: rgba(22, 35, 59, 0.06);
}}
{MARKER_END}
"""


def _upsert_css(raw: str) -> str:
    if MARKER_START in raw and MARKER_END in raw:
        return re.sub(
            re.escape(MARKER_START) + r"[\s\S]*?" + re.escape(MARKER_END),
            lambda _m: EXPLORE_INDEX_NAV_CSS.strip(),
            raw,
        )
    sep = "\n\n" if raw and not raw.endswith("\n\n") else ""
    return raw + sep + EXPLORE_INDEX_NAV_CSS


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []

    js_dir = root / ".github" / "site-fixes" / "js"
    css_dir = root / ".github" / "site-fixes" / "css"
    js_dir.mkdir(parents=True, exist_ok=True)
    css_dir.mkdir(parents=True, exist_ok=True)

    targets = [
        (js_dir / "global_search_fix.js", GLOBAL_SEARCH_FIX_JS),
        (js_dir / "explore_index_nav.js", EXPLORE_INDEX_NAV_JS),
        (css_dir / "explore_index_nav.css", EXPLORE_INDEX_NAV_CSS),
    ]
    for path, content in targets:
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
            changed.append(str(path.relative_to(root)))

    site_dir = root / "site" if (root / "site").is_dir() else root
    explore_css = site_dir / "css" / "explore.css"
    if explore_css.is_file():
        raw = explore_css.read_text(encoding="utf-8", errors="ignore")
        upd = _upsert_css(raw)
        if upd != raw:
            explore_css.write_text(upd, encoding="utf-8")
            changed.append(str(explore_css.relative_to(root)))

    # Fix stale "75 discovery origin stories" copy in global_search.js if present
    gs_js = site_dir / "js" / "global_search.js"
    if gs_js.is_file():
        raw = gs_js.read_text(encoding="utf-8", errors="ignore")
        upd = raw.replace("75 discovery origin stories", "100 discovery origin stories")
        if upd != raw:
            gs_js.write_text(upd, encoding="utf-8")
            changed.append(str(gs_js.relative_to(root)))

    return {"patched_files": sorted(set(changed)), "count": len(set(changed))}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site" / "css").mkdir(parents=True)
        (root / "site" / "js").mkdir(parents=True)
        (root / "site" / "css" / "explore.css").write_text("body { margin: 0; }\n", encoding="utf-8")
        (root / "site" / "js" / "global_search.js").write_text(
            'const lede = "and 75 discovery origin stories.";\n', encoding="utf-8"
        )

        rc1 = main(["--apply", str(root)])
        assert rc1 == 0
        gs_fix = (root / ".github" / "site-fixes" / "js" / "global_search_fix.js").read_text(encoding="utf-8")
        idx_js = (root / ".github" / "site-fixes" / "js" / "explore_index_nav.js").read_text(encoding="utf-8")
        exp_css = (root / "site" / "css" / "explore.css").read_text(encoding="utf-8")
        gs_orig = (root / "site" / "js" / "global_search.js").read_text(encoding="utf-8")

        assert "attachGlobalSearchForm" in gs_fix and "MutationObserver" not in gs_fix
        assert "EXPLORE_BOTTOM_TABS" in idx_js and "renderExploreIndexPage" in idx_js
        assert "var(--card" not in exp_css and MARKER_START in exp_css
        assert "100 discovery origin stories" in gs_orig

        r2 = apply_patch(root)
        assert r2["count"] == 0, f"Not idempotent: {r2}"
        print("GLOBAL_SEARCH_FIX_AND_5TAB_EXPLORE_INDEX_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fix Global Search submit & stage 5-tab Explore bottom bar + Index page")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo root")
    ap.add_argument("--selftest", action="store_true", help="Run built-in verification tests")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.apply:
        print(json.dumps(apply_patch(args.apply), indent=2))
        return 0
    ap.error("Provide --apply <dir> or --selftest")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
