import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

test("app loads with title and no console errors", async () => {
  const { page, errors, close } = await openApp();
  try {
    assert.equal(await page.title(), "RouteAtlas");
    await page.waitForFunction(() => document.documentElement.dataset.ready === "1", null, { timeout: 30000 });
    assert.ok(await page.locator("#map canvas").count() >= 1);
    assert.deepEqual(errors, []);
  } finally {
    await close();
  }
});
