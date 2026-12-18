// Units: km or miles, Celsius or Fahrenheit, 24 or 12 hour clock.
import { $, html, raw } from "../ui.js";
import { openPop, closePop } from "./filterbar.js";

const radio = (name, value, checked, label) =>
  html`<label><input type="radio" name="${name}" value="${value}" ${raw(checked ? "checked" : "")}> ${label}</label>`;

export function initUnits(ctx) {
  const btn = $("#unitsbtn");
  btn.addEventListener("click", () => {
    if (!$("#pop").hidden) { closePop(); return; }
    const u = ctx.units;
    openPop(btn, "units", html`<h4>Distance</h4>${radio("dist", "km", u.dist === "km", "Kilometres")}${radio("dist", "mi", u.dist === "mi", "Miles")}
      <h4 style="margin-top:10px">Temperature</h4>${radio("temp", "C", u.temp === "C", "Celsius")}${radio("temp", "F", u.temp === "F", "Fahrenheit")}
      <h4 style="margin-top:10px">Clock</h4>${radio("h12", "0", !u.h12, "24-hour")}${radio("h12", "1", u.h12, "12-hour")}`.s, (p) => {
      p.addEventListener("input", (e) => {
        const t = e.target, next = { ...ctx.units };
        if (t.name === "dist") next.dist = t.value;
        if (t.name === "temp") next.temp = t.value;
        if (t.name === "h12") next.h12 = t.value === "1";
        ctx.setUnits(next);
      });
    });
  });
}
