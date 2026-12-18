// Tiny DOM helpers. Values interpolated with html`` are escaped unless wrapped in raw().
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ESC[c]);

class Raw { constructor(s) { this.s = s; } toString() { return this.s; } }
export const raw = (s) => new Raw(s);

export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((v, i) => {
    if (Array.isArray(v)) out += v.map((x) => (x instanceof Raw ? x.s : esc(x))).join("");
    else out += v instanceof Raw ? v.s : esc(v);
    out += strings[i + 1];
  });
  return raw(out);
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function on(root, event, selector, handler) {
  root.addEventListener(event, (e) => {
    const el = e.target.closest(selector);
    if (el && root.contains(el)) handler(e, el);
  });
}

export function store(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem("routeatlas:" + key) ?? "null");
    localStorage.setItem("routeatlas:" + key, JSON.stringify(value));
  } catch { return null; }
  return value;
}

export const safeUrl = (u) => (typeof u === "string" && /^https?:\/\/[^\s<>"']+$/i.test(u) ? u : null);
