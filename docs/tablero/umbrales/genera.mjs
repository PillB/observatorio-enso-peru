// Calcula los umbrales propuestos y los escribe en los tres sitios que los usan: umbrales.json (para la página de los expertos), y umbrales.js y umbrales-sustento.js (para el Tablero).
// Uso: node genera.mjs. Con --revisa no escribe: termina con error si lo escrito ya no es lo que sale de la cuenta.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { PLAZOS, BASTAN, MEDIO, ALTO, alcanzan, cambios, deHistoria, percentil, porAzar, redondo, resume } from './calcula.mjs';
import { EN_TABLERO, PROPUESTAS, SOLO_TABLERO } from './propuestas.mjs';
import * as di from './sustento.mjs';

const lee = (ruta) => readFileSync(new URL(ruta, import.meta.url), 'utf8');
const DIR = '../../../public/assets/js/tablero/';

// --- La historia de cada uno
const cerrados = (k) => k.puntos.slice(0, k.puntos.length - (k.incompletos || 0));
const sonPuntos = (k) => ['%', '°C', 'nivel'].includes(k.unidad);
const seCuenta = (k) => !sonPuntos(k) && !/por kilo|m³|MW|por hospital|por 10 mil|por 100 mil|toneladas/.test(k.unidad);
const minimoDe = (k) => (k.corte?.minimo || (seCuenta(k) ? 5 : 0));
/** {fechas, valores}: la del indicador o, si la página no la trae, la de historia.json. */
function historiaDe(k, cfg, extra) {
  const son = cfg.de ? extra[k.id] : cerrados(k);
  return { fechas: son.map((p) => p[0]), valores: son.map((p) => p[1]) };
}
const serieDe = (k, cfg, extra) => ({ ...historiaDe(k, cfg, extra), cada: k.cada, modo: k.modo, sube: k.peor === 'sube', puntos: sonPuntos(k), minimo: minimoDe(k), ...(cfg.piso && { piso: cfg.piso }) });
/** Las semanas de lluvia no son seguidas de abril a noviembre: un hueco no es un cambio de una semana. */
export function conHuecos(s, dias) {
  const fechas = [], valores = [], dia = 864e5;
  s.fechas.forEach((f, i) => {
    for (let t = i ? Date.parse(s.fechas[i - 1]) + dias * dia : 0; i && t < Date.parse(f); t += dias * dia) { fechas.push(new Date(t).toISOString().slice(0, 10)); valores.push(null); }
    fechas.push(f); valores.push(s.valores[i]);
  });
  return { ...s, fechas, valores };
}

// --- El nivel
const POR_100_MIL = 1e5;
/** La historia en lo que mira el corte: el número, la tasa de 2 semanas o el cambio en un año. */
function loQueMira(s, mira, poblacion) {
  if (mira === 'anual') return cambios({ ...s, puntos: false, sube: true }, 'ano').map((v) => [null, v]);
  if (mira !== 'tasa') return s.valores.map((v, i) => [s.fechas[i], v]);
  return s.valores.slice(1).map((v, i) => { const x = resume([s.valores[i], v], 'suma'); return [s.fechas[i + 1], x === null ? null : (x / poblacion) * POR_100_MIL]; });
}
/** El total de cada año hasta la misma fecha del que corre, sin contar a este. */
export function hastaLaFecha(puntos) {
  const anos = {}, anoDe = (d) => new Date(Date.parse(d) + 3 * 864e5).getUTCFullYear();
  for (const [d, v] of puntos) (anos[anoDe(d)] ??= []).push(v || 0);
  const este = Math.max(...Object.keys(anos).map(Number)), van = anos[este].length;
  return Object.entries(anos).filter(([a, l]) => Number(a) !== este && l.length >= 52).map(([a, l]) => [`${a}-12-01`, l.slice(0, van).reduce((x, y) => x + y, 0)]);
}
const PARA = { valor: '', tasa: ', por 100 000 en 2 semanas', anual: ', en % frente al año anterior' };
function resumen(pares, sube, mas) {
  const con = pares.filter((p) => p[1] !== null), v = con.map((p) => p[1]);
  if (!con.length) return { n: 0, ...mas };
  const [p75, p95] = [MEDIO, ALTO].map((p) => percentil(v, sube ? p : 1 - p)), max = sube ? Math.max(...v) : Math.min(...v);
  return { n: v.length, valores: v, desde: con[0][0], hasta: con.at(-1)[0], p75, p95, max, maxEn: con.find((p) => p[1] === max)[0], ...mas };
}
function paraElNivel(k, cfg, s, porId) {
  if (cfg.aLaFecha) return resumen(hastaLaFecha(porId[cfg.aLaFecha].puntos), true, { cada: 'ano' });
  const mira = cfg.mira || 'valor', h = resumen(loQueMira(s, mira, k.poblacion?.PE), s.sube, { cada: k.cada, nota: PARA[mira] });
  return h.n && mira === 'anual' ? { ...h, desde: s.fechas[0], hasta: s.fechas.at(-1), maxEn: null } : h;
}
const JUNTOS = 1.15; // con dos cifras, dos cortes así de cercanos se confundirían: van con tres
function dosCifras(p75, p95, entero) {
  const cerca = Math.max(p75, p95) / Math.min(p75, p95) < JUNTOS;
  return [p75, p95].map((x) => redondo(x, cerca ? 3 : 2)).map((x) => (entero ? Math.round(x) : x));
}
function nivelDe(k, cfg, h, hechos) {
  if (cfg.nivel) return cfg.nivel;
  if (cfg.nivelComo) return hechos[cfg.nivelComo[0]].cambio[cfg.nivelComo[1]];
  if (h.n < 5) throw new Error(`${k.id}: sin historia y sin propuesta`);
  return dosCifras(h.p75, h.p95, seCuenta(k));
}

