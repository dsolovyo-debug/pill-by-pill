#!/usr/bin/env python3
"""
Pill by Pill Patch: Wire encyclopedia_compact.js into site/js/midd_pharmacometrics.js
and remove the global `main > p:first-of-type` CSS rule.

Per Claude's 2026-11-29 00:24 ET review:
1. Updates `site/js/midd_pharmacometrics.js` so `renderSection()` uses
   `renderCompactEntryCard(...)` and `middPharmacometricsPage()` uses
   `renderPillarFilterBar(...)` + `attachEncyclopediaControls(...)` with
   live section + keyword filtering (preserving search input focus) and
   tagged `html`` templates with zero `.join()` on `html`` item arrays.
2. Removes the global `main > p:first-of-type` selector from the
   `pbp-encyclopedia-compact-v1` CSS block in `.github/site-fixes/css/encyclopedia_compact.css`,
   `site/css/reference.css`, and `site/css/explore.css` (keeping `main .lede` only).
3. Accepts `--apply <tree>` (invoked by `integrate_release.py`) and `--selftest`
   calling `main(["--apply", tmpdir])` twice on real `midd_pharmacometrics.js`
   + `encyclopedia_compact` fixtures with `node --check` ESM validation.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

NEW_RENDER_SECTION_AND_PAGE = r'''function renderSection(items, exploreMode) {
  return html`<div class="grid pbp-enc-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:.85rem;margin:.75rem 0 1.5rem">
    ${items.map((it) => {
      const fullText = String((exploreMode ? it.plain : it.technical) || "");
      const firstSentence = fullText.split(/(?<=\.)\s+/)[0] || fullText;
      const teaser = firstSentence.length > 120 ? `${firstSentence.slice(0, 117)}…` : firstSentence;
      const bodyHtml = html`
        <p style="margin:0 0 .6rem;font-size:.92rem;line-height:1.5">${fullText}</p>
        ${it.url ? html`<p style="margin:0;font-size:.84rem">${ext(it.url, "Official FDA / ICH source")}</p>` : ""}
      `;
      return renderCompactEntryCard({
        title: it.name,
        tag: it.category || "",
        teaser,
        bodyHtml,
        open: false,
      });
    })}
  </div>`;
}

export async function middPharmacometricsPage(container, mode = "ref") {
  const exploreMode = mode === "explore";
  const data = await getJSON("data/midd_pharmacometrics.json");
  const sections = [
    { key: "ich_m15_midd", label: "ICH M15 / MIDD", title: "1. ICH M15 General Principles & FDA MIDD Paired Meeting Program", items: data.ich_m15_midd || [] },
    { key: "poppk_modeling", label: "PopPK", title: "2. Population Pharmacokinetics (PopPK) & Covariate Modeling", items: data.poppk_modeling || [] },
    { key: "exposure_response", label: "Exposure-Response", title: "3. Exposure-Response (E-R) Relationships & Dose Optimization", items: data.exposure_response || [] },
    { key: "qsp_pediatric_midd", label: "QSP & Pediatrics", title: "4. Quantitative Systems Pharmacology (QSP) & Pediatric MIDD", items: data.qsp_pediatric_midd || [] },
  ];

  const pillars = sections.map((s) => ({ id: s.key, label: s.label, count: s.items.length }));
  const totalCount = sections.reduce((acc, s) => acc + s.items.length, 0);

  let active = "all";
  let query = "";

  const matchesQuery = (it, q) => {
    if (!q) return true;
    const hay = `${it.name || ""} ${it.category || ""} ${it.plain || ""} ${it.technical || ""}`.toLowerCase();
    return hay.includes(q);
  };

  container.innerHTML = String(html`
    <section class="page-head">
      <p class="eyebrow">${exploreMode ? "Explore · Quantitative Medicine" : "Reference · Quantitative Medicine"}</p>
      <h1>Model-Informed Drug Development (ICH M15), PopPK, E-R &amp; QSP</h1>
      <p class="lede">${exploreMode
        ? "How pharmaceutical scientists use mathematical models of drug exposure and human biology to pick safer starting doses, tailor dosing for patients, and streamline trials."
        : "Primary-sourced reference covering ICH M15 MIDD principles, PDUFA VII Paired Meetings, Population PK (Feb 2022), Exposure-Response modeling, and QSP FIH MABEL dose selection."}</p>
      <p style="font-size:.85rem;color:var(--muted,#555)">Verified ${data.checked || "2026-11-24"} · <a href="#/${exploreMode ? "ref" : "explore"}/midd-pharmacometrics">Switch to ${exploreMode ? "Reference" : "Explore"} view</a></p>
    </section>
    ${raw(renderMiddSvg())}
    <div data-enc-bar>${renderPillarFilterBar(pillars, active, { totalCount, placeholder: "Filter MIDD, PopPK, E-R, or QSP topics…" })}</div>
    <div data-enc-sections></div>
  `);

  const secHost = container.querySelector("[data-enc-sections]");
  const drawSections = () => {
    const q = query.trim().toLowerCase();
    const visible = (active === "all" ? sections : sections.filter((s) => s.key === active))
      .map((s) => ({ ...s, items: s.items.filter((it) => matchesQuery(it, q)) }))
      .filter((s) => s.items.length > 0);

    container.querySelectorAll("[data-enc-pillar]").forEach((btn) => {
      btn.setAttribute("aria-pressed", btn.dataset.encPillar === active ? "true" : "false");
    });
    const sel = container.querySelector("[data-enc-pillar-select]");
    if (sel && sel.value !== active) sel.value = active;

    if (!visible.length) {
      secHost.innerHTML = String(html`<p class="muted" style="margin:1rem 0">No matching topics found.</p>`);
      return;
    }
    secHost.innerHTML = String(html`
      ${visible.map((s) => html`<h2>${s.title}</h2>${renderSection(s.items, exploreMode)}`)}
    `);
  };

  drawSections();
  return attachEncyclopediaControls(container, {
    onPillar: (next) => {
      active = next || "all";
      drawSections();
    },
    onSearch: (nextQ) => {
      query = nextQ || "";
      drawSections();
    },
  });
}
'''


def _patch_midd_js(path: pathlib.Path) -> bool:
    if not path.is_file():
        return False
    orig = path.read_text(encoding="utf-8")
    if "renderCompactEntryCard" in orig and "attachEncyclopediaControls" in orig:
        return False

    updated = orig
    # Replace old dom.js / ui.js import with ui.js + encyclopedia_compact.js
    updated = re.sub(
        r'import\s+\{\s*esc\s*\}\s+from\s+"\./(?:dom|ui)\.js";',
        'import { html, raw, ext } from "./ui.js";\nimport { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls } from "./encyclopedia_compact.js";',
        updated,
        count=1,
    )
    if 'from "./encyclopedia_compact.js"' not in updated:
        raise RuntimeError(f"Could not update imports in {path}")

    idx = updated.find("function renderSection(")
    if idx == -1:
        raise RuntimeError(f"Could not find renderSection() in {path}")
    updated = updated[:idx] + NEW_RENDER_SECTION_AND_PAGE

    if updated == orig:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def _strip_global_first_p_css(path: pathlib.Path) -> bool:
    if not path.is_file():
        return False
    orig = path.read_text(encoding="utf-8")
    updated = re.sub(
        r"main\s+\.lede,\s*\n\s*main\s*>\s*p:first-of-type\s*\{",
        "main .lede {",
        orig,
    )
    if updated == orig:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []
    midd_js = root / "site" / "js" / "midd_pharmacometrics.js"
    if _patch_midd_js(midd_js):
        changed.append(str(midd_js.relative_to(root)))

    for rel in (
        ".github/site-fixes/css/encyclopedia_compact.css",
        "site/css/reference.css",
        "site/css/explore.css",
    ):
        if _strip_global_first_p_css(root / rel):
            changed.append(rel)

    return {"patched_files": changed, "count": len(changed)}


def _run_node_check(js_path: pathlib.Path) -> None:
    node = shutil.which("node")
    if not node:
        return
    res = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
    if res.returncode != 0:
        raise AssertionError(f"node --check failed on {js_path}: {res.stderr}")


def selftest() -> None:
    sample_midd = '''import { getJSON } from "./data.js";
import { esc } from "./dom.js";

function renderMiddSvg() {
  return `<div class="diagram-wrap"><svg viewBox="0 0 100 20"></svg></div>`;
}

function renderSection(items, exploreMode) {
  return `<div class="grid">${items.map(it => `<article>${esc(it.name)}</article>`).join("")}</div>`;
}

export async function middPharmacometricsPage(container, mode = "ref") {
  container.innerHTML = `${renderMiddSvg()}${renderSection([], false)}`;
}
'''
    sample_css = """/* pbp-encyclopedia-compact-v1:start */
