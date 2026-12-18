import test from "node:test";
import assert from "node:assert/strict";
import { loadCore } from "../js/data.js";
import { buildIndex, search } from "../js/search.js";
import { nearby, area } from "../js/nearby.js";
import { fixtureFetch } from "./load.js";

const db = await loadCore(fixtureFetch);
const idx = buildIndex(db);

test("codes", () => {
  assert.equal(search(idx, "lhr")[0].code, "LHR");
  assert.equal(search(idx, "EGLL")[0].code, "LHR");
});

test("accents and names", () => {
  assert.equal(search(idx, "malaga")[0].code, "AGP");
  assert.equal(search(idx, "heath")[0].code, "LHR");
  assert.equal(search(idx, "sydney")[0].code, "SYD");
});

test("metro first, then its busiest airport", () => {
  const r = search(idx, "london");
  assert.equal(r[0].type, "metro");
  assert.equal(r[0].code, "LON");
  assert.ok(r.slice(0, 3).some((x) => x.code === "LHR"));
});

test("countries are searchable", () => {
  const r = search(idx, "spain");
  assert.ok(r.some((x) => x.type === "country" && x.code === "ES"));
});

test("empty query gives nothing", () => {
  assert.deepEqual(search(idx, "  "), []);
});

test("nearby airports", () => {
  const near = nearby(db, "LHR", 60).map((x) => x.iata);
  assert.ok(["LGW", "LCY", "LTN"].every((c) => near.includes(c)));
  assert.ok(!near.includes("STN") && !near.includes("LHR"));
  const a = area(db, "LHR", 60);
  assert.equal(a[0], "LHR");
  assert.ok(a.includes("LGW"));
  assert.deepEqual(nearby(db, "XXX", 60), []);
});
