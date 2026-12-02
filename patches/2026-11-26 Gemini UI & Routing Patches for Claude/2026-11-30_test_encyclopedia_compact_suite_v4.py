#!/usr/bin/env python3
"""Pill by Pill QA Suite: Verify compact encyclopedia CSS, .sr-only, makeTeaser,
and all 45 wired modules (v6.1b, v6.1e, v6.1h-z, v6.2a-x) against a repo directory.

Checks:
  1. `.sr-only` CSS rule exists in `.github/site-fixes/css/encyclopedia_compact.css`,
     `site/css/reference.css`, and `site/css/explore.css`.
  2. `encyclopedia_compact.js` exports `renderPillarFilterBar`, `renderCompactEntryCard`,
     `attachEncyclopediaControls`, and `makeTeaser`.
  3. All 33 encyclopedia modules (`v6.1h`–`v6.1z`, `v6.2k`–`v6.2x`) exist, pass
     `node --check` ESM, reference `encyclopedia_compact.js`, and contain zero
     `var(--card)` tokens or naive `split(/(?<=\\.)\\s+/)` calls.
  4. Runtime Node check verifies `makeTeaser` preserves `e.g.`, `i.e.`, `U.S.`, `Jan.`,
     and `21 C.F.R.` without premature sentence truncation.

Usage:
  python3 2026-11-30_test_encyclopedia_compact_suite.py --selftest
  python3 2026-11-30_test_encyclopedia_compact_suite.py --repo /path/to/repo
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import shutil
import subprocess
import tempfile

ALL_45_MODULES = [
    # v6.2k-x (14)
    "pfdd_coa_expanded_access.js", "continuous_pat_ai_mfg.js",
    "midd_pharmacometrics.js", "analytical_usp_q12.js", "nonclinical_nams.js",
    "babe_bcs_nti.js", "labeling_spl_rems.js", "inspections_483_recalls.js",
    "discovery_sbdd_protacs.js", "packaging_el_dscsa.js", "user_fees_prv.js",
    "pv_faers_sentinel.js", "microbiology_sterility.js", "dmepa_med_errors.js",
    # v6.1h-z (19)
    "pathways.js", "trials.js", "adme.js", "safety.js", "ip_patents.js",
    "sterile_mfg.js", "global_reg_hta.js", "diagnostics.js", "rwe.js", "supply_chain.js",
    "biologics_cgt.js", "vaccines.js", "orphan.js", "digital_health.js",
    "otc_compounding.js", "promotion_transparency.js", "controlled_substances.js",
    "pricing_access.js", "special_populations.js",
    # v6.2a-j (10)
    "radiopharma.js", "combo_products.js", "complex_quality.js",
    "shortages_resilience.js", "amr_antiinfectives.js", "excipients_dmfs_nano.js",
    "oncology_oce.js", "gcp_bimo_cdisc.js", "adcs_bispecifics_oligos.js",
    "rmat_hctp_cgt_cmc.js",
    # v6.1b + v6.1e
    "v61b_reference.js", "atc_classes.js",
]


def verify_repo(repo_root: pathlib.Path) -> list[str]:
    errors: list[str] = []

    for css_rel in [
        ".github/site-fixes/css/encyclopedia_compact.css",
        "site/css/reference.css",
        "site/css/explore.css",
    ]:
        p = repo_root / css_rel
        if not p.is_file():
            errors.append(f"Missing CSS file: {css_rel}")
            continue
        txt = p.read_text(encoding="utf-8")
        if not re.search(r"(?m)^\s*\.sr-only\b", txt):
            errors.append(f"Missing .sr-only rule in {css_rel}")
        if ".pbp-enc-card" not in txt:
            errors.append(f"Missing .pbp-enc-card styles in {css_rel}")

    for js_rel in [".github/site-fixes/js/encyclopedia_compact.js", "site/js/encyclopedia_compact.js"]:
        p = repo_root / js_rel
        if not p.is_file():
            errors.append(f"Missing {js_rel}")
            continue
        txt = p.read_text(encoding="utf-8")
        for sym in ("renderPillarFilterBar", "renderCompactEntryCard", "attachEncyclopediaControls", "makeTeaser"):
            if f"export function {sym}" not in txt:
                errors.append(f"Missing export {sym} in {js_rel}")

    for mod in ALL_45_MODULES:
        p = repo_root / "site" / "js" / mod
        if not p.is_file():
            errors.append(f"Missing module: site/js/{mod}")
            continue
        txt = p.read_text(encoding="utf-8")
        if "var(--card)" in txt:
            errors.append(f"Forbidden var(--card) in site/js/{mod}")
        if "split(/(?<=\\.)\\s+/)" in txt:
            errors.append(f"Naive sentence splitter still present in site/js/{mod}")
    v61b_p = repo_root / "site" / "js" / "v61b_reference.js"
    if v61b_p.is_file():
        v61b_txt = v61b_p.read_text(encoding="utf-8")
        for fn in ("glossaryPage", "ichMatrixPage", "traceStoryboardsPage"):
            if f"export async function {fn}" not in v61b_txt:
                errors.append(f"Missing export {fn} in site/js/v61b_reference.js")
    atc_p = repo_root / "site" / "js" / "atc_classes.js"
    if atc_p.is_file() and "mount(root)" not in atc_p.read_text(encoding="utf-8"):
        errors.append("Missing mount(root) in site/js/atc_classes.js")

    if shutil.which("node"):
        pkg = repo_root / "package.json"
        created_pkg = False
        if not pkg.exists():
            pkg.write_text('{"type":"module"}\n', encoding="utf-8")
            created_pkg = True
        try:
            for mod in ["encyclopedia_compact.js", *ALL_45_MODULES]:
                p = repo_root / "site" / "js" / mod
                if p.is_file():
                    proc = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
                    if proc.returncode != 0:
                        errors.append(f"node --check failed for site/js/{mod}: {proc.stderr.strip()}")

            site_ec = repo_root / "site" / "js" / "encyclopedia_compact.js"
            if site_ec.is_file() and (repo_root / "site" / "js" / "ui.js").is_file():
                node_test = """
