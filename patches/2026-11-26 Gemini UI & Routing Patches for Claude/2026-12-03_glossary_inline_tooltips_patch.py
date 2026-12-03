#!/usr/bin/env python3
"""Pill by Pill Patch: Site-Wide Inline Acronym Glossary Tooltips.

Adds `glossary_tooltips.js` and `glossary_tooltips.css` and wires `attachGlossaryTooltips()`
into `site/js/app.js` inside `route()` (zero MutationObserver, zero inline `<script>`):
  - Fetches & caches `data/glossary.json` (80 verified pharmaceutical & regulatory acronyms).
  - Safely annotates up to 2 occurrences per acronym per page in `#main` text nodes while
    skipping links, buttons, code/pre, SVG/canvas, inputs, H1/summary headings, and the
    Glossary page itself (`#/ref/glossary`, `#/explore/glossary`).
  - Uses DOM `textContent` (100% XSS-safe) with `<button type="button" class="pbp-gloss-term">`.
  - Hover, keyboard focus, or mobile tap opens a viewport-clamped popover showing the
    acronym, full name, category badge, Explore (plain) or Reference (plain + technical)
    definition, a link to the Glossary entry, and the official HTTPS primary source link.
  - Returns a cleanup callback integrated into `state.cleanup` in `app.js`.

Usage:
  python3 2026-12-03_glossary_inline_tooltips_patch.py --selftest
  python3 2026-12-03_glossary_inline_tooltips_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MARKER_START = "/* pbp-glossary-tooltips-v1:start */"
MARKER_END = "/* pbp-glossary-tooltips-v1:end */"

GLOSSARY_TOOLTIPS_JS = r"""// Site-wide inline acronym glossary tooltips (hover, focus, and mobile tap).
import { getJSON } from "./data.js";
import { isUrl } from "./ui.js";

const SKIP_TAGS = new Set([
  "A", "ABBR", "BUTTON", "CANVAS", "CODE", "H1", "INPUT", "KBD",
  "LABEL", "NOSCRIPT", "OPTION", "PRE", "SCRIPT", "SELECT", "STYLE",
  "SUMMARY", "SVG", "TEXTAREA",
]);

let glossaryCachePromise = null;

/**
 * Expand compound slash terms (e.g. "NAI/VAI/OAI" or "TFF/UFDF") into matchable lookup keys
 * while preserving the primary entry and skipping overly short or ambiguous words.
 */
export function buildGlossaryIndex(terms) {
  const map = new Map();
  const keys = [];
  const addKey = (k, entry) => {
    const clean = String(k || "").trim();
    if (!clean || clean.length < 2) return;
    if (map.has(clean)) return;
    map.set(clean, entry);
    keys.push(clean);
  };
  for (const t of Array.isArray(terms) ? terms : []) {
    if (!t || !t.term) continue;
    addKey(t.term, t);
    if (t.term.includes("/")) {
      for (const part of t.term.split("/")) {
        const p = part.trim();
        if (p.length >= 3) addKey(p, t);
      }
    }
  }
  keys.sort((a, b) => b.length - a.length);
  const escaped = keys.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = escaped.length
    ? new RegExp(`(?<![A-Za-z0-9_/-])(${escaped.join("|")})(?![A-Za-z0-9_/-])`, "g")
    : null;
  return { map, regex };
}

function loadGlossaryIndex() {
  if (!glossaryCachePromise) {
    glossaryCachePromise = getJSON("data/glossary.json")
      .then((doc) => buildGlossaryIndex((doc && doc.terms) || []))
      .catch(() => ({ map: new Map(), regex: null }));
  }
  return glossaryCachePromise;
}

function isSkippedAncestor(node, stopEl) {
  let cur = node.parentElement;
  while (cur && cur !== stopEl) {
    if (SKIP_TAGS.has(cur.tagName)) return true;
    if (cur.classList && (cur.classList.contains("pbp-gloss-term") || cur.classList.contains("pbp-gloss-popover"))) {
      return true;
    }
    cur = cur.parentElement;
  }
  return false;
}

