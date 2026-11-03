// Stage 3D-A: reported positive revenues. Currency is unspecified; budget may be null.
(() => {
  const resultLimit = 20;
  const maxTimeMs = 10000;

  if (!Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  const filter = { "financials.revenue": { $gt: NumberLong("0") } };
  const projection = {
    _id: 1, title: 1, release_date: 1, "financials.budget": 1,
    "financials.revenue": 1, "ratings.vote_average": 1
  };
  const sort = { "financials.revenue": -1, _id: -1 };
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.find(filter, projection)
    .collation({ locale: "simple" }).sort(sort).limit(resultLimit).maxTimeMS(maxTimeMs).toArray();
  // > Int64 zero excludes null and nonpositive revenue; do not filter/coalesce unknown budgets.
  print(EJSON.stringify({ query: "highest_revenue_movies", parameters: { resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
