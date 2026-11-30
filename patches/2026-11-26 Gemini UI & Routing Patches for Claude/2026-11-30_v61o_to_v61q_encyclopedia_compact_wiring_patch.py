#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1o, v6.1p, and v6.1q modules:
- site/js/cdx.js (v6.1o, cdxPage)
- site/js/rwe.js (v6.1p, rwePage)
- site/js/supply_chain.js (v6.1q, supplyChainPage)

Preserves each page's return contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61o_to_v61q_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61o_to_v61q_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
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

CDX_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function cdxPage(query, mode = "ref") {{
  const doc = await getJSON("data/cdx.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "biomarkers",
      label: "Biomarker Taxonomy",
      title: `1. Biomarker Taxonomy & FDA-NIH BEST Framework (${{(doc.biomarker_taxonomy || []).length}})`,
      items: (doc.biomarker_taxonomy || []).map((b) => ({{
        name: b.name,
        tag: b.category || "Biomarker",
        text: exploreMode ? b.plain : `${{b.plain || ""}} ${{b.technical || ""}}`,
        extra: b.examples ? `Examples: ${{b.examples}}` : "",
        url: b.url || "",
        search: `${{b.name}} ${{b.category}} ${{b.plain}} ${{b.technical}} ${{b.examples}}`,
      }})),
    }},
    {{
      key: "assays",
      label: "Assay Platforms",
      title: `2. Diagnostic Technologies & Assay Platforms (${{(doc.assay_platforms || []).length}})`,
      items: (doc.assay_platforms || []).map((a) => ({{
        name: a.name,
        tag: a.platform || a.category || "Assay",
        text: exploreMode ? a.plain : `${{a.plain || ""}} ${{a.technical || ""}}`,
        extra: a.examples ? `Examples: ${{a.examples}}` : "",
        url: a.url || "",
        search: `${{a.name}} ${{a.platform}} ${{a.category}} ${{a.plain}} ${{a.technical}} ${{a.examples}}`,
      }})),
    }},
    {{
      key: "codev",
      label: "Regulatory Co-Dev",
      title: `3. Regulatory Co-Development: FDA CDx, PMA, 510(k) & LDTs (${{(doc.regulatory_codev || []).length}})`,
      items: (doc.regulatory_codev || []).map((r) => ({{
        name: r.name,
        tag: r.agency || r.category || "Regulatory",
        text: exploreMode ? r.plain : `${{r.plain || ""}} ${{r.technical || ""}}`,
        extra: r.pathway ? `Pathway: ${{r.pathway}}` : "",
        url: r.url || "",
        search: `${{r.name}} ${{r.agency}} ${{r.category}} ${{r.plain}} ${{r.technical}} ${{r.pathway}}`,
      }})),
    }},
    {{
      key: "pgx",
      label: "PGx & Access",
      title: `4. Pharmacogenomics (PGx), Clinical Implementation & Access (${{(doc.pgx_implementation || []).length}})`,
      items: (doc.pgx_implementation || []).map((p) => ({{
        name: p.name,
        tag: p.category || "PGx",
        text: exploreMode ? p.plain : `${{p.plain || ""}} ${{p.technical || ""}}`,
        extra: p.examples ? `Examples: ${{p.examples}}` : "",
        url: p.url || "",
        search: `${{p.name}} ${{p.category}} ${{p.plain}} ${{p.technical}} ${{p.examples}}`,
      }})),
    }},
  ];

  const pillars = sections.map((s) => ({{ id: s.key, label: s.label, count: s.items.length }}));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);
  let activeSec = (query && query.get("section")) || "all";
  if (activeSec !== "all" && !sections.some((s) => s.key === activeSec)) {{
    activeSec = "all";
  }}
  let searchQuery = "";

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
      return html`<p class="muted" style="padding:1rem 0">No matching biomarker or CDx topics found. Clear the filter or choose "All sections".</p>`;
    }}
    return visible.map((s) => html`
      <h2 id="${{s.key}}">${{s.title}}</h2>
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${{s.items.map((it) => renderCompactEntryCard({{
          title: it.name,
          tag: it.tag,
          teaser: firstSentenceTeaser(it.text),
          open: false,
          bodyHtml: html`
            <p style="margin:0 0 .5rem;font-size:.92rem;line-height:1.5">${{it.text}}</p>
            ${{it.extra ? html`<p class="muted small" style="margin:0 0 .5rem">${{it.extra}}</p>` : ""}}
            ${{it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{it.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `,
        }}))}}
      </div>
    `);
  }};

  return {{
    title: "Companion Diagnostics (CDx), Biomarkers & Precision Medicine",
    body: html`
      <h1>Companion Diagnostics (CDx), Biomarkers &amp; Precision Medicine</h1>
      <p class="lead">${{exploreMode
        ? "How doctors use blood tests, tumor DNA sequencing, and genetic biomarkers to match the right medicine to the right patient—from companion diagnostics to pharmacogenomics."
        : "Primary-sourced reference covering the FDA-NIH BEST biomarker taxonomy, 6 diagnostic assay platforms, FDA/EU CDx co-development & LDT/CLIA regulation, and clinical pharmacogenomics implementation (checked " + doc.checked + ")."}}</p>
      ${{renderCdxCodevSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter BEST biomarkers, NGS/ctDNA assays, CDx, or PGx…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/trials">Clinical Trials &amp; Endpoints</a> · <a href="#/ref/adme">ADME/PK &amp; Pharmacogenomics</a> · <a href="#/ref/safety">Drug Safety &amp; HLA Biomarkers</a> · <a href="#/ref/pathways">Approval Pathways</a>.</p>
    `,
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

PAGE_MODULE_SPECS = {
    "rwe.js": {
        "fn": "rwePage",
        "json": "data/rwe.json",
        "svg": "rwePipelineSvg()",
        "trail_label": "Real-World Evidence & RWD",
        "title": "Real-World Evidence (RWE) & Post-Market Healthcare Data",
        "lede_explore": "How FDA and EMA turn electronic health records, insurance claims, and patient registries into real-world proof of drug safety and effectiveness.",
        "lede_ref": "21st Century Cures / PDUFA VII RWE framework, EHR/claims data standards, causal inference & target trial emulation, and FDA Sentinel / EMA DARWIN EU.",
        "placeholder": "Filter RWD sources, FDA/EMA RWE frameworks, or study designs…",
        "verified_note": "against FDA 21st Century Cures / PDUFA VII RWE guidance and EMA DARWIN EU documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on RWE and healthcare data.", href: env === "explore" ? "#/ref/rwe" : "#/explore/rwe" },',
            '        { title: "Pharmacovigilance & Drug Safety", text: "FDA FAERS, Sentinel active surveillance, and EudraVigilance.", href: "#/ref/safety" },',
            '        { title: "Global Regulatory & HTA", text: "How regulators and payers evaluate post-launch evidence.", href: "#/ref/global-reg" },',
        ],
    },
    "supply_chain.js": {
        "fn": "supplyChainPage",
        "json": "data/supply_chain.json",
        "svg": "supplyChainSvg()",
        "trail_label": "Supply Chain, DSCSA & Cold Chain",
        "title": "Pharmaceutical Supply Chain, DSCSA, Cold Chain & Quality Agreements",
        "lede_explore": "How every medicine bottle is serialized and tracked from factory to pharmacy, kept cold in transit, and protected against shortages.",
        "lede_ref": "DSCSA 2D DataMatrix serialization & EPCIS traceability, GDP cold chain & excursions, FDA Contract Mfg Quality Agreements, and § 506C shortage resilience.",
        "placeholder": "Filter DSCSA serialization, cold chain, quality agreements, or shortages…",
        "verified_note": "against FDA DSCSA, Contract Manufacturing Quality Agreements, § 506C/CARES Act, and WHO GDP documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on supply chain and serialization.", href: env === "explore" ? "#/ref/supply-chain" : "#/explore/supply-chain" },',
            '        { title: "Sterile Manufacturing & Bioprocessing", text: "Cleanrooms, Annex 1 CCS, aseptic fill-finish, and validation.", href: "#/ref/sterile-mfg" },',
            '        { title: "Manufacturers, CDMOs & Site Audits", text: "Inspect real facility FDA Form 483 and recall histories.", href: "#/ref/vendors" },',
        ],
    },
}


