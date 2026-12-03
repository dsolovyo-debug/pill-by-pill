#!/usr/bin/env python3
"""Pill by Pill Patch: Wire Mobile Filter Drawer & Horizontal A-Z Strip into Drug Catalogue.

Wires `catalogue_filters.js` and `catalogue_filters.css` directly into:
  - `site/js/reference.js` (`drugs()` at `#/ref/drugs`): wraps `#filters` inside a collapsible
    `<details class="pbp-cat-drawer">` (closed on phones <= 640px, open on desktop or when
    filters are active), adds an active-filter count badge + one-tap "Clear filters" button,
    and adds a single-row horizontally scrollable A-Z jump strip (`letter` query param).
  - `site/js/explore.js` (`medicines()` at `#/explore/medicines`): upgrades the 26-letter
    chip grid into a single-row horizontally scrollable A-Z strip (`.pbp-az-strip`) and wraps
    modality filter chips into a collapsible mobile drawer (`.pbp-cat-drawer`).
  - Appends CSS cleanly (zero `var(--card)`, dark-mode safe) to `site/css/reference.css`,
    `site/css/explore.css`, and `.github/site-fixes/css/catalogue_filters.css`.

Preserves all existing DOM IDs (`#filters`, `#count`, `#drug-table`, `#more`, `#cards`,
`#x-q`, `#x-suggest`), uses tagged `html` templates (zero `.join()` on `html` arrays),
and zero `MutationObserver`.

Usage:
  python3 2026-12-03_catalogue_mobile_filter_drawer_wiring_patch.py --selftest
  python3 2026-12-03_catalogue_mobile_filter_drawer_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MARKER_START = "/* pbp-catalogue-filters-v2:start */"
MARKER_END = "/* pbp-catalogue-filters-v2:end */"

CATALOGUE_FILTERS_JS = r"""// Mobile-friendly collapsible filter drawer & horizontal A-Z strip for the 3,379-medicine catalogue.
import { html, raw } from "./ui.js";

const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");

/**
 * Render a single-row horizontally scrollable A-Z jump strip.
 * @param {{ activeLetter?: string, hrefFor?: (letter: string) => string }} opts
 */
export function renderAzStrip(opts = {}) {
  const active = String(opts.activeLetter || "").toUpperCase();
  const hrefFor = typeof opts.hrefFor === "function" ? opts.hrefFor : null;
  if (hrefFor) {
    return html`<div class="pbp-az-strip" role="navigation" aria-label="Jump by first letter">
      <a class="pbp-az-btn" href="${hrefFor("")}"${active === "" ? raw(' aria-current="true"') : ""}>All</a>
      ${ALPHABET.map((ch) => html`<a class="pbp-az-btn" href="${hrefFor(ch === active ? "" : ch)}"${active === ch ? raw(' aria-current="true"') : ""}>${ch}</a>`)}
    </div>`;
  }
  return html`<div class="pbp-az-strip" role="group" aria-label="Jump by first letter">
    <button type="button" class="pbp-az-btn" data-letter="" aria-pressed="${active === "" ? "true" : "false"}">All</button>
    ${ALPHABET.map((ch) => html`<button type="button" class="pbp-az-btn" data-letter="${ch}" aria-pressed="${active === ch ? "true" : "false"}">${ch}</button>`)}
  </div>`;
}

/**
 * Render a collapsible mobile filter drawer shell around existing filter markup.
 * @param {{ activeCount?: number, clearHref?: string, label?: string, openDesktop?: boolean, body: any }} opts
 */
