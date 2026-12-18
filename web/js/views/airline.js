// An airline's network: every route it flies and its biggest airports.
import { html, on, safeUrl } from "../ui.js";
import { mount, ALLIANCE } from "./common.js";

export function render(el, ctx, v) {
  const { db, globe } = ctx;
  const l = db.airlines.get(v.id);
  if (!l) { mount(el, html`<p class="empty">Unknown airline.</p>`.s); globe.clear(); return; }
  const mine = (s) => s.al === v.id || db.airlines.get(s.al)?.p === v.id;
  const routes = db.routes.filter((r) => r.s.some(mine));
  const counts = new Map();
  for (const r of routes) for (const c of [r.a, r.b]) counts.set(c, (counts.get(c) || 0) + 1);
  const hubs = [...counts].sort((a, b) => b[1] - a[1]);
  const brands = [...db.airlines.values()].filter((x) => x.p === v.id);
  globe.showNetwork(routes.slice(0, 3000).map((r) => ({ a: r.a, b: r.b, color: l.col })), hubs.slice(0, 3).map(([c]) => c));
  if (hubs.length && ctx.lastFocus !== `al-${v.id}`) { globe.focus(hubs[0][0], 6000); ctx.lastFocus = `al-${v.id}`; }
  const node = mount(el, html`
    <div class="hero"><span class="big code">${l.iata || l.icao || ""}</span><h1>${l.n}</h1></div>
    <p class="sub">${[l.al && ALLIANCE[l.al], l.lc ? "Low-cost" : "", l.p && `Part of ${db.airlines.get(l.p)?.n || l.p}`].filter(Boolean).join(" · ") || "Airline"}</p>
    <div class="stats">
      <div class="stat"><b>${routes.length}</b><span>routes</span></div>
      <div class="stat"><b>${counts.size}</b><span>airports</span></div>
      <div class="stat"><b>${new Set([...counts.keys()].map((c) => db.airports.get(c)?.cc)).size}</b><span>countries</span></div>
    </div>
    ${brands.length ? html`<p class="note">Includes ${brands.map((b) => b.n).join(", ")}.</p>` : ""}
    ${safeUrl(l.web) ? html`<div class="links"><a href="${safeUrl(l.web)}" target="_blank" rel="noopener">Website</a></div>` : ""}
    <div class="section"><h2>Airports by number of routes</h2><div class="list">${hubs.slice(0, 200).map(([c, n]) => html`
      <button class="row" data-goto="${c}"><span class="code">${c}</span><span class="name">${db.airports.get(c)?.m || c}</span>
        <span class="right">${n} ${n === 1 ? "route" : "routes"}</span></button>`)}</div></div>`.s);
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
}
