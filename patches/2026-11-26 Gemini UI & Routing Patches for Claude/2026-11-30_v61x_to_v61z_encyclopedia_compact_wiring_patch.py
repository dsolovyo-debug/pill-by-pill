#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1x, v6.1y, and v6.1z modules:
- site/js/controlled_substances.js (v6.1x, controlledSubstancesPage)
- site/js/pricing_access.js (v6.1y, pricingAccessPage)
- site/js/special_populations.js (v6.1z, specialPopulationsPage)

Preserves each page's `{ html: page(...) }` contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61x_to_v61z_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61x_to_v61z_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import tempfile

ABBREV_HELPER_JS = r'''const _ABBREV_RE = /\b(?:e\.g|i\.e|U\.S(?:\.C)?|U\.K|C\.F\.R|F\.D\.A|vs|etc|et\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\./gi;

function firstSentenceTeaser(text, maxLen = 120) {
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_ABBREV_RE, (m) => m.replace(/\./g, "\u0000"));
  const first = (masked.split(/(?<=[.!?])\s+/)[0] || masked).replace(/\u0000/g, ".");
  return first.length > maxLen ? `${first.slice(0, maxLen - 3)}…` : first;
}
'''

MODULE_SPECS = {
    "controlled_substances.js": {
        "fn": "controlledSubstancesPage",
        "json": "data/controlled_substances.json",
        "svg": "controlledSpectrumSvg()",
        "trail_label": "Controlled Substances & REMS",
        "title": "Controlled Substances, DEA Scheduling, ADFs & Opioid REMS",
        "lede_explore": "How federal drug schedules (I–V), supply quotas, tamper-resistant pills, opioid safety programs, and OTC naloxone protect patients.",
        "lede_ref": "CSA Schedules I–V, 8-factor scheduling, CSOS/Form 222/ARCOS, HAP & Category 1–3 ADFs, OA REMS Mail-Back Envelopes, OTC naloxone, and MATE Act.",
        "placeholder": "Filter DEA Schedules, CSOS/ARCOS, ADFs, or Opioid REMS…",
        "verified_note": "against DEA CSA Schedules I–V, DEA Diversion Control (CSOS/Form 222/ARCOS), FDA Abuse-Potential / ADF, and Opioid Analgesic REMS documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on controlled substances and REMS.", href: env === "explore" ? "#/ref/controlled-substances" : "#/explore/controlled-substances" },',
            '        { title: "Pharmacovigilance & Drug Safety", text: "FAERS, REMS, and post-market safety monitoring.", href: "#/ref/safety" },',
            '        { title: "Supply Chain & DSCSA", text: "Serialization, cold chain, and drug shortage tracking.", href: "#/ref/supply-chain" },',
        ],
    },
    "pricing_access.js": {
        "fn": "pricingAccessPage",
        "json": "data/pricing_access.json",
        "svg": "pricingWaterfallSvg()",
        "trail_label": "Drug Pricing, IRA & 340B",
        "title": "US Drug Pricing, IRA Negotiation, 340B & Medicaid Best Price",
        "lede_explore": "How Medicare drug price negotiation, $2,000 Part D caps, 340B hospital discounts, and Medicaid rebates shape what medicines cost.",
        "lede_ref": "IRA Maximum Fair Price (9-yr/13-yr), Part D $2,000 cap, HRSA 340B ($81.4B), Medicaid MDRP (23.1% / Best Price / CPI-U), and Medicare Part B ASP+6%.",
        "placeholder": "Filter IRA negotiation, 340B, Medicaid MDRP, or Part B ASP…",
        "verified_note": "against CMS IRA Medicare Drug Price Negotiation, HRSA 340B OPA, Medicaid MDRP, and Medicare Part B ASP documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on US drug pricing and access.", href: env === "explore" ? "#/ref/pricing-access" : "#/explore/pricing-access" },',
            '        { title: "Pharma Software & Economics", text: "Gross-to-net economics, R&D capital, and launch models.", href: "#/ref/economics" },',
            '        { title: "Global Regulatory & HTA", text: "Compare US CMS/ICER access with NICE, HAS, and IQWiG.", href: "#/ref/global-reg" },',
        ],
    },
    "special_populations.js": {
        "fn": "specialPopulationsPage",
        "json": "data/special_populations.json",
        "svg": "specialPopulationsSvg()",
        "trail_label": "Special Populations & Diversity",
        "title": "Special Populations: Pediatric, PLLR, Geriatric & Trial Diversity",
        "lede_explore": "How drugmakers test and label medicines for children, pregnant or breastfeeding women, older adults, kidney/liver patients, and diverse communities.",
        "lede_ref": "PREA & BPCA (+6-mo exclusivity), iPSP/RACE Act, PLLR (8.1–8.3), ICH E7 geriatrics, renal/Child-Pugh PK, and FDORA § 3601 Diversity Action Plans.",
        "placeholder": "Filter PREA/BPCA, PLLR, geriatrics, or Diversity Action Plans…",
        "verified_note": "against FDA PREA/BPCA, RACE Act, PLLR Final Rule, ICH E7 Geriatrics, Renal/Hepatic PK, and FDORA Diversity Action Plan documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on special populations and trial diversity.", href: env === "explore" ? "#/ref/special-populations" : "#/explore/special-populations" },',
            '        { title: "Rare Diseases & Orphan Drugs", text: "Orphan exclusivity, pediatric PRVs, and expanded access.", href: "#/ref/orphan" },',
            '        { title: "ADME, PK & MedChem", text: "How renal/hepatic clearance and CYP DDIs drive dose adjustments.", href: "#/ref/adme" },',
        ],
    },
}


