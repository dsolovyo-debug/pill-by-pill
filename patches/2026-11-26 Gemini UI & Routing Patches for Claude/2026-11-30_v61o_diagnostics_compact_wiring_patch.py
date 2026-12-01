#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1o (site/js/diagnostics.js).

Uses renderPillarFilterBar(), renderCompactEntryCard(), and attachEncyclopediaControls()
with tagged `html`` templates (zero `.join()` on `html`` item arrays), live section +
keyword filtering that preserves search input focus via `mount(root)`, and
abbreviation-safe teaser splitting.

Usage:
  python3 2026-11-30_v61o_diagnostics_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61o_diagnostics_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import tempfile

COMPACT_IMPORT = 'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";\n'

DIAGNOSTICS_COMPACT_TAIL = r'''const _ABBREV_RE = /\b(?:e\.g|i\.e|U\.S(?:\.C)?|U\.K|C\.F\.R|F\.D\.A|vs|etc|et\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\./gi;

function firstSentenceTeaser(text, maxLen = 120) {
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_ABBREV_RE, (m) => m.replace(/\./g, "\u0000"));
  const first = (masked.split(/(?<=[.!?])\s+/)[0] || masked).replace(/\u0000/g, ".");
  return first.length > maxLen ? `${first.slice(0, maxLen - 3)}…` : first;
}

export async function diagnosticsPage(query = new URLSearchParams(), env = "ref") {
  const doc = await data.getJSON("data/diagnostics.json");
  const exploreMode = env === "explore";
  const sectionDefs = SECTIONS.filter(([, , key]) => Boolean(key));
  const sections = sectionDefs.map(([id, label, key], idx) => {
    const rawItems = doc[key] || [];
    return {
      key: id,
      label,
      title: `${idx + 1}. ${label} (${rawItems.length})`,
      items: rawItems.map((x) => {
        const text = exploreMode ? (x.plain || "") : `${x.plain || ""} ${x.technical || ""}`.trim();
        return {
          id: x.id || "",
          name: x.name || "",
          tag: x.scope || "",
          plain: x.plain || "",
          technical: x.technical || "",
          text,
          url: x.url || "",
          search: `${x.name || ""} ${x.scope || ""} ${x.plain || ""} ${x.technical || ""}`,
        };
      }),
    };
  });

  const pillars = sections.map((s) => ({ id: s.key, label: s.label, count: s.items.length }));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);

  let activeSec = (query && query.get("section")) || "all";
  if (activeSec !== "all" && !sections.some((s) => s.key === activeSec)) {
    activeSec = "all";
  }
  let searchQuery = "";

  const renderSections = () => {
    const q = searchQuery.trim().toLowerCase();
    const visible = sections
      .filter((s) => activeSec === "all" || activeSec === s.key)
      .map((s) => ({
        ...s,
        items: q ? s.items.filter((it) => it.search.toLowerCase().includes(q)) : s.items,
      }))
      .filter((s) => s.items.length > 0);
    if (!visible.length) {
      return html`<p class="muted" style="padding:1rem 0">No matching biomarker or CDx topics found. Clear the filter or choose "All sections".</p>`;
    }
    return visible.map((s) => html`
      <h2 id="${s.key}">${s.title}</h2>
      <div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
        ${s.items.map((it) => {
          const teaser = firstSentenceTeaser(exploreMode ? it.plain : (it.technical || it.plain));
          const bodyHtml = html`
            <p style="margin:0 0 .5rem;font-size:.92rem;line-height:1.5">${it.plain}</p>
            ${!exploreMode && it.technical ? html`<p class="muted" style="margin:0 0 .55rem;font-size:.86rem;line-height:1.45">${it.technical}</p>` : ""}
            ${it.url ? html`<p style="margin:0;font-size:.84rem"><a href="${it.url}" target="_blank" rel="noopener">Official source →</a></p>` : ""}
          `;
          return renderCompactEntryCard({
            id: it.id,
            title: it.name,
            tag: it.tag,
            teaser,
            bodyHtml,
            open: false,
          });
        })}
      </div>`);
  };

  const renderControlsAndSections = () => html`
    ${renderPillarFilterBar({
      pillars,
      active: activeSec,
      totalCount,
      query: searchQuery,
      placeholder: "Filter CDx, BEST biomarkers, NGS/ctDNA, or PGx topics…",
    })}
    <div id="pbp-enc-results">${renderSections()}</div>`;

  const body = html`
    ${codevelopmentSvg()}
    <div id="pbp-enc-shell">${renderControlsAndSections()}</div>
    <p class="muted small">Verified ${doc.checked} against FDA, NIH/NCBI BEST, and European Commission/EMA primary documentation.</p>`;

  return {
    html: page({
      trail: env === "explore" ? [EXP_HOME, ["Diagnostics & Biomarkers"]] : [REF_HOME, ["Diagnostics & Biomarkers"]],
      kicker: `${Object.values(doc.counts || {}).reduce((a, b) => a + b, 0) || totalCount} primary-sourced standards`,
      title: "Companion Diagnostics, Biomarkers & Precision Medicine",
      lede: env === "explore"
        ? "How doctors and drugmakers test DNA, proteins, and blood markers to match the right medicine to the right patient."
        : "FDA/IVDR companion diagnostic frameworks, BEST biomarker qualification, NGS/liquid-biopsy assays, and pharmacogenomics.",
      body,
      more: [
        { title: env === "explore" ? "Technical Reference View" : "Simple Explorer View", text: "Switch perspective on diagnostics and biomarkers.", href: env === "explore" ? "#/ref/diagnostics" : "#/explore/diagnostics" },
        { title: "Clinical Trial Design & Endpoints", text: "Biomarker enrichment, surrogate endpoints, and adaptive designs.", href: "#/ref/trials" },
        { title: "Regulatory Pathways & Exclusivity", text: "Accelerated approval, breakthrough therapy, and CDER/CBER review.", href: "#/ref/pathways" },
      ],
    }),
    mount(root) {
      const shell = root.querySelector("#pbp-enc-shell");
      if (!shell) return;
      const updateResults = () => {
        const res = shell.querySelector("#pbp-enc-results");
        if (res) res.innerHTML = renderSections();
        attachEncyclopediaControls(shell, {
          onPillar: (p) => { activeSec = p; rerenderFull(); },
          onSearch: (q) => { searchQuery = q; updateResults(); },
        });
      };
      const rerenderFull = () => {
        shell.innerHTML = renderControlsAndSections();
        attachEncyclopediaControls(shell, {
          onPillar: (p) => { activeSec = p; rerenderFull(); },
          onSearch: (q) => { searchQuery = q; updateResults(); },
        });
      };
      attachEncyclopediaControls(shell, {
        onPillar: (p) => { activeSec = p; rerenderFull(); },
        onSearch: (q) => { searchQuery = q; updateResults(); },
      });
    },
  };
}
'''


