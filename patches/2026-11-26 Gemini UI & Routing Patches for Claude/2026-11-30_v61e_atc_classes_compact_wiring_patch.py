#!/usr/bin/env python3
"""Pill by Pill Patch: Wire encyclopedia_compact.js into v6.1e WHO ATC Therapeutic Class Tree:
- site/js/atc_classes.js (`atcClassesPage`)

Preserves `{ title, body }` return contract, `query.get("group")` / `query.get("q")`
support, WHO EML `★` markers, and `doc.source` / `doc.url` footer while adding `mount(root)`
for `attachEncyclopediaControls()`, `renderPillarFilterBar()`, `renderCompactEntryCard()`,
focus-preserving live search across organ systems, subgroups, and drug names, and zero
`.join()` on `html`` arrays.

Usage:
  python3 2026-11-30_v61e_atc_classes_compact_wiring_patch.py --selftest
  python3 2026-11-30_v61e_atc_classes_compact_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import tempfile

ATC_CLASSES_COMPACT_JS = r'''import { html } from "./ui.js";
import { getJSON } from "./data.js";
import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";

export async function atcClassesPage(query) {
  const doc = await getJSON("data/atc_tree.json");
  const groups = doc.groups || [];
  let activeGroup = ((query && query.get("group")) || "all").toUpperCase();
  if (activeGroup === "ALL" || (activeGroup !== "all" && !groups.some((g) => g.code === activeGroup))) {
    activeGroup = "all";
  }
  let searchQuery = (query && query.get("q")) || "";

  const pillars = groups.map((g) => ({
    id: g.code,
    label: `${g.code} · ${g.name}`,
    count: g.count || 0,
  }));
  const totalCount = groups.reduce((acc, g) => acc + (g.count || 0), 0);

  const renderCards = () => {
    const q = searchQuery.trim().toLowerCase();
    const shown = groups.filter((g) => {
      if (activeGroup !== "all" && g.code !== activeGroup) return false;
      if (q) {
        const hay = `${g.code} ${g.name} ${(g.subgroups || []).map((s) => `${s.code} ${(s.drugs || []).map((d) => d.name).join(" ")}`).join(" ")}`.toLowerCase();
        return hay.includes(q);
      }
      return true;
    });

    if (!shown.length) {
      return html`<p class="muted" style="padding:1rem 0">No matching WHO ATC systems or medicines found. Clear the filter or choose "All sections".</p>`;
    }

    return html`<div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
      ${shown.map((g) => {
        const subgroups = g.subgroups || [];
        const teaser = subgroups.length
          ? `${subgroups.length} therapeutic subgroup${subgroups.length === 1 ? "" : "s"} (${subgroups.slice(0, 4).map((s) => s.code).join(", ")}${subgroups.length > 4 ? "…" : ""})`
          : "No medicines tagged in this group in the current build.";
        const tag = `${g.count || 0} medicines${g.eml_count ? ` · ${g.eml_count} EML` : ""}`;
        const bodyHtml = subgroups.length
          ? html`<div style="display:flex;flex-direction:column;gap:.55rem">
              ${subgroups.map((sg) => html`<div id="atc-${g.code}-${sg.code}" style="font-size:.9rem;line-height:1.45">
                <strong>${sg.code}</strong> <span class="muted small">(${sg.count})</span>:
                ${(sg.drugs || []).slice(0, 18).map((d, idx) => html`${idx > 0 ? " · " : ""}<a href="#/ref/drug/${d.id}">${d.name}</a>${d.eml ? " ★" : ""}`)}
                ${(sg.drugs || []).length > 18 ? html` <span class="muted small">(+${sg.drugs.length - 18} more)</span>` : ""}
              </div>`)}
            </div>`
          : html`<p class="muted small" style="margin:0">No medicines tagged in this group in the current build.</p>`;

        return renderCompactEntryCard({
          title: `${g.code} — ${g.name}`,
          tag,
          teaser,
          bodyHtml,
          open: activeGroup !== "all" || Boolean(q),
        });
      })}
    </div>`;
  };

  return {
    title: "WHO ATC Therapeutic Class Tree",
    body: html`
      <h1>WHO ATC Therapeutic Class Tree</h1>
      <p class="lead">Browse medicines by the 14 WHO Anatomical Therapeutic Chemical (ATC) Level-1 organ systems and Level-2 therapeutic subgroups (${doc.tagged_drugs || 0} tagged medicines across ${doc.level2_subgroups || 0} subgroups; checked ${doc.checked}).</p>
      <div data-enc-bar>${renderPillarFilterBar(pillars, activeGroup, { totalCount, placeholder: "Filter ATC code (A–V), organ system, or medicine name…" })}</div>
      <div data-enc-sections>${renderCards()}</div>
      <p class="muted small">Source: <a href="${doc.url}" target="_blank" rel="noopener">${doc.source}</a>. ★ = on WHO Model List of Essential Medicines.</p>
    `,
    mount(root) {
      const secHost = root.querySelector("[data-enc-sections]");
      const inp = root.querySelector("[data-enc-search]");
      if (inp && searchQuery) inp.value = searchQuery;
      const redraw = () => {
        root.querySelectorAll("[data-enc-pillar]").forEach((btn) => {
          btn.setAttribute("aria-pressed", btn.dataset.encPillar === activeGroup ? "true" : "false");
        });
        const sel = root.querySelector("[data-enc-pillar-select]");
        if (sel && sel.value !== activeGroup) sel.value = activeGroup;
        if (secHost) secHost.innerHTML = String(renderCards());
      };
      return attachEncyclopediaControls(root, {
        onPillar(id) {
          activeGroup = id || "all";
          redraw();
        },
        onSearch(val) {
          searchQuery = val || "";
          redraw();
        },
      });
    },
  };
}
'''


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    path = repo_root / "site" / "js" / "atc_classes.js"
    if not path.is_file():
        return {"site/js/atc_classes.js": "missing"}
    src = path.read_text(encoding="utf-8")
    if "renderPillarFilterBar" in src and "attachEncyclopediaControls" in src:
        return {"site/js/atc_classes.js": "unchanged"}
    path.write_text(ATC_CLASSES_COMPACT_JS, encoding="utf-8")
    return {"site/js/atc_classes.js": "updated"}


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
            '    checked: "2026-11-30", tagged_drugs: 1, level2_subgroups: 1,\n'
            '    source: "WHO ATC", url: "https://atcddd.fhi.no/atc_ddd_index/",\n'
            '    groups: [{ code: "C", name: "Cardiovascular system", count: 1, eml_count: 1, subgroups: [{ code: "C09", count: 1, drugs: [{ id: "lisinopril", name: "Lisinopril", eml: true }] }] }],\n'
            '  };\n'
            '}\n',
            encoding="utf-8",
        )
        (js_dir / "encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar(p, a, o) { return html`<div class="pbp-enc-controls">${o.placeholder}</div>`; }\n'
            'export function renderCompactEntryCard(e) { return html`<details class="pbp-enc-card" ${e.open ? "open" : ""}><summary>${e.title}: ${e.teaser}</summary>${e.bodyHtml}</details>`; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n',
            encoding="utf-8",
        )
        (js_dir / "atc_classes.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\nexport async function atcClassesPage() { return { title: "ATC", body: "" }; }\n',
            encoding="utf-8",
        )

        res1 = apply_patch(root)
        assert res1 == {"site/js/atc_classes.js": "updated"}, res1
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        assert res2 == {"site/js/atc_classes.js": "unchanged"}, res2

        subprocess.run(["node", "--check", str(js_dir / "atc_classes.js")], check=True)

        node_test = """
import assert from "node:assert/strict";
import { atcClassesPage } from "./site/js/atc_classes.js";

const res = await atcClassesPage(new URLSearchParams("group=C"));
assert.equal(typeof res.mount, "function");
assert.ok(res.body.includes("pbp-enc-controls"));
assert.ok(res.body.includes("Lisinopril"));
assert.ok(res.body.includes("★"));
console.log("NODE_V61E_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_V61E_OK" in proc.stdout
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