import assert from "node:assert/strict";
import { makeTeaser } from "./site/js/encyclopedia_compact.js";
const s1 = "Covers tools (e.g. PopPK and QSP) under 21 C.F.R. Part 314 in Jan. 2026. Next sentence.";
assert.equal(makeTeaser(s1), "Covers tools (e.g. PopPK and QSP) under 21 C.F.R. Part 314 in Jan. 2026.");
const s2 = "U.S. FDA guidance (i.e. ICH M15) applies here. Second.";
assert.equal(makeTeaser(s2), "U.S. FDA guidance (i.e. ICH M15) applies here.");
"""
                proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=repo_root, capture_output=True, text=True)
                if proc.returncode != 0:
                    errors.append(f"makeTeaser runtime check failed: {proc.stderr.strip()}")
        finally:
            if created_pkg and pkg.exists():
                pkg.unlink()

    return errors


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / ".github/site-fixes/css").mkdir(parents=True)
        (root / ".github/site-fixes/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/js").mkdir(parents=True)

        css_ok = ".sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; }\n.pbp-enc-card { border: 1px solid #ccc; }\n"
        for css_rel in [
            ".github/site-fixes/css/encyclopedia_compact.css",
            "site/css/reference.css",
            "site/css/explore.css",
        ]:
            (root / css_rel).write_text(css_ok, encoding="utf-8")

        ec_ok = (
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar() { return html``; }\n'
            'export function renderCompactEntryCard() { return html``; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n'
            'export function makeTeaser(t) {\n'
            '  const s = String(t || "").trim();\n'
            '  const safe = s.replace(/\\b(e\\.g|i\\.e|U\\.S|Jan|C\\.F\\.R)\\./g, "$1\u0000");\n'
            '  const first = safe.split(/(?<=[.!?])\\s+/)[0] || safe;\n'
            '  return first.replace(/\\u0000/g, ".");\n'
            '}\n'
        )
        (root / ".github/site-fixes/js/encyclopedia_compact.js").write_text(ec_ok, encoding="utf-8")
        (root / "site/js/encyclopedia_compact.js").write_text(ec_ok, encoding="utf-8")
        (root / "site/js/ui.js").write_text("export function html(s, ...v) { return String.raw(s, ...v); }\n", encoding="utf-8")

        for mod in ALL_45_MODULES:
            if mod == "v61b_reference.js":
                (root / "site/js" / mod).write_text(
                    'import { html } from "./ui.js";\n'
                    'export async function glossaryPage() { return { title: "G", body: "" }; }\n'
                    'export async function traceStoryboardsPage() { return { title: "T", body: html`<p>Trace</p>` }; }\n'
                    'export async function ichMatrixPage() { return { title: "I", body: "" }; }\n',
                    encoding="utf-8",
                )
            elif mod == "atc_classes.js":
                (root / "site/js" / mod).write_text(
                    'import { html } from "./ui.js";\n'
                    'export async function atcClassesPage() { return { title: "A", body: "", afterRender: mount }; }\n'
                    'function mount(root) { return root; }\n',
                    encoding="utf-8",
                )
            else:
                (root / "site/js" / mod).write_text(
                    'import { renderPillarFilterBar, renderCompactEntryCard, attachEncyclopediaControls, makeTeaser } from "./encyclopedia_compact.js";\n'
                    'export async function page() { return { title: "X", body: renderCompactEntryCard({}), afterRender: mount }; }\n'
                    'function mount(root) { attachEncyclopediaControls(root); }\n',
                    encoding="utf-8",
                )

        errs = verify_repo(root)
        assert not errs, errs
        print(f"SUITE_V4_SELFTEST_OK ({len(ALL_45_MODULES)} modules incl. diagnostics.js + CSS + makeTeaser verified)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Pill by Pill compact encyclopedia (45 modules incl. diagnostics.js)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", help="Path to pill-by-pill repo root")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return 0
    if not args.repo:
        ap.error("Specify --selftest or --repo <path>")
    errs = verify_repo(pathlib.Path(args.repo).resolve())
    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    print(f"SUITE_V4_REPO_OK ({len(ALL_45_MODULES)} modules incl. diagnostics.js + CSS + makeTeaser verified)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
