// Avisos por zonas: qué nivel da un aviso a cada distrito (``detail.zones`` de feed.json, que arma el pipeline con
// los mapas del SENAMHI: enso/senamhi_idesep.py y enso/zonas.py). La misma lectura que ``zonas.active_levels`` en
// Python (el boletín): un día ya terminado no pinta, un rango fuera de 1 a 3 o un código que no es de distrito se
// ignora. Un departamento o una provincia toma el nivel más alto de sus distritos (docs/niveles-de-aviso.md).

const RANKS = new Set(['1', '2', '3']);

const live = (z, now) => Boolean(z) && !(z.until && Date.parse(z.until) < now);
const isDistrict = (c) => typeof c === 'string' && c.length === 6;

/** [distrito, nivel] de los niveles de un día ({"3": [distritos], …}), sin rangos fuera de 1 a 3 ni otros códigos. */
function zoneRanks(levels) {
  return Object.entries(levels || {}).filter(([key, codes]) => RANKS.has(key) && Array.isArray(codes))
    .flatMap(([key, codes]) => codes.filter(isDistrict).map((c) => [c, Number(key)]));
}

/** Map(distrito → nivel 1 a 3) de las zonas de un aviso que aún no terminan a la hora ``now``. */
export function zoneLevels(it, now = Date.now()) {
  const out = new Map();
  for (const z of it?.detail?.zones || []) {
    if (!live(z, now)) continue;
    for (const [c, rank] of zoneRanks(z.levels)) if ((out.get(c) || 0) < rank) out.set(c, rank);
  }
  return out;
}

/** El nivel más alto por unidad de ``digits`` dígitos (2: departamento, 4: provincia) de Map(distrito → nivel). */
export function byUnit(levels, digits) {
  const out = new Map();
  for (const [c, r] of levels) {
    const k = c.slice(0, digits);
    if ((out.get(k) || 0) < r) out.set(k, r);
  }
  return out;
}

/** El nivel de las zonas en un lugar (departamento, provincia o distrito): el más alto de sus distritos, o 0. */
export function rankAt(levels, code) {
  let top = 0;
  for (const [c, r] of levels) if (c.startsWith(code) && r > top) top = r;
  return top;
}

/** Las provincias de un departamento con sus distritos, del nivel más alto al más bajo: el desglose del cuadro. */
export function breakdown(levels, dep) {
  const prov = new Map();
  for (const [c, r] of levels) {
    if (!c.startsWith(dep)) continue;
    const p = c.slice(0, 4);
    if (!prov.has(p)) prov.set(p, { code: p, rank: 0, districts: [] });
    const row = prov.get(p);
    row.rank = Math.max(row.rank, r);
    row.districts.push({ code: c, rank: r });
  }
  const order = (x, y) => y.rank - x.rank || x.code.localeCompare(y.code);
  return [...prov.values()].map((p) => ({ ...p, districts: p.districts.sort(order) })).sort(order);
}
