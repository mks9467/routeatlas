// Views live in the URL hash as plain names: #airport-lhr, #route-lhr-jfk, #airline-dl-plus, #country-gb …
// A metro area (London, all airports) is written m:LON in state and "mlon" in the hash.
const place = (s) => (s.length === 4 && s[0] === "m" ? `m:${s.slice(1).toUpperCase()}` : s.toUpperCase());
const placeHash = (code) => (code.startsWith("m:") ? `m${code.slice(2)}` : code).toLowerCase();

function airlineFromHash(s) {
  let id = s.startsWith("x-") ? `~${s.slice(2)}` : s;
  if (id.endsWith("-plus")) id = id.slice(0, -5) + "+";
  return id.toUpperCase();
}

function airlineToHash(id) {
  let s = id.startsWith("~") ? `x-${id.slice(1)}` : id;
  if (s.endsWith("+")) s = s.slice(0, -1) + "-plus";
  return s.toLowerCase().replace(/[^a-z0-9-]+/g, "-");
}

export function parse(hash) {
  const h = String(hash || "").replace(/^#/, "").toLowerCase();
  let m;
  if ((m = h.match(/^airport-(m?[a-z0-9]{3})$/))) return { view: "airport", a: place(m[1]) };
  if ((m = h.match(/^route-(m?[a-z0-9]{3})-(m?[a-z0-9]{3})$/))) return { view: "route", a: place(m[1]), b: place(m[2]) };
  if ((m = h.match(/^airline-([a-z0-9-]+)$/))) return { view: "airline", id: airlineFromHash(m[1]) };
  if ((m = h.match(/^country-([a-z]{2})$/))) return { view: "country", id: m[1].toUpperCase() };
  if (["climate", "updates", "credits"].includes(h)) return { view: h };
  return { view: "home" };
}

export function toHash(s) {
  switch (s.view) {
    case "airport": return `#airport-${placeHash(s.a)}`;
    case "route": return `#route-${placeHash(s.a)}-${placeHash(s.b)}`;
    case "airline": return `#airline-${airlineToHash(s.id)}`;
    case "country": return `#country-${s.id.toLowerCase()}`;
    case "climate": case "updates": case "credits": return `#${s.view}`;
    default: return "";
  }
}
