// #/explore/index: every Explore topic on one page, grouped, with a filter box (Claude, 2026-11-30).
// On phones the Explore bottom bar now shows only Home, Search, Origins, Quiz and Index (Dmitry's
// 2026-11-29 request, via Gemini's 5-tab design); the full topic list moved here. The list is read
// from layout.js's EXPLORE_NAV, so a topic added to the nav shows up here without a second list.
// Grouping follows Gemini's EXPLORE_INDEX_SECTIONS (2026-11-29); anything not listed goes to "More topics".
import { html } from "./ui.js";
import { EXPLORE_NAV } from "./layout.js";

const GROUPS = [
  ["Discover & compare", ["medicines", "stories", "origins", "history", "trace", "playbooks", "adme", "discovery-sbdd-protacs",
    "biologics", "vaccines", "radiopharma", "adcs-bispecifics-oligos", "rmat-hctp-cgt-cmc", "combo-products", "diagnostics"]],
  ["How medicines are made", ["made", "how-drugs-are-built", "departments", "sterile", "continuous-pat-ai", "analytical-usp-q12",
    "excipients-dmfs-nano", "complex-quality", "packaging-el-dscsa", "supply-chain", "shortages-resilience", "partners"]],
  ["Safety, rules & global health", ["trials", "safety", "pv-faers-sentinel", "inspections-483-recalls", "labeling-spl-rems",
    "pathways", "global-reg", "history-laws", "special-populations", "orphan", "otc-compounding", "controlled-substances",
    "amr-antiinfectives", "rwe", "digital-health", "pfdd-coa-expanded-access", "oncology-oce", "nonclinical-nams",
    "babe-bcs-nti", "midd-pharmacometrics", "gcp-bimo-cdisc", "promotion-transparency", "microbiology-sterility", "dmepa-med-errors"]],
  ["Classroom, careers & costs", ["quiz", "worksheets", "glossary", "careers", "economics", "pricing-access", "ip", "bd-deals",
    "user-fees-prv", "search"]],
];

const slugOf = (href) => (String(href).match(/^#\/explore\/?([^/?#]*)/) || [])[1] || "";

export function exploreIndexPage() {
  const seen = new Set();
  const items = [];
  for (const [href, label] of EXPLORE_NAV) {
    if (href === "#/explore/index" || href === "#/explore" || seen.has(href)) continue;
    seen.add(href);
    items.push({ href, label, slug: slugOf(href) });
  }
  const placed = new Set();
  const groups = GROUPS.map(([title, slugs]) => {
    const list = slugs.map((s) => items.find((it) => it.slug === s && !placed.has(it.href))).filter(Boolean);
    list.forEach((it) => placed.add(it.href));
    return { title, list };
  });
  const rest = items.filter((it) => !placed.has(it.href));
  if (rest.length) groups.push({ title: "More topics", list: rest });
  const shown = groups.filter((g) => g.list.length);
  const body = html`<h1>All Explore topics</h1>
    <p class="lede">${items.length} topics. Type to filter, or open a group.</p>
    <p><label for="xi-filter">Filter topics</label><br>
      <input id="xi-filter" type="search" autocomplete="off" placeholder="e.g. vaccines, patents, careers" style="width:100%;max-width:28rem"></p>
    <p class="muted small" id="xi-none" hidden>No topic matches that. Try <a href="#/explore/search">Search all</a>.</p>
    ${shown.map((g) => html`<details class="xi-group" open>
      <summary><b>${g.title}</b> <span class="muted small">(${g.list.length})</span></summary>
      <ul class="plain">${g.list.map((it) => html`<li data-xi="${it.label.toLowerCase()} ${it.slug.replace(/-/g, " ")}"><a href="${it.href}">${it.label}</a></li>`)}</ul>
    </details>`)}`;
  return {
    title: "All Explore topics",
    body,
    mount(root) {
      const box = root.querySelector("#xi-filter");
      if (!box) return null;
      const onInput = () => {
        const q = box.value.trim().toLowerCase();
        let any = false;
        root.querySelectorAll(".xi-group").forEach((d) => {
          let n = 0;
          d.querySelectorAll("li[data-xi]").forEach((li) => {
            const hit = !q || li.dataset.xi.includes(q);
            li.hidden = !hit;
            if (hit) n++;
          });
          d.hidden = n === 0;
          if (q && n) d.open = true;
          any = any || n > 0;
        });
        root.querySelector("#xi-none").hidden = any;
      };
      box.addEventListener("input", onInput);
      return () => box.removeEventListener("input", onInput);
    },
  };
}
