import test from "node:test";
import assert from "node:assert/strict";
import { color, hueOf, matches, monthOf } from "../js/climate.js";
import { loadClimate, loadCore } from "../js/data.js";
import { fixtureFetch } from "./load.js";

const db = await loadCore(fixtureFetch);
const clim = await loadClimate(db);

test("monthOf reads the flattened rows", () => {
  assert.deepEqual(monthOf(clim, "LHR", 7), { hi: 13, lo: 7, pr: 60, cl: 75 });
  assert.equal(monthOf(clim, "XXX", 7), null);
});

test("matches honours each range", () => {
  const r = { hi: 31, lo: 22, pr: 5, cl: 10 };
  assert.equal(matches(r, { hi: [25, 35] }), true);
  assert.equal(matches(r, { hi: [32, 40] }), false);
  assert.equal(matches(r, { hi: [25, 35], pr: [0, 4] }), false);
  assert.equal(matches(r, { hi: null, cl: [0, 20] }), true);
  assert.equal(matches(null, { hi: [0, 50] }), false);
});

test("temperature colours run from blue to red", () => {
  const hues = [-10, 0, 10, 20, 30, 40].map((t) => hueOf(color("hi", t)));
  for (let i = 1; i < hues.length; i++) assert.ok(hues[i] < hues[i - 1], `${hues}`);
  assert.match(color("pr", 120), /^hsl\(/);
});
