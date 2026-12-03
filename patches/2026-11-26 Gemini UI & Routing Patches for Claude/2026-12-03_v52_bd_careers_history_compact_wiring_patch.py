#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into the 3 remaining V52 encyclopedia pages:
  - site/js/bd_deals.js (`bdDealsPage` — 24 entries across 4 pillars)
  - site/js/careers.js (`careersPage` — 24 roles across 4 tracks)
  - site/js/history_laws.js (`historyLawsPage` — 24 milestones across 4 eras)

Completes 48/48 (100%) compact collapsible card + section dropdown/pills + focus-preserving
live search coverage across every encyclopedia module in the site.

Usage:
  python3 2026-12-03_v52_bd_careers_history_compact_wiring_patch.py --selftest
  python3 2026-12-03_v52_bd_careers_history_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

COMPACT_IMPORT = 'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls, makeTeaser } from "./encyclopedia_compact.js";\n'

MODULE_SPECS = {
    "bd_deals.js": {
        "fn": "bdDealsPage",
        "default_mode": "ref",
        "json": "data/bd_deals.json",
        "svg": "renderBdLifecycleSvg()",
        "title": "Pharma Business Development, Licensing, M&A & Biotech Valuation",
        "lede_explore": "How small biotech startups partner with big pharmaceutical companies—explaining upfront payments, clinical milestones, royalties, acquisitions, and how drug pipelines are valued.",
        "lede_ref": "Primary-sourced educational reference covering licensing/deal structures, M&A & FTC antitrust frameworks, risk-adjusted rNPV valuation mechanics, and capital-market & SEC disclosure standards.",
        "placeholder": "Filter licensing, M&A, CVRs, rNPV, or SEC disclosures…",
        "sections": [
            ("deals", "Licensing & Deals", "1. Deal Structures & Licensing Mechanics", "deal_structures", "Deal"),
            ("ma", "M&A & Antitrust", "2. M&A, CVRs & FTC Antitrust Frameworks", "ma_antitrust", "M&A"),
            ("valuation", "rNPV Valuation", "3. Risk-Adjusted Valuation (rNPV & PTRS)", "valuation_mechanics", "Valuation"),
            ("capital", "Capital & SEC", "4. Biotech Capital Markets & SEC Disclosures", "capital_governance", "Capital"),
        ],
    },
    "careers.js": {
        "fn": "careersPage",
        "default_mode": "explore",
        "json": "data/careers.json",
        "svg": "renderCareersSvg()",
        "title": "Pharmaceutical Careers, Roles & Training Pathways",
        "lede_explore": "Explore 24 real-world careers across all 8 drug lifecycle stages—from cleanroom technicians and chemists to statisticians, patent attorneys, and pharmacists.",
        "lede_ref": "Lifecycle-mapped directory of 24 pharmaceutical, biotech, engineering, regulatory, and healthcare roles with typical credentials and official BLS/FDA/USPTO occupational links.",
        "placeholder": "Filter roles, degrees, stages (e.g. Chemist, CRA, QA, PharmD)…",
        "sections": [
            ("rd", "Discovery & R&D", "1. Discovery, Formulation & Analytical R&D Roles", "rd_roles", "R&D"),
            ("clinical", "Clinical & Reg", "2. Clinical Trials, Biostatistics & Regulatory Roles", "clinical_reg_roles", "Clinical / Reg"),
            ("mfg", "Mfg, Eng & QA", "3. Manufacturing, Engineering & Quality Assurance Roles", "mfg_quality_roles", "Mfg / QA"),
            ("commercial", "Safety, IP & Care", "4. Pharmacovigilance, Access, IP & Pharmacy Roles", "commercial_safety_roles", "Access / Care"),
        ],
    },
    "history_laws.js": {
        "fn": "historyLawsPage",
        "default_mode": "explore",
        "json": "data/history_laws.json",
        "svg": "renderHistoryTimelineSvg()",
        "title": "History of Medicines, Safety Laws & Scientific Revolutions",
        "lede_explore": "How humanity went from willow bark and foxglove tea to antibiotics, monoclonal antibodies, and CRISPR—and how real-world tragedies forged modern FDA safety laws.",
        "lede_ref": "Primary-sourced historical reference covering ancient materia medica, landmark U.S. drug-safety statutes (1906–2022), scientific modality revolutions, and global public health milestones.",
        "placeholder": "Filter ancient herbs, 1938/1962 laws, penicillin, mRNA, or WHO milestones…",
        "sections": [
            ("ancient", "Ancient Materia", "1. Ancient & Pre-Modern Materia Medica", "ancient_materia", "Ancient"),
            ("laws", "Safety Laws", "2. Landmark Drug-Safety Statutes (1906–2022)", "safety_laws", "Safety Law"),
            ("revolutions", "Revolutions", "3. Scientific & Modality Revolutions", "scientific_revolutions", "Revolution"),
            ("public", "Public Health", "4. Global Public Health Milestones", "public_health", "Public Health"),
        ],
    },
}


