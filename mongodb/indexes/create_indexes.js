// Reproduce the three retained Stage 3D-C indexes after validated publication.
// Safe to rerun. No collection creation, index replacement/drop or movie writes.
(() => {
  const databaseName = "movie_industry_db";
  const collectionName = "movies";
  const maxTimeMs = 120000; // Per missing index build; an error stops execution.
  const target = db.getSiblingDB(databaseName);
  const info = target.getCollectionInfos({ name: collectionName });
  if (info.length !== 1 || info[0].type !== "collection") {
    throw new Error(`Expected existing ${databaseName}.${collectionName}; finish validated import/publication first.`);
  }
  // Exact live names, ordered keys and index version. Omitted boolean options
  // mean nonunique, nonsparse and visible. Explicit simple collation on creation
  // preserves the live binary semantics even if a future collection has a default.
  const expected = [
    { v: 2, key: { "ratings.vote_average": -1, "ratings.vote_count": -1, _id: 1 }, name: "idx_movies_rating_votes_id" },
    { v: 2, key: { "financials.revenue": -1, _id: -1 }, name: "idx_movies_revenue_id" },
    { v: 2, key: { "genres.genre_id": 1, release_date: -1, _id: -1 }, name: "idx_movies_genre_date_id" }
  ];
  const collection = target.getCollection(collectionName);
  const existing = collection.getIndexes();
  const sameKeys = (a, b) => JSON.stringify(Object.entries(a)) === JSON.stringify(Object.entries(b));
  const matches = (index, spec) => index.v === spec.v && sameKeys(index.key, spec.key) &&
    !index.unique && !index.sparse && !index.hidden &&
    (!index.collation || index.collation.locale === "simple") &&
    Object.keys(index).every(key => ["v", "key", "name", "ns", "unique", "sparse", "hidden", "collation"].includes(key));

  // Check every conflict before starting any build. Never silently repair drift.
  for (const spec of expected) {
    const named = existing.find(index => index.name === spec.name);
    if (named && !matches(named, spec)) {
      throw new Error(`Conflicting definition for ${spec.name}; no indexes changed. Review manually.`);
    }
    if (!named && existing.some(index => sameKeys(index.key, spec.key))) {
      throw new Error(`Keys for ${spec.name} already exist under another name; no indexes changed. Review manually.`);
    }
  }
  const created = [], alreadyPresent = [];
  for (const spec of expected) {
    if (existing.some(index => index.name === spec.name)) {
      alreadyPresent.push(spec.name);
      continue;
    }
    print(`Creating ${spec.name} on ${databaseName}.${collectionName}...`);
    const result = target.runCommand({ createIndexes: collectionName,
      indexes: [{ ...spec, collation: { locale: "simple" } }], maxTimeMS: maxTimeMs });
    if (result.ok !== 1) throw new Error(`Index build failed: ${EJSON.stringify(result)}`);
    created.push(spec.name);
  }
  const finalIndexes = collection.getIndexes();
  for (const spec of expected) {
    const index = finalIndexes.find(item => item.name === spec.name);
    if (!index || !matches(index, spec)) throw new Error(`Verification failed for ${spec.name}.`);
  }
  print(EJSON.stringify({ database: databaseName, collection: collectionName,
    created, already_present: alreadyPresent, verified: expected.map(index => index.name) }, null, 2));
})();
