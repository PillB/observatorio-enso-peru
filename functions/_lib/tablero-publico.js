// GET /api/tablero/publico: lo que muestran sin cuenta las páginas de agua, vías, combustible, medicinas, precios y protestas.
// El robot envía aparte la parte pública ya hecha (`tablero-publico/1`, de `python/enso/tablero/ext_publico.py`) y aquí se entrega
// sin interpretarla: leer el documento entero en cada visita pasaba del tiempo que da Cloudflare. La lista se comprueba al
// recibirla: si trae una fuente que no figura, algo anotado a mano o un campo fuera del contrato, se rechaza entera.
import { demoDe } from './tablero-base.js';
import { publica } from './tablero-publica.js';

/** Las fuentes que se muestran sin cuenta. python/tests/test_tablero_temas.py comprueba que existan
 * y que el robot use la misma lista. */
export const FUENTES = new Set([
  'sunass-cortes', 'sunass-detalle',
  'mtc-vias', 'mtc-tramos',
  'minem-emergencias', 'minem-emergencia',
  'contraloria-medicinas', 'contraloria-faltantes',
  'midagri-mercado', 'inei-precios',
  'defensoria-conflictos', 'defensoria-notas', 'defensoria-protestas',
]);
const DOCUMENTO = new Set(['schema', 'demo', 'generadoEn', 'corte', 'fuentes', 'indicadores']);
const FICHA = new Set(['id', 'institucion', 'producto', 'url', 'licencia', 'clase', 'estado', 'leidoEn', 'datosHasta', 'maxAtrasoHoras', 'censo', 'detalle']);
const INDICADOR = new Set(['id', 'dimension', 'nombre', 'valor', 'unidad', 'denominador', 'nivel', 'ambito', 'fuente', 'datosHasta', 'estado', 'motivo', 'anterior', 'enlace']);
const sobra = (x, claves) => Object.keys(x).some((k) => !claves.has(k));

/** Qué trae el documento que no puede verse sin cuenta, o null. El mensaje nombra el lugar, no el valor: queda en registros. */
export function noEsPublico(doc) {
  if (sobra(doc, DOCUMENTO)) return 'el documento trae un campo fuera del contrato.';
  const f = doc.fuentes.findIndex((x) => !FUENTES.has(x.id) || x.clase === 'manual' || sobra(x, FICHA));
  if (f >= 0) return `fuentes[${f}]: no está en la lista pública o trae un campo fuera del contrato.`;
  const van = new Set(doc.fuentes.map((x) => x.id)), i = doc.indicadores.findIndex((x) => !van.has(x.fuente) || sobra(x, INDICADOR));
  return i < 0 ? null : `indicadores[${i}]: su fuente no viene en el documento o trae un campo fuera del contrato.`;
}

const ULTIMA = "SELECT cuerpo, sha256 FROM publicaciones WHERE demo = ? AND tipo = 'publico' ORDER BY generado_en DESC LIMIT 1";

export const publico = publica('publico', async (env) => {
  const fila = await env.TABLERO_DB.prepare(ULTIMA).bind(demoDe(env, 'publico')).first();
  return fila && { cuerpo: fila.cuerpo, etiqueta: fila.sha256 };
});
