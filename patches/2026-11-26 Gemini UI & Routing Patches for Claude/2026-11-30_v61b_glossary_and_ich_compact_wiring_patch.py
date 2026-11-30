#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1b reference pages:
- site/js/v61b_reference.js (`glossaryPage` and `ichMatrixPage`, preserving `traceStoryboardsPage`)

Preserves each page's `{ title, body }` return contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61b_glossary_and_ich_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61b_glossary_and_ich_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import tempfile

V61B_COMPACT_HEADER = r'''import { html } from "./ui.js";
import { getJSON } from "./data.js";
import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";

const _ABBREV_RE = /\b(?:e\.g|i\.e|U\.S(?:\.C)?|U\.K|C\.F\.R|F\.D\.A|vs|etc|et\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\./gi;

function firstSentenceTeaser(text, maxLen = 120) {
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_ABBREV_RE, (m) => m.replace(/\./g, "\u0000"));
  const first = (masked.split(/(?<=[.!?])\s+/)[0] || masked).replace(/\u0000/g, ".");
  return first.length > maxLen ? `${first.slice(0, maxLen - 3)}…` : first;
}

export async function glossaryPage(query, mode = "ref") {
  const doc = await getJSON("data/glossary.json");
  const all = doc.terms || [];
  const exploreMode = mode === "explore";
  const cats = [...new Set(all.map((t) => t.category).filter(Boolean))].sort();
  const pillars = cats.map((c) => ({
    id: c,
    label: c,
    count: all.filter((t) => t.category === c).length,
  }));

  let activeCat = (query && query.get("cat")) || "all";
  if (activeCat !== "all" && !cats.includes(activeCat)) {
    activeCat = "all";
  }
  let searchQuery = (query && query.get("q")) || "";

  const renderCards = () => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = all.filter((t) => {
      if (activeCat !== "all" && t.category !== activeCat) return false;
      if (q && !(`${t.term} ${t.full} ${t.category} ${t.plain} ${t.technical}`.toLowerCase().includes(q))) return false;
      return true;
    });
    if (!filtered.length) {
      return html`<p class="muted" style="padding:1rem 0">No matching glossary terms found. Clear the filter or choose "All sections".</p>`;
    }
    return html`<div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
      ${filtered.map((t) => {
        const text = exploreMode ? (t.plain || "") : `${t.plain || ""} ${t.technical || ""}`.trim();
        return renderCompactEntryCard({
          title: `${t.term} — ${t.full}`,
          tag: t.category || "Glossary",
          teaser: firstSentenceTeaser(text),
          open: false,
          bodyHtml: html`
            <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${text}</p>
            <p style="margin:0;font-size:.84rem">
              ${t.link ? html`<a href="${t.link}">Guide</a>` : ""}
              ${t.link && t.source ? " · " : ""}
              ${t.source ? html`<a href="${t.source}" target="_blank" rel="noopener">Official source →</a>` : ""}
            </p>
          `,
        });
      })}
    </div>`;
  };

  return {
    title: "Pharma Acronym Glossary",
    body: html`
      <h1>Pharmaceutical &amp; Regulatory Acronym Glossary (${all.length} Terms)</h1>
      <p class="lead">Plain-language and technical definitions for the acronyms you will encounter across drug discovery, FDA/EMA approvals, factory audits, and drug pricing (checked ${doc.checked}).</p>
      <div data-enc-bar>${renderPillarFilterBar(pillars, activeCat, { totalCount: all.length, placeholder: "Filter acronyms (e.g. IND, NDA, cGMP, REMS, 340B)…" })}</div>
      <div data-enc-sections>${renderCards()}</div>
    `,
    mount(root) {
      const secHost = root.querySelector("[data-enc-sections]");
      const inp = root.querySelector("[data-enc-search]");
      if (inp && searchQuery) inp.value = searchQuery;
      const redraw = () => {
        root.querySelectorAll("[data-enc-pillar]").forEach((btn) => {
          btn.setAttribute("aria-pressed", btn.dataset.encPillar === activeCat ? "true" : "false");
        });
        const sel = root.querySelector("[data-enc-pillar-select]");
        if (sel && sel.value !== activeCat) sel.value = activeCat;
        if (secHost) secHost.innerHTML = String(renderCards());
      };
      return attachEncyclopediaControls(root, {
        onPillar(id) {
          activeCat = id || "all";
          redraw();
        },
        onSearch(val) {
          searchQuery = val || "";
          redraw();
        },
      });
    },
  };
}
'''

