// Los hechos externos que anota el equipo, como los leen las pantallas: `tablero-hechos/1`.
//
// Van aparte del documento interno por dos razones. Son de verdad aunque lo interno sea de demostración, y los puede ver quien
// no ve lo interno. No llevan `autor` ni `nota`: son del área que escribe, y aquí también se decide quién los lee en la consola.
//
// La base descarta lo vencido y lo anulado antes de contestar: un hecho nunca se borra, y abrirlos todos en cada lectura
// acabaría pasando los 10 ms de CPU del plan gratuito.
import { aRegistro, hechosDeVerdad, horaZ } from './tablero-base.js';
import { EXTERNO_VENCIDO } from './tablero-documento.js';

/** Cuántos viajan. Los demás no se callan: `total` dice cuántos hay. Provisional. */
export const HECHOS_MAX = 300;

const VIVOS = `SELECT tipo, id, rev, corte, autor, cuerpo, count(*) OVER () AS total FROM vigentes
  WHERE demo = 0 AND tipo = 'registro_externo' AND (?3 OR coalesce(cuerpo ->> 'fuenteClase', '') <> 'campo') AND cuerpo ->> 'vigenteHasta' >= ?1 AND coalesce(cuerpo ->> 'situacion', '') <> 'anulado'
  ORDER BY corte DESC, id LIMIT ?2`;

/** Lo que sale, por su nombre: un campo nuevo no llega a las pantallas hasta que alguien lo ponga aquí. */
const PUBLICO = ['id', 'corte', 'dimension', 'ambito', 'hecho', 'detalle', 'inicio', 'situacion', 'valor', 'unidad', 'danos', 'rango', 'fuente', 'fuenteClase', 'confirmacion', 'enlace', 'referencia', 'vigenteHasta'];
const publico = (r) => Object.fromEntries(PUBLICO.map((k) => [k, r[k] ?? null]));

/** Lo que «vio el equipo» puede ser interno, y la nota y el autor lo son: solo para quien ve lo interno o para quien lo escribió. */
const esSuyo = (r, session) => session.interno === true || r.autor === session.username;
export const loVe = (r, session) => r.tipo !== 'registro_externo' || r.fuenteClase !== 'campo' || esSuyo(r, session);
export const sinReservado = (r, session) => (r.tipo !== 'registro_externo' || esSuyo(r, session) ? r : { ...r, autor: null, nota: '' });
export const loQueVe = (registros, session) => registros.filter((r) => loVe(r, session)).map((r) => sinReservado(r, session));

export async function hechos(db, env, ahora, session) {
  const filas = hechosDeVerdad(env) ? (await db.prepare(VIVOS).bind(horaZ(ahora - EXTERNO_VENCIDO), HECHOS_MAX, session.interno ? 1 : 0).all()).results : [];
  return { schema: 'tablero-hechos/1', generadoEn: horaZ(ahora), total: filas[0]?.total ?? 0, hechos: filas.map((f) => publico(aRegistro(f))) };
}
