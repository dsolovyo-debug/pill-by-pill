// Origin stories gallery (Claude, 2026-11-29). Replaces the patch-built site/js/origins.js
// (copied over it by prepare_pages.py). Changes: filter chips are the 6 umbrella buckets from
// origins_buckets.js (Gemini, 2026-11-28) instead of 40+ raw category strings; each card still
// shows its exact category; the old ?cat=<raw category> links keep working; source links are
// built with html`` items (the old .join(" · ") printed them as raw <a> markup); live count.
import { html } from "./ui.js";
import { getJSON } from "./data.js";
import { groupOriginStories, bucketOriginCategory } from "./origins_buckets.js";

const sep = (items, s) => items.reduce((a, v, i) => html`${a}${i ? s : ""}${v}`, html``);

export async function originsGalleryPage(query) {
  const doc = await getJSON("data/origins_gallery.json");
  const grouped = groupOriginStories(doc.stories || []);
  const all = grouped.stories;
  const rawCat = (query && query.get("cat")) || "";
  const bucket = (query && query.get("b")) || (rawCat ? bucketOriginCategory(rawCat) : "");
  const q = ((query && query.get("q")) || "").trim().toLowerCase();

  const filtered = all.filter((s) => {
    if (rawCat && s.category !== rawCat) return false;
    if (!rawCat && bucket && s.bucket !== bucket) return false;
    if (q && !(`${s.medicine} ${s.category} ${s.simple} ${s.expert}`.toLowerCase().includes(q))) return false;
    return true;
  });
  const current = (id) => (id === bucket && !rawCat) || (!id && !bucket && !rawCat) ? html` aria-current="page"` : "";
  const chip = (href, label, count, cur) =>
    html`<a class="o-chip" href="${href}"${cur}>${label} <span class="o-cnt">${count}</span></a>`;

  return {
    title: `Discovery Origin Stories Gallery (${all.length} Landmark Medicines)`,
    body: html`
      <h1>How Landmark Medicines Were Discovered (${all.length} Stories)</h1>
      <p class="lead">Every story below is verified against primary scientific literature (NIH PMC &amp; NobelPrize.org). Filter by how the medicine was discovered or jump to a random story.</p>
      <nav class="o-chips" aria-label="Filter origin stories by how they were discovered">
        ${chip("#/explore/origins", "All", all.length, current(""))}
        ${grouped.categories.map((c) => chip(`#/explore/origins?b=${c.id}`, c.label, c.count, current(c.id)))}
      </nav>
      <p class="small"><button id="origin-random-btn" type="button">Random discovery story</button>
        ${rawCat ? html` · Showing “${rawCat}” (${filtered.length}) · <a href="#/explore/origins?b=${bucket}">Show the whole group</a>` : ""}</p>
      <div class="cards-grid">
        ${filtered.map((s) => html`<article class="x-panel" id="origin-${s.slug}">
          <h2><a href="#/explore/medicine/${s.slug}/made">${s.medicine}</a></h2>
          <p class="muted small"><a href="#/explore/origins?cat=${encodeURIComponent(s.category)}">${s.category}</a> · Checked ${s.checked}</p>
          <p>${s.simple}</p>
          <p class="muted small">Sources: ${sep((s.sources || []).map((src) => html`<a href="${src.url}" target="_blank" rel="noopener">${src.label}</a>`), " · ")}</p>
        </article>`)}
      </div>
    `,
    afterRender() {
      const btn = document.getElementById("origin-random-btn");
      if (btn && all.length) {
        btn.addEventListener("click", () => {
          const pick = all[Math.floor(Math.random() * all.length)];
          location.hash = `#/explore/medicine/${pick.slug}/made`;
        });
      }
    },
  };
}
