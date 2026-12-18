// From / To search with suggestions (airports, metro areas, countries) and keyboard support.
import { $, html } from "../ui.js";
import { search } from "../search.js";

export function initSearch(ctx) {
  const from = $("#from"), to = $("#to"), box = $("#suggest");
  let active = null, items = [], sel = -1;

  function show() {
    items = search(ctx.idx, active.value, 8);
    if (!active.value.trim() || !items.length) { box.hidden = true; return; }
    box.innerHTML = items.map((it, i) => html`<button type="button" role="option" data-i="${i}" data-code="${it.code}"
      data-type="${it.type}" aria-selected="${i === sel}"><span class="code">${it.type === "country" ? "" : it.code}</span>
      <span>${it.label}<br><small class="muted">${it.sub}</small></span></button>`.s).join("");
    box.hidden = false;
  }

  function choose(it) {
    box.hidden = true;
    if (!it) return;
    if (it.type === "country") { active.blur(); ctx.go({ view: "country", id: it.code }); return; }
    const spec = it.type === "metro" ? `m:${it.code}` : it.code;
    const isTo = active === to;
    active.blur();
    if (isTo) {
      if (ctx.fromSpec) ctx.go({ view: "route", a: ctx.fromSpec, b: spec });
      else { ctx.toSpec = spec; to.value = ctx.placeLabel(spec); from.focus(); }
    } else if (ctx.toSpec && ctx.toSpec !== spec) {
      ctx.go({ view: "route", a: spec, b: ctx.toSpec });
    } else {
      ctx.go({ view: "airport", a: spec });
    }
  }

  for (const input of [from, to]) {
    input.addEventListener("focus", () => { active = input; input.select(); });
    input.addEventListener("input", () => { active = input; sel = -1; show(); });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!items.length) return;
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        show();
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (!input.value.trim() && input === to && ctx.fromSpec) { ctx.go({ view: "airport", a: ctx.fromSpec }); return; }
        choose(items[Math.max(sel, 0)]);
      } else if (e.key === "Escape") {
        box.hidden = true;
        input.blur();
      }
    });
    input.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== from && document.activeElement !== to) { box.hidden = true; ctx.syncSearch(); } }, 150));
  }
  box.addEventListener("mousedown", (e) => e.preventDefault());
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-i]");
    if (b) choose(items[Number(b.dataset.i)]);
  });
  $("#swap").addEventListener("click", () => {
    if (ctx.fromSpec && ctx.toSpec) ctx.go({ view: "route", a: ctx.toSpec, b: ctx.fromSpec });
  });
  $("#search").addEventListener("submit", (e) => e.preventDefault());

  ctx.syncSearch = () => {
    const v = ctx.state;
    const a = v.view === "airport" || v.view === "route" ? v.a : null;
    const b = v.view === "route" ? v.b : null;
    ctx.fromSpec = a;
    ctx.toSpec = b ?? (a ? null : ctx.toSpec);
    if (document.activeElement !== from) from.value = a ? ctx.placeLabel(a) : "";
    if (document.activeElement !== to) to.value = ctx.toSpec ? ctx.placeLabel(ctx.toSpec) : "";
  };
}
