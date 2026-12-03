#!/usr/bin/env python3
"""Pill by Pill Patch: Wire Mobile Controls, Speed/Labels/Reset & Legend Drawer into 3D Binding Viewer.

Wires `binding_viewer_ui.js` and `binding_viewer_ui.css` directly into `site/js/binding.js`:
  - Wraps `<canvas class="bind3d">` in a responsive `.pbp-bind-stage` (`16/10` desktop,
    `4/3` phone) with `touch-action: pan-y` by default + a Rotate-lock toggle button so
    phone users can scroll past the 3D canvas without getting scroll-trapped.
  - Upgrades `.mol3d-bar` with touch-friendly >=40px controls while preserving all existing
    `data-act` hooks (`play`, `restart`, `end`, `save`) and adding:
      * `reset-view` (resets yaw/pitch camera angle)
      * `toggle-labels` (show/hide residue labels to declutter small phone viewports)
      * `cycle-speed` (cycles 1x -> 1.5x -> 0.5x playback speed)
      * `toggle-scroll` (locks/unlocks touch drag vs page scroll on phones)
      * PDB badge (`PDB <ID>`) when available.
  - Moves the contact color key and notes into a collapsible `<details class="pbp-bind-legend">`
    drawer (collapsed on phones <= 640px, open on desktop > 640px).
  - Appends CSS cleanly (zero `var(--card)`, dark-mode safe) to `site/css/base.css` and
    `.github/site-fixes/css/binding_viewer_ui.css`.

Usage:
  python3 2026-12-03_binding_3d_viewer_mobile_wiring_patch.py --selftest
  python3 2026-12-03_binding_3d_viewer_mobile_wiring_patch.py --apply /path/to/repo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

MARKER_START = "/* pbp-binding-viewer-v2:start */"
MARKER_END = "/* pbp-binding-viewer-v2:end */"

BINDING_VIEWER_UI_JS = r"""// Mobile-first toolbar & collapsible legend drawer helpers for 3D drug-target binding animations.
import { html, raw } from "./ui.js";

/**
 * Render the responsive 3D binding viewer chrome (canvas stage, caption, toolbar, legend drawer).
 * Preserves `.bind3d`, `.bind-caption`, `.mol3d-bar`, and `data-act="play|restart|end|save"`.
 */
export function renderBindingChrome({ drugName = "The drug", hasCovalent = false, pdbId = "", simple = false } = {}) {
  const swatches = [
    ...(hasCovalent ? [{ color: "#c92a2a", label: "Covalent bond (chemically joined)" }] : []),
    { color: "#1c7ed6", label: simple ? "Polar contact (pulling together)" : "Polar contact (N/O ≤ 3.5 Å)" },
    { color: "#e8590c", label: simple ? "Snug fit (non-polar)" : "Non-polar contact (C ≤ 4.0 Å)" },
    { color: "#7048e8", label: simple ? "Metal grip" : "Metal contact (≤ 2.8 Å)" },
  ];
  return html`
    <div class="pbp-bind-stage" data-pbp-bind-stage>
      <canvas class="bind3d" width="680" height="460" tabindex="0" aria-label="Animation: ${drugName} entering its binding pocket. Drag or use arrow keys to rotate."></canvas>
    </div>
    <p class="bind-caption" aria-live="off"></p>
    <div class="mol3d-bar pbp-bind-bar" role="toolbar" aria-label="3D binding viewer controls">
      <button type="button" class="pbp-bind-btn pbp-bind-primary" data-act="play" aria-pressed="true">Pause</button>
      <button type="button" class="pbp-bind-btn" data-act="restart">Restart</button>
      <button type="button" class="pbp-bind-btn" data-act="end">All contacts</button>
      <button type="button" class="pbp-bind-btn" data-act="reset-view">Reset view</button>
      <button type="button" class="pbp-bind-btn" data-act="toggle-labels" aria-pressed="true">Labels: On</button>
      <button type="button" class="pbp-bind-btn" data-act="cycle-speed">1x</button>
      <button type="button" class="pbp-bind-btn pbp-bind-touch" data-act="toggle-scroll" aria-pressed="false">Rotate: Tap</button>
      <button type="button" class="pbp-bind-btn" data-act="save" hidden>Save as video</button>
      ${pdbId ? html`<span class="pbp-bind-pdb" aria-label="PDB structure ID">PDB ${String(pdbId).toUpperCase()}</span>` : ""}
    </div>
    <details class="pbp-bind-legend" data-pbp-bind-legend>
      <summary class="pbp-bind-legend-summary">
        <span>Contact legend &amp; controls</span>
        <span class="pbp-bind-hint">Tap to toggle</span>
      </summary>
      <div class="pbp-bind-legend-body">
        <ul class="pbp-bind-swatches">
          ${swatches.map((sw) => html`<li><span class="pbp-swatch" style="background:${sw.color}" aria-hidden="true"></span>${sw.label}</li>`)}
        </ul>
        <p class="pbp-bind-note">Drag across the canvas (or use arrow keys) to turn the binding pocket. On phones, tap <strong>Rotate: Tap</strong> to lock touch rotation while spinning.</p>
      </div>
    </details>
  `;
}