// --- El cambio
/** El plazo que falta usa el más cercano: primero uno más largo, después uno más corto. */
export function completa(cambio) {
  const hay = (p) => cambio[p], busca = (i) => [...PLAZOS.slice(i), ...PLAZOS.slice(0, i).reverse()].find(hay);
  return Object.fromEntries(PLAZOS.map((p, i) => [p, cambio[busca(i)]]));
}
const PLAZOS_DE = { dia: PLAZOS, semana: PLAZOS.slice(1), mes: PLAZOS.slice(2) };
function cambioDeHistoria(k, s) {
  const cuentas = Object.fromEntries(PLAZOS_DE[k.cada].map((p) => [p, deHistoria(s, p)]).filter(([, c]) => c)), propios = Object.keys(cuentas);
  if (!propios.length) throw new Error(`${k.id}: sin cambios que contar y sin propuesta`);
  return { cambio: completa(Object.fromEntries(propios.map((p) => [p, cuentas[p].corte]))), texto: di.deLaHistoria(cuentas, { ...s, peor: k.peor }, PLAZOS_DE[k.cada].filter((p) => !cuentas[p])) };
}
const todos = (corte) => Object.fromEntries(PLAZOS.map((p) => [p, corte]));
const FORMAS = {
  regla: (c, k, s, hechos) => ({ ...(c.regla ? { cambio: hechos[c.regla].cambio } : { cambio: null }), texto: `Es una regla, no una medida: no sube ni baja sola, así que su cambio no se marca.${c.regla ? ` El dato al que se aplica usa los de «${hechos[c.regla].nombre}»: ${di.enPlazos(hechos[c.regla].cambio, hechos[c.regla].puntos)}.` : ' Si el equipo la cambia, revise antes cuántos lugares pasarían de color.'}` }),
  como: (c, k, s, hechos) => ({ cambio: hechos[c.como].cambio, minimo: 0, texto: di.delOtro(hechos[c.como].nombre, di.enPlazos(hechos[c.como].cambio, hechos[c.como].puntos)) }),
  azar: (c) => { const p = porAzar(c.azar); return { cambio: todos(p.corte), texto: di.delAzar(p) }; },
  fijo: (c) => ({ cambio: todos(c.fijo), texto: c.texto }),
};
function cambioDe(k, cfg, s, hechos) {
  const c = cfg.cambio || {}, forma = Object.keys(FORMAS).find((f) => f in c);
  return forma ? { puntos: c.puntos ?? (forma === 'como' ? hechos[c.como].puntos : false), ...FORMAS[forma](c, k, s, hechos) } : { puntos: s.puntos, ...cambioDeHistoria(k, s) };
}

