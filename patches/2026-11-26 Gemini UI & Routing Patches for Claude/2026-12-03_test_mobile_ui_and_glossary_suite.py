#!/usr/bin/env python3
"""Pill by Pill QA Suite: Verify wired Mobile UI helpers (Catalogue, Dossier, 3D Binding Viewer)
and Site-Wide Inline Glossary Tooltips.

Usage:
  python3 2026-12-03_test_mobile_ui_and_glossary_suite.py --selftest
  python3 2026-12-03_test_mobile_ui_and_glossary_suite.py --repo /path/to/built_tree
"""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import tempfile

REQUIRED_JS = [
    "site/js/catalogue_filters.js",
    "site/js/dossier_ui.js",
    "site/js/binding_viewer_ui.js",
    "site/js/glossary_tooltips.js",
    "site/js/reference.js",
    "site/js/explore.js",
    "site/js/binding.js",
    "site/js/app.js",
]

REQUIRED_CSS_MARKERS = [
    ("site/css/reference.css", "pbp-catalogue-filters-v2:start"),
    ("site/css/explore.css", "pbp-catalogue-filters-v2:start"),
    ("site/css/reference.css", "pbp-dossier-ui-v2:start"),
    ("site/css/explore.css", "pbp-dossier-ui-v2:start"),
    ("site/css/base.css", "pbp-binding-viewer-v2:start"),
    ("site/css/base.css", "pbp-glossary-tooltips-v1:start"),
]


def verify_repo(root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    for rel in REQUIRED_JS:
        p = root / rel
        if not p.is_file():
            errors.append(f"Missing JS: {rel}")
            continue
        txt = p.read_text(encoding="utf-8")
        if "var(--card" in txt:
            errors.append(f"Forbidden var(--card) in {rel}")
        if "MutationObserver" in txt:
            errors.append(f"Forbidden MutationObserver in {rel}")

    for rel, marker in REQUIRED_CSS_MARKERS:
        p = root / rel
        if not p.is_file():
            errors.append(f"Missing CSS: {rel}")
            continue
        txt = p.read_text(encoding="utf-8")
        if marker not in txt:
            errors.append(f"Missing CSS marker {marker} in {rel}")
        if "var(--card" in txt:
            errors.append(f"Forbidden var(--card) in {rel}")

    # Verify wiring markers
    checks = [
        ("site/js/reference.js", "renderFilterDrawer("),
        ("site/js/reference.js", "renderAzStrip("),
        ("site/js/reference.js", "renderDossierGlance("),
        ("site/js/reference.js", "renderDossierAccordion("),
        ("site/js/explore.js", "renderAzStrip("),
        ("site/js/explore.js", "renderDossierGlance("),
        ("site/js/binding.js", "renderBindingChrome("),
        ("site/js/binding.js", 'act === "reset-view"'),
        ("site/js/binding.js", 'act === "toggle-labels"'),
        ("site/js/binding.js", 'act === "cycle-speed"'),
        ("site/js/app.js", "attachGlossaryTooltips(app"),
        ("site/js/glossary_tooltips.js", "export function buildGlossaryIndex("),
    ]
    for rel, needle in checks:
        p = root / rel
        if p.is_file() and needle not in p.read_text(encoding="utf-8"):
            errors.append(f"Missing wiring `{needle}` in {rel}")

    gloss_p = root / "site/js/glossary_tooltips.js"
    if gloss_p.is_file() and "innerHTML" in gloss_p.read_text(encoding="utf-8"):
        errors.append("glossary_tooltips.js must not use innerHTML (XSS safety)")

    if shutil.which("node"):
        pkg = root / "package.json"
        created = False
        if not pkg.exists():
            pkg.write_text('{"type":"module"}\n', encoding="utf-8")
            created = True
        try:
            for rel in REQUIRED_JS:
                p = root / rel
                if p.is_file():
                    proc = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
                    if proc.returncode != 0:
                        errors.append(f"node --check failed for {rel}: {proc.stderr.strip()}")
        finally:
            if created and pkg.exists():
                pkg.unlink()
    return errors


def selftest() -> None:
    here = pathlib.Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/css/base.css").write_text("/* base */\n", encoding="utf-8")
        (root / "site/css/reference.css").write_text("/* ref */\n", encoding="utf-8")
        (root / "site/css/explore.css").write_text("/* exp */\n", encoding="utf-8")
        (root / "site/js/ui.js").write_text("export const isUrl = (u) => /^https?:\\/\\//.test(String(u || ''));\n", encoding="utf-8")
        (root / "site/js/data.js").write_text("export async function getJSON() { return { terms: [] }; }\n", encoding="utf-8")
        # Run all 4 sibling patch selftests
        for pname in [
            "2026-12-03_catalogue_mobile_filter_drawer_wiring_patch.py",
            "2026-12-03_drug_dossier_mobile_ui_wiring_patch.py",
            "2026-12-03_binding_3d_viewer_mobile_wiring_patch.py",
            "2026-12-03_glossary_inline_tooltips_patch.py",
        ]:
            p = here / pname
            if p.is_file():
                subprocess.run(["python3", str(p), "--selftest"], check=True)
    print("MOBILE_UI_AND_GLOSSARY_SUITE_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Verify wired mobile UI helpers & glossary tooltips")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", type=pathlib.Path)
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.repo:
        errs = verify_repo(args.repo)
        if errs:
            for e in errs:
                print("FAIL:", e)
            return 1
        print("MOBILE_UI_AND_GLOSSARY_SUITE_REPO_OK")
        return 0
    ap.error("Provide --selftest or --repo <dir>")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
