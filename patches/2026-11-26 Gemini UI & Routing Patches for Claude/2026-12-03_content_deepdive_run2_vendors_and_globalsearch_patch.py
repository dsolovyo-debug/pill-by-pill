#!/usr/bin/env python3
"""Pill by Pill Content Deep-Dive Run 2 Patch (2026-12-03).

Fixes two major site-wide content gaps identified in the Page-by-Page Content Audit:
  1. Manufacturers & CDMOs (#/ref/vendors, #/ref/vendor/<fei>, site/data/vendors_index.json,
     site/data/vendors/<fei>.json): Populates 150 real FDA-registered drug
     manufacturing & CDMO facilities across 40 global corporate parents from the
     official FDA DECRS bulk archive (https://www.accessdata.fda.gov/cder/drls_reg.zip,
     downloaded 2026-12-03). Zero PII (personal contacts/emails stripped), zero fabricated
     inspection counts, and live FDA OII Firm Profile deep links per FEI.
  2. Unified Global Search (site/js/global_search.js + site/data/global_search.json):
     Fixes a schema mismatch across all 288 v6.2m-v6.2x encyclopedia entries (which used
     kind/url/href/subtitle instead of group/href_ref/href_explore/summary/keywords),
     eliminating "undefined (N)" headings, href="undefined" 404 links, and "undefined"
     summaries; also indexes all 40 corporate manufacturing parents in Global Search.

Usage:
  python3 2026-12-03_content_deepdive_run2_vendors_and_globalsearch_patch.py --selftest
  python3 2026-12-03_content_deepdive_run2_vendors_and_globalsearch_patch.py --apply <repo_root>
"""
import argparse
import collections
import json
import pathlib
import re
import sys
import tempfile

CHECKED = "2026-12-03"
DECRS_SOURCE_URL = "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
SCOPE_NOTE = (
    "Facility registrations and operations are sourced from the official FDA Drug Establishments "
    "Current Registration Site (DECRS) bulk archive (checked 2026-12-03). Live FDA inspection "
    "classifications and Form 483 records are linked per FEI via the FDA OII Firm Profile. "
    "Sponsor approval counts reflect Drugs@FDA application holders only; contract manufacturing "
    "(CDMO) client relationships in NDA/BLA Module 3 are confidential under 21 CFR 314.430 unless "
    "publicly disclosed and are never inferred here."
)

