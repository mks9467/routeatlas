import test from "node:test";
import assert from "node:assert/strict";
import { openApp } from "./helpers.js";

test("if the map libraries cannot load, the page says so plainly", async () => {
  const { page, close } = await openApp({ blockLibs: true });
  try {
    await page.waitForSelector("#loading:not([hidden])");
    await page.waitForFunction(() => /map library/i.test(document.querySelector("#loading")?.textContent || ""), null, { timeout: 15000 });
    const text = await page.textContent("#loading");
    assert.match(text, /couldn.t load the map library/i);
    assert.doesNotMatch(text, /is not defined/);
  } finally {
    await close();
  }
});
