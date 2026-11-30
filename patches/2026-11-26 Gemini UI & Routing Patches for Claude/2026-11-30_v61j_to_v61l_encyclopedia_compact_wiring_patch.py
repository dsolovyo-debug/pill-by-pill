#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1j, v6.1k, and v6.1l modules:
- site/js/adme.js (v6.1j, admePage)
- site/js/safety.js (v6.1k, safetyPage)
- site/js/ip_patents.js (v6.1l, ipPatentsPage)

Preserves each page's `{ title, body }` return contract while adding `mount(root)` for
`attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
tagged `html`` templates (zero `.join()` on `html`` arrays), focus-preserving live
search, and abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61j_to_v61l_encyclopedia_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61j_to_v61l_encyclopedia_compact_wiring_patch.py --apply /path/to/repo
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

ADME_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function admePage(query, mode = "ref") {{
  const doc = await getJSON("data/adme.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "adme",
      label: "ADME Pillars",
      title: "1. The Four ADME Pillars",
      items: (doc.adme_pillars || []).map((a) => ({{
        name: a.name,
        tag: "ADME",
        text: exploreMode ? a.plain : `${{a.plain || ""}} ${{a.technical || ""}}`,
        url: a.url || "",
        search: `${{a.name}} ${{a.plain}} ${{a.technical}}`,
      }})),
    }},
    {{
      key: "pk",
      label: "PK Parameters",
      title: "2. Core Pharmacokinetic (PK) Parameters & Dosing Math",
      items: (doc.pk_parameters || []).map((p) => ({{
        name: p.name,
        tag: p.formula || p.equation || "PK",
        text: exploreMode ? p.plain : `${{p.plain || ""}} ${{p.technical || ""}}`,
        url: p.url || "",
        search: `${{p.name}} ${{p.formula || ""}} ${{p.equation || ""}} ${{p.plain}} ${{p.technical}}`,
      }})),
    }},
    {{
      key: "bcs",
      label: "BCS (ICH M9)",
      title: "3. Biopharmaceutics Classification System (BCS Classes I–IV, ICH M9)",
      items: (doc.bcs_classes || []).map((b) => ({{
        name: b.name,
        tag: b.class_label || b.solubility_permeability || "BCS",
        text: exploreMode ? b.plain : `${{b.plain || ""}} ${{b.technical || ""}}`,
        url: b.url || "",
        search: `${{b.name}} ${{b.class_label || ""}} ${{b.plain}} ${{b.technical}}`,
      }})),
    }},
    {{
      key: "medchem",
      label: "MedChem Rules",
      title: "4. Medicinal Chemistry & Drug-Likeness Guidelines",
      items: (doc.medchem_rules || []).map((m) => ({{
        name: m.name,
        tag: "MedChem",
        text: exploreMode ? m.plain : `${{m.plain || ""}} ${{m.technical || ""}}`,
        url: m.url || "",
        search: `${{m.name}} ${{m.plain}} ${{m.technical}}`,
      }})),
    }},
    {{
      key: "ddis",
      label: "CYP & DDIs",
      title: "5. Drug-Drug Interactions (DDIs) & Special Populations",
      items: (doc.ddis_and_pops || []).map((d) => ({{
        name: d.name,
        tag: "DDI / PK",
        text: exploreMode ? d.plain : `${{d.plain || ""}} ${{d.technical || ""}}`,
        url: d.url || "",
        search: `${{d.name}} ${{d.plain}} ${{d.technical}}`,
      }})),
    }},
    {{
      key: "delivery",
      label: "Drug Delivery",
      title: "6. Advanced Drug Delivery & Formulation Engineering",
      items: (doc.delivery_tech || []).map((t) => ({{
        name: t.name,
        tag: "Formulation",
        text: exploreMode ? t.plain : `${{t.plain || ""}} ${{t.technical || ""}}`,
        url: t.url || "",
        search: `${{t.name}} ${{t.plain}} ${{t.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching ADME/PK or MedChem topics found. Clear the filter or choose "All sections".</p>`;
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
    title: "ADME/PK, Medicinal Chemistry, BCS & Drug Delivery Reference",
    body: html`
      <h1>Pharmaceutical Chemistry, ADME/PK &amp; Drug Delivery</h1>
      <p class="lead">${{exploreMode
        ? "How a medicine moves through the body—absorption, distribution, metabolism, and excretion—plus how chemists design molecules that can reach their target safely."
        : "Primary-sourced reference covering ADME pillars, core PK equations, ICH M9 BCS Classes I–IV, Lipinski/Veber/bRo5 medicinal chemistry rules, CYP/transporter DDIs, and enabling drug-delivery systems (checked " + doc.checked + ")."}}</p>
      ${{renderAdmeFlowSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter ADME, PK math, BCS, Lipinski, or drug delivery…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/departments/formulation">Stage 2: Formulation</a> · <a href="#/ref/routes">Routes of Administration</a> · <a href="#/ref/equipment">18 Hardware Classes</a> · <a href="#/ref/trials">Clinical Trials &amp; Endpoints</a>.</p>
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

SAFETY_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function safetyPage(query, mode = "ref") {{
  const doc = await getJSON("data/safety.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "systems",
      label: "Surveillance Systems",
      title: "1. Global Pharmacovigilance & Surveillance Systems (6)",
      items: (doc.pv_systems || []).map((s) => ({{
        name: s.name,
        tag: s.region || "Global",
        text: exploreMode ? s.plain : `${{s.plain || ""}} ${{s.technical || ""}}`,
        url: s.url || "",
        search: `${{s.name}} ${{s.region}} ${{s.plain}} ${{s.technical}}`,
      }})),
    }},
    {{
      key: "signals",
      label: "Signal Detection",
      title: "2. Signal Detection, Causality & Pharmacoepidemiology (6)",
      items: (doc.signal_methods || []).map((m) => ({{
        name: m.name,
        tag: "Signal / Epi",
        text: exploreMode ? m.plain : `${{m.plain || ""}} ${{m.technical || ""}}`,
        url: m.url || "",
        search: `${{m.name}} ${{m.plain}} ${{m.technical}}`,
      }})),
    }},
    {{
      key: "toxicities",
      label: "Organ Toxicities",
      title: "3. Major Organ Toxicities & Safety Biomarkers (6)",
      items: (doc.organ_toxicities || []).map((t) => ({{
        name: t.name,
        tag: "Safety Biomarker",
        text: exploreMode ? t.plain : `${{t.plain || ""}} ${{t.technical || ""}}`,
        url: t.url || "",
        search: `${{t.name}} ${{t.plain}} ${{t.technical}}`,
      }})),
    }},
    {{
      key: "actions",
      label: "REMS & Recalls",
      title: "4. Regulatory Safety Actions, REMS & Recall Anatomy (6)",
      items: (doc.regulatory_actions || []).map((a) => ({{
        name: a.name,
        tag: "Regulatory Action",
        text: exploreMode ? a.plain : `${{a.plain || ""}} ${{a.technical || ""}}`,
        url: a.url || "",
        search: `${{a.name}} ${{a.plain}} ${{a.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching pharmacovigilance topics found. Clear the filter or choose "All sections".</p>`;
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
    title: "Pharmacovigilance, Drug Safety & Post-Market Surveillance",
    body: html`
      <h1>Pharmacovigilance, Drug Safety &amp; Post-Market Surveillance</h1>
      <p class="lead">${{exploreMode
        ? "How regulators and drugmakers monitor medicine safety across millions of patients after approval—catching rare side effects early and issuing safety warnings or recalls."
        : "Primary-sourced reference covering 6 global surveillance systems, 6 signal-detection & pharmacoepidemiology frameworks, 6 major organ toxicity standards, and 6 regulatory safety actions (checked " + doc.checked + ")."}}</p>
      ${{renderSafetyLoopSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter FAERS, Sentinel, signal detection, REMS, or recalls…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/departments/distribution">Stage 8: Supply Chain &amp; Safety</a> · <a href="#/ref/vendors">FDA/EMA Facility Audits</a> · <a href="#/ref/trials">Clinical Trials &amp; Endpoints</a> · <a href="#/ref/adme">ADME/PK &amp; DDIs</a>.</p>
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

IP_PATENTS_TAIL_JS = f'''{ABBREV_HELPER_JS}
export async function ipPatentsPage(query, mode = "ref") {{
  const doc = await getJSON("data/ip_patents.json");
  const exploreMode = mode === "explore";

  const sections = [
    {{
      key: "layers",
      label: "Patent Layers",
      title: "1. Pharmaceutical Patent Layers & Term Restoration (6)",
      items: (doc.patent_layers || []).map((p) => ({{
        name: p.name,
        tag: p.strength || "Patent Layer",
        text: exploreMode ? p.plain : `${{p.plain || ""}} ${{p.technical || ""}}`,
        url: p.url || "",
        search: `${{p.name}} ${{p.strength || ""}} ${{p.plain}} ${{p.technical}}`,
      }})),
    }},
    {{
      key: "hatch",
      label: "Hatch-Waxman",
      title: "2. Hatch-Waxman Act & FDA Orange Book Mechanics (Small Molecules)",
      items: (doc.hatch_waxman || []).map((h) => ({{
        name: h.name,
        tag: "Orange Book",
        text: exploreMode ? h.plain : `${{h.plain || ""}} ${{h.technical || ""}}`,
        url: h.url || "",
        search: `${{h.name}} ${{h.plain}} ${{h.technical}}`,
      }})),
    }},
    {{
      key: "bpcia",
      label: "BPCIA & Purple Book",
      title: "3. BPCIA, Purple Book & Global Biologic Exclusivities",
      items: (doc.bpcia_biologics || []).map((b) => ({{
        name: b.name,
        tag: "Purple Book",
        text: exploreMode ? b.plain : `${{b.plain || ""}} ${{b.technical || ""}}`,
        url: b.url || "",
        search: `${{b.name}} ${{b.plain}} ${{b.technical}}`,
      }})),
    }},
    {{
      key: "antitrust",
      label: "LOE & Antitrust",
      title: "4. Patent Cliffs (LOE), Lifecycle Strategies & Antitrust Boundaries",
      items: (doc.lifecycle_antitrust || []).map((a) => ({{
        name: a.name,
        tag: "LOE / Antitrust",
        text: exploreMode ? a.plain : `${{a.plain || ""}} ${{a.technical || ""}}`,
        url: a.url || "",
        search: `${{a.name}} ${{a.plain}} ${{a.technical}}`,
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
      return html`<p class="muted" style="padding:1rem 0">No matching patent or exclusivity topics found. Clear the filter or choose "All sections".</p>`;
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
    title: "Pharma IP, Patents, Hatch-Waxman & BPCIA Reference",
    body: html`
      <h1>Pharmaceutical IP, Patents, Hatch-Waxman &amp; BPCIA</h1>
      <p class="lead">${{exploreMode
        ? "How drug patents work, why composition-of-matter patents are strongest, and how generic and biosimilar laws balance innovation with lower-cost medicines."
        : "Primary-sourced reference covering 6 pharmaceutical patent layers, 6 Hatch-Waxman & Orange Book mechanics, 6 BPCIA & Purple Book biologic frameworks, and 6 lifecycle/antitrust doctrines (checked " + doc.checked + ")."}}</p>
      ${{renderIpTimelineSvg()}}
      <div data-enc-bar>${{renderPillarFilterBar(pillars, activeSec, {{ totalCount, placeholder: "Filter patent layers, Orange Book, BPCIA, or LOE…" }})}}</div>
      <div data-enc-sections>${{renderSections()}}</div>
      <p class="muted small">${{doc.scope_note}}</p>
      <p class="muted small">Related: <a href="#/ref/pathways">Approval Pathways &amp; Exclusivities</a> · <a href="#/ref/economics">Drug Economics &amp; GTN</a> · <a href="#/ref/departments/commercial">Stage 7: Commercial &amp; Market Access</a>.</p>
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
        "site/js/adme.js": _patch_tail(js_dir / "adme.js", "admePage", ADME_TAIL_JS),
        "site/js/safety.js": _patch_tail(js_dir / "safety.js", "safetyPage", SAFETY_TAIL_JS),
        "site/js/ip_patents.js": _patch_tail(js_dir / "ip_patents.js", "ipPatentsPage", IP_PATENTS_TAIL_JS),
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
            '  if (p.includes("adme")) return { checked: "2026-11-30", scope_note: "Ref.", adme_pillars: [{ id: "a1", name: "Absorption", plain: "Plain e.g. gut uptake. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
            '  if (p.includes("safety")) return { checked: "2026-11-30", scope_note: "Ref.", pv_systems: [{ id: "s1", name: "FAERS", region: "US", plain: "Plain U.S. FDA database. More.", technical: "Tech.", url: "https://fda.gov" }] };\n'
            '  return { checked: "2026-11-30", scope_note: "Ref.", patent_layers: [{ id: "p1", name: "Composition", strength: "Strongest", plain: "Plain i.e. molecule patent. More.", technical: "Tech.", url: "https://uspto.gov" }] };\n'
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
            ("adme.js", "renderAdmeFlowSvg", "admePage"),
            ("safety.js", "renderSafetyLoopSvg", "safetyPage"),
            ("ip_patents.js", "renderIpTimelineSvg", "ipPatentsPage"),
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

        for fname in ["adme.js", "safety.js", "ip_patents.js"]:
            subprocess.run(["node", "--check", str(js_dir / fname)], check=True)

        node_test = """
import assert from "node:assert/strict";
import { admePage } from "./site/js/adme.js";
import { safetyPage } from "./site/js/safety.js";
import { ipPatentsPage } from "./site/js/ip_patents.js";

const a = await admePage(new URLSearchParams(), "explore");
assert.equal(typeof a.mount, "function");
assert.ok(a.body.includes("Plain e.g. gut uptake."));
assert.ok(!a.body.includes("Plain e.g. gut uptake. More.</summary>"));

const s = await safetyPage(new URLSearchParams(), "explore");
assert.equal(typeof s.mount, "function");
assert.ok(s.body.includes("Plain U.S. FDA database."));

const p = await ipPatentsPage(new URLSearchParams(), "explore");
assert.equal(typeof p.mount, "function");
assert.ok(p.body.includes("Plain i.e. molecule patent."));
console.log("NODE_V61JKL_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61JKL_OK" in proc.stdout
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