def _render_module_tail(spec: dict) -> str:
    more_lines = "\n".join(spec["more"])
    return f'''{ABBREV_HELPER_JS}
export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{
  const doc = await data.getJSON({json.dumps(spec["json"])});
  const exploreMode = env === "explore";
  const sectionDefs = SECTIONS.filter(([, , key]) => Boolean(key));
  const pillars = sectionDefs.map(([id, label, key]) => ({{ id, label, count: (doc[key] || []).length }}));
  const totalCount = pillars.reduce((acc, p) => acc + p.count, 0);

  let activeSec = (query && query.get("section")) || "all";
  if (activeSec !== "all" && !sectionDefs.some(([id]) => id === activeSec)) {{
    activeSec = "all";
  }}
  let searchQuery = "";

  const matchesQuery = (x, q) => {{
    if (!q) return true;
    const hay = `${{x.name || ""}} ${{x.category || ""}} ${{x.plain || ""}} ${{x.technical || ""}}`.toLowerCase();
    return hay.includes(q);
  }};

  const renderGroup = (title, items) => html`
    <section class="x-panel">
      <h2>${{title}}</h2>
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${{items.map((x) => {{
          const fullText = String((exploreMode ? x.plain : x.technical) || "");
          const teaser = firstSentenceTeaser(fullText);
          const bodyHtml = html`
            <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{fullText}}</p>
            ${{x.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{x.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `;
          return renderCompactEntryCard({{
            title: x.name,
            tag: x.category || "",
            teaser,
            bodyHtml,
            open: false,
          }});
        }})}}
      </div>
    </section>`;

  const renderSections = () => {{
    const q = searchQuery.trim().toLowerCase();
    const visible = sectionDefs
      .filter(([id]) => activeSec === "all" || activeSec === id)
      .map(([id, label, key]) => [id, label, (doc[key] || []).filter((x) => matchesQuery(x, q))])
      .filter(([, , items]) => items.length > 0);
    if (!visible.length) {{
      return html`<p class="muted" style="padding:1rem 0">No matching entries found. Clear the filter or choose "All sections".</p>`;
    }}
    return visible.map(([, label, items]) => renderGroup(label, items));
  }};

  const body = html`
    ${{{spec["svg"]}}}
    <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: {json.dumps(spec["placeholder"])} }})}}</div>
    <div data-enc-sections>${{renderSections()}}</div>
    <p class="muted small">Verified ${{doc.checked}} {spec["verified_note"]}</p>`;

  return {{
    html: page({{
      trail: env === "explore" ? [EXP_HOME, [{json.dumps(spec["trail_label"])}]] : [REF_HOME, [{json.dumps(spec["trail_label"])}]],
      kicker: `${{Object.values(doc.counts || {{}}).reduce((a, b) => a + b, 0) || totalCount}} primary-sourced standards`,
      title: {json.dumps(spec["title"])},
      lede: env === "explore"
        ? {json.dumps(spec["lede_explore"])}
        : {json.dumps(spec["lede_ref"])},
      body,
      more: [
{more_lines}
      ],
    }}),
    mount(root) {{
      const secHost = root.querySelector("[data-enc-sections]");
      const redraw = () => {{
        root.querySelectorAll("[data-enc-pillar]").forEach((btn) => {{
          btn.setAttribute("aria-pressed", btn.dataset.encPillar === activeSec ? "true" : "false");
        }});
        const sel = root.querySelector("[data-enc-pillar-select]");
        if (sel && sel.value !== activeSec) sel.value = activeSec;
        if (secHost) secHost.innerHTML = String(renderSections());
      }};
      return attachEncyclopediaControls(root, {{
        onPillar(id) {{
          activeSec = id || "all";
          redraw();
        }},
        onSearch(val) {{
          searchQuery = val || "";
          redraw();
        }},
      }});
    }},
  }};
}}
'''