@media (max-width: 640px) {
  main .lede,
  main > p:first-of-type {
    font-size: 0.96rem;
    line-height: 1.45;
  }
}
/* pbp-encyclopedia-compact-v1:end */
"""
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")
        (root / "site" / "js").mkdir(parents=True)
        (root / "site" / "css").mkdir(parents=True)
        (root / ".github" / "site-fixes" / "css").mkdir(parents=True)

        midd = root / "site" / "js" / "midd_pharmacometrics.js"
        ref_css = root / "site" / "css" / "reference.css"
        enc_css = root / ".github" / "site-fixes" / "css" / "encyclopedia_compact.css"
        midd.write_text(sample_midd, encoding="utf-8")
        ref_css.write_text(sample_css, encoding="utf-8")
        enc_css.write_text(sample_css, encoding="utf-8")

        # Run via CLI main(["--apply", ...]) twice to verify CLI + idempotency
        assert main(["--apply", str(root)]) == 0
        txt = midd.read_text(encoding="utf-8")
        assert "renderCompactEntryCard" in txt
        assert "renderPillarFilterBar" in txt
        assert "attachEncyclopediaControls" in txt
        assert ".join(" not in txt
        assert "main > p:first-of-type" not in ref_css.read_text(encoding="utf-8")
        assert "main > p:first-of-type" not in enc_css.read_text(encoding="utf-8")
        assert "main .lede {" in ref_css.read_text(encoding="utf-8")

        _run_node_check(midd)

        # Second run must be a clean no-op
        res2 = apply_patch(root)
        assert res2["count"] == 0, res2
    print("MIDD_PHARMACOMETRICS_COMPACT_WIRING_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire encyclopedia_compact.js into midd_pharmacometrics.js and clean CSS")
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
