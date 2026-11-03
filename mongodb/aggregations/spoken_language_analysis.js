// Stage 3D-B: v_spoken_language_analytics. No mapping to original_language codes.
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
    { $unwind: "$spoken_languages" },
    { $group: {
      _id: "$spoken_languages.language_id", spoken_language_name: { $first: "$spoken_languages.name" },
      movie_count: { $sum: one }, dated_movie_count: known("$release_date"),
      popularity_known_movie_count: known("$popularity"), avg_popularity: { $avg: "$popularity" }
    } },
    { $project: { _id: 0, language_id: "$_id", spoken_language_name: 1, movie_count: 1, dated_movie_count: 1,
      undated_movie_count: { $subtract: ["$movie_count", "$dated_movie_count"] },
      popularity_known_movie_count: 1, avg_popularity: 1 } },
    { $sort: { movie_count: -1, language_id: 1 } }, { $limit: resultLimit }
  ];
  // Empty arrays have no group; each multilingual movie belongs to several groups.
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.aggregate(pipeline,
    { allowDiskUse: true, maxTimeMS: maxTimeMs, collation: { locale: "simple" } }).toArray();
  print(EJSON.stringify({ query: "spoken_language_analysis", parameters: { resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
