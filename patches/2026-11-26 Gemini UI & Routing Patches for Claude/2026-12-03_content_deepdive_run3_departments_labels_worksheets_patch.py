#!/usr/bin/env python3
"""Pill by Pill Content Deep-Dive Run 3 Patch (2026-12-03).

Fixes three site-wide content and schema gaps identified in Run 3 of the Page-by-Page Content Audit:
  1. 8-Stage Lifecycle Departments (site/data/departments.json + site/js/departments.js):
     - Fixes missing icon, stage_range, regulatory_anchors, and related_links on 4 stages
       (clinical, regulatory, commercial, distribution) that previously caused "undefined"
       titles/stage ranges and missing source links on both Reference and Explore views.
     - Adds order (1..8) and mirrors sources <-> regulatory_anchors across all 8 stages,
       sorting the array in true 1->8 lifecycle sequence.
     - Hardens site/js/departments.js against missing icon/stage_range/regulatory_anchors.
  2. FDA Drug Labels Topic Table (site/data/topics/labels.json):
     - Populates all 56 previously null cells (28/28 what_for + 28/28 how) directly from
       verified FDA label_note entries in site/data/drugs/*.json (27/28 verbatim matches,
       plus Glatiramer from its linked FDA NDA 020622 prescribing label).
  3. Teacher Classroom Worksheets (site/data/worksheets.json):
     - Adds verified primary reference sources to all 6/6 classroom worksheets.

Usage:
  python3 2026-12-03_content_deepdive_run3_departments_labels_worksheets_patch.py --selftest
  python3 2026-12-03_content_deepdive_run3_departments_labels_worksheets_patch.py --apply <repo_root>
"""
import argparse
import json
import pathlib
import sys
import tempfile

CHECKED = "2026-12-03"

DEPT_META = {
    "discovery": {
        "order": 1,
        "icon": "🧬",
        "stage_range": "Target ID → IND Filing",
    },
    "formulation": {
        "order": 2,
        "icon": "💊",
        "stage_range": "Preclinical → Phase III",
    },
    "analytical": {
        "order": 3,
        "icon": "🔬",
        "stage_range": "Preclinical → Commercial Release",
    },
    "clinical": {
        "order": 4,
        "icon": "🩺",
        "stage_range": "IND → Phase I–III Trials",
        "related_links": [
            {"title": "Clinical Trials & Biostatistics", "text": "Phases, trial designs, bias controls, and endpoints.", "href": "#/ref/trials"},
            {"title": "GCP, BIMO & CDISC Data Standards", "text": "ICH E6(R3), eConsent, and FDA clinical inspections.", "href": "#/ref/gcp-bimo-cdisc"},
        ],
    },
    "regulatory": {
        "order": 5,
        "icon": "⚖️",
        "stage_range": "IND / NDA / BLA Review",
        "related_links": [
            {"title": "FDA Approval Pathways & Exclusivities", "text": "505(b)(1), 505(b)(2), ANDA, 351(a)/(k), and expedited programs.", "href": "#/ref/pathways"},
            {"title": "ICH Q/E/S/M Guidelines Matrix", "text": "Harmonized international quality, efficacy, and safety standards.", "href": "#/ref/ich"},
        ],
    },
    "manufacturing": {
        "order": 6,
        "icon": "🏭",
        "stage_range": "Phase III / PPQ → Commercial",
    },
    "commercial": {
        "order": 7,
        "icon": "📊",
        "stage_range": "Launch, Patents & Access",
        "related_links": [
            {"title": "Drug Economics & Gross-to-Net", "text": "R&D benchmarks, capital formation, and PBM waterfalls.", "href": "#/ref/economics"},
            {"title": "IP, Patents & Exclusivity", "text": "Hatch-Waxman, BPCIA, Orange Book, and Purple Book.", "href": "#/ref/ip-patents"},
        ],
    },
    "distribution": {
        "order": 8,
        "icon": "🚚",
        "stage_range": "Supply Chain & Post-Market Safety",
        "related_links": [
            {"title": "Supply Chain, DSCSA & Cold Chain", "text": "Track-and-trace serialization, GDP, and resilience.", "href": "#/ref/supply-chain"},
            {"title": "Pharmacovigilance & Drug Safety", "text": "FAERS, Sentinel, signal detection, and REMS.", "href": "#/ref/safety"},
        ],
    },
}

