// Stage 3D-B: v_country_analytics. Production labels, not company headquarters.
(() => {
  const resultLimit = 5;
  const maxTimeMs = 30000;

  if (!Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  const one = NumberLong("1"), zero = NumberLong("0");
  const known = field => ({ $sum: { $cond: [{ $ne: [field, null] }, one, zero] } });
  const pipeline = [
    { $unwind: "$production_countries" },
    { $group: {
      _id: "$production_countries.country_id", country_name: { $first: "$production_countries.name" },
      movie_count: { $sum: one }, dated_movie_count: known("$release_date"),
      popularity_known_movie_count: known("$popularity"), avg_popularity: { $avg: "$popularity" }
    } },
    { $project: { _id: 0, country_id: "$_id", country_name: 1, movie_count: 1, dated_movie_count: 1,
      undated_movie_count: { $subtract: ["$movie_count", "$dated_movie_count"] },
      popularity_known_movie_count: 1, avg_popularity: 1 } },
    { $sort: { movie_count: -1, country_id: 1 } }, { $limit: resultLimit }
  ];
  // Validated per-movie IDs are distinct. A multinational movie contributes once
  // to each country; summing groups does not give a distinct-movie catalog total.
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.aggregate(pipeline,
    { allowDiskUse: true, maxTimeMS: maxTimeMs, collation: { locale: "simple" } }).toArray();
  print(EJSON.stringify({ query: "production_country_analysis", parameters: { resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
