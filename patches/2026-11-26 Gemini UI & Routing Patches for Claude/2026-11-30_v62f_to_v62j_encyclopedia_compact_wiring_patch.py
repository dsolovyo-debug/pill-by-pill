#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.2f-v6.2j modules:
- site/js/excipients_dmfs_nano.js (v6.2f, excipientsDmfsNanoPage)
- site/js/oncology_oce.js (v6.2g, oncologyOcePage)
- site/js/gcp_bimo_cdisc.js (v6.2h, gcpBimoCdiscPage)
- site/js/adcs_bispecifics_oligos.js (v6.2i, adcsBispecificsOligosPage)
- site/js/rmat_hctp_cgt_cmc.js (v6.2j, rmatHctpCgtCmcPage)

Uses renderPillarFilterBar(), renderCompactEntryCard(), and attachEncyclopediaControls()
with tagged `html`` templates (zero `.join()` on `html`` item arrays), live section +
keyword filtering that preserves search input focus via `mount(root)`, and
abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v62f_to_v62j_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v62f_to_v62j_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import tempfile

MODULE_SPECS = {
    "excipients_dmfs_nano.js": {
        "fn": "excipientsDmfsNanoPage",
        "json": "data/excipients_dmfs_nano.json",
        "svg": "excipientsDmfsNanoSvg()",
        "trail_label": "Excipients, DMFs, Nanomaterials & LAIs",
        "title": "Excipients, Drug Master Files, Nanomaterials & Long-Acting Depots",
        "lede_explore": "How inactive ingredients are cleared for safety, how suppliers file confidential Drug Master Files, and how liposomes and slow-release microspheres deliver medicine.",
        "lede_ref": "21 CFR 314.420 DMFs (Types II–V & GDUFA CA), Inactive Ingredient Database (MDE/UNII) & Novel Excipients, Liposomes/LNPs, and PLGA Microsphere IVIVC.",
        "placeholder": "Filter DMFs, IID excipients, liposomes/LNPs, or PLGA LAIs…",
        "verified_note": "against FDA Drug Master Files, Inactive Ingredient Database (IID), Novel Excipient Pilot, Liposome/Nanomaterials, and GDUFA Long-Acting Injectable documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on excipients, DMFs, nanomaterials, and LAIs.", href: env === "explore" ? "#/ref/excipients-dmfs-nano" : "#/explore/excipients-dmfs-nano" },',
            '      { title: "Complex Generics & Nitrosamines", text: "Q1/Q2 sameness, Q3 microstructure, and low-nitrite excipient controls.", href: "#/ref/complex-quality" },',
            '      { title: "ADME, PK & Drug Delivery", text: "Formulation bioavailability, BCS classes, and PK/PD modeling.", href: "#/ref/adme" },',
        ],
    },
    "oncology_oce.js": {
        "fn": "oncologyOcePage",
        "json": "data/oncology_oce.json",
        "svg": "oncologyOceSvg()",
        "trail_label": "Oncology OCE, Accelerated Approval & Master Protocols",
        "title": "Oncology OCE, Accelerated Approval, Master Protocols & Endpoints",
        "lede_explore": "How FDA optimizes cancer drug doses, fast-tracks promising tumor therapies worldwide, and runs basket trials targeting DNA mutations across cancer types.",
        "lede_ref": "FDA OCE (Project Optimus, Orbis, RTOR, Confirm, Renewal), FDORA Accelerated Approval confirmatory rules, Basket/Umbrella/Platform master protocols, and OS/PFS/ORR endpoints.",
        "placeholder": "Filter Optimus, Orbis, RTOR, or master protocols…",
        "verified_note": "against FDA Oncology Center of Excellence (Project Orbis, Optimus, RTOR, Confirm, Renewal), Master Protocols, Tissue-Agnostic, and Cancer Endpoints documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on oncology OCE initiatives, master protocols, and endpoints.", href: env === "explore" ? "#/ref/oncology-oce" : "#/explore/oncology-oce" },',
            '      { title: "Companion Diagnostics & Biomarkers", text: "Co-developed NGS/IHC assays enabling tissue-agnostic oncology approvals.", href: "#/ref/cdx" },',
            '      { title: "Clinical Trial Design & Endpoints", text: "Adaptive designs, estimands, and surrogate endpoint frameworks.", href: "#/ref/trials" },',
        ],
    },
    "gcp_bimo_cdisc.js": {
        "fn": "gcpBimoCdiscPage",
        "json": "data/gcp_bimo_cdisc.json",
        "svg": "gcpBimoCdiscSvg()",
        "trail_label": "GCP (E6(R3)), BIMO, Part 11 & CDISC",
        "title": "Good Clinical Practice (E6(R3)), BIMO, Part 11 & CDISC Standards",
        "lede_explore": "How clinical trials protect volunteers, how FDA inspects study sites, how digital consent works, and how patient data is formatted into CDISC tables.",
        "lede_ref": "ICH E6(R3) GCP & Risk-Based Monitoring, FDA BIMO Compliance Programs (7348.811), eConsent & 21 CFR Part 11 eSource, and CDISC SDTM/ADaM (§ 745A(a)).",
        "placeholder": "Filter ICH E6(R3), BIMO, Part 11, or CDISC SDTM/ADaM…",
        "verified_note": "against FDA ICH E6(R3) / Risk-Based Monitoring, Bioresearch Monitoring (BIMO), Electronic Informed Consent / 21 CFR Part 11, and CDISC Study Data Technical Conformance documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on GCP, BIMO, Part 11, and CDISC standards.", href: env === "explore" ? "#/ref/gcp-bimo-cdisc" : "#/explore/gcp-bimo-cdisc" },',
            '      { title: "Clinical Trial Design & Endpoints", text: "Randomization, blinding, estimands, and adaptive trial designs.", href: "#/ref/trials" },',
            '      { title: "Real-World Evidence & Digital Health", text: "DCTs, DHTs, OMOP common data models, and RWE submissions.", href: "#/ref/rwe" },',
        ],
    },
    "adcs_bispecifics_oligos.js": {
        "fn": "adcsBispecificsOligosPage",
        "json": "data/adcs_bispecifics_oligos.json",
        "svg": "adcsBispecificsOligosSvg()",
        "trail_label": "ADCs, Bispecifics, Peptides & Oligos",
        "title": "ADCs, Bispecific Antibodies, Synthetic Peptides & Oligonucleotides",
        "lede_explore": "How antibody-drug conjugates deliver chemo payloads, how bispecifics rally T-cells, and how synthetic peptides and gene-silencing RNA drugs are tested.",
        "lede_ref": "ADC multi-analyte PK/QTc/DDI, Bispecific MABEL & CDR sameness, Synthetic Peptide ANDA/IIRMI immunogenicity, and Oligonucleotide (siRNA/ASO/N-of-1) clinical pharmacology.",
        "placeholder": "Filter ADCs, bispecifics, peptides, or ASOs/siRNAs…",
        "verified_note": "against FDA ADC Clinical Pharmacology, Bispecific Antibody Development, Synthetic Peptide ANDA/Immunogenicity, and Oligonucleotide Therapeutics documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on ADCs, bispecifics, peptides, and oligonucleotides.", href: env === "explore" ? "#/ref/adcs-bispecifics-oligos" : "#/explore/adcs-bispecifics-oligos" },',
            '      { title: "Oncology OCE & Master Protocols", text: "Project Optimus, Orbis, RTOR, and Accelerated Approval in oncology.", href: "#/ref/oncology-oce" },',
            '      { title: "Biologics, Cell & Gene Therapy", text: "mAbs, biosimilars, AAV gene therapies, and CAR-T manufacturing.", href: "#/ref/atmp" },',
        ],
    },
    "rmat_hctp_cgt_cmc.js": {
        "fn": "rmatHctpCgtCmcPage",
        "json": "data/rmat_hctp_cgt_cmc.json",
        "svg": "rmatHctpCgtCmcSvg()",
        "trail_label": "RMAT, HCT/Ps, CGT Potency & Genome Editing",
        "title": "Regenerative Medicine (RMAT), HCT/Ps, CGT Potency & Genome Editing",
        "lede_explore": "How regenerative therapies earn fast-track RMAT status, when human tissues need full drug approval, and how CRISPR gene edits are monitored for 15 years.",
        "lede_ref": "21st Century Cures RMAT (§ 506(g)), 21 CFR 1271 HCT/P minimal manipulation & homologous use, CGT Potency Assurance, and CRISPR/LTFU safety.",
        "placeholder": "Filter RMAT, 21 CFR 1271, CGT potency, or CRISPR/LTFU…",
        "verified_note": "against FDA CBER Office of Therapeutic Products (RMAT, 21 CFR 1271 HCT/Ps, CGT Potency Assurance, Human Genome Editing, and LTFU) documentation.",
        "more": [
            '      { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on RMAT, HCT/Ps, CGT potency, and genome editing.", href: env === "explore" ? "#/ref/rmat-hctp-cgt-cmc" : "#/explore/rmat-hctp-cgt-cmc" },',
            '      { title: "Biologics, Cell & Gene Therapy", text: "CAR-T vein-to-vein logistics, AAV vectors, and mRNA platforms.", href: "#/ref/atmp" },',
            '      { title: "ADCs, Bispecifics & Oligos", text: "Targeted biologics, synthetic peptides, and N-of-1 ASO INDs.", href: "#/ref/adcs-bispecifics-oligos" },',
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

        print("V62F_TO_V62J_COMPACT_SELFTEST_OK")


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
