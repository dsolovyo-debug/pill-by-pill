#!/usr/bin/env python3
"""Pill by Pill Batch Integrator: Apply & verify all thirteen 2026-11-30 encyclopedia
compactification patches in one deterministic, idempotent pass.

Patches executed in order:
  1. 2026-11-30_encyclopedia_compact_sr_only_and_teaser_fix_patch.py  (.sr-only CSS + makeTeaser + 12 v6.2m-x modules)
  2. 2026-11-30_v62k_v62l_encyclopedia_compact_wiring_patch.py       (pfdd_coa_expanded_access.js, continuous_pat_ai_mfg.js)
  3. 2026-11-30_v61h_v61i_encyclopedia_compact_wiring_patch.py       (pathways.js, trials.js)
  4. 2026-11-30_v61j_to_v61l_encyclopedia_compact_wiring_patch.py    (adme.js, safety.js, ip_patents.js)
  5. 2026-11-30_v61m_v61n_encyclopedia_compact_wiring_patch.py       (sterile_mfg.js, global_reg_hta.js)
  6. 2026-11-30_v61o_to_v61q_encyclopedia_compact_wiring_patch.py    (cdx.js, rwe.js, supply_chain.js)
  7. 2026-11-30_v61r_to_v61t_encyclopedia_compact_wiring_patch.py    (biologics_cgt.js, vaccines.js, orphan.js)
  8. 2026-11-30_v61u_to_v61w_encyclopedia_compact_wiring_patch.py    (digital_health.js, otc_compounding.js, promotion_transparency.js)
  9. 2026-11-30_v61x_to_v61z_encyclopedia_compact_wiring_patch.py    (controlled_substances.js, pricing_access.js, special_populations.js)

Usage:
  python3 2026-11-30_apply_all_encyclopedia_compact_20261130_batch.py --selftest
  python3 2026-11-30_apply_all_encyclopedia_compact_20261130_batch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import shutil
import subprocess
import tempfile

PATCH_ORDER = [
    "2026-11-30_encyclopedia_compact_sr_only_and_teaser_fix_patch.py",
    "2026-11-30_v62k_v62l_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61h_v61i_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61j_to_v61l_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61m_v61n_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61o_to_v61q_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61r_to_v61t_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61u_to_v61w_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61x_to_v61z_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v61b_glossary_and_ich_compact_wiring_patch.py",
    "2026-11-30_v61e_atc_classes_compact_wiring_patch.py",
    "2026-11-30_v62a_to_v62e_encyclopedia_compact_wiring_patch.py",
    "2026-11-30_v62f_to_v62j_encyclopedia_compact_wiring_patch.py",
]


def _load_patch_module(path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load patch module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def apply_batch(repo_root: pathlib.Path, patches_dir: pathlib.Path, check_node: bool = True) -> dict[str, str]:
    summary: dict[str, str] = {}
    for fname in PATCH_ORDER:
        p = patches_dir / fname
        if not p.is_file():
            raise FileNotFoundError(f"Required patch script not found: {p}")
        mod = _load_patch_module(p)
        res = mod.apply_patch(repo_root)
        for target, status in res.items():
            if status == "no_match":
                raise RuntimeError(f"{fname} reported no_match on {target}")
            summary[target] = status

    # Ensure site/js/encyclopedia_compact.js stays in sync with .github/site-fixes/js/encyclopedia_compact.js
    gh_js = repo_root / ".github" / "site-fixes" / "js" / "encyclopedia_compact.js"
    site_js = repo_root / "site" / "js" / "encyclopedia_compact.js"
    if gh_js.is_file() and (repo_root / "site" / "js").is_dir():
        gh_txt = gh_js.read_text(encoding="utf-8")
        if not site_js.is_file() or site_js.read_text(encoding="utf-8") != gh_txt:
            site_js.write_text(gh_txt, encoding="utf-8")
            summary["site/js/encyclopedia_compact.js (synced)"] = "updated"

    if check_node and shutil.which("node"):
        pkg = repo_root / "package.json"
        created_pkg = False
        if not pkg.exists():
            pkg.write_text('{"type":"module"}\n', encoding="utf-8")
            created_pkg = True
        try:
            for target, status in summary.items():
                rel = target.split(" ")[0]
                if rel.endswith(".js") and status != "missing":
                    js_path = repo_root / rel
                    if js_path.is_file():
                        subprocess.run(["node", "--check", str(js_path)], check=True)
        finally:
            if created_pkg and pkg.exists():
                pkg.unlink()

    return summary


def selftest(patches_dir: pathlib.Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / ".github/site-fixes/css").mkdir(parents=True)
        (root / ".github/site-fixes/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/js").mkdir(parents=True)
        (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")

        # CSS + encyclopedia_compact.js fixtures
        for css_rel in [
            ".github/site-fixes/css/encyclopedia_compact.css",
            "site/css/reference.css",
            "site/css/explore.css",
        ]:
            (root / css_rel).write_text(
                "/* pbp-encyclopedia-compact-v1:start */\n.pbp-enc-card { border: 1px solid #ccc; }\n/* pbp-encyclopedia-compact-v1:end */\n",
                encoding="utf-8",
            )
        (root / ".github/site-fixes/js/encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\nexport function renderCompactEntryCard(e) { return html`<div>${e.title}</div>`; }\n',
            encoding="utf-8",
        )
        (root / "site/js/encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\nexport function renderCompactEntryCard(e) { return html`<div>${e.title}</div>`; }\n',
            encoding="utf-8",
        )
        (root / "site/js/ui.js").write_text("export function html(s, ...v) { return String.raw(s, ...v); }\n", encoding="utf-8")

        # 12 v6.2m-x fixtures
        v62_mods = [
            "midd_pharmacometrics.js", "analytical_usp_q12.js", "nonclinical_nams.js", "babe_bcs_nti.js",
            "labeling_spl_rems.js", "inspections_483_recalls.js", "discovery_sbdd_protacs.js", "packaging_el_dscsa.js",
            "user_fees_prv.js", "pv_faers_sentinel.js", "microbiology_sterility.js", "dmepa_med_errors.js",
        ]
        for mod in v62_mods:
            (root / "site/js" / mod).write_text(
                'export function render(t) {\n  const firstSentence = t.split(/(?<=\\.)\\s+/)[0] || t;\n  return firstSentence;\n}\n',
                encoding="utf-8",
            )

        # 2 v6.2k-l + 12 SECTIONS-based v6.1 modules
        page_mods = [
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
        ]
        for fname, fn, svg in page_mods:
            (root / "site/js" / fname).write_text(
                'import { html } from "./ui.js";\nimport * as data from "./data.js";\nimport { page } from "./layout.js";\n'
                'const EXP_HOME = ["Home", "#/explore"];\nconst REF_HOME = ["Overview", "#/ref"];\n'
                'const SECTIONS = [["all", "All", null]];\n'
                f'function {svg}() {{ return html`<figure></figure>`; }}\n'
                f'export async function {fn}(query = new URLSearchParams(), env = "ref") {{ return {{ html: page({{ body: "" }}) }}; }}\n',
                encoding="utf-8",
            )

        # 7 { title, body } v6.1 modules
        title_mods = [
            ("pathways.js", "pathwaysPage", None, 'mode = "ref"'),
            ("trials.js", "trialsPage", "renderTrialFlowSvg", 'query, mode = "ref"'),
            ("adme.js", "admePage", "renderAdmeFlowSvg", 'query, mode = "ref"'),
            ("safety.js", "safetyPage", "renderSafetyLoopSvg", 'query, mode = "ref"'),
            ("ip_patents.js", "ipPatentsPage", "renderIpTimelineSvg", 'query, mode = "ref"'),
            ("sterile_mfg.js", "sterileMfgPage", "renderBioprocessSvg", 'query, mode = "ref"'),
            ("global_reg_hta.js", "globalRegHtaPage", "renderGlobalAccessSvg", 'query, mode = "ref"'),
            ("cdx.js", "cdxPage", "renderCdxCodevSvg", 'query, mode = "ref"'),
        ]
        for fname, fn, svg, sig in title_mods:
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

        # v61b_reference.js + atc_classes.js fixtures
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

        res1 = apply_batch(root, patches_dir, check_node=True)
        updated_count = sum(1 for v in res1.values() if v.startswith("updated"))
        assert updated_count >= 49, (updated_count, res1)

        # Second pass via CLI must be 100% unchanged
        assert main(["--apply", str(root), "--patches-dir", str(patches_dir)]) == 0
        res2 = apply_batch(root, patches_dir, check_node=True)
        non_unchanged = {k: v for k, v in res2.items() if v != "unchanged"}
        assert not non_unchanged, non_unchanged
        print(f"BATCH_SELFTEST_OK ({len(res2)} targets verified idempotent + ESM valid)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="Run full 45-module batch self-test")
    group.add_argument("--apply", metavar="REPO_DIR", help="Apply all 13 patches idempotently to REPO_DIR")
    parser.add_argument("--patches-dir", default=str(pathlib.Path(__file__).resolve().parent), help="Directory containing the 13 patch scripts")
    parser.add_argument("--no-node-check", action="store_true", help="Skip node --check validation")
    args = parser.parse_args(argv)

    patches_dir = pathlib.Path(args.patches_dir).resolve()
    if args.selftest:
        selftest(patches_dir)
        return 0

    repo_root = pathlib.Path(args.apply).resolve()
    res = apply_batch(repo_root, patches_dir, check_node=not args.no_node_check)
    for k, v in res.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