def _build_fn_body(spec: dict) -> str:
    sec_entries = []
    for key, label, title, field, default_tag in spec["sections"]:
        sec_entries.append(
            f'''    {{
      key: {json.dumps(key)},
      label: {json.dumps(label)},
      title: `${{{json.dumps(title)}}} (${{(doc.{field} || []).length}})`,
      items: (doc.{field} || []).map((x) => ({{
        id: x.id || "",
        name: x.name || "",
        tag: x.stage || x.era || x.year || x.category || {json.dumps(default_tag)},
        extra: x.degrees ? `Training: ${{x.degrees}}` : "",
        plain: x.plain || "",
        technical: x.technical || "",
        url: x.url || "",
        search: `${{x.name || ""}} ${{x.stage || ""}} ${{x.era || ""}} ${{x.degrees || ""}} ${{x.plain || ""}} ${{x.technical || ""}}`,
      }})),
    }}'''
        )
    sec_block = ",\n".join(sec_entries)
    return f'''export async function {spec["fn"]}(query, mode = {json.dumps(spec["default_mode"])}) {{
  const doc = await getJSON({json.dumps(spec["json"])});
  const exploreMode = mode === "explore";
  const sections = [
{sec_block}
  ];

  const pillars = sections.map((s) => ({{ id: s.key, label: s.label, count: s.items.length }}));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);
  let activeSec = (query && query.get("section")) || "all";
  if (activeSec !== "all" && !sections.some((s) => s.key === activeSec)) activeSec = "all";
  let searchQuery = (query && query.get("q")) || "";

  const renderSections = () => {{
    const q = searchQuery.trim().toLowerCase();
    const visible = sections
      .filter((s) => activeSec === "all" || activeSec === s.key)
      .map((s) => ({{
        ...s,
        items: q ? s.items.filter((it) => it.search.toLowerCase().includes(q)) : s.items,
      }}))
      .filter((s) => s.items.length > 0);
    if (!visible.length) {{
      return html`<p class="muted" style="padding:1rem 0">No matching entries found. Clear the filter or choose "All sections".</p>`;
    }}
    return visible.map((s) => html`
      <h2 id="${{s.key}}">${{s.title}}</h2>
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${{s.items.map((it) => {{
          const teaser = makeTeaser(exploreMode ? it.plain : (it.technical || it.plain));
          const bodyHtml = html`
            ${{it.extra ? html`<p class="muted small" style="margin:0 0 .45rem"><b>${{it.extra}}</b></p>` : ""}}
            <p style="margin:0 0 .5rem;font-size:.92rem;line-height:1.5">${{it.plain}}</p>
            ${{!exploreMode && it.technical ? html`<p class="muted" style="margin:0 0 .55rem;font-size:.86rem;line-height:1.45">${{it.technical}}</p>` : ""}}
            ${{it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{it.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `;
          return renderCompactEntryCard({{
            id: it.id,
            title: it.name,
            tag: it.tag,
            teaser,
            bodyHtml,
            open: false,
          }});
        }})}}
      </div>
    `);
  }};

  return {{
    title: {json.dumps(spec["title"])},
    body: html`
      <h1>{spec["title"].replace("&", "&amp;")}</h1>
      <p class="lead">${{exploreMode ? {json.dumps(spec["lede_explore"])} : {json.dumps(spec["lede_ref"])}}}</p>
      ${{{spec["svg"]}}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: {json.dumps(spec["placeholder"])} }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      ${{doc.scope_note ? html`<p class="muted small">${{doc.scope_note}} (Checked ${{doc.checked}}.)</p>` : ""}}
    `,
    mount(root) {{
      const secHost = root.querySelector("[data-enc-sections]");
      const inp = root.querySelector("[data-enc-search]");
      if (inp && searchQuery) inp.value = searchQuery;
      const redraw = () => {{
        root.querySelectorAll("[data-enc-pillar]").forEach((btn) => {{
          btn.setAttribute("aria-pressed", btn.dataset.encPillar === activeSec ? "true" : "false");
        }});
        const sel = root.querySelector("[data-enc-pillar-select]");
        if (sel && sel.value !== activeSec) sel.value = activeSec;
        if (secHost) secHost.innerHTML = String(renderSections());
      }};
      return attachEncyclopediaControls(root, {{
        onPillar(id) {{ activeSec = id || "all"; redraw(); }},
        onSearch(val) {{ searchQuery = val || ""; redraw(); }},
      }});
    }},
  }};
}}
'''


def _patch_module(path: pathlib.Path, spec: dict) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "encyclopedia_compact.js" in src and "attachEncyclopediaControls" in src:
        return "unchanged"
    m = re.search(rf'(?m)^export async function {re.escape(spec["fn"])}\b', src)
    if not m:
        return "no_match"
    prefix = src[:m.start()]
    if "encyclopedia_compact.js" not in prefix:
        prefix = COMPACT_IMPORT + prefix
    updated = prefix.rstrip() + "\n\n" + _build_fn_body(spec)
    if updated != src:
        path.write_text(updated, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for fname, spec in MODULE_SPECS.items():
        res[f"site/js/{fname}"] = _patch_module(root / "site" / "js" / fname, spec)
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        for fname, spec in MODULE_SPECS.items():
            (root / "site/js" / fname).write_text(
                f'import {{ html }} from "./ui.js";\nimport {{ getJSON }} from "./data.js";\nfunction {spec["svg"].split("(")[0]}() {{ return ""; }}\nexport async function {spec["fn"]}(query, mode) {{ return {{}}; }}\n',
                encoding="utf-8",
            )
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for fname in MODULE_SPECS:
                subprocess.run(["node", "--check", str(root / "site/js" / fname)], check=True)
        print("V52_BD_CAREERS_HISTORY_COMPACT_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire encyclopedia_compact.js into bd_deals, careers, history_laws")
    ap.add_argument("--apply", type=pathlib.Path)
    ap.add_argument("--selftest", action="store_true")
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
