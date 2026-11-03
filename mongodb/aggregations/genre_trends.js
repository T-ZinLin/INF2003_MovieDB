// Stage 3D-B: v_genre_year_analytics + genre_trends.sql. Read-only.
(() => {
  const genreId = 1; // Stable Action label ID; null selects all genres.
  const yearStart = 2010; // Set BOTH year bounds to null to include every year and the null bucket.
  const yearEndExclusive = 2021;
  const resultLimit = 20;
  const maxTimeMs = 30000;

  if ((genreId !== null && (!Number.isInteger(genreId) || genreId < 1 || genreId > 2147483647)) ||
      !Number.isInteger(resultLimit) || resultLimit < 1 || resultLimit > 1000 ||
      !Number.isInteger(maxTimeMs) || maxTimeMs < 1 || maxTimeMs > 60000) {
    throw new Error("Invalid genreId, resultLimit (1..1000) or maxTimeMs (1..60000).");
  }
  const allYears = yearStart === null && yearEndExclusive === null;
  if (!allYears && (!Number.isInteger(yearStart) || !Number.isInteger(yearEndExclusive) ||
      yearStart < 1 || yearEndExclusive > 10000 || yearStart >= yearEndExclusive)) {
    throw new Error("Require increasing year bounds, or both null.");
  }
  const one = NumberLong("1"), zero = NumberLong("0");
  const known = field => ({ $sum: { $cond: [{ $ne: [field, null] }, one, zero] } });
  // Fixed SQL view policy: changing 100 would invalidate the _min100 column names.
  const eligible = { $and: [
    { $gte: ["$ratings.vote_count", NumberInt(100)] }, { $ne: ["$ratings.vote_average", null] }
  ] };
  // Stage 3D-C: equivalent document prefilter lets the genre/date index reduce
  // input before unwind. Keep the element filter below: other genres still exist
  // inside matched movies. With both year bounds null, undated movies stay eligible.
  const prefilter = {};
  if (genreId !== null) prefilter["genres.genre_id"] = NumberInt(genreId);
  if (!allYears) {
    const yearBoundary = year => {
      const date = new Date(0);
      date.setUTCFullYear(year, 0, 1); // Correct for years 1..99 and exclusive year 10000.
      return date;
    };
    prefilter.release_date = { $gte: yearBoundary(yearStart), $lt: yearBoundary(yearEndExclusive) };
  }
  const pipeline = [];
  if (Object.keys(prefilter).length) pipeline.push({ $match: prefilter });
  pipeline.push({ $unwind: "$genres" });
  if (genreId !== null) pipeline.push({ $match: { "genres.genre_id": NumberInt(genreId) } });
  // The validated loader enforces distinct genre IDs per movie. One unwind cannot
  // multiply genres by companies/countries/languages; no redundant deduplication is needed.
  pipeline.push(
    { $group: {
      _id: { genre_id: "$genres.genre_id", release_year: { $cond: [
        { $ne: ["$release_date", null] }, { $year: { date: "$release_date", timezone: "UTC" } }, null
      ] } },
      genre_name: { $first: "$genres.name" }, movie_count: { $sum: one },
      popularity_known_movie_count: known("$popularity"), avg_popularity: { $avg: "$popularity" },
      rated_movie_count_min100: { $sum: { $cond: [eligible, one, zero] } },
      avg_rating_min100: { $avg: { $cond: [eligible, "$ratings.vote_average", null] } }
    } },
    { $project: { _id: 0, genre_id: "$_id.genre_id", genre_name: 1, release_year: "$_id.release_year",
      movie_count: 1, popularity_known_movie_count: 1, avg_popularity: 1,
      rated_movie_count_min100: 1, avg_rating_min100: 1 } }
  );
  if (!allYears) pipeline.push({ $match: { release_year: { $gte: yearStart, $lt: yearEndExclusive } } });
  pipeline.push({ $sort: { release_year: 1, genre_id: 1 } }, { $limit: resultLimit });
  const started = Date.now();
  const rows = db.getSiblingDB("movie_industry_db").movies.aggregate(pipeline,
    { allowDiskUse: true, maxTimeMS: maxTimeMs, collation: { locale: "simple" } }).toArray();
  print(EJSON.stringify({ query: "genre_trends", parameters: { genreId, yearStart, yearEndExclusive, resultLimit, maxTimeMs },
    elapsed_ms: Date.now() - started, rows }, null, 2, { relaxed: false }));
})();
