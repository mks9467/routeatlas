// Test helper: a fetch() that reads the fixture data directory.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures");
export const fixtureFetch = async (url) => {
  const p = path.join(DIR, url);
  if (!fs.existsSync(p)) return new Response("missing", { status: 404 });
  return new Response(fs.readFileSync(p));
};