// --- Uno y todos
const CADA = { dia: 'en un día', semana: 'en una semana', mes: 'en un mes' };
function periodoDe(k, cfg) {
  if (cfg.cambio && 'regla' in cfg.cambio) return 'para cada lugar';
  if (cfg.mira === 'tasa') return 'por 100 000 habitantes, en 2 semanas';
  if (cfg.mira === 'anual') return '% frente a las mismas fechas del año pasado';
  if (cfg.periodo) return cfg.periodo;
  return cfg.aLaFecha || /total del año|lo que va del año/i.test(cfg.texto) ? 'en lo que va del año' : CADA[k.cada] || 'ahora';
}
const minimoPara = (puntos, cfg, s) => (puntos ? 0 : cfg.minimo ?? s.minimo);
function uno(k, cfg, { extra, porId, hechos }) {
  const s = cfg.de === 'dano' ? conHuecos(serieDe(k, cfg, extra), 7) : serieDe(k, cfg, extra), h = paraElNivel(k, cfg, s, porId), nivel = nivelDe(k, cfg, h, hechos);
  if (h.n) [h.pasaMedio, h.pasaAlto] = nivel.map((corte) => alcanzan(h.valores, corte, s.sube));
  const { cambio, puntos, texto, minimo = minimoPara(puntos, cfg, s) } = cambioDe(k, cfg, s, hechos);
  const u = { nombre: k.nombre, mira: cfg.mira || 'valor', unidad: k.unidad, periodo: periodoDe(k, cfg), peor: k.peor, base: cfg.base, nivel, cambio, puntos, minimo };
  return { ...u, pieNivel: di.delNivel(u, cfg.nivelComo ? null : h, cfg), pieCambio: `${texto}${cambio && nombraMinimo(cfg, s, minimo) ? di.elMinimo(minimo, k.unidad) : ''}` };
}
/** Lejos de su mínimo, nombrarlo solo distrae. */
const MUCHO = 20;
const nombraMinimo = (cfg, s, minimo) => !('regla' in (cfg.cambio || {})) && percentil([0, ...s.valores.filter((v) => v !== null)], 0.5) <= MUCHO * minimo;
/** Primero los que tienen historia propia; después, los que copian de otro. */
const espera = (cfg) => Number(Boolean(cfg.cambio?.como || cfg.cambio?.regla || cfg.nivelComo));
export function umbralesDe(kpis, extra) {
  const porId = Object.fromEntries(kpis.map((k) => [k.id, k])), hechos = {}, falta = kpis.filter((k) => !PROPUESTAS[k.id]);
  if (falta.length) throw new Error(`Indicadores sin umbral propuesto: ${falta.map((k) => k.id).join(', ')}`);
  const van = [...kpis.map((k) => [k, PROPUESTAS[k.id]]), ...Object.entries(SOLO_TABLERO).map(([id, c]) => [{ id, puntos: [], cada: 'dia', modo: 'ultimo', ...c }, c])];
  for (const [k, cfg] of [...van].sort((a, b) => espera(a[1]) - espera(b[1]))) hechos[k.id] = uno(k, cfg, { extra, porId, hechos });
  return Object.fromEntries(van.map(([k]) => [k.id, hechos[k.id]]));
}

// --- Lo que se escribe
/** La página solo muestra los plazos que ese dato puede tener: uno mensual no cambia de un día a otro. */
const enSusPlazos = (u, cada) => ({ ...u, cambio: u.cambio && Object.fromEntries(PLAZOS_DE[cada].map((p) => [p, u.cambio[p]])) });
const EN_PAGINA = (todosEllos, kpis) => Object.fromEntries(kpis.map((k) => [k.id, enSusPlazos(todosEllos[k.id], k.cada)]));
const enLinea = (o) => Object.entries(o).map(([k, v]) => `  '${k}': ${JSON.stringify(v)},`).join('\n');
const AVISO = '// Lo escribe docs/tablero/umbrales/genera.mjs: no se cambia a mano. Qué se propone y por qué está en docs/tablero/umbrales/propuestas.mjs.\n';
/** Los que el Tablero conoce, con el nombre que usa él. */
export function delTablero(hechos, ids) {
  return ids.map((id) => [id, hechos[EN_TABLERO[id] || id]]).filter(([, u]) => u);
}
export function archivos(hechos, ids, kpis) {
  const van = delTablero(hechos, ids), corto = ([id, u]) => [id, { mira: u.mira, periodo: u.periodo, unidad: u.unidad, peor: u.peor, base: u.base, nivel: u.nivel, cambio: PLAZOS.map((p) => u.cambio?.[p] || null), puntos: u.puntos, minimo: u.minimo }];
  return {
    'umbrales.json': `${JSON.stringify(EN_PAGINA(hechos, kpis), null, 1)}\n`,
    [`${DIR}umbrales-datos.js`]: `${AVISO}/** cambio: [medio, alto] para un día, una semana, un mes y un año. */\nexport const UMBRALES = {\n${enLinea(Object.fromEntries(van.map(corto)))}\n};\n`,
    [`${DIR}umbrales-sustento.js`]: `${AVISO}/** [el del nivel, el del cambio]. Se pide al abrir un indicador, no con la página. */\nexport const SUSTENTO = {\n${enLinea(Object.fromEntries(van.map(([id, u]) => [id, [u.pieNivel, u.pieCambio]])))}\n};\n`,
  };
}
export async function todo() {
  const { MEDIDAS } = await import(`${DIR}medidas.js`);
  const kpis = JSON.parse(lee('datos.json'));
  return archivos(umbralesDe(kpis, JSON.parse(lee('historia.json'))), MEDIDAS.filter((m) => !m.sinLector).map((m) => m.id), kpis);
}
async function principal(revisa) {
  const viejos = [];
  for (const [ruta, texto] of Object.entries(await todo())) {
    if (!revisa) writeFileSync(new URL(ruta, import.meta.url), texto);
    else if (lee(ruta) !== texto) viejos.push(ruta);
  }
  if (viejos.length) { console.error(`Ya no son los de la cuenta: ${viejos.join(', ')}. Corra «node docs/tablero/umbrales/genera.mjs».`); process.exitCode = 1; }
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) await principal(process.argv.includes('--revisa'));
export { BASTAN };
