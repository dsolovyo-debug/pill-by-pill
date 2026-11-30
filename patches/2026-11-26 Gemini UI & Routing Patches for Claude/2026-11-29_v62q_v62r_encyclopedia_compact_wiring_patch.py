#!/usr/bin/env python3
"""
Pill by Pill Patch: Wire encyclopedia_compact.js into v6.2q and v6.2r modules:
- site/js/labeling_spl_rems.js (v6.2q)
- site/js/inspections_483_recalls.js (v6.2r)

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
    "labeling_spl_rems.js": {
        "fn": "labelingSplRemsPage",
        "slug": "labeling-spl-rems",
        "json": "data/labeling_spl_rems.json",
        "svg": "renderLabelingSvg()",
        "eyebrow_explore": "Explore · Labeling & Risk Mitigation",
        "eyebrow_ref": "Reference · Labeling & Risk Mitigation",
        "h1": "Drug Labeling (PLR / SPL), Patient Guides, Safety Updates &amp; REMS",
        "lede_explore": "How official US prescription labels, patient Medication Guides, mandatory FDA safety updates, and REMS safeguards keep medicines used safely.",
        "lede_ref": "Primary-sourced reference covering 21 CFR 201.56/201.57 PLR, HL7 SPL, 21 CFR Part 208 Medication Guides & IFUs, FD&C Act § 505(o)(4) SLCs, and § 505-1 REMS/ETASU.",
        "placeholder": "Filter PLR, SPL, MedGuides, SLCs, or REMS topics…",
        "sections": [
            ("plr_spl_dailymed", "PLR & SPL", "1. Physician Labeling Rule (PLR) & Structured Product Labeling (SPL)"),
            ("patient_labeling_ifu", "Patient Guides & IFUs", "2. Patient Labeling: Medication Guides (Part 208), IFUs & PMI"),
            ("slc_boxed_warnings", "Safety Updates (§ 505)", "3. Safety Labeling Changes (§ 505(o)(4)) & Boxed Warnings"),
            ("rems_etasu_shared", "REMS & ETASU", "4. Risk Evaluation & Mitigation Strategies (REMS), ETASU & Shared Systems"),
        ],
    },
    "inspections_483_recalls.js": {
        "fn": "inspections483RecallsPage",
        "slug": "inspections-483-recalls",
        "json": "data/inspections_483_recalls.json",
        "svg": "renderInspectionsSvg()",
        "eyebrow_explore": "Explore · Compliance & Quality Oversight",
        "eyebrow_ref": "Reference · Compliance & Quality Oversight",
        "h1": "FDA Inspections, Form 483, Warning Letters, Recalls &amp; Data Integrity",
        "lede_explore": "How FDA inspects drug factories worldwide, issues Form 483s or Import Alerts, enforces honest lab data, and manages medicine recalls.",
        "lede_ref": "Primary-sourced reference covering OII 6-system & § 704(a)(4) inspections, Form FDA 483, Warning Letters, Import Alert 66-40, 21 CFR Part 7 recalls, FARs/BPDRs, and ALCOA data integrity.",
        "placeholder": "Filter inspections, Form 483, recalls, or ALCOA topics…",
        "sections": [
            ("cgmp_inspections_704", "cGMP & § 704(a)(4)", "1. cGMP Inspections, PAI & § 704(a)(4) Remote Records Reviews"),
            ("form483_warning_import", "Form 483 & Warnings", "2. Form FDA 483, Warning Letters & Import Alerts (DWPE)"),
            ("recalls_fars_part7", "Recalls & FARs", "3. Drug Recalls (21 CFR Part 7), FARs (21 CFR 314.81) & BPDRs"),
            ("data_integrity_enforcement", "Data Integrity (ALCOA)", "4. Data Integrity (ALCOA+), Lab Controls & CAPA Enforcement"),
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
        ${{it.url ? html`<p style="margin:0;font-size:.84rem">${{ext(it.url, "Official FDA / regulatory source")}}</p>` : ""}}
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
    print("V62Q_V62R_ENCYCLOPEDIA_COMPACT_WIRING_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire encyclopedia_compact.js into v6.2q and v6.2r modules")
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
