import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

const ready = (page) => page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 60000 });
const drawn = (page, n) => page.waitForFunction((n) => window.__ra.api.debug().routes === n, n, { timeout: 20000 });
const texts = (page, sel) => page.$$eval(sel, (els) => els.map((e) => e.textContent.replace(/\s+/g, " ").trim()));

test("choosing an alliance on the start view draws every route its airlines fly", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await page.click('#filterbar [data-filter="alliance"]');
    await page.click('#pop input[value="oneworld"]');
    await drawn(page, 5);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => document.querySelector("#view h1")?.textContent === "oneworld");
    assert.deepEqual(await texts(page, "#view .stat"), ["5 routes", "7 airports", "6 countries"]);
    assert.deepEqual(await page.$$eval("#view .row[data-airline]", (rs) => rs.map((r) => [r.dataset.airline, r.querySelector(".right").textContent])),
      [["BA", "4 routes"], ["AA", "1 route"], ["QF", "1 route"]]);
    assert.deepEqual(await page.$$eval("#view .row[data-goto]", (rs) => rs.slice(0, 3).map((r) => r.dataset.goto)), ["LHR", "DXB", "JFK"]);

    // The choice is remembered: a reload comes back to the same network.
    await page.reload();
    await ready(page);
    await drawn(page, 5);

    // An airport from the list opens with the same filter.
    await page.click('#view .row[data-goto="LHR"]');
    await page.waitForSelector("#view .row[data-dest]");
    assert.deepEqual(await page.$$eval("#view .row[data-dest]", (rs) => rs.map((r) => r.dataset.dest).sort()), ["CDG", "DXB", "JFK"]);

    // Back on the start view, Reset brings back the plain globe with nothing drawn.
    await page.click(".brand");
    await drawn(page, 5);
    await page.click('#filterbar [data-filter="reset"]');
    await drawn(page, 0);
    await page.waitForFunction(() => /Every direct flight/.test(document.querySelector("#view h1")?.textContent));
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("picking one airline in the filter shows its whole network, also one click away from an airport", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await page.click('#filterbar [data-filter="airlines"]');
    await page.check('#pop input[name="al"][value="EK"]');
    await drawn(page, 3);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => document.querySelector("#view h1")?.textContent === "Emirates");
    assert.equal(await page.locator("#view .row[data-airline]").count(), 0, "no airline list for a single airline");

    await page.evaluate(() => { location.hash = "#airport-lhr"; });
    await page.waitForSelector('#view .row[data-dest="DXB"]');
    await drawn(page, 1);
    await page.click("#view [data-network]");
    await page.waitForFunction(() => document.querySelector("#view").dataset.view === "home");
    await drawn(page, 3);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("day filters on the start view read every schedule file and keep the routes flown that day", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await page.click('#filterbar [data-filter="days"]');
    await page.check('#pop input[name="day"][value="5"]');
    await drawn(page, 1);
    assert.deepEqual(await texts(page, "#view .stat"), ["1 route", "2 airports", "2 countries"]);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("airline and country pages draw every route, however many, in thin lines without the glow", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await page.evaluate(() => {
      const { db } = window.__ra;
      db.airlines.set("ZZ", { id: "ZZ", n: "Test Air", iata: "ZZ", col: "#336699" });
      for (let i = 0; i < 3500; i++) {
        const a = `Q${i}`, b = `W${i}`;
        db.airports.set(a, { i: a, n: a, m: a, cc: "GB", ct: "EU", la: -50 + (i % 100), lo: -170 + (i % 340), deg: 1 });
        db.airports.set(b, { i: b, n: b, m: b, cc: "FR", ct: "EU", la: -40 + (i % 90), lo: -160 + ((i * 7) % 320), deg: 1 });
        db.routes.push({ a, b, d: 1000, t: [100, 100], s: [{ al: "ZZ", f: 0 }] });
      }
    });
    await page.evaluate(() => { location.hash = "#airline-zz"; });
    await drawn(page, 3500);
    assert.equal(await page.evaluate(() => window.__ra.map.getLayoutProperty("routes-glow", "visibility")), "none");
    await page.evaluate(() => { location.hash = "#country-gb"; });
    await page.waitForFunction(() => window.__ra.api.debug().routes > 3500);
    await page.evaluate(() => { location.hash = "#airport-lhr"; });
    await drawn(page, 3);
    assert.equal(await page.evaluate(() => window.__ra.map.getLayoutProperty("routes-glow", "visibility")), "visible");
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("the busiest filter, every route not flown by a low-cost airline, draws in reasonable time", async () => {
  const { page, errors, close } = await openApp({ fixtures: false });
  try {
    await ready(page);
    const ms = await page.evaluate(async () => {
      const { ctx, api, map } = window.__ra;
      const t0 = performance.now();
      ctx.setFilters({ ...ctx.filters, lowcost: "exclude" });
      await new Promise((resolve) => { const wait = () => (api.debug().routes > 0 ? resolve() : setTimeout(wait, 20)); wait(); });
      await new Promise((resolve) => map.once("idle", resolve));
      return { took: performance.now() - t0, routes: api.debug().routes };
    });
    assert.ok(ms.routes > 15000, `${ms.routes} routes`);
    assert.ok(ms.took < 12000, `took ${Math.round(ms.took)} ms`);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});
