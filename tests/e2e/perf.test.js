import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

const ready = (page) => page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 30000 });

async function frameP95(reducedMotion) {
  const { page, errors, close } = await openApp({ reducedMotion });
  try {
    await ready(page);
    const p95 = await page.evaluate(async () => {
      const { db, api, map } = window.__ra;
      const dests = [];
      for (let i = 0; i < 300; i++) {
        const code = "Z" + i;
        db.airports.set(code, { i: code, la: -60 + (i * 37) % 130, lo: -180 + (i * 53) % 360, deg: 1, n: code, m: code });
        dests.push({ iata: code });
      }
      api.showRoutes("LHR", dests);
      const times = [];
      let last = performance.now();
      await new Promise((resolve) => {
        const step = (t) => { times.push(t - last); last = t; map.triggerRepaint(); if (times.length < 60) requestAnimationFrame(step); else resolve(); };
        requestAnimationFrame(step);
      });
      times.sort((a, b) => a - b);
      return times[Math.floor(times.length * 0.95)];
    });
    return { p95, errors };
  } finally {
    await close();
  }
}

test("loads quickly", async () => {
  const t0 = Date.now();
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    assert.ok(Date.now() - t0 < 8000, `load took ${Date.now() - t0} ms`);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("animating 300 arcs adds little to the cost of a frame", async () => {
  // Headless Chromium renders WebGL in software, so compare against a still frame instead of a fixed budget.
  const still = await frameP95("reduce");
  const moving = await frameP95("no-preference");
  assert.ok(moving.p95 < still.p95 * 1.3 + 30, `animated p95 ${moving.p95} ms vs still ${still.p95} ms`);
  assert.deepEqual([...still.errors, ...moving.errors], []);
});

test("night shading draws without outlines and lighter in the light theme", async () => {
  const { page, close } = await openApp({ colorScheme: "light" });
  try {
    await ready(page);
    const p = await page.evaluate(() => ({
      aa: window.__ra.map.getPaintProperty("night-0", "fill-antialias"),
      op: window.__ra.map.getPaintProperty("night-0", "fill-opacity"),
    }));
    assert.equal(p.aa, false);
    assert.ok(p.op <= 0.08, `opacity ${p.op}`);
  } finally {
    await close();
  }
});

test("keyboard: tab reaches search, filters and views with a visible focus ring", async () => {
  const { page, close } = await openApp({ hash: "#airport-lhr" });
  try {
    await ready(page);
    await page.waitForSelector("#view .row[data-dest]");
    const seen = new Set();
    let ring = false;
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press("Tab");
      const info = await page.evaluate(() => {
        const el = document.activeElement;
        const cs = getComputedStyle(el);
        return { id: el.id || el.dataset.filter || el.dataset.dest || el.getAttribute("href") || el.tagName,
          outline: cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) >= 2 };
      });
      seen.add(info.id);
      ring ||= info.outline;
    }
    for (const id of ["from", "to", "#climate", "alliance"]) assert.ok(seen.has(id), `tab reaches ${id}: ${[...seen]}`);
    assert.ok(ring, "focus ring visible");
  } finally {
    await close();
  }
});