FDA_DECRS_RECORDS = json.loads(r"""[
  {
    "fei": "0000006898",
    "firm_name": "Baxter, S.A. de C.V.",
    "parent_company": "Baxter / Simtra",
    "city": "Jiutepec",
    "state": "Morelos",
    "country": "Mexico",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000110364",
    "firm_name": "Amgen Manufacturing Limited LLC",
    "parent_company": "Amgen",
    "city": "Juncos",
    "state": "Puerto Rico (PR)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000119390",
    "firm_name": "Cambrex Charles City, Inc",
    "parent_company": "Cambrex",
    "city": "Charles City",
    "state": "Iowa (IA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000158576",
    "firm_name": "Novo Nordisk Pharmaceutical Industries, LP",
    "parent_company": "Novo Nordisk",
    "city": "Clayton",
    "state": "North Carolina (NC)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000171246",
    "firm_name": "Recipharm Uppsala AB",
    "parent_company": "Recipharm",
    "city": "Uppsala",
    "state": "SE-754 50",
    "country": "Sweden",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000183111",
    "firm_name": "Boehringer Ingelheim Promeco S.A. de C.V.",
    "parent_company": "Boehringer Ingelheim",
    "city": "Mexico City",
    "state": "DF",
    "country": "Mexico",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000282452",
    "firm_name": "Teva Czech Industries s.r.o.",
    "parent_company": "Teva Pharmaceuticals",
    "city": "Opava",
    "state": "747 70",
    "country": "Czech Republic",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000440083",
    "firm_name": "Baxter Healthcare Pty Ltd",
    "parent_company": "Baxter / Simtra",
    "city": "Old Toongabbie",
    "state": "NSW",
    "country": "Australia",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000508879",
    "firm_name": "Ajinomoto do Brasil Industria e Comercio de Alimentos Ltda.",
    "parent_company": "Ajinomoto Bio-Pharma",
    "city": "Limeira",
    "state": "Sao Paulo",
    "country": "Brazil",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000513211",
    "firm_name": "Vertex Pharmaceuticals Incorporated",
    "parent_company": "Vertex Pharmaceuticals",
    "city": "Boston",
    "state": "Massachusetts (MA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1000514603",
    "firm_name": "Regeneron Pharmaceuticals, Inc.",
    "parent_company": "Regeneron",
    "city": "Rensselaer",
    "state": "New York (NY)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1025114",
    "firm_name": "Baxter Healthcare Corporation",
    "parent_company": "Baxter / Simtra",
    "city": "Marion",
    "state": "North Carolina (NC)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1033510",
    "firm_name": "Ajinomoto Health & Nutrition North America, Inc.",
    "parent_company": "Ajinomoto Bio-Pharma",
    "city": "Raleigh",
    "state": "North Carolina (NC)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "RELABEL",
      "REPACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1033845",
    "firm_name": "Janssen Pharmaceuticals, Inc.",
    "parent_company": "Johnson & Johnson / Janssen",
    "city": "Athens",
    "state": "Georgia (GA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1112271",
    "firm_name": "Merck Sharp & Dohme LLC",
    "parent_company": "Merck & Co.",
    "city": "Elkton",
    "state": "Virginia (VA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1120199",
    "firm_name": "Fareva Richmond, Inc.",
    "parent_company": "Fareva",
    "city": "Henrico",
    "state": "Virginia (VA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1411365",
    "firm_name": "AbbVie Inc.",
    "parent_company": "AbbVie",
    "city": "North Chicago",
    "state": "Illinois (IL)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1710165",
    "firm_name": "Corden Pharma Colorado, Inc.",
    "parent_company": "CordenPharma",
    "city": "Boulder",
    "state": "Colorado (CO)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "1819470",
    "firm_name": "Eli Lilly and Company",
    "parent_company": "Eli Lilly",
    "city": "Indianapolis",
    "state": "Indiana (IN)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "2220525",
    "firm_name": "Hikma Pharmaceuticals USA Inc.",
    "parent_company": "Hikma Pharmaceuticals",
    "city": "Cherry Hill",
    "state": "New Jersey (NJ)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK",
      "SALVAGE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "2227314",
    "firm_name": "Siegfried USA, LLC",
    "parent_company": "Siegfried",
    "city": "Pennsville",
    "state": "New Jersey (NJ)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "2917293",
    "firm_name": "Genentech, Inc.",
    "parent_company": "Roche / Genentech",
    "city": "South San Francisco",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3000209996",
    "firm_name": "AGC Biologics, Inc.",
    "parent_company": "AGC Biologics",
    "city": "Bothell",
    "state": "Washington (WA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3000298591",
    "firm_name": "Recipharm Leganes SLU",
    "parent_company": "Recipharm",
    "city": "Leganes",
    "state": "Madrid",
    "country": "Spain",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3001027806",
    "firm_name": "Gilead Alberta ULC",
    "parent_company": "Gilead Sciences",
    "city": "Edmonton",
    "state": "Alberta T6S",
    "country": "Canada",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3001686607",
    "firm_name": "Cambrex Karlskoga AB",
    "parent_company": "Cambrex",
    "city": "Karlskoga",
    "state": "",
    "country": "Sweden",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002270322",
    "firm_name": "Vetter Pharma Fertigung GmbH & Co. KG (Ravensburg Schuetzenstrasse)",
    "parent_company": "Vetter Pharma",
    "city": "Ravensburg",
    "state": "Baden-Wuerttemberg",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002561809",
    "firm_name": "Corden Pharma Switzerland LLC",
    "parent_company": "CordenPharma",
    "city": "Liestal",
    "state": "4410",
    "country": "Switzerland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002617771",
    "firm_name": "AstraZeneca Pharmaceuticals LP",
    "parent_company": "AstraZeneca",
    "city": "Frederick",
    "state": "Maryland (MD)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002631703",
    "firm_name": "Fresenius Kabi AB",
    "parent_company": "Fresenius Kabi",
    "city": "Uppsala",
    "state": "Sweden",
    "country": "Sweden",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002653483",
    "firm_name": "Novartis Pharma Stein AG",
    "parent_company": "Novartis / Sandoz",
    "city": "Stein",
    "state": "",
    "country": "Switzerland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002721084",
    "firm_name": "Teva Pharmaceutical Industries Ltd.",
    "parent_company": "Teva Pharmaceuticals",
    "city": "Kfar Saba",
    "state": "",
    "country": "Israel",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806277",
    "firm_name": "AbbVie SRL",
    "parent_company": "AbbVie",
    "city": "Campoverde di Aprilia",
    "state": "Latina",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806336",
    "firm_name": "Ajinomoto Company, Inc.",
    "parent_company": "Ajinomoto Bio-Pharma",
    "city": "Kawasaki",
    "state": "Kanagawa",
    "country": "Japan",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "RELABEL"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806351",
    "firm_name": "Hikma Pharmaceuticals LLC",
    "parent_company": "Hikma Pharmaceuticals",
    "city": "Amman",
    "state": "",
    "country": "Jordan",
    "operations": [
      "API MANUFACTURE"
    ],
    "modalities": [
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806390",
    "firm_name": "Fareva Pau",
    "parent_company": "Fareva",
    "city": "Idron",
    "state": "",
    "country": "France",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806411",
    "firm_name": "AstraZeneca AB",
    "parent_company": "AstraZeneca",
    "city": "Sodertalje",
    "state": "151 36",
    "country": "Sweden",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806419",
    "firm_name": "Simtra Deutschland GmbH",
    "parent_company": "Baxter / Simtra",
    "city": "Halle/Westfalen",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "PARTICLE SIZE REDUCTION",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806438",
    "firm_name": "Pfizer Canada ULC",
    "parent_company": "Pfizer",
    "city": "Brandon",
    "state": "Manitoba R7A",
    "country": "Canada",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806518",
    "firm_name": "Boehringer Ingelheim Pharma GmbH and Co. KG",
    "parent_company": "Boehringer Ingelheim",
    "city": "Biberach an der Riss",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806523",
    "firm_name": "Sandoz GmbH",
    "parent_company": "Novartis / Sandoz",
    "city": "Kundl",
    "state": "Tyrol",
    "country": "Austria",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806546",
    "firm_name": "Catalent Anagni S.R.L.",
    "parent_company": "Catalent",
    "city": "ANAGNI (FONTANA DEL CERASO)",
    "state": "Frosinone",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806560",
    "firm_name": "Roche Diagnostics GmbH",
    "parent_company": "Roche / Genentech",
    "city": "Penzberg",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806602",
    "firm_name": "Bristol-Myers Squibb Pharmaceuticals Limited",
    "parent_company": "Bristol Myers Squibb",
    "city": "Moreton",
    "state": "Wirral CH46",
    "country": "United Kingdom",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806691",
    "firm_name": "CIPLA LIMITED",
    "parent_company": "Cipla",
    "city": "Bengaluru",
    "state": "Karnataka",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806695",
    "firm_name": "Cilag AG",
    "parent_company": "Johnson & Johnson / Janssen",
    "city": "Schaffhausen",
    "state": "",
    "country": "Switzerland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806702",
    "firm_name": "CIPLA LIMITED",
    "parent_company": "Cipla",
    "city": "Pune",
    "state": "Maharashtra",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806710",
    "firm_name": "CIPLA LIMITED",
    "parent_company": "Cipla",
    "city": "Raigad",
    "state": "Maharashtra",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806821",
    "firm_name": "N.V. Organon",
    "parent_company": "Merck & Co.",
    "city": "Oss",
    "state": "5347 JV",
    "country": "Netherlands",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806851",
    "firm_name": "DR. REDDY'S LABORATORIES LIMITED",
    "parent_company": "Dr. Reddy's",
    "city": "Sangareddy",
    "state": "Telangana",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806873",
    "firm_name": "Novo Nordisk Production Ireland Limited",
    "parent_company": "Novo Nordisk",
    "city": "ATHLONE",
    "state": "CO. Westmeath N37",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806888",
    "firm_name": "Eli Lilly Kinsale Limited",
    "parent_company": "Eli Lilly",
    "city": "Kinsale",
    "state": "Co Cork",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002806895",
    "firm_name": "Eli Lilly Italia SPA",
    "parent_company": "Eli Lilly",
    "city": "Sesto Fiorentino",
    "state": "FI",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807014",
    "firm_name": "Fresenius Kabi Austria GmbH",
    "parent_company": "Fresenius Kabi",
    "city": "Linz",
    "state": "/",
    "country": "Austria",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807114",
    "firm_name": "GlaxoSmithKline Manufacturing SpA",
    "parent_company": "GSK",
    "city": "San Polo",
    "state": "Parma",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807173",
    "firm_name": "HIKMA FARMACEUTICA (PORTUGAL), S.A",
    "parent_company": "Hikma Pharmaceuticals",
    "city": "TERRUGEM SINTRA",
    "state": "",
    "country": "Portugal",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807216",
    "firm_name": "Patheon UK Limited",
    "parent_company": "Thermo Fisher / Patheon",
    "city": "Swindon",
    "state": "Sn3 5bz",
    "country": "United Kingdom",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807337",
    "firm_name": "Janssen Pharmaceutica NV",
    "parent_company": "Johnson & Johnson / Janssen",
    "city": "Geel",
    "state": "",
    "country": "Belgium",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807544",
    "firm_name": "Dr. Reddy's Laboratories (EU) Ltd.",
    "parent_company": "Dr. Reddy's",
    "city": "MIRFIELD",
    "state": "West Yorkshire WF14",
    "country": "United Kingdom",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807748",
    "firm_name": "Novo Nordisk A/S - Hax",
    "parent_company": "Novo Nordisk",
    "city": "Gentofte",
    "state": "Hovedstaden",
    "country": "Denmark",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807787",
    "firm_name": "SIEGFRIED ST. VULBAS SAS",
    "parent_company": "Siegfried",
    "city": "SAINT-VULBAS",
    "state": "AUVERGNE RHONE ALPES",
    "country": "France",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002807877",
    "firm_name": "Siegfried Hameln GmbH",
    "parent_company": "Siegfried",
    "city": "Hameln",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002808297",
    "firm_name": "Industrias Qu�micas Falc�n de M�xico, S.A. de C.V. (DR. REDDY'S MEXICO)",
    "parent_company": "Dr. Reddy's",
    "city": "MORELOS",
    "state": "",
    "country": "Mexico",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002808497",
    "firm_name": "Amgen Technology (ireland) Unlimited Company",
    "parent_company": "Amgen",
    "city": "Pottery Road",
    "state": "Dun Laoghaire",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002808846",
    "firm_name": "Vetter Pharma Fertigung GmbH & Co. KG (Langenargen Eisenbahnstrasse)",
    "parent_company": "Vetter Pharma",
    "city": "Langenargen",
    "state": "Baden-Wuerttemberg",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002829723",
    "firm_name": "FAREVA Unterach GmbH",
    "parent_company": "Fareva",
    "city": "Unterach am Attersee",
    "state": "",
    "country": "Austria",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002875226",
    "firm_name": "GlaxoSmithKline Biologicals SA",
    "parent_company": "GSK",
    "city": "Rixensart",
    "state": "",
    "country": "Belgium",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002880938",
    "firm_name": "CORDEN PHARMA SPA",
    "parent_company": "CordenPharma",
    "city": "Caponago",
    "state": "",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002949085",
    "firm_name": "DR. REDDY'S LABORATORIES LIMITED",
    "parent_company": "Dr. Reddy's",
    "city": "Srikakulam",
    "state": "Andhra Pradesh",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3002957541",
    "firm_name": "Sun Pharmaceutical Industries Limited (formerly known as Sun Pharmaceutical Medicare Limited)",
    "parent_company": "Sun Pharmaceutical",
    "city": "Halol Panchmahal",
    "state": "Gujarat",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003000472",
    "firm_name": "AstraZeneca Nijmegen B.V.",
    "parent_company": "AstraZeneca",
    "city": "Nijmegen",
    "state": "6545 CG",
    "country": "Netherlands",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003063819",
    "firm_name": "AstraZeneca Dunkerque Production",
    "parent_company": "AstraZeneca",
    "city": "Dunkerque",
    "state": "",
    "country": "France",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003065803",
    "firm_name": "Patheon Italia S.p.A.",
    "parent_company": "Thermo Fisher / Patheon",
    "city": "Monza",
    "state": "",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003091951",
    "firm_name": "Sanofi-Aventis Singapore Pte. Ltd.",
    "parent_company": "Sanofi",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003121602",
    "firm_name": "FAREVA LA VALLEE",
    "parent_company": "Fareva",
    "city": "St Germain Laprade",
    "state": "",
    "country": "France",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003195501",
    "firm_name": "Sanofi-Aventis Deutschland GmbH",
    "parent_company": "Sanofi",
    "city": "Frankfurt am Main",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003227153",
    "firm_name": "Sun Pharmaceutical Industries Limited",
    "parent_company": "Sun Pharmaceutical",
    "city": "Ahilyanagar (formerly known as Ahmednagar)",
    "state": "Maharashtra",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003259844",
    "firm_name": "Sanofi Winthrop Industrie",
    "parent_company": "Sanofi",
    "city": "Le Trait",
    "state": "",
    "country": "France",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003323027",
    "firm_name": "AGC Biologics GmbH",
    "parent_company": "AGC Biologics",
    "city": "Heidelberg",
    "state": "Baden-Wuerttemberg",
    "country": "Germany",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc",
      "biologics"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003608834",
    "firm_name": "Takeda Manufacturing Austria AG",
    "parent_company": "Takeda",
    "city": "Wien",
    "state": "",
    "country": "Austria",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003723076",
    "firm_name": "CAMBREX PROFARMACO MILANO SRL",
    "parent_company": "Cambrex",
    "city": "PAULLO",
    "state": "MILANO",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003809840",
    "firm_name": "Genzyme Ireland Limited",
    "parent_company": "Sanofi",
    "city": "Waterford",
    "state": "X91",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003831171",
    "firm_name": "Catalent Germany Schorndorf GmbH",
    "parent_company": "Catalent",
    "city": "Schorndorf",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003901862",
    "firm_name": "Pfizer Asia Manufacturing Pte Ltd",
    "parent_company": "Pfizer",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3003974846",
    "firm_name": "Organon Heist",
    "parent_company": "Merck & Co.",
    "city": "Heist-op-den-Berg",
    "state": "",
    "country": "Belgium",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004055938",
    "firm_name": "GlaxoSmithKline LLC",
    "parent_company": "GSK",
    "city": "Conshohocken",
    "state": "Pennsylvania (PA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004364014",
    "firm_name": "AbbVie Ireland NL B.V.",
    "parent_company": "AbbVie",
    "city": "Sligo",
    "state": "Co Sligo",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004525072",
    "firm_name": "Lilly del Caribe, Inc.",
    "parent_company": "Eli Lilly",
    "city": "Carolina",
    "state": "Puerto Rico (PR)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004567034",
    "firm_name": "Shanghai Ajinomoto Amino Acid Co., Ltd.",
    "parent_company": "Ajinomoto Bio-Pharma",
    "city": "Shanghai",
    "state": "Shanghai",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004664162",
    "firm_name": "Takeda Pharmaceutical Company Limited",
    "parent_company": "Takeda",
    "city": "Hikari",
    "state": "Yamaguchi",
    "country": "Japan",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004708748",
    "firm_name": "AGC Biologics A/S",
    "parent_company": "AGC Biologics",
    "city": "Soeborg",
    "state": "Copenhagen",
    "country": "Denmark",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004835618",
    "firm_name": "SmithKline Beecham Pharma GmbH & Co. KG (dba GlaxoSmithKline Biologicals)",
    "parent_company": "GSK",
    "city": "Dresden",
    "state": "Sachsen",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3004991673",
    "firm_name": "CELGENE CORPORATION",
    "parent_company": "Bristol Myers Squibb",
    "city": "SUMMIT",
    "state": "New Jersey (NJ)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3005479678",
    "firm_name": "Fresenius Kabi iPSUM S.r.l.",
    "parent_company": "Fresenius Kabi",
    "city": "Villadose",
    "state": "RO",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3005889661",
    "firm_name": "Amgen Europe BV",
    "parent_company": "Amgen",
    "city": "NBNT",
    "state": "4817 ZK",
    "country": "Netherlands",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3005925062",
    "firm_name": "Boehringer Ingelheim Fremont, Inc.",
    "parent_company": "Boehringer Ingelheim",
    "city": "Fremont",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3005987757",
    "firm_name": "Vetter Pharma Fertigung GmbH & Co. KG (Ravensburg Mooswiesen)",
    "parent_company": "Vetter Pharma",
    "city": "Ravensburg",
    "state": "Baden-Wuerttemberg",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006323509",
    "firm_name": "Celgene International Sarl",
    "parent_company": "Bristol Myers Squibb",
    "city": "Boudry",
    "state": "",
    "country": "Switzerland",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006339887",
    "firm_name": "FUJIFILM Diosynth Biotechnologies Denmark ApS",
    "parent_company": "FUJIFILM Diosynth",
    "city": "Hillerod",
    "state": "",
    "country": "Denmark",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006532186",
    "firm_name": "Lonza Guangzhou Pharmaceutical Ltd.",
    "parent_company": "Lonza",
    "city": "Guangzhou",
    "state": "",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006687027",
    "firm_name": "Takeda Ireland Limited",
    "parent_company": "Takeda",
    "city": "Dublin",
    "state": "Co. Dublin D22",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006709727",
    "firm_name": "GILEAD SCIENCES IRELAND UNLIMITED COMPANY",
    "parent_company": "Gilead Sciences",
    "city": "Carrigtohill",
    "state": "Cork T45",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3006785053",
    "firm_name": "Pfizer Ireland Pharmaceuticals Unlimited Company",
    "parent_company": "Pfizer",
    "city": "Newbridge",
    "state": "W12",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007014398",
    "firm_name": "Corden Pharma GmbH",
    "parent_company": "CordenPharma",
    "city": "Plankstadt",
    "state": "Germany",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007164129",
    "firm_name": "Roche Singapore Technical Operations Pte. Ltd.",
    "parent_company": "Roche / Genentech",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007182567",
    "firm_name": "FUJIFILM Diosynth Biotechnologies UK Ltd",
    "parent_company": "FUJIFILM Diosynth",
    "city": "Billingham",
    "state": "TS23",
    "country": "United Kingdom",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007244131",
    "firm_name": "Takeda Manufacturing Italia SPA",
    "parent_company": "Takeda",
    "city": "Cittaducale (Santa Rufina)",
    "state": "",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007325436",
    "firm_name": "Catalent Ontario Limited",
    "parent_company": "Catalent",
    "city": "Strathroy",
    "state": "Ontario N7G",
    "country": "Canada",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007647000",
    "firm_name": "Novo Nordisk Production Belgium SA",
    "parent_company": "Novo Nordisk",
    "city": "Brussels",
    "state": "",
    "country": "Belgium",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "peptides_oligos"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3007817154",
    "firm_name": "Teva Biotech GmbH",
    "parent_company": "Teva Pharmaceuticals",
    "city": "Ulm",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3008455069",
    "firm_name": "Bristol-Myers Squibb Company",
    "parent_company": "Bristol Myers Squibb",
    "city": "Devens",
    "state": "Massachusetts (MA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3008481334",
    "firm_name": "Hisun Pharmaceutical (Hangzhou) Co., Ltd.",
    "parent_company": "Sun Pharmaceutical",
    "city": "Hangzhou",
    "state": "Zhejiang",
    "country": "China",
    "operations": [
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3009150119",
    "firm_name": "RECIPHARM PHARMASERVICES PRIVATE LIMITED",
    "parent_company": "Recipharm",
    "city": "Bengaluru",
    "state": "KA",
    "country": "India",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3009395771",
    "firm_name": "Sun Pharmaceutical Industries, Inc.",
    "parent_company": "Sun Pharmaceutical",
    "city": "Billerica",
    "state": "Massachusetts (MA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3009560142",
    "firm_name": "Vetter Pharma Fertigung GmbH & Co. KG (Ravensburg Helmut-Vetter-Strasse)",
    "parent_company": "Vetter Pharma",
    "city": "Ravensburg",
    "state": "Baden-Wuerttemberg",
    "country": "Germany",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3009725845",
    "firm_name": "LONZA BIOLOGICS TUAS PTE. LTD.",
    "parent_company": "Lonza",
    "city": "Singapore",
    "state": "Singapore",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3010166641",
    "firm_name": "Clarochem Ireland Limited",
    "parent_company": "Roche / Genentech",
    "city": "Dublin",
    "state": "D15",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3010479596",
    "firm_name": "Samsung Biologics Co., Ltd.",
    "parent_company": "Samsung Biologics",
    "city": "",
    "state": "Korea",
    "country": "South",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3010606982",
    "firm_name": "WuXi Biologics Co., Ltd.",
    "parent_company": "WuXi Biologics / AppTec",
    "city": "Wuxi",
    "state": "Jiangsu",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3010976475",
    "firm_name": "Patheon Biologics Australia Pty Ltd",
    "parent_company": "Thermo Fisher / Patheon",
    "city": "Woolloongabba",
    "state": "Queensland",
    "country": "Australia",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3011255424",
    "firm_name": "Amgen Singapore Manufacturing Pte. Ltd.",
    "parent_company": "Amgen",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3011606091",
    "firm_name": "Pfizer Manufacturing Austria GmbH",
    "parent_company": "Pfizer",
    "city": "Orth an der Donau",
    "state": "Niederosterreich",
    "country": "Austria",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3011684330",
    "firm_name": "REGENERON IRELAND DESIGNATED ACTIVITY COMPANY",
    "parent_company": "Regeneron",
    "city": "Raheen Business Park",
    "state": "",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3011774256",
    "firm_name": "AbbVie Operations Singapore Pte. Ltd.",
    "parent_company": "AbbVie",
    "city": "Singapore",
    "state": "Singapore",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3011948449",
    "firm_name": "FujiFilm Diosynth Biotechnologies Texas, LLC",
    "parent_company": "FUJIFILM Diosynth",
    "city": "College Station",
    "state": "Texas (TX)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012279857",
    "firm_name": "Hikma Pharmaceuticals USA Inc.",
    "parent_company": "Hikma Pharmaceuticals",
    "city": "Bedford",
    "state": "Ohio (OH)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012316957",
    "firm_name": "Avista Pharma Solutions, Inc. dba Cambrex",
    "parent_company": "Cambrex",
    "city": "Longmont",
    "state": "Colorado (CO)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012500679",
    "firm_name": "Janssen Vaccines & Prevention B.V.",
    "parent_company": "Johnson & Johnson / Janssen",
    "city": "Leiden",
    "state": "",
    "country": "Netherlands",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012793444",
    "firm_name": "Lonza AG",
    "parent_company": "Lonza",
    "city": "Visp",
    "state": "",
    "country": "Switzerland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012871330",
    "firm_name": "Gilead Sciences, Inc.",
    "parent_company": "Gilead Sciences",
    "city": "Oceanside",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3012958979",
    "firm_name": "Novartis Singapore Pharmaceutical Manufacturing Pte. Ltd.",
    "parent_company": "Novartis / Sandoz",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3013046521",
    "firm_name": "Siegfried (Nantong) Pharmaceuticals Co., Ltd.",
    "parent_company": "Siegfried",
    "city": "Nantong",
    "state": "Jiangsu",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3013189568",
    "firm_name": "Gilead Sciences, Inc.",
    "parent_company": "Gilead Sciences",
    "city": "La Verne",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3013246506",
    "firm_name": "Fresenius Kabi Horatev CZ s.r.o.",
    "parent_company": "Fresenius Kabi",
    "city": "Hor�tev",
    "state": "Hor�tev",
    "country": "Czech Republic",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3013510604",
    "firm_name": "Novartis Manufacturing LLC",
    "parent_company": "Novartis / Sandoz",
    "city": "Carlsbad",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3013629214",
    "firm_name": "Lonza Houston, Inc",
    "parent_company": "Lonza",
    "city": "Houston",
    "state": "Texas (TX)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3014937058",
    "firm_name": "ModernaTX, Inc.",
    "parent_company": "Moderna",
    "city": "Norwood",
    "state": "Massachusetts (MA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "peptides_oligos",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3015009021",
    "firm_name": "Boehringer Ingelheim Biopharmaceuticals (China) Ltd.",
    "parent_company": "Boehringer Ingelheim",
    "city": "Shanghai",
    "state": "Select State",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3015434301",
    "firm_name": "Catalent Maryland, Inc.",
    "parent_company": "Catalent",
    "city": "Harmans",
    "state": "Maryland (MD)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3015581066",
    "firm_name": "Regeneron Pharmaceuticals, Inc.",
    "parent_company": "Regeneron",
    "city": "East Greenbush",
    "state": "New York (NY)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3017966592",
    "firm_name": "Wuxi Biologics USA, LLC",
    "parent_company": "WuXi Biologics / AppTec",
    "city": "Cranbury",
    "state": "New Jersey (NJ)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3020270660",
    "firm_name": "AGC Biologics SPA",
    "parent_company": "AGC Biologics",
    "city": "Bresso",
    "state": "Milan",
    "country": "Italy",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3022529610",
    "firm_name": "Organon Pharma Mexico, S.A. de C.V.",
    "parent_company": "Merck & Co.",
    "city": "Xochimilco",
    "state": "Ciudad De Mexico",
    "country": "Mexico",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3022537234",
    "firm_name": "FUJIFILM Diosynth Biotechnologies California, Inc.",
    "parent_company": "FUJIFILM Diosynth",
    "city": "Thousand Oaks",
    "state": "California (CA)",
    "country": "United States",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "RELABEL",
      "REPACK"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3022550801",
    "firm_name": "Cipla (Jiangsu) Pharmaceutical Co., Ltd.",
    "parent_company": "Cipla",
    "city": "Qidong",
    "state": "Jiangsu",
    "country": "China",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK"
    ],
    "modalities": [
      "analytical_qc"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3026506583",
    "firm_name": "WuXi Biologics Ireland Limited",
    "parent_company": "WuXi Biologics / AppTec",
    "city": "Dundalk",
    "state": "Louth A91",
    "country": "Ireland",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE",
      "MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3030155316",
    "firm_name": "MODERNA BIOTECH SPAIN SL.",
    "parent_company": "Moderna",
    "city": "MADRID",
    "state": "",
    "country": "Spain",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc",
      "biologics",
      "peptides_oligos"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3031555846",
    "firm_name": "Teva Pharmaceutical Works Private Limited Company",
    "parent_company": "Teva Pharmaceuticals",
    "city": "Debrecen",
    "state": "",
    "country": "Hungary",
    "operations": [
      "ANALYSIS",
      "API MANUFACTURE"
    ],
    "modalities": [
      "analytical_qc",
      "small_molecule_api"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3032710919",
    "firm_name": "WuXi Biologics Germany GmbH",
    "parent_company": "WuXi Biologics / AppTec",
    "city": "Wuppertal",
    "state": "",
    "country": "Germany",
    "operations": [
      "ANALYSIS"
    ],
    "modalities": [
      "analytical_qc",
      "biologics"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  },
  {
    "fei": "3035338829",
    "firm_name": "Thermo Fisher Biopharma Services PTE. LTD",
    "parent_company": "Thermo Fisher / Patheon",
    "city": "Singapore",
    "state": "",
    "country": "Singapore",
    "operations": [
      "ANALYSIS",
      "LABEL",
      "MANUFACTURE",
      "PACK",
      "STERILIZE"
    ],
    "modalities": [
      "analytical_qc",
      "sterile_injectable"
    ],
    "stages": [
      "commercial"
    ],
    "url": "https://www.fda.gov/drugs/drug-approvals-and-databases/drug-establishments-current-registration-site-decrs"
  }
]""")

