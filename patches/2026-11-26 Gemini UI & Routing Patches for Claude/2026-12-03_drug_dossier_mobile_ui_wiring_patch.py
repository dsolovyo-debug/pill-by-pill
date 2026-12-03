#!/usr/bin/env python3
"""Pill by Pill Patch: Wire Drug Dossier "At a Glance" Strip & Collapsible Deep Panels.

Wires `dossier_ui.js` and `dossier_ui.css` directly into:
  - `site/js/reference.js` (`drugPage` overview at `#/ref/drug/<id>`): adds a compact 2x2
    "At a Glance" summary strip (Modality, Route, First Approval, Regions) and wraps
    Mechanism, Indications, and History into collapsible `<details>` panels with
    Expand all / Collapse all controls (Mechanism open on phones, all open on desktop > 760px).
  - `site/js/explore.js` (`medicine` overview at `#/explore/medicine/<id>`): adds an
    "At a Glance" strip and collapsible panels for What it's for, How it works, and
    Around the world (all open on desktop > 760px, first open on phones).
  - Appends CSS cleanly (zero `var(--card)`, dark-mode safe) to `site/css/reference.css`,
    `site/css/explore.css`, and `.github/site-fixes/css/dossier_ui.css`.

Usage:
  python3 2026-12-03_drug_dossier_mobile_ui_wiring_patch.py --selftest
  python3 2026-12-03_drug_dossier_mobile_ui_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MARKER_START = "/* pbp-dossier-ui-v2:start */"
MARKER_END = "/* pbp-dossier-ui-v2:end */"

DOSSIER_UI_JS = r"""// Compact "At a glance" summary strip & collapsible deep-dive panels for drug dossiers.
import { html, raw } from "./ui.js";

/**
 * Render a compact 2x2 "At a glance" summary strip at the top of a drug dossier.
 * @param {Array<{label: string, value: any}>} facts
 */
export function renderDossierGlance(facts) {
  const items = (Array.isArray(facts) ? facts : []).filter((f) => f && f.value != null && String(f.value).trim() !== "");
  if (!items.length) return "";
  return html`<dl class="pbp-dossier-glance" aria-label="Medicine at a glance">
    ${items.map(
      (f) => html`<div class="pbp-glance-item">
        <dt>${f.label}</dt>
        <dd>${f.value}</dd>
      </div>`
    )}
  </dl>`;
}

/**
 * Render collapsible dossier sections with Expand all / Collapse all controls.
 * @param {Array<{id?: string, title: string, badge?: string, body: any, defaultOpen?: boolean}>} sections
 */
export function renderDossierAccordion(sections) {
  const list = (Array.isArray(sections) ? sections : []).filter((s) => s && s.title);
  if (!list.length) return "";

  return html`<div class="pbp-dossier-accordion" data-pbp-dossier-acc>
    <div class="pbp-dossier-toolbar">
      <button type="button" class="pbp-dossier-btn" data-dossier-action="expand">Expand all</button>
      <button type="button" class="pbp-dossier-btn" data-dossier-action="collapse">Collapse all</button>
    </div>
    ${list.map((sec, idx) => {
      const isOpen = sec.defaultOpen !== undefined ? Boolean(sec.defaultOpen) : idx === 0;
      return html`<details class="pbp-dossier-sec" id="${sec.id || `dossier-sec-${idx + 1}`}"${isOpen ? raw(" open") : ""}>
        <summary class="pbp-dossier-summary">
          <span class="pbp-dossier-title">${sec.title}</span>
          ${sec.badge ? html`<span class="pbp-dossier-badge">${sec.badge}</span>` : ""}
        </summary>
        <div class="pbp-dossier-body">${sec.body}</div>
      </details>`;
    })}
  </div>`;
}

/**
 * Open all dossier panels on wide desktop viewports (> 760px) and wire Expand/Collapse all.
 * Returns a cleanup callback suitable for view.mount(root).
 */
