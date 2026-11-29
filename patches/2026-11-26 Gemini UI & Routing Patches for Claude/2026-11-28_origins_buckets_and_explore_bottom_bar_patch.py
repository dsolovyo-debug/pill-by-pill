#!/usr/bin/env python3
"""Pill by Pill Fix-Up Patch: Origin Stories Umbrella Buckets & Clean Mobile Explore Bottom Bar.

Why (from Dmitry's 2026-11-28 22:02 ET phone screenshot of #/explore/origins):
  1. Origin Stories (`origins.js`) renders every unique raw `category` string from
     `origin_stories.json` (40+ hyper-specific strings like "Made by a soil bacterium
     (fermentation) (3)", "Antiviral prodrug (1)") as a giant wall of underlined middot
     links that fills the entire mobile viewport before any story appears.
  2. The mobile Explore bottom bar (`.x-nav`) overflows horizontally with 10+ wrapped
     multi-line links and a tall magenta pill for "Origin stories (75)" (stale count).

Fix:
  Stages clean, zero-MutationObserver ES modules & CSS under `.github/site-fixes/`:
    1. `.github/site-fixes/js/origins_buckets.js`:
       - `bucketOriginCategory(rawCategory)` maps any raw origin category string into
         6 clean umbrella buckets (Chemical & Rational Design, Fermentation & Microbes,
         Plants & Natural Products, Biologics & Engineered, Screening & Repurposing,
         Other) so filter chips fit in a single scrollable row.
       - `groupOriginStories(stories)` computes bucket counts and preserves each story's
         exact raw category for display inside its card.
    2. `.github/site-fixes/css/explore_bottom_bar_fix.css` (and idempotently appended to
       `site/css/explore.css` if present):
       - Constrains `.x-nav` on phones (<= 640px) to a crisp single-row bar with
         `white-space: nowrap`, clean active pill height, safe-area padding, and
         optional overflow hiding for secondary links once `explore_nav.js` is wired.

Usage:
  python3 2026-11-28_origins_buckets_and_explore_bottom_bar_patch.py --selftest
  python3 2026-11-28_origins_buckets_and_explore_bottom_bar_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ORIGINS_BUCKETS_JS = r"""// Roll up 40+ raw origin_stories.json category strings into 6 clean UI filter buckets.
// Wire into site/js/origins.js alongside origins_gallery_ui.js via prepare_pages.py.

export const ORIGIN_BUCKETS = [
  { id: "chemical", label: "Chemical & Rational Design" },
  { id: "microbes", label: "Fermentation & Microbes" },
  { id: "natural", label: "Plants & Natural Products" },
  { id: "biologics", label: "Biologics & Engineered" },
  { id: "screening", label: "Screening & Serendipity" },
  { id: "other", label: "Other" },
];

export function bucketOriginCategory(rawCategory) {
  const s = String(rawCategory || "").toLowerCase();
  if (!s) return "other";
  if (/(antibod|mab|genetically engineered|recombinant|biologic|peptide|oligonucleotide|sirna|mrna|car-t|cell therapy|gene therapy)/.test(s)) {
    return "biologics";
  }
  if (/(bacteri|mould|mold|fung|ferment|streptomyces|actinomycete|microb|soil)/.test(s)) {
    return "microbes";
  }
  if (/(plant|flower|tree|bark|venom|marine|animal|natural product|natural-product|semi-synthetic|alkaloid|botanical|purified from)/.test(s)) {
    return "natural";
  }
  if (/(accidental|serendip|repurpos|phenotypic|screening)/.test(s)) {
    return "screening";
  }
  if (/(chemical|medicinal chemistry|rational|receptor|structure-guided|covalent|enzyme inhibitor|prodrug|nucleoside|synthetic|synthesis)/.test(s)) {
    return "chemical";
  }
  return "other";
}