OP_TO_MODALITY = [
    (re.compile(r"\bapi\b|active pharmaceutical|bulk drug|synthesis", re.I), "small_molecule_api"),
    (re.compile(r"tablet|capsule|oral solid|granul|compress", re.I), "oral_solid"),
    (re.compile(r"sterile|steriliz|inject|aseptic|lyophil|fill[- ]?finish|parenteral", re.I), "sterile_injectable"),
    (re.compile(r"biolog|monoclonal|mab|recombinant|cell culture|ferment|vaccine", re.I), "biologics"),
    (re.compile(r"peptide|oligonucleot|rna|sirna|antisense", re.I), "peptides_oligos"),
    (re.compile(r"analy|testing|quality control|\bqc\b|microbiolog|stability", re.I), "analytical_qc"),
]

OP_TO_STAGE = [
    (re.compile(r"preclinical|\bglp\b|toxicol|research|discovery", re.I), "preclinical"),
    (re.compile(r"phase\s*(1|i|2|ii)|clinical\s*supply|investigational", re.I), "phase1_2"),
    (re.compile(r"phase\s*(3|iii)|\bppq\b|validation|scale[- ]?up", re.I), "phase3_ppq"),
    (re.compile(r"manufacture|pack|label|steril|api|commercial|analysis", re.I), "commercial"),
]


