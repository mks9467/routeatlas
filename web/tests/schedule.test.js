import test from "node:test";
import assert from "node:assert/strict";
import { aircraftFamily, acText, daysText, gridCells, monthsText, noData, operates } from "../js/schedule.js";

const G = (...months) => Array.from({ length: 12 }, (_, i) => (months.includes(i + 1) ? 127 : 0));

test("daysText", () => {
  assert.equal(daysText(127), "Daily");
  assert.equal(daysText(31), "Mon–Fri");
  assert.equal(daysText(96), "Sat, Sun");
  assert.equal(daysText(21), "Mon, Wed, Fri");
  assert.equal(daysText(63), "Mon–Sat");
  assert.equal(daysText(0), "—");
});

test("monthsText", () => {
  assert.equal(monthsText(G(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)), "Year-round");
  assert.equal(monthsText(G(4, 5, 6, 7, 8, 9, 10)), "Apr–Oct");
  assert.equal(monthsText(G(12, 1, 2)), "Dec–Feb");
  assert.equal(monthsText(G(6, 8)), "Jun, Aug");
  assert.equal(monthsText(G()), "—");
});

test("noData", () => {
  assert.equal(noData(undefined), true);
  assert.equal(noData({ g: G() }), true);
  assert.equal(noData({ g: G(3) }), false);
});

test("operates", () => {
  const s = { g: [0, 0, 0, 0, 0, 1 << 5, 1 << 5, 0, 0, 0, 0, 0], cd: 1 << 5 };
  assert.equal(operates(s, 5, null), true);
  assert.equal(operates(s, 0, null), false);
  assert.equal(operates(s, null, 7), true);
  assert.equal(operates(s, null, 1), false);
  assert.equal(operates(s, 5, 6), true);
  assert.equal(operates(s, 5, 1), false);
  assert.equal(operates(undefined, 5, null), false);
});

test("grid cells", () => {
  const cells = gridCells({ g: G(1) });
  assert.equal(cells.length, 84);
  assert.equal(cells.filter((c) => c.on).length, 7);
  assert.deepEqual(cells[0], { month: 1, day: 0, on: true });
});

test("aircraft families", () => {
  assert.equal(aircraftFamily("B77W"), "Boeing 777");
  assert.equal(aircraftFamily("A21N"), "Airbus A320 family");
  assert.equal(aircraftFamily("A388"), "Airbus A380");
  assert.equal(aircraftFamily("ZZZZ"), "ZZZZ");
  assert.equal(acText([["B77W", 0.6], ["A35K", 0.4]]), "Boeing 777 60%, Airbus A350 40%");
});

test("safeUrl keeps only web links", async () => {
  const { safeUrl } = await import("../js/ui.js");
  assert.equal(safeUrl("https://www.britishairways.com/"), "https://www.britishairways.com/");
  assert.equal(safeUrl("javascript:alert(1)"), null);
  assert.equal(safeUrl(undefined), null);
});
