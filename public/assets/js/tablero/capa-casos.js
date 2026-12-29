// El mapa de una enfermedad por cuántos casos hay: qué departamento tiene más se ve sin leer la lista. Por habitante, la otra forma de mirarlo, queda a un toque.
// Funciones puras. Cuenta la última semana completa, la misma de la tarjeta: la que todavía puede subir pondría primero a quien notifica más rápido.
import { fmtNumber } from '../lib/format.js';
import { medidaDe } from './medidas.js';
import { fechaCorta } from './tiempo.js';
import { departamentosDe, variacionPais } from './variacion.js';

const MEDIDA = { dengue: ['dengue-se', 'casos'], leptospirosis: ['leptospirosis-se', 'casos'], diarreas: ['diarreas-se', 'episodios'] };
export const seCuentaPorCasos = (id) => id in MEDIDA;
/** Desde qué parte del que tiene más empieza cada tono. El último es solo del primero (o de los que empatan con él): con cortes fijos compartía tono con otros tres. */
const PARTES = [0.1, 0.25, 0.5, 1];
const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const cambio = (v) => (v === null ? '' : `; ${signo(Math.round(v))}${fmtNumber(Math.abs(Math.round(v)))} % en 1 sem`);

const parteDe = (n, total) => (n > 0 && n / total < 0.005 ? 'menos de 1 %' : `${fmtNumber(100 * n / total, 0)} %`);
const SIN_NUMERO = { tramo: 0, valor: 0, pocos: true, aMedias: true, dice: 'sin número: menos de 5, oculto o no llegó' }; // la serie no dice cuál, y se pinta con la trama
/** ``casos``: el número que va en el mapa y en la lista. ``enLaLista``: lo que sigue a ese número. ``lider``: tiene más que todos. */
function lugar({ ahora, semana }, { cortes, total, que }) {
  if (ahora === null) return SIN_NUMERO;
  const tramo = cortes.filter((c) => ahora >= c).length, enLaLista = `${parteDe(ahora, total)} del país${cambio(semana)}`;
  return { tramo, valor: ahora, casos: ahora, lider: tramo === PARTES.length, dice: `${fmtNumber(ahora)} ${que}, ${enLaLista}`, enLaLista };
}
/** La misma capa contada por casos, o la que vino si no se sabe quién tiene más: cuando lo que falta para llegar al total del país
 * alcanza al mayor de los que llegaron, el primero puede ser uno que no llegó. */
export function porCasos(capa, filas) {
  if (capa.falta || !seCuentaPorCasos(capa.id)) return capa;
  const [id, que] = MEDIDA[capa.id], m = medidaDe(id), son = departamentosDe(m, filas), mayor = Math.max(0, ...son.map((d) => d.ahora ?? 0)), pais = variacionPais(m, filas);
  if (!mayor || !pais || pais.ahora - son.reduce((s, d) => s + (d.ahora ?? 0), 0) >= mayor) return capa;
  const cortes = PARTES.map((p) => Math.ceil(p * mayor)), lideres = son.filter((d) => d.ahora === mayor).map((d) => d.nombre);
  return {
    ...capa, porCasos: true, niveles: cortes, unidad: `${que[0].toUpperCase()}${que.slice(1)} en la semana al ${fechaCorta(pais.hasta)}`, primero: `${fmtNumber(mayor)}: ${lideres.join(' y ')}, donde hay más`,
    deptos: new Map(son.map((d) => [d.codigo, lugar(d, { cortes, que, total: pais.ahora })])),
  };
}
/** Por habitante, con la misma semana completa que por casos: con la que aún puede subir, Lima pasaba de 6009 a 7218 al tocar el botón. */
export function porHabitante(capa, filas) {
  if (!porCasos(capa, filas).porCasos) return capa;
  const [id, que] = MEDIDA[capa.id], m = medidaDe(id), al = ` al ${fechaCorta(variacionPais(m, filas).hasta)}`;
  return {
    ...capa, unidad: `${que[0].toUpperCase()}${que.slice(1)} por 100 000 habitantes en la semana${al}`,
    deptos: new Map(departamentosDe(m, filas).map((d) => [d.codigo, d.ahora === null ? SIN_NUMERO : capa.enTasa(d.codigo, d.ahora, al)])),
  };
}
/** Las capas para las ventanas y la tabla por tema, que se leen al lado del mapa: las enfermedades, con la misma semana que él. */
export const enSuSemana = (capas, filas) => ({ ...capas, ...Object.fromEntries(Object.keys(MEDIDA).map((id) => [id, porHabitante(capas[id], filas)])) });
