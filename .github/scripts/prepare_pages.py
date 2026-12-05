"""Turn a built Pill by Pill site into one that works on GitHub Pages under a sub-path.

GitHub Pages serves this repo at https://<owner>.github.io/<repo>/, so every root-absolute
path ("/js/app.js", "/data/x.json", <base href="/">) must gain the "/<repo>" prefix.

Usage: python3 prepare_pages.py SITE_DIR --base /pill-by-pill --url https://dsolovyo-debug.github.io/pill-by-pill
       [--underlay BASE_SITE_ZIP]   copy a fully built older site underneath (catalogue data,
                                    medicine pages, images) before the new files go on top.
"""
import argparse, pathlib, re, shutil, sys, tempfile, zipfile

OLD_URLS = ("https://pillbypill.netlify.app",)

def underlay(site: pathlib.Path, zpath: pathlib.Path) -> int:
    """Files in the zip that the new build does not have are added; the new build always wins."""
    added = 0
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if n.endswith("/"):
                continue
            rel = n.split("site/", 1)[1] if n.startswith("site/") else n
            dst = site / rel
            if dst.exists():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out)
            added += 1
    return added

def fix_missing_imports(site: pathlib.Path) -> list:
    """Point relative ES-module imports at files that exist. A missing module makes GitHub serve its
    HTML 404 page, which Chrome blocks ("strict MIME type checking") and which stops every script."""
    exports = {}
    for js in (site / "js").glob("*.js"):
        for name in re.findall(r"export\s+(?:const|function|let|async function)\s+(\w+)", js.read_text(encoding="utf-8")):
            exports.setdefault(name, js.name)
    fixed = []
    for js in (site / "js").glob("*.js"):
        txt = js.read_text(encoding="utf-8")
        def repl(m):
            names, mod = m.group(1), m.group(2)
            if (js.parent / mod).is_file():
                return m.group(0)
            wanted = [n.strip().split(" as ")[0] for n in names.strip("{} ").split(",") if n.strip()]
            homes = {exports.get(n) for n in wanted}
            if len(homes) == 1 and None not in homes:
                fixed.append(f"{js.name}: {mod} -> ./{homes.pop()}")
                return m.group(0).replace(mod, "./" + exports[wanted[0]])
            sys.exit(f"{js.name} imports {mod}, which does not exist, and {wanted} has no single home")
        txt2 = re.sub(r'import\s*(\{[^}]*\})\s*from\s*["\'](\./[^"\']+)["\']', repl, txt)
        if txt2 != txt:
            js.write_text(txt2, encoding="utf-8")
    return fixed

