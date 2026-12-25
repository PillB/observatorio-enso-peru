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

/** Sube en ``m`` cada distrito de los niveles de un día al nivel más alto visto. */
function addRanks(m, levels) {
  for (const [c, rank] of zoneRanks(levels)) if ((m.get(c) || 0) < rank) m.set(c, rank);
}

/** Map(distrito → nivel 1 a 3) de las zonas de un aviso que aún no terminan a la hora ``now``. */
export function zoneLevels(it, now = Date.now()) {
  const out = new Map();
  for (const z of it?.detail?.zones || []) if (live(z, now)) addRanks(out, z.levels);
  return out;
}

/** La razón que se da en lugar del nivel (como las de ``severity.STATUS``). */
const NO_MAP = { code: 'sin-mapa-hoy', label: 'Sin nivel para hoy', why: 'el aviso sigue vigente, pero sus mapas solo dan el nivel de días que ya pasaron' };

/** Un aviso vigente cuyos días por zonas ya terminaron todos: su nivel más alto era el de un día que pasó, quizá en otro
 * lugar, y no se le da a ninguno (``plazos.days_over``). No es «verde»: ese nivel no se sabe. Los demás, tal cual. */
export function sinMapaHoy(it, now = Date.now()) {
  const days = (it?.detail?.zones || []).filter((z) => zoneRanks(z?.levels).length);
  const over = days.length > 0 && Date.parse(it.valid?.until) >= now && !days.some((z) => live(z, now));
  return over ? { ...it, severity: null, levelStatus: NO_MAP, levelConflict: null } : it;
}

const started = (z, now) => !z.from || !(Date.parse(z.from) > now);

/** Las zonas de un aviso partidas en lo de hoy y lo que viene: ``now`` es Map(distrito → nivel) de los días ya
 * empezados (el de hoy), ``later`` el de los días que aún no empiezan. Un distrito naranja hoy y rojo mañana se pinta
 * naranja con rayas rojas (docs/niveles-de-aviso.md). Una zona sin fecha de inicio cuenta como de hoy. */
export function zoneSplit(it, now = Date.now()) {
  const out = { now: new Map(), later: new Map() };
  for (const z of it?.detail?.zones || []) if (live(z, now)) addRanks(started(z, now) ? out.now : out.later, z.levels);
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
