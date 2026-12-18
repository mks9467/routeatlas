// Start view: what this is, the busiest airports, and when the data was refreshed.
import { html, on } from "../ui.js";
import { dateText, mount, plural } from "./common.js";

export function render(el, ctx) {
  const { db, globe } = ctx;
  globe.clear();
  ctx.lastFocus = null;
  const top = [...db.airports.values()].filter((a) => a.deg > 0).sort((a, b) => b.deg - a.deg).slice(0, 12);
  const node = mount(el, html`
    <div class="hero"><h1 style="font-size:28px">Every direct flight, on one globe</h1></div>
    <p class="sub">Pick an airport on the globe or search above to see where you can fly nonstop, which airlines fly it,
      and on which days and months.</p>
    <div class="stats">
      <div class="stat"><b>${db.airports.size.toLocaleString("en-US")}</b><span>airports</span></div>
      <div class="stat"><b>${db.routes.length.toLocaleString("en-US")}</b><span>routes</span></div>
      <div class="stat"><b>${db.airlines.size.toLocaleString("en-US")}</b><span>airlines</span></div>
    </div>
    <div class="section"><h2>Busiest airports by destinations</h2>
      <div class="list">${top.map((a) => html`<button class="row" data-goto="${a.i}"><span class="code">${a.i}</span>
        <span class="name">${a.m || a.n}</span><span class="right">${plural(a.deg, "destination")}</span></button>`)}</div></div>
    <p class="note">Data updated ${dateText(db.meta.built?.slice(0, 10))} · next update ${dateText(db.meta.next)}.
      <a href="#updates">What changed</a> · <a href="#credits">Sources</a></p>`.s);
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
}
