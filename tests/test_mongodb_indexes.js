// Targeted offline guards; run with: node tests/test_mongodb_indexes.js
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const script = fs.readFileSync(path.join(__dirname, "../mongodb/indexes/create_indexes.js"), "utf8");
const specs = [
  { v: 2, key: { "ratings.vote_average": -1, "ratings.vote_count": -1, _id: 1 }, name: "idx_movies_rating_votes_id" },
  { v: 2, key: { "financials.revenue": -1, _id: -1 }, name: "idx_movies_revenue_id" },
  { v: 2, key: { "genres.genre_id": 1, release_date: -1, _id: -1 }, name: "idx_movies_genre_date_id" }
];
const id = { v: 2, key: { _id: 1 }, name: "_id_" };
function fixture(indexes, exists = true) {
  const state = { indexes: structuredClone(indexes), calls: [] };
  const target = {
    getCollectionInfos: () => exists ? [{ name: "movies", type: "collection" }] : [],
    getCollection: name => { assert.equal(name, "movies"); return { getIndexes: () => structuredClone(state.indexes) }; },
    runCommand: command => {
      command = JSON.parse(JSON.stringify(command));
      assert.equal(command.createIndexes, "movies");
      assert.equal(command.maxTimeMS, 120000);
      assert.equal(command.indexes.length, 1);
      const index = command.indexes[0];
      assert.deepEqual(index, { ...specs.find(spec => spec.name === index.name), collation: { locale: "simple" } });
      state.calls.push(command);
      const { collation, ...stored } = index; // MongoDB omits simple collation in listIndexes.
      state.indexes.push(stored);
      return { ok: 1 };
    }
  };
  state.run = () => vm.runInNewContext(script, { db: { getSiblingDB: name => {
    assert.equal(name, "movie_industry_db"); return target;
  } }, print: () => {}, EJSON: { stringify: JSON.stringify } });
  return state;
}
const fresh = fixture([id]);
fresh.run();
assert.deepEqual(fresh.indexes, [id, ...specs]);
fresh.run();
assert.equal(fresh.calls.length, 3, "Rerun must issue no further create commands");
const partial = fixture([id, specs[0]]);
partial.run();
assert.equal(partial.calls.length, 2);
for (const conflict of [
  { ...specs[2], key: { release_date: -1, "genres.genre_id": 1, _id: -1 } },
  { ...specs[2], unique: true },
  { ...specs[2], partialFilterExpression: { release_date: { $exists: true } } },
  { ...specs[2], collation: { locale: "en", strength: 2 } },
  { ...specs[2], name: "different_name" }
]) {
  const state = fixture([id, conflict]);
  assert.throws(state.run, /Conflicting definition|another name/);
  assert.equal(state.calls.length, 0, "All conflicts must be checked before any build");
}
const missing = fixture([], false);
assert.throws(missing.run, /Expected existing/);
assert.equal(missing.calls.length, 0);
console.log("PASS: fresh/partial setup, rerun, conflicting key/options/name and missing-collection guards.");
