#!/usr/bin/env python3
"""Fix `.join(sep)` on arrays of html`` results inside html`` templates (Claude, 2026-11-29).

ui.js: html`` returns a Raw object; Raw.toString() gives its markup, so
`${items.map((x) => html`<a ...>`).join(" · ")}` turns the array into ONE PLAIN STRING,
which html`` then escapes: the page shows literal <a href=...> text (live bug on
#/explore/trace and in the "Sources:" line of every origin-story card).

Fix: inside html`` templates only, an interpolation that ends with `.join(<string literal>)`
gets that call replaced by
    .reduce((a, v, i) => html`${a}${i ? SEP : ""}${v}`, html``)
which keeps Raw items as markup and escapes plain strings exactly as before (same output
for arrays of strings/numbers). Also: the string literal ' aria-current="page"' used as an
attribute inside html`` is escaped to aria-current=&quot;page&quot;; it becomes
html` aria-current="page"`.

Gemini's 2026-11-27_fix_html_template_join_v2_patch.py is NOT used: it appends .join("")
to unjoined .map(...) interpolations, which turns working arrays of Raw into escaped strings.

Only files that import `html` from ./ui.js are changed. Idempotent.
Usage: fix_html_joins.py <site_js_dir> [--check]
"""
import re, sys, pathlib

def skip_string(s, i, q):
    i += 1
    while i < len(s):
        if s[i] == "\\": i += 2; continue
        if s[i] == q: return i + 1
        i += 1
    return len(s)

def skip_comment(s, i):
    if s.startswith("//", i):
        j = s.find("\n", i); return len(s) if j < 0 else j + 1
    j = s.find("*/", i + 2); return len(s) if j < 0 else j + 2

def is_html_tag(s, i):
    return s[max(0, i - 4):i] == "html" and (i < 5 or not (s[i - 5].isalnum() or s[i - 5] in "_$."))

REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") 

def scan_template(s, i, html_tpl, edits):
    i += 1
    while i < len(s):
        c = s[i]
        if c == "\\": i += 2; continue
        if c == "`": return i + 1
        if c == "$" and s.startswith("${", i):
            start = i + 2; j = start; depth = 1
            while j < len(s) and depth:
                c2 = s[j]
                if c2 in "'\"": j = skip_string(s, j, c2); continue
                if c2 == "`": j = scan_template(s, j, is_html_tag(s, j), edits); continue
                if c2 == "/" and s[j + 1:j + 2] in ("/", "*"): j = skip_comment(s, j); continue
                if c2 == "{": depth += 1
                elif c2 == "}":
                    depth -= 1
                    if not depth: break
                j += 1
            if html_tpl:
                fix_expr(s, start, j, edits)
            i = j + 1; continue
        i += 1
    return len(s)

JOIN_END = re.compile(r"""\.join\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\)\s*$""")

def fix_expr(s, a, b, edits):
    expr = s[a:b]
    m = JOIN_END.search(expr)
    if not m: return
    sep = m.group(1)
    rep = '.reduce((a, v, i) => html`${a}${i ? ' + sep + ' : ""}${v}`, html``)'
    edits.append((a + m.start(), a + m.start() + len(m.group(0).rstrip()), rep))

def fix_text(src):
    edits = []; i = 0
    while i < len(src):
        c = src[i]
        if c in "'\"": i = skip_string(src, i, c); continue
        if c == "/" and src[i + 1:i + 2] in ("/", "*"): i = skip_comment(src, i); continue
        if c == "`": i = scan_template(src, i, is_html_tag(src, i), edits); continue
        i += 1
    out = src
    for a, b, rep in sorted(edits, reverse=True):
        out = out[:a] + rep + out[b:]
    n_aria = 0
    for lit in ("' aria-current=\"page\"'", '" aria-current=\\"page\\""'):
        n_aria += out.count(lit)
        out = out.replace(lit, 'html` aria-current="page"`')
    return out, len(edits), n_aria

IMPORT_HTML = re.compile(r"""import\s*\{[^}]*\bhtml\b[^}]*\}\s*from\s*["']\./ui\.js["']""")

def run(js_dir, check=False):
    report = {}
    for f in sorted(pathlib.Path(js_dir).glob("*.js")):
        src = f.read_text(encoding="utf-8")
        if not IMPORT_HTML.search(src): continue
        out, nj, na = fix_text(src)
        if out != src:
            report[f.name] = (nj, na)
            if not check: f.write_text(out, encoding="utf-8")
    return report

if __name__ == "__main__":
    rep = run(sys.argv[1], "--check" in sys.argv)
    for k, v in rep.items(): print(f"{k}: joins={v[0]} aria={v[1]}")
    print("files", len(rep), "joins", sum(v[0] for v in rep.values()), "aria", sum(v[1] for v in rep.values()))