function annotateTextNodes(mainEl, index, maxPerTerm = 2) {
  if (!mainEl || !index || !index.regex) return 0;
  const counts = new Map();
  const nodes = [];
  const walker = document.createTreeWalker(mainEl, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.nodeValue || node.nodeValue.trim().length < 2) return NodeFilter.FILTER_REJECT;
      if (isSkippedAncestor(node, mainEl)) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    },
  });
  let n;
  while ((n = walker.nextNode())) nodes.push(n);

  let wrapped = 0;
  for (const textNode of nodes) {
    const val = textNode.nodeValue;
    index.regex.lastIndex = 0;
    let m;
    let last = 0;
    let frag = null;
    while ((m = index.regex.exec(val)) !== null) {
      const token = m[1];
      const entry = index.map.get(token);
      if (!entry) continue;
      const seen = counts.get(entry.term) || 0;
      if (seen >= maxPerTerm) continue;
      if (!frag) frag = document.createDocumentFragment();
      if (m.index > last) frag.appendChild(document.createTextNode(val.slice(last, m.index)));
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pbp-gloss-term";
      btn.dataset.glossKey = token;
      btn.setAttribute("aria-expanded", "false");
      btn.textContent = token;
      frag.appendChild(btn);
      counts.set(entry.term, seen + 1);
      wrapped += 1;
      last = m.index + token.length;
    }
    if (frag && textNode.parentNode) {
      if (last < val.length) frag.appendChild(document.createTextNode(val.slice(last)));
      textNode.parentNode.replaceChild(frag, textNode);
    }
  }
  return wrapped;
}

function positionPopover(pop, anchor) {
  const rect = anchor.getBoundingClientRect();
  const vw = window.innerWidth || 390;
  const vh = window.innerHeight || 800;
  const pad = 10;
  const popRect = pop.getBoundingClientRect();
  const pw = popRect.width || Math.min(320, vw - pad * 2);
  const ph = popRect.height || 160;
  let left = rect.left + rect.width / 2 - pw / 2;
  left = Math.max(pad, Math.min(vw - pw - pad, left));
  let top = rect.bottom + 8;
  if (top + ph > vh - pad && rect.top - ph - 8 >= pad) {
    top = rect.top - ph - 8;
  } else if (top + ph > vh - pad) {
    top = Math.max(pad, vh - ph - pad);
  }
  pop.style.left = `${Math.round(left)}px`;
  pop.style.top = `${Math.round(top)}px`;
}

function populatePopover(pop, entry, env, onClose) {
  pop.textContent = "";
  const head = document.createElement("div");
  head.className = "pbp-gloss-head";

  const titleWrap = document.createElement("div");
  const strong = document.createElement("strong");
  strong.textContent = entry.term;
  titleWrap.appendChild(strong);
  if (entry.full) {
    const full = document.createElement("span");
    full.className = "pbp-gloss-full";
    full.textContent = ` — ${entry.full}`;
    titleWrap.appendChild(full);
  }
  head.appendChild(titleWrap);

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "pbp-gloss-close";
  closeBtn.setAttribute("aria-label", "Close definition");
  closeBtn.textContent = "×";
  closeBtn.addEventListener("click", onClose);
  head.appendChild(closeBtn);
  pop.appendChild(head);

  if (entry.category) {
    const cat = document.createElement("div");
    cat.className = "pbp-gloss-cat";
    cat.textContent = entry.category;
    pop.appendChild(cat);
  }

  if (entry.plain) {
    const pPlain = document.createElement("p");
    pPlain.className = "pbp-gloss-def";
    pPlain.textContent = entry.plain;
    pop.appendChild(pPlain);
  }
  if (env !== "explore" && entry.technical) {
    const pTech = document.createElement("p");
    pTech.className = "pbp-gloss-tech";
    pTech.textContent = entry.technical;
    pop.appendChild(pTech);
  }

  const foot = document.createElement("div");
  foot.className = "pbp-gloss-links";
  const glossLink = document.createElement("a");
  glossLink.href = `#/${env === "explore" ? "explore" : "ref"}/glossary?q=${encodeURIComponent(entry.term)}`;
  glossLink.textContent = "Glossary →";
  glossLink.addEventListener("click", onClose);
  foot.appendChild(glossLink);

  if (isUrl(entry.source)) {
    const sep = document.createTextNode(" · ");
    foot.appendChild(sep);
    const srcLink = document.createElement("a");
    srcLink.href = entry.source;
    srcLink.target = "_blank";
    srcLink.rel = "noopener";
    srcLink.textContent = "Official source ↗";
    foot.appendChild(srcLink);
  }
  pop.appendChild(foot);
}

