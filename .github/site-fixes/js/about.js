// About popup: the round pill icon at the top left opens it (Dmitry's rule for every app he builds:
// version number, build date, and build/deploy time). js/build_info.js is written by prepare_pages.py
// at deploy time from VERSION + the GitHub Actions run number and the commit being deployed.
import { BUILD } from "./build_info.js";

const fmt = (iso) => {
  try {
    return new Date(iso).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "America/New_York" }) + " ET";
  } catch { return iso; }
};

function dialog() {
  let d = document.getElementById("about-pbp");
  if (d) return d;
  d = document.createElement("dialog");
  d.id = "about-pbp";
  d.className = "about-pbp";
  d.setAttribute("aria-labelledby", "about-pbp-title");
  const rows = [
    ["Version", BUILD.version],
    ["Build date", BUILD.commit_date ? fmt(BUILD.commit_date).replace(/,? \d{1,2}:\d{2}.*$/, "") : "unknown"],
    ["Built and deployed", BUILD.built_at ? fmt(BUILD.built_at) : "local build"],
    ["Commit", BUILD.commit ? BUILD.commit.slice(0, 7) : "local"],
  ];
  d.innerHTML = `<h2 id="about-pbp-title">Pill by Pill</h2>
    <p class="about-lede">The story of the world's medicines, with a source link for every fact.</p>
    <dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${String(v).replace(/[<&]/g, (c) => ({ "<": "&lt;", "&": "&amp;" })[c])}</dd>`).join("")}</dl>
    <p class="about-links"><a href="https://github.com/dsolovyo-debug/pill-by-pill">Source on GitHub</a></p>
    <form method="dialog"><button class="about-close" autofocus>Close</button></form>`;
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
  document.body.append(d);
  return d;
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-about]");
  if (!b) return;
  e.preventDefault();
  const d = dialog();
  if (typeof d.showModal === "function") d.showModal(); else d.setAttribute("open", "");
});
