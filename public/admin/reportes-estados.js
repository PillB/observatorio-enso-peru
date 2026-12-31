// Los estados de un reporte y qué paso se puede dar desde cada uno (docs/qa-reportes.md §Estados). La usan el servidor
// (functions/_lib/qa-cambios.js) y la consola (reportes.js): una sola lista.

export const ESTADOS = [
  ['nuevo', 'Nuevo', 'Llegó y nadie lo ha mirado.'],
  ['aceptado', 'Aceptado', 'Es un problema y hay que arreglarlo.'],
  ['en_curso', 'En curso', 'Alguien lo está arreglando.'],
  ['por_probar', 'Por probar', 'El arreglo ya se ve en el sitio y falta volver a probar.'],
  ['cerrado', 'Cerrado', 'Con un motivo.'],
];
export const IDS_ESTADOS = ESTADOS.map(([id]) => id);

/** Los motivos para cerrar. «arreglado» pide además una prueba que valga (functions/_lib/qa-pruebas.js). */
export const MOTIVOS = [
  ['arreglado', 'Ya está arreglado, y alguien lo volvió a probar'],
  ['duplicado', 'Es el mismo que otro reporte'],
  ['no_pasa', 'No se pudo repetir'],
  ['no_se_hara', 'No se va a cambiar'],
];
export const IDS_MOTIVOS = MOTIVOS.map(([id]) => id);

/** Qué dice quien vuelve a probar. */
export const RESULTADOS = [
  ['arreglado', 'Ya está arreglado'],
  ['pasa', 'Todavía pasa'],
  ['no_pude', 'No pude probarlo'],
];
export const IDS_RESULTADOS = RESULTADOS.map(([id]) => id);

const SIGUE = {
  nuevo: ['aceptado', 'cerrado'],
  aceptado: ['en_curso', 'por_probar', 'cerrado'],
  en_curso: ['por_probar', 'cerrado'],
  por_probar: ['en_curso', 'cerrado'],
  cerrado: ['aceptado'],
};
export const pasosDesde = (estado) => (Object.hasOwn(SIGUE, estado) ? SIGUE[estado] : []);
export const sePuede = (de, a) => pasosDesde(de).includes(a);

/** De qué es el arreglo, y desde qué hora se ve: es lo que permite saber si una prueba es posterior. */
export const ARREGLOS = [['sitio', 'Del sitio: código o texto'], ['dato', 'Del dato: una fuente caída, un dato viejo o equivocado']];