/**
 * Attach inline acronym glossary tooltips to `#main` inside `root`.
 * Returns a synchronous cleanup function suitable for `app.js` route transitions.
 */
export function attachGlossaryTooltips(root, env = "ref") {
  if (typeof document === "undefined") return () => {};
  const hash = (typeof location !== "undefined" ? location.hash : "") || "";
  if (/^#\/(?:ref|explore)\/glossary\b/i.test(hash)) return () => {};

  const mainEl = (root && root.querySelector ? root.querySelector("#main") : null) || root;
  if (!mainEl) return () => {};

  let disposed = false;
  let activeBtn = null;
  let hoverTimer = null;
  let pop = null;
  let loadedIndex = null;

  const close = () => {
    if (hoverTimer) { clearTimeout(hoverTimer); hoverTimer = null; }
    if (activeBtn) { activeBtn.setAttribute("aria-expanded", "false"); activeBtn = null; }
    if (pop) { pop.hidden = true; }
  };

  const openFor = (btn) => {
    if (disposed || !loadedIndex) return;
    const entry = loadedIndex.map.get(btn.dataset.glossKey || "");
    if (!entry) return;
    if (!pop) {
      pop = document.createElement("div");
      pop.className = "pbp-gloss-popover";
      pop.setAttribute("role", "tooltip");
      pop.hidden = true;
      document.body.appendChild(pop);
      pop.addEventListener("mouseenter", () => { if (hoverTimer) { clearTimeout(hoverTimer); hoverTimer = null; } });
      pop.addEventListener("mouseleave", () => { hoverTimer = setTimeout(close, 180); });
    }
    if (activeBtn && activeBtn !== btn) activeBtn.setAttribute("aria-expanded", "false");
    activeBtn = btn;
    btn.setAttribute("aria-expanded", "true");
    populatePopover(pop, entry, env, close);
    pop.hidden = false;
    positionPopover(pop, btn);
  };

  const onClick = (ev) => {
    const btn = ev.target && ev.target.closest ? ev.target.closest("button.pbp-gloss-term") : null;
    if (btn && mainEl.contains(btn)) {
      ev.preventDefault();
      if (activeBtn === btn && pop && !pop.hidden) close();
      else openFor(btn);
      return;
    }
    if (pop && !pop.hidden && !pop.contains(ev.target)) close();
  };

  const onMouseOver = (ev) => {
    const btn = ev.target && ev.target.closest ? ev.target.closest("button.pbp-gloss-term") : null;
    if (!btn || !mainEl.contains(btn)) return;
    if (hoverTimer) { clearTimeout(hoverTimer); hoverTimer = null; }
    openFor(btn);
  };

  const onMouseOut = (ev) => {
    const btn = ev.target && ev.target.closest ? ev.target.closest("button.pbp-gloss-term") : null;
    if (!btn || !mainEl.contains(btn)) return;
    hoverTimer = setTimeout(close, 180);
  };

  const onKeyDown = (ev) => {
    if (ev.key === "Escape") close();
  };

  const onScrollResize = () => {
    if (activeBtn && pop && !pop.hidden) positionPopover(pop, activeBtn);
  };

  document.addEventListener("click", onClick);
  mainEl.addEventListener("mouseover", onMouseOver);
  mainEl.addEventListener("mouseout", onMouseOut);
  document.addEventListener("keydown", onKeyDown);
  window.addEventListener("scroll", onScrollResize, { passive: true });
  window.addEventListener("resize", onScrollResize, { passive: true });

  loadGlossaryIndex().then((idx) => {
    if (disposed || !idx || !idx.regex) return;
    loadedIndex = idx;
    annotateTextNodes(mainEl, idx, 2);
  });

  return () => {
    disposed = true;
    close();
    document.removeEventListener("click", onClick);
    mainEl.removeEventListener("mouseover", onMouseOver);
    mainEl.removeEventListener("mouseout", onMouseOut);
    document.removeEventListener("keydown", onKeyDown);
    window.removeEventListener("scroll", onScrollResize);
    window.removeEventListener("resize", onScrollResize);
    if (pop && pop.parentNode) pop.parentNode.removeChild(pop);
    pop = null;
  };
}
"""

GLOSSARY_TOOLTIPS_CSS = f"""{MARKER_START}
button.pbp-gloss-term {{
  display: inline;
  padding: 0 1px;
  margin: 0;
  border: 0;
  border-bottom: 1.5px dotted var(--accent, #0b7285);
  background: transparent;
  color: inherit;
  font: inherit;
  line-height: inherit;
  cursor: help;
  border-radius: 2px;
}}
button.pbp-gloss-term:hover,
button.pbp-gloss-term[aria-expanded="true"] {{
  background: var(--bg, #f6f7fb);
  border-bottom-style: solid;
}}
.pbp-gloss-popover {{
  position: fixed;
  z-index: 40;
  width: min(330px, calc(100vw - 20px));
  max-height: min(65vh, 360px);
  overflow-y: auto;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  color: var(--ink, #1b2440);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.22);
  font-size: 0.88rem;
  line-height: 1.45;
}}
.pbp-gloss-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 4px;
}}
.pbp-gloss-full {{
  color: var(--muted, #5b6478);
  font-weight: 500;
}}
.pbp-gloss-close {{
  flex: 0 0 auto;
  min-width: 28px;
  min-height: 28px;
  border-radius: 6px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--bg, #f6f7fb);
  color: var(--ink, #1b2440);
  font-size: 1rem;
  line-height: 1;
  cursor: pointer;
}}
.pbp-gloss-cat {{
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--bg, #f6f7fb);
  color: var(--muted, #5b6478);
  border: 1px solid var(--line, #d9dee8);
  margin-bottom: 6px;
}}
.pbp-gloss-def {{
  margin: 0 0 6px;
}}
.pbp-gloss-tech {{
  margin: 0 0 8px;
  font-size: 0.83rem;
  color: var(--muted, #5b6478);
}}
.pbp-gloss-links {{
  font-size: 0.82rem;
  font-weight: 700;
  padding-top: 6px;
  border-top: 1px solid var(--line, #d9dee8);
}}
{MARKER_END}
"""

APP_MOUNT_OLD = "  if (view.mount) state.cleanup = view.mount(app) || null;"
APP_MOUNT_NEW = """  const viewCleanup = view.mount ? view.mount(app) : null;
  const glossCleanup = attachGlossaryTooltips(app, view.env);
  state.cleanup = () => {
    if (typeof viewCleanup === "function") viewCleanup();
    if (typeof glossCleanup === "function") glossCleanup();
  };"""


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


def _patch_app_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    imp = 'import { attachGlossaryTooltips } from "./glossary_tooltips.js";\n'
    if "glossary_tooltips.js" not in out:
        out = imp + out
    if "attachGlossaryTooltips(app" not in out:
        if APP_MOUNT_OLD not in out:
            return "no_match"
        out = out.replace(APP_MOUNT_OLD, APP_MOUNT_NEW, 1)
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for rel in [".github/site-fixes/js/glossary_tooltips.js", "site/js/glossary_tooltips.js"]:
        p = root / rel
        if rel.startswith(".github/") or (root / "site" / "js").is_dir():
            p.parent.mkdir(parents=True, exist_ok=True)
            old = p.read_text(encoding="utf-8") if p.is_file() else None
            if old != GLOSSARY_TOOLTIPS_JS:
                p.write_text(GLOSSARY_TOOLTIPS_JS, encoding="utf-8")
                res[rel] = "updated"
            else:
                res[rel] = "unchanged"
    gh_css = root / ".github" / "site-fixes" / "css" / "glossary_tooltips.css"
    gh_css.parent.mkdir(parents=True, exist_ok=True)
    if not gh_css.is_file() or gh_css.read_text(encoding="utf-8") != GLOSSARY_TOOLTIPS_CSS:
        gh_css.write_text(GLOSSARY_TOOLTIPS_CSS, encoding="utf-8")
        res[".github/site-fixes/css/glossary_tooltips.css"] = "updated"
    else:
        res[".github/site-fixes/css/glossary_tooltips.css"] = "unchanged"

    res["site/css/base.css"] = _upsert_css_block(root / "site/css/base.css", GLOSSARY_TOOLTIPS_CSS)
    res["site/js/app.js"] = _patch_app_js(root / "site/js/app.js")
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/css/base.css").write_text("/* base */\n", encoding="utf-8")
        (root / "site/js/data.js").write_text("export async function getJSON() { return { terms: [] }; }\n", encoding="utf-8")
        (root / "site/js/ui.js").write_text("export const isUrl = (u) => /^https?:\\/\\//.test(String(u || ''));\n", encoding="utf-8")
        (root / "site/js/app.js").write_text(
            'async function route() {\n  const view = {};\n' + APP_MOUNT_OLD + '\n}\n',
            encoding="utf-8",
        )
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        txt = (root / "site/js/glossary_tooltips.js").read_text(encoding="utf-8")
        assert "MutationObserver" not in txt
        assert "innerHTML" not in txt
        assert "var(--card" not in (root / "site/css/base.css").read_text(encoding="utf-8")
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for rel in ("site/js/glossary_tooltips.js", "site/js/app.js"):
                subprocess.run(["node", "--check", str(root / rel)], check=True)
            # Runtime check of buildGlossaryIndex word boundaries & slash expansion
            test_js = root / "test_gloss.mjs"
            test_js.write_text(
                'import { buildGlossaryIndex } from "./site/js/glossary_tooltips.js";\n'
                'const idx = buildGlossaryIndex([\n'
                '  { term: "IND", full: "Investigational New Drug", plain: "test" },\n'
                '  { term: "NAI/VAI/OAI", full: "Inspection Outcomes", plain: "test" },\n'
                '  { term: "21 CFR Part 11", full: "Electronic Records", plain: "test" },\n'
                ']);\n'
                'const sample = "Find window IND and OAI under 21 CFR Part 11.";\n'
                'const hits = [...sample.matchAll(idx.regex)].map((m) => m[1]);\n'
                'if (JSON.stringify(hits) !== JSON.stringify(["IND", "OAI", "21 CFR Part 11"])) {\n'
                '  throw new Error("Unexpected hits: " + JSON.stringify(hits));\n'
                '}\n',
                encoding="utf-8",
            )
            subprocess.run(["node", str(test_js)], check=True)
        print("GLOSSARY_INLINE_TOOLTIPS_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire site-wide inline acronym glossary tooltips")
    ap.add_argument("--apply", type=pathlib.Path, help="Path to repo/source tree")
    ap.add_argument("--selftest", action="store_true", help="Run built-in verification")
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