def _render_page_module_tail(spec: dict) -> str:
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


def _patch_cdx(path: pathlib.Path) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "renderPillarFilterBar" in src and "attachEncyclopediaControls" in src and "firstSentenceTeaser" in src:
        return "unchanged"

    import_line = 'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";\n'
    if import_line not in src:
        anchor = 'import { getJSON } from "./data.js";\n'
        if anchor in src:
            src = src.replace(anchor, anchor + import_line, 1)
        else:
            src = import_line + src

    fn_re = re.compile(r"export async function cdxPage\s*\(.*\Z", re.DOTALL)
    if not fn_re.search(src):
        return "no_match"
    updated = fn_re.sub(lambda _m: CDX_TAIL_JS, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def _patch_page_module(path: pathlib.Path, spec: dict) -> str:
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
    replacement = _render_page_module_tail(spec)
    updated = fn_re.sub(lambda _m: replacement, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    js_dir = repo_root / "site" / "js"
    results = {"site/js/cdx.js": _patch_cdx(js_dir / "cdx.js")}
    for fname, spec in PAGE_MODULE_SPECS.items():
        results[f"site/js/{fname}"] = _patch_page_module(js_dir / fname, spec)
    return results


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
            '  if (p.includes("cdx")) return { checked: "2026-11-30", scope_note: "Ref.", biomarker_taxonomy: [{ id: "b1", name: "HER2", category: "Predictive", plain: "Plain e.g. IHC test. More.", technical: "Tech.", url: "https://fda.gov" }], assay_platforms: [], regulatory_codev: [], pgx_implementation: [] };\n'
            '  if (p.includes("rwe")) return { checked: "2026-11-30", counts: { a: 1 }, rwd_sources: [{ id: "r1", name: "EHR", category: "RWD", plain: "Plain U.S. FDA data. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
            '  return { checked: "2026-11-30", counts: { a: 1 }, dscsa_serialization: [{ id: "s1", name: "EPCIS", category: "DSCSA", plain: "Plain i.e. 2D barcode. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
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

        (js_dir / "cdx.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\nfunction renderCdxCodevSvg() { return html`<figure></figure>`; }\nexport async function cdxPage(query, mode = "ref") { return { title: "CDx", body: "" }; }\n',
            encoding="utf-8",
        )
        for fname, spec in PAGE_MODULE_SPECS.items():
            key = "rwd_sources" if fname == "rwe.js" else "dscsa_serialization"
            (js_dir / fname).write_text(
                'import { html } from "./ui.js";\n'
                'import * as data from "./data.js";\n'
                'import { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\n'
                'const REF_HOME = ["Overview", "#/ref"];\n'
                f'const SECTIONS = [["all", "All", null], ["s1", "Sec 1", "{key}"]];\n'
                f'function {spec["svg"].rstrip("()")}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        assert all(v == "updated" for v in res1.values()), res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert all(v == "unchanged" for v in res2.values()), res2

        for fname in ["cdx.js", "rwe.js", "supply_chain.js"]:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { cdxPage } from "./site/js/cdx.js";
import { rwePage } from "./site/js/rwe.js";
import { supplyChainPage } from "./site/js/supply_chain.js";

const c = await cdxPage(new URLSearchParams(), "explore");
assert.equal(typeof c.mount, "function");
assert.ok(c.body.includes("Plain e.g. IHC test."));
assert.ok(!c.body.includes("Plain e.g. IHC test. More.</summary>"));

const r = await rwePage(new URLSearchParams(), "explore");
assert.equal(typeof r.mount, "function");
assert.ok(r.html.includes("Plain U.S. FDA data."));

const s = await supplyChainPage(new URLSearchParams(), "explore");
assert.equal(typeof s.mount, "function");
assert.ok(s.html.includes("Plain i.e. 2D barcode."));
console.log("NODE_V61OPQ_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61OPQ_OK" in proc.stdout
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
