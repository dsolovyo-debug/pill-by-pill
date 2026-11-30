#!/usr/bin/env python3
"""Pill by Pill Fix-Up Patch: Wrap Left-Column Table Headers & Cells on Mobile.

Why (from Dmitry's 2026-11-29 05:52 ET phone screenshot of Core Technical Workflows):
  Left-column table cells (`th:first-child`, `td:first-child`) are not wrapping on mobile,
  causing long labels like "METHOD DEVELOPMENT & FORCED DEGRADATION" to span the entire
  390px viewport, clip at the edges, and push the right-hand description column off-screen.

Fix:
  Pure CSS (zero MutationObserver, zero `var(--card)`, no `deploy.yml` edits):
    1. Stages `.github/site-fixes/css/table_left_col_wrap.css` and idempotently appends it
       to `site/css/reference.css` and `site/css/explore.css` when present.
    2. Forces `white-space: normal`, `overflow-wrap: anywhere`, and a balanced `max-width`
       on `main table th:first-child` and `main table td:first-child` so both columns stay
       readable on mobile without excessive row height or horizontal clipping.

Usage:
  python3 2026-11-29_table_left_col_wrap_mobile_patch.py --selftest
  python3 2026-11-29_table_left_col_wrap_mobile_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import tempfile

MARKER_START = "/* pbp-table-left-col-wrap-v1:start */"
MARKER_END = "/* pbp-table-left-col-wrap-v1:end */"

CSS_BLOCK = f"""{MARKER_START}
/* Wrap left-column table labels so they don't eat the full mobile viewport */
main table th:first-child,
main table td:first-child {{
  white-space: normal !important;
  overflow-wrap: anywhere;
  word-break: break-word;
  vertical-align: top;
}}

@media (max-width: 640px) {{
  main table {{
    table-layout: auto;
    width: 100%;
  }}

  main table th:first-child,
  main table td:first-child {{
    min-width: 105px;
    max-width: 145px;
    width: 34%;
    font-size: 0.82rem;
    line-height: 1.3;
  }}

  main table th:not(:first-child),
  main table td:not(:first-child) {{
    white-space: normal;
    overflow-wrap: anywhere;
    min-width: 180px;
  }}
}}
{MARKER_END}
"""


def _upsert(raw: str) -> str:
    if MARKER_START in raw and MARKER_END in raw:
        return re.sub(
            re.escape(MARKER_START) + r"[\s\S]*?" + re.escape(MARKER_END),
            lambda _m: CSS_BLOCK.strip(),
            raw,
        )
    sep = "\n\n" if raw and not raw.endswith("\n\n") else ""
    return raw + sep + CSS_BLOCK


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []

    sf_css_dir = root / ".github" / "site-fixes" / "css"
    sf_css_dir.mkdir(parents=True, exist_ok=True)
    sf_css = sf_css_dir / "table_left_col_wrap.css"
    if not sf_css.is_file() or sf_css.read_text(encoding="utf-8") != CSS_BLOCK:
        sf_css.write_text(CSS_BLOCK, encoding="utf-8")
        changed.append(str(sf_css.relative_to(root)))

    site_dir = root / "site" if (root / "site").is_dir() else root
    for name in ("reference.css", "explore.css"):
        p = site_dir / "css" / name
        if p.is_file():
            raw = p.read_text(encoding="utf-8", errors="ignore")
            upd = _upsert(raw)
            if upd != raw:
                p.write_text(upd, encoding="utf-8")
                changed.append(str(p.relative_to(root)))

    return {"patched_files": sorted(set(changed)), "count": len(set(changed))}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        css_dir = root / "site" / "css"
        css_dir.mkdir(parents=True)
        (css_dir / "reference.css").write_text("body { margin: 0; }\n", encoding="utf-8")
        (css_dir / "explore.css").write_text("body { margin: 0; }\n", encoding="utf-8")

        rc1 = main(["--apply", str(root)])
        assert rc1 == 0
        css_txt = (root / ".github" / "site-fixes" / "css" / "table_left_col_wrap.css").read_text(encoding="utf-8")
        assert "white-space: normal" in css_txt and "var(--card" not in css_txt
        assert MARKER_START in (css_dir / "reference.css").read_text(encoding="utf-8")

        r2 = apply_patch(root)
        assert r2["count"] == 0, f"Not idempotent: {r2}"
        print("TABLE_LEFT_COL_WRAP_MOBILE_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wrap left-column table headers & cells on mobile")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo or site root")
    ap.add_argument("--selftest", action="store_true", help="Run built-in verification tests")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.apply:
        print(json.dumps(apply_patch(args.apply), indent=2))
        return 0
    ap.error("Provide --apply <dir> or --selftest")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
