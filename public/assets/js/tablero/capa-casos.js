// El mapa de una enfermedad por cuántos casos hay: qué departamento tiene más se ve sin leer la lista. Por habitante, la otra forma de mirarlo, queda a un toque.
// Funciones puras. Cuenta la última semana completa, la misma de la tarjeta: la que todavía puede subir pondría primero a quien notifica más rápido.
import { fmtNumber } from '../lib/format.js';
import { indicadorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { fechaCorta } from './tiempo.js';
import { departamentosDe, variacionPais } from './variacion.js';

const MEDIDA = { dengue: ['dengue-se', 'casos'], leptospirosis: ['leptospirosis-se', 'casos'], diarreas: ['diarreas-se', 'episodios'] };
export const seCuentaPorCasos = (id) => id in MEDIDA;
/** Desde qué parte del que tiene más empieza cada tono. El último es solo del primero (o de los que empatan con él): con cortes fijos compartía tono con otros tres. */
const PARTES = [0.1, 0.25, 0.5, 1];
const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const cambio = (v) => (v === null ? '' : `; ${signo(Math.round(v))}${fmtNumber(Math.abs(Math.round(v)))} % en 1 sem`);

/** ``casos``: el número que va en el mapa y en la lista. ``lider``: tiene más que todos. */
function lugar({ ahora, semana }, { cortes, total, que }) {
  if (ahora === null) return { tramo: 0, valor: 0, pocos: true, dice: `menos de 5 ${que}` };
  const tramo = cortes.filter((c) => ahora >= c).length;
  return { tramo, valor: ahora, casos: ahora, lider: tramo === PARTES.length, dice: `${total ? `${fmtNumber(100 * ahora / total, 0)} % del país` : que}${cambio(semana)}` };
}
/** La misma capa contada por casos, o la que vino si la fuente no trae la historia de los departamentos. */
export function porCasos(capa, filas) {
  if (capa.falta || !seCuentaPorCasos(capa.id)) return capa;
  const [id, que] = MEDIDA[capa.id], m = medidaDe(id), son = departamentosDe(m, filas), mayor = Math.max(0, ...son.map((d) => d.ahora ?? 0)), pais = variacionPais(m, filas);
  if (!mayor || !pais || !indicadorDe(m, 'PE', filas)) return capa;
  const cortes = PARTES.map((p) => Math.ceil(p * mayor)), lideres = son.filter((d) => d.ahora === mayor).map((d) => d.nombre);
  return {
    ...capa, porCasos: true, niveles: cortes, unidad: `${que[0].toUpperCase()}${que.slice(1)} en la semana al ${fechaCorta(pais.hasta)}`, primero: `${fmtNumber(mayor)}: ${lideres.join(' y ')}, donde hay más`,
    deptos: new Map(son.map((d) => [d.codigo, lugar(d, { cortes, que, total: pais.ahora })])),
  };
}
