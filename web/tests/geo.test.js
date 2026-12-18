import test from "node:test";
import assert from "node:assert/strict";
import { greatCircle, haversineKm } from "../js/geo.js";

test("haversine LHR-JFK", () => {
  assert.ok(Math.abs(haversineKm(51.4706, -0.4619, 40.6413, -73.7781) - 5540) < 25);
});

test("great circle crossing the antimeridian stays continuous", () => {
  const pts = greatCircle(-122.38, 37.62, 140.39, 35.77);   // SFO -> NRT
  for (let i = 1; i < pts.length; i++) assert.ok(Math.abs(pts[i][0] - pts[i - 1][0]) < 10);
  assert.ok(Math.max(...pts.map((p) => p[1])) > 45);
  assert.deepEqual(pts[0].map((v) => +v.toFixed(2)), [-122.38, 37.62]);
  const end = pts[pts.length - 1];
  assert.ok(Math.abs(((end[0] + 540) % 360) - 180 - 140.39) < 1e-6);
});

test("great circle endpoints and length", () => {
  const pts = greatCircle(-0.46, 51.47, -73.78, 40.64, 16);
  assert.equal(pts.length, 17);
});