def _region_of(country: str) -> str:
    c = (country or "").strip().upper()
    if c in ("US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA"):
        return "US"
    if c in ("CA", "CANADA", "MX", "MEXICO", "PR", "PUERTO RICO"):
        return "North America (non-US)"
    if c in (
        "DE", "GERMANY", "FR", "FRANCE", "CH", "SWITZERLAND", "IT", "ITALY", "IE", "IRELAND",
        "GB", "UK", "UNITED KINGDOM", "NL", "NETHERLANDS", "BE", "BELGIUM", "ES", "SPAIN",
        "SE", "SWEDEN", "DK", "DENMARK", "AT", "AUSTRIA", "PL", "POLAND", "HU", "HUNGARY",
        "SI", "SLOVENIA", "CZ", "CZECH REPUBLIC", "PT", "PORTUGAL", "FI", "FINLAND", "NO", "NORWAY",
    ):
        return "Europe"
    if c in (
        "IN", "INDIA", "CN", "CHINA", "JP", "JAPAN", "KR", "SOUTH KOREA", "KOREA, REPUBLIC OF",
        "SG", "SINGAPORE", "TW", "TAIWAN", "AU", "AUSTRALIA",
    ):
        return "Asia-Pacific"
    return "Other / Global"


def _infer_tags(ops: list, rules: list) -> list:
    joined = " ; ".join(str(x) for x in (ops or []))
    out = []
    for rx, tag in rules:
        if rx.search(joined) and tag not in out:
            out.append(tag)
    return out


