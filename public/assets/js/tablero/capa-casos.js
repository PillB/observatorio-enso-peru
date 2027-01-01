// El mapa de una enfermedad por cuántos casos hay: qué departamento tiene más se ve sin leer la lista. Por habitante, la otra forma de mirarlo, queda a un toque.
// Funciones puras. Cuenta el mismo periodo que la tarjeta: desde noviembre, cuatro semanas o la última completa. Con «Hoy» también la última completa: la que todavía
// puede subir pondría primero a quien notifica más rápido.
import { fmtNumber } from '../lib/format.js';
import { indicadorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { tramoEn } from './periodo.js';
import { DIA, fechaCorta, ms, rangoDeDias } from './tiempo.js';
import { departamentosDe, variacionPais } from './variacion.js';

const MEDIDA = { dengue: ['dengue-se', 'casos'], leptospirosis: ['leptospirosis-se', 'casos'], diarreas: ['diarreas-se', 'episodios'] };
export const seCuentaPorCasos = (id) => id in MEDIDA;
/** Desde qué parte del que tiene más empieza cada tono. El último es solo del primero (o de los que empatan con él): con cortes fijos compartía tono con otros tres. */
const PARTES = [0.1, 0.25, 0.5, 1];
const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const cambio = (v) => (v === null ? '' : `; ${signo(Math.round(v))}${fmtNumber(Math.abs(Math.round(v)))} % vs. sem. antes`);

const parteDe = (n, total) => (n > 0 && n / total < 0.005 ? 'menos de 1 %' : `${fmtNumber(100 * n / total, 0)} %`);
const SIN_NUMERO = { tramo: 0, valor: 0, pocos: true, aMedias: true, dice: 'sin número: menos de 5, oculto o no llegó' }; // la serie no dice cuál, y se pinta con la trama
/** ``casos``: el número que va en el mapa y en la lista. ``enLaLista``: lo que sigue a ese número. ``lider``: tiene más que todos. */
function lugar({ ahora, semana }, { cortes, total, que }) {
  if (ahora === null) return SIN_NUMERO;
  const tramo = cortes.filter((c) => ahora >= c).length, enLaLista = `${parteDe(ahora, total)} del país${cambio(semana)}`;
  return { tramo, valor: ahora, casos: ahora, lider: tramo === PARTES.length, dice: `${fmtNumber(ahora)} ${que}, ${enLaLista}`, enLaLista };
}
const LARGOS = ['temporada', 'mes']; // los demás son la última semana completa
/** Los casos de una semana: {son, total, cuando, semanas}, o ``null`` si no se sabe cuál es. */
function deLaSemana(m, filas) {
  const pais = variacionPais(m, filas);
  return pais && { son: departamentosDe(m, filas), total: pais.ahora, cuando: ` en la semana al ${fechaCorta(pais.hasta)}`, semanas: 1 };
}
/** Lo mismo con lo que suma cada departamento en el periodo. Uno al que le falta una de sus semanas queda sin número: su suma saldría más baja de lo que fue. */
function delPeriodo(m, filas, periodo) {
  const t = LARGOS.includes(periodo) ? tramoEn(m, indicadorDe(m, 'PE', filas), filas, periodo) : { falta: true };
  if (t.falta) return deLaSemana(m, filas);
  const suma = (codigo) => { const i = indicadorDe(m, codigo, filas), suyo = i ? tramoEn(m, i, filas, periodo) : { falta: true }; return suyo.falta ? null : suyo.valor; };
  const son = departamentosDe(m, filas).map((d) => ({ ...d, ahora: suma(d.codigo) })).sort((a, b) => (b.ahora ?? -1) - (a.ahora ?? -1) || a.nombre.localeCompare(b.nombre, 'es'));
  return { son, total: t.valor, cuando: `, ${rangoDeDias(t)}${t.sube ? '; parcial' : ''}`, semanas: Math.round((ms(`${t.hasta}T00:00:00Z`) - ms(`${t.desde}T00:00:00Z`)) / DIA / 7) };
}
/** La misma capa contada por casos, o la que vino si no se sabe quién tiene más: cuando lo que falta para llegar al total del país
 * alcanza al mayor de los que llegaron, el primero puede ser uno que no llegó. */
export function porCasos(capa, filas, periodo = 'semana') {
  if (capa.falta || !seCuentaPorCasos(capa.id)) return capa;
  const [id, que] = MEDIDA[capa.id], van = delPeriodo(medidaDe(id), filas, periodo), son = van?.son || [], mayor = Math.max(0, ...son.map((d) => d.ahora ?? 0));
  if (!mayor || van.total - son.reduce((s, d) => s + (d.ahora ?? 0), 0) >= mayor) return capa;
  const cortes = PARTES.map((p) => Math.ceil(p * mayor)), lideres = son.filter((d) => d.ahora === mayor).map((d) => d.nombre);
  return {
    ...capa, porCasos: true, niveles: cortes, unidad: `${que[0].toUpperCase()}${que.slice(1)}${van.cuando}`, primero: `${fmtNumber(mayor)}: ${lideres.join(' y ')}, donde hay más`,
    deptos: new Map(son.map((d) => [d.codigo, lugar(d, { cortes, que, total: van.total })])),
  };
}
/** Una tasa de varias semanas: los cortes son de una, y se multiplican. Así el color dice lo mismo que diría el promedio de esas semanas. */
function enSuTasa(capa, { cuando, semanas }) {
  const niveles = capa.niveles.map((c) => c * semanas);
  const una = ({ codigo, ahora }) => { const x = capa.enTasa(codigo, ahora, cuando); return { ...x, tramo: niveles.filter((c) => x.valor >= c).length, dice: x.dice.replace(' en la semana', '') }; };
  return { niveles, una };
}
/** Por habitante, con los mismos casos que por casos: con la semana que aún puede subir, Lima pasaba de 6009 a 7218 al tocar el botón. */
export function porHabitante(capa, filas, periodo = 'semana') {
  if (!porCasos(capa, filas, periodo).porCasos) return capa;
  const [id, que] = MEDIDA[capa.id], van = delPeriodo(medidaDe(id), filas, periodo), { niveles, una } = enSuTasa(capa, van);
  return { ...capa, niveles, unidad: `${que[0].toUpperCase()}${que.slice(1)} por 100 000 habitantes${van.cuando}`, deptos: new Map(van.son.map((d) => [d.codigo, d.ahora === null ? SIN_NUMERO : una(d)])) };
}
/** Las capas para las ventanas y la tabla por tema, que se leen al lado del mapa: las enfermedades, con el mismo periodo que él. */
export const enSuPeriodo = (capas, filas, periodo) => ({ ...capas, ...Object.fromEntries(Object.keys(MEDIDA).map((id) => [id, porHabitante(capas[id], filas, periodo)])) });
