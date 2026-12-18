import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { openApp } from "./helpers.js";

const SHOTS = new URL("./screens/", import.meta.url).pathname;
fs.mkdirSync(SHOTS, { recursive: true });
const ready = (page) => page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 30000 });

async function pick(page, field, text, code) {
  await page.fill(`#${field}`, text);
  await page.waitForSelector(`#suggest button[data-code="${code}"]`);
  await page.click(`#suggest button[data-code="${code}"]`);
}

test("search, airport list, route grid, filters, no-direct alternatives", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await pick(page, "from", "lhr", "LHR");
    await page.waitForSelector("#view .row[data-dest]");
    assert.equal(await page.evaluate(() => location.hash), "#airport-lhr");
    assert.deepEqual(await page.$$eval("#view .row[data-dest]", (rs) => rs.map((r) => r.dataset.dest).sort()), ["CDG", "DXB", "JFK"]);
    await page.screenshot({ path: SHOTS + "airport-desktop.png" });

    await page.click('#view .row[data-dest="JFK"]');
    await page.waitForSelector("#view .carrier");
    assert.equal(await page.evaluate(() => location.hash), "#route-lhr-jfk");
    const text = await page.textContent("#view");
    assert.match(text, /British Airways/);
    assert.match(text, /Daily/);
    assert.ok(await page.locator("#view .grid .c").count() >= 84);
    assert.match(text, /No schedule data yet/);                 // American has no own data in the fixture
    const hrefs = await page.$$eval("#view .links a", (as) => as.map((a) => a.href));
    assert.ok(hrefs.some((h) => h.startsWith("https://www.google.com/travel/flights")));
    assert.ok(hrefs.some((h) => h.startsWith("https://www.skyscanner.net/")));
    assert.ok(!hrefs.some((h) => /kayak/i.test(h)));
    await page.screenshot({ path: SHOTS + "route-desktop.png" });

    await page.goto(page.url().replace(/#.*/, "") + "#airport-jfk");
    await page.waitForSelector('#view .row[data-dest="FRA"]');
    await page.click('#filterbar [data-filter="alliance"]');
    await page.click('#pop input[value="star"]');
    await page.waitForFunction(() => document.querySelectorAll("#view .row[data-dest]").length === 1);
    assert.deepEqual(await page.$$eval("#view .row[data-dest]", (rs) => rs.map((r) => r.dataset.dest)), ["FRA"]);
    await page.keyboard.press("Escape");
    await page.click('#filterbar [data-filter="reset"]');
    await page.waitForFunction(() => document.querySelectorAll("#view .row[data-dest]").length === 4);

    await page.goto(page.url().replace(/#.*/, "") + "#route-lcy-jfk");
    await page.waitForSelector("#view .alt");
    const alt = await page.textContent("#view");
    assert.match(alt, /No direct flights/);
    assert.match(alt, /LHR/);

    for (const view of ["#airline-ba", "#country-gb", "#updates", "#credits", "#airport-mlon"]) {
      await page.goto(page.url().replace(/#.*/, "") + view);
      await page.waitForFunction((v) => document.querySelector("#view")?.dataset.view === v.split("-")[0].slice(1), view);
    }
    assert.match(await page.textContent("#view"), /LGW|Gatwick/);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("phone layout: bottom sheet and map both visible", async () => {
  const { page, errors, close } = await openApp({ viewport: { width: 390, height: 844 }, hash: "#airport-lhr" });
  try {
    await ready(page);
    await page.waitForSelector("#view .row[data-dest]");
    const panel = await page.locator("#panel").boundingBox();
    assert.ok(panel.y > 844 * 0.4 && panel.y < 844 * 0.6, `panel top ${panel.y}`);
    assert.ok((await page.locator("#map canvas").boundingBox()).height > 700);
    await page.screenshot({ path: SHOTS + "airport-phone.png" });
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("climate explorer: warm nonstop destinations from LHR in July", async () => {
  const { page, errors, close } = await openApp({ hash: "#airport-lhr", locale: "en-GB" });
  try {
    await ready(page);
    await page.waitForSelector("#view .row[data-dest]");
    await page.goto(page.url().replace(/#.*/, "") + "#climate");
    await page.waitForSelector("#cmonth");
    await page.selectOption("#cmonth", "7");
    await page.selectOption("#cscope", "from");
    await page.fill("#corigin", "LHR");
    await page.press("#corigin", "Enter");
    // typing into one box and then the next must keep both values (Dubai's July high is 31 °C)
    await page.fill("#hmin", "25");
    await page.fill("#hmax", "30");
    await page.press("#hmax", "Enter");
    await page.waitForFunction(() => /^0 places match/.test(document.querySelector("#cresult")?.textContent || ""));
    assert.equal(await page.inputValue("#hmin"), "25");
    assert.equal(await page.inputValue("#hmax"), "30");
    await page.fill("#hmax", "35");
    await page.press("#hmax", "Enter");
    await page.waitForFunction(() => document.querySelectorAll("#view .row[data-goto]").length > 0);
    const rows = await page.$$eval("#view .row[data-goto]", (rs) => rs.map((r) => [r.dataset.goto, Number(r.dataset.value)]));
    assert.deepEqual(rows, [["DXB", 31]]);
    assert.ok(rows.every(([, v]) => v >= 25 && v <= 35));
    await page.screenshot({ path: SHOTS + "climate-desktop.png" });
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});
