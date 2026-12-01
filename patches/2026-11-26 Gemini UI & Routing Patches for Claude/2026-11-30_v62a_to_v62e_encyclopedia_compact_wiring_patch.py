#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.2a-v6.2e modules:
- site/js/radiopharma.js (v6.2a, radiopharmaPage)
- site/js/combo_products.js (v6.2b, comboProductsPage)
- site/js/complex_quality.js (v6.2c, complexQualityPage)
- site/js/shortages_resilience.js (v6.2d, shortagesResiliencePage)
- site/js/amr_antiinfectives.js (v6.2e, amrAntiinfectivesPage)

Uses renderPillarFilterBar(), renderCompactEntryCard(), and attachEncyclopediaControls()
with tagged `html`` templates (zero `.join()` on `html`` item arrays), live section +
keyword filtering that preserves search input focus via `mount(root)`, and
abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v62a_to_v62e_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v62a_to_v62e_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import tempfile

MODULE_SPECS = {
    "radiopharma.js": {
        "fn": "radiopharmaPage",
        "json": "data/radiopharma.json",
        "svg": "radiopharmaSvg()",
        "trail_label": "Radiopharmaceuticals & Theranostics",
        "title": "Radiopharmaceuticals, Theranostics, PET cGMP & NRC Licensing",
        "lede_explore": "How radioactive imaging tracers and targeted cancer radiotherapies are manufactured before decay, tested safely, and licensed for hospitals.",
        "lede_ref": "Oncology RPT dosage optimization & late radiation toxicity, 21 CFR 212 PET cGMP, 21 CFR 361.1 RDRC, and NRC 10 CFR Parts 32/35.",
        "placeholder": "Filter theranostics, PET cGMP, RDRC, or NRC licensing…",
        "verified_note": "against FDA Oncology RPT, PET Drug cGMP (21 CFR 212), RDRC (21 CFR 361.1), and US NRC 10 CFR Part 35 documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on radiopharmaceuticals and theranostics.", href: env === "explore" ? "#/ref/radiopharma" : "#/explore/radiopharma" },',
            '      { title: "Companion Diagnostics & Biomarkers", text: "Co-developing PET imaging agents and CDx assays for targeted therapy.", href: "#/ref/cdx" },',
            '      { title: "Sterile Manufacturing & Cleanrooms", text: "Aseptic processing, isolators, and Annex 1 / 21 CFR 211/212 controls.", href: "#/ref/sterile" },',
        ],
    },
    "combo_products.js": {
        "fn": "comboProductsPage",
        "json": "data/combo_products.json",
        "svg": "comboProductsSvg()",
        "trail_label": "Combination Products & Devices",
        "title": "Combination Products, Drug-Device Co-Dev, Part 4 cGMP & HFE",
        "lede_explore": "How pre-filled syringes, auto-injector pens, asthma inhalers, and drug-eluting stents are approved, manufactured, and usability-tested.",
        "lede_ref": "OCP PMOA & RFD (21 CFR Part 3), 21 CFR Part 4 streamlined cGMP/QMSR, vial-to-pen bridging, EDDCs, Human Factors, and 21 CFR 4.102 PMSR.",
        "placeholder": "Filter OCP/PMOA, Part 4 cGMP, Human Factors, or PMSR…",
        "verified_note": "against FDA Office of Combination Products (21 CFR Part 3 & Part 4), EDDC, Emergency-Use Injectors, HFE, and PMSR documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on combination products.", href: env === "explore" ? "#/ref/combo-products" : "#/explore/combo-products" },',
            '      { title: "Sterile Manufacturing & Cleanrooms", text: "Aseptic filling of pre-filled syringes and cartridges.", href: "#/ref/sterile" },',
            '      { title: "Digital Health, SaMD & AI/ML", text: "Connected injectors, PDURS, and device software.", href: "#/ref/digital-health" },',
        ],
    },
    "complex_quality.js": {
        "fn": "complexQualityPage",
        "json": "data/complex_quality.json",
        "svg": "complexQualitySvg()",
        "trail_label": "Complex Generics, Impurities & Botanicals",
        "title": "Complex Generics, Nitrosamines, ICH Q3D/Q3E & Botanical Drugs",
        "lede_explore": "How regulators catch trace nitrosamines and heavy metals, approve complex inhalers or creams, and regulate plant-derived prescription drugs.",
        "lede_ref": "Nitrosamines/NDSRIs (CPCA), GDUFA III Complex Generics & PSGs (Q1/Q2/Q3), ICH Q3D(R2)/Q3C/Q3E/M7 impurities, and Botanical Drug NDAs.",
        "placeholder": "Filter nitrosamines, complex generics, ICH Q3D, or botanicals…",
        "verified_note": "against FDA Nitrosamine/NDSRI, GDUFA III Complex Generics/PSGs, ICH Q3D(R2)/Q3C/Q3E/M7, and Botanical Drug Development documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on complex quality, impurities, and botanicals.", href: env === "explore" ? "#/ref/complex-quality" : "#/explore/complex-quality" },',
            '      { title: "ICH Q1–Q12 Quality Matrix", text: "Core ICH stability, analytical validation, and lifecycle guidelines.", href: "#/ref/ich" },',
            '      { title: "OTC Monographs & DSHEA", text: "Contrast Botanical Drug NDAs with DSHEA herbal dietary supplements.", href: "#/ref/otc-compounding" },',
        ],
    },
    "shortages_resilience.js": {
        "fn": "shortagesResiliencePage",
        "json": "data/shortages_resilience.json",
        "svg": "shortagesResilienceSvg()",
        "trail_label": "Drug Shortages, Supply Resilience & Essential Meds",
        "title": "Drug Shortages, Supply Chain Resilience & Essential Medicines",
        "lede_explore": "Why medicines run short, how FDA and manufacturers prevent disruptions, and how federal stockpiles and domestic onshoring protect essential drugs.",
        "lede_ref": "FDASIA § 506C shortage reporting, CARES Act RMPs (§ 506C(j)) & CDER QMM, EO 13944/14017 essential medicines & KSM onshoring, and ASPR SNS / BARDA IBMSC.",
        "placeholder": "Filter § 506C shortages, CARES RMPs, QMM, or onshoring…",
        "verified_note": "against FDA Drug Shortages (FDASIA 506C / CARES Act), CDER QMM, EO 13944 / 14017, and HHS ASPR SNS / BARDA IBMSC documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on drug shortages, QMM, and essential medicines.", href: env === "explore" ? "#/ref/shortages-resilience" : "#/explore/shortages-resilience" },',
            '      { title: "Supply Chain, DSCSA & Cold Chain", text: "Serialization, track-and-trace, and cold-chain distribution controls.", href: "#/ref/supply-chain" },',
            '      { title: "Complex Generics & Nitrosamines", text: "PSGs, GDUFA III, and temporary nitrosamine limits to avert shortages.", href: "#/ref/complex-quality" },',
        ],
    },
    "amr_antiinfectives.js": {
        "fn": "amrAntiinfectivesPage",
        "json": "data/amr_antiinfectives.json",
        "svg": "amrAntiinfectivesSvg()",
        "trail_label": "AMR, Antibiotics, Phages & CARB-X",
        "title": "Antimicrobial Resistance, Antibiotics, Phages & CARB-X Incentives",
        "lede_explore": "How new antibiotics earn extra market protection, how labs track superbug resistance, and how phages and beneficial microbes fight drug-resistant infections.",
        "lede_ref": "QIDP (GAIN 5-yr exclusivity) & LPAD (§ 506(h)), FDA STIC breakpoints (§ 511A), CDC ARLN/NARMS, CARB-X/BARDA push incentives, and CBER phage & LBP biologics.",
        "placeholder": "Filter QIDP/LPAD, STIC breakpoints, CARB-X, or phage therapy…",
        "verified_note": "against FDA QIDP/LPAD/STIC, CDC AR Lab Network & NARMS, NIAID/CARB-X, HHS BARDA, and FDA CBER Phage/LBP documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on AMR incentives, breakpoints, and phage therapy.", href: env === "explore" ? "#/ref/amr-antiinfectives" : "#/explore/amr-antiinfectives" },',
            '      { title: "Vaccines, Immunology & Adjuvants", text: "CBER vaccine platforms, ACIP governance, and mucosal immunity.", href: "#/ref/vaccines" },',
            '      { title: "Drug Shortages & Essential Meds", text: "Protecting critical hospital antibiotics and sterile IV supplies.", href: "#/ref/shortages-resilience" },',
        ],
    },
}


