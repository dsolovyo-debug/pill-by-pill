#!/usr/bin/env python3
"""
Pill by Pill Patch: Wire encyclopedia_compact.js into all 6 v6.2s-v6.2x modules:
- site/js/discovery_sbdd_protacs.js (v6.2s)
- site/js/packaging_el_dscsa.js (v6.2t)
- site/js/user_fees_prv.js (v6.2u)
- site/js/pv_faers_sentinel.js (v6.2v)
- site/js/microbiology_sterility.js (v6.2w)
- site/js/dmepa_med_errors.js (v6.2x)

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

# Pattern A: v6.2s, v6.2t, v6.2u
PATTERN_A_SPECS = {
    "discovery_sbdd_protacs.js": {
        "fn": "discoverySbddProtacsPage",
        "slug": "discovery-sbdd-protacs",
        "json": "data/discovery_sbdd_protacs.json",
        "svg": "renderDiscoverySvg()",
        "eyebrow_explore": "Explore · Drug Discovery & Modalities",
        "eyebrow_ref": "Reference · Drug Discovery & Modalities",
        "h1": "Drug Discovery (qHTS / PubChem), SBDD (Cryo-EM / AlphaFold), PROTACs &amp; NAMs",
        "lede_explore": "How scientists screen millions of molecules, visualize 3D drug targets, and design next-generation protein degraders.",
        "lede_ref": "Primary-sourced reference covering NIH NCATS qHTS/PubChem, RCSB PDB Cryo-EM &amp; AlphaFold CSMs, PROTACs/molecular glues, and FDA QM CoE/NAMs.",
        "placeholder": "Filter discovery, SBDD, PROTACs, or NAMs topics…",
        "sections": [
            ("ncats_pubchem_hts", "NCATS / PubChem qHTS", "1. NIH NCATS, PubChem & Quantitative High-Throughput Screening"),
            ("sbdd_pdb_cryoem", "SBDD / Cryo-EM / AlphaFold", "2. Structure-Based Drug Design (SBDD), RCSB PDB, Cryo-EM & AlphaFold"),
            ("protacs_covalent_discovery", "PROTACs & Glues", "3. Targeted Protein Degradation: PROTACs & Molecular Glues"),
            ("fda_discovery_probes", "Biomarkers & NAMs", "4. Translational Biomarkers, Quantitative Medicine & Discovery NAMs"),
        ],
    },
    "packaging_el_dscsa.js": {
        "fn": "packagingElDscsaPage",
        "slug": "packaging-el-dscsa",
        "json": "data/packaging_el_dscsa.json",
        "svg": "renderPackagingSvg()",
        "eyebrow_explore": "Explore · Packaging & Supply Chain",
        "eyebrow_ref": "Reference · Packaging, E&amp;L &amp; DSCSA",
        "h1": "Packaging (CCS), Extractables &amp; Leachables (ICH Q3E), Barcodes &amp; DSCSA EDDS",
        "lede_explore": "How medicines are sealed in safe vials and bottles, tested for chemical leaching, labeled with tamper-evident seals, and tracked to your pharmacy.",
        "lede_ref": "Primary-sourced reference covering Container Closure Systems (21 CFR 211.94 / 2026 Draft), ICH Q3E E&amp;L, Tamper-Evident/Barcode rules, and DSCSA EDDS.",
        "placeholder": "Filter CCS, ICH Q3E, barcodes, or DSCSA topics…",
        "sections": [
            ("ccs_packaging_211", "CCS & Packaging", "1. Container Closure Systems (CCS), Component Changes & Storage"),
            ("extractables_leachables_q3e", "ICH Q3E E&L", "2. Extractables & Leachables (ICH Q3E) & Toxicological Thresholds"),
            ("tep_barcodes_otc", "TEP & Barcodes", "3. Tamper-Evident Packaging (21 CFR 211.132), Barcodes & OTC Labeling"),
            ("dscsa_edds_epcis", "DSCSA EDDS", "4. DSCSA Enhanced Drug Distribution Security (EDDS), EPCIS & Exemptions"),
        ],
    },
    "user_fees_prv.js": {
        "fn": "userFeesPrvPage",
        "slug": "user-fees-prv",
        "json": "data/user_fees_prv.json",
        "svg": "renderUserFeesSvg()",
        "eyebrow_explore": "Explore · Regulatory Economics & Incentives",
        "eyebrow_ref": "Reference · FDA User Fees, PRVs &amp; Expedited Programs",
        "h1": "FDA User Fees (PDUFA / BsUFA / GDUFA / OMUFA), PRVs &amp; Expedited Programs",
        "lede_explore": "How drugmakers fund FDA review teams, earn transferable Priority Review Vouchers for rare-disease breakthroughs, and use expedited programs for serious conditions.",
        "lede_ref": "Primary-sourced reference covering PDUFA VII/VIII, BsUFA III, GDUFA III, OMUFA FY 2026–2030, Rare Pediatric/Tropical/MCM PRVs, and FDA Expedited Programs.",
        "placeholder": "Filter user fees, PRVs, or expedited pathways…",
        "sections": [
            ("pdufa_bsufa_fees", "PDUFA & BsUFA", "1. Prescription & Biosimilar User Fees (PDUFA VII/VIII & BsUFA III)"),
            ("gdufa_omufa_fees", "GDUFA & OMUFA", "2. Generic & OTC Monograph User Fees (GDUFA III & OMUFA)"),
            ("priority_review_vouchers", "Priority Review Vouchers", "3. Priority Review Vouchers (Rare Pediatric, Tropical & MCM)"),
            ("expedited_programs_review", "Expedited Programs", "4. Expedited Programs & Review Clocks (FT, BTD, AA, PR & RDEP)"),
        ],
    },
}

# Pattern B: v6.2v, v6.2w, v6.2x (data.sections + data.entries)
PATTERN_B_SPECS = {
    "pv_faers_sentinel.js": {
        "fn": "pvFaersSentinelPage",
        "slug": "pv-faers-sentinel",
        "json": "data/pv_faers_sentinel.json",
        "eyebrow_explore": "Explore · Post-Market Drug Safety",
        "eyebrow_ref": "Reference · Pharmacovigilance &amp; Active Surveillance",
        "h1": "Pharmacovigilance, FAERS/AEMS, Sentinel &amp; ICH E2",
        "lede_explore": "How FDA monitors medicines after approval using MedWatch reports, electronic health records, and global safety networks.",
        "lede_ref": "Primary-sourced reference covering FAERS/AEMS electronic ICSRs, Sentinel &amp; CBER BEST active surveillance, ICH E2A–E2F, and disproportionality signal management.",
        "placeholder": "Filter FAERS, Sentinel, ICH E2, or signal topics…",
    },
    "microbiology_sterility.js": {
        "fn": "microbiologySterilityPage",
        "slug": "microbiology-sterility",
        "json": "data/microbiology_sterility.json",
        "eyebrow_explore": "Explore · Sterile Quality & Microbiology",
        "eyebrow_ref": "Reference · Pharmaceutical Microbiology &amp; Sterility",
        "h1": "Pharmaceutical Microbiology, Sterility Assurance, Endotoxins &amp; CCIT",
        "lede_explore": "How sterile injectables are kept free of microbes and bacterial toxins, and how container seals are tested over shelf life.",
        "lede_ref": "Primary-sourced reference covering aseptic processing (21 CFR 211.113), USP &lt;85&gt;/&lt;86&gt; endotoxin testing, USP &lt;1207&gt; deterministic CCIT, and non-sterile Burkholderia cepacia controls.",
        "placeholder": "Filter aseptic, endotoxin, CCIT, or microbiology topics…",
    },
    "dmepa_med_errors.js": {
        "fn": "dmepaMedErrorsPage",
        "slug": "dmepa-med-errors",
        "json": "data/dmepa_med_errors.json",
        "eyebrow_explore": "Explore · Medication Safety & Labeling",
        "eyebrow_ref": "Reference · DMEPA &amp; Medication Error Prevention",
        "h1": "Medication Errors (DMEPA), POCA, Tall Man Lettering &amp; Container Labels",
        "lede_explore": "How FDA screens drug names, carton designs, and Tall Man Lettering to prevent look-alike/sound-alike mix-ups and dosing errors.",
        "lede_ref": "Primary-sourced reference covering FDA DMEPA proprietary name review (POCA/FMEA), Tall Man Lettering, container/carton labeling design, and human factors.",
        "placeholder": "Filter DMEPA, POCA, Tall Man, or labeling topics…",
    },
}


def _render_pattern_a(spec: dict) -> str:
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
      <p style="font-size:.85rem;color:var(--muted,#555)">Verified ${{data.checked || "2026-11-26"}} · <a href="#/${{exploreMode ? "ref" : "explore"}}/{spec["slug"]}">Switch to ${{exploreMode ? "Reference" : "Explore"}} view</a></p>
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


def _render_pattern_b(spec: dict, svg_expr: str) -> str:
    return f'''export async function {spec["fn"]}(view, mode = "ref") {{
  const isExplore = mode === "explore";
  const data = await getJSON({json.dumps(spec["json"])});
  const sections = Array.isArray(data.sections) ? data.sections : [];
  const entries = Array.isArray(data.entries) ? data.entries : [];
  const secMap = Object.fromEntries(sections.map((s) => [s.id, s]));

  const pillars = sections.map((s) => ({{
    id: s.id,
    label: s.title,
    count: entries.filter((e) => e.section === s.id).length,
  }}));
  const totalCount = entries.length;

  let active = "all";
  let query = "";

  const matchesQuery = (e, q) => {{
    if (!q) return true;
    const hay = `${{e.title || ""}} ${{e.badge || ""}} ${{e.summary || ""}} ${{e.details || ""}}`.toLowerCase();
    return hay.includes(q);
  }};

  view.innerHTML = String(html`
    <section class="page-head">
      <p class="eyebrow">${{isExplore ? {json.dumps(spec["eyebrow_explore"])} : {json.dumps(spec["eyebrow_ref"])}}}</p>
      <h1>{spec["h1"]}</h1>
      <p class="lede">${{isExplore ? {json.dumps(spec["lede_explore"])} : {json.dumps(spec["lede_ref"])}}}</p>
      <p style="font-size:.85rem;color:var(--muted,#555)">Verified ${{data.checked || "2026-11-26"}} · <a href="#/${{isExplore ? "ref" : "explore"}}/{spec["slug"]}">Switch to ${{isExplore ? "Reference" : "Explore"}} view</a></p>
    </section>
    ${{raw({svg_expr})}}
    <div data-enc-bar>${{renderPillarFilterBar(pillars, active, {{ totalCount, placeholder: {json.dumps(spec["placeholder"])} }})}}</div>
    <div data-enc-sections></div>
  `);

  const secHost = view.querySelector("[data-enc-sections]");
  const drawSections = () => {{
    const q = query.trim().toLowerCase();
    const filtered = entries
      .filter((e) => active === "all" || e.section === active)
      .filter((e) => matchesQuery(e, q));

    view.querySelectorAll("[data-enc-pillar]").forEach((btn) => {{
      btn.setAttribute("aria-pressed", btn.dataset.encPillar === active ? "true" : "false");
    }});
    const sel = view.querySelector("[data-enc-pillar-select]");
    if (sel && sel.value !== active) sel.value = active;

    if (!filtered.length) {{
      secHost.innerHTML = String(html`<p class="muted" style="margin:1rem 0">No matching topics found.</p>`);
      return;
    }}
    secHost.innerHTML = String(html`
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${{filtered.map((e) => {{
          const sec = secMap[e.section];
          const sum = String(e.summary || "");
          const firstSentence = sum.split(/(?<=\\.)\\s+/)[0] || sum;
          const teaser = firstSentence.length > 120 ? `${{firstSentence.slice(0, 117)}}…` : firstSentence;
          const bodyHtml = html`
            <p style="margin:0 0 .5rem;font-size:.92rem;line-height:1.5">${{sum}}</p>
            ${{!isExplore && e.details ? html`<p style="margin:0 0 .6rem;color:var(--muted,#555);font-size:.9rem;line-height:1.45">${{e.details}}</p>` : ""}}
            ${{e.source_url ? html`<p style="margin:0;font-size:.84rem">${{ext(e.source_url, e.source_label || "Official source")}}</p>` : ""}}
          `;
          return renderCompactEntryCard({{
            title: e.title,
            tag: e.badge || (sec ? sec.title : ""),
            teaser,
            bodyHtml,
            open: false,
          }});
        }})}}
      </div>
    `);
  }};

  drawSections();
  return attachEncyclopediaControls(view, {{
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

    if fname in PATTERN_A_SPECS:
        idx = updated.find("function renderSection(")
        if idx == -1:
            raise RuntimeError(f"Could not find renderSection() in {path}")
        updated = updated[:idx] + _render_pattern_a(PATTERN_A_SPECS[fname])
    else:
        spec = PATTERN_B_SPECS[fname]
        # Extract inline SVG or svg helper call if present
        svg_m = re.search(r"(<svg[\s\S]*?</svg>)", updated)
        svg_expr = json.dumps(svg_m.group(1)) if svg_m else '""'
        idx = updated.find(f"export async function {spec['fn']}(")
        if idx == -1:
            raise RuntimeError(f"Could not find {spec['fn']}() in {path}")
        updated = updated[:idx] + _render_pattern_b(spec, svg_expr)

    if updated == orig:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []
    js_dir = root / "site" / "js"
    for fname in (*PATTERN_A_SPECS.keys(), *PATTERN_B_SPECS.keys()):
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

        for fname, spec in PATTERN_A_SPECS.items():
            svg_fn = spec["svg"].rstrip("()")
            (js_dir / fname).write_text(
                f'import {{ getJSON }} from "./data.js";\n'
                f'import {{ esc }} from "./dom.js";\n'
                f'function {svg_fn}() {{ return `<svg></svg>`; }}\n'
                f'function renderSection(items, exploreMode) {{ return items.map(x => esc(x.name)).join(""); }}\n'
                f'export async function {spec["fn"]}(container, mode = "ref") {{ container.innerHTML = ""; }}\n',
                encoding="utf-8",
            )
        for fname, spec in PATTERN_B_SPECS.items():
            (js_dir / fname).write_text(
                f'import {{ getJSON }} from "./data.js";\n'
                f'import {{ esc }} from "./ui.js";\n'
                f'export async function {spec["fn"]}(view, mode = "ref") {{\n'
                f'  const svg = `<svg viewBox="0 0 10 10"></svg>`;\n'
                f'  view.innerHTML = svg;\n'
                f'}}\n',
                encoding="utf-8",
            )

        assert main(["--apply", str(root)]) == 0
        for fname in (*PATTERN_A_SPECS.keys(), *PATTERN_B_SPECS.keys()):
            p = js_dir / fname
            txt = p.read_text(encoding="utf-8")
            assert "renderCompactEntryCard" in txt, fname
            assert "renderPillarFilterBar" in txt, fname
            assert "attachEncyclopediaControls" in txt, fname
            assert ".join(" not in txt, fname
            _run_node_check(p)

        # Second run must be idempotent
        res2 = apply_patch(root)
        assert res2["count"] == 0, res2
    print("V62S_TO_V62X_ENCYCLOPEDIA_COMPACT_WIRING_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire encyclopedia_compact.js into v6.2s-v6.2x modules")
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
