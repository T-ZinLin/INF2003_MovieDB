// Stage 3D-B: v_company_analytics + company_comparisons.sql. Accepted labels only.
(() => {
  const minimumMovieCount = 1;
  const resultLimit = 5;
  const maxTimeMs = 30000;

  if (!Number.isSafeInteger(minimumMovieCount) || minimumMovieCount < 0 ||
      !Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require nonnegative safe-integer minimumMovieCount, resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  const one = NumberLong("1"), zero = NumberLong("0");
  const known = field => ({ $sum: { $cond: [{ $ne: [field, null] }, one, zero] } });
  const eligible = { $and: [
    { $gte: ["$ratings.vote_count", NumberInt(100)] }, { $ne: ["$ratings.vote_average", null] }
  ] };
  const pipeline = [
    // AMBIGUOUS fields have empty accepted arrays. Never parse raw source text here.
    { $unwind: "$production_companies" },
    { $group: {
      _id: "$production_companies.company_id", company_name: { $first: "$production_companies.name" },
      movie_count: { $sum: one }, dated_movie_count: known("$release_date"),
      first_release_date: { $min: "$release_date" }, latest_release_date: { $max: "$release_date" },
      popularity_known_movie_count: known("$popularity"), avg_popularity: { $avg: "$popularity" },
      rated_movie_count_min100: { $sum: { $cond: [eligible, one, zero] } },
      avg_rating_min100: { $avg: { $cond: [eligible, "$ratings.vote_average", null] } }
    } },
    { $project: { _id: 0, company_id: "$_id", company_name: 1, movie_count: 1, dated_movie_count: 1,
      undated_movie_count: { $subtract: ["$movie_count", "$dated_movie_count"] },
      first_release_date: 1, latest_release_date: 1, popularity_known_movie_count: 1,
      avg_popularity: 1, rated_movie_count_min100: 1, avg_rating_min100: 1 } },
    { $match: { movie_count: { $gte: NumberLong(String(minimumMovieCount)) } } },
    { $sort: { movie_count: -1, company_id: 1 } }, { $limit: resultLimit }
  ];
  // MIN/MAX ignore null dates; all-null dates stay null. These are movie release
  // dates, not company operating dates. Without standalone labels, zero-link
  // companies cannot appear (unlike a future SQL LEFT JOIN with unused labels).
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.aggregate(pipeline,
    { allowDiskUse: true, maxTimeMS: maxTimeMs, collation: { locale: "simple" } }).toArray();
  print(EJSON.stringify({ query: "company_comparisons", parameters: { minimumMovieCount, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