def _sponsor_counts(data_dir: pathlib.Path) -> dict:
    counts = collections.Counter()
    drugs_dir = data_dir / "drugs"
    if not drugs_dir.is_dir():
        return {}
    for fp in drugs_dir.glob("*.json"):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        us = d.get("us") or {}
        apps = us.get("applications") or []
        seen = set()
        for row in apps:
            if isinstance(row, list) and len(row) >= 3 and row[2]:
                sp = str(row[2]).strip().upper()
                if sp and sp not in seen:
                    seen.add(sp)
                    counts[sp] += 1
    return dict(counts)


def _write_if_changed(path: pathlib.Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def patch_vendors_data(repo: pathlib.Path) -> list:
    changed = []
    raw_dir = repo / "raw"
    data_dir = repo / "site" / "data"
    vendors_dir = data_dir / "vendors"

    # 1. Write raw/fda_decrs.json so future pipeline/build_vendors.py runs pick it up too
    raw_text = json.dumps(FDA_DECRS_RECORDS, ensure_ascii=False, indent=2) + "\n"
    if _write_if_changed(raw_dir / "fda_decrs.json", raw_text):
        changed.append("raw/fda_decrs.json")

    sponsor_map = _sponsor_counts(data_dir)
    index_rows = []
    sites_written = 0

    for r in FDA_DECRS_RECORDS:
        fei = r["fei"]
        ops = sorted(set(r.get("operations") or []))
        mods = sorted(set(_infer_tags(ops, OP_TO_MODALITY) + list(r.get("modalities") or [])))
        if not mods:
            mods = ["oral_solid"]
        stages = sorted(set(_infer_tags(ops, OP_TO_STAGE) + list(r.get("stages") or ["commercial"])))
        region = _region_of(r.get("country", ""))
        sp_cnt = sponsor_map.get(r["firm_name"].upper(), 0)
        site_obj = {
            "fei": fei,
            "firm_name": r["firm_name"],
            "parent_company": r["parent_company"],
            "city": r.get("city", ""),
            "state": r.get("state", ""),
            "country": r.get("country", ""),
            "region": region,
            "operations": ops,
            "modalities": mods,
            "stages": stages,
            "inspections": [],
            "counts": {"total": 0, "NAI": 0, "VAI": 0, "OAI": 0},
            "latest_inspection": None,
            "latest_classification": None,
            "form_483_count": 0,
            "top_483_themes": [],
            "warning_letters": [],
            "ema_gmp": None,
            "sponsor_approvals": {
                "drugs_count": sp_cnt,
                "note": SCOPE_NOTE,
            },
            "sources": [
                {"label": "FDA DECRS Drug Establishments Registration", "url": DECRS_SOURCE_URL},
                {"label": f"FDA OII Firm Profile (FEI {fei})", "url": f"https://datadashboard.fda.gov/oii/firmprofile.htm?FEIs={fei}"},
            ],
            "checked": CHECKED,
        }
        site_text = json.dumps(site_obj, ensure_ascii=False, indent=2) + "\n"
        if _write_if_changed(vendors_dir / f"{fei}.json", site_text):
            sites_written += 1

        index_rows.append({
            "fei": fei,
            "firm_name": site_obj["firm_name"],
            "parent_company": site_obj["parent_company"],
            "city": site_obj["city"],
            "country": site_obj["country"],
            "region": region,
            "stages": stages,
            "modalities": mods,
            "total_inspections": 0,
            "nai": 0,
            "vai": 0,
            "oai": 0,
            "latest_inspection": None,
            "latest_classification": None,
            "form_483_count": 0,
            "warning_letter_count": 0,
            "ema_status": "",
        })

    if sites_written:
        changed.append(f"site/data/vendors/*.json ({sites_written} files)")

    parents = {}
    for r in index_rows:
        p = r["parent_company"]
        pk = p.upper()
        if pk not in parents:
            parents[pk] = {
                "parent_company": p,
                "site_count": 0,
                "feis": [],
                "regions": set(),
                "modalities": set(),
                "stages": set(),
                "total_inspections": 0,
                "nai": 0,
                "vai": 0,
                "oai": 0,
                "form_483_count": 0,
                "warning_letter_count": 0,
            }
        pr = parents[pk]
        pr["site_count"] += 1
        pr["feis"].append(r["fei"])
        if r.get("region"):
            pr["regions"].add(r["region"])
        pr["modalities"].update(r.get("modalities") or [])
        pr["stages"].update(r.get("stages") or [])

    parent_rollups = [
        {
            **{k: v for k, v in pr.items() if not isinstance(v, set)},
            "regions": sorted(pr["regions"]),
            "modalities": sorted(pr["modalities"]),
            "stages": sorted(pr["stages"]),
        }
        for pr in sorted(parents.values(), key=lambda x: (-x["site_count"], x["parent_company"]))
    ]

    index_payload = {
        "checked": CHECKED,
        "parent_rollups": parent_rollups,
        "count": len(index_rows),
        "scope_note": SCOPE_NOTE,
        "rows": index_rows,
    }
    idx_text = json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n"
    if _write_if_changed(data_dir / "vendors_index.json", idx_text):
        changed.append("site/data/vendors_index.json")

    return changed


def patch_vendors_js(repo: pathlib.Path) -> list:
    p = repo / "site" / "js" / "vendors.js"
    if not p.is_file():
        return []
    src = p.read_text(encoding="utf-8")
    old = 'html`<p class="muted">No FDA inspections loaded for this FEI.</p>`'
    new = 'html`<p class="muted">No local inspection rows cached for this FEI — <a href="${fdaProfile}" target="_blank" rel="noopener">view live FDA inspection &amp; Form 483 records on the FDA OII Firm Profile ↗</a>.</p>`'
    if old in src:
        src = src.replace(old, new, 1)
        p.write_text(src, encoding="utf-8")
        return ["site/js/vendors.js"]
    return []


def patch_global_search_js(repo: pathlib.Path) -> list:
    p = repo / "site" / "js" / "global_search.js"
    if not p.is_file():
        return []
    src = p.read_text(encoding="utf-8")
    marker = "// normalized-schema-v2"
    if marker in src:
        return []

    old_block = """  const encMatches = ql.length >= 2
    ? entries.filter((e) => `${e.title} ${e.summary} ${e.keywords}`.toLowerCase().includes(ql)).slice(0, 60)
    : [];

  const grouped = new Map();
  for (const m of encMatches) {
    if (!grouped.has(m.group)) grouped.set(m.group, []);
    grouped.get(m.group).push(m);
  }"""

    new_block = """  // normalized-schema-v2: support both legacy (group/href_ref/href_explore/summary) and v6.2m-v6.2x (kind/url/href/subtitle) entries
  const normEntry = (e) => {
    const rawHref = e.href_ref || e.href || e.url || "#/";
    const hrefExplore = e.href_explore || (rawHref.startsWith("#/ref/") ? rawHref.replace(/^#\/ref\//, "#/explore/") : rawHref);
    const summary = e.summary || e.subtitle || "";
    const group = e.group || e.kind || "Encyclopedia";
    return { ...e, group, href_ref: rawHref, href_explore: hrefExplore, summary };
  };

  const encMatches = ql.length >= 2
    ? entries
        .filter((e) => `${e.title || ""} ${e.summary || e.subtitle || ""} ${e.keywords || ""} ${e.group || e.kind || ""}`.toLowerCase().includes(ql))
        .slice(0, 60)
        .map(normEntry)
    : [];

  const grouped = new Map();
  for (const m of encMatches) {
    if (!grouped.has(m.group)) grouped.set(m.group, []);
    grouped.get(m.group).push(m);
  }"""

    if old_block not in src:
        raise RuntimeError("Could not locate expected encMatches block in site/js/global_search.js")
    src = src.replace(old_block, new_block, 1)
    p.write_text(src, encoding="utf-8")
    return ["site/js/global_search.js"]


def patch_global_search_json(repo: pathlib.Path) -> list:
    p = repo / "site" / "data" / "global_search.json"
    if not p.is_file():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    entries = data.get("entries") or []

    # 1. Normalize any v6.2m-v6.2x entries missing group/href_ref/href_explore/summary/keywords
    normalized = []
    seen_vendor_ids = set()
    for e in entries:
        if e.get("kind") == "manufacturer_parent":
            continue  # rebuilt cleanly below for idempotency
        item = dict(e)
        raw_href = item.get("href_ref") or item.get("href") or item.get("url") or "#/"
        if not item.get("group"):
            item["group"] = item.get("kind") or "Encyclopedia"
        if not item.get("href_ref"):
            item["href_ref"] = raw_href
        if not item.get("href_explore"):
            item["href_explore"] = (
                raw_href.replace("#/ref/", "#/explore/", 1)
                if raw_href.startswith("#/ref/")
                else raw_href
            )
        if not item.get("summary"):
            item["summary"] = item.get("subtitle") or ""
        if not item.get("keywords"):
            item["keywords"] = f"{item.get('title', '')} {item.get('summary', '')} {item.get('group', '')}".strip()
        normalized.append(item)

    # 2. Index corporate manufacturing & CDMO parents from FDA DECRS
    by_parent = collections.defaultdict(list)
    for r in FDA_DECRS_RECORDS:
        by_parent[r["parent_company"]].append(r)

    for pname in sorted(by_parent.keys()):
        sites = by_parent[pname]
        countries = sorted({s["country"] for s in sites if s.get("country")})
        ops = sorted({o for s in sites for o in (s.get("operations") or [])})
        q_enc = pname.replace(" ", "%20").replace("&", "%26").replace("/", "%2F")
        href = f"#/ref/vendors?q={q_enc}"
        vid = f"vendor-parent-{re.sub(r'[^a-z0-9]+', '-', pname.lower()).strip('-')}"
        if vid in seen_vendor_ids:
            continue
        seen_vendor_ids.add(vid)
        normalized.append({
            "id": vid,
            "kind": "manufacturer_parent",
            "group": "Manufacturers & CDMOs",
            "title": f"{pname} ({len(sites)} FDA-registered {'site' if len(sites) == 1 else 'sites'})",
            "summary": f"FDA DECRS registered facilities in {', '.join(countries[:4])}; operations include {', '.join(ops[:5])}.",
            "href_ref": href,
            "href_explore": href,
            "keywords": f"{pname} CDMO manufacturer facility FEI {' '.join(s['fei'] for s in sites)} {' '.join(countries)} {' '.join(ops)}",
        })

    data["entries"] = normalized
    data["count"] = len(normalized)
    data["checked"] = CHECKED
    out = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if _write_if_changed(p, out):
        return ["site/data/global_search.json"]
    return []


def apply_patch(repo: pathlib.Path) -> list:
    changed = []
    changed.extend(patch_vendors_data(repo))
    changed.extend(patch_vendors_js(repo))
    changed.extend(patch_global_search_js(repo))
    changed.extend(patch_global_search_json(repo))
    return changed


def selftest() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "raw").mkdir(parents=True)
        (root / "site" / "data").mkdir(parents=True)
        (root / "site" / "js").mkdir(parents=True)

        # Seed minimal vendors.js
        (root / "site" / "js" / "vendors.js").write_text(
            'const x = html`<p class="muted">No FDA inspections loaded for this FEI.</p>`;\n',
            encoding="utf-8",
        )
        # Seed minimal global_search.js
        (root / "site" / "js" / "global_search.js").write_text(
            """export function t(ql, entries) {
  const encMatches = ql.length >= 2
    ? entries.filter((e) => `${e.title} ${e.summary} ${e.keywords}`.toLowerCase().includes(ql)).slice(0, 60)
    : [];

  const grouped = new Map();
  for (const m of encMatches) {
    if (!grouped.has(m.group)) grouped.set(m.group, []);
    grouped.get(m.group).push(m);
  }
  return grouped;
}
""",
            encoding="utf-8",
        )
        # Seed minimal global_search.json with both broken v6.2m and v6.2x shapes
        (root / "site" / "data" / "global_search.json").write_text(
            json.dumps({
                "entries": [
                    {"id": "dsp-1", "title": "PROTACs", "kind": "Discovery: qHTS, SBDD & PROTACs", "summary": "Degraders", "url": "#/ref/discovery-sbdd-protacs"},
                    {"id": "pv-1", "title": "FAERS", "subtitle": "Pharmacovigilance", "kind": "Pharmacovigilance", "href": "#/ref/pv-faers-sentinel", "keywords": "FAERS"},
                ]
            }),
            encoding="utf-8",
        )

        c1 = apply_patch(root)
        assert c1, "Expected changes on pass 1"
        c2 = apply_patch(root)
        assert c2 == [], f"Expected idempotent pass 2, got: {c2}"

        vidx = json.loads((root / "site" / "data" / "vendors_index.json").read_text(encoding="utf-8"))
        assert vidx["count"] == len(FDA_DECRS_RECORDS), f"Expected {len(FDA_DECRS_RECORDS)} sites"
        assert len(vidx["parent_rollups"]) >= 35, "Expected >=35 corporate parents"

        gs = json.loads((root / "site" / "data" / "global_search.json").read_text(encoding="utf-8"))
        for e in gs["entries"]:
            assert e.get("group"), f"Missing group: {e}"
            assert e.get("href_ref"), f"Missing href_ref: {e}"
            assert e.get("href_explore"), f"Missing href_explore: {e}"
            assert e.get("summary") is not None, f"Missing summary: {e}"
            assert e.get("keywords"), f"Missing keywords: {e}"

    print(f"SELFTEST_OK ({len(FDA_DECRS_RECORDS)} FDA DECRS sites, Global Search schema normalized)")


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
