#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.2k and v6.2l modules:
- site/js/pfdd_coa_expanded_access.js (v6.2k)
- site/js/continuous_pat_ai_mfg.js (v6.2l)

Uses renderPillarFilterBar(), renderCompactEntryCard(), and attachEncyclopediaControls()
with tagged `html`` templates (zero `.join()` on `html`` item arrays), live section +
keyword filtering that preserves search input focus via `mount(root)`, and
abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v62k_v62l_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v62k_v62l_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import tempfile

MODULE_SPECS = {
    "pfdd_coa_expanded_access.js": {
        "fn": "pfddCoaExpandedAccessPage",
        "json": "data/pfdd_coa_expanded_access.json",
        "svg": "pfddCoaExpandedAccessSvg()",
        "slug": "pfdd-coa-expanded-access",
        "trail_label": "PFDD, COAs/PROs, Expanded Access & Right to Try",
        "title": "Patient-Focused Drug Development, COAs, Expanded Access & Right to Try",
        "lede_explore": "How patient voices shape clinical trials, how symptom questionnaires earn drug-label claims, and how seriously ill patients access experimental treatments.",
        "lede_ref": "21st Century Cures PFDD Series 1–4, COA/PRO validation (PRO/ClinRO/ObsRO/PerfO), 21 CFR 312 Subpart I Expanded Access / Project Facilitate, Right to Try, and PMI.",
        "placeholder": "Filter PFDD, COAs/PROs, Expanded Access, or Right to Try…",
        "verified_note": "against FDA PFDD Guidance Series 1–4, COA Compendium / PRO Guidance, Expanded Access / Project Facilitate, Right to Try, PEC, and PMI documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on PFDD, COAs/PROs, Expanded Access, and Right to Try.", href: env === "explore" ? "#/ref/pfdd-coa-expanded-access" : "#/explore/pfdd-coa-expanded-access" },',
            '        { title: "GCP, BIMO, Part 11 & CDISC", text: "Electronic informed consent (eIC) and human subject protections.", href: "#/ref/gcp-bimo-cdisc" },',
            '        { title: "Rare Diseases & Orphan Drugs", text: "Ultra-rare patient registries, natural history studies, and access.", href: "#/ref/orphan" },',
        ],
    },
    "continuous_pat_ai_mfg.js": {
        "fn": "continuousPatAiMfgPage",
        "json": "data/continuous_pat_ai_mfg.json",
        "svg": "continuousPatAiMfgSvg()",
        "slug": "continuous-pat-ai",
        "trail_label": "Continuous Mfg (Q13), PAT, ETP & AI Mfg",
        "title": "Continuous Manufacturing (ICH Q13), PAT, ETP & AI Manufacturing",
        "lede_explore": "How modern drug factories run non-stop continuous lines, inspect pills live with laser sensors, and use AI and 3D printing to make medicines faster.",
        "lede_ref": "ICH Q13 continuous manufacturing (RTD/diversion/batch definition), PAT & 21 CFR 211.165 RTRT, CDER ETP / FDORA AMT / FRAME, and AI/Distributed Manufacturing.",
        "placeholder": "Filter ICH Q13, PAT/RTRT, ETP/AMT, or AI manufacturing…",
        "verified_note": "against FDA ICH Q13, PAT/RTRT, CDER Emerging Technology Program (ETP) / AMT / FRAME, and AI in Drug Manufacturing documentation.",
        "more": [
            '        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on continuous manufacturing, PAT, ETP, and AI.", href: env === "explore" ? "#/ref/continuous-pat-ai" : "#/explore/continuous-pat-ai" },',
            '        { title: "Sterile Mfg & Bioprocessing", text: "Annex 1 cleanrooms, isolators, and single-use bioprocessing.", href: "#/ref/sterile-mfg" },',
            '        { title: "Drug Shortages & Onshoring", text: "How AMT and continuous flow chemistry strengthen domestic supply.", href: "#/ref/shortages-resilience" },',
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
  const pillars = sectionDefs.map(([id, label, key]) => ({{ id, label, count: (doc[key] || []).length }}));
  const totalCount = pillars.reduce((acc, p) => acc + p.count, 0);

  let activeSec = query.get("section") || "all";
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

    replacement = _render_compact_body(spec)
    updated = fn_re.sub(lambda _m: replacement, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    results: dict[str, str] = {}
    js_dir = repo_root / "site" / "js"
    for fname, spec in MODULE_SPECS.items():
        results[f"site/js/{fname}"] = _patch_module(js_dir / fname, spec)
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
            'export async function getJSON() {\n'
            '  return {\n'
            '    checked: "2026-11-30",\n'
            '    counts: { a: 1 },\n'
            '    pfdd_guidance_series: [{ id: "p1", name: "PFDD 1", category: "Guidance", plain: "Plain e.g. text. More.", technical: "Tech e.g. text. More.", url: "https://fda.gov" }],\n'
            '    ich_q13_continuous: [{ id: "c1", name: "ICH Q13", category: "CM", plain: "Plain U.S. FDA text. More.", technical: "Tech U.S. FDA text. More.", url: "https://fda.gov" }],\n'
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
                'const SECTIONS = [["all", "All", null], ["sec1", "Section 1", "pfdd_guidance_series"], ["sec2", "Section 2", "ich_q13_continuous"]];\n'
                f'function {spec["svg"].rstrip("()")}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {spec["fn"]}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        for k, v in res1.items():
            assert v == "updated", (k, v)

        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        for k, v in res2.items():
            assert v == "unchanged", (k, v)

        for fname in MODULE_SPECS:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { pfddCoaExpandedAccessPage } from "./site/js/pfdd_coa_expanded_access.js";
import { continuousPatAiMfgPage } from "./site/js/continuous_pat_ai_mfg.js";

const p1 = await pfddCoaExpandedAccessPage(new URLSearchParams(), "ref");
assert.equal(typeof p1.mount, "function");
assert.ok(p1.html.includes("pbp-enc-controls"));
assert.ok(p1.html.includes("Tech e.g. text."));
assert.ok(!p1.html.includes("Tech e.g. text. More.</summary>"));

const p2 = await continuousPatAiMfgPage(new URLSearchParams(), "explore");
assert.equal(typeof p2.mount, "function");
assert.ok(p2.html.includes("pbp-enc-card"));
assert.ok(p2.html.includes("Plain U.S. FDA text."));
console.log("NODE_V62KL_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V62KL_OK" in proc.stdout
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
