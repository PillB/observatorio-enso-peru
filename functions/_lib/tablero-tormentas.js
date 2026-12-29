// GET /api/tablero/tormentas y /api/tablero/radar: el último documento `tablero-tormentas/1` o `tablero-radar/1`, sin cuenta. Cada ruta lee
// solo su tipo, escrito aquí: ni la dirección ni las cabeceras pueden pedir otro.
import { ultimoDocumento } from './tablero-base.js';
import { publica } from './tablero-publica.js';

const elUltimo = (tipo) => publica(tipo, async (env) => {
  const fila = await ultimoDocumento(env.TABLERO_DB, env, tipo);
  return fila && { cuerpo: fila.cuerpo, etiqueta: fila.sha256 };
});

export const tormentas = elUltimo('tormentas');
export const radar = elUltimo('radar');