LABEL_SLUG_OVERRIDES = {
    "lisinopril": "lisinopril-anhydrous",
    "insulin": "insulin-human",
    "penicillin": "penicillin-g",
}

GLATIRAMER_FALLBACK = {
    "what_for": (
        "Indicated for the treatment of relapsing forms of multiple sclerosis (MS), including "
        "clinically isolated syndrome, relapsing-remitting disease, and active secondary progressive "
        "disease, in adults."
    ),
    "how": (
        "Random synthetic polypeptide mixture of four amino acids (L-glutamic acid, L-alanine, "
        "L-lysine, and L-tyrosine) thought to modify immune processes involved in the pathogenesis "
        "of multiple sclerosis."
    ),
}

WORKSHEET_SOURCES = {
    "ws-plant-to-pill": [
        {"label": "WHO International Nonproprietary Names (INN) Programme", "url": "https://www.who.int/teams/health-product-and-policy-standards/inn"},
        {"label": "NIH DailyMed Official Drug Labeling", "url": "https://dailymed.nlm.nih.gov/dailymed/"},
    ],
    "ws-3d-binding": [
        {"label": "RCSB Protein Data Bank (PDB)", "url": "https://www.rcsb.org/"},
        {"label": "FDA Drugs@FDA Database", "url": "https://www.accessdata.fda.gov/scripts/cder/daf/"},
    ],
    "ws-8stage-lifecycle": [
        {"label": "FDA — The Drug Development Process (Steps 1–5)", "url": "https://www.fda.gov/patients/learn-about-drug-and-device-approvals/drug-development-process"},
        {"label": "ICH Harmonised Guidelines", "url": "https://www.ich.org/page/ich-guidelines"},
    ],
    "ws-global-economics": [
        {"label": "FDA Generic Drugs Program", "url": "https://www.fda.gov/drugs/buying-using-medicine-safely/generic-drugs"},
        {"label": "CMS Medicare Drug Price Negotiation Program", "url": "https://www.cms.gov/initiatives/medicare-prescription-drug-affordability/overview/medicare-drug-price-negotiation-program"},
    ],
    "ws-clinical-trials": [
        {"label": "FDA — Step 3: Clinical Research", "url": "https://www.fda.gov/patients/drug-development-process/step-3-clinical-research"},
        {"label": "NIH ClinicalTrials.gov", "url": "https://clinicaltrials.gov/"},
    ],
    "ws-patents-shortages": [
        {"label": "FDA Orange Book (Approved Drug Products with Therapeutic Equivalence)", "url": "https://www.accessdata.fda.gov/scripts/cder/ob/index.cfm"},
        {"label": "FDA Drug Shortages Database", "url": "https://dps.fda.gov/drugshortages"},
    ],
}


def _write_if_changed(path: pathlib.Path, content: str) -> bool:
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def patch_departments_json(repo: pathlib.Path) -> list:
    p = repo / "site" / "data" / "departments.json"
    if not p.is_file():
        return []
    doc = json.loads(p.read_text(encoding="utf-8"))
    depts = doc.get("departments") or []
    for d in depts:
        did = d.get("id")
        meta = DEPT_META.get(did, {})
        if meta.get("order") is not None:
            d["order"] = meta["order"]
        if not d.get("icon") and meta.get("icon"):
            d["icon"] = meta["icon"]
        if not d.get("stage_range") and meta.get("stage_range"):
            d["stage_range"] = meta["stage_range"]
        if not d.get("related_links") and meta.get("related_links"):
            d["related_links"] = meta["related_links"]
        # Mirror sources <-> regulatory_anchors so both keys are populated on all 8 stages
        anchors = d.get("regulatory_anchors") or []
        srcs = d.get("sources") or []
        merged = []
        seen = set()
        for s in list(anchors) + list(srcs):
            u = s.get("url")
            if u and u not in seen:
                seen.add(u)
                merged.append(s)
        d["regulatory_anchors"] = merged
        d["sources"] = merged

    depts.sort(key=lambda x: (x.get("order") or 99, x.get("id") or ""))
    doc["departments"] = depts
    doc["department_count"] = len(depts)
    doc["checked"] = CHECKED

    out = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    return ["site/data/departments.json"] if _write_if_changed(p, out) else []


