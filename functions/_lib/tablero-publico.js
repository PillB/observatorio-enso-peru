// GET /api/tablero/publico: lo que muestran sin cuenta las páginas de agua, vías, combustible, medicinas, precios y protestas.
// Sale del último `tablero-externo/1`, con solo las fuentes de esta lista. Una fuente nueva no aparece aquí hasta que alguien
// la agregue; lo interno está en otra tabla y no se lee; lo de clase «manual», que anota una persona, no pasa aunque figure.
import { demoDe } from './tablero-base.js';
import { publica } from './tablero-publica.js';

/** Las fuentes que se muestran sin cuenta. python/tests/test_tablero_temas.py comprueba que existan. */
export const FUENTES = new Set([
  'sunass-cortes', 'sunass-detalle',
  'mtc-vias', 'mtc-tramos',
  'minem-emergencias', 'minem-emergencia',
  'contraloria-medicinas', 'contraloria-faltantes',
  'midagri-mercado', 'inei-precios',
  'defensoria-conflictos', 'defensoria-notas', 'defensoria-protestas',
]);
const FICHA = ['id', 'institucion', 'producto', 'url', 'licencia', 'clase', 'estado', 'leidoEn', 'datosHasta', 'maxAtrasoHoras', 'censo', 'detalle'];
const INDICADOR = ['id', 'dimension', 'nombre', 'valor', 'unidad', 'denominador', 'nivel', 'ambito', 'fuente', 'datosHasta', 'estado', 'motivo', 'anterior', 'enlace'];
const solo = (claves) => (x) => Object.fromEntries(claves.filter((k) => k in x).map((k) => [k, x[k]]));

/** La parte pública de un documento externo: fuentes de la lista, y solo los campos del contrato. */
export function partePublica(doc) {
  const fuentes = doc.fuentes.filter((f) => FUENTES.has(f.id) && f.clase !== 'manual'), van = new Set(fuentes.map((f) => f.id));
  return {
    schema: doc.schema, demo: doc.demo, generadoEn: doc.generadoEn, corte: doc.corte,
    fuentes: fuentes.map(solo(FICHA)), indicadores: doc.indicadores.filter((i) => van.has(i.fuente)).map(solo(INDICADOR)),
  };
}

const ULTIMA = "SELECT cuerpo, sha256 FROM publicaciones WHERE demo = ? AND tipo = 'externo' ORDER BY generado_en DESC LIMIT 1";

export const publico = publica('publico', async (env) => {
  const fila = await env.TABLERO_DB.prepare(ULTIMA).bind(demoDe(env, 'externo')).first();
  return fila && { cuerpo: JSON.stringify(partePublica(JSON.parse(fila.cuerpo))), etiqueta: `p-${fila.sha256}` };
});
