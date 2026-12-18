// A country: its airports and where you can fly from them.
import { html, on } from "../ui.js";
import { mount, plural, CONTINENT } from "./common.js";

export function render(el, ctx, v) {
  const { db, globe } = ctx;
  const c = db.countries[v.id];
  const airports = [...db.airports.values()].filter((a) => a.cc === v.id).sort((a, b) => b.deg - a.deg);
  if (!c || !airports.length) { mount(el, html`<p class="empty">No airports with direct flights in this country.</p>`.s); globe.clear(); return; }
  const codes = new Set(airports.map((a) => a.i));
  const routes = db.routes.filter((r) => codes.has(r.a) || codes.has(r.b));
  const abroad = new Set(routes.flatMap((r) => [r.a, r.b]).filter((x) => !codes.has(x)).map((x) => db.airports.get(x)?.cc));
  globe.showNetwork(routes.slice(0, 2500).map((r) => ({ a: r.a, b: r.b })), airports.slice(0, 3).map((a) => a.i));
  if (ctx.lastFocus !== `cc-${v.id}`) { globe.focus(airports[0].i, 4000); ctx.lastFocus = `cc-${v.id}`; }
  const node = mount(el, html`
    <div class="hero"><span class="big code">${v.id}</span><h1>${c.n}</h1></div>
    <p class="sub">${CONTINENT[c.ct] || ""}</p>
    <div class="stats">
      <div class="stat"><b>${airports.length}</b><span>airports</span></div>
      <div class="stat"><b>${routes.length}</b><span>routes</span></div>
      <div class="stat"><b>${abroad.size}</b><span>countries reached</span></div>
    </div>
    <div class="list">${airports.map((a) => html`<button class="row" data-goto="${a.i}"><span class="code">${a.i}</span>
      <span class="name">${a.m || a.n}</span><span class="right">${plural(a.deg, "destination")}</span></button>`)}</div>`.s);
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
}
