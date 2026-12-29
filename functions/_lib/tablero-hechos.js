// Los hechos externos que anota el equipo, como los leen las pantallas: `tablero-hechos/1`.
//
// Van aparte del documento interno por dos razones. Son de verdad aunque lo interno sea de demostración, y los puede ver quien
// no ve lo interno. No llevan `autor` ni `nota`: eso es de la consola y de su historial.
//
// La base descarta lo vencido y lo anulado antes de contestar: un hecho nunca se borra, y abrirlos todos en cada lectura
// acabaría pasando los 10 ms de CPU del plan gratuito.
import { aRegistro, hechosDeVerdad, horaZ } from './tablero-base.js';
import { EXTERNO_VENCIDO } from './tablero-documento.js';

/** Cuántos viajan. Los demás no se callan: `total` dice cuántos hay. Provisional. */
export const HECHOS_MAX = 300;

const VIVOS = `SELECT tipo, id, rev, corte, autor, cuerpo, count(*) OVER () AS total FROM vigentes
  WHERE demo = 0 AND tipo = 'registro_externo' AND cuerpo ->> 'vigenteHasta' >= ?1 AND coalesce(cuerpo ->> 'situacion', '') <> 'anulado'
  ORDER BY corte DESC, id LIMIT ?2`;

const DE_LA_CONSOLA = new Set(['tipo', 'rev', 'autor', 'nota']);
const publico = (r) => Object.fromEntries(Object.entries(r).filter(([k]) => !DE_LA_CONSOLA.has(k)));

export async function hechos(db, env, ahora) {
  const filas = hechosDeVerdad(env) ? (await db.prepare(VIVOS).bind(horaZ(ahora - EXTERNO_VENCIDO), HECHOS_MAX).all()).results : [];
  return { schema: 'tablero-hechos/1', generadoEn: horaZ(ahora), total: filas[0]?.total ?? 0, hechos: filas.map((f) => publico(aRegistro(f))) };
}
