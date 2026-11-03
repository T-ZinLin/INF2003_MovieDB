// Stage 3D-A: exact stored rating, with the same thresholds/order as Stage 2A SQL.
(() => {
  const minimumVoteAverage = "0.000"; // Decimal string, 0..10, at most 3 fractional digits.
  const minimumVoteCount = 100;
  const resultLimit = 20;
  const maxTimeMs = 10000;

  if (typeof minimumVoteAverage !== "string" ||
      !/^(?:[0-9](?:\.\d{1,3})?|10(?:\.0{1,3})?)$/.test(minimumVoteAverage)) {
    throw new Error("minimumVoteAverage must be an exact decimal string in 0..10 (scale <= 3).");
  }
  if (!Number.isInteger(minimumVoteCount) || minimumVoteCount < 1 || minimumVoteCount > 2147483647 ||
      !Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require positive Int32 minimumVoteCount, resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  const filter = {
    "ratings.vote_average": { $gte: NumberDecimal(minimumVoteAverage) },
    "ratings.vote_count": { $gte: NumberInt(minimumVoteCount) }
  };
  const projection = {
    _id: 1, title: 1, release_date: 1,
    "ratings.vote_average": 1, "ratings.vote_count": 1, popularity: 1
  };
  const sort = { "ratings.vote_average": -1, "ratings.vote_count": -1, _id: 1 };
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.find(filter, projection)
    .collation({ locale: "simple" }).sort(sort).limit(resultLimit).maxTimeMS(maxTimeMs).toArray();
  // Canonical Extended JSON retains Decimal128/Int64/Date; no Number(), rounding or scoring formula.
  print(EJSON.stringify({ query: "top_rated_movies",
    parameters: { minimumVoteAverage, minimumVoteCount, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
