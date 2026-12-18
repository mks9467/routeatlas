import test from "node:test";
import assert from "node:assert/strict";
import { loadAllSchedules, loadCore, loadSchedules } from "../js/data.js";
import { defaultFilters, filterDestinations, filterNetwork, parse, serialize } from "../js/filters.js";
import { fixtureFetch } from "./load.js";

const db = await loadCore(fixtureFetch);
const lhrSched = await loadSchedules(db, "LHR");
const dests = (f, origin = "LHR", sched = lhrSched) => filterDestinations(db, origin, f, sched).map((x) => x.dest).sort();
const carriers = (f, dest, origin = "LHR") =>
  filterDestinations(db, origin, f, lhrSched).find((x) => x.dest === dest)?.carriers.map((c) => c.al).sort();
const net = (f, schedOf) => filterNetwork(db, f, schedOf).map((x) => `${x.route.a}-${x.route.b}`).sort();
const netCarriers = (f, key, schedOf) =>
  filterNetwork(db, f, schedOf).find((x) => `${x.route.a}-${x.route.b}` === key)?.carriers.map((c) => c.al).sort();

test("network: an alliance keeps every route its airlines fly, and only those airlines on each", () => {
  const f = { ...defaultFilters(), alliance: "oneworld" };
  assert.deepEqual(net(f), ["AGP-LGW", "CDG-LHR", "DXB-LHR", "DXB-SYD", "JFK-LHR"]);
  assert.deepEqual(netCarriers(f, "JFK-LHR"), ["AA", "BA"]);
  assert.deepEqual(net({ ...defaultFilters(), alliance: "star" }), ["FRA-JFK"]);
});

test("network: one airline, low-cost only, and no filters at all", () => {
  assert.deepEqual(net({ ...defaultFilters(), incl: ["EK"] }), ["DXB-JFK", "DXB-LHR", "DXB-SYD"]);
  assert.deepEqual(net({ ...defaultFilters(), lowcost: "only" }), ["AGP-LGW", "AGP-LTN"]);
  assert.equal(filterNetwork(db, defaultFilters()).length, 9);
});

test("network: a country or region keeps the routes that touch it at either end", () => {
  assert.deepEqual(net({ ...defaultFilters(), countries: ["AU"] }), ["DXB-SYD"]);
  assert.deepEqual(net({ ...defaultFilters(), countries: ["AE"] }), ["DXB-JFK", "DXB-LHR", "DXB-SYD"]);
  assert.deepEqual(net({ ...defaultFilters(), continents: ["OC"] }), ["DXB-SYD"]);
});

test("network: flight time may match in either direction; distance as given", () => {
  assert.deepEqual(net({ ...defaultFilters(), dur: [0, 162] }), ["AGP-LGW", "CDG-LHR"]);
  assert.deepEqual(net({ ...defaultFilters(), dist: [10000, 20000] }), ["DXB-JFK", "DXB-SYD"]);
});

test("network: day, month and aircraft filters read the schedule kept at either end", async () => {
  const schedOf = await loadAllSchedules(db);
  assert.deepEqual(net({ ...defaultFilters(), days: [5] }, schedOf), ["JFK-LHR"]);      // only LHR has schedules here
  assert.deepEqual(netCarriers({ ...defaultFilters(), days: [5] }, "JFK-LHR", schedOf), ["BA"]);
  assert.deepEqual(netCarriers({ ...defaultFilters(), months: [7] }, "JFK-LHR", schedOf), ["BA", "VS"]);
  assert.deepEqual(netCarriers({ ...defaultFilters(), aircraft: ["Airbus A350"] }, "JFK-LHR", schedOf), ["VS"]);
  assert.deepEqual(net({ ...defaultFilters(), days: [5] }), []);                       // nothing known without schedules
});

test("defaults keep everything", () => {
  assert.deepEqual(dests(defaultFilters()), ["CDG", "DXB", "JFK"]);
});

test("alliance star keeps LH and drops BA", () => {
  const f = { ...defaultFilters(), alliance: "star" };
  assert.deepEqual(filterDestinations(db, "FRA", f, {}).map((x) => x.dest), ["JFK"]);
  assert.deepEqual(dests(f), []);
});

test("exclude an airline", () => {
  const f = { ...defaultFilters(), excl: ["U2"] };
  assert.deepEqual(filterDestinations(db, "LTN", f, {}).flatMap((x) => x.carriers.map((c) => c.al)), ["FR"]);
  const g = { ...defaultFilters(), excl: ["U2", "FR"] };
  assert.deepEqual(filterDestinations(db, "LTN", g, {}), []);
});

test("include airlines", () => {
  assert.deepEqual(carriers({ ...defaultFilters(), incl: ["BA", "VS"] }, "JFK"), ["BA", "VS"]);
});

test("duration and distance ranges", () => {
  assert.deepEqual(dests({ ...defaultFilters(), dur: [0, 300] }), ["CDG"]);
  assert.deepEqual(dests({ ...defaultFilters(), dist: [1000, 6000] }), ["DXB", "JFK"]);
});

test("weekday filter uses schedules; unknown schedule only passes without a day filter", () => {
  const sat = { ...defaultFilters(), days: [5] };
  assert.deepEqual(dests(sat), ["JFK"]);              // CDG schedule is Mon-Fri, DXB has no data
  assert.deepEqual(carriers(sat, "JFK"), ["BA"]);   // VS flies weekends only in summer; AA/DL have no own data
});

test("month filter uses the grid", () => {
  const july = { ...defaultFilters(), months: [7] };
  assert.deepEqual(carriers(july, "JFK"), ["BA", "VS"]);
  const jan = { ...defaultFilters(), months: [1] };
  assert.deepEqual(carriers(jan, "JFK"), ["BA"]);
});

test("status flags and observed flags", () => {
  assert.deepEqual(carriers({ ...defaultFilters(), notSeen: false }, "JFK"), ["AA", "BA", "VS"]);
  const noSeasonal = { ...defaultFilters(), status: { year: true, seasonal: false, charter: true } };
  assert.deepEqual(filterDestinations(db, "LGW", noSeasonal, {}).flatMap((x) => x.carriers.map((c) => c.al)), ["U2"]);
});

test("countries, continents, low-cost, aircraft", () => {
  assert.deepEqual(dests({ ...defaultFilters(), countries: ["US"] }), ["JFK"]);
  assert.deepEqual(dests({ ...defaultFilters(), continents: ["AS"] }), ["DXB"]);
  assert.deepEqual(filterDestinations(db, "AGP", { ...defaultFilters(), lowcost: "only" }, {}).map((x) => x.dest).sort(), ["LGW", "LTN"]);
  assert.deepEqual(carriers({ ...defaultFilters(), aircraft: ["Airbus A350"] }, "JFK"), ["VS"]);
});

test("serialize round trip", () => {
  const f = { ...defaultFilters(), incl: ["BA"], alliance: "oneworld", days: [5, 6], dur: [60, 600], lowcost: "exclude" };
  assert.deepEqual(parse(serialize(f)), f);
  assert.equal(serialize(defaultFilters()), "");
  assert.deepEqual(parse(""), defaultFilters());
});

test("sanitize repairs whatever was saved in the browser", async () => {
  const { sanitize } = await import("../js/filters.js");
  assert.deepEqual(sanitize(null), defaultFilters());
  assert.deepEqual(sanitize({ incl: "BA", alliance: 3, days: ["x", 5], dur: "long" }), { ...defaultFilters(), days: [5] });
  const good = { ...defaultFilters(), excl: ["FR"], lowcost: "only" };
  assert.deepEqual(sanitize(good), good);
});
