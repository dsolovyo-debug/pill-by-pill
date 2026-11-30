#!/usr/bin/env python3
"""
Pill by Pill Patch: Wire encyclopedia_compact.js into v6.2m, v6.2n, and v6.2o modules:
- site/js/analytical_usp_q12.js (v6.2m)
- site/js/nonclinical_nams.js (v6.2n)
- site/js/babe_bcs_nti.js (v6.2o)

Uses renderPillarFilterBar(), renderCompactEntryCard(), and attachEncyclopediaControls()
with tagged `html`` templates (zero `.join()` on `html`` item arrays), live section +
keyword filtering that preserves search input focus, and `--apply <tree>` + `--selftest`
with `node --check` ESM verification.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MODULE_SPECS = {
    "analytical_usp_q12.js": {
        "fn": "analyticalUspQ12Page",
        "slug": "analytical-usp-q12",
        "json": "data/analytical_usp_q12.json",
        "svg": "renderAnalyticalSvg()",
        "eyebrow_explore": "Explore · Quality & Lifecycle",
        "eyebrow_ref": "Reference · Quality & Lifecycle",
        "h1": "Analytical Validation (ICH Q2/Q14), USP Compendia, ICH Q12 &amp; Stability",
        "lede_explore": "How labs prove every medicine test works accurately, follow official USP quality standards, manage post-approval factory updates, and verify shelf life.",
        "lede_ref": "Primary-sourced reference covering ICH Q2(R2)/Q14 AQbD validation, FD&C § 501(b) USP-NF compendial standards, ICH Q12 Established Conditions/PACMPs, and ICH Q1 stability testing.",
        "placeholder": "Filter ICH Q2/Q14, USP, ICH Q12, or stability topics…",
        "sections": [
            ("ich_q2_q14_aqbd", "ICH Q2 / Q14 AQbD", "1. ICH Q2(R2) & Q14 Analytical Validation & AQbD"),
            ("usp_compendia_standards", "USP-NF Compendia", "2. USP-NF Compendia, Reference Standards & Lab Controls"),
            ("ich_q12_lifecycle", "ICH Q12 Lifecycle", "3. ICH Q12 Post-Approval Lifecycle Management & Established Conditions"),
            ("ich_q1_stability", "Stability (ICH Q1)", "4. Stability Testing: ICH Q1 Consolidated, Q1A(R2), Q1B & Q1E"),
        ],
    },
    "nonclinical_nams.js": {
        "fn": "nonclinicalNamsPage",
        "slug": "nonclinical-nams",
        "json": "data/nonclinical_nams.json",
        "svg": "renderNonclinicalSvg()",
        "eyebrow_explore": "Explore · Preclinical & Safety",
        "eyebrow_ref": "Reference · Preclinical & Safety",
        "h1": "Nonclinical Safety, GLP Toxicology, Carcinogenicity &amp; NAMs (3Rs)",
        "lede_explore": "How scientists check a new medicine's safety before human trials—and how modern organoids, organs-on-chips, and weight-of-evidence rules reduce animal testing.",
        "lede_ref": "Primary-sourced reference covering ICH M3(R2), 21 CFR Part 58 GLP, ICH S6(R1)/S9 biologics & oncology tox, ICH S1B(R1)/M7/S7B, ICH S5(R3), and FDA NAMs.",
        "placeholder": "Filter GLP, ICH M3/S6/S9, carcinogenicity, or NAMs topics…",
        "sections": [
            ("ich_m3_glp_tox", "ICH M3(R2) & GLP", "1. ICH M3(R2), GLP (21 CFR Part 58) & IND-Enabling Toxicology"),
            ("ich_s6_s9_biologics_tox", "Biologics & Oncology", "2. Biologics (ICH S6(R1)), Oncology (ICH S9) & Streamlined mAb Studies"),
            ("ich_s1_s7_safety", "Carcinogenicity & M7", "3. Carcinogenicity (ICH S1B(R1)), Genotoxicity & Safety Pharmacology"),
            ("nams_3rs_dart", "NAMs, 3Rs & DART", "4. New Approach Methodologies (NAMs), 3Rs & Reproductive/DART"),
        ],
    },
    "babe_bcs_nti.js": {
        "fn": "babeBcsNtiPage",
        "slug": "babe-bcs-nti",
        "json": "data/babe_bcs_nti.json",
        "svg": "renderBabeSvg()",
        "eyebrow_explore": "Explore · Clinical Pharmacology & Generics",
        "eyebrow_ref": "Reference · Clinical Pharmacology & Generics",
        "h1": "Bioequivalence (BA/BE), BCS M9 Biowaivers, NTI Drugs &amp; IVPT / PBPK",
        "lede_explore": "How FDA proves a generic pill, cream, or reformulated medicine delivers the exact same blood levels and effect as the original brand product.",
        "lede_ref": "Primary-sourced reference covering 21 CFR Part 320 BA/BE, 80–125% TOST & RSABE, ICH M9 BCS biowaivers, 4-period NTI replicate designs, food-effect studies, IVRT/IVPT, and PBPK.",
        "placeholder": "Filter BA/BE, BCS M9, NTI, or IVPT/PBPK topics…",
        "sections": [
            ("be_fundamentals_rsabe", "BA/BE & RSABE", "1. Bioequivalence Fundamentals, Crossover Designs & RSABE"),
            ("bcs_m9_biowaivers", "BCS M9 Biowaivers", "2. BCS Class I & III Biowaivers (ICH M9) & Dissolution"),
            ("nti_food_effect", "NTI & Food Effect", "3. Narrow Therapeutic Index (NTI) Drugs & Food-Effect Studies"),
            ("ivpt_ivrt_mie", "IVRT / IVPT & PBPK", "4. Topical IVRT / IVPT & Model-Integrated PBPK Bioequivalence"),
        ],
    },
}


def _render_module_body(spec: dict) -> str:
    sec_rows = ",\n".join(
        f'    {{ key: {json.dumps(k)}, label: {json.dumps(lbl)}, title: {json.dumps(title)}, items: data[{json.dumps(k)}] || [] }}'
        for k, lbl, title in spec["sections"]
    )
    return f'''function renderSection(items, exploreMode) {{
  return html`<div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
    ${{items.map((it) => {{
      const fullText = String((exploreMode ? it.plain : it.technical) || "");
      const firstSentence = fullText.split(/(?<=\\.)\\s+/)[0] || fullText;
      const teaser = firstSentence.length > 120 ? `${{firstSentence.slice(0, 117)}}…` : firstSentence;
      const bodyHtml = html`
        <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{fullText}}</p>
        ${{it.url ? html`<p style="margin:0;font-size:.84rem">${{ext(it.url, "Official FDA / ICH source")}}</p>` : ""}}
      `;
      return renderCompactEntryCard({{
        title: it.name,
        tag: it.category || "",
        teaser,
        bodyHtml,
        open: false,
      }});
    }})}}
  </div>`;
}}

export async function {spec["fn"]}(container, mode = "ref") {{
  const exploreMode = mode === "explore";
  const data = await getJSON({json.dumps(spec["json"])});
  const sections = [
{sec_rows}
  ];

  const pillars = sections.map((s) => ({{ id: s.key, label: s.label, count: s.items.length }}));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);

  let active = "all";
  let query = "";

  const matchesQuery = (it, q) => {{
    if (!q) return true;
    const hay = `${{it.name || ""}} ${{it.category || ""}} ${{it.plain || ""}} ${{it.technical || ""}}`.toLowerCase();
    return hay.includes(q);
  }};

  container.innerHTML = String(html`
    <section class="page-head">
      <p class="eyebrow">${{exploreMode ? {json.dumps(spec["eyebrow_explore"])} : {json.dumps(spec["eyebrow_ref"])}}}</p>
      <h1>{spec["h1"]}</h1>
      <p class="lede">${{exploreMode ? {json.dumps(spec["lede_explore"])} : {json.dumps(spec["lede_ref"])}}}</p>
      <p style="font-size:.85rem;color:var(--muted,#555)">Verified ${{data.checked || "2026-11-24"}} · <a href="#/${{exploreMode ? "ref" : "explore"}}/{spec["slug"]}">Switch to ${{exploreMode ? "Reference" : "Explore"}} view</a></p>
    </section>
    ${{raw({spec["svg"]})}}
    <div data-enc-bar>${{renderPillarFilterBar(pillars, active, {{ totalCount, placeholder: {json.dumps(spec["placeholder"])} }})}}</div>
    <div data-enc-sections></div>
  `);

  const secHost = container.querySelector("[data-enc-sections]");
  const drawSections = () => {{
    const q = query.trim().toLowerCase();
    const visible = (active === "all" ? sections : sections.filter((s) => s.key === active))
      .map((s) => ({{ ...s, items: s.items.filter((it) => matchesQuery(it, q)) }}))
      .filter((s) => s.items.length > 0);

    container.querySelectorAll("[data-enc-pillar]").forEach((btn) => {{
      btn.setAttribute("aria-pressed", btn.dataset.encPillar === active ? "true" : "false");
    }});
    const sel = container.querySelector("[data-enc-pillar-select]");
    if (sel && sel.value !== active) sel.value = active;

    if (!visible.length) {{
      secHost.innerHTML = String(html`<p class="muted" style="margin:1rem 0">No matching topics found.</p>`);
      return;
    }}
    secHost.innerHTML = String(html`
      ${{visible.map((s) => html`<h2>${{s.title}}</h2>${{renderSection(s.items, exploreMode)}}`)}}
    `);
  }};

  drawSections();
  return attachEncyclopediaControls(container, {{
    onPillar: (next) => {{
      active = next || "all";
      drawSections();
    }},
    onSearch: (nextQ) => {{
      query = nextQ || "";
      drawSections();
    }},
  }});
}}
'''


def _patch_file(path: pathlib.Path, fname: str) -> bool:
    if not path.is_file():
        return False
    orig = path.read_text(encoding="utf-8")
    if "renderCompactEntryCard" in orig and "attachEncyclopediaControls" in orig:
        return False

    updated = re.sub(
        r'import\s+\{\s*esc\s*\}\s+from\s+"\./(?:dom|ui)\.js";',
        'import { html, raw, ext } from "./ui.js";\nimport { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";',
        orig,
        count=1,
    )
    if 'from "./encyclopedia_compact.js"' not in updated:
        raise RuntimeError(f"Could not update imports in {path}")

    idx = updated.find("function renderSection(")
    if idx == -1:
        raise RuntimeError(f"Could not find renderSection() in {path}")
    updated = updated[:idx] + _render_module_body(MODULE_SPECS[fname])

    if updated == orig:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []
    js_dir = root / "site" / "js"
    for fname in MODULE_SPECS:
        p = js_dir / fname
        if _patch_file(p, fname):
            changed.append(str(p.relative_to(root)))
    return {"patched_files": changed, "count": len(changed)}


def _run_node_check(js_path: pathlib.Path) -> None:
    node = shutil.which("node")
    if not node:
        return
    res = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
    if res.returncode != 0:
        raise AssertionError(f"node --check failed on {js_path}: {res.stderr}")


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")
        js_dir = root / "site" / "js"
        js_dir.mkdir(parents=True)

        for fname, spec in MODULE_SPECS.items():
            svg_fn = spec["svg"].rstrip("()")
            (js_dir / fname).write_text(
                f'import {{ getJSON }} from "./data.js";\n'
                f'import {{ esc }} from "./dom.js";\n'
                f'function {svg_fn}() {{ return `<svg></svg>`; }}\n'
                f'function renderSection(items, exploreMode) {{ return items.map(x => esc(x.name)).join(""); }}\n'
                f'export async function {spec["fn"]}(container, mode = "ref") {{ container.innerHTML = ""; }}\n',
                encoding="utf-8",
            )

        assert main(["--apply", str(root)]) == 0
        for fname in MODULE_SPECS:
            p = js_dir / fname
            txt = p.read_text(encoding="utf-8")
            assert "renderCompactEntryCard" in txt, fname
            assert "renderPillarFilterBar" in txt, fname
            assert "attachEncyclopediaControls" in txt, fname
            assert ".join(" not in txt, fname
            _run_node_check(p)

        res2 = apply_patch(root)
        assert res2["count"] == 0, res2
    print("V62M_TO_V62O_ENCYCLOPEDIA_COMPACT_WIRING_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire encyclopedia_compact.js into v6.2m-v6.2o modules")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo root")
    ap.add_argument("--selftest", action="store_true", help="Run CLI --apply + node --check selftest")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.apply:
        print(json.dumps(apply_patch(args.apply), indent=2))
        return 0
    ap.error("Specify --apply <tree> or --selftest")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
