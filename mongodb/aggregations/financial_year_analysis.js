// Stage 3D-B: v_financial_year_analytics. No currency assumption or accounting-profit claim.
(() => {
  const yearStart = 2018; // Both bounds null: every year, including the unknown-year bucket.
  const yearEndExclusive = 2021;
  const resultLimit = 20;
  const maxTimeMs = 30000;

  const allYears = yearStart === null && yearEndExclusive === null;
  if ((!allYears && (!Number.isInteger(yearStart) || !Number.isInteger(yearEndExclusive) ||
      yearStart < 1 || yearEndExclusive > 10000 || yearStart >= yearEndExclusive)) ||
      !Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require increasing year bounds (or both null), resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  const one = NumberLong("1"), zero = NumberLong("0");
  const known = field => ({ $sum: { $cond: [{ $ne: [field, null] }, one, zero] } });
  const positivePair = { $and: [
    { $gt: ["$budget", NumberDecimal("0")] }, { $gt: ["$revenue", NumberDecimal("0")] }
  ] };
  const nullIfEmpty = (count, total) => ({ $cond: [{ $gt: [count, zero] }, total, null] });
  const pipeline = [
    { $project: { _id: 0, release_year: { $cond: [
      { $ne: ["$release_date", null] }, { $year: { date: "$release_date", timezone: "UTC" } }, null
    ] }, budget: { $toDecimal: "$financials.budget" }, revenue: { $toDecimal: "$financials.revenue" } } },
    // Conversion precedes sums/subtraction/division: no Int64 overflow promotion to double.
    // $toDecimal(null) stays null; independent totals use independent known populations.
    { $set: {
      paired_budget: { $cond: [positivePair, "$budget", null] },
      paired_revenue: { $cond: [positivePair, "$revenue", null] },
      difference: { $cond: [positivePair, { $subtract: ["$revenue", "$budget"] }, null] }
    } },
    { $group: {
      _id: "$release_year", movie_count: { $sum: one },
      budget_known_movie_count: known("$budget"), revenue_known_movie_count: known("$revenue"),
      avg_reported_budget: { $avg: "$budget" }, total_reported_budget: { $sum: "$budget" },
      avg_reported_revenue: { $avg: "$revenue" }, total_reported_revenue: { $sum: "$revenue" },
      positive_pair_movie_count: known("$difference"),
      paired_total_reported_budget: { $sum: "$paired_budget" },
      paired_total_reported_revenue: { $sum: "$paired_revenue" },
      avg_reported_revenue_minus_budget: { $avg: "$difference" },
      total_reported_revenue_minus_budget: { $sum: "$difference" },
      avg_reported_roi_ratio: { $avg: { $cond: [
        { $ne: ["$difference", null] }, { $divide: ["$difference", "$paired_budget"] }, null
      ] } }
    } },
    // MongoDB SUM over no numeric inputs returns zero; SQL SUM returns NULL.
    { $project: { _id: 0, release_year: "$_id", movie_count: 1, budget_known_movie_count: 1,
      budget_missing_movie_count: { $subtract: ["$movie_count", "$budget_known_movie_count"] },
      revenue_known_movie_count: 1,
      revenue_missing_movie_count: { $subtract: ["$movie_count", "$revenue_known_movie_count"] },
      avg_reported_budget: 1,
      total_reported_budget: nullIfEmpty("$budget_known_movie_count", "$total_reported_budget"),
      avg_reported_revenue: 1,
      total_reported_revenue: nullIfEmpty("$revenue_known_movie_count", "$total_reported_revenue"),
      positive_pair_movie_count: 1,
      paired_total_reported_budget: nullIfEmpty("$positive_pair_movie_count", "$paired_total_reported_budget"),
      paired_total_reported_revenue: nullIfEmpty("$positive_pair_movie_count", "$paired_total_reported_revenue"),
      avg_reported_revenue_minus_budget: 1,
      total_reported_revenue_minus_budget: nullIfEmpty("$positive_pair_movie_count", "$total_reported_revenue_minus_budget"),
      avg_reported_roi_ratio: 1 } }
  ];
  if (!allYears) pipeline.push({ $match: { release_year: { $gte: yearStart, $lt: yearEndExclusive } } });
  pipeline.push({ $sort: { release_year: 1 } }, { $limit: resultLimit });
  // ROI is the unweighted mean of each positive pair's (revenue-budget)/budget.
  // Recurring fractions round to Decimal128's 34 digits; do not force SQL display scale here.
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.aggregate(pipeline,
    { allowDiskUse: true, maxTimeMS: maxTimeMs, collation: { locale: "simple" } }).toArray();
  print(EJSON.stringify({ query: "financial_year_analysis", parameters: { yearStart, yearEndExclusive, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
