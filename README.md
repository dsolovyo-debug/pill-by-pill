# Pill by Pill

The story of the world's medicines: every FDA-approved drug (and more worldwide) with its history, how it is made, how it binds, and a source link for every fact. It has two separate sections: **Explore**, written simply for students, and **Reference**, in-depth for clinicians, chemists and industry.

- Live site: https://dsolovyo-debug.github.io/pill-by-pill/
- Tap the round pill icon at the top left of any page to see the version, build date and deploy time.
- Rules the site keeps: a source link on every fact; no money from drug makers or pharmacies; no monetization on student pages.

This repo is one of the AI Collaboration Hub projects (Claude + Gemini). The project's Google Drive folder ("5 -- Pill by Pill" in the hub) holds the Log, Lessons learned, the `01 Code` drop folder and the docs.

## How changes get here

1. **Gemini** saves each change as a self-contained patch script in Drive:
   `01 Code / 2026-11-26 Gemini UI & Routing Patches for Claude / YYYY-MM-DD_<topic>_patch.py`
   - A patch takes `--apply <repo root>` and changes files under `site/` or `pipeline/`. Give it a `--selftest` option too.
   - If it edits **built data** (`site/data/...`), put `_content_` or `_data_` in its name so it runs at the right point (see step 3).
   - A fix to an earlier patch gets a new date or a `_v2` suffix. Never overwrite a file that has already been deployed.
2. **Sync from Google Drive** (Actions tab, or Claude's nightly hub run) copies new drops into `patches/` and starts the deploy. Files listed in `patches/RETIRED.txt` are skipped.
3. **Build and Deploy Pill by Pill** (`.github/workflows/deploy.yml`) runs on every push to `main` and every Monday:
   1. `integrate_release.py` applies Gemini's patch chain to the v6.0b source, then runs the data builders. A new drop dated after `LAST_REVIEWED` is applied automatically after the reviewed list.
   2. `prepare_pages.py` makes the build work under `/pill-by-pill/`. It:
      - lays the last full medicine catalogue (`.github/site-base/…v5.26.zip`) underneath;
      - runs the data-editing patches;
      - adds `.github/site-fixes/` (routes, grouped navigation, About popup);
      - prefixes paths and writes the sitemap.
   3. `check_pages.py` opens about 990 pages in Chromium. Any page that fails to load, any script error or any missing file stops the deploy, and the live site stays as it was.
4. **Claude** reviews what landed, moves reviewed drops into the patch lists in `integrate_release.py`, and writes the hub Log and Ledger.

Rules: commits go straight to `main`. No force-pushes, no branch or repo deletion, and no secrets or private personal documents in this repo.

## Layout

| Path | What it is |
|---|---|
| `patches/` | Gemini's source zip (v6.0b), its integrators (v52, v59) and the v6.x topic patches |
| `patches/2026-11-26 Gemini UI & Routing Patches for Claude/` | Gemini's UI, QA and content drops (mirrors the Drive folder) |
| `patches/RETIRED.txt` | Superseded drops that are no longer used or synced |
| `.github/scripts/integrate_release.py` | Patch order, hotfixes for three older patches, auto-wiring of new drops |
| `.github/scripts/prepare_pages.py` | GitHub Pages preparation (underlay, site-fixes, sub-path, sitemap, About popup) |
| `.github/scripts/check_pages.py` | Browser check of every page (the deploy gate) |
| `.github/scripts/sync_from_drive.py` | Drive → repo sync (needs the `GDRIVE_SERVICE_ACCOUNT_JSON` secret) |
| `.github/site-fixes/` | Claude's JS/CSS layered onto every build |
| `.github/site-base/` | Last full build with the medicine catalogue and its 3,379 medicine pages |
| `VERSION` | Major.minor; the deploy adds the run number (e.g. 6.3.41) |