export function attachDossierControls(root) {
  const el = root && root.querySelector ? root : document;
  if (typeof window !== "undefined" && window.innerWidth > 760) {
    el.querySelectorAll("details.pbp-dossier-sec").forEach((d) => d.setAttribute("open", ""));
  }
  const onClick = (ev) => {
    const btn = ev.target && ev.target.closest ? ev.target.closest("[data-dossier-action]") : null;
    if (!btn) return;
    const acc = btn.closest("[data-pbp-dossier-acc]");
    if (!acc) return;
    const expand = btn.dataset.dossierAction === "expand";
    acc.querySelectorAll("details.pbp-dossier-sec").forEach((d) => {
      if (expand) d.setAttribute("open", "");
      else d.removeAttribute("open");
    });
  };
  el.addEventListener("click", onClick);
  return () => el.removeEventListener("click", onClick);
}
"""

DOSSIER_UI_CSS = f"""{MARKER_START}
.pbp-dossier-glance {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 145px), 1fr));
  gap: 8px;
  margin: 8px 0 16px;
  padding: 0;
}}
.pbp-glance-item {{
  border: 1px solid var(--line, #d9dee8);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  padding: 8px 11px;
}}
.pbp-glance-item dt {{
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted, #5b6478);
  margin: 0 0 2px;
}}
.pbp-glance-item dd {{
  margin: 0;
  font-size: 0.92rem;
  font-weight: 700;
  line-height: 1.25;
}}
.pbp-dossier-accordion {{
  margin: 0 0 14px;
}}
.pbp-dossier-toolbar {{
  display: flex;
  justify-content: flex-end;
  gap: 6px;
  margin-bottom: 8px;
}}
.pbp-dossier-btn {{
  min-height: 36px;
  padding: 4px 11px;
  border-radius: 8px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  color: var(--ink, #1b2440);
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}}
.pbp-dossier-sec {{
  border: 1px solid var(--line, #d9dee8);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  margin-bottom: 8px;
  padding: 0;
  overflow: hidden;
}}
.pbp-dossier-summary {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 10px 13px;
  min-height: 42px;
  cursor: pointer;
  font-weight: 700;
  font-size: 0.96rem;
  list-style: none;
}}
.pbp-dossier-summary::-webkit-details-marker {{
  display: none;
}}
.pbp-dossier-title::before {{
  content: "▸ ";
  color: var(--accent, #0b7285);
}}
.pbp-dossier-sec[open] > .pbp-dossier-summary .pbp-dossier-title::before {{
  content: "▾ ";
}}
.pbp-dossier-badge {{
  font-size: 0.78rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg, #f6f7fb);
  color: var(--muted, #5b6478);
  border: 1px solid var(--line, #d9dee8);
  white-space: nowrap;
}}
.pbp-dossier-body {{
  padding: 10px 13px 12px;
  border-top: 1px solid var(--line, #d9dee8);
}}
{MARKER_END}
"""

REF_OVERVIEW_ANCHOR = """  const body = html`<div class="overview-grid"><div>
      <h2>Mechanism</h2>${d.mechanisms.length ? table(["Mechanism of action", "Action", "Target", "Reference"], d.mechanisms.slice(0, 6).map((m) =>
        [m.text, (m.action || "").toLowerCase(), m.target_chembl_id ? ext(`https://www.ebi.ac.uk/chembl/explore/target/${m.target_chembl_id}`, m.target_chembl_id) : "", refLinks(m.refs)])) : html`<p class="muted">No mechanism recorded in ChEMBL.</p>`}
      <h2>Indications listed in ChEMBL</h2>${d.indications.length ? html`<ul class="tags">${d.indications.slice(0, 10).map((i) => html`<li>${i.term}</li>`)}</ul>` : html`<p class="muted">None recorded with a label or regulator reference.</p>`}
      ${d.stories.length ? html`<h2>History</h2>${d.stories.map((x) => html`<p><b>${x.title}.</b> ${x.expert} ${ext(x.source_url, x.source)}</p>`)}` : ""}
    </div><aside>${mol ? html`<a href="${base}/structure" class="mol-box small" aria-label="Structure and properties">${draw2D(mol.d2, { maxWidth: 300, maxHeight: 220, title: d.name })}</a>` :
      html`<div class="mol-box small none">${d.sequence ? "Sequence available" : "No structure available"}</div>`}
      ${s ? html`<p class="mono small wrap">${s.inchikey}</p>` : ""}</aside></div>${sourceLine(d.sources)}`;"""

REF_OVERVIEW_REPLACEMENT = """  const regionsOnRecord = [d.us && "US", d.eu && "EU", d.ca && "CA", d.jp && "JP", d.who_eml && "WHO EML"].filter(Boolean).join(" · ") || "ChEMBL";
  const glance = renderDossierGlance([
    { label: "Modality", value: d.type },
    { label: "Route", value: howTaken(d.flags) || "Not recorded" },
    { label: "First approval", value: d.first_year || "Not recorded" },
    { label: "On record in", value: regionsOnRecord },
  ]);
  const dossierSections = [
    {
      id: "dossier-mechanism",
      title: "Mechanism of action",
      badge: d.mechanisms.length ? `${d.mechanisms.length} recorded` : "None",
      defaultOpen: true,
      body: d.mechanisms.length ? table(["Mechanism of action", "Action", "Target", "Reference"], d.mechanisms.slice(0, 6).map((m) =>
        [m.text, (m.action || "").toLowerCase(), m.target_chembl_id ? ext(`https://www.ebi.ac.uk/chembl/explore/target/${m.target_chembl_id}`, m.target_chembl_id) : "", refLinks(m.refs)])) : html`<p class="muted">No mechanism recorded in ChEMBL.</p>`,
    },
    {
      id: "dossier-indications",
      title: "Indications listed in ChEMBL",
      badge: d.indications.length ? `${d.indication_count || d.indications.length}` : "None",
      defaultOpen: false,
      body: d.indications.length ? html`<ul class="tags">${d.indications.slice(0, 10).map((i) => html`<li>${i.term}</li>`)}</ul>` : html`<p class="muted">None recorded with a label or regulator reference.</p>`,
    },
    ...(d.stories.length ? [{
      id: "dossier-history",
      title: "Discovery & history",
      badge: `${d.stories.length} ${d.stories.length === 1 ? "note" : "notes"}`,
      defaultOpen: false,
      body: html`${d.stories.map((x) => html`<p><b>${x.title}.</b> ${x.expert} ${ext(x.source_url, x.source)}</p>`)}`,
    }] : []),
    ...(typeof renderClinicalPointersHtml === "function" ? [{
      id: "dossier-clinical-links",
      title: "Official clinical & regulatory lookup",
      badge: "DailyMed · Trials · REMS",
      defaultOpen: false,
      body: raw(renderClinicalPointersHtml(d) || ""),
    }] : []),
  ];
  const body = html`${glance}<div class="overview-grid"><div>
      ${renderDossierAccordion(dossierSections)}
    </div><aside>${mol ? html`<a href="${base}/structure" class="mol-box small" aria-label="Structure and properties">${draw2D(mol.d2, { maxWidth: 300, maxHeight: 220, title: d.name })}</a>` :
      html`<div class="mol-box small none">${d.sequence ? "Sequence available" : "No structure available"}</div>`}
      ${s ? html`<p class="mono small wrap">${s.inchikey}</p>` : ""}</aside></div>${sourceLine(d.sources)}`;"""

REF_MOUNT_OLD = "    mount(root) { mountShare(root, d, shareUrl); } };"
REF_MOUNT_NEW = "    mount(root) { mountShare(root, d, shareUrl); return attachDossierControls(root); } };"

EXP_OVERVIEW_ANCHOR = """  const body = html`
    ${pic.html}${sourceLine(structureSource, (d.structure || d.sequence || {}).checked)}
    <div class="x-two">
      <section class="x-panel"><h2>What it's for</h2>${uses}</section>
      <section class="x-panel"><h2>How it works</h2>${works}
        ${d.stem ? html`<p class="clue">🔤 Name clue: <b>${d.stem.stem}</b> means “${d.stem.meaning}”.</p>` : ""}</section>
    </div>
    ${timelineSimple(d)}"""

EXP_OVERVIEW_REPLACEMENT = """  const glance = renderDossierGlance([
    { label: "Kind", value: `${t.icon} ${t.simple_name}` },
    { label: "First approved", value: d.first_year || "Not recorded" },
    { label: "How it's taken", value: howTaken(d.flags) || "Not recorded" },
    { label: "On record in", value: approvedIn(d) || "Global records" },
  ]);
  const exploreSections = [
    { id: "exp-uses", title: "What it's for", defaultOpen: true, body: uses },
    {
      id: "exp-works",
      title: "How it works",
      defaultOpen: false,
      body: html`${works}${d.stem ? html`<p class="clue">🔤 Name clue: <b>${d.stem.stem}</b> means “${d.stem.meaning}”.</p>` : ""}`,
    },
    ...(worldTimeline(d).length >= 2 ? [{
      id: "exp-world",
      title: "🌍 Around the world",
      badge: `${worldTimeline(d).length} regions`,
      defaultOpen: false,
      body: timelineSimple(d),
    }] : []),
  ];
  const body = html`
    ${glance}
    ${pic.html}${sourceLine(structureSource, (d.structure || d.sequence || {}).checked)}
    ${renderDossierAccordion(exploreSections)}"""

EXP_MOUNT_OLD = "    body, more }), mount(root) { mountShare(root, d, shareUrl); } };"
EXP_MOUNT_NEW = "    body, more }), mount(root) { mountShare(root, d, shareUrl); return attachDossierControls(root); } };"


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


def _patch_reference_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    imp = 'import { renderDossierGlance, renderDossierAccordion, attachDossierControls } from "./dossier_ui.js";\n'
    if "dossier_ui.js" not in out:
        out = imp + out
    if "renderDossierAccordion(" not in out:
        if REF_OVERVIEW_ANCHOR not in out:
            return "no_match"
        out = out.replace(REF_OVERVIEW_ANCHOR, REF_OVERVIEW_REPLACEMENT, 1)
    if REF_MOUNT_OLD in out:
        out = out.replace(REF_MOUNT_OLD, REF_MOUNT_NEW, 1)
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def _patch_explore_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    imp = 'import { renderDossierGlance, renderDossierAccordion, attachDossierControls } from "./dossier_ui.js";\n'
    if "dossier_ui.js" not in out:
        out = imp + out
    if "renderDossierAccordion(" not in out:
        if EXP_OVERVIEW_ANCHOR not in out:
            return "no_match"
        out = out.replace(EXP_OVERVIEW_ANCHOR, EXP_OVERVIEW_REPLACEMENT, 1)
    if EXP_MOUNT_OLD in out:
        out = out.replace(EXP_MOUNT_OLD, EXP_MOUNT_NEW, 1)
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for rel in [".github/site-fixes/js/dossier_ui.js", "site/js/dossier_ui.js"]:
        p = root / rel
        if rel.startswith(".github/") or (root / "site" / "js").is_dir():
            p.parent.mkdir(parents=True, exist_ok=True)
            old = p.read_text(encoding="utf-8") if p.is_file() else None
            if old != DOSSIER_UI_JS:
                p.write_text(DOSSIER_UI_JS, encoding="utf-8")
                res[rel] = "updated"
            else:
                res[rel] = "unchanged"
    gh_css = root / ".github" / "site-fixes" / "css" / "dossier_ui.css"
    gh_css.parent.mkdir(parents=True, exist_ok=True)
    if not gh_css.is_file() or gh_css.read_text(encoding="utf-8") != DOSSIER_UI_CSS:
        gh_css.write_text(DOSSIER_UI_CSS, encoding="utf-8")
        res[".github/site-fixes/css/dossier_ui.css"] = "updated"
    else:
        res[".github/site-fixes/css/dossier_ui.css"] = "unchanged"

    res["site/css/reference.css"] = _upsert_css_block(root / "site/css/reference.css", DOSSIER_UI_CSS)
    res["site/css/explore.css"] = _upsert_css_block(root / "site/css/explore.css", DOSSIER_UI_CSS)
    res["site/js/reference.js"] = _patch_reference_js(root / "site/js/reference.js")
    res["site/js/explore.js"] = _patch_explore_js(root / "site/js/explore.js")
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/css/reference.css").write_text("/* ref */\n", encoding="utf-8")
        (root / "site/css/explore.css").write_text("/* exp */\n", encoding="utf-8")
        (root / "site/js/reference.js").write_text(
            'import { html, raw, ext, sourceLine } from "./ui.js";\nexport async function drugPage(id, sub) {\n'
            + REF_OVERVIEW_ANCHOR + "\n  return { html: '',\n" + REF_MOUNT_OLD + "\n}\n",
            encoding="utf-8",
        )
        (root / "site/js/explore.js").write_text(
            'import { html, sourceLine } from "./ui.js";\nexport async function medicine(id, sub) {\n'
            + EXP_OVERVIEW_ANCHOR + "\n    ${sharePanel(d, shareUrl, { simple: true })}`;\n  return { html: page({\n" + EXP_MOUNT_OLD + "\n}\n",
            encoding="utf-8",
        )
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        for rel in ("site/js/dossier_ui.js", "site/js/reference.js", "site/js/explore.js"):
            txt = (root / rel).read_text(encoding="utf-8")
            assert "MutationObserver" not in txt
            assert "var(--card" not in txt
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for rel in ("site/js/dossier_ui.js", "site/js/reference.js", "site/js/explore.js"):
                subprocess.run(["node", "--check", str(root / rel)], check=True)
        print("DRUG_DOSSIER_MOBILE_UI_WIRING_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire drug dossier At-a-Glance & collapsible panels")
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
