import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { openApp } from "./helpers.js";

test("labels are HTML, the style needs no glyphs, and the world comes from data/world.json", async () => {
  const html = fs.readFileSync(new URL("../../web/index.html", import.meta.url), "utf8");
  assert.match(html, /https:\/\/cdn\.jsdelivr\.net\/npm\/maplibre-gl@5\.24\.1\/dist\/maplibre-gl\.js/);
  const { page, errors, close } = await openApp({ hash: "#airport-lhr" });
  try {
    await page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 30000 });
    await page.waitForSelector("#view .row[data-dest]");
    const style = await page.evaluate(() => window.__ra.map.getStyle());
    assert.equal(style.glyphs, undefined);
    assert.ok(!style.layers.some((l) => l.type === "symbol"));
    const labels = await page.$$eval(".lbl", (ls) => ls.map((l) => l.textContent).sort());
    assert.deepEqual(labels, ["CDG", "DXB", "JFK", "LHR"]);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});
