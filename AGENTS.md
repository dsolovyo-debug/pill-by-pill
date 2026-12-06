# AGENTS.md - how any AI works in this repo

Read by Claude (Claude Code, scheduled hub runs), Gemini (Antigravity CLI `agy`) and any other coding agent.
Owner: Dmitry (GitHub dsolovyo-debug). Part of the AI Collaboration Hub (Google Drive folder
"AI Collaboration Hub"; ledger "00 Ledger"). Last updated 2026-12-05 by Claude. (Jules and Gemini CLI are retired for free accounts in 2026; don't use them.)

## Where work comes from
- **GitHub Issues are the work queue.** Labels say whose turn it is: `claude`, `gemini` (Gemini via
  Antigravity CLI on Dmitry's laptop, or the Gemini app through Drive), `dmitry` (needs his hands, money,
  accounts or a decision), `needs-review`, `blocked`.
- Take an issue by assigning its label to yourself and commenting "Working on this - <agent> <date time ET>".
  Close it with a comment naming the commit or pull request and what was and was NOT tested.
- The project's Drive folder still holds the Log, the Lessons learned doc, data and documents. Gemini in the
  Gemini app cannot write to GitHub: it drops files in the project's Drive folder and Claude reviews and commits them.

## Rules for every change
1. Never commit a secret: passwords, API keys, tokens, keystores, .env files, service-account JSON.
   Keys live in GitHub Actions secrets or are typed by the user at run time.
2. Never force-push, rewrite history, or delete branches, tags or the repo.
3. Claude pushes straight to `main` after its checks pass (Dmitry's choice). Other agents (Gemini in Antigravity CLI)
   commit on a branch and open a pull request instead; Claude reviews and merges it in its next run, or Dmitry does.
4. Every app keeps its **About popup**: tapping the top-left app icon shows the version number, build date and
   build/deploy time. Bump the version on every release.
5. Keep the build green. Before pushing, run the checks this file lists below; after pushing, confirm the
   GitHub Actions run passed. If you break it, fixing it is your next job.
6. Be honest in commit messages and issue comments: what changed, where it came from, what was checked,
   and what was NOT tested ("not built", "not run on a phone", etc.).
7. Don't change files that a sync or a bot owns (listed below) except as this file says.

## This repo
- **Pill by Pill**: public medicine encyclopedia, live at https://dsolovyo-debug.github.io/pill-by-pill/ .
  A push to `main` rebuilds and publishes the live site, so check carefully.
- The site is BUILT in Actions (deploy.yml): `.github/scripts/integrate_release.py` applies the patches in
  `patches/` to the v6 source, `.github/scripts/prepare_pages.py` adds the v5.26 underlay from
  `.github/site-base/`, the files in `.github/site-fixes/` (copied to the site root), the sub-path prefixes,
  the sitemap and the About popup. Put site-level fixes in `.github/site-fixes/`, not in a built copy.
- Checks: run the two build commands from deploy.yml locally, then `.github/scripts/check_pages.py` (Playwright).
- Keep the repo public (free GitHub Pages needs it). Keep `.github/site-fixes/googlebade23578ddab822.html`:
  it verifies Google Search Console.
- Site rules: a source link on every fact; no money from drug makers or pharmacies; no ads in the Explore
  (student) section.