def _patch_module(path: pathlib.Path, spec: dict) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "renderPillarFilterBar" in src and "attachEncyclopediaControls" in src and "firstSentenceTeaser" in src:
        return "unchanged"

    import_line = 'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";\n'
    if import_line not in src:
        anchor = 'import { page } from "./layout.js";\n'
        if anchor in src:
            src = src.replace(anchor, anchor + import_line, 1)
        else:
            src = import_line + src

    fn_re = re.compile(rf"export async function {re.escape(spec['fn'])}\s*\(.*\Z", re.DOTALL)
    if not fn_re.search(src):
        return "no_match"
    replacement = _render_module_tail(spec)
    updated = fn_re.sub(lambda _m: replacement, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    js_dir = repo_root / "site" / "js"
    return {
        f"site/js/{fname}": _patch_module(js_dir / fname, spec)
        for fname, spec in MODULE_SPECS.items()
    }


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
            'export async function getJSON() {\n'
            '  return {\n'
            '    checked: "2026-11-30",\n'
            '    counts: { a: 1 },\n'
            '    s1: [{ id: "x1", name: "Item 1", category: "Cat", plain: "Plain e.g. sample. More.", technical: "Tech U.S. FDA sample. More.", url: "https://fda.gov" }],\n'
            '  };\n'
            '}\n',
            encoding="utf-8",
        )
        (js_dir / "layout.js").write_text("export function page(opts) { return String(opts.body); }\n", encoding="utf-8")
        (js_dir / "encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar(p, a, o) { return html`<div class="pbp-enc-controls">${o.placeholder}</div>`; }\n'
            'export function renderCompactEntryCard(e) { return html`<details class="pbp-enc-card"><summary>${e.title}: ${e.teaser}</summary>${e.bodyHtml}</details>`; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n',
            encoding="utf-8",
        )

        for fname, spec in MODULE_SPECS.items():
            (js_dir / fname).write_text(
                'import { html } from "./ui.js";\n'
                'import * as data from "./data.js";\n'
                'import { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\n'
                'const REF_HOME = ["Overview", "#/ref"];\n'
                'const SECTIONS = [["all", "All", null], ["s1", "Sec 1", "s1"]];\n'
                f'function {spec["svg"].rstrip("()")}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        assert all(v == "updated" for v in res1.values()), res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert all(v == "unchanged" for v in res2.values()), res2

        for fname in MODULE_SPECS:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { controlledSubstancesPage } from "./site/js/controlled_substances.js";
import { pricingAccessPage } from "./site/js/pricing_access.js";
import { specialPopulationsPage } from "./site/js/special_populations.js";

for (const fn of [controlledSubstancesPage, pricingAccessPage, specialPopulationsPage]) {
  const res = await fn(new URLSearchParams(), "explore");
  assert.equal(typeof res.mount, "function");
  assert.ok(res.html.includes("pbp-enc-controls"));
  assert.ok(res.html.includes("Plain e.g. sample."));
  assert.ok(!res.html.includes("Plain e.g. sample. More.</summary>"));
}
console.log("NODE_V61XYZ_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61XYZ_OK" in proc.stdout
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