export function groupOriginStories(stories) {
  const list = Array.isArray(stories) ? stories : [];
  const counts = Object.fromEntries(ORIGIN_BUCKETS.map((b) => [b.id, 0]));
  const enriched = list.map((st) => {
    const bucket = bucketOriginCategory(st.category);
    counts[bucket] = (counts[bucket] || 0) + 1;
    return { ...st, bucket };
  });
  const categories = ORIGIN_BUCKETS
    .filter((b) => counts[b.id] > 0)
    .map((b) => ({ id: b.id, label: b.label, count: counts[b.id] }));
  return { stories: enriched, categories, total: enriched.length };
}
"""

MARKER_START = "/* pbp-explore-bottom-bar-fix-v1:start */"
MARKER_END = "/* pbp-explore-bottom-bar-fix-v1:end */"

EXPLORE_BOTTOM_BAR_CSS = f"""{MARKER_START}
/* Clean, single-row mobile Explore bottom bar (fixes multi-line wrapping & tall active pill) */
@media (max-width: 640px) {{
  .x-nav {{
    display: flex;
    flex-wrap: nowrap;
    align-items: center;
    gap: 4px;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    padding: 6px 10px max(8px, env(safe-area-inset-bottom, 8px));
    scrollbar-width: none;
  }}

  .x-nav::-webkit-scrollbar {{
    display: none;
  }}

  .x-nav a {{
    flex: 0 0 auto;
    white-space: nowrap;
    padding: 7px 12px;
    border-radius: 999px;
    font-size: 0.84rem;
    line-height: 1.2;
    min-height: 36px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}

  /* Keep primary Explore nav items crisp; hide overflow items once grouped drawer is active */
  .x-nav.x-nav-compact a:nth-child(n+6) {{
    display: none;
  }}
}}
{MARKER_END}
"""


def _upsert_css(raw: str) -> str:
    if MARKER_START in raw and MARKER_END in raw:
        return re.sub(
            re.escape(MARKER_START) + r"[\s\S]*?" + re.escape(MARKER_END),
            lambda _m: EXPLORE_BOTTOM_BAR_CSS.strip(),
            raw,
        )
    sep = "\n\n" if raw and not raw.endswith("\n\n") else ""
    return raw + sep + EXPLORE_BOTTOM_BAR_CSS


def apply_patch(root: pathlib.Path) -> dict:
    changed: list[str] = []

    js_dir = root / ".github" / "site-fixes" / "js"
    css_dir = root / ".github" / "site-fixes" / "css"
    js_dir.mkdir(parents=True, exist_ok=True)
    css_dir.mkdir(parents=True, exist_ok=True)

    js_path = js_dir / "origins_buckets.js"
    if not js_path.is_file() or js_path.read_text(encoding="utf-8") != ORIGINS_BUCKETS_JS:
        js_path.write_text(ORIGINS_BUCKETS_JS, encoding="utf-8")
        changed.append(str(js_path.relative_to(root)))

    css_path = css_dir / "explore_bottom_bar_fix.css"
    if not css_path.is_file() or css_path.read_text(encoding="utf-8") != EXPLORE_BOTTOM_BAR_CSS:
        css_path.write_text(EXPLORE_BOTTOM_BAR_CSS, encoding="utf-8")
        changed.append(str(css_path.relative_to(root)))

    site_dir = root / "site" if (root / "site").is_dir() else root
    explore_css = site_dir / "css" / "explore.css"
    if explore_css.is_file():
        raw = explore_css.read_text(encoding="utf-8", errors="ignore")
        upd = _upsert_css(raw)
        if upd != raw:
            explore_css.write_text(upd, encoding="utf-8")
            changed.append(str(explore_css.relative_to(root)))

    return {"patched_files": sorted(set(changed)), "count": len(set(changed))}


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site" / "css").mkdir(parents=True)
        (root / "site" / "css" / "explore.css").write_text("body { margin: 0; }\n", encoding="utf-8")

        # Run via CLI main() exactly as integrate_release.py invokes --apply <tree>
        rc1 = main(["--apply", str(root)])
        assert rc1 == 0
        js_txt = (root / ".github" / "site-fixes" / "js" / "origins_buckets.js").read_text(encoding="utf-8")
        css_txt = (root / "site" / "css" / "explore.css").read_text(encoding="utf-8")
        assert "bucketOriginCategory" in js_txt and "groupOriginStories" in js_txt
        assert "MutationObserver" not in js_txt
        assert "var(--card" not in css_txt and MARKER_START in css_txt

        # Verify idempotency
        r2 = apply_patch(root)
        assert r2["count"] == 0, f"Not idempotent: {r2}"
        print("ORIGINS_BUCKETS_AND_EXPLORE_BOTTOM_BAR_SELFTEST_PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Stage Origin Stories umbrella buckets & mobile Explore bottom-bar fix")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo root")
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