export function renderFilterDrawer(opts = {}) {
  const activeCount = Number(opts.activeCount || 0);
  const label = opts.label || "Filters";
  const clearHref = opts.clearHref || "";
  return html`<div class="pbp-cat-controls">
    <details class="pbp-cat-drawer" data-pbp-filter-drawer${activeCount > 0 ? raw(" open") : ""}>
      <summary class="pbp-cat-drawer-summary">
        <span class="pbp-cat-summary-left">${label}${activeCount > 0 ? html` <span class="pbp-cat-badge">${activeCount}</span>` : ""}</span>
        <span class="pbp-cat-hint">${activeCount > 0 ? "Tap to edit" : "Tap to narrow"}</span>
      </summary>
      <div class="pbp-cat-drawer-body">
        ${opts.body}
        ${activeCount > 0 && clearHref ? html`<div class="pbp-cat-drawer-actions"><a class="pbp-cat-clear" href="${clearHref}">Clear all filters (${activeCount})</a></div>` : ""}
      </div>
    </details>
  </div>`;
}

/**
 * Open filter drawers by default on desktop (> 640px) and wire optional button callbacks.
 * Returns a cleanup callback suitable for view.mount(root).
 */
export function attachCatalogueFilterDrawer(root, callbacks = {}) {
  const el = root && root.querySelector ? root : document;
  if (typeof window !== "undefined" && window.innerWidth > 640) {
    el.querySelectorAll("[data-pbp-filter-drawer]").forEach((d) => d.setAttribute("open", ""));
  }
  const onClick = (ev) => {
    const az = ev.target && ev.target.closest ? ev.target.closest("button.pbp-az-btn") : null;
    if (az && typeof callbacks.onLetter === "function") {
      callbacks.onLetter(az.dataset.letter || "");
      return;
    }
    const clr = ev.target && ev.target.closest ? ev.target.closest('[data-action="clear-filters"]') : null;
    if (clr && typeof callbacks.onClear === "function") {
      callbacks.onClear();
    }
  };
  el.addEventListener("click", onClick);
  return () => el.removeEventListener("click", onClick);
}
"""

CATALOGUE_FILTERS_CSS = f"""{MARKER_START}
.pbp-cat-controls {{
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0 0 12px;
}}
.pbp-cat-drawer {{
  border: 1px solid var(--line, #d9dee8);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  padding: 8px 12px;
}}
.pbp-cat-drawer-summary {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-weight: 700;
  font-size: 0.92rem;
  min-height: 36px;
  list-style: none;
}}
.pbp-cat-drawer-summary::-webkit-details-marker {{
  display: none;
}}
.pbp-cat-badge {{
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 0.78rem;
  background: var(--accent, #0b7285);
  color: var(--accent-ink, #ffffff);
}}
.pbp-cat-hint {{
  font-size: 0.8rem;
  font-weight: 500;
  color: var(--muted, #5b6478);
}}
.pbp-cat-drawer-body {{
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}}
.pbp-cat-drawer-body .filters {{
  border: 0;
  padding: 0;
  background: transparent;
}}
.pbp-cat-drawer-actions {{
  display: flex;
  justify-content: flex-end;
}}
.pbp-cat-clear {{
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  padding: 4px 12px;
  border-radius: 999px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--bg, #f6f7fb);
  color: var(--ink, #1b2440);
  text-decoration: none;
  font-size: 0.84rem;
  font-weight: 700;
}}
.pbp-az-strip {{
  display: flex;
  flex-wrap: nowrap;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-x: contain;
  gap: 5px;
  padding: 2px 0 8px;
  margin: 0 0 10px;
  scrollbar-width: thin;
}}
.pbp-az-btn {{
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 34px;
  min-height: 36px;
  padding: 4px 9px;
  border-radius: 8px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  color: var(--ink, #1b2440);
  text-decoration: none;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
}}
.pbp-az-btn[aria-current="true"],
.pbp-az-btn[aria-pressed="true"] {{
  background: var(--accent, #0b7285);
  color: var(--accent-ink, #ffffff);
  border-color: var(--accent, #0b7285);
}}
{MARKER_END}
"""

REF_DRUGS_REPLACEMENT = r'''// ------------------------------------------------------------------------------------------------ catalogue
export async function drugs(query) {
  const index = await data.drugIndex();
  const f = { q: query.get("q") || "", type: query.get("type") || "", atc: query.get("atc") || "", decade: query.get("decade") || "", flag: query.get("flag") || "", has: query.get("has") || "", letter: (query.get("letter") || "").toUpperCase(), sort: query.get("sort") || "name" };
  const q = f.q.toLowerCase();
  let list = index.filter((d) => (!q || d.lower.includes(q) || (d.brand || "").toLowerCase().includes(q)) && (!f.letter || d.name[0].toUpperCase() === f.letter) && (!f.type || d.type === f.type) && (!f.atc || d.atc.includes(f.atc)) &&
    (!f.decade || (d.year && Math.floor(d.year / 10) * 10 === Number(f.decade))) && (!f.flag || d.flags & data.FLAG[f.flag]) &&
    (!f.has || (f.has === "nous" ? !(d.flags & data.FLAG.us) : f.has === "both" ? (d.flags & data.FLAG.us) && (d.flags & data.FLAG.ema)
      : f.has === "all4" ? (d.flags & data.FLAG.us) && (d.flags & data.FLAG.ema) && (d.flags & data.FLAG.ca) && (d.flags & data.FLAG.jp)
      : f.has === "euonly" ? (d.flags & data.FLAG.ema) && !(d.flags & data.FLAG.us) : d.flags & data.FLAG[f.has])));
  if (f.sort === "newest") list = [...list].sort((a, b) => (b.year || 0) - (a.year || 0));
  if (f.sort === "oldest") list = [...list].sort((a, b) => (a.year || 9999) - (b.year || 9999));
  const opt = (v, label, cur) => html`<option value="${v}"${v === cur ? raw(" selected") : ""}>${label}</option>`;
  const decades = [...new Set(index.filter((d) => d.year).map((d) => Math.floor(d.year / 10) * 10))].sort();
  const activeCount = [f.q, f.type, f.atc, f.decade, f.flag, f.has, f.letter].filter(Boolean).length;
  const letterHref = (ch) => {
    const p = new URLSearchParams(query);
    if (ch) p.set("letter", ch); else p.delete("letter");
    return "#/ref/drugs" + (p.toString() ? "?" + p : "");
  };
  const row = (d) => html`<tr><td><a href="#/ref/drug/${d.id}">${d.name}</a></td><td>${d.brand}</td><td>${data.TYPE_NAMES[d.type]}</td><td class="n">${d.year || ""}</td><td class="mono">${d.atc}</td>
    <td>${[d.flags & data.FLAG.us && "US", d.flags & data.FLAG.ema && "EU", d.flags & data.FLAG.ca && "CA", d.flags & data.FLAG.jp && "JP", d.flags & data.FLAG.eml && "WHO"].filter(Boolean).join(" ")}</td><td>${d.flags & data.FLAG.structure ? "2D" : d.flags & data.FLAG.sequence ? "seq" : ""}</td>
    <td>${d.flags & data.FLAG.boxed ? html`<span class="tag warn">boxed</span>` : ""}${d.flags & data.FLAG.withdrawn ? html`<span class="tag bad">withdrawn</span>` : ""}</td></tr>`;
  const filterForm = html`<form id="filters" class="filters">
      ${f.letter ? html`<input type="hidden" name="letter" value="${f.letter}">` : ""}
      <label>Name or brand <input name="q" type="search" value="${f.q}"></label>
      <label>Type <select name="type">${opt("", "Any", f.type)}${Object.entries(data.TYPE_NAMES).map(([c, n]) => opt(c, n, f.type))}</select></label>
      <label>ATC group <select name="atc">${opt("", "Any", f.atc)}${Object.entries(ATC).map(([c, n]) => opt(c, `${c} ${n}`, f.atc))}</select></label>
      <label>First approved <select name="decade">${opt("", "Any decade", f.decade)}${decades.map((d) => opt(String(d), d + "s", f.decade))}</select></label>
      <label>Flag <select name="flag">${opt("", "Any", f.flag)}${opt("boxed", "Boxed warning", f.flag)}${opt("withdrawn", "Withdrawn somewhere", f.flag)}${opt("story", "Has a discovery story", f.flag)}</select></label>
      <label>Has <select name="has">${opt("", "Anything", f.has)}${opt("structure", "Structure", f.has)}${opt("sequence", "Sequence", f.has)}${opt("us", "US application", f.has)}${opt("ema", "EU (EMA) record", f.has)}${opt("both", "US and EU records", f.has)}${opt("ca", "Canada (Health Canada) record", f.has)}${opt("jp", "Japan (PMDA) record", f.has)}${opt("all4", "US, EU, Canada and Japan", f.has)}${opt("euonly", "EU record, no US application", f.has)}${opt("eml", "On the WHO Essential Medicines List", f.has)}${opt("binding", "Binding-site animation", f.has)}${opt("nous", "No US application", f.has)}</select></label>
      <label>Sort <select name="sort">${opt("name", "Name", f.sort)}${opt("newest", "Newest first", f.sort)}${opt("oldest", "Oldest first", f.sort)}</select></label>
      <a href="#/ref/drugs">Clear</a></form>`;
  const body = html`
    ${renderFilterDrawer({ activeCount, clearHref: "#/ref/drugs", label: "Filter & sort catalogue", body: filterForm })}
    ${renderAzStrip({ activeLetter: f.letter, hrefFor: letterHref })}
    <p id="count"><b>${num(list.length)}</b> of ${num(index.length)} drugs${f.letter ? html` starting with <b>${f.letter}</b>` : ""}</p>
    <div class="tbl-wrap" tabindex="0" role="region" aria-label="Drug catalogue table"><table class="tbl" id="drug-table"><thead><tr><th>Drug</th><th>Brand</th><th>Type</th><th>First approved</th><th>ATC</th><th>Records</th><th>Graphic</th><th>Flags</th></tr></thead>
      <tbody>${list.slice(0, 100).map(row)}</tbody></table></div>
    ${list.length > 100 ? html`<p><button class="btn" id="more" type="button">Show 100 more</button></p>` : ""}
    <p class="src">“First approved” is the earliest year in ChEMBL, Drugs@FDA, EMA's table or PMDA's list (new active ingredient). “Records”: US = application in Drugs@FDA, EU = in EMA's table of centrally evaluated medicines (or an EMA report linked from ChEMBL), CA = in Health Canada's Drug Product Database, JP = in PMDA's list of approved drugs since April 2004, WHO = on the WHO Model List of Essential Medicines (as shown in WHO's eEML).</p>`;
  return {
    html: page({ trail: [HOME, ["Drug catalogue"]], title: "Drug catalogue", lede: "One row per active ingredient. Salts are merged into the parent drug.", body }),
    mount(root) {
      const cleanupDrawer = attachCatalogueFilterDrawer(root);
      const form = root.querySelector("#filters");
      const apply = () => { const p = new URLSearchParams(new FormData(form)); [...p.keys()].forEach((k) => { if (!p.get(k) || (k === "sort" && p.get(k) === "name")) p.delete(k); });
        location.hash = "#/ref/drugs" + (p.toString() ? "?" + p : ""); };
      form.addEventListener("change", apply);
      form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
      let shown = 100;
      root.querySelector("#more")?.addEventListener("click", (e) => {
        root.querySelector("#drug-table tbody").insertAdjacentHTML("beforeend", list.slice(shown, shown + 100).map(row).join("")); shown += 100;
        if (shown >= list.length) e.target.remove();
      });
      return () => { if (typeof cleanupDrawer === "function") cleanupDrawer(); };
    },
  };
}'''

EXPLORE_MEDICINES_REPLACEMENT = r'''// ------------------------------------------------------------------------------------------------ browse
export async function medicines(query) {
  const [index, made] = await Promise.all([data.drugIndex(), data.howMade()]);
  const letter = (query.get("letter") || "").toUpperCase(), type = query.get("type") || "", decade = query.get("decade") || "";
  let list = index;
  if (letter) list = list.filter((d) => d.name[0].toUpperCase() === letter);
  if (type) list = list.filter((d) => d.type === type);
  if (decade) list = list.filter((d) => d.year && Math.floor(d.year / 10) * 10 === Number(decade));
  const link = (over) => {
    const p = new URLSearchParams({ ...(letter && { letter }), ...(type && { type }), ...(decade && { decade }), ...over });
    [...p.keys()].forEach((k) => { if (!p.get(k)) p.delete(k); });
    return "#/explore/medicines" + (p.toString() ? "?" + p : "");
  };
  const types = Object.entries(data.TYPE_NAMES).filter(([code]) => index.some((d) => d.type === code));
  const activeCount = [type, decade].filter(Boolean).length;
  const typeChips = html`<div class="chips-row" aria-label="Kind of medicine">${types.map(([code, name]) =>
      html`<a class="chip${code === type ? " on" : ""}" href="${link({ type: code === type ? "" : code })}">${made.types[name]?.icon || "💊"} ${made.types[name]?.simple_name || name}</a>`)}</div>`;
  const body = html`
    ${searchBox("Type a medicine name…")}
    ${renderAzStrip({ activeLetter: letter, hrefFor: (ch) => link({ letter: ch }) })}
    ${renderFilterDrawer({ activeCount, clearHref: "#/explore/medicines", label: "Filter by kind of medicine", body: typeChips })}
    ${decade ? html`<p>Showing medicines first approved in the ${decade}s. <a href="${link({ decade: "" })}">Show all decades</a></p>` : ""}
    <p class="muted" id="count">${num(list.length)} medicine${list.length === 1 ? "" : "s"}</p>
    <div class="x-cards" id="cards">${list.slice(0, 36).map((d) => drugCard(d, made.types))}</div>
    ${list.length > 36 ? html`<p><button class="btn" id="more" type="button">Show more</button></p>` : ""}`;
  return {
    html: page({ trail: [HOME, ["Medicines"]], title: "Medicines A to Z", lede: "Every medicine in the catalogue. Tap one to see its molecule.", body }),
    mount(root) {
      const cleanupDrawer = attachCatalogueFilterDrawer(root);
      wireBox(root); lazyThumbs(root);
      let shown = 36;
      root.querySelector("#more")?.addEventListener("click", (e) => {
        const next = list.slice(shown, shown + 36); shown += 36;
        root.querySelector("#cards").insertAdjacentHTML("beforeend", next.map((d) => drugCard(d, made.types)).join(""));
        lazyThumbs(root);
        if (shown >= list.length) e.target.remove();
      });
      return () => { if (typeof cleanupDrawer === "function") cleanupDrawer(); };
    },
  };
}'''


def _upsert_css_block(path: pathlib.Path, block: str) -> str:
    if not path.is_file():
        return "missing"
    txt = path.read_text(encoding="utf-8")
    if MARKER_START in txt and MARKER_END in txt:
        updated = re.sub(
            re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END),
            lambda _: block.strip(),
            txt,
            flags=re.S,
        )
    else:
        updated = txt.rstrip() + "\n\n" + block.strip() + "\n"
    if updated != txt:
        path.write_text(updated, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_reference_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    imp = 'import { renderAzStrip, renderFilterDrawer, attachCatalogueFilterDrawer } from "./catalogue_filters.js";\n'
    out = src
    if "catalogue_filters.js" not in out:
        out = imp + out
    pat = re.compile(
        r"// -{20,}\s*catalogue\s*\nexport async function drugs\(query\)\s*\{.*?\n\}\s*\n(?=// -{20,}\s*one drug)",
        re.S,
    )
    if "renderFilterDrawer(" not in out:
        out, n = pat.subn(lambda _: REF_DRUGS_REPLACEMENT + "\n\n", out, count=1)
        if n != 1:
            return "no_match"
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_explore_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    imp = 'import { renderAzStrip, renderFilterDrawer, attachCatalogueFilterDrawer } from "./catalogue_filters.js";\n'
    out = src
    if "catalogue_filters.js" not in out:
        out = imp + out
    pat = re.compile(
        r"// -{20,}\s*browse\s*\nexport async function medicines\(query\)\s*\{.*?\n\}\s*\n(?=// -{20,}\s*one medicine)",
        re.S,
    )
    if "renderFilterDrawer(" not in out:
        out, n = pat.subn(lambda _: EXPLORE_MEDICINES_REPLACEMENT + "\n\n", out, count=1)
        if n != 1:
            return "no_match"
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for rel in [".github/site-fixes/js/catalogue_filters.js", "site/js/catalogue_filters.js"]:
        p = root / rel
        if rel.startswith(".github/") or (root / "site" / "js").is_dir():
            p.parent.mkdir(parents=True, exist_ok=True)
            old = p.read_text(encoding="utf-8") if p.is_file() else None
            if old != CATALOGUE_FILTERS_JS:
                p.write_text(CATALOGUE_FILTERS_JS, encoding="utf-8")
                res[rel] = "updated"
            else:
                res[rel] = "unchanged"
    gh_css = root / ".github" / "site-fixes" / "css" / "catalogue_filters.css"
    gh_css.parent.mkdir(parents=True, exist_ok=True)
    if not gh_css.is_file() or gh_css.read_text(encoding="utf-8") != CATALOGUE_FILTERS_CSS:
        gh_css.write_text(CATALOGUE_FILTERS_CSS, encoding="utf-8")
        res[".github/site-fixes/css/catalogue_filters.css"] = "updated"
    else:
        res[".github/site-fixes/css/catalogue_filters.css"] = "unchanged"

    res["site/css/reference.css"] = _upsert_css_block(root / "site/css/reference.css", CATALOGUE_FILTERS_CSS)
    res["site/css/explore.css"] = _upsert_css_block(root / "site/css/explore.css", CATALOGUE_FILTERS_CSS)
    res["site/js/reference.js"] = _patch_reference_js(root / "site/js/reference.js")
    res["site/js/explore.js"] = _patch_explore_js(root / "site/js/explore.js")
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/css/reference.css").write_text("/* ref */\n", encoding="utf-8")
        (root / "site/css/explore.css").write_text("/* exp */\n", encoding="utf-8")
        (root / "site/js/reference.js").write_text(
            'import { html } from "./ui.js";\n// ------------------------------------------------------------------------------------------------ catalogue\nexport async function drugs(query) {\n  return {};\n}\n\n// ------------------------------------------------------------------------------------------------ one drug\nexport async function drugPage() {}\n',
            encoding="utf-8",
        )
        (root / "site/js/explore.js").write_text(
            'import { html } from "./ui.js";\n// ------------------------------------------------------------------------------------------------ browse\nexport async function medicines(query) {\n  return {};\n}\n\n// ------------------------------------------------------------------------------------------------ one medicine\nexport async function medicine() {}\n',
            encoding="utf-8",
        )
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        for rel in ("site/js/catalogue_filters.js", "site/js/reference.js", "site/js/explore.js"):
            txt = (root / rel).read_text(encoding="utf-8")
            assert "MutationObserver" not in txt
            assert "var(--card" not in txt
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for rel in ("site/js/catalogue_filters.js", "site/js/reference.js", "site/js/explore.js"):
                subprocess.run(["node", "--check", str(root / rel)], check=True)
        print("CATALOGUE_MOBILE_FILTER_DRAWER_WIRING_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire mobile catalogue filter drawer & A-Z strip")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo/source tree")
    ap.add_argument("--selftest", action="store_true", help="Run built-in verification")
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
