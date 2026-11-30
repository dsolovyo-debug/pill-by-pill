#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1m and v6.1n modules:
- site/js/sterile_mfg.js (v6.1m, sterileMfgPage)
- site/js/global_reg_hta.js (v6.1n, globalRegHtaPage)

Preserves each page's `{ title, body }` return contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61m_v61n_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61m_v61n_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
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

STERILE_MFG_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function sterileMfgPage(query, mode = "ref") {{
  const doc = await getJSON("data/sterile_mfg.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "cleanroom",
      label: "Cleanrooms & CCS",
      title: "1. Cleanroom Engineering, HVAC & Contamination Control (6)",
      items: (doc.cleanroom_contamination || []).map((c) => ({{
        name: c.name,
        tag: "Cleanroom / Annex 1",
        text: exploreMode ? c.plain : `${{c.plain || ""}} ${{c.technical || ""}}`,
        url: c.url || "",
        search: `${{c.name}} ${{c.plain}} ${{c.technical}}`,
      }})),
    }},
    {{
      key: "bioprocessing",
      label: "Bioprocessing",
      title: "2. Upstream & Downstream Bioprocessing (6)",
      items: (doc.bioprocessing || []).map((b) => ({{
        name: b.name,
        tag: "Bioprocess",
        text: exploreMode ? b.plain : `${{b.plain || ""}} ${{b.technical || ""}}`,
        url: b.url || "",
        search: `${{b.name}} ${{b.plain}} ${{b.technical}}`,
      }})),
    }},
    {{
      key: "fillfinish",
      label: "Fill-Finish & Lyo",
      title: "3. Aseptic Fill-Finish, Sterilization & Lyophilization (6)",
      items: (doc.aseptic_fill_finish || []).map((f) => ({{
        name: f.name,
        tag: "Aseptic / Sterile",
        text: exploreMode ? f.plain : `${{f.plain || ""}} ${{f.technical || ""}}`,
        url: f.url || "",
        search: `${{f.name}} ${{f.plain}} ${{f.technical}}`,
      }})),
    }},
    {{
      key: "validation",
      label: "Validation & PAT",
      title: "4. Process Validation, PAT & Continuous Manufacturing (6)",
      items: (doc.validation_pat || []).map((v) => ({{
        name: v.name,
        tag: "PV / PAT / Q13",
        text: exploreMode ? v.plain : `${{v.plain || ""}} ${{v.technical || ""}}`,
        url: v.url || "",
        search: `${{v.name}} ${{v.plain}} ${{v.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching sterile manufacturing topics found. Clear the filter or choose "All sections".</p>`;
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
            <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{it.text}}</p>
            ${{it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{it.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `,
        }}))}}
      </div>
    `);
  }};

  return {{
    title: "Sterile Manufacturing, Bioprocessing & Cleanroom Engineering",
    body: html`
      <h1>Sterile Manufacturing, Bioprocessing &amp; Cleanroom Engineering</h1>
      <p class="lead">${{exploreMode
        ? "How sterile injectable medicines and biologics are grown in bioreactors, purified, and filled inside ultra-clean isolators without a single microbe."
        : "Primary-sourced reference covering ISO 5–8 / EU Annex 1 cleanrooms & CCS, upstream/downstream bioprocessing, aseptic fill-finish & lyophilization, and 3-stage Process Validation / PAT / ICH Q13 continuous manufacturing (checked " + doc.checked + ")."}}</p>
      ${{renderBioprocessSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter cleanrooms, Annex 1, bioprocessing, or lyophilization…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/departments/manufacturing">Stage 6: Commercial Manufacturing</a> · <a href="#/ref/equipment">18 Hardware Classes</a> · <a href="#/ref/vendors">CDMO / Site Audits</a> · <a href="#/ref/ich">ICH Q1–Q12 Matrix</a>.</p>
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

GLOBAL_REG_HTA_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function globalRegHtaPage(query, mode = "ref") {{
  const doc = await getJSON("data/global_reg_hta.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "agencies",
      label: "Regulatory Agencies",
      title: "1. Major Global Regulatory Agencies (Gate 1: Safety & Efficacy)",
      items: (doc.regulatory_agencies || []).map((a) => ({{
        name: a.name,
        tag: a.jurisdiction || a.region || "Agency",
        text: exploreMode ? a.plain : `${{a.plain || ""}} ${{a.technical || ""}}`,
        url: a.url || "",
        search: `${{a.name}} ${{a.jurisdiction || ""}} ${{a.region || ""}} ${{a.plain}} ${{a.technical}}`,
      }})),
    }},
    {{
      key: "reliance",
      label: "Reliance & Work-Sharing",
      title: "2. International Reliance & Collaborative Review Frameworks (6)",
      items: (doc.reliance_frameworks || []).map((r) => ({{
        name: r.name,
        tag: "Reliance",
        text: exploreMode ? r.plain : `${{r.plain || ""}} ${{r.technical || ""}}`,
        url: r.url || "",
        search: `${{r.name}} ${{r.plain}} ${{r.technical}}`,
      }})),
    }},
    {{
      key: "hta",
      label: "HTA & Payers",
      title: "3. Global Health Technology Assessment (HTA) & Payers (Gate 2: Value)",
      items: (doc.hta_bodies || []).map((h) => ({{
        name: h.name,
        tag: h.market || h.region || "HTA",
        text: exploreMode ? h.plain : `${{h.plain || ""}} ${{h.technical || ""}}`,
        url: h.url || "",
        search: `${{h.name}} ${{h.market || ""}} ${{h.region || ""}} ${{h.plain}} ${{h.technical}}`,
      }})),
    }},
    {{
      key: "access",
      label: "Pricing & Access",
      title: "4. Global Pricing, Contracting & Market Access Mechanisms (6)",
      items: (doc.access_mechanisms || []).map((m) => ({{
        name: m.name,
        tag: "Market Access",
        text: exploreMode ? m.plain : `${{m.plain || ""}} ${{m.technical || ""}}`,
        url: m.url || "",
        search: `${{m.name}} ${{m.plain}} ${{m.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching global regulatory or HTA topics found. Clear the filter or choose "All sections".</p>`;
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
            <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{it.text}}</p>
            ${{it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{it.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `,
        }}))}}
      </div>
    `);
  }};

  return {{
    title: "Global Regulatory Agencies & HTA Reimbursement Comparator",
    body: html`
      <h1>Global Regulatory Agencies &amp; HTA Reimbursement Comparator</h1>
      <p class="lead">${{exploreMode
        ? "How medicines get approved around the world (US, Europe, Japan, UK, Canada, WHO) and how national health systems decide whether a new drug is worth its price."
        : "Primary-sourced comparator covering 6 stringent regulatory agencies, 6 international reliance & work-sharing frameworks, 6 major HTA/payer bodies, and 6 global pricing/access mechanisms (checked " + doc.checked + ")."}}</p>
      ${{renderGlobalAccessSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter FDA/EMA/PMDA, reliance, NICE/ICER, or HTA…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/pathways">Approval Pathways &amp; Exclusivities</a> · <a href="#/ref/economics">Drug Economics &amp; GTN</a> · <a href="#/ref/ip">Patents &amp; IP</a> · <a href="#/ref/departments/regulatory">Stage 5: Regulatory Affairs</a>.</p>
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


def _patch_tail(path: pathlib.Path, fn_name: str, tail_js: str) -> str:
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

    fn_re = re.compile(rf"export async function {re.escape(fn_name)}\s*\(.*\Z", re.DOTALL)
    if not fn_re.search(src):
        return "no_match"
    updated = fn_re.sub(lambda _m: tail_js, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    js_dir = repo_root / "site" / "js"
    return {
        "site/js/sterile_mfg.js": _patch_tail(js_dir / "sterile_mfg.js", "sterileMfgPage", STERILE_MFG_TAIL_JS),
        "site/js/global_reg_hta.js": _patch_tail(js_dir / "global_reg_hta.js", "globalRegHtaPage", GLOBAL_REG_HTA_TAIL_JS),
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
            'export async function getJSON(p) {\n'
            '  if (p.includes("sterile")) return { checked: "2026-11-30", scope_note: "Ref.", cleanroom_contamination: [{ id: "c1", name: "ISO 5", plain: "Plain e.g. Grade A isolator. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
            '  return { checked: "2026-11-30", scope_note: "Ref.", regulatory_agencies: [{ id: "a1", name: "FDA", jurisdiction: "US", plain: "Plain U.S. FDA review. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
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

        for fname, svg, fn in [
            ("sterile_mfg.js", "renderBioprocessSvg", "sterileMfgPage"),
            ("global_reg_hta.js", "renderGlobalAccessSvg", "globalRegHtaPage"),
        ]:
            (js_dir / fname).write_text(
                'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\n'
                f'function {svg}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {fn}(query, mode = "ref") {{ return {{ title: "X", body: "" }}; }}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        assert all(v == "updated" for v in res1.values()), res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert all(v == "unchanged" for v in res2.values()), res2

        for fname in ["sterile_mfg.js", "global_reg_hta.js"]:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { sterileMfgPage } from "./site/js/sterile_mfg.js";
import { globalRegHtaPage } from "./site/js/global_reg_hta.js";

const s = await sterileMfgPage(new URLSearchParams(), "explore");
assert.equal(typeof s.mount, "function");
assert.ok(s.body.includes("Plain e.g. Grade A isolator."));
assert.ok(!s.body.includes("Plain e.g. Grade A isolator. More.</summary>"));

const g = await globalRegHtaPage(new URLSearchParams(), "explore");
assert.equal(typeof g.mount, "function");
assert.ok(g.body.includes("Plain U.S. FDA review."));
console.log("NODE_V61MN_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61MN_OK" in proc.stdout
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
