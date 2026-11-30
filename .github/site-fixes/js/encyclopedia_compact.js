// Site-wide compactifier for v6.1-v6.2 encyclopedia pages:
// Mobile <select> pillar dropdown + keyword filter + collapsible <details> entry cards.
// Wire into shared encyclopedia page renderers via prepare_pages.py.
import { html } from "./ui.js";

/**
 * Render a compact, mobile-friendly pillar filter bar (native <select> on phones,
 * pills on desktop) + keyword filter + Expand/Collapse all controls.
 * @param {Array<{id: string, label: string, count?: number}>} pillars
 * @param {string} activeId
 * @param {{placeholder?: string, totalCount?: number}} [opts]
 */
export function renderPillarFilterBar(pillars, activeId = "all", opts = {}) {
  const list = [{ id: "all", label: "All sections", count: opts.totalCount }, ...(Array.isArray(pillars) ? pillars : [])];
  const placeholder = opts.placeholder || "Filter topics on this page…";

  return html`<section class="pbp-enc-controls" aria-label="Filter sections">
    <div class="pbp-enc-row">
      <label class="pbp-enc-select-wrap">
        <span class="sr-only">Choose section</span>
        <select class="pbp-enc-select" data-enc-pillar-select>
          ${list.map(
            (p) => html`<option value="${p.id}" ${p.id === activeId ? "selected" : ""}>
              ${p.label}${p.count !== undefined ? ` (${p.count})` : ""}
            </option>`
          )}
        </select>
      </label>
      <label class="pbp-enc-search-wrap">
        <span class="sr-only">Filter topics</span>
        <input type="search" class="pbp-enc-search" data-enc-search placeholder="${placeholder}" autocomplete="off" />
      </label>
    </div>

    <div class="pbp-enc-pills" role="group" aria-label="Section filters">
      ${list.map(
        (p) => html`<button
          type="button"
          class="pbp-enc-pill"
          data-enc-pillar="${p.id}"
          aria-pressed="${p.id === activeId ? "true" : "false"}"
        >
          ${p.label}${p.count !== undefined ? html` <span class="pbp-enc-cnt">${p.count}</span>` : ""}
        </button>`
      )}
    </div>

    <div class="pbp-enc-bulk">
      <button type="button" class="pbp-enc-bulk-btn" data-enc-bulk="expand">Expand all</button>
      <button type="button" class="pbp-enc-bulk-btn" data-enc-bulk="collapse">Collapse all</button>
    </div>
  </section>`;
}

/**
 * Render a single encyclopedia entry as a compact collapsible <details> card.
 * Shows title + badge + 1-line teaser by default; full text & sources on tap.
 * @param {{title: string, tag?: string, teaser?: string, bodyHtml: any, open?: boolean}} entry
 */
export function renderCompactEntryCard(entry) {
  return html`<details class="pbp-enc-card" data-pbp-enc-card ${entry.open ? "open" : ""}>
    <summary class="pbp-enc-summary">
      <span class="pbp-enc-head">
        <strong class="pbp-enc-title">${entry.title}</strong>
        ${entry.tag ? html`<span class="pbp-enc-tag">${entry.tag}</span>` : ""}
      </span>
      ${entry.teaser ? html`<span class="pbp-enc-teaser">${entry.teaser}</span>` : ""}
    </summary>
    <div class="pbp-enc-body">${entry.bodyHtml}</div>
  </details>`;
}

/**
 * Wire pillar <select>, pill buttons, keyword search, and Expand/Collapse all buttons.
 * Returns a cleanup callback suitable for view.mount(app).
 */
export function attachEncyclopediaControls(root, callbacks = {}) {
  const el = root && root.querySelector ? root : document;

  const onChange = (ev) => {
    const sel = ev.target && ev.target.matches && ev.target.matches("[data-enc-pillar-select]") ? ev.target : null;
    if (sel && typeof callbacks.onPillar === "function") {
      callbacks.onPillar(sel.value);
    }
  };

  const onClick = (ev) => {
    const pill = ev.target && ev.target.closest ? ev.target.closest("[data-enc-pillar]") : null;
    if (pill && typeof callbacks.onPillar === "function") {
      callbacks.onPillar(pill.dataset.encPillar);
      return;
    }
    const bulk = ev.target && ev.target.closest ? ev.target.closest("[data-enc-bulk]") : null;
    if (bulk) {
      const expand = bulk.dataset.encBulk === "expand";
      el.querySelectorAll("details[data-pbp-enc-card]").forEach((d) => {
        if (expand) d.setAttribute("open", "");
        else d.removeAttribute("open");
      });
    }
  };

  const onInput = (ev) => {
    const inp = ev.target && ev.target.matches && ev.target.matches("[data-enc-search]") ? ev.target : null;
    if (inp && typeof callbacks.onSearch === "function") {
      callbacks.onSearch(inp.value || "");
    }
  };

  el.addEventListener("change", onChange);
  el.addEventListener("click", onClick);
  el.addEventListener("input", onInput);
  return () => {
    el.removeEventListener("change", onChange);
    el.removeEventListener("click", onClick);
    el.removeEventListener("input", onInput);
  };
}
const _TEASER_ABBREV_RE = /\b(?:e\.g|i\.e|U\.S(?:\.C)?|U\.K|C\.F\.R|F\.D\.A|vs|etc|et\s+al|Dr|Mr|Mrs|Ms|Prof|Inc|Ltd|Corp|Co|No|Nos|Vol|Fig|Figs|Sec|Art|Ref|Approx|Rev|Est|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\./gi;

/**
 * Extract an abbreviation-safe first-sentence teaser capped at maxLen characters.
 * @param {string} text
 * @param {number} [maxLen=120]
 */
export function makeTeaser(text, maxLen = 120) {
  const s = String(text || "").trim();
  if (!s) return "";
  const masked = s.replace(_TEASER_ABBREV_RE, (m) => m.replace(/\./g, "\u0000"));
  const first = (masked.split(/(?<=[.!?])\s+/)[0] || masked).replace(/\u0000/g, ".");
  return first.length > maxLen ? `${first.slice(0, maxLen - 3)}…` : first;
}
