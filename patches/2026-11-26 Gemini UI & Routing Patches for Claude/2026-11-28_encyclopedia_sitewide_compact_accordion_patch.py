#!/usr/bin/env python3
"""Pill by Pill Fix-Up Patch: Site-Wide Encyclopedia Compactifier (Filter Dropdown + Collapsible Cards).

Why (from Dmitry's 2026-11-28 22:11 ET review):
  Across the ~45+ v6.1-v6.2 encyclopedia pages (each with 4 pillars x 6 entries = 24
  multi-sentence cards), rendering every card fully expanded creates massive walls of text
  on phones and desktops.

Fix:
  Stages clean, zero-MutationObserver ES module & CSS under `.github/site-fixes/`:
    1. `.github/site-fixes/js/encyclopedia_compact.js`:
       - `renderPillarFilterBar(pillars, activeId, opts)`: renders a compact `<select>`
         dropdown on mobile (<= 640px) + pill buttons on desktop, paired with a quick
         keyword filter input and "Expand all / Collapse all" buttons.
       - `renderCompactEntryCard(entry, opts)`: renders each encyclopedia entry as a
         clean native `<details>` card showing only the title, pillar/tag badge, and a
         1-line summary until tapped, revealing full details and primary source links on demand.
       - `attachEncyclopediaControls(root, callbacks)`: wires `<select>`, search input,
         and Expand/Collapse all buttons, returning a cleanup hook for `view.mount(app)`.
    2. `.github/site-fixes/css/encyclopedia_compact.css` (and idempotently appended to
       `site/css/reference.css` and `site/css/explore.css` when present):
       - Tightens lead-paragraph verbosity spacing on phones, styles the responsive
         pillar `<select>` vs. pill bar, and gives native `<details>` cards crisp borders,
         >= 40px tap targets, and chevron indicators (zero `var(--card)`).

Usage:
  python3 2026-11-28_encyclopedia_sitewide_compact_accordion_patch.py --selftest
  python3 2026-11-28_encyclopedia_sitewide_compact_accordion_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import tempfile

ENCYCLOPEDIA_COMPACT_JS = r"""// Site-wide compactifier for v6.1-v6.2 encyclopedia pages:
// Mobile <select> pillar dropdown + keyword filter + collapsible <details> entry cards.
// Wire into shared encyclopedia page renderers via prepare_pages.py.
import { html } from "./ui.js";

/**
 * Render a compact, mobile-friendly pillar filter bar (native <select> on phones,
 * pills on desktop) + keyword filter + Expand/Collapse all controls.
 * @param {Array<{id: string, label: string, count?: number}>} pillars
 * @param {string} activeId
 * @param {{placeholder?: string, totalCount?: number}} [opts]
 */
export function renderPillarFilterBar(pillars, activeId = "all", opts = {}) {
  const list = [{ id: "all", label: "All sections", count: opts.totalCount }, ...(Array.isArray(pillars) ? pillars : [])];
  const placeholder = opts.placeholder || "Filter topics on this page…";

  return html`<section class="pbp-enc-controls" aria-label="Filter sections">
    <div class="pbp-enc-row">
      <label class="pbp-enc-select-wrap">
        <span class="sr-only">Choose section</span>
        <select class="pbp-enc-select" data-enc-pillar-select>
          ${list.map(
            (p) => html`<option value="${p.id}" ${p.id === activeId ? "selected" : ""}>
              ${p.label}${p.count !== undefined ? ` (${p.count})` : ""}
            </option>`
          )}
        </select>
      </label>
      <label class="pbp-enc-search-wrap">
        <span class="sr-only">Filter topics</span>
        <input type="search" class="pbp-enc-search" data-enc-search placeholder="${placeholder}" autocomplete="off" />
      </label>
    </div>

    <div class="pbp-enc-pills" role="group" aria-label="Section filters">
      ${list.map(
        (p) => html`<button
          type="button"
          class="pbp-enc-pill"
          data-enc-pillar="${p.id}"
          aria-pressed="${p.id === activeId ? "true" : "false"}"
        >
          ${p.label}${p.count !== undefined ? html` <span class="pbp-enc-cnt">${p.count}</span>` : ""}
        </button>`
      )}
    </div>

    <div class="pbp-enc-bulk">
      <button type="button" class="pbp-enc-bulk-btn" data-enc-bulk="expand">Expand all</button>
      <button type="button" class="pbp-enc-bulk-btn" data-enc-bulk="collapse">Collapse all</button>
    </div>
  </section>`;
}

