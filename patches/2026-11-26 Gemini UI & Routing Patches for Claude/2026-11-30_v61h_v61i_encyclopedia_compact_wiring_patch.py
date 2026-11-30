#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1h and v6.1i modules:
- site/js/pathways.js (v6.1h, pathwaysPage)
- site/js/trials.js (v6.1i, trialsPage)

Preserves each page's `{ title, body }` return contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61h_v61i_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61h_v61i_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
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

PATHWAYS_JS = f'''import {{ html }} from "./ui.js";
import {{ getJSON }} from "./data.js";
import {{ renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls }} from "./encyclopedia_compact.js";

{ABBREV_HELPER_JS}
export async function pathwaysPage(mode = "ref") {{
  const doc = await getJSON("data/pathways.json");
  const exploreMode = mode === "explore";
  const paths = doc.approval_pathways || [];
  const exp = doc.expedited_programs || [];
  const excl = doc.exclusivities || [];

  const sections = [
    {{
      key: "pathways",
      label: "Approval Pathways",
      title: "1. Statutory Approval Pathways",
      items: paths.map((p) => ({{
        name: p.name,
        tag: p.statute || "",
        text: exploreMode ? p.plain : `${{p.clinical_data || ""}} Review clock: ${{p.review_clock || "N/A"}}. Exclusivity: ${{p.exclusivity || "N/A"}}.`,
        sub: p.modality_scope || "",
        url: p.url || "",
        search: `${{p.name}} ${{p.statute}} ${{p.modality_scope}} ${{p.plain}} ${{p.clinical_data}} ${{p.exclusivity}}`,
      }})),
    }},
    {{
      key: "expedited",
      label: "Expedited Programs",
      title: "2. Expedited & Rare-Disease Programs",
      items: exp.map((e) => ({{
        name: e.name,
        tag: e.agency || "",
        text: `${{e.criteria || ""}} Benefits: ${{e.benefits || ""}}`,
        sub: "",
        url: e.url || "",
        search: `${{e.name}} ${{e.agency}} ${{e.criteria}} ${{e.benefits}}`,
      }})),
    }},
    {{
      key: "exclusivities",
      label: "Market Exclusivities",
      title: "3. Statutory Market Exclusivities (Separate From Patents)",
      items: excl.map((x) => ({{
        name: x.type,
        tag: x.duration || "",
        text: x.scope || "",
        sub: "",
        url: x.source || "",
        search: `${{x.type}} ${{x.duration}} ${{x.scope}}`,
      }})),
    }},
  ];

  const pillars = sections.map((s) => ({{ id: s.key, label: s.label, count: s.items.length }}));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);
  let activeSec = "all";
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
      return html`<p class="muted" style="padding:1rem 0">No matching pathways or exclusivities found. Clear the filter or choose "All sections".</p>`;
    }}
    return visible.map((s) => html`
      <h2>${{s.title}}</h2>
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${{s.items.map((it) => renderCompactEntryCard({{
          title: it.name,
          tag: it.tag,
          teaser: firstSentenceTeaser(it.text),
          open: false,
          bodyHtml: html`
            ${{it.sub ? html`<p class="muted small" style="margin:0 0 .4rem">${{it.sub}}</p>` : ""}}
            <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${{it.text}}</p>
            ${{it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${{it.url}}" target="_blank" rel="noopener">Official source →</a></p>` : ""}}
          `,
        }}))}}
      </div>
    `);
  }};

  return {{
    title: "Regulatory Approval Pathways, Expedited Programs & Exclusivity Comparator",
    body: html`
      <h1>Regulatory Pathways, Expedited Programs &amp; Exclusivities</h1>
      <p class="lead">${{exploreMode
        ? "How new pills, generics, biologics, and rare-disease medicines are reviewed by the FDA and EMA—and how long market protections last before generics arrive."
        : "Side-by-side statutory reference comparing U.S. NDA/ANDA/BLA pathways, FDA & EMA expedited programs, and regulatory exclusivity clocks (checked " + doc.checked + ")."}}</p>
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter NDA/BLA pathways, expedited programs, or exclusivities…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">Related: <a href="#/ref/departments/regulatory">Stage 5: Regulatory Affairs</a> · <a href="#/ref/economics">Drug Economics &amp; LOE</a> · <a href="#/ref/ich">ICH Q1–Q12 Matrix</a>.</p>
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

TRIALS_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function trialsPage(query, mode = "ref") {{
  const doc = await getJSON("data/trials.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "phases",
      label: "Phases (0–4)",
      title: "1. Clinical Trial Phases (Phase 0 → Phase 4)",
      items: (doc.phases || []).map((p) => ({{
        name: p.name,
        tag: `${{p.size || ""}}${{p.duration ? ` · ${{p.duration}}` : ""}}`,
        text: exploreMode ? p.plain : `${{p.plain || ""}} ${{p.technical || ""}}`,
        extra: "",
        url: p.url || "",
        search: `${{p.name}} ${{p.size}} ${{p.duration}} ${{p.plain}} ${{p.technical}}`,
      }})),
    }},
    {{
      key: "designs",
      label: "Trial Designs",
      title: `2. Clinical Trial Design Architectures (${{(doc.designs || []).length}})`,
      items: (doc.designs || []).map((d) => ({{
        name: d.name,
        tag: "Architecture",
        text: exploreMode ? d.plain : `${{d.plain || ""}} ${{d.technical || ""}}`,
        extra: `Best for: ${{d.best_for || ""}} Tradeoffs: ${{d.tradeoffs || ""}}`,
        url: d.url || "",
        search: `${{d.name}} ${{d.plain}} ${{d.technical}} ${{d.best_for}} ${{d.tradeoffs}}`,
      }})),
    }},
    {{
      key: "controls",
      label: "Bias & Estimands",
      title: "3. Randomization, Blinding, Estimands & Bias Control",
      items: (doc.bias_controls || []).map((c) => ({{
        name: c.name,
        tag: "Bias Control",
        text: exploreMode ? c.plain : `${{c.plain || ""}} ${{c.technical || ""}}`,
        extra: "",
        url: c.url || "",
        search: `${{c.name}} ${{c.plain}} ${{c.technical}}`,
      }})),
    }},
    {{
      key: "endpoints",
      label: "Endpoints",
      title: `4. Clinical Endpoints Taxonomy (${{(doc.endpoints || []).length}} Classes)`,
      items: (doc.endpoints || []).map((e) => ({{
        name: e.name,
        tag: e.category || "",
        text: exploreMode ? e.plain : `${{e.plain || ""}} ${{e.technical || ""}}`,
        extra: e.examples ? `Examples: ${{e.examples}}` : "",
        url: e.url || "",
        search: `${{e.name}} ${{e.category}} ${{e.plain}} ${{e.technical}} ${{e.examples}}`,
      }})),
    }},
    {{
      key: "biostats",
      label: "Biostatistics",
      title: "5. Biostatistics & Hypothesis Testing Essentials",
      items: (doc.biostats || []).map((b) => ({{
        name: b.name,
        tag: "Biostats",
        text: exploreMode ? b.plain : `${{b.plain || ""}} ${{b.technical || ""}}`,
        extra: "",
        url: b.url || "",
        search: `${{b.name}} ${{b.plain}} ${{b.technical}}`,
      }})),
    }},
    {{
      key: "governance",
      label: "Ethics & Oversight",
      title: "6. Ethics, Patient Protection & Trial Governance",
      items: (doc.governance || []).map((g) => ({{
        name: g.name,
        tag: "Governance",
        text: exploreMode ? g.plain : `${{g.plain || ""}} ${{g.technical || ""}}`,
        extra: "",
        url: g.url || "",
        search: `${{g.name}} ${{g.plain}} ${{g.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching trial topics found. Clear the filter or choose "All sections".</p>`;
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
    title: "Clinical Trial Design, Biostatistics & Endpoints",
    body: html`
      <h1>Clinical Trial Design, Biostatistics &amp; Endpoints</h1>
      <p class="lead">${{exploreMode
        ? "How scientists test whether a new medicine truly works and is safe—from small first-in-human studies and randomization to how doctors measure success and protect volunteers."
        : "Comprehensive primary-sourced reference covering trial phases (0–4), 8 study architectures, randomization/blinding/estimands, 8 clinical endpoint classes, biostatistics, and GCP/IRB/DMC governance (checked " + doc.checked + ")."}}</p>
      ${{renderTrialFlowSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter trial phases, designs, endpoints, or biostatistics…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/departments/clinical">Stage 4: Clinical Trials</a> · <a href="#/ref/pathways">Approval Pathways &amp; Exclusivities</a> · <a href="#/ref/partners#partner-cro">CROs &amp; Central Labs</a> · <a href="#/ref/software#sw-edc">EDC / CTMS / eTMF</a>.</p>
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


def _patch_pathways(path: pathlib.Path) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "renderPillarFilterBar" in src and "attachEncyclopediaControls" in src and "firstSentenceTeaser" in src:
        return "unchanged"
    path.write_text(PATHWAYS_JS, encoding="utf-8")
    return "updated"


def _patch_trials(path: pathlib.Path) -> str:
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

    fn_re = re.compile(r"export async function trialsPage\s*\(.*\Z", re.DOTALL)
    if not fn_re.search(src):
        return "no_match"

    updated = fn_re.sub(lambda _m: TRIALS_TAIL_JS, src)
    if updated == path.read_text(encoding="utf-8"):
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return "updated"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    js_dir = repo_root / "site" / "js"
    return {
        "site/js/pathways.js": _patch_pathways(js_dir / "pathways.js"),
        "site/js/trials.js": _patch_trials(js_dir / "trials.js"),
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
            '  if (p.includes("pathways")) return { checked: "2026-11-30", approval_pathways: [{ id: "n1", name: "NDA 505(b)(1)", statute: "21 CFR 314", modality_scope: "NCE", clinical_data: "Full e.g. Phase 3 data. Second sentence.", review_clock: "10 mo", exclusivity: "5 yr", plain: "Plain e.g. text. More.", url: "https://fda.gov" }], expedited_programs: [], exclusivities: [] };\n'
            '  return { checked: "2026-11-30", scope_note: "Ref only.", phases: [{ id: "p0", name: "Phase 0", size: "10", duration: "Wks", plain: "Tests U.S. FDA microdose. Second sentence.", technical: "Tech.", url: "https://fda.gov" }], designs: [], bias_controls: [], endpoints: [], biostats: [], governance: [] };\n'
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
        (js_dir / "pathways.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\nexport async function pathwaysPage(mode = "ref") { return { title: "P", body: "" }; }\n',
            encoding="utf-8",
        )
        (js_dir / "trials.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\nfunction renderTrialFlowSvg() { return html`<figure></figure>`; }\nexport async function trialsPage(query, mode = "ref") { return { title: "T", body: "" }; }\n',
            encoding="utf-8",
        )

        res1 = apply_patch(root)
        assert res1 == {"site/js/pathways.js": "updated", "site/js/trials.js": "updated"}, res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert res2 == {"site/js/pathways.js": "unchanged", "site/js/trials.js": "unchanged"}, res2

        for fname in ["pathways.js", "trials.js"]:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { pathwaysPage } from "./site/js/pathways.js";
import { trialsPage } from "./site/js/trials.js";

const p = await pathwaysPage("explore");
assert.equal(typeof p.mount, "function");
assert.ok(p.body.includes("pbp-enc-controls"));
assert.ok(p.body.includes("Plain e.g. text."));
assert.ok(!p.body.includes("Plain e.g. text. More.</summary>"));

const t = await trialsPage(new URLSearchParams(), "ref");
assert.equal(typeof t.mount, "function");
assert.ok(t.body.includes("pbp-enc-card"));
assert.ok(t.body.includes("Tests U.S. FDA microdose."));
console.log("NODE_V61HI_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61HI_OK" in proc.stdout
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