def _render_compact_body(spec: dict) -> str:
    more_lines = "\n".join(spec["more"])
    return f'''const _ABBREV_RE = /\\b(?:e\\.g|i\\.e|U\\.S(?:\\.C)?|U\\.K|C\\.F\\.R|F\\.D\\.A|vs|etc|et\\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\\./gi;

function firstSentenceTeaser(text, maxLen = 120) {{
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_ABBREV_RE, (m) => m.replace(/\\./g, "\\u0000"));
  const first = (masked.split(/(?<=[.!?])\\s+/)[0] || masked).replace(/\\u0000/g, ".");
  return first.length > maxLen ? `${{first.slice(0, maxLen - 3)}}…` : first;
}}

export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{
  const doc = await data.getJSON({json.dumps(spec["json"])});
  const exploreMode = env === "explore";
  const sectionDefs = SECTIONS.filter(([, , key]) => Boolean(key));
  const sections = sectionDefs.map(([id, label, key]) => ({{
    key: id,
    label,
    items: doc[key] || [],
  }}));
  const pillars = sections.map((s) => ({{ id: s.key, label: s.label, count: s.items.length }}));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);

  let activeSec = (query && query.get("section")) || "all";
  if (activeSec !== "all" && !sections.some((s) => s.key === activeSec)) {{
    activeSec = "all";
  }}
  let searchQuery = "";

  const matchesQuery = (x, q) => {{
    if (!q) return true;
    const hay = `${{x.name || ""}} ${{x.category || ""}} ${{x.plain || ""}} ${{x.technical || ""}}`.toLowerCase();
    return hay.includes(q);
  }};

  const renderSections = () => {{
    const q = searchQuery.trim().toLowerCase();
    const visible = sections
      .filter((s) => activeSec === "all" || activeSec === s.key)
      .map((s) => ({{ ...s, items: s.items.filter((x) => matchesQuery(x, q)) }}))
      .filter((s) => s.items.length > 0);
    if (!visible.length) {{
      return html`<p class="muted" style="padding:1rem 0">No matching topics found. Clear the filter or choose "All sections".</p>`;
    }}
    return visible.map((s) => html`
      <section class="x-panel">
        <h2>${{s.label}}</h2>
        <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
          ${{s.items.map((x) => {{
            const text = String((exploreMode ? x.plain : x.technical) || "");
            return renderCompactEntryCard({{
              title: x.name,
              tag: x.category || "",
              teaser: firstSentenceTeaser(text),
              open: false,
              bodyHtml: html`
                <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{text}}</p>
                ${{x.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{x.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
              `,
            }});
          }})}}
        </div>
      </section>
    `);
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
      lede: exploreMode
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
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "renderCompactEntryCard" in src and "mount(root)" in src and "firstSentenceTeaser" in src:
        return "unchanged"

    imp_line = 'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";\n'
    if "encyclopedia_compact.js" not in src:
        m = re.search(r'^(import [^\n]+\n)+', src, flags=re.M)
        if not m:
            return "no_match"
        src = src[:m.end()] + imp_line + src[m.end():]

    fn_pat = re.compile(rf'(?:const _ABBREV_RE = [\s\S]*?)?\bexport async function {re.escape(spec["fn"])}\b[\s\S]*\Z')
    if not fn_pat.search(src):
        return "no_match"

    updated = fn_pat.sub(lambda _m: _render_compact_body(spec), src, count=1)
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    js_dir = repo_root / "site" / "js"
    for fname, spec in MODULE_SPECS.items():
        res[f"site/js/{fname}"] = _patch_module(js_dir / fname, spec)
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        js_dir = root / "site" / "js"
        js_dir.mkdir(parents=True)
        (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
        (js_dir / "ui.js").write_text("export function html(s, ...v) { return String.raw(s, ...v); }\n", encoding="utf-8")
        (js_dir / "data.js").write_text("export async function getJSON() { return {}; }\n", encoding="utf-8")
        (js_dir / "layout.js").write_text("export function page(o) { return o.body; }\n", encoding="utf-8")
        (js_dir / "encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar() { return html`<div></div>`; }\n'
            'export function renderCompactEntryCard(e) { return html`<details><summary>${e.title}</summary>${e.bodyHtml}</details>`; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n',
            encoding="utf-8",
        )

        for fname, spec in MODULE_SPECS.items():
            svg_fn = spec["svg"].rstrip("()")
            (js_dir / fname).write_text(
                'import { html } from "./ui.js";\n'
                'import * as data from "./data.js";\n'
                'import { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\n'
                'const REF_HOME = ["Overview", "#/ref"];\n'
                'const SECTIONS = [["all", "All", null], ["s1", "Sec 1", "k1"]];\n'
                f'function {svg_fn}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        assert all(v == "updated" for v in res1.values()), res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert all(v == "unchanged" for v in res2.values()), res2

        for fname in MODULE_SPECS:
            p = js_dir / fname
            txt = p.read_text(encoding="utf-8")
            assert "var(--card)" not in txt
            assert "split(/(?<=\\.)\\s+/)" not in txt
            subprocess.run(["node", "--check", str(p)], check=True)

        print("V62A_TO_V62E_COMPACT_SELFTEST_OK")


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
