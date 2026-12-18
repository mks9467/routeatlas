// Climate explorer (filled in by the climate task).
import { html } from "../ui.js";
import { mount } from "./common.js";

export function render(el, ctx) {
  ctx.globe.clear();
  mount(el, html`<div class="hero"><h1 style="font-size:28px">Climate explorer</h1></div>`.s);
}
