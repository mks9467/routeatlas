import test from "node:test";
import assert from "node:assert/strict";
import { bucketOf, crc32, destCount, loadAllSchedules, loadClimate, loadCore, loadSchedules, routeBetween } from "../js/data.js";
import { fixtureFetch } from "./load.js";

test("crc32 buckets match the pipeline", () => {
  assert.equal(crc32("LHR") >>> 0, crc32("LHR"));
  assert.deepEqual(["LHR", "JFK", "AGP", "DXB"].map(bucketOf), [3, 31, 19, 14]);
});

test("loadCore indexes airports and routes", async () => {
  let seen = 0;
  const db = await loadCore(fixtureFetch, (bytes) => { seen = bytes; });
  assert.ok(seen > 1000);
  assert.equal(db.airports.get("LHR").n, "London Heathrow Airport");
  const lhr = db.byAirport.get("LHR");
  const jfk = lhr.find((x) => x.dest === "JFK");
  assert.ok(jfk.carriers.some((c) => c.al === "BA"));
  assert.equal(destCount(db, "LHR"), 3);
  assert.equal(db.airports.get("LHR").deg, 3);
  assert.equal(routeBetween(db, "JFK", "LHR").d, 5540);
  assert.equal(routeBetween(db, "LCY", "JFK"), null);
  assert.equal(db.meta.next, "2027-01-01");
  assert.deepEqual(db.changes.added, [["DXB", "SYD", "QF"]]);
});

test("lazy schedules and climate", async () => {
  const db = await loadCore(fixtureFetch);
  const s = await loadSchedules(db, "LHR");
  assert.equal(s.JFK.BA.fw, 42);
  assert.deepEqual(await loadSchedules(db, "SYD"), {});
  const clim = await loadClimate(db);
  assert.equal(clim.LHR.length, 48);
});

test("all schedule files at once: one lookup by airport, every file fetched once", async () => {
  const asked = [];
  const db = await loadCore(async (url) => { asked.push(url); return fixtureFetch(url); });
  await loadSchedules(db, "LHR");
  const schedOf = await loadAllSchedules(db);
  assert.equal(schedOf("LHR").JFK.BA.fw, 42);
  assert.deepEqual(schedOf("JFK"), {});
  const files = asked.filter((u) => u.includes("schedules/"));
  assert.equal(files.length, 32);
  assert.equal(new Set(files).size, 32);
});