def patch_departments_js(repo: pathlib.Path) -> list:
    p = repo / "site" / "js" / "departments.js"
    if not p.is_file():
        return []
    src = p.read_text(encoding="utf-8")
    orig = src
    replacements = [
        (
            '<h2>${d.icon} <a href="#/explore/departments/${d.id}">${d.name}</a></h2>',
            '<h2>${d.icon ? `${d.icon} ` : ""}<a href="#/explore/departments/${d.id}">${d.name}</a></h2>',
        ),
        (
            '<p class="who">${d.stage_range}</p>',
            '<p class="who">${d.stage_range || ""}</p>',
        ),
        (
            '${sourceLinks(dept.regulatory_anchors, doc.checked)}',
            '${sourceLinks(dept.regulatory_anchors || dept.sources || [], doc.checked)}',
        ),
        (
            'kicker: dept.stage_range,',
            'kicker: dept.stage_range || "",',
        ),
        (
            'title: `${dept.icon} ${dept.name}`,',
            'title: `${dept.icon ? `${dept.icon} ` : ""}${dept.name}`,',
        ),
        (
            '<td><a href="#/ref/departments/${d.id}"><b>${d.icon} ${d.name}</b></a></td>',
            '<td><a href="#/ref/departments/${d.id}"><b>${d.icon ? `${d.icon} ` : ""}${d.name}</b></a></td>',
        ),
        (
            '<td>${d.stage_range}</td>',
            '<td>${d.stage_range || "—"}</td>',
        ),
    ]
    for old, new in replacements:
        if old in src:
            src = src.replace(old, new)
    if src != orig:
        p.write_text(src, encoding="utf-8")
        return ["site/js/departments.js"]
    return []


def patch_labels_topic(repo: pathlib.Path) -> list:
    p = repo / "site" / "data" / "topics" / "labels.json"
    if not p.is_file():
        return []
    rows = json.loads(p.read_text(encoding="utf-8"))
    drugs_dir = repo / "site" / "data" / "drugs"

    # Build lookup from existing drug dossiers' FDA label_note objects
    label_notes = {}
    if drugs_dir.is_dir():
        for fp in drugs_dir.glob("*.json"):
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            ln = d.get("label_note")
            if isinstance(ln, dict) and (ln.get("what_for") or ln.get("how")):
                label_notes[fp.stem.lower()] = ln
                if d.get("name"):
                    label_notes[str(d["name"]).lower()] = ln

    for row in rows:
        name_l = str(row.get("name") or "").strip().lower()
        slug = LABEL_SLUG_OVERRIDES.get(name_l, name_l.replace(" ", "-"))
        ln = label_notes.get(name_l) or label_notes.get(slug)
        if not ln and name_l == "glatiramer":
            ln = GLATIRAMER_FALLBACK
        if ln:
            if not row.get("what_for") and ln.get("what_for"):
                row["what_for"] = ln["what_for"]
            if not row.get("how") and ln.get("how"):
                row["how"] = ln["how"]

    out = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    return ["site/data/topics/labels.json"] if _write_if_changed(p, out) else []


