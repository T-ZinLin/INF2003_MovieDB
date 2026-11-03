// Stage 3D-A: Action, 2010 through 2020 inclusive; no lookup collection or join.
(() => {
  const genreId = 1; // Stable processed genres.csv identity for Action, not a TMDB genre ID.
  const releaseStart = "2010-01-01";
  const releaseEndExclusive = "2021-01-01";
  const resultLimit = 20;
  const maxTimeMs = 10000;

  if (!Number.isInteger(genreId) || genreId < 1 || genreId > 2147483647 ||
      !Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Require positive Int32 genreId, resultLimit 1..1000 and maxTimeMs 1..60000.");
  }
  function utcDate(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new Error("Dates must be real calendar dates in YYYY-MM-DD form.");
    }
    const parsed = new Date(value + "T00:00:00.000Z");
    if (!Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) {
      throw new Error("Invalid calendar date.");
    }
    return parsed;
  }
  const start = utcDate(releaseStart), end = utcDate(releaseEndExclusive);
  if (start >= end) throw new Error("releaseStart must precede releaseEndExclusive.");
  const genre = NumberInt(genreId);
  const filter = { "genres.genre_id": genre, release_date: { $gte: start, $lt: end } };
  const projection = {
    _id: 1, title: 1, release_date: 1, "ratings.vote_average": 1, popularity: 1,
    genres: { $elemMatch: { genre_id: genre } }
  };
  // Projection returns the matching {genre_id, name} only. ETL forbids duplicate IDs per movie.
  const sort = { release_date: -1, _id: -1 };
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.find(filter, projection)
    .collation({ locale: "simple" }).sort(sort).limit(resultLimit).maxTimeMS(maxTimeMs).toArray();
  print(EJSON.stringify({ query: "movies_by_genre_date",
    parameters: { genreId, releaseStart, releaseEndExclusive, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
