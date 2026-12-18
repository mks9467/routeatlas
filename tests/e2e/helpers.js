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
  // The page loads libraries and fonts from jsDelivr; serve those requests from the vendored copies.
  const CDN = { "maplibre-gl.js": "maplibre-gl.js", "maplibre-gl.css": "maplibre-gl.css", "topojson-client.min.js": "topojson-client.min.js",
    "manrope-latin-400-normal.woff2": "fonts/manrope-400.woff2", "manrope-latin-600-normal.woff2": "fonts/manrope-600.woff2",
    "manrope-latin-800-normal.woff2": "fonts/manrope-800.woff2", "space-grotesk-latin-600-normal.woff2": "fonts/space-grotesk-600.woff2" };
  await context.route("https://cdn.jsdelivr.net/**", (route) => {
    const local = CDN[route.request().url().split("/").pop()];
    return local && !options.blockLibs ? route.fulfill({ path: path.join(ROOT, "vendor", local) }) : route.abort();
  });
  if (options.blockLibs) await context.route("**/vendor/**", (route) => route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(url + (options.hash || ""));
  const close = async () => { await browser.close(); server.close(); };
  return { page, errors, close, url };
}
