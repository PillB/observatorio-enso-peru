// Lo usa tests/test_nivel_del_lugar.py: el nivel de cada departamento (y cuenca) en la página del Boletín y en el mapa
// de alertas, a cada hora, para compararlo con el que se cuenta a mano de las zonas del aviso.
import fs from 'node:fs';

globalThis.localStorage ||= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.location ||= { hash: '', pathname: '/', origin: 'http://x' };
const JS = new URL('../../../public/assets/js/', import.meta.url);
const { alMomento } = await import(new URL('boletin.js', JS));
const M = await import(new URL('alertmap.js', JS));
const read = (p) => JSON.parse(fs.readFileSync(new URL(`../${p}`, JS)));
const geo = read('peru-map.json');
const B = read('cuencas-mapa.json');
const shapes = read('historico/mapa.json');
const districts = { ...shapes.provinces, ...shapes.districts };
const H = { distritos: new Map(), provincias: new Map(), cuencas: new Map(), peligros: [] };
const NONE = { dep: '', fase: '', nivel: '', edad: '' };

const { doc, feed, times } = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const ACTIVE = ['vigente', 'en-curso', 'proxima'];
const CLASS = { r3: 3, r2: 2, r1: 1 };
const rated = (entries) => Object.fromEntries(entries.filter(([, r]) => r > 0).sort(([a], [b]) => (a < b ? -1 : 1)));

function cuencas(alerts, f = NONE) {
  const svg = String(M.detailView('cuencas', geo, alerts, f, { districts, B, H }).svg);
  // Lo que aún no empieza va rayado sobre el fondo (``amap-soon``): no es un nivel de ahora.
  return rated([...svg.matchAll(/class="bas d-(\w+)[^"]*"[^>]*data-basin="(\w+)"[^>]*>/g)]
    .map(([tag, c, code]) => [code, tag.includes('amap-soon') ? 0 : CLASS[c] || 0]));
}

/** De los distritos de cada cuenca, el nivel más alto de los avisos a esa hora, contado de las zonas de cada aviso. */
function distritosPorCuenca(alerts) {
  const out = {};
  for (const [dist, basin] of Object.entries(B.districts)) {
    for (const a of alerts) {
      const r = a.zonesNow.get(dist) || 0;
      if (r > (out[basin] || 0)) out[basin] = r;
    }
  }
  return rated(Object.entries(out));
}

const rows = times.map((iso) => {
  const now = Date.parse(iso);
  const page = alMomento(doc, now);
  const { alerts } = M.prepare(feed, now);
  const by = M.aggregate(alerts);
  // Los círculos y las cuencas, con el aviso por zonas y su copia; la estación del río es un punto.
  const spots = [...String(M.pings(geo, alerts, NONE)).matchAll(/class="ping p-(\w+)( soon)?[^"]*"[^>]*data-dep="(\d+)" data-spot="(\d+)"/g)];
  const top = {};
  for (const [, c, soon, dep] of spots) if (!soon) top[dep] = Math.max(top[dep] || 0, CLASS[c] || 0);
  // Los que ya vencieron también salen con el filtro, entre los pasados: aquí se mira lo que rige.
  const red = M.aggregate(alerts.filter((a) => ACTIVE.includes(a.phase) && M.matches(a, { ...NONE, nivel: '3' })), '3');
  const zoned = alerts.filter((a) => a.zones.size);
  // Versión B: el contorno no lleva color (el color es de los círculos), pero cada departamento dice su nivel a quien lo escucha.
  const outline = String(M.depShapes(geo, by, NONE, { paint: false }));
  const said = [...outline.matchAll(/data-dep="(\d+)"[^>]*aria-label="[^"]*?Nivel (rojo|naranja|amarillo) hoy/gi)];
  return {
    boletin: rated(page.segments.filter((s) => !s.ended).map((s) => [s.code, s.rank])),
    mapa: rated(Object.entries(by).map(([d, list]) => { const st = M.depState(list, d); return [d, st.soon ? 0 : st.rank]; })),
    circulos: rated(Object.entries(top)),
    cuencas: cuencas(zoned),
    cuencasRojo: Object.keys(cuencas(zoned, { ...NONE, nivel: '3' })).sort(),
    distritosPorCuenca: distritosPorCuenca(zoned),
    filtroRojo: Object.keys(red).sort(),
    circulosRojo: [...new Set([...String(M.pings(geo, zoned.filter((a) => ACTIVE.includes(a.phase)), { ...NONE, nivel: '3' })).matchAll(/data-dep="(\d+)"/g)].map((m) => m[1]))].sort(),
    contornoConColor: (outline.match(/ d-r[123]\b/g) || []).length,
    contornoDice: rated(said.map(([, d, w]) => [d, { rojo: 3, naranja: 2, amarillo: 1 }[w.toLowerCase()]])),
  };
});
process.stdout.write(JSON.stringify(rows));
