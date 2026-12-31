// El titular de «Cómo amaneció» cuando ya pasó algo grande: qué, cuánto, dónde, quién lo dice y a qué hora. Un aviso dice lo que puede
// pasar; con la Panamericana cerrada, abrir con el aviso esconde la gravedad. Solo cuenta lo que una institución informó y sigue vigente.
// Los fallecidos por lluvias y por huaicos no abren la página, por pedido del 30 de diciembre de 2026: se ven al abrir su tema.
import { fmtNumber } from '../lib/format.js';
import { turnoDe } from './tiempo.js';
import { lugaresDeVia, seguros, tramoDe } from './vias.js';

/** Desde cuánto un hecho abre la página. Es del Tablero y provisional. */
export const DESDE = { cierres: 3 };

const vivo = (i) => i.estado === 'vigente' && i.valor !== null;
const mayor = (lista) => lista.reduce((a, b) => (b.valor > (a?.valor ?? 0) ? b : a), null);

/** Los registros de cierre de un departamento, si llegó la lista entera; si no, ``null``. */
function cierresDe(lista, i) {
  const suyos = lista.filter((x) => x.familia === 'tramo' && x.estado === 'vigente' && x.ambito.codigo.startsWith(i.ambito.codigo));
  return suyos.length === i.valor ? suyos : null;
}
const PRINCIPAL = /^(Panamericana|Carretera|Interoce)/; // «PE-34A» no le dice nada a quien lee
/** Las vías principales cerradas de un departamento, cada una con sus lugares. */
function principales({ cierres, ...d }) {
  const viaDe = (i) => tramoDe(i)?.via || '', vias = [...new Set((cierres || []).map(viaDe))].filter((via) => PRINCIPAL.test(via));
  return vias.map((via) => { const suyos = cierres.filter((i) => viaDe(i) === via); return { ...d, via, cierres: suyos, valor: lugaresDeVia(suyos) }; });
}

/** Dónde hay más cierres. Primero, si llega al corte, una vía principal: une regiones, y cuatro rutas locales no pesan lo mismo (T345).
 * Cuenta lugares y no registros, que se superponen; sin la lista entera dice los registros. No dice «aislado»: el reporte no sabe si
 * queda otra ruta. */
function cerradas(lista) {
  const deptos = lista.filter((x) => x.familia === 'vias' && x.ambito.nivel === 'departamento' && vivo(x)).map((i) => {
    const cierres = cierresDe(lista, i);
    return { donde: i.ambito.nombre, hora: i.datosHasta, cierres, valor: cierres ? lugaresDeVia(cierres) : i.valor };
  });
  const d = [deptos.flatMap(principales), deptos].map(mayor).find((x) => x?.valor >= DESDE.cierres);
  return d ? { texto: diceCierre(d), fuente: `MTC, ${turnoDe(d.hora)}` } : null;
}
function diceCierre({ donde, valor, cierres, via }) {
  const k = `${cierres && !seguros(cierres) ? 'al menos ' : ''}${fmtNumber(valor)}`;
  if (via) return `${via} cerrada en ${k} lugares de ${donde}`;
  return cierres ? `Vías nacionales cerradas en ${k} lugares de ${donde}` : `${k} cierres de vía nacional registrados en ${donde}`;
}

/** ``{ texto, fuentes: [] }`` con lo más grave que ya pasó, o ``null`` si nada llega al corte: entonces abre el aviso, como siempre. */
export function hechosGraves(filas) {
  const hay = cerradas(filas.flatMap((f) => f.lista));
  return hay && { texto: hay.texto, fuentes: [hay.fuente] };
}
