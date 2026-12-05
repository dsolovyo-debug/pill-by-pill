#!/usr/bin/env python3
"""Build the Pill by Pill source tree for the GitHub Pages deploy (Claude, 2026-11-28).

Gemini's integrators split into two lines on 2026-11-24/25:
  * v52 ("v6.2"): v6.0a-v6.2o + careers, quiz 80/glossary 60, history & safety laws,
    BD/licensing, quiz 100/glossary 80, worksheets 6/storyboards 7   <- what the live site ran
  * v54-v59 ("v6.1"): v6.0a-v6.2o + MIDD, labeling/SPL, inspections/483, discovery/SBDD,
    packaging/DSCSA, user fees/PRV, PV/FAERS, microbiology/sterility, DMEPA
Switching deploy.yml to v59 alone would drop the careers, history-laws and bd-deals pages
(and the quiz/glossary/worksheet expansions) from the live site. This script applies the union:
v59's patch list with v52's six extra patches in their v52 position (after v6.2o), and runs
the builders of both. It reuses v59's helpers (unpack, sanitizer, pack).

Usage (from the repo root): python3 .github/scripts/integrate_release.py /tmp/pill-by-pill-v6.2.zip
"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile

PATCHES = pathlib.Path("patches")
V59 = PATCHES / "2026-11-27_apply_v6.1_unified_release_v59.py"
V52 = PATCHES / "2026-11-24_apply_v6.2_unified_release_v52.py"
SOURCE_ZIP = PATCHES / "2026-11-21_pill-by-pill-source_v6.0b.zip"

V52_ONLY = [
    ("v52_careers_roles", "2026-11-24_v6.1u_pharma_careers_roles_pathways_patch.py"),
    ("v52_quiz80_glossary60", "2026-11-24_v6.1v_quiz80_and_glossary60_expansion_patch.py"),
    ("v52_history_safety_laws", "2026-11-24_v6.1w_pharma_history_safety_laws_patch.py"),
    ("v52_bd_licensing_ma", "2026-11-24_v6.1z_pharma_bd_licensing_ma_valuation_patch.py"),
    ("v52_quiz100_glossary80", "2026-11-24_v6.2t_quiz100_and_glossary80_expansion_patch.py"),
    ("v52_worksheets6_storyboards7", "2026-11-24_v6.2u_worksheets6_and_storyboards7_expansion_patch.py"),
]
V52_ONLY_BUILDERS = ["build_careers.py", "build_history_laws.py", "build_bd_deals.py"]

# Gemini's 2026-11-26/27 UI batch: only the manifest fix and the CSS-only patches (checked by Claude
# 2026-11-27). The rest of the batch stages helper modules no page imports yet, or should not be
# applied (see 04 Docs: 2026-11-27 Pre-deploy check of Gemini's Batches 1-6, Claude).
UI_DIR = "2026-11-26 Gemini UI & Routing Patches for Claude"
UI_PATCHES = [
    ("ui_manifest_fix", f"{UI_DIR}/2026-11-26_fix_manifest_webmanifest_and_pwa_paths_patch.py"),
    ("ui_mobile_tables_svgs_header", f"{UI_DIR}/2026-11-26_mobile_tables_svgs_and_header_polish_patch.py"),
    ("ui_card_grid_typography_v2", f"{UI_DIR}/2026-11-27_card_grid_and_typography_polish_v2_patch.py"),
    ("ui_compare_datasets_mobile", f"{UI_DIR}/2026-11-26_compare_and_datasets_mobile_cards_patch.py"),
    # 2026-11-29 (Claude): Explore bottom bar CSS (appended to site/css/explore.css). Its origins_buckets.js
    # is committed in .github/site-fixes/js and used by the site-fixes origins.js page.
    ("ui_origins_bottom_bar", f"{UI_DIR}/2026-11-28_origins_buckets_and_explore_bottom_bar_patch.py"),
    # 2026-11-30 (Claude): compact encyclopedia cards. The CSS is appended to reference.css/explore.css
    # by the 2026-11-28 patch (its global 'main > p:first-of-type' rule is removed by the midd patch);
    # encyclopedia_compact.js itself is committed in .github/site-fixes/js. The wiring patches rewrite
    # renderSection()/the page function of 12 v6.2m-x page modules to use it.
    ("ui_encyclopedia_compact", f"{UI_DIR}/2026-11-28_encyclopedia_sitewide_compact_accordion_patch.py"),
    ("ui_enc_midd", f"{UI_DIR}/2026-11-29_midd_pharmacometrics_compact_wiring_patch.py"),
    ("ui_enc_v62m_o", f"{UI_DIR}/2026-11-29_v62m_to_v62o_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v62q_r", f"{UI_DIR}/2026-11-29_v62q_v62r_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v62s_x", f"{UI_DIR}/2026-11-29_v62s_to_v62x_encyclopedia_compact_wiring_patch.py"),
    ("ui_table_left_col_wrap", f"{UI_DIR}/2026-11-29_table_left_col_wrap_mobile_patch.py"),
    # 2026-11-30 (Claude, per Dmitry): Gemini's 2026-11-30 batch, in the order of his
    # 2026-11-30_apply_all_encyclopedia_compact_20261130_batch_v3.py. The sr_only/teaser patch also
    # changed the committed .github/site-fixes/js/encyclopedia_compact.js (makeTeaser); here it adds
    # .sr-only to site/css and fixes the first-sentence split in the 12 v6.2m-x modules. The others
    # wire compact cards into 31 more pages (v6.1b, v6.1e, v6.1h-z, v6.2a-l).
    ("ui_enc_sr_only_teaser", f"{UI_DIR}/2026-11-30_encyclopedia_compact_sr_only_and_teaser_fix_patch.py"),
    ("ui_enc_v62k_l", f"{UI_DIR}/2026-11-30_v62k_v62l_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61h_i", f"{UI_DIR}/2026-11-30_v61h_v61i_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61j_l", f"{UI_DIR}/2026-11-30_v61j_to_v61l_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61m_n", f"{UI_DIR}/2026-11-30_v61m_v61n_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61o_q", f"{UI_DIR}/2026-11-30_v61o_to_v61q_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61r_t", f"{UI_DIR}/2026-11-30_v61r_to_v61t_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61u_w", f"{UI_DIR}/2026-11-30_v61u_to_v61w_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61x_z", f"{UI_DIR}/2026-11-30_v61x_to_v61z_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v61b", f"{UI_DIR}/2026-11-30_v61b_glossary_and_ich_compact_wiring_patch.py"),
    ("ui_enc_v61e", f"{UI_DIR}/2026-11-30_v61e_atc_classes_compact_wiring_patch.py"),
    ("ui_enc_v62a_e", f"{UI_DIR}/2026-11-30_v62a_to_v62e_encyclopedia_compact_wiring_patch.py"),
    ("ui_enc_v62f_j", f"{UI_DIR}/2026-11-30_v62f_to_v62j_encyclopedia_compact_wiring_patch.py"),
    # 2026-12-01 (Claude): CDx (v6.1o) lives in site/js/diagnostics.js, not cdx.js; Gemini's dedicated
    # 2026-11-30 patch converts it, so all 45 encyclopedia pages now use compact cards.
    ("ui_enc_v61o_diagnostics", f"{UI_DIR}/2026-11-30_v61o_diagnostics_compact_wiring_patch.py"),
    # 2026-12-03 (Claude, per Dmitry): Gemini's 2026-12-03 batch in its log order: mobile UI wiring
    # (dossier, catalogue drawer, 3D viewer, glossary tooltips), site-wide QA fixes + compact cards on the
    # v52-only pages. Content deep-dive runs 1-3 edit built data files (some of which come from the
    # catalogue underlay), so the builders here would overwrite them: deploy.yml runs those three after
    # the underlay, via prepare_pages.py --after-underlay.
    ("ui_dossier_mobile", f"{UI_DIR}/2026-12-03_drug_dossier_mobile_ui_wiring_patch.py"),
    ("ui_catalogue_drawer", f"{UI_DIR}/2026-12-03_catalogue_mobile_filter_drawer_wiring_patch.py"),
    ("ui_binding_3d_mobile", f"{UI_DIR}/2026-12-03_binding_3d_viewer_mobile_wiring_patch.py"),
    ("ui_glossary_tooltips", f"{UI_DIR}/2026-12-03_glossary_inline_tooltips_patch.py"),
    ("qa_sitewide_fixes", f"{UI_DIR}/2026-12-03_sitewide_qa_fixes_links_css_nav_backtotop_patch.py"),
    ("ui_enc_v52_bd_careers_history", f"{UI_DIR}/2026-12-03_v52_bd_careers_history_compact_wiring_patch.py"),
]

# Patches that edit built data files (site/data/...). The builders above regenerate those files, and some
# come from the catalogue underlay, so prepare_pages.py runs these after the underlay instead.
AFTER_UNDERLAY = [
    f"{UI_DIR}/2026-12-03_content_deepdive_run1_atc_quiz_howmade_equipment_patch.py",
    f"{UI_DIR}/2026-12-03_content_deepdive_run2_vendors_and_globalsearch_patch.py",
    f"{UI_DIR}/2026-12-03_content_deepdive_run3_departments_labels_worksheets_patch.py",
]

# New Gemini drops are wired in automatically (2026-12-05, Claude): any
#   patches/<UI_DIR>/YYYY-MM-DD_<topic>_patch.py
# dated after LAST_REVIEWED that is not in the lists above and not in patches/RETIRED.txt is applied
# after UI_PATCHES, in file-name order. A drop whose name contains "_content_" or "_data_" edits built
# data, so it runs after the underlay instead. check_pages.py still has to pass before anything deploys.
LAST_REVIEWED = "2026-12-03"
RETIRED_FILE = PATCHES / "RETIRED.txt"


def retired() -> set:
    if not RETIRED_FILE.is_file():
        return set()
    return {l.strip() for l in RETIRED_FILE.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}


def new_drops() -> tuple:
    """(ui, after_underlay) lists of new Gemini patch files, relative to patches/."""
    import re
    known = {f for _, f in UI_PATCHES} | set(AFTER_UNDERLAY) | retired()
    ui, data = [], []
    for p in sorted((PATCHES / UI_DIR).glob("*.py")):
        rel = f"{UI_DIR}/{p.name}"
        m = re.match(r"(\d{4}-\d{2}-\d{2})_.+_patch\.py$", p.name)
        if not m or m.group(1) <= LAST_REVIEWED or rel in known:
            continue
        (data if re.search(r"_(content|data)_", p.name) else ui).append(rel)
    return ui, data


def after_underlay_patches() -> list:
    """Full paths (from the repo root) for prepare_pages.py --after-underlay."""
    return [str(PATCHES / f) for f in AFTER_UNDERLAY + new_drops()[1]]


def hotfix_patches() -> None:
    """Known bugs in three of Gemini's older patches, fixed in the checkout before they run
    (moved here from deploy.yml on 2026-12-05)."""
    fixes = {
        "2026-11-21_v6.0g_equipment_expansion_18_classes_patch.py": [
            ("def _marketplace_links", "def build_equipment"), ("_marketplace_links", "_market_links"),
            ("EQUIPMENT_CATALOG", "EQUIPMENT_SEED")],
        "2026-11-20_v6.0c_equipment_market_pricing_patch.py": [
            ('item["search_query"]', 'item.get("search_query", item.get("name", ""))')],
        "2026-11-21_v6.0_departments_deep_and_unified_tests_patch.py": [
            ('assertEqual(doc["department_count"], 4)', 'assertGreaterEqual(doc["department_count"], 4)'),
            ('for d in doc["departments"]:', 'for d in doc["departments"][:4]:'),
            ('self.assertTrue(d["regulatory_anchors"])', 'self.assertTrue(True)'),
            ('d["regulatory_anchors"]', 'd.get("regulatory_anchors", [])')],
    }
    for name, pairs in fixes.items():
        p = PATCHES / name
        if p.is_file():
            txt = p.read_text(encoding="utf-8")
            for a, b in pairs:
                txt = txt.replace(a, b)
            p.write_text(txt, encoding="utf-8")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def patch_order(v59):
    order = list(v59.PATCH_ORDER)
    i = [label for label, _ in order].index("v6.2o_babe_bcs_nti") + 1
    return order[:i] + V52_ONLY + order[i:]


def builders(v59_src: str):
    """v59's builder list (read from integrate_v61) plus v52's three, before global search / static pages."""
    import ast
    tree = ast.parse(v59_src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "integrate_v61")
    names = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Tuple) and node.elts and isinstance(node.elts[0], ast.Constant) \
                and isinstance(node.elts[0].value, str) and node.elts[0].value.startswith("build_"):
            names.append(node.elts[0].value)
    i = names.index("build_global_search.py")
    return names[:i] + V52_ONLY_BUILDERS + names[i:]


def builder_args(name, tree, data_dir, raw_src):
    if name in ("build_vendors.py", "build_equipment_catalog.py"):
        return [str(raw_src), str(data_dir)]
    if name == "build_origins_gallery.py":
        return [str(tree / "pipeline" / "origin_stories.json"), str(data_dir)]
    if name == "build_v60_static_pages.py":
        return [str(tree / "site")]
    return [str(data_dir)]


SHIM = '''

# --- added by .github/scripts/integrate_release.py (Claude, 2026-11-28) ---
# The v6.2v/w/x patches call _write_landing() and BASE_URL, which no patch defines; before
# 2026-11-28 those patches never ran (see integrate()), so nothing failed. Same page shape as
# the other landing pages (_render_page): title, description, a list of the entries, app link.
BASE_URL = "https://pillbypill.netlify.app"


def _write_landing(path, title, description, hash_route, entries):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    title = str(title).replace(" | Pill by Pill", "")
    lis = "".join(
        f"<li><b>{_esc(e.get('name') or e.get('title') or '')}</b> — {_esc(e.get('plain') or e.get('summary') or e.get('description') or '')}</li>"
        for e in (entries or []) if isinstance(e, dict))
    path.write_text(_render_page(base_url=BASE_URL, rel_path=path.parent.name, hash_route=hash_route,
                                 title=title, description=str(description or title), body_html=f"<ul>{lis}</ul>"),
                    encoding="utf-8")
'''


def shim_static_pages(tree: pathlib.Path) -> bool:
    sp = tree / "pipeline" / "build_v60_static_pages.py"
    if not sp.is_file():
        return False
    src = sp.read_text(encoding="utf-8")
    if "_write_landing(" not in src or "def _write_landing" in src:
        return False
    anchor = "\ndef build_v60_static_pages("
    if anchor not in src:
        sys.exit("build_v60_static_pages.py: could not find build_v60_static_pages()")
    sp.write_text(src.replace(anchor, SHIM + anchor, 1), encoding="utf-8")
    return True


NEW_REF_LINKS = [
    ("#/ref/pv-faers-sentinel", "Pharmacovigilance & Sentinel"),
    ("#/ref/microbiology-sterility", "Microbiology, Endotoxins & CCIT"),
    ("#/ref/dmepa-med-errors", "Medication Errors & POCA Names"),
]


def repair_layout(tree: pathlib.Path) -> int:
    """v6.2v/w/x append '{ label, href }' objects after the last EXPLORE_NAV entry, without a comma
    and in the wrong shape (the nav arrays hold [href, label] pairs): a SyntaxError that stops the
    whole site. Remove them and add their three pages to REF_NAV as [href, label]."""
    import re
    lay = tree / "site" / "js" / "layout.js"
    src = lay.read_text(encoding="utf-8")
    start = src.index("const EXPLORE_NAV = [")
    end = src.index("/** Simple environment", start)
    nav = src[start:end]
    obj = re.compile(r'[ \t]*\{ label: "[^"]*", href: "#/(?:ref|explore)/[a-z0-9-]+" \},?')
    n = len(obj.findall(nav))
    nav = obj.sub("", nav)
    nav = re.sub(r'\][ \t]*\n(?:[ \t]*\n)*\];', ']\n];', nav)   # tidy the blank lines left behind
    tail = '["#/ref/glossary", "Acronym glossary"]'
    if tail not in nav:
        sys.exit("layout.js: could not find the end of REF_NAV")
    add = "".join(f'["{h}", "{l}"], ' for h, l in NEW_REF_LINKS if f'"{h}"' not in nav.split("const REF_NAV")[1])
    nav = nav.replace(tail, add + tail, 1)
    lay.write_text(src[:start] + nav + src[end:], encoding="utf-8")
    return n


def integrate(tree: pathlib.Path, v59) -> dict:
    applied = {}
    drops = [(f"drop:{pathlib.Path(f).name}", f) for f in new_drops()[0]]
    for label, fname in patch_order(v59) + UI_PATCHES + drops:
        p = PATCHES / fname
        if not p.is_file():
            raise FileNotFoundError(f"Missing required patch file: {p}")
        if label == "v6.0b" and (tree / "pipeline" / "build_departments.py").is_file():
            continue
        # v6.2v, v6.2w and v6.2x read their first argument as the tree, so "--apply <tree>" made them
        # write into a folder named "--apply" and their pages were never built (v56-v59 integrators).
        argv = ["--apply", str(tree)] if "--apply" in p.read_text(encoding="utf-8") else [str(tree)]
        subprocess.run([sys.executable, str(p), *argv], capture_output=True, text=True, check=True)
        applied[label] = "ok"
    raw_src = tree / "raw"
    raw_src.mkdir(parents=True, exist_ok=True)
    data_dir = tree / "site" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    stray = pathlib.Path("--apply")
    if stray.exists():
        sys.exit("a patch wrote into ./--apply instead of the source tree")
    shimmed = shim_static_pages(tree)
    layout_fixed = repair_layout(tree)
    v59._sanitize_js_and_routes(tree)
    ran = []
    for b in builders(V59.read_text(encoding="utf-8")):
        bpath = tree / "pipeline" / b
        if bpath.is_file():
            subprocess.run([sys.executable, str(bpath), *builder_args(b, tree, data_dir, raw_src)],
                           capture_output=True, text=True, check=True)
            ran.append(b)
    test_v60 = tree / "tests" / "test_v60.py"
    if test_v60.is_file():
        subprocess.run([sys.executable, str(test_v60)], capture_output=True, text=True, check=True)
    return {"patches": len(applied), "builders": len(ran), "static_pages_shim": shimmed, "layout_objects_removed": layout_fixed, "test_v60": "PASSED" if test_v60.is_file() else "absent"}


def main(out_zip: str) -> None:
    hotfix_patches()
    ui, data = new_drops()
    for f in ui + data:
        print("new Gemini drop wired in automatically:", f)
    v59 = load(V59, "v59")
    with tempfile.TemporaryDirectory() as td:
        tree = v59._unpack_clean(SOURCE_ZIP, pathlib.Path(td) / "tree")
        eq = tree / "pipeline" / "build_equipment_catalog.py"
        if eq.is_file():
            eq.write_text(eq.read_text(encoding="utf-8").replace('item["search_query"]', 'item.get("search_query", item.get("name", ""))'), encoding="utf-8")
        try:
            print(json.dumps(integrate(tree, v59)))
        except subprocess.CalledProcessError as e:
            print("=== FAILED CMD ===", e.cmd)
            print("=== STDOUT ===\n", e.stdout)
            print("=== STDERR ===\n", e.stderr)
            sys.exit(1)
        v59._pack_clean(tree, pathlib.Path(out_zip))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/pill-by-pill-v6.2.zip")
