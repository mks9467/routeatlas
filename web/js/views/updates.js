// When the data was refreshed and which routes were added or dropped.
import { html, on } from "../ui.js";
import { dateText, mount } from "./common.js";

export function render(el, ctx) {
  const { db, globe } = ctx;
  globe.clear();
  const m = db.meta, ch = db.changes || { added: [], removed: [] };
  const name = (id) => db.airlines.get(id)?.n || id;
  const list = (items) => html`<div class="list">${items.map(([a, b, al]) => html`<button class="row" data-route="${a}-${b}">
    <span class="code">${a}</span><span class="name">${a} – ${b}</span><span class="right">${name(al)}</span></button>`)}</div>`;
  const node = mount(el, html`
    <div class="hero"><h1 style="font-size:28px">Updates</h1></div>
    <p class="sub">The data refreshes by itself on the 1st and 15th of every month.</p>
    <dl class="kv">
      <dt>Last update</dt><dd>${dateText(m.built?.slice(0, 10))}</dd>
      <dt>Next update</dt><dd>${dateText(m.next)}</dd>
      ${m.schedule?.from ? html`<dt>Schedules</dt><dd>observed ${dateText(m.schedule.from)} – ${dateText(m.schedule.to)} (${m.schedule.weeks} sample weeks)</dd>` : ""}
      <dt>Routes</dt><dd>${(m.counts?.routes || 0).toLocaleString("en-US")} airport pairs, ${(m.counts?.carrier_routes || 0).toLocaleString("en-US")} airline routes</dd>
    </dl>
    ${ch.since ? html`
      <div class="section"><h2>New since ${dateText(ch.since.slice(0, 10))} (${ch.added.length})</h2>${ch.added.length ? list(ch.added) : html`<p class="muted">None.</p>`}</div>
      <div class="section"><h2>Dropped since ${dateText(ch.since.slice(0, 10))} (${ch.removed.length})</h2>${ch.removed.length ? list(ch.removed) : html`<p class="muted">None.</p>`}</div>`
      : html`<p class="note">This is the first build, so there is nothing to compare yet.</p>`}`.s);
  on(node, "click", "[data-route]", (e, b) => { const [a, d] = b.dataset.route.split("-"); ctx.go({ view: "route", a, b: d }); });
}
