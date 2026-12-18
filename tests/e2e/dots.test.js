import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

const ready = (page) => page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 60000 });
// Wait until the map has drawn what it was given (animated arcs keep it from ever going idle, so allow for that).
const idle = (page) => page.evaluate(() => new Promise((resolve) => {
  const { map } = window.__ra;
  map.once("idle", resolve);
  map.triggerRepaint();
  setTimeout(resolve, 2500);
}));
// Destination tiers, written out by hand: 1–9, 10–49, 50–149, 150 and more.
const tier = (deg) => (deg >= 150 ? 3 : deg >= 50 ? 2 : deg >= 10 ? 1 : 0);

// The drawn dots with the size and colour MapLibre worked out for each. On the globe a whole-screen query
// returns only some of them, so ask box by box and merge.
function readMap(page) {
  return page.evaluate(() => {
    const rgb = (c) => `rgb(${Math.round(c.r * 255)}, ${Math.round(c.g * 255)}, ${Math.round(c.b * 255)})`;
    const { map } = window.__ra;
    const legend = document.querySelector("#legend");
    const c = map.getCanvas(), w = c.clientWidth, h = c.clientHeight, seen = new Map();
    for (let i = 0; i < 6; i++) for (let j = 0; j < 6; j++) {
      const box = [[(i * w) / 6, (j * h) / 6], [((i + 1) * w) / 6, ((j + 1) * h) / 6]];
      for (const f of map.queryRenderedFeatures(box, { layers: ["airports"] })) seen.set(f.properties.code, f);
    }
    return {
      shown: Boolean(legend) && !legend.hidden && legend.offsetParent !== null,
      keys: [...(legend?.querySelectorAll("li") || [])].map((li) => ({
        label: li.textContent.trim(), color: getComputedStyle(li.querySelector("i")).backgroundColor })),
      dots: [...seen.values()].map((f) => ({
        code: f.properties.code, deg: f.properties.deg, r: f.layer.paint["circle-radius"], color: rgb(f.layer.paint["circle-color"]) })),
    };
  });
}

test("airport dots share one size and take their destination tier's colour, as the legend shows", async () => {
  const { page, errors, close } = await openApp({ fixtures: false });
  try {
    await ready(page);
    for (const theme of ["light", "dark"]) {
      await page.evaluate((t) => { document.documentElement.dataset.theme = t; }, theme);
      await idle(page);
      const { shown, keys, dots } = await readMap(page);
      assert.ok(shown, `${theme}: legend visible`);
      assert.deepEqual(keys.map((k) => k.label), ["1–9", "10–49", "50–149", "150+"]);
      assert.equal(new Set(keys.map((k) => k.color)).size, 4, `${theme}: four different colours`);
      assert.ok(dots.length > 300, `${theme}: ${dots.length} dots drawn`);
      assert.deepEqual([...new Set(dots.map((d) => d.r))].length, 1, `${theme}: one dot size`);
      assert.equal(new Set(dots.map((d) => tier(d.deg))).size, 4, `${theme}: every tier on screen`);
      for (const d of dots) assert.equal(d.color, keys[tier(d.deg)].color, `${theme}: ${d.code} with ${d.deg} destinations`);
    }
    // The climate explorer paints its own colours; the destination key steps aside until it is done.
    await page.evaluate(() => window.__ra.api.colorAirports(new Map([["LHR", "#ff0000"]])));
    assert.equal((await readMap(page)).shown, false);
    await page.evaluate(() => window.__ra.api.colorAirports(null));
    assert.equal((await readMap(page)).shown, true);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("a picked airport stands out from its destinations, which keep their tier colour", async () => {
  const { page, errors, close } = await openApp({ fixtures: false, hash: "#airport-lhr" });
  try {
    await ready(page);
    await page.waitForSelector("#view .row[data-dest]");
    await idle(page);
    const { keys, dots } = await readMap(page);
    const lhr = dots.find((d) => d.code === "LHR");
    const others = dots.filter((d) => d.code !== "LHR");
    assert.ok(lhr, "LHR drawn");
    assert.ok(others.length > 50);
    assert.ok(others.every((d) => d.r < lhr.r), "the picked airport is the biggest dot");
    assert.equal(new Set(others.map((d) => d.r)).size, 1, "everything else shares one size");
    assert.ok(!keys.some((k) => k.color === lhr.color), "the picked airport is not in a tier colour");
    for (const d of others) assert.equal(d.color, keys[tier(d.deg)].color, `${d.code} with ${d.deg} destinations`);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("hovering a dot names the airport and how many places it flies to", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    await idle(page);
    const pt = await page.evaluate(() => { const a = window.__ra.db.airports.get("DXB"); return window.__ra.map.project([a.lo, a.la]); });
    await page.mouse.move(pt.x, pt.y);
    await page.waitForSelector("#tip:not([hidden])");
    assert.match(await page.textContent("#tip"), /^DXB Dubai · 3 destinations$/);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("the four destination tiers are clearly different colours, not shades of one, in both themes", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    for (const theme of ["light", "dark"]) {
      await page.evaluate((t) => { document.documentElement.dataset.theme = t; }, theme);
      const hues = await page.$$eval("#legend li i", (is) => is.map((i) => {
        const [r, g, b] = getComputedStyle(i).backgroundColor.match(/\d+/g).map((x) => Number(x) / 255);
        const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
        if (!d) return 0;
        const h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
        return (h * 60 + 360) % 360;
      }));
      assert.equal(hues.length, 4);
      for (let i = 0; i < 4; i++) for (let j = i + 1; j < 4; j++) {
        const apart = Math.min(Math.abs(hues[i] - hues[j]), 360 - Math.abs(hues[i] - hues[j]));
        assert.ok(apart >= 30, `${theme}: tiers ${i} and ${j} are only ${Math.round(apart)}° apart in hue`);
      }
    }
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});
