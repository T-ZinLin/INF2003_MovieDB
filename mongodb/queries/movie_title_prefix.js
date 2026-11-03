// Stage 3D-A: literal, case-insensitive prefix search. Read-only mongosh script.
(() => {
  const titlePrefix = "Star";
  const resultLimit = 20;
  const maxTimeMs = 10000;

  if (typeof titlePrefix !== "string" || titlePrefix.length === 0 || titlePrefix.length > 500) {
    throw new Error("titlePrefix must contain 1..500 characters; whitespace is literal.");
  }
  if (!Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  // Escape regex operators, including backslash. % and _ are already literal
  // in regex (unlike SQL LIKE). Do not trim, case-fold or interpolate executable code.
  const escapedPrefix = titlePrefix.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const filter = { title: { $regex: "^" + escapedPrefix, $options: "i" } };
  const projection = {
    _id: 1, title: 1, release_date: 1,
    "ratings.vote_average": 1, "ratings.vote_count": 1, popularity: 1
  };
  const sort = { title: 1, _id: 1 };
  // Binary sorting is deterministic but differs from MySQL utf8mb4_unicode_ci.
  // Regex i does not reproduce MySQL accent/Unicode equivalences; collation does
  // not alter regex matching. See mongodb/queries/README.md before comparing titles.
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.find(filter, projection)
    .collation({ locale: "simple" }).sort(sort).limit(resultLimit).maxTimeMS(maxTimeMs).toArray();
  print(EJSON.stringify({ query: "movie_title_prefix", parameters: { titlePrefix, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
