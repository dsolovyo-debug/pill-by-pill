// Roll up 40+ raw origin_stories.json category strings into 6 clean UI filter buckets.
// Wire into site/js/origins.js alongside origins_gallery_ui.js via prepare_pages.py.

export const ORIGIN_BUCKETS = [
  { id: "chemical", label: "Chemical & Rational Design" },
  { id: "microbes", label: "Fermentation & Microbes" },
  { id: "natural", label: "Plants & Natural Products" },
  { id: "biologics", label: "Biologics & Engineered" },
  { id: "screening", label: "Screening & Serendipity" },
  { id: "other", label: "Other" },
];

export function bucketOriginCategory(rawCategory) {
  const s = String(rawCategory || "").toLowerCase();
  if (!s) return "other";
  if (/(antibod|mab|genetically engineered|recombinant|biologic|peptide|oligonucleotide|sirna|mrna|car-t|cell therapy|gene therapy)/.test(s)) {
    return "biologics";
  }
  if (/(bacteri|mould|mold|fung|ferment|streptomyces|actinomycete|microb|soil)/.test(s)) {
    return "microbes";
  }
  if (/(plant|flower|tree|bark|venom|marine|animal|natural product|natural-product|semi-synthetic|alkaloid|botanical|purified from)/.test(s)) {
    return "natural";
  }
  if (/(accidental|serendip|repurpos|phenotypic|screening)/.test(s)) {
    return "screening";
  }
  if (/(chemical|medicinal chemistry|rational|receptor|structure-guided|covalent|enzyme inhibitor|prodrug|nucleoside|synthetic|synthesis)/.test(s)) {
    return "chemical";
  }
  return "other";
}

export function groupOriginStories(stories) {
  const list = Array.isArray(stories) ? stories : [];
  const counts = Object.fromEntries(ORIGIN_BUCKETS.map((b) => [b.id, 0]));
  const enriched = list.map((st) => {
    const bucket = bucketOriginCategory(st.category);
    counts[bucket] = (counts[bucket] || 0) + 1;
    return { ...st, bucket };
  });
  const categories = ORIGIN_BUCKETS
    .filter((b) => counts[b.id] > 0)
    .map((b) => ({ id: b.id, label: b.label, count: counts[b.id] }));
  return { stories: enriched, categories, total: enriched.length };
}
