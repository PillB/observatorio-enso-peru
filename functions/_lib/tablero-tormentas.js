// GET /api/tablero/tormentas: el último documento `tablero-tormentas/1`, sin cuenta. Solo lee ese tipo, escrito aquí en la
// consulta: ni la dirección ni las cabeceras pueden pedir otro.
import { ultimoDocumento } from './tablero-base.js';
import { publica } from './tablero-publica.js';

export const tormentas = publica('tormentas', async (env) => {
  const fila = await ultimoDocumento(env.TABLERO_DB, env, 'tormentas');
  return fila && { cuerpo: fila.cuerpo, etiqueta: fila.sha256 };
});
