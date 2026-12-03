#!/usr/bin/env python3
"""Pill by Pill Site-Wide QA Patch: Broken Links, --bg-alt Dark Mode, Explore Nav,
Print CSS, Quiz Topic/Length Picker & In-Place Replay, Teacher Hub Links, and Back-to-Top.

Fixes real defects found in a page-by-page site-wide audit (2026-12-03):
  1. Repairs all 9 broken internal hash links across JS & data/pipeline files:
     - #/ref/biologics-cgt -> #/ref/biologics (biologics_cgt.js, orphan.js, vaccines.js)
     - #/explore/biologics-cgt -> #/explore/biologics (biologics_cgt.js)
     - #/ref/ip-patents -> #/ref/ip (biologics_cgt.js)
     - #/explore/shortages -> #/explore/shortages-resilience (worksheets.json / build_worksheets.py)
     - #/ref/shortages -> #/ref/shortages-resilience (glossary.json / build_v61b_reference.py)
     - #/ref/amr -> #/ref/amr-antiinfectives (glossary.json / build_v61b_reference.py)
     - #/ref/combo-devices -> #/ref/combo-products (glossary.json / build_v61b_reference.py)
     - #/ref/otc -> #/ref/otc-compounding (glossary.json / build_v61b_reference.py)
     - #/ref/rare-pediatric -> #/ref/orphan (glossary.json / build_v61b_reference.py)
  2. Defines missing CSS variable `--bg-alt` (light & dark) used by 9 encyclopedia modules,
     plus `@media print` rules for Printable Teacher Worksheets and Back-to-Top button CSS.
  3. Adds the 3 newest v6.2x modules (pv-faers-sentinel, microbiology-sterility,
     dmepa-med-errors) to `EXPLORE_NAV` in `site/js/layout.js` so they appear on `#/explore/index`.
  4. Adds lightweight safe-area-aware floating Back-to-Top button (`site/js/back_to_top.js`)
     wired into `site/js/app.js` route lifecycle (zero MutationObserver).
  5. Upgrades `site/js/explore.js`:
     - `teach()`: adds direct links to Printable Worksheets (`#/explore/worksheets`) and
       100 Origin Stories (`#/explore/origins`).
     - `quizPage()`: adds Topic filter (All / History / Science / Pharma Operations) and
       Round length picker (10 / 20 / All), plus in-place Play Again (removes `location.reload()`).

Usage:
  python3 2026-12-03_sitewide_qa_fixes_links_css_nav_backtotop_patch.py --selftest
  python3 2026-12-03_sitewide_qa_fixes_links_css_nav_backtotop_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MARKER_START = "/* pbp-sitewide-qa-v1:start */"
MARKER_END = "/* pbp-sitewide-qa-v1:end */"

BACK_TO_TOP_JS = r"""// Lightweight, safe-area-aware floating Back-to-Top button for long mobile pages.
export function attachBackToTop() {
  if (typeof document === "undefined" || typeof window === "undefined") return () => {};
  let btn = document.querySelector(".pbp-top-btn");
  if (!btn) {
    btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pbp-top-btn no-print";
    btn.setAttribute("aria-label", "Back to top");
    btn.textContent = "↑ Top";
    btn.hidden = true;
    document.body.appendChild(btn);
  }
  const onScroll = () => {
    btn.hidden = (window.scrollY || document.documentElement.scrollTop || 0) < 450;
  };
  const onClick = () => {
    window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  btn.addEventListener("click", onClick);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  return () => {
    btn.removeEventListener("click", onClick);
    window.removeEventListener("scroll", onScroll);
    btn.hidden = true;
  };
}
"""

SITEWIDE_QA_CSS = f"""{MARKER_START}
:root {{
  --bg-alt: #eef1f7;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg-alt: #1d2538;
  }}
}}
.pbp-top-btn {{
  position: fixed;
  right: 14px;
  bottom: calc(68px + env(safe-area-inset-bottom, 0px));
  z-index: 30;
  min-height: 40px;
  padding: 6px 13px;
  border-radius: 999px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  color: var(--ink, #1b2440);
  font-size: 0.84rem;
  font-weight: 700;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.16);
  cursor: pointer;
}}
@media (min-width: 721px) {{
  .pbp-top-btn {{
    bottom: 20px;
  }}
}}
.pbp-quiz-controls {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  align-items: center;
  margin: 0 0 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line, #d9dee8);
}}
.pbp-quiz-controls label {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.88rem;
  font-weight: 700;
}}
.pbp-quiz-controls select {{
  min-height: 36px;
  padding: 4px 8px;
  border-radius: 8px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--bg, #f6f7fb);
  color: var(--ink, #1b2440);
}}
@media print {{
  .no-print,
  .r-top,
  .r-side,
  .x-top,
  .x-nav,
  .foot,
  .pbp-top-btn,
  .pbp-gloss-popover {{
    display: none !important;
  }}
  body {{
    background: #ffffff !important;
    color: #000000 !important;
  }}
  .worksheet-sheet {{
    border: 0 !important;
    padding: 0 !important;
  }}
}}
{MARKER_END}
"""

LINK_REGEX_REPLACEMENTS = [
    (re.compile(r"#/ref/biologics-cgt(?=[\"'?#]|$)"), "#/ref/biologics"),
    (re.compile(r"#/explore/biologics-cgt(?=[\"'?#]|$)"), "#/explore/biologics"),
    (re.compile(r"#/ref/ip-patents(?=[\"'?#]|$)"), "#/ref/ip"),
    (re.compile(r"#/explore/shortages(?=[\"'?#]|$)"), "#/explore/shortages-resilience"),
    (re.compile(r"#/ref/shortages(?=[\"'?#]|$)"), "#/ref/shortages-resilience"),
    (re.compile(r"#/ref/amr(?=[\"'?#]|$)"), "#/ref/amr-antiinfectives"),
    (re.compile(r"#/ref/combo-devices(?=[\"'?#]|$)"), "#/ref/combo-products"),
    (re.compile(r"#/ref/otc(?=[\"'?#]|$)"), "#/ref/otc-compounding"),
    (re.compile(r"#/ref/rare-pediatric(?=[\"'?#]|$)"), "#/ref/orphan"),
]

NEW_EXPLORE_LINKS = [
    ("#/explore/pv-faers-sentinel", "Pharmacovigilance & Sentinel"),
    ("#/explore/microbiology-sterility", "Microbiology & Sterility"),
    ("#/explore/dmepa-med-errors", "Medication Errors & Naming"),
]

QUIZ_PAGE_OLD = """export async function quizPage() {
  const all = await data.quiz();
  return {
    html: page({ trail: [HOME, ["Quiz"]], title: "Medicine detective quiz", lede: "Ten questions. Every answer comes with its source.",
      body: html`<div id="quiz" class="x-panel" aria-live="polite"></div>` }),
    mount(root) {
      const box = root.querySelector("#quiz");
      const round = [...all].sort(() => Math.random() - 0.5).slice(0, 10);
      let i = 0, score = 0;
      const ask = () => {
        if (i >= round.length) {
          const badge = BADGES.find(([min]) => score >= min)[1];
          const best = Math.max(score, Number(store.get("quizBest") || 0)); store.set("quizBest", String(best));
          box.innerHTML = html`<h2>${score} out of ${round.length}</h2><p class="big-number">${badge}</p><p class="muted">Your best so far: ${best}. Scores stay on this device only.</p>
            <p><button class="btn" id="again" type="button">Play again</button></p>`;
          box.querySelector("#again").addEventListener("click", () => { location.reload(); });
          return;
        }
        const q = round[i];
        const order = q.answers.map((_, k) => k).sort(() => Math.random() - 0.5);      // the right answer is not always first
        box.innerHTML = html`<p class="kicker">Question ${i + 1} of ${round.length}</p><h2>${q.q}</h2>
          <div class="answers">${order.map((k) => html`<button type="button" class="answer" data-k="${k}">${q.answers[k]}</button>`)}</div><div id="why"></div>`;
        box.querySelectorAll(".answer").forEach((b) => b.addEventListener("click", () => {
          const right = Number(b.dataset.k) === q.right;
          if (right) score++;
          box.querySelectorAll(".answer").forEach((x) => { x.disabled = true; x.classList.toggle("right", Number(x.dataset.k) === q.right); });
          if (!right) b.classList.add("wrong");
          box.querySelector("#why").innerHTML = html`<p><b>${right ? "Yes!" : "Not quite."}</b> ${q.why}</p>${sourceLine([{ label: q.source, url: q.url }])}
            <p><button class="btn" id="next" type="button">${i + 1 < round.length ? "Next question" : "See my score"}</button></p>`;
          box.querySelector("#next").addEventListener("click", () => { i++; ask(); });
          box.querySelector("#next").focus();
        }));
      };
      ask();
    },
  };
}"""

QUIZ_PAGE_NEW = """function classifyQuizTopic(q) {
  const txt = `${q.q || ""} ${q.why || ""}`.toLowerCase();
  if (/\\b(19\\d\\d|18\\d\\d|century|nobel|discovered|ancient|willow|mould|mold|fleming|kelsey|thalidomide|penicillin|salvarsan|elixir)\\b/.test(txt)) return "history";
  if (/\\b(fda|ema|pmda|cfr|cgmp|glp|gcp|anda|nda|bla|ind|dscsa|wac|rems|orphan|exclusiv|patent|cro|cdmo|phase\\s*[1-4]|recall|shortage)\\b/.test(txt)) return "operations";
  return "science";
}

export async function quizPage() {
  const all = await data.quiz();
  return {
    html: page({ trail: [HOME, ["Quiz"]], title: "Medicine detective quiz", lede: `${all.length} sourced questions. Pick a topic and round length—every answer comes with its source.`,
      body: html`<div class="x-panel">
        <div class="pbp-quiz-controls">
          <label>Topic <select id="quiz-topic">
            <option value="all">All topics (${all.length})</option>
            <option value="history">Discovery &amp; history</option>
            <option value="science">Molecules &amp; biology</option>
            <option value="operations">FDA, trials &amp; pharma ops</option>
          </select></label>
          <label>Round <select id="quiz-len">
            <option value="10" selected>Quick 10</option>
            <option value="20">Standard 20</option>
            <option value="all">All matching</option>
          </select></label>
        </div>
        <div id="quiz" aria-live="polite"></div>
      </div>` }),
    mount(root) {
      const box = root.querySelector("#quiz");
      const topicSel = root.querySelector("#quiz-topic");
      const lenSel = root.querySelector("#quiz-len");
      let round = [], i = 0, score = 0;

      const startRound = () => {
        const topic = topicSel ? topicSel.value : "all";
        const len = lenSel ? lenSel.value : "10";
        const pool = topic === "all" ? [...all] : all.filter((q) => classifyQuizTopic(q) === topic);
        const shuffled = (pool.length ? pool : [...all]).sort(() => Math.random() - 0.5);
        round = len === "all" ? shuffled : shuffled.slice(0, Number(len) || 10);
        i = 0; score = 0;
        ask();
      };

      const ask = () => {
        if (i >= round.length) {
          const pct = round.length ? Math.round((10 * score) / round.length) : 0;
          const badge = BADGES.find(([min]) => pct >= min)[1];
          const best = Math.max(score, Number(store.get("quizBest") || 0)); store.set("quizBest", String(best));
          box.innerHTML = html`<h2>${score} out of ${round.length}</h2><p class="big-number">${badge}</p><p class="muted">Your best so far: ${best}. Scores stay on this device only.</p>
            <p><button class="btn" id="again" type="button">Play again</button></p>`;
          box.querySelector("#again").addEventListener("click", startRound);
          return;
        }
        const q = round[i];
        const order = q.answers.map((_, k) => k).sort(() => Math.random() - 0.5);      // the right answer is not always first
        box.innerHTML = html`<p class="kicker">Question ${i + 1} of ${round.length} · Score: ${score}</p><h2>${q.q}</h2>
          <div class="answers">${order.map((k) => html`<button type="button" class="answer" data-k="${k}">${q.answers[k]}</button>`)}</div><div id="why"></div>`;
        box.querySelectorAll(".answer").forEach((b) => b.addEventListener("click", () => {
          const right = Number(b.dataset.k) === q.right;
          if (right) score++;
          box.querySelectorAll(".answer").forEach((x) => { x.disabled = true; x.classList.toggle("right", Number(x.dataset.k) === q.right); });
          if (!right) b.classList.add("wrong");
          box.querySelector("#why").innerHTML = html`<p><b>${right ? "Yes!" : "Not quite."}</b> ${q.why}</p>${sourceLine([{ label: q.source, url: q.url }])}
            <p><button class="btn" id="next" type="button">${i + 1 < round.length ? "Next question" : "See my score"}</button></p>`;
          box.querySelector("#next").addEventListener("click", () => { i++; ask(); });
          box.querySelector("#next").focus();
        }));
      };
      topicSel?.addEventListener("change", startRound);
      lenSel?.addEventListener("change", startRound);
      startRound();
    },
  };
}"""

TEACH_ITEM_OLD = '        <li><a href="#/explore/quiz"><b>Quiz</b></a>: ten questions a round, each answer explained and sourced.</li>'
TEACH_ITEM_NEW = (
    '        <li><a href="#/explore/worksheets"><b>Printable classroom worksheets</b></a>: 6 NGSS &amp; AP Biology worksheets with student write-in lines and a toggleable Teacher Answer Key.</li>\n'
    '        <li><a href="#/explore/origins"><b>100 medicine origin stories</b></a>: filterable by source (microbes, plants, venoms, rational design) with primary sources.</li>\n'
    '        <li><a href="#/explore/quiz"><b>Quiz</b></a>: pick a topic and round length, each answer explained and sourced.</li>'
)


def _replace_broken_links(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    targets = [
        "site/js/biologics_cgt.js",
        "site/js/orphan.js",
        "site/js/vaccines.js",
        "site/data/worksheets.json",
        "site/data/glossary.json",
        "pipeline/build_worksheets.py",
        "pipeline/build_v61b_reference.py",
    ]
    for rel in targets:
        p = root / rel
        if not p.is_file():
            continue
        src = p.read_text(encoding="utf-8")
        out = src
        for pat, repl in LINK_REGEX_REPLACEMENTS:
            out = pat.sub(repl, out)
        if out != src:
            p.write_text(out, encoding="utf-8")
            res[rel] = "updated"
        else:
            res[rel] = "unchanged"
    return res


def _upsert_css_block(path: pathlib.Path, block: str) -> str:
    if not path.is_file():
        return "missing"
    txt = path.read_text(encoding="utf-8")
    if MARKER_START in txt and MARKER_END in txt:
        updated = re.sub(
            re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END),
            lambda _: block.strip(),
            txt,
            flags=re.S,
        )
    else:
        updated = txt.rstrip() + "\n\n" + block.strip() + "\n"
    if updated != txt:
        path.write_text(updated, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_layout_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    m = re.search(r'(?:export\s+)?const EXPLORE_NAV\s*=\s*\[(.*?)\];', out, re.S)
    if not m:
        return "unchanged"
    block = m.group(0)
    missing = [(h, l) for h, l in NEW_EXPLORE_LINKS if f'"{h}"' not in block]
    if missing:
        add = ", " + ", ".join(f'["{h}", "{l}"]' for h, l in missing)
        new_block = re.sub(r'\s*\];$', add + '\n];', block)
        out = out[:m.start()] + new_block + out[m.end():]
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_app_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    imp = 'import { attachBackToTop } from "./back_to_top.js";\n'
    if "back_to_top.js" not in out:
        out = imp + out
    if "attachBackToTop()" not in out:
        anchor1 = '  const glossCleanup = attachGlossaryTooltips(app, view.env);'
        anchor2 = '  if (view.mount) state.cleanup = view.mount(app) || null;'
        if anchor1 in out:
            out = out.replace(
                anchor1 + '\n  state.cleanup = () => {\n    if (typeof viewCleanup === "function") viewCleanup();\n    if (typeof glossCleanup === "function") glossCleanup();\n  };',
                anchor1 + '\n  const topCleanup = attachBackToTop();\n  state.cleanup = () => {\n    if (typeof viewCleanup === "function") viewCleanup();\n    if (typeof glossCleanup === "function") glossCleanup();\n    if (typeof topCleanup === "function") topCleanup();\n  };',
                1,
            )
        elif anchor2 in out:
            out = out.replace(
                anchor2,
                '  const viewCleanup = view.mount ? view.mount(app) : null;\n  const topCleanup = attachBackToTop();\n  state.cleanup = () => {\n    if (typeof viewCleanup === "function") viewCleanup();\n    if (typeof topCleanup === "function") topCleanup();\n  };',
                1,
            )
        else:
            return "no_match"
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_explore_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    if "#/explore/worksheets" not in out and TEACH_ITEM_OLD in out:
        out = out.replace(TEACH_ITEM_OLD, TEACH_ITEM_NEW, 1)
    if "classifyQuizTopic(" not in out and QUIZ_PAGE_OLD in out:
        out = out.replace(QUIZ_PAGE_OLD, QUIZ_PAGE_NEW, 1)
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for rel in [".github/site-fixes/js/back_to_top.js", "site/js/back_to_top.js"]:
        p = root / rel
        if rel.startswith(".github/") or (root / "site" / "js").is_dir():
            p.parent.mkdir(parents=True, exist_ok=True)
            old = p.read_text(encoding="utf-8") if p.is_file() else None
            if old != BACK_TO_TOP_JS:
                p.write_text(BACK_TO_TOP_JS, encoding="utf-8")
                res[rel] = "updated"
            else:
                res[rel] = "unchanged"
    res["site/css/base.css"] = _upsert_css_block(root / "site/css/base.css", SITEWIDE_QA_CSS)
    res["site/js/layout.js"] = _patch_layout_js(root / "site/js/layout.js")
    res["site/js/app.js"] = _patch_app_js(root / "site/js/app.js")
    res["site/js/explore.js"] = _patch_explore_js(root / "site/js/explore.js")
    res.update(_replace_broken_links(root))
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/data").mkdir(parents=True)
        (root / "site/css/base.css").write_text(":root{--ink:#111}\n", encoding="utf-8")
        (root / "site/js/layout.js").write_text('const EXPLORE_NAV = [["#/explore", "Home"]];\n', encoding="utf-8")
        (root / "site/js/app.js").write_text('function route() {\n  if (view.mount) state.cleanup = view.mount(app) || null;\n}\n', encoding="utf-8")
        (root / "site/js/explore.js").write_text(TEACH_ITEM_OLD + "\n" + QUIZ_PAGE_OLD + "\n", encoding="utf-8")
        (root / "site/js/biologics_cgt.js").write_text('const a = "#/ref/biologics-cgt"; const b = "#/ref/ip-patents";\n', encoding="utf-8")
        (root / "site/data/glossary.json").write_text('{"terms":[{"link":"#/ref/amr"},{"link":"#/ref/otc"}]}\n', encoding="utf-8")
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        assert "#/ref/biologics-cgt" not in (root / "site/js/biologics_cgt.js").read_text(encoding="utf-8")
        assert "#/ref/amr-antiinfectives" in (root / "site/data/glossary.json").read_text(encoding="utf-8")
        assert "--bg-alt" in (root / "site/css/base.css").read_text(encoding="utf-8")
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for rel in ("site/js/back_to_top.js", "site/js/layout.js", "site/js/app.js"):
                subprocess.run(["node", "--check", str(root / rel)], check=True)
        print("SITEWIDE_QA_FIXES_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Site-wide QA fixes (links, CSS, nav, quiz, back-to-top)")
    ap.add_argument("--apply", type=pathlib.Path)
    ap.add_argument("--selftest", action="store_true")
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
