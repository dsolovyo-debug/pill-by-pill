#!/usr/bin/env python3
"""Pill by Pill Fix-Up Patch: Add .sr-only CSS & Abbreviation-Safe Teaser Splitting.

Why (from Claude's 2026-11-30 00:28 ET review of commit daa1ca9):
  1. `encyclopedia_compact.js` renders `<span class="sr-only">Choose section</span>` and
     `<span class="sr-only">Filter topics</span>`, but neither `encyclopedia_compact.css`
     nor `site/css/reference.css` / `site/css/explore.css` defined `.sr-only`, leaving
     those labels visible on the page.
  2. The 12 wired encyclopedia modules split card teasers with `split(/(?<=\\.)\\s+/)[0]`,
     which cuts off mid-sentence at abbreviations like `e.g.`, `i.e.`, `U.S.`, `vs.`,
     `No.`, `Dr.`, `etc.`, `et al.`, or month abbreviations.

Fix:
  1. Idempotently inserts `.sr-only` into the `pbp-encyclopedia-compact-v1` CSS block in
     `.github/site-fixes/css/encyclopedia_compact.css`, `site/css/reference.css`, and
     `site/css/explore.css` (when present).
  2. Idempotently exports `makeTeaser(text, maxLen = 120)` from
     `.github/site-fixes/js/encyclopedia_compact.js` (and `site/js/encyclopedia_compact.js`
     if present).
  3. Idempotently replaces naive `split(/(?<=\\.)\\s+/)[0]` in the 12 wired encyclopedia
     modules with an abbreviation-safe sentence splitter.

Usage:
  python3 2026-11-30_encyclopedia_compact_sr_only_and_teaser_fix_patch.py --selftest
  python3 2026-11-30_encyclopedia_compact_sr_only_and_teaser_fix_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import tempfile

MARKER_START = "/* pbp-encyclopedia-compact-v1:start */"
MARKER_END = "/* pbp-encyclopedia-compact-v1:end */"

SR_ONLY_CSS = """.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}"""

ABBREV_SAFE_MAKE_TEASER_JS = """
const _TEASER_ABBREV_RE = /\\b(?:e\\.g|i\\.e|U\\.S(?:\\.C)?|U\\.K|C\\.F\\.R|F\\.D\\.A|vs|etc|et\\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\\./gi;

/**
 * Extract an abbreviation-safe first-sentence teaser capped at maxLen characters.
 * @param {string} text
 * @param {number} [maxLen=120]
 */
export function makeTeaser(text, maxLen = 120) {
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_TEASER_ABBREV_RE, (m) => m.replace(/\\./g, "\\u0000"));
  const first = (masked.split(/(?<=[.!?])\\s+/)[0] || masked).replace(/\\u0000/g, ".");
  return first.length > maxLen ? `${first.slice(0, maxLen - 3)}…` : first;
}
"""

WIRED_MODULES = [
    "site/js/midd_pharmacometrics.js",
    "site/js/analytical_usp_q12.js",
    "site/js/nonclinical_nams.js",
    "site/js/babe_bcs_nti.js",
    "site/js/labeling_spl_rems.js",
    "site/js/inspections_483_recalls.js",
    "site/js/discovery_sbdd_protacs.js",
    "site/js/packaging_el_dscsa.js",
    "site/js/user_fees_prv.js",
    "site/js/pv_faers_sentinel.js",
    "site/js/microbiology_sterility.js",
    "site/js/dmepa_med_errors.js",
]

NAIVE_SPLIT_RE = re.compile(
    r"(\b[A-Za-z_$][A-Za-z0-9_$]*)" + re.escape(".split(/(?<=\.)\s+/)[0]") + r"\s*\|\|\s*\1\b"
)


def _patch_css_file(path: pathlib.Path) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if re.search(r"(?m)^\s*\.sr-only\b", src):
        return "unchanged"

    if MARKER_START in src and MARKER_END in src:
        updated = src.replace(
            MARKER_START,
            f"{MARKER_START}\n{SR_ONLY_CSS}",
            1,
        )
    elif path.name == "encyclopedia_compact.css":
        updated = f"{SR_ONLY_CSS}\n\n{src}"
    else:
        return "no_marker"

    if updated != src:
        path.write_text(updated, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_encyclopedia_compact_js(path: pathlib.Path) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")
    if "export function makeTeaser(" in src:
        return "unchanged"
    updated = src.rstrip() + "\n" + ABBREV_SAFE_MAKE_TEASER_JS.lstrip("\n")
    path.write_text(updated, encoding="utf-8")
    return "updated"


def _patch_wired_module(path: pathlib.Path) -> str:
    if not path.exists():
        return "missing"
    src = path.read_text(encoding="utf-8")

    def _repl(match: re.Match[str]) -> str:
        var = match.group(1)
        return (
            f'({var}.replace(/\\b(?:e\\.g|i\\.e|U\\.S(?:\\.C)?|U\\.K|C\\.F\\.R|F\\.D\\.A|vs|etc|et\\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\\./gi, (m) => m.replace(/\\./g, "\\u0000")).split(/(?<=[.!?])\\s+/)[0].replace(/\\u0000/g, ".") || {var})'
        )

    updated, count = NAIVE_SPLIT_RE.subn(_repl, src)
    if count == 0:
        return "unchanged"
    path.write_text(updated, encoding="utf-8")
    return f"updated({count})"


def apply_patch(repo_root: pathlib.Path) -> dict[str, str]:
    results: dict[str, str] = {}

    for rel in [
        ".github/site-fixes/css/encyclopedia_compact.css",
        "site/css/reference.css",
        "site/css/explore.css",
    ]:
        results[rel] = _patch_css_file(repo_root / rel)

    for rel in [
        ".github/site-fixes/js/encyclopedia_compact.js",
        "site/js/encyclopedia_compact.js",
    ]:
        results[rel] = _patch_encyclopedia_compact_js(repo_root / rel)

    for rel in WIRED_MODULES:
        results[rel] = _patch_wired_module(repo_root / rel)

    return results


def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / ".github/site-fixes/css").mkdir(parents=True)
        (root / ".github/site-fixes/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/js").mkdir(parents=True)

        (root / ".github/site-fixes/css/encyclopedia_compact.css").write_text(
            f"{MARKER_START}\n.pbp-enc-card {{ border: 1px solid #ccc; }}\n{MARKER_END}\n",
            encoding="utf-8",
        )
        (root / "site/css/reference.css").write_text(
            f"body {{ margin: 0; }}\n{MARKER_START}\n.pbp-enc-card {{ margin: 0; }}\n{MARKER_END}\n",
            encoding="utf-8",
        )
        (root / "site/css/explore.css").write_text(
            f"body {{ margin: 0; }}\n{MARKER_START}\n.pbp-enc-card {{ margin: 0; }}\n{MARKER_END}\n",
            encoding="utf-8",
        )
        (root / "site/js/encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\nexport function renderCompactEntryCard(e) { return html`<div>${e.title}</div>`; }\n',
            encoding="utf-8",
        )
        (root / ".github/site-fixes/js/encyclopedia_compact.js").write_text(
            'import { html } from "./ui.js";\nexport function renderCompactEntryCard(e) { return html`<div>${e.title}</div>`; }\n',
            encoding="utf-8",
        )
        (root / "site/js/ui.js").write_text(
            "export function html(s, ...v) { return String.raw(s, ...v); }\n",
            encoding="utf-8",
        )

        for mod in WIRED_MODULES:
            (root / mod).write_text(
                'import { html } from "./ui.js";\n'
                'export function renderSection(items) {\n'
                '  return items.map((it) => {\n'
                '    const fullText = String(it.technical || "");\n'
                '    const firstSentence = fullText.split(/(?<=\\.)\\s+/)[0] || fullText;\n'
                '    const teaser = firstSentence.length > 120 ? `${firstSentence.slice(0, 117)}…` : firstSentence;\n'
                '    return html`<p>${teaser}</p>`;\n'
                '  });\n'
                '}\n',
                encoding="utf-8",
            )

        res1 = apply_patch(root)
        assert res1[".github/site-fixes/css/encyclopedia_compact.css"] == "updated", res1
        assert res1["site/css/reference.css"] == "updated", res1
        assert res1["site/css/explore.css"] == "updated", res1
        assert res1[".github/site-fixes/js/encyclopedia_compact.js"] == "updated", res1
        for mod in WIRED_MODULES:
            assert res1[mod] == "updated(1)", (mod, res1[mod])

        # Idempotency check via CLI main(["--apply", tmp]) twice
        assert main(["--apply", str(root)]) == 0
        res2 = apply_patch(root)
        for k, v in res2.items():
            if v != "missing":
                assert v == "unchanged", (k, v)

        # Verify abbreviation-safe teaser behavior & ESM syntax with Node
        node_test = """
import assert from "node:assert/strict";
import { makeTeaser } from "./site/js/encyclopedia_compact.js";
import { renderSection } from "./site/js/midd_pharmacometrics.js";

const sample = "Covers methods (e.g. PopPK, QSP, and PBPK) approved by the U.S. FDA in Jan. 2026. Second sentence here.";
const teaser = makeTeaser(sample);
assert.equal(teaser, "Covers methods (e.g. PopPK, QSP, and PBPK) approved by the U.S. FDA in Jan. 2026.");
const rendered = renderSection([{ technical: sample }]);
assert.ok(rendered[0].includes("Jan. 2026."), rendered[0]);
assert.ok(!rendered[0].includes("Second sentence"), rendered[0]);
console.log("NODE_TEASER_OK");
"""
        (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
        for js_file in [root / ".github/site-fixes/js/encyclopedia_compact.js", *[root / m for m in WIRED_MODULES]]:
            subprocess.run(["node", "--check", str(js_file)], check=True)
        proc = subprocess.run(["node", "--input-type=module", "-e", node_test], cwd=root, capture_output=True, text=True, check=True)
        assert "NODE_TEASER_OK" in proc.stdout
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
