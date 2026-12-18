import test from "node:test";
import assert from "node:assert/strict";
import { parse, toHash } from "../js/router.js";

const cases = [
  [{ view: "home" }, ""],
  [{ view: "airport", a: "LHR" }, "#airport-lhr"],
  [{ view: "airport", a: "m:LON" }, "#airport-mlon"],
  [{ view: "route", a: "LHR", b: "JFK" }, "#route-lhr-jfk"],
  [{ view: "route", a: "m:LON", b: "JFK" }, "#route-mlon-jfk"],
  [{ view: "airline", id: "BA" }, "#airline-ba"],
  [{ view: "airline", id: "DL+" }, "#airline-dl-plus"],
  [{ view: "airline", id: "~ALASKA-SEAPLANES" }, "#airline-x-alaska-seaplanes"],
  [{ view: "airline", id: "6E" }, "#airline-6e"],
  [{ view: "country", id: "GB" }, "#country-gb"],
  [{ view: "climate" }, "#climate"],
  [{ view: "updates" }, "#updates"],
  [{ view: "credits" }, "#credits"],
];

test("round trips", () => {
  for (const [state, hash] of cases) {
    assert.equal(toHash(state), hash);
    assert.deepEqual(parse(hash), state);
  }
});

test("hashes use only letters, digits and hyphens", () => {
  for (const [state] of cases) assert.match(toHash(state), /^(#[a-z0-9-]+)?$/);
});

test("unknown hashes go home", () => {
  assert.deepEqual(parse("#settings"), { view: "home" });
  assert.deepEqual(parse("#route-lhr"), { view: "home" });
});