/**
 * Render a single encyclopedia entry as a compact collapsible <details> card.
 * Shows title + badge + 1-line teaser by default; full text & sources on tap.
 * @param {{title: string, tag?: string, teaser?: string, bodyHtml: any, open?: boolean}} entry
 */
export function renderCompactEntryCard(entry) {
  return html`<details class="pbp-enc-card" data-pbp-enc-card ${entry.open ? "open" : ""}>
    <summary class="pbp-enc-summary">
      <span class="pbp-enc-head">
        <strong class="pbp-enc-title">${entry.title}</strong>
        ${entry.tag ? html`<span class="pbp-enc-tag">${entry.tag}</span>` : ""}
      </span>
      ${entry.teaser ? html`<span class="pbp-enc-teaser">${entry.teaser}</span>` : ""}
    </summary>
    <div class="pbp-enc-body">${entry.bodyHtml}</div>
  </details>`;
}

/**
 * Wire pillar <select>, pill buttons, keyword search, and Expand/Collapse all buttons.
 * Returns a cleanup callback suitable for view.mount(app).
 */
export function attachEncyclopediaControls(root, callbacks = {}) {
  const el = root && root.querySelector ? root : document;

  const onChange = (ev) => {
    const sel = ev.target && ev.target.matches && ev.target.matches("[data-enc-pillar-select]") ? ev.target : null;
    if (sel && typeof callbacks.onPillar === "function") {
      callbacks.onPillar(sel.value);
    }
  };

  const onClick = (ev) => {
    const pill = ev.target && ev.target.closest ? ev.target.closest("[data-enc-pillar]") : null;
    if (pill && typeof callbacks.onPillar === "function") {
      callbacks.onPillar(pill.dataset.encPillar);
      return;
    }
    const bulk = ev.target && ev.target.closest ? ev.target.closest("[data-enc-bulk]") : null;
    if (bulk) {
      const expand = bulk.dataset.encBulk === "expand";
      el.querySelectorAll("details[data-pbp-enc-card]").forEach((d) => {
        if (expand) d.setAttribute("open", "");
        else d.removeAttribute("open");
      });
    }
  };

  const onInput = (ev) => {
    const inp = ev.target && ev.target.matches && ev.target.matches("[data-enc-search]") ? ev.target : null;
    if (inp && typeof callbacks.onSearch === "function") {
      callbacks.onSearch(inp.value || "");
    }
  };

  el.addEventListener("change", onChange);
  el.addEventListener("click", onClick);
  el.addEventListener("input", onInput);
  return () => {
    el.removeEventListener("change", onChange);
    el.removeEventListener("click", onClick);
    el.removeEventListener("input", onInput);
  };
}
"""

MARKER_START = "/* pbp-encyclopedia-compact-v1:start */"
MARKER_END = "/* pbp-encyclopedia-compact-v1:end */"

ENCYCLOPEDIA_COMPACT_CSS = f"""{MARKER_START}
/* Site-wide compact encyclopedia controls & collapsible <details> cards */
.pbp-enc-controls {{
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0 0 14px;
}}

.pbp-enc-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}}

.pbp-enc-select-wrap {{
  display: none;
  flex: 1 1 100%;
}}

.pbp-enc-select,
.pbp-enc-search {{
  width: 100%;
  min-height: 40px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid rgba(22, 35, 59, 0.22);
  background: var(--paper, #ffffff);
  color: inherit;
  font-size: 0.94rem;
}}

.pbp-enc-search-wrap {{
  flex: 1 1 240px;
}}

.pbp-enc-pills {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}}

