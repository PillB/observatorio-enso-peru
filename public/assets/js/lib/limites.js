// En qué distrito cae una posición: los límites de assets/historico/mapa.json (los mismos trazos que pinta la Memoria de
// desastres) y la proyección de assets/peru-map.json. Sin DOM: se prueba con node.
//
// Hasta el 25-12-2026 «Usar mi ubicación» medía la distancia al punto central de cada distrito: en el pueblo de Catacaos
// ofrecía La Arena, Veintiseis de Octubre y Cura Mori, y ninguno era el suyo, porque el centro de un distrito grande
// queda a decenas de kilómetros de su pueblo. Aquí se mide al límite: primero el distrito donde cae el punto y después
// sus vecinos, porque los trazos están simplificados y cerca de un límite no se puede asegurar de qué lado está.

/** Kilómetros de un grado de latitud. */
export const KM_POR_GRADO = 111.32;
/** Más lejos que esto del límite más cercano, la posición no está en el Perú: una bahía o el error de un celular sin GPS
 * son unos kilómetros. */
export const FUERA_KM = 20;

/** Los anillos de un trazo de mapa.json: «M x y», después pasos relativos («l dx dy dx dy …») y «z» al cerrar cada uno. */
export function anillos(d) {
  return String(d || '').split(/z/i).map((parte) => {
    const n = (parte.match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
    let x = 0, y = 0;
    const out = [];
    for (let i = 0; i + 1 < n.length; i += 2) { x += n[i]; y += n[i + 1]; out.push([x, y]); }
    return out;
  }).filter((r) => r.length > 2);
}

/** Los lados de un anillo cerrado: [[x1, y1, x2, y2], …]. */
const lados = (r) => r.map(([x, y], i) => { const [a, b] = r[(i + 1) % r.length]; return [x, y, a, b]; });

const cruza = (x, y) => ([x1, y1, x2, y2]) => (y1 > y) !== (y2 > y) && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1;

/** Distancia de un punto a un lado, en las unidades del mapa. */
function alLado(x, y, [x1, y1, x2, y2]) {
  const dx = x2 - x1, dy = y2 - y1, l2 = dx * dx + dy * dy;
  const t = l2 ? Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / l2)) : 0;
  return Math.hypot(x - x1 - t * dx, y - y1 - t * dy);
}

/** Cuánto le falta a un punto para entrar en un trazo: 0 si está dentro (regla par-impar, como lo pinta el navegador). */
export function distancia(d, x, y) {
  const L = anillos(d).flatMap(lados);
  if (L.filter(cruza(x, y)).length % 2) return 0;
  return Math.min(Infinity, ...L.map((l) => alLado(x, y, l)));
}

const valida = (lat, lon) => Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180;

/** Los ``n`` distritos más cercanos a una posición por su límite, del que la contiene (``km`` 0) al más lejano:
 * [{code, km}, …]. Vacío si no hay mapa, la posición no es válida o queda a más de ``FUERA_KM`` del Perú. */
export function distritosEn(mapa, lonLat, lat, lon, n = 3) {
  if (!mapa?.districts || !lonLat || !valida(lat, lon)) return [];
  const { lon0, lat1, k, cos } = lonLat;
  const x = (lon - lon0) * cos * k, y = (lat1 - lat) * k;
  const out = Object.entries(mapa.districts).map(([code, { d }]) => ({ code, km: (distancia(d, x, y) / k) * KM_POR_GRADO }))
    .sort((a, b) => a.km - b.km || (a.code < b.code ? -1 : 1));
  return out.length && out[0].km <= FUERA_KM ? out.slice(0, n) : [];
}
