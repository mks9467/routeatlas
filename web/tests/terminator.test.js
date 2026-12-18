import test from "node:test";
import assert from "node:assert/strict";
import { nightCaps, subsolar, sunAltitude } from "../js/terminator.js";

const JUNE = new Date("2026-06-21T12:00:00Z");

function inRing(ring, lon, lat) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
const contains = (feature, lon, lat) =>
  [lon, lon - 360, lon + 360].some((x) => inRing(feature.geometry.coordinates[0], x, lat));

test("subsolar point at the June solstice", () => {
  const s = subsolar(JUNE);
  assert.ok(Math.abs(s.lat - 23.44) < 0.1, `lat ${s.lat}`);
  assert.ok(Math.abs(s.lon - 0) < 1.5, `lon ${s.lon}`);
});

test("sun altitude at the subsolar and antisolar points", () => {
  const s = subsolar(JUNE);
  assert.ok(sunAltitude(JUNE, s.lat, s.lon) > 89);
  assert.ok(sunAltitude(JUNE, -s.lat, s.lon + 180) < -89);
});

test("night caps: four nested bands, antisolar point inside, subsolar outside", () => {
  for (const date of [JUNE, new Date("2026-12-21T03:00:00Z"), new Date("2026-03-20T18:30:00Z")]) {
    const fc = nightCaps(date);
    assert.equal(fc.features.length, 4);
    assert.deepEqual(fc.features.map((f) => f.properties.band), [0, 1, 2, 3]);
    const s = subsolar(date);
    const anti = [((s.lon + 360) % 360) - 180, -s.lat];
    for (const f of fc.features) assert.ok(contains(f, ...anti), `band ${f.properties.band} at ${date.toISOString()}`);
    assert.ok(!contains(fc.features[0], s.lon, s.lat));
    // a point 100 degrees from the sun is in the night band, a point 80 degrees away is not
    assert.equal(contains(fc.features[0], ((s.lon + 100 + 540) % 360) - 180, 0), sunAltitude(date, 0, s.lon + 100) < 0);
  }
});

test("north pole is in daylight in June", () => {
  assert.ok(!contains(nightCaps(JUNE).features[0], 0, 89.5));
  assert.ok(sunAltitude(JUNE, 89.5, 0) > 0);
});