def _find_target(repo: pathlib.Path, filename: str) -> pathlib.Path:
    for rel in (f"site/js/{filename}", f"js/{filename}"):
        p = repo / rel
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing target {filename} under {repo}")


def patch_diagnostics(repo: pathlib.Path) -> list[str]:
    p = _find_target(repo, "diagnostics.js")
    src = p.read_text(encoding="utf-8")
    if "./encyclopedia_compact.js" not in src:
        m = re.search(r"^(import [^\n]+\n)+", src, flags=re.M)
        if not m:
            raise RuntimeError("Could not find import block in diagnostics.js")
        src = src[:m.end()] + COMPACT_IMPORT + src[m.end():]
    fn_marker = "export async function diagnosticsPage("
    idx = src.find(fn_marker)
    if idx == -1:
        raise RuntimeError("Could not find diagnosticsPage in diagnostics.js")
    prefix = src[:idx]
    abbrev_idx = prefix.find("const _ABBREV_RE =")
    if abbrev_idx != -1:
        prefix = prefix[:abbrev_idx]
    updated = prefix.rstrip() + "\n\n" + DIAGNOSTICS_COMPACT_TAIL
    if updated != p.read_text(encoding="utf-8"):
        p.write_text(updated, encoding="utf-8")
        return ["diagnostics.js"]
    return []


def apply_patch(repo: pathlib.Path) -> list[str]:
    return patch_diagnostics(repo)


def run_selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        js_dir = root / "site" / "js"
        js_dir.mkdir(parents=True)
        (root / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")
        (js_dir / "diagnostics.js").write_text(
            "// Pill by Pill v6.1o: Companion Diagnostics, Biomarkers & Precision Medicine Reference\n"
            'import { html } from "./ui.js";\n'
            'import * as data from "./data.js";\n'
            'import { page } from "./layout.js";\n'
            'const EXP_HOME = ["Home", "#/explore"];\n'
            'const REF_HOME = ["Overview", "#/ref"];\n'
            'const SECTIONS = [["all", "All", null], ["cdx", "CDx", "cdx_frameworks"]];\n'
            "function codevelopmentSvg() { return ''; }\n"
            'export async function diagnosticsPage(query = new URLSearchParams(), env = "ref") { return {}; }\n',
            encoding="utf-8",
        )
        c1 = apply_patch(root)
        assert c1 == ["diagnostics.js"], f"Expected diagnostics.js change, got {c1}"
        c2 = apply_patch(root)
        assert c2 == [], f"Expected idempotent second pass, got {c2}"
        out = (js_dir / "diagnostics.js").read_text(encoding="utf-8")
        assert "renderCompactEntryCard" in out
        assert "firstSentenceTeaser" in out
        assert "var(--card)" not in out
        subprocess.run(["node", "--check", str(js_dir / "diagnostics.js")], check=True)
    print("V61O_DIAGNOSTICS_COMPACT_SELFTEST_OK")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--apply", type=pathlib.Path)
    args = ap.parse_args(argv)
    if args.selftest:
        run_selftest()
        return 0
    if args.apply:
        changed = apply_patch(args.apply)
        print(f"V61O_DIAGNOSTICS_COMPACT_APPLIED changed={changed}")
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
