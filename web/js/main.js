// Boot (minimal shell; the globe, data and views are wired in later tasks).
const map = new maplibregl.Map({
  container: "map",
  style: { version: 8, sources: {}, layers: [{ id: "ocean", type: "background", paint: { "background-color": "#0b2733" } }] },
  center: [10, 30], zoom: 1.4, attributionControl: false,
});
map.on("load", () => {
  document.getElementById("loading").hidden = true;
  document.documentElement.dataset.ready = "1";
});