ICH_MATRIX_COMPACT_JS = r'''export async function ichMatrixPage() {
  const doc = await getJSON("data/ich_matrix.json");
  const rows = doc.guidelines || [];
  const stages = [...new Set(rows.map((g) => g.stage).filter(Boolean))].sort();
  const pillars = stages.map((st) => ({
    id: st,
    label: st,
    count: rows.filter((g) => g.stage === st).length,
  }));

  let activeStage = "all";
  let searchQuery = "";

  const renderCards = () => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = rows.filter((g) => {
      if (activeStage !== "all" && g.stage !== activeStage) return false;
      if (q && !(`${g.code} ${g.title} ${g.stage} ${g.summary}`.toLowerCase().includes(q))) return false;
      return true;
    });
    if (!filtered.length) {
      return html`<p class="muted" style="padding:1rem 0">No matching ICH guidelines found. Clear the filter or choose "All sections".</p>`;
    }
    return html`<div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
      ${filtered.map((g) => renderCompactEntryCard({
        title: `${g.code}: ${g.title}`,
        tag: g.stage || "ICH Quality",
        teaser: firstSentenceTeaser(g.summary || ""),
        open: false,
        bodyHtml: html`
          <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${g.summary}</p>
          ${g.url ? html`<p style="margin:0;font-size:.84rem"><a href="${g.url}" target="_blank" rel="noopener">FDA / ICH Guidance →</a></p>` : ""}
        `,
      }))}
    </div>`;
  };

  return {
    title: "ICH Q1–Q12 Quality Guidelines Quick-Reference Matrix",
    body: html`
      <h1>ICH Q1–Q12 Quality Guidelines Quick-Reference Matrix</h1>
      <p class="lead">Concise map of the International Council for Harmonisation (ICH) Quality guidelines governing stability, analytical validation, impurities, biologics comparability, QbD, and cGMP lifecycle management (${rows.length} guidelines; checked ${doc.checked}).</p>
      <div data-enc-bar>${renderPillarFilterBar(pillars, activeStage, { totalCount: rows.length, placeholder: "Filter ICH Q1–Q12 guidelines, stability, QbD, or stage…" })}</div>
      <div data-enc-sections>${renderCards()}</div>
      <p class="muted small">Related: <a href="#/ref/departments/analytical">Analytical QC</a> · <a href="#/ref/departments/manufacturing">Commercial Manufacturing</a> · <a href="#/ref/glossary">Acronym Glossary</a>.</p>
    `,
    mount(root) {
      const secHost = root.querySelector("[data-enc-sections]");
      const redraw = () => {
        root.querySelectorAll("[data-enc-pillar]").forEach((btn) => {
          btn.setAttribute("aria-pressed", btn.dataset.encPillar === activeStage ? "true" : "false");
        });
        const sel = root.querySelector("[data-enc-pillar-select]");
        if (sel && sel.value !== activeStage) sel.value = activeStage;
        if (secHost) secHost.innerHTML = String(renderCards());
      };
      return attachEncyclopediaControls(root, {
        onPillar(id) {
          activeStage = id || "all";
          redraw();
        },
        onSearch(val) {
          searchQuery = val || "";
          redraw();
        },
      });
    },
  };
}
'''


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    path = repo_root / "site" / "js" / "v61b_reference.js"
    if not path.is_file():
        return {"site/js/v61b_reference.js": "missing"}
    src = path.read_text(encoding="utf-8")
    if "renderPillarFilterBar" in src and "attachEncyclopediaControls" in src and "firstSentenceTeaser" in src:
        return {"site/js/v61b_reference.js": "unchanged"}

    trace_match = re.search(
        r"export async function traceStoryboardsPage\s*\(.*?(?=\nexport async function ichMatrixPage\b)",
        src,
        re.DOTALL,
    )
    if not trace_match:
        return {"site/js/v61b_reference.js": "no_match"}

    trace_fn = trace_match.group(0).rstrip()
    updated = f"{V61B_COMPACT_HEADER}\n{trace_fn}\n\n{ICH_MATRIX_COMPACT_JS}"
    if updated == src:
        return {"site/js/v61b_reference.js": "unchanged"}
    path.write_text(updated, encoding="utf-8")
    return {"site/js/v61b_reference.js": "updated"}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        js_dir = root / "site" / "js"
        js_dir.mkdir(parents=True)
        (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")

        (js_dir / "ui.js").write_text(
            "export function html(strings, ...vals) {\n"
            "  let out = strings[0];\n"
            "  for (let i = 0; i < vals.length; i++) {\n"
            "    const v = Array.isArray(vals[i]) ? vals[i].join('') : (vals[i] ?? '');\n"
            "    out += String(v) + strings[i + 1];\n"
            "  }\n"
            "  return out;\n"
            "}\n",
            encoding="utf-8",
        )
        (js_dir / "data.js").write_text(
            'export async function getJSON(p) {\n'
            '  if (p.includes("glossary")) return { checked: "2026-11-30", terms: [{ term: "IND", full: "Investigational New Drug", category: "Regulatory", plain: "Plain e.g. FDA filing. More.", technical: "21 CFR 312.", link: "#/ref/pathways", source: "https://fda.gov" }] };\n'
            '  if (p.includes("ich")) return { checked: "2026-11-30", guidelines: [{ code: "ICH Q8", title: "Pharm Dev", stage: "Formulation", summary: "Covers QbD (e.g. design space). More.", url: "https://fda.gov" }] };\n'
            '  return { storyboards: [{ id: "imatinib", drug_name: "Imatinib", drug_slug: "imatinib", modality: "Small Molecule", headline: "CML", plain_intro: "Intro", stages: [], sources: [] }] };\n'
            '}\n',
            encoding="utf-8",
        )
        (js_dir / "encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar(p, a, o) { return html`<div class="pbp-enc-controls">${o.placeholder}</div>`; }\n'
            'export function renderCompactEntryCard(e) { return html`<details class="pbp-enc-card"><summary>${e.title}: ${e.teaser}</summary>${e.bodyHtml}</details>`; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n',
            encoding="utf-8",
        )
        (js_dir / "v61b_reference.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\n'
            'export async function glossaryPage() { return { title: "G", body: "" }; }\n'
            'export async function traceStoryboardsPage() { return { title: "T", body: html`<p>Trace</p>` }; }\n'
            'export async function ichMatrixPage() { return { title: "I", body: "" }; }\n',
            encoding="utf-8",
        )

        res1 = apply_patch(root)
        assert res1 == {"site/js/v61b_reference.js": "updated"}, res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert res2 == {"site/js/v61b_reference.js": "unchanged"}, res2

        subprocess.run(["node", "--check", str(js_dir / "v61b_reference.js")], check=True)

        node_test = """
import assert from "node:assert/strict";
import { glossaryPage, traceStoryboardsPage, ichMatrixPage } from "./site/js/v61b_reference.js";

const g = await glossaryPage(new URLSearchParams(), "explore");
assert.equal(typeof g.mount, "function");
assert.ok(g.body.includes("Plain e.g. FDA filing."));
assert.ok(!g.body.includes("Plain e.g. FDA filing. More.</summary>"));

const t = await traceStoryboardsPage();
assert.ok(t.body.includes("Trace"));

const i = await ichMatrixPage();
assert.equal(typeof i.mount, "function");
assert.ok(i.body.includes("Covers QbD (e.g. design space)."));
console.log("NODE_V61B_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61B_OK" in proc.stdout
        print("SELFTEST_OK")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="Run self-test in a temporary directory")
    group.add_argument("--apply", metavar="REPO_DIR", help="Apply patch idempotently to REPO_DIR")
    args = parser.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    repo_root = pathlib.Path(args.apply).resolve()
    res = apply_patch(repo_root)
    for k, v in res.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