def prefix_paths(site: pathlib.Path, base: str, url: str) -> None:
    root_abs = r'/(?!/|' + re.escape(base.strip("/")) + r'/)'
    for p in site.rglob("*"):
        if not p.is_file() or p.suffix not in (".html", ".js", ".css", ".xml", ".json", ".webmanifest", ".txt"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        new = txt
        for old in OLD_URLS:                      # canonical, og:url, sitemap, feed, share links
            new = new.replace(old, url)
        if p.suffix == ".html":
            new = re.sub(r'(\s(?:href|src|action|content)=["\'])' + root_abs, r'\1' + base + '/', new)
            # inline redirects such as location.replace("/#/ref/adme") in the static encyclopedia pages
            new = re.sub(r'(location\.(?:replace|assign)\(\s*["\'])' + root_abs, r'\1' + base + '/', new)
            new = re.sub(r'(location\.href\s*=\s*["\'])' + root_abs, r'\1' + base + '/', new)
        elif p.suffix == ".css":
            new = re.sub(r'(url\(["\']?)' + root_abs, r'\1' + base + '/', new)
        elif p.suffix == ".js":
            # module imports and string literals that start with a root path such as "/data/..."
            new = re.sub(r'((?:\bfrom\s+|\bimport\s*\(\s*)["\'`])' + root_abs, r'\1' + base + '/', new)
            new = re.sub(r'((?:fetch\(\s*|href\s*[:=]\s*|src\s*[:=]\s*|url\s*[:=]\s*|getJSON\(\s*|load\(\s*)["\'`])' + root_abs, r'\1' + base + '/', new)
        elif p.name == "manifest.webmanifest":
            new = re.sub(r'("(?:start_url|scope|src)"\s*:\s*")' + root_abs, r'\1' + base + '/', new)
        elif p.name == "robots.txt":
            new = re.sub(r'(?m)^((?:Allow|Disallow):\s*)' + root_abs, r'\1' + base + '/', new)
        if new != txt:
            p.write_text(new, encoding="utf-8")

def patch_runtime(site: pathlib.Path, base: str) -> None:
    """Every page loads js/app.js as a module. Put one small module in front of it that
    (1) sends root-absolute fetch() calls to the sub-path and (2) lets the router see real paths
    like /pill-by-pill/medicine/aspirin/ as /medicine/aspirin/. No inline script, so a strict
    Content-Security-Policy never blocks it."""
    (site / "js" / "base_path.js").write_text(
        f'export const BASE = "{base}";\n'
        "const f = window.fetch.bind(window);\n"
        'window.fetch = (u, o) => f(typeof u === "string" && u.startsWith("/") && !u.startsWith("//") && !u.startsWith(BASE + "/") ? BASE + u : u, o);\n'
        "export const sitePath = () => location.pathname.startsWith(BASE + \"/\") ? location.pathname.slice(BASE.length) : location.pathname;\n",
        encoding="utf-8")
    app = site / "js" / "app.js"
    txt = app.read_text(encoding="utf-8")
    if "base_path.js" not in txt:
        txt = f'import {{ sitePath }} from "{base}/js/base_path.js";\n' + txt
        txt = re.sub(r"location\.pathname(?=\.match|\))", "sitePath()", txt)
        txt = txt.replace("/.test(location.pathname)", "/.test(sitePath())")
        app.write_text(txt, encoding="utf-8")


FIXES = pathlib.Path(__file__).resolve().parent.parent / "site-fixes"

def apply_site_fixes(site: pathlib.Path) -> None:
    """Copy .github/site-fixes/ into the site and wire the v6.x routes into app.js."""
    for f in FIXES.rglob("*"):
        if f.is_file():
            dst = site / f.relative_to(FIXES)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
    # Grouped, role-aware Reference navigation (js/ref_nav.js) in place of the flat 55-link sidebar
    css = site / "css" / "reference.css"
    extra = (FIXES / "css" / "ref_nav.css").read_text(encoding="utf-8")
    if "js/ref_nav.js" not in css.read_text(encoding="utf-8"):
        css.write_text(css.read_text(encoding="utf-8") + "\n" + extra, encoding="utf-8")
    lay = site / "js" / "layout.js"
    ltxt = lay.read_text(encoding="utf-8")
    if "ref_nav.js" not in ltxt:
        ltxt, n = re.subn(r'\$\{REF_NAV\.map\(\(\[href, label\]\) =>\s*html`<a href="\$\{href\}"\$\{current === href \? html` aria-current="page"` : ""\}>\$\{label\}</a>`\)\}<a href="#/fund">Funding</a>',
                          "${refNav(REF_NAV, current, role)}", ltxt)
        if n != 1:
            sys.exit("layout.js: could not find the Reference side navigation in refShell()")
        lay.write_text('import { refNav } from "./ref_nav.js";\n' + ltxt, encoding="utf-8")
    app = site / "js" / "app.js"
    txt = app.read_text(encoding="utf-8")
    # 0. Route lines a patch put at the top level of app.js, before or after the closing route(); call
    #    (v6.2s-x patches, and the v56+ integrators move them in front of route();). A top-level `return`
    #    is a syntax error that stops the whole site, and `path`/`view` do not exist there anyway; those
    #    pages are routed by site-fixes/js/v6_routes.js instead.
    stray = re.compile(r'^[ \t]*if \(path === "/(?:ref|explore)/[^"]+"\) return [^;\n]+;[ \t]*\n', re.M)
    n_stray = len(stray.findall(txt))
    if n_stray:
        txt = stray.sub("", txt)
        print("app.js: removed", n_stray, "top-level route lines (routed by v6_routes.js)")
    # 1. Lines a patch appended after the final route(); call. A top-level `return` is a syntax error
    #    ("Illegal return statement") that stops the whole site from starting.
    m = re.search(r'addEventListener\("hashchange",\s*route\);\s*\n\s*route\(\);', txt)
    if not m:
        sys.exit("app.js: could not find the closing route(); call")
    tail = txt[m.end():]
    if tail.strip():
        print("app.js: removed", len([l for l in tail.splitlines() if l.strip()]), "stray lines after route();")
    txt = txt[:m.end()] + "\n"
    # 2. Send unknown #/ref/<slug> and #/explore/<slug> pages to the v6 route table
    if "v6_routes.js" not in txt:
        txt = 'import { v6Route } from "./v6_routes.js";\n' + txt
        anchor = '  throw new Error("Page not found");'
        if anchor not in txt:
            sys.exit("app.js: could not find the Page not found line in resolve()")
        txt = txt.replace(anchor, '  if ((area === "ref" || area === "explore") && a) { const v6 = await v6Route(area, a, query); if (v6) return v6; }\n' + anchor, 1)
    app.write_text(txt, encoding="utf-8")


def explore_fixes(site: pathlib.Path) -> None:
    """Claude, 2026-11-29: (1) html`` lists joined with .join(sep) were printed as raw <a> markup
    (live on #/explore/trace and in every origin story's Sources line): fix_html_joins.py; (2) origin
    story filter chips CSS for site-fixes/js/origins.js; (3) nav label "Origin stories (75)" -> "Origins"."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import fix_html_joins
    rep = fix_html_joins.run(site / "js")
    print("html joins fixed:", sum(v[0] for v in rep.values()), "aria-current literals:", sum(v[1] for v in rep.values()), "in", len(rep), "files")
    css = site / "css" / "explore.css"
    chips = (FIXES / "css" / "origins_chips.css").read_text(encoding="utf-8")
    if css.is_file() and ".o-chips" not in css.read_text(encoding="utf-8"):
        css.write_text(css.read_text(encoding="utf-8") + "\n" + chips, encoding="utf-8")
    lay = site / "js" / "layout.js"
    lt = lay.read_text(encoding="utf-8")
    lt2 = re.sub(r'\["#/explore/origins", "Origin stories \(\d+\)"\]', '["#/explore/origins", "Origins"]', lt)
    if lt2 != lt:
        lay.write_text(lt2, encoding="utf-8")
        print("layout.js: Explore nav label -> Origins")
    explore_five_tabs(site)


def explore_five_tabs(site: pathlib.Path) -> None:
    """Claude, 2026-11-30 (Dmitry's 2026-11-29 phone request, Gemini's 5-tab design): on phones the
    Explore bottom bar shows only Home, Search, Origins, Quiz and Index (css/explore_five_tabs.css);
    every topic is listed on #/explore/index (site-fixes/js/explore_index.js, which reads EXPLORE_NAV).
    Also: the search page said "75 discovery origin stories"; use the real count."""
    lay = site / "js" / "layout.js"
    lt = lay.read_text(encoding="utf-8")
    if "#/explore/index" not in lt:
        if "\nconst EXPLORE_NAV = [" not in lt:
            sys.exit("layout.js: could not find const EXPLORE_NAV")
        lt = lt.replace("\nconst EXPLORE_NAV = [", "\nexport const EXPLORE_NAV = [", 1)
        quiz = '["#/explore/quiz", "Quiz", "\U0001F3C6"]'
        if quiz not in lt:
            sys.exit("layout.js: could not find the Quiz entry of EXPLORE_NAV")
        lt = lt.replace(quiz, quiz + ', ["#/explore/index", "Index", "\u2630"]', 1)
        lt = lt.replace('["#/explore/search", "Search all"]', '["#/explore/search", "Search", "\U0001F50D"]', 1)
        lt = lt.replace('["#/explore/origins", "Origins"]', '["#/explore/origins", "Origins", "\U0001F331"]', 1)
        lay.write_text(lt, encoding="utf-8")
        print("layout.js: Explore Index tab added")
    css = site / "css" / "explore.css"
    tabs = (FIXES / "css" / "explore_five_tabs.css").read_text(encoding="utf-8")
    if css.is_file() and "pbp-explore-five-tabs-v1" not in css.read_text(encoding="utf-8"):
        css.write_text(css.read_text(encoding="utf-8") + "\n" + tabs, encoding="utf-8")
    gs = site / "js" / "global_search.js"
    og = site / "data" / "origins_gallery.json"
    if gs.is_file() and og.is_file():
        import json
        n = len(json.loads(og.read_text(encoding="utf-8")).get("stories") or [])
        g = gs.read_text(encoding="utf-8")
        g2 = re.sub(r"\b\d+ discovery origin stories", f"{n} discovery origin stories", g)
        if n and g2 != g:
            gs.write_text(g2, encoding="utf-8")
            print("global_search.js: origin stories count ->", n)


def merge_sitemap(site: pathlib.Path, base_zip, url: str) -> int:
    """One sitemap with absolute addresses: every page in the new build's sitemap plus the medicine
    pages from the underlay site (search engines ignore relative <loc> values such as "/adme/")."""
    locs = {}
    def take(xml):
        for loc, mod in re.findall(r"<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", xml):
            for old in OLD_URLS:
                loc = loc.replace(old, url)
            if loc.startswith("/"):
                loc = url + loc
            locs[loc] = mod or locs.get(loc, "")
    if base_zip:
        with zipfile.ZipFile(base_zip) as z:
            n = next((n for n in z.namelist() if n.split("site/", 1)[-1] == "sitemap.xml"), None)
            if n:
                take(z.read(n).decode("utf-8"))
    sm = site / "sitemap.xml"
    if sm.is_file():
        take(sm.read_text(encoding="utf-8"))
    rows = "".join(f"  <url><loc>{l}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>\n" for l, m in sorted(locs.items()))
    sm.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n", encoding="utf-8")
    return len(locs)

def verification_tags(site: pathlib.Path) -> None:
    """Put the Search Console / Bing tags from config/site.json on the home page if a build dropped them."""
    import json
    cfg = site / "config" / "site.json"
    if not cfg.is_file():
        return
    c = json.loads(cfg.read_text(encoding="utf-8"))
    idx = site / "index.html"
    txt = idx.read_text(encoding="utf-8")
    for key, name in (("google_site_verification", "google-site-verification"), ("bing_site_verification", "msvalidate.01")):
        if c.get(key) and name not in txt:
            txt = txt.replace("</head>", f'<meta name="{name}" content="{c[key]}">\n</head>', 1)
    idx.write_text(txt, encoding="utf-8")


ABOUT_BTN = '<button class="about-btn" type="button" data-about aria-label="About Pill by Pill: version and build"><img src="/img/icon-192.png" alt=""></button>'

def about_popup(site: pathlib.Path) -> int:
    """Dmitry's rule for every app: the top-left icon opens an About popup with the version number,
    build date and build/deploy time. Writes js/build_info.js, puts the icon button before every
    "Pill by Pill" logo (app shells and static pages) and loads js/about.js on every page."""
    import json, os, subprocess, datetime
    root = pathlib.Path(__file__).resolve().parents[2]
    base_ver = (root / "VERSION").read_text(encoding="utf-8").strip() if (root / "VERSION").is_file() else "0.0"
    run = os.environ.get("GITHUB_RUN_NUMBER")
    def git(*a):
        try:
            return subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            return ""
    info = {
        "version": f"{base_ver}.{run}" if run else f"{base_ver} (local build)",
        "commit": os.environ.get("GITHUB_SHA") or git("rev-parse", "HEAD"),
        "commit_date": git("log", "-1", "--format=%cI"),
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds") if run else "",
    }
    (site / "js" / "build_info.js").write_text("export const BUILD = " + json.dumps(info) + ";\n", encoding="utf-8")
    css = site / "css" / "base.css"
    if "about-pbp" not in css.read_text(encoding="utf-8"):
        css.write_text(css.read_text(encoding="utf-8") + "\n" + (FIXES / "css" / "about.css").read_text(encoding="utf-8"), encoding="utf-8")
    n = 0
    for f in [site / "js" / "layout.js", site / "js" / "app.js"]:
        txt = f.read_text(encoding="utf-8")
        if "data-about" not in txt:
            new = re.sub(r'(<(?:a|p) class="logo[^"]*")', ABOUT_BTN.replace("/img/", "img/") + r"\1", txt)
            n += new != txt
            f.write_text(new, encoding="utf-8")
    if n == 0:
        sys.exit("about_popup: no logo found in layout.js/app.js")
    for p in site.rglob("*.html"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "js/about.js" in txt or "</body>" not in txt:
            continue
        txt = re.sub(r'(<a class="logo[^"]*")', ABOUT_BTN + r"\1", txt, count=1)
        txt = txt.replace("</body>", '<script type="module" src="/js/about.js"></script>\n</body>', 1)
        p.write_text(txt, encoding="utf-8")
    return info["version"]

def main():
    a = argparse.ArgumentParser()
    a.add_argument("site"); a.add_argument("--base", required=True); a.add_argument("--url", required=True)
    a.add_argument("--underlay")
    a.add_argument("--after-underlay", nargs="*", default=[],
                   help="patch scripts to run with --apply <site's parent> once the underlay is in place "
                        "(patches that edit built data files, such as Gemini's content deep-dive runs); "
                        "'auto' = the AFTER_UNDERLAY list in integrate_release.py plus new data drops")
    o = a.parse_args()
    site, base, url = pathlib.Path(o.site), "/" + o.base.strip("/"), o.url.rstrip("/")
    if o.underlay:
        print("underlay added", underlay(site, pathlib.Path(o.underlay)), "files")
    if o.after_underlay == ["auto"]:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import integrate_release
        o.after_underlay = integrate_release.after_underlay_patches()
    for patch in o.after_underlay:
        import subprocess
        r = subprocess.run([sys.executable, patch, "--apply", str(site.parent)], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{patch} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
        print("applied after underlay:", pathlib.Path(patch).name)
    apply_site_fixes(site)
    print("about popup, version", about_popup(site))
    for f in fix_missing_imports(site):
        print("import fixed:", f)
    explore_fixes(site)
    prefix_paths(site, base, url)
    print("sitemap pages:", merge_sitemap(site, o.underlay, url))
    verification_tags(site)
    patch_runtime(site, base)
    (site / ".nojekyll").touch()
    (site / "_headers").unlink(missing_ok=True)   # Netlify-only file; GitHub Pages ignores it
    print("ready:", url + "/")

main()