/**
 * Open the legend drawer automatically on desktop viewports (> 640px).
 */
export function initBindingLegendDrawer(root) {
  const el = root && root.querySelector ? root : document;
  if (typeof window !== "undefined" && window.innerWidth > 640) {
    el.querySelectorAll("[data-pbp-bind-legend]").forEach((d) => d.setAttribute("open", ""));
  }
}
"""

BINDING_VIEWER_CSS = f"""{MARKER_START}
.pbp-bind-stage {{
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 10;
  max-height: 500px;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  touch-action: pan-y;
}}
.pbp-bind-stage.is-rotate-locked {{
  touch-action: none;
  box-shadow: 0 0 0 2px var(--accent, #0b7285);
}}
.pbp-bind-stage canvas.bind3d {{
  width: 100%;
  height: 100%;
  display: block;
}}
@media (max-width: 640px) {{
  .pbp-bind-stage {{
    aspect-ratio: 4 / 3;
    max-height: 360px;
  }}
}}
.pbp-bind-bar {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 10px 0 12px;
}}
.pbp-bind-btn {{
  min-height: 40px;
  padding: 6px 11px;
  border-radius: 8px;
  border: 1px solid var(--line, #d9dee8);
  background: var(--paper, #ffffff);
  color: var(--ink, #1b2440);
  font-size: 0.85rem;
  font-weight: 700;
  cursor: pointer;
}}
.pbp-bind-btn[aria-pressed="true"].pbp-bind-touch {{
  background: var(--accent, #0b7285);
  color: var(--accent-ink, #ffffff);
  border-color: var(--accent, #0b7285);
}}
.pbp-bind-primary {{
  background: var(--accent, #0b7285);
  color: var(--accent-ink, #ffffff);
  border-color: var(--accent, #0b7285);
}}
.pbp-bind-pdb {{
  margin-left: auto;
  font-size: 0.8rem;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--bg, #f6f7fb);
  color: var(--ink, #1b2440);
  border: 1px solid var(--line, #d9dee8);
}}
.pbp-bind-legend {{
  border: 1px solid var(--line, #d9dee8);
  border-radius: 10px;
  background: var(--paper, #ffffff);
  padding: 8px 12px;
  margin: 0 0 14px;
}}
.pbp-bind-legend-summary {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-height: 36px;
  cursor: pointer;
  font-weight: 700;
  font-size: 0.9rem;
  list-style: none;
}}
.pbp-bind-legend-summary::-webkit-details-marker {{
  display: none;
}}
.pbp-bind-hint {{
  font-size: 0.78rem;
  font-weight: 500;
  color: var(--muted, #5b6478);
}}
.pbp-bind-legend-body {{
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--line, #d9dee8);
  font-size: 0.88rem;
}}
.pbp-bind-swatches {{
  list-style: none;
  padding: 0;
  margin: 0 0 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}}
.pbp-bind-swatches li {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
}}
.pbp-swatch {{
  width: 11px;
  height: 11px;
  border-radius: 999px;
  display: inline-block;
  flex: 0 0 auto;
}}
.pbp-bind-note {{
  margin: 4px 0 0;
  font-size: 0.84rem;
  color: var(--muted, #5b6478);
}}
{MARKER_END}
"""

BINDING_MOUNT_HEAD_OLD = """export function mountBinding(container, site, info, { simple = false, drugName = "The drug" } = {}) {
  container.innerHTML = `<canvas class="bind3d" width="680" height="460" tabindex="0" aria-label="Animation: ${esc(drugName)} entering its binding pocket. Drag to rotate."></canvas>
    <p class="bind-caption" aria-live="off"></p>
    <div class="mol3d-bar"><button type="button" data-act="play" aria-pressed="true">Play</button><button type="button" data-act="restart">Restart</button>
      <button type="button" data-act="end">Show all contacts</button><button type="button" data-act="save" hidden>Save as video</button>
      <span class="hint">${site.covalent ? `<i class="key covalent"></i> covalent bond ` : ""}<i class="key polar"></i> polar <i class="key nonpolar"></i> non-polar <i class="key metal"></i> metal · drag to turn</span></div>`;
  const canvas = container.querySelector("canvas"), ctx = canvas.getContext("2d"), caption = container.querySelector(".bind-caption");"""

BINDING_MOUNT_HEAD_NEW = """export function mountBinding(container, site, info, { simple = false, drugName = "The drug" } = {}) {
  container.innerHTML = String(renderBindingChrome({ drugName, hasCovalent: Boolean(site.covalent), pdbId: info && info.pdb_id ? info.pdb_id : "", simple }));
  initBindingLegendDrawer(container);
  const stage = container.querySelector("[data-pbp-bind-stage]");
  const canvas = container.querySelector("canvas"), ctx = canvas.getContext("2d"), caption = container.querySelector(".bind-caption");"""

BINDING_STATE_OLD = "  let yaw = 0.5, pitch = -0.25, playing = !reduced, progress = reduced ? 1 : 0, last = performance.now(), frame = 0, drag = null;"
BINDING_STATE_NEW = "  let yaw = 0.5, pitch = -0.25, playing = !reduced, progress = reduced ? 1 : 0, last = performance.now(), frame = 0, drag = null, showLabels = true, speedIdx = 0, rotateLocked = false;\n  const SPEEDS = [1, 1.5, 0.5];"

BINDING_LABELS_OLD = """    ctx.font = "700 13px 'Atkinson Hyperlegible', system-ui, sans-serif"; ctx.textAlign = "center";
    const placed = [];"""
BINDING_LABELS_NEW = """    ctx.font = "700 13px 'Atkinson Hyperlegible', system-ui, sans-serif"; ctx.textAlign = "center";
    const placed = [];
    if (showLabels) {"""

BINDING_LABELS_CLOSE_OLD = """        ctx.fillText(name, lx, ly);
      });
    }
    const line = text(shown, arrive);"""
BINDING_LABELS_CLOSE_NEW = """        ctx.fillText(name, lx, ly);
      });
    }
    }
    const line = text(shown, arrive);"""

BINDING_LOOP_OLD = """    if (playing && !drag) {
      progress += dt / LOOP_SECONDS; yaw += dt * 0.18;"""
BINDING_LOOP_NEW = """    if (playing && !drag) {
      const spd = SPEEDS[speedIdx] || 1;
      progress += (dt * spd) / LOOP_SECONDS; yaw += dt * 0.18 * spd;"""

BINDING_BAR_OLD = """  const sync = () => container.querySelector('[data-act="play"]').setAttribute("aria-pressed", String(playing));
  container.querySelector(".mol3d-bar").addEventListener("click", (e) => {
    const act = e.target.dataset.act;
    if (act === "play") playing = !playing;
    if (act === "restart") { progress = 0; playing = true; }
    if (act === "end") { progress = 1; playing = false; }
    if (act === "save") saveVideo(e.target);
    sync();
  });"""

BINDING_BAR_NEW = """  const sync = () => {
    const playBtn = container.querySelector('[data-act="play"]');
    if (playBtn) { playBtn.setAttribute("aria-pressed", String(playing)); playBtn.textContent = playing ? "Pause" : "Play"; }
    const lblBtn = container.querySelector('[data-act="toggle-labels"]');
    if (lblBtn) { lblBtn.setAttribute("aria-pressed", String(showLabels)); lblBtn.textContent = showLabels ? "Labels: On" : "Labels: Off"; }
    const spdBtn = container.querySelector('[data-act="cycle-speed"]');
    if (spdBtn) spdBtn.textContent = `${SPEEDS[speedIdx]}x`;
    const rotBtn = container.querySelector('[data-act="toggle-scroll"]');
    if (rotBtn) { rotBtn.setAttribute("aria-pressed", String(rotateLocked)); rotBtn.textContent = rotateLocked ? "Rotate: Locked" : "Rotate: Tap"; }
    if (stage) stage.classList.toggle("is-rotate-locked", rotateLocked);
  };
  container.querySelector(".mol3d-bar").addEventListener("click", (e) => {
    const btn = e.target && e.target.closest ? e.target.closest("[data-act]") : null;
    const act = btn ? btn.dataset.act : "";
    if (act === "play") playing = !playing;
    if (act === "restart") { progress = 0; playing = true; }
    if (act === "end") { progress = 1; playing = false; }
    if (act === "reset-view") { yaw = 0.5; pitch = -0.25; }
    if (act === "toggle-labels") showLabels = !showLabels;
    if (act === "cycle-speed") speedIdx = (speedIdx + 1) % SPEEDS.length;
    if (act === "toggle-scroll") rotateLocked = !rotateLocked;
    if (act === "save") saveVideo(btn);
    sync();
  });"""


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


def _patch_binding_js(path: pathlib.Path) -> str:
    if not path.is_file():
        return "missing"
    src = path.read_text(encoding="utf-8")
    out = src
    imp = 'import { renderBindingChrome, initBindingLegendDrawer } from "./binding_viewer_ui.js";\n'
    if "binding_viewer_ui.js" not in out:
        out = imp + out
    pairs = [
        (BINDING_MOUNT_HEAD_OLD, BINDING_MOUNT_HEAD_NEW, "renderBindingChrome("),
        (BINDING_STATE_OLD, BINDING_STATE_NEW, "const SPEEDS = [1, 1.5, 0.5];"),
        (BINDING_LABELS_OLD, BINDING_LABELS_NEW, "if (showLabels) {"),
        (BINDING_LABELS_CLOSE_OLD, BINDING_LABELS_CLOSE_NEW, "    }\n    }\n    const line = text(shown, arrive);"),
        (BINDING_LOOP_OLD, BINDING_LOOP_NEW, "const spd = SPEEDS[speedIdx] || 1;"),
        (BINDING_BAR_OLD, BINDING_BAR_NEW, 'act === "reset-view"'),
    ]
    for old, new, marker in pairs:
        if marker in out:
            continue
        if old not in out:
            return "no_match"
        out = out.replace(old, new, 1)
    if out != src:
        path.write_text(out, encoding="utf-8")
        return "updated"
    return "unchanged"


def apply_patch(root: pathlib.Path) -> dict[str, str]:
    res: dict[str, str] = {}
    for rel in [".github/site-fixes/js/binding_viewer_ui.js", "site/js/binding_viewer_ui.js"]:
        p = root / rel
        if rel.startswith(".github/") or (root / "site" / "js").is_dir():
            p.parent.mkdir(parents=True, exist_ok=True)
            old = p.read_text(encoding="utf-8") if p.is_file() else None
            if old != BINDING_VIEWER_UI_JS:
                p.write_text(BINDING_VIEWER_UI_JS, encoding="utf-8")
                res[rel] = "updated"
            else:
                res[rel] = "unchanged"
    gh_css = root / ".github" / "site-fixes" / "css" / "binding_viewer_ui.css"
    gh_css.parent.mkdir(parents=True, exist_ok=True)
    if not gh_css.is_file() or gh_css.read_text(encoding="utf-8") != BINDING_VIEWER_CSS:
        gh_css.write_text(BINDING_VIEWER_CSS, encoding="utf-8")
        res[".github/site-fixes/css/binding_viewer_ui.css"] = "updated"
    else:
        res[".github/site-fixes/css/binding_viewer_ui.css"] = "unchanged"

    res["site/css/base.css"] = _upsert_css_block(root / "site/css/base.css", BINDING_VIEWER_CSS)
    res["site/js/binding.js"] = _patch_binding_js(root / "site/js/binding.js")
    return res


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/js").mkdir(parents=True)
        (root / "site/css").mkdir(parents=True)
        (root / "site/css/base.css").write_text("/* base */\n", encoding="utf-8")
        sample_binding = (
            'import { html, raw, esc } from "./ui.js";\n'
            + BINDING_MOUNT_HEAD_OLD + "\n"
            + BINDING_STATE_OLD + "\n"
            + "  function draw() {\n"
            + BINDING_LABELS_OLD + "\n"
            + "    if (isProtein) {\n      site.ligand.labels.forEach((name) => {\n"
            + BINDING_LABELS_CLOSE_OLD + "\n  }\n"
            + "  function loop(now) {\n"
            + BINDING_LOOP_OLD + "\n    }\n  }\n"
            + BINDING_BAR_OLD + "\n}\n"
        )
        (root / "site/js/binding.js").write_text(sample_binding, encoding="utf-8")
        r1 = apply_patch(root)
        assert all(v == "updated" for v in r1.values()), r1
        r2 = apply_patch(root)
        assert all(v == "unchanged" for v in r2.values()), r2
        for rel in ("site/js/binding_viewer_ui.js", "site/js/binding.js"):
            txt = (root / rel).read_text(encoding="utf-8")
            assert "MutationObserver" not in txt
            assert "var(--card" not in txt
        if shutil.which("node"):
            (root / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
            for rel in ("site/js/binding_viewer_ui.js", "site/js/binding.js"):
                subprocess.run(["node", "--check", str(root / rel)], check=True)
        print("BINDING_3D_VIEWER_MOBILE_WIRING_SELFTEST_OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Wire 3D Binding Viewer mobile controls & legend drawer")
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