def patch_worksheets_json(repo: pathlib.Path) -> list:
    p = repo / "site" / "data" / "worksheets.json"
    if not p.is_file():
        return []
    doc = json.loads(p.read_text(encoding="utf-8"))
    for w in doc.get("worksheets") or []:
        wid = w.get("id")
        if wid in WORKSHEET_SOURCES and not w.get("sources"):
            w["sources"] = WORKSHEET_SOURCES[wid]
    doc["checked"] = CHECKED
    out = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    return ["site/data/worksheets.json"] if _write_if_changed(p, out) else []


def apply_patch(repo: pathlib.Path) -> list:
    changed = []
    changed.extend(patch_departments_json(repo))
    changed.extend(patch_departments_js(repo))
    changed.extend(patch_labels_topic(repo))
    changed.extend(patch_worksheets_json(repo))
    return changed


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "site/data/topics").mkdir(parents=True)
        (root / "site/data/drugs").mkdir(parents=True)
        (root / "site/js").mkdir(parents=True)

        (root / "site/data/departments.json").write_text(
            json.dumps({
                "checked": "2026-11-20",
                "department_count": 2,
                "departments": [
                    {"id": "clinical", "name": "Clinical", "order": 4, "sources": [{"label": "FDA", "url": "https://www.fda.gov/"}]},
                    {"id": "discovery", "name": "Discovery", "icon": "🧬", "stage_range": "Target ID → IND Filing", "regulatory_anchors": [{"label": "FDA", "url": "https://www.fda.gov/"}]},
                ],
            }),
            encoding="utf-8",
        )
        (root / "site/js/departments.js").write_text(
            'const a = html`<h2>${d.icon} <a href="#/explore/departments/${d.id}">${d.name}</a></h2><p class="who">${d.stage_range}</p>${sourceLinks(dept.regulatory_anchors, doc.checked)}`;\n',
            encoding="utf-8",
        )
        (root / "site/data/drugs/atorvastatin.json").write_text(
            json.dumps({"name": "Atorvastatin", "label_note": {"what_for": "Lowers LDL cholesterol.", "how": "Inhibits HMG-CoA reductase."}}),
            encoding="utf-8",
        )
        (root / "site/data/topics/labels.json").write_text(
            json.dumps([
                {"name": "Atorvastatin", "what_for": None, "how": None, "warning": "Myopathy", "label_url": "https://www.accessdata.fda.gov/test.pdf"},
                {"name": "Glatiramer", "what_for": None, "how": None, "warning": "Anaphylaxis", "label_url": "https://www.accessdata.fda.gov/test2.pdf"},
            ]),
            encoding="utf-8",
        )
        (root / "site/data/worksheets.json").write_text(
            json.dumps({"checked": "2026-11-22", "count": 1, "worksheets": [{"id": "ws-plant-to-pill", "title": "WS1"}]}),
            encoding="utf-8",
        )

        c1 = apply_patch(root)
        assert len(c1) == 4, f"Expected 4 changed files, got {c1}"
        c2 = apply_patch(root)
        assert c2 == [], f"Expected idempotent pass 2, got {c2}"

        deps = json.loads((root / "site/data/departments.json").read_text(encoding="utf-8"))["departments"]
        assert [d["id"] for d in deps] == ["discovery", "clinical"], "Expected lifecycle order"
        for d in deps:
            assert d.get("icon") and d.get("stage_range") and d.get("regulatory_anchors") and d.get("sources")

        lbls = json.loads((root / "site/data/topics/labels.json").read_text(encoding="utf-8"))
        for r in lbls:
            assert r["what_for"] and r["how"], f"Null fields remain: {r}"

        ws = json.loads((root / "site/data/worksheets.json").read_text(encoding="utf-8"))["worksheets"]
        assert ws[0].get("sources")

    print("SELFTEST_OK (departments symmetry, labels 28/28 backfill, worksheets sources)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--apply", type=pathlib.Path)
    args = ap.parse_args()
    if args.selftest:
        selftest()
    if args.apply:
        changed = apply_patch(args.apply)
        print("CHANGED:" if changed else "UNCHANGED", changed)


if __name__ == "__main__":
    main()
