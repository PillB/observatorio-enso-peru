// Resume, semana por semana, los números de la página «Alimentos» del Tablero, y copia lo que hoy dice en cada periodo. No hace cuentas nuevas: usa el código de esa página.
// Uso: node historia-alimentos.mjs salida-de-tools.alimentos_historia.json  (escribe alimentos-historia.json)
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { listos } from '../../../../public/assets/js/tablero/publico/alimentos-indicadores.js';
import { revisa } from '../../../../public/assets/js/tablero/publico/alimentos-documento.js';
import { enConjunto, nivelConjunto } from '../../../../public/assets/js/tablero/publico/alimentos-modelo.js';
import { enPeriodo } from '../../../../public/assets/js/tablero/publico/alimentos-periodos.js';
import { comoEnLaPagina } from './visor.mjs';

const r2 = (x) => Math.round(x * 100) / 100, enPct = (ahora, antes) => r2(100 * (ahora / antes - 1));
export const ALZA = 10; // la página dice «suben 10 % o más» y «llegan 10 % menos o peor»
export function mitad(l) {
  const s = [...l].sort((a, b) => a - b), k = s.length >> 1;
  return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2;
}
/** La semana del SIEA termina el sábado; la página de umbrales nombra cada semana por su domingo, el primer día. */
export const domingo = (sabado) => new Date(Date.parse(`${sabado}T00:00:00Z`) - 6 * 864e5).toISOString().slice(0, 10);
/** Los números de un cuadro de «cuatro semanas». `entra`: toneladas de los siete días y de los mismos siete de cuatro semanas antes. */
export function cuenta(doc, entra) {
  const deps = enConjunto(doc), x = deps.map((d) => d[1]), lima = doc.alimentos.filter((a) => a.lima), mayores = doc.alimentos.filter((a) => a.mayor).map((a) => a.mayor.cambio);
  if (!x.length || !lima.length || !mayores.length || !entra[1]) throw new Error('Una semana no trae departamentos, ingreso a Lima o precios al por mayor: no se escribió nada');
  return {
    'alimentos-dep-criticos': x.filter((d) => nivelConjunto(d) === 2).length, 'alimentos-costo-basico': r2(mitad(x.map((d) => d.costo))), 'alimentos-costo-alza': r2(mitad(x.map((d) => d.cambio))),
    'alimentos-suben-10': doc.alimentos.filter((a) => a.mes >= ALZA).length, 'alimentos-lima-menos': lima.filter((a) => a.lima.mes <= -ALZA).length,
    'alimentos-lima-cambio': enPct(...entra), 'alimentos-mayor-alza': Math.max(...mayores), deps: deps.map(([c, d]) => [c, r2(d.costo), r2(d.cambio)]),
  };
}
/** {puntos: {id: [[domingo, v]]}, lugares: {id: {dep: [[domingo, v]]}}} */
export function porSemana(base, semanas) {
  const puntos = {}, lugares = { 'alimentos-costo-basico': {}, 'alimentos-costo-alza': {} };
  for (const [sabado, p] of Object.entries(semanas).sort()) {
    const { deps, ...v } = cuenta(enPeriodo(base, p, 'semanas4'), p.entra), d = domingo(sabado);
    for (const [id, x] of Object.entries(v)) (puntos[id] ??= []).push([d, x]);
    for (const [c, costo, alza] of deps) { (lugares['alimentos-costo-basico'][c] ??= []).push([d, costo]); (lugares['alimentos-costo-alza'][c] ??= []).push([d, alza]); }
  }
  return { puntos, lugares };
}

// --- Lo que dice hoy la página de alimentos, en cada periodo
const SU_NUMERO = { 'alimentos-dep-criticos': 'n-criticos', 'alimentos-costo-basico': 'n-costo', 'alimentos-suben-10': 'n-suben', 'alimentos-lima-menos': 'n-llegan-menos', 'alimentos-lima-cambio': 'n-ingreso', 'alimentos-mayor-alza': 'n-mayor' };
const PERIODOS = ['temporada', 'mes', 'semana', 'hoy'];
const linea = (x, nombre) => x.lineas.find((l) => l[0] === nombre)?.[1], alDia = (x) => linea(x, 'Fuente').match(/al (\d+ [a-z]{3})/)[1];
function dicho(x, p) {
  const hasta = alDia(x), dice = linea(x, 'Cuáles'), cuales = dice === 'Ninguno.' ? '' : dice, cambio = linea(x, 'Cambio');
  return { v: comoEnLaPagina(x.grande), q: comoEnLaPagina(x.que), f: p === 'temporada' ? `Del 1 nov al ${hasta}` : `Al ${hasta}`, c: null, ...(cambio && { s: cambio.replace(/\.$/, '') }), ...(cuales && { e: `Cuáles: ${cuales.replace(/\.$/, '')}` }) };
}
/** Lo que no tiene número en un periodo no sale: la página lo dice por su cuenta. */
export function loQueDice(enCadaPeriodo) {
  const de = (id, n) => Object.fromEntries(PERIODOS.map((p) => [p, enCadaPeriodo[p].find((x) => x.id === n)]).filter(([, x]) => x && x.grande !== 's/d').map(([p, x]) => [p, dicho(x, p)]));
  return Object.fromEntries(Object.entries(SU_NUMERO).map(([id, n]) => [id, de(id, n)]));
}
/** El alza del costo no es una tarjeta aparte: es el renglón «Cambio» de la del costo. */
export function conAlza(visor) {
  const alza = Object.entries(visor['alimentos-costo-basico']).map(([p, { s, f }]) => { const [, v, resto] = s.match(/^(\S+\u00a0%) (.*)$/s); return [p, { v, q: `de cambio en lo que cuesta comer lo básico, ${resto}`, f, c: null }]; });
  return { ...visor, 'alimentos-costo-alza': Object.fromEntries(alza) };
}

const aqui = (n) => new URL(n, import.meta.url), lee = (r) => JSON.parse(readFileSync(r, 'utf8'));
function principal(ruta) {
  const ALIM = '../../../../public/assets/tablero/alimentos/', cruda = lee(aqui(`${ALIM}precios.json`)), base = revisa(cruda) ?? cruda, periodos = lee(aqui(`${ALIM}periodos.json`));
  const visor = conAlza(loQueDice(Object.fromEntries(PERIODOS.map((p) => [p, listos(enPeriodo(base, periodos, p), null, Date.parse(`${periodos.datosHasta}T23:00:00Z`))]))));
  const { puntos, lugares } = porSemana(base, lee(ruta));
  // La foto del Banco Central y del riesgo de cultivos: esos dos archivos se ponen al día solos, y la página debe poder rehacerse igual.
  const { series, promedio2025 } = lee(aqui('../../../../python/enso/tablero/datos/bcrp_alimentos.json')), g = lee(aqui(`${ALIM}generales.json`));
  const generales = { indicadores: g.indicadores.filter((i) => i.id.startsWith('riesgo-')).map(({ id, valor, hasta }) => ({ id, valor, hasta })), riesgo: g.riesgo };
  const datos = { leido: periodos.datosHasta, que: 'Lo escribe historia-alimentos.mjs. Cuentas de la página Alimentos con los precios y el ingreso del SIEA (MIDAGRI).', visor, puntos, lugares, banco: { promedio2025, series }, generales };
  writeFileSync(aqui('alimentos-historia.json'), `${JSON.stringify(datos, null, 0).replace(/("(?:alimentos-[a-z0-9-]+|puntos|lugares|visor|banco|generales)":)/g, '\n$1')}\n`);
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) principal(process.argv[2]);
