// Airports within a radius of another airport.
import { haversineKm } from "./geo.js";

export function nearby(db, iata, radiusKm) {
  const a = db.airports.get(iata);
  if (!a) return [];
  const out = [];
  for (const [code, b] of db.airports) {
    if (code === iata) continue;
    const km = haversineKm(a.la, a.lo, b.la, b.lo);
    if (km <= radiusKm) out.push({ iata: code, km: Math.round(km) });
  }
  return out.sort((x, y) => x.km - y.km);
}

export const area = (db, iata, radiusKm) => [iata, ...nearby(db, iata, radiusKm).map((x) => x.iata)];
