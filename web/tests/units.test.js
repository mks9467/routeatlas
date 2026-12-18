import test from "node:test";
import assert from "node:assert/strict";
import { defaultUnits, fmtDist, fmtDur, fmtTemp, fmtTime } from "../js/units.js";

test("defaultUnits from language", () => {
  assert.deepEqual(defaultUnits("en-US"), { dist: "mi", temp: "F", h12: true });
  assert.deepEqual(defaultUnits("en-GB"), { dist: "km", temp: "C", h12: false });
  assert.deepEqual(defaultUnits(undefined), { dist: "km", temp: "C", h12: false });
});

test("formatting", () => {
  assert.equal(fmtDur(425), "7h 05m");
  assert.equal(fmtDur(55), "55m");
  assert.equal(fmtTime("18:30", true), "6:30 pm");
  assert.equal(fmtTime("00:05", true), "12:05 am");
  assert.equal(fmtTime("18:30", false), "18:30");
  assert.equal(fmtDist(5540, "km"), "5,540 km");
  assert.equal(fmtDist(5540, "mi"), "3,442 mi");
  assert.equal(fmtTemp(23, "C"), "23°");
  assert.equal(fmtTemp(23, "F"), "73°");
});
