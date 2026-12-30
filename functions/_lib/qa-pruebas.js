// Volver a probar (docs/qa-reportes.md, «Estados»). Una prueba dice qué pasó y qué horas tenía en pantalla quien probó. Solo vale para
// cerrar si esa hora es la del arreglo o una posterior. Se guarda aunque no valga, y aunque alguien haya cerrado el reporte mientras tanto.
//
// Cada paso a «por probar» es una vuelta, con el número de la revisión que lo hizo: las pruebas de una vuelta anterior ya no valen.

import { lugarParaProbar, elReporte, esSupervisor, hecho } from './qa-base.js';
import { aReporte, noExiste } from './qa-lista.js';
import { fail, json } from './sesion.js';
import { horaValida } from './tablero-base.js';
import { IDS_RESULTADOS } from '../../public/admin/reportes-estados.js';

const texto = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
const visto = (h) => (horaValida(h) && Date.parse(h) <= Date.now() + 3600e3 ? h : null);

/** La vuelta de ahora. En un reporte que cerraron mientras probaba, la última: la prueba queda en su historia. */
async function vuelta(db, f) {
  if (f.arreglo) return JSON.parse(f.arreglo);
  if (f.estado !== 'cerrado') return null;
  const x = await db.prepare("SELECT detalle FROM reporte_hechos WHERE reporte = ? AND que = 'estado' AND json_extract(detalle, '$.arreglo') IS NOT NULL ORDER BY h DESC LIMIT 1").bind(f.n).first();
  return x ? JSON.parse(x.detalle).arreglo : null;
}

const SIN_HORA = { dato: 'Escriba la hora que dice el dato en la pantalla.', sitio: 'Abra la pantalla con el botón antes de responder: así se sabe qué publicación vio.' };
/** Qué pasó al probar y qué horas se veían; `hora`, la que cuenta para este arreglo. O { falta }, lo que hay que decirle. */
function queVio(arreglo, { resultado, publicada, dato }) {
  if (!IDS_RESULTADOS.includes(resultado)) return { falta: 'Elija qué pasó al probar.' };
  const v = { resultado, publicada: visto(publicada), dato: visto(dato) }, hora = arreglo.tipo === 'dato' ? v.dato : v.publicada;
  return hora ? { ...v, hora } : { falta: SIN_HORA[arreglo.tipo] };
}

/** POST reportes/<n>/prueba {vuelta, resultado, publicada, dato, nota}. Sin revisión: no cambia el reporte, se suma a su historia. `vuelta`, la que
 * se veía: si alguien volvió a arreglarlo mientras tanto, lo visto no es de este arreglo. */
export async function probar({ db, body, session }, n) {
  const f = await elReporte(db, session, n);
  if (!f) return noExiste();
  const arreglo = await vuelta(db, f);
  if (!arreglo) return fail(409, 'Este reporte ya no espera una prueba. Vuelva a abrirlo para ver cómo quedó.');
  if (body.vuelta !== arreglo.vuelta) return json({ error: 'El arreglo cambió mientras probaba y no se guardó nada. Mire desde cuándo se ve el nuevo y pruebe otra vez.', reporte: aReporte(f, session) }, 409);
  const v = queVio(arreglo, body);
  if (v.falta) return fail(400, v.falta);
  const no = await lugarParaProbar(db, session.username);
  if (no) return fail(429, no);
  const vale = Date.parse(v.hora) >= Date.parse(arreglo.hora);
  await hecho(db, { reporte: n, quien: session.username, que: 'prueba', detalle: { vuelta: arreglo.vuelta, resultado: v.resultado, vale: vale ? 1 : 0, publicada: v.publicada, dato: v.dato, nota: texto(body.nota, 1000) } }).run();
  return json({ ...aReporte(await elReporte(db, session, n) ?? f, session), vale }, 201);
}

/** Las pruebas de esta vuelta que valen y dicen algo, de la más nueva a la más vieja. */
const VALEN = `FROM reporte_hechos p WHERE p.reporte = ? AND p.que = 'prueba' AND json_extract(p.detalle, '$.vuelta') = ?
  AND json_extract(p.detalle, '$.vale') = 1 AND json_extract(p.detalle, '$.resultado') <> 'no_pude' ORDER BY p.h DESC`;

/** Quiénes dijeron «ya está arreglado» después del último «todavía pasa». */
function quienesDicenQueSi(pruebas) {
  const hasta = pruebas.findIndex((p) => p.resultado !== 'arreglado');
  return new Set((hasta < 0 ? pruebas : pruebas.slice(0, hasta)).map((p) => p.quien));
}

const SOLO = 'Si no hay nadie más, quien administra puede cerrarlo marcando esa casilla y escribiendo por qué.';
/** Por qué esta persona no puede cerrarlo como arreglado, o null. */
function noEsQuien(f, yo, dicen) {
  if (f.cuenta === yo) return `Usted envió este reporte: tiene que cerrarlo otra persona. ${SOLO}`;
  if (dicen.size === 1 && dicen.has(yo)) return `La única prueba es suya: hace falta otra, o que lo cierre otra persona. ${SOLO}`;
  return null;
}

/** Quien administra puede cerrarlo igual, si marca que no hay nadie más y dice por qué. → qué le falta, o null. */
function sinOtraPersona(body, session, porque, no) {
  if (body.solo !== true || !session.roles.includes('admin')) return no;
  return porque ? null : 'Escriba por qué lo cierra sin otra persona.';
}

/**
 * Cerrar como arreglado: { res } si no se puede, o { detalle, si }. `si` vuelve a mirar la última prueba en el momento de guardar: un
 * «todavía pasa» que llega justo antes lo impide.
 */
export async function comoArreglado({ db, body, session }, f, porque) {
  if (f.estado !== 'por_probar') return { res: fail(400, 'Para cerrar como arreglado alguien tiene que volver a probar. Páselo a «Por probar».') };
  const args = [f.n, JSON.parse(f.arreglo).vuelta];
  const { results } = await db.prepare(`SELECT p.quien, json_extract(p.detalle, '$.resultado') AS resultado ${VALEN}`).bind(...args).all();
  const dicen = quienesDicenQueSi(results);
  if (!dicen.size) return { res: fail(400, results.length ? 'La última prueba dice que todavía pasa.' : 'Todavía nadie lo volvió a probar con el arreglo a la vista.') };
  const solo = noEsQuien(f, session.username, dicen), no = solo && sinOtraPersona(body, session, porque, solo);
  if (no) return { res: fail(400, no) };
  return { cambios: {}, detalle: solo ? { solo: true } : {}, si: { sql: ` AND (SELECT json_extract(p.detalle, '$.resultado') ${VALEN} LIMIT 1) = 'arreglado'`, args } };
}

/** Lo que se cuenta de una prueba. A quien prueba, sin decir de quién es y sin la nota de otra persona, que puede traer nombres. */
export function laPrueba(x, s) {
  if (esSupervisor(s)) return x;
  const { resultado, vale, nota } = x.detalle, mia = x.quien === s.username;
  return { en: x.en, que: x.que, detalle: { resultado, vale, mia, ...(mia ? { nota } : {}) } };
}
