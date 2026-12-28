// GET /api/tablero/tormentas: el último documento `tablero-tormentas/1`, sin cuenta. Solo lee ese tipo, escrito aquí en la
// consulta: ni la dirección ni las cabeceras pueden pedir otro.
import { demoDe } from './tablero-base.js';
import { publica } from './tablero-publica.js';

const ULTIMA = "SELECT cuerpo, sha256 FROM publicaciones WHERE demo = ? AND tipo = 'tormentas' ORDER BY generado_en DESC LIMIT 1";

export const tormentas = publica('tormentas', async (env) => {
  const fila = await env.TABLERO_DB.prepare(ULTIMA).bind(demoDe(env, 'tormentas')).first();
  return fila && { cuerpo: fila.cuerpo, etiqueta: fila.sha256 };
});
