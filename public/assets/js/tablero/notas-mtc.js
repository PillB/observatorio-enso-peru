// Lo que el MTC dice en sus notas de prensa de un tramo cerrado: cuánto cree que durará y por dónde ir. Va aparte del reporte: no
// lleva nivel y no entra en ningún conteo ni color. Funciones puras.

/** También el hueco que deja su fuente si no se pudo leer («mtc-notas:PE»). */
export const esNotaMtc = (i) => /^(?:via-nota|mtc-notas):/.test(i.id);

/** ``_fila`` en ext_mtc_notas.py escribe en una línea el título entre comillas, en otra el resumen y en otra el tramo. El hueco no
 * tiene esa forma y no se lee. */
const TEXTO = /^«(.+)»\n(.*)\nTramo: (.+)$/;

function deUna(i) {
  const m = TEXTO.exec(i.nombre);
  return m && { id: i.id, titulo: m[1], resumen: m[2], tramo: m[3], lugar: i.ambito, dia: i.datosHasta, enlace: i.enlace, aviso: i.estado === 'atrasado' ? i.motivo : '' };
}

/** ``[{ id, titulo, resumen, tramo, lugar, dia, enlace, aviso }]``, la más nueva primero. ``tramo`` es el ``entre`` de ``tramoDe``
 * (vias.js); ``dia``, el de la nota, y ``aviso``, por qué puede faltar una más nueva. El resumen puede venir cortado con «...»: así lo da el MTC. */
export function notasMtcDe({ externo }) {
  return (externo?.indicadores || []).filter(esNotaMtc).map(deUna).filter(Boolean)
    .sort((a, b) => b.dia.localeCompare(a.dia) || b.id.localeCompare(a.id, 'es', { numeric: true }));
}

/** El reporte escribe el mismo tramo con y sin tildes. */
const llano = (x) => x.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

/** Las de los tramos cerrados de una lista. Una vía que ya abrió no las lleva, aunque el robot no haya vuelto a leer. */
export function notasDeTramos(notas, tramos) {
  const cerrados = new Set(tramos.filter((x) => x.rango === 3).map((x) => llano(x.entre)));
  return notas.filter((n) => cerrados.has(llano(n.tramo)));
}