.pbp-enc-pill {{
  min-height: 36px;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(22, 35, 59, 0.18);
  background: var(--paper, #ffffff);
  color: inherit;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
}}

.pbp-enc-pill[aria-pressed="true"] {{
  background: #16233b;
  color: #ffffff;
  border-color: #16233b;
}}

.pbp-enc-cnt {{
  opacity: 0.72;
  font-weight: 500;
  margin-left: 3px;
}}

.pbp-enc-bulk {{
  display: flex;
  justify-content: flex-end;
  gap: 6px;
}}

.pbp-enc-bulk-btn {{
  min-height: 34px;
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid rgba(22, 35, 59, 0.2);
  background: var(--paper, #ffffff);
  color: inherit;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
}}

.pbp-enc-card {{
  border: 1px solid rgba(22, 35, 59, 0.14);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  margin-bottom: 8px;
  overflow: hidden;
}}

.pbp-enc-summary {{
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 11px 13px;
  cursor: pointer;
  list-style: none;
}}

.pbp-enc-summary::-webkit-details-marker {{
  display: none;
}}

.pbp-enc-head {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 6px;
}}

.pbp-enc-title {{
  font-size: 0.96rem;
  line-height: 1.3;
}}

.pbp-enc-tag {{
  font-size: 0.75rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(22, 35, 59, 0.08);
}}

.pbp-enc-teaser {{
  font-size: 0.86rem;
  opacity: 0.78;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}

.pbp-enc-body {{
  padding: 8px 13px 12px;
  border-top: 1px solid rgba(22, 35, 59, 0.08);
  font-size: 0.92rem;
  line-height: 1.5;
}}

@media (max-width: 640px) {{
  .pbp-enc-select-wrap {{
    display: block;
  }}
  .pbp-enc-pills {{
    display: none;
  }}
  main .lede,
  main > p:first-of-type {{
    font-size: 0.96rem;
    line-height: 1.45;
    margin-bottom: 12px;
  }}
}}
{MARKER_END}
"""


def _upsert_css(raw: str) -> str:
    if MARKER_START in raw and MARKER_END in raw:
        return re.sub(
            re.escape(MARKER_START) + r"[\s\S]*?" + re.escape(MARKER_END),
            lambda _m: ENCYCLOPEDIA_COMPACT_CSS.strip(),
            raw,
        )
    sep = "\n\n" if raw and not raw.endswith("\n\n") else ""
    return raw + sep + ENCYCLOPEDIA_COMPACT_CSS


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []

    js_dir = root / ".github" / "site-fixes" / "js"
    css_dir = root / ".github" / "site-fixes" / "css"
    js_dir.mkdir(parents=True, exist_ok=True)
    css_dir.mkdir(parents=True, exist_ok=True)

    js_path = js_dir / "encyclopedia_compact.js"
    if not js_path.is_file() or js_path.read_text(encoding="utf-8") != ENCYCLOPEDIA_COMPACT_JS:
        js_path.write_text(ENCYCLOPEDIA_COMPACT_JS, encoding="utf-8")
        changed.append(str(js_path.relative_to(root)))

    css_path = css_dir / "encyclopedia_compact.css"
    if not css_path.is_file() or css_path.read_text(encoding="utf-8") != ENCYCLOPEDIA_COMPACT_CSS:
        css_path.write_text(ENCYCLOPEDIA_COMPACT_CSS, encoding="utf-8")
        changed.append(str(css_path.relative_to(root)))

    site_dir = root / "site" if (root / "site").is_dir() else root
    for name in ("reference.css", "explore.css"):
        p = site_dir / "css" / name
        if p.is_file():
            raw = p.read_text(encoding="utf-8", errors="ignore")
            upd = _upsert_css(raw)
            if upd != raw:
                p.write_text(upd, encoding="utf-8")
                changed.append(str(p.relative_to(root)))

    return {"patched_files": sorted(set(changed)), "count": len(set(changed))}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site" / "css").mkdir(parents=True)
        (root / "site" / "css" / "reference.css").write_text("body { margin: 0; }\n", encoding="utf-8")
        (root / "site" / "css" / "explore.css").write_text("body { margin: 0; }\n", encoding="utf-8")

        rc1 = main(["--apply", str(root)])
        assert rc1 == 0
        js_txt = (root / ".github" / "site-fixes" / "js" / "encyclopedia_compact.js").read_text(encoding="utf-8")
        ref_css = (root / "site" / "css" / "reference.css").read_text(encoding="utf-8")
        assert "renderPillarFilterBar" in js_txt and "renderCompactEntryCard" in js_txt
        assert "MutationObserver" not in js_txt
        assert "var(--card" not in ref_css and MARKER_START in ref_css

        r2 = apply_patch(root)
        assert r2["count"] == 0, f"Not idempotent: {r2}"
        print("ENCYCLOPEDIA_SITEWIDE_COMPACT_ACCORDION_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Stage site-wide encyclopedia compactifier (dropdown + collapsible cards)")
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
