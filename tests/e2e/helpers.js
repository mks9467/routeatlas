import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)("playwright");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../web");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".woff2": "font/woff2", ".pbf": "application/x-protobuf", ".png": "image/png", ".svg": "image/svg+xml" };

const FIXTURES = path.join(ROOT, "tests", "fixtures");

export async function startServer(root = ROOT, fixtures = true) {
  const server = http.createServer((req, res) => {
    const url = decodeURIComponent(new URL(req.url, "http://x").pathname);
    let file = path.join(root, url.endsWith("/") ? url + "index.html" : url);
    if (fixtures && url.startsWith("/data/") && fs.existsSync(path.join(FIXTURES, url))) file = path.join(FIXTURES, url);
    if (!file.startsWith(root) || !fs.existsSync(file)) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  return { server, url: `http://127.0.0.1:${server.address().port}/` };
}

export async function openApp(options = {}) {
  const { server, url } = await startServer(ROOT, options.fixtures !== false);
  const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const context = await browser.newContext({ viewport: options.viewport || { width: 1440, height: 900 },
    locale: options.locale || "en-US",
    deviceScaleFactor: 1, reducedMotion: options.reducedMotion || "no-preference", colorScheme: options.colorScheme || "light" });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(url + (options.hash || ""));
  const close = async () => { await browser.close(); server.close(); };
  return { page, errors, close, url };
}
