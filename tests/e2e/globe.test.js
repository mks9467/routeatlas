import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

const ready = (page) => page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 30000 });

test("globe layers, routes, animation and night shading", async () => {
  const { page, errors, close } = await openApp();
  try {
    await ready(page);
    const layers = await page.evaluate(() => ["land", "borders", "night-0", "night-3", "routes", "airports", "planes"]
      .filter((id) => window.__ra.map.getLayer(id)));
    assert.deepEqual(layers, ["land", "borders", "night-0", "night-3", "routes", "airports", "planes"]);
    assert.equal(await page.evaluate(() => window.__ra.map.getProjection()?.type), "globe");
    await page.evaluate(() => window.__ra.api.showRoutes("LHR", window.__ra.dests("LHR")));
    const d = await page.evaluate(() => window.__ra.api.debug());
    assert.equal(d.routes, 3);
    assert.equal(d.selected, "LHR");
    await page.waitForTimeout(400);
    assert.ok((await page.evaluate(() => window.__ra.api.debug())).frames > 2, "planes animate");
    await page.evaluate(() => window.__ra.api.setProjection("mercator"));
    assert.equal(await page.evaluate(() => window.__ra.map.getProjection()?.type), "mercator");
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});

test("reduced motion: no animation frames", async () => {
  const { page, close } = await openApp({ reducedMotion: "reduce" });
  try {
    await ready(page);
    await page.evaluate(() => window.__ra.api.showRoutes("LHR", window.__ra.dests("LHR")));
    await page.waitForTimeout(400);
    assert.equal((await page.evaluate(() => window.__ra.api.debug())).frames, 0);
  } finally {
    await close();
  }
});
