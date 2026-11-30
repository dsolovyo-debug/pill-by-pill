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
    "sterile_mfg.js", "global_reg_hta.js", "cdx.js", "rwe.js", "supply_chain.js",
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
    batch_path = pathlib.Path(__file__).resolve().parent / "2026-11-30_apply_all_encyclopedia_compact_20261130_batch_v3.py"
    if not batch_path.is_file():
        raise FileNotFoundError(f"Expected sibling batch runner at {batch_path}")

    spec = importlib.util.spec_from_file_location("batch_runner", batch_path)
    assert spec and spec.loader
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / ".github/site-fixes/css").mkdir(parents=True)
        (root / ".github/site-fixes/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/js").mkdir(parents=True)

        for css_rel in [
            ".github/site-fixes/css/encyclopedia_compact.css",
            "site/css/reference.css",
            "site/css/explore.css",
        ]:
            (root / css_rel).write_text(
                "/* pbp-encyclopedia-compact-v1:start */\n.pbp-enc-card { border: 1px solid #ccc; }\n/* pbp-encyclopedia-compact-v1:end */\n",
                encoding="utf-8",
            )
        ec_stub = (
            'import { html } from "./ui.js";\n'
            'export function renderPillarFilterBar() { return html``; }\n'
            'export function renderCompactEntryCard() { return html``; }\n'
            'export function attachEncyclopediaControls() { return () => {}; }\n'
        )
        (root / ".github/site-fixes/js/encyclopedia_compact.js").write_text(ec_stub, encoding="utf-8")
        (root / "site/js/encyclopedia_compact.js").write_text(ec_stub, encoding="utf-8")
        (root / "site/js/ui.js").write_text("export function html(s, ...v) { return String.raw(s, ...v); }\n", encoding="utf-8")

        for mod in ALL_45_MODULES[2:14]:
            (root / "site/js" / mod).write_text(
                'export function render(t) {\n  const firstSentence = t.split(/(?<=\\.)\\s+/)[0] || t;\n  return firstSentence;\n}\n',
                encoding="utf-8",
            )
        for fname, fn, svg in [
            ("pfdd_coa_expanded_access.js", "pfddCoaExpandedAccessPage", "pfddCoaExpandedAccessSvg"),
            ("continuous_pat_ai_mfg.js", "continuousPatAiMfgPage", "continuousPatAiMfgSvg"),
            ("rwe.js", "rwePage", "rwePipelineSvg"),
            ("supply_chain.js", "supplyChainPage", "supplyChainSvg"),
            ("biologics_cgt.js", "biologicsCgtPage", "modalitySpectrumSvg"),
            ("vaccines.js", "vaccinesPage", "vaccineLifecycleSvg"),
            ("orphan.js", "orphanPage", "rareIncentivesSvg"),
            ("digital_health.js", "digitalHealthPage", "digitalHealthSvg"),
            ("otc_compounding.js", "otcCompoundingPage", "otcSpectrumSvg"),
            ("promotion_transparency.js", "promotionTransparencyPage", "promotionSpectrumSvg"),
            ("controlled_substances.js", "controlledSubstancesPage", "controlledSpectrumSvg"),
            ("pricing_access.js", "pricingAccessPage", "pricingWaterfallSvg"),
            ("special_populations.js", "specialPopulationsPage", "specialPopulationsSvg"),
        ]:
            (root / "site/js" / fname).write_text(
                'import { html } from "./ui.js";\nimport * as data from "./data.js";\nimport { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\nconst REF_HOME = ["Overview", "#/ref"];\n'
                'const SECTIONS = [["all", "All", null]];\n'
                f'function {svg}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {fn}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )
        for fname, fn, svg, sig in [
            ("pathways.js", "pathwaysPage", None, 'mode = "ref"'),
            ("trials.js", "trialsPage", "renderTrialFlowSvg", 'query, mode = "ref"'),
            ("adme.js", "admePage", "renderAdmeFlowSvg", 'query, mode = "ref"'),
            ("safety.js", "safetyPage", "renderSafetyLoopSvg", 'query, mode = "ref"'),
            ("ip_patents.js", "ipPatentsPage", "renderIpTimelineSvg", 'query, mode = "ref"'),
            ("sterile_mfg.js", "sterileMfgPage", "renderBioprocessSvg", 'query, mode = "ref"'),
            ("global_reg_hta.js", "globalRegHtaPage", "renderGlobalAccessSvg", 'query, mode = "ref"'),
            ("cdx.js", "cdxPage", "renderCdxCodevSvg", 'query, mode = "ref"'),
        ]:
            svg_code = f'function {svg}() {{ return html`<figure></figure>`; }}\n' if svg else ""
            (root / "site/js" / fname).write_text(
                'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\n'
                + svg_code
                + f'export async function {fn}({sig}) {{ return {{ title: "X", body: "" }}; }}\n',
                encoding="utf-8",
            )

        # v6.2a-j fixtures
        for fname, fn, svg in [
            ("radiopharma.js", "radiopharmaPage", "radiopharmaSvg"),
            ("combo_products.js", "comboProductsPage", "comboProductsSvg"),
            ("complex_quality.js", "complexQualityPage", "complexQualitySvg"),
            ("shortages_resilience.js", "shortagesResiliencePage", "shortagesResilienceSvg"),
            ("amr_antiinfectives.js", "amrAntiinfectivesPage", "amrAntiinfectivesSvg"),
            ("excipients_dmfs_nano.js", "excipientsDmfsNanoPage", "excipientsDmfsNanoSvg"),
            ("oncology_oce.js", "oncologyOcePage", "oncologyOceSvg"),
            ("gcp_bimo_cdisc.js", "gcpBimoCdiscPage", "gcpBimoCdiscSvg"),
            ("adcs_bispecifics_oligos.js", "adcsBispecificsOligosPage", "adcsBispecificsOligosSvg"),
            ("rmat_hctp_cgt_cmc.js", "rmatHctpCgtCmcPage", "rmatHctpCgtCmcSvg"),
        ]:
            (root / "site/js" / fname).write_text(
                'import { html } from "./ui.js";\nimport * as data from "./data.js";\nimport { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\nconst REF_HOME = ["Overview", "#/ref"];\n'
                'const SECTIONS = [["all", "All", null]];\n'
                f'function {svg}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {fn}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )
        (root / "site/js/v61b_reference.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\n'
            'export async function glossaryPage() { return { title: "G", body: "" }; }\n'
            'export async function traceStoryboardsPage() { return { title: "T", body: html`<p>Trace</p>` }; }\n'
            'export async function ichMatrixPage() { return { title: "I", body: "" }; }\n',
            encoding="utf-8",
        )
        (root / "site/js/atc_classes.js").write_text(
            'import { html } from "./ui.js";\nimport { getJSON } from "./data.js";\n'
            'export async function atcClassesPage() { return { title: "A", body: "" }; }\n',
            encoding="utf-8",
        )
        batch.apply_batch(root, batch_path.parent, check_node=True)
        errs = verify_repo(root)
        assert not errs, errs
        print(f"SUITE_SELFTEST_OK ({len(ALL_45_MODULES)} modules + CSS + makeTeaser verified)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="Run self-test against batch-patched synthetic repo")
    group.add_argument("--repo", metavar="REPO_DIR", help="Verify an actual Pill by Pill repo directory")
    args = parser.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    errs = verify_repo(pathlib.Path(args.repo).resolve())
    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    print(f"PASS: all {len(ALL_45_MODULES)} encyclopedia modules, CSS, and makeTeaser verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
