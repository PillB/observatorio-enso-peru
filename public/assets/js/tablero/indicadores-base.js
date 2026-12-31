// Los temas del frente interno y los indicadores que se ofrecen en cada uno al escribirlos en la consola. Este archivo es público: aquí van los nombres
// de las preguntas y nunca un valor. Un indicador que no está aquí se crea desde la consola.

/** ``id``: el del bloque de «Frente interno» que ocupa. ``base``: clave y nombre, en el orden en que se muestran. */
export const TEMAS_INTERNOS = [
  { id: 'salud_personal', nombre: 'Colaboradores', base: [['colaboradores-impactados', 'Colaboradores impactados'], ['viviendas-con-dano', 'Viviendas de colaboradores con daño'],
    ['contagiados', 'Contagiados de dengue y otras enfermedades'], ['hospitalizados', 'Hospitalizados']] },
  { id: 'continuidad', nombre: 'Agencias', base: [['agencias-sin-abrir', 'Agencias que no abrieron'], ['agencias-cierre-anticipado', 'Agencias con cierre anticipado']] },
  { id: 'infraestructura', nombre: 'Infraestructura', base: [['locales-afectados-operativos', 'Locales afectados que siguen operativos'], ['locales-cerrados', 'Locales cerrados']] },
  { id: 'equipo_seguridad', nombre: 'Equipo de seguridad', base: [] },
  { id: 'entorno', nombre: 'Entorno', base: [] },
];

const ORDEN = TEMAS_INTERNOS.flatMap((t) => t.base.map(([clave]) => `indicador:${clave}`));
const puesto = ({ id }) => (ORDEN.includes(id) ? ORDEN.indexOf(id) : ORDEN.length);
/** Los de la lista en su orden y, después, los creados a mano por su nombre. */
export const enSuOrden = (lista) => [...lista].sort((a, b) => puesto(a) - puesto(b) || a.nombre.localeCompare(b.nombre, 'es'));

/**
 * Los valores de un indicador en orden, uno por hora, a partir de su registro vigente y sus revisiones. Guardar otra vez a la misma hora reemplaza el valor, y
 * sin número lo quita. Los posteriores al vigente no cuentan: alguien los corrigió con una hora de unos minutos antes. La usan el servidor y la consola.
 */
export function valoresDe(vigente, revisiones) {
  const porHora = new Map([vigente, ...revisiones].sort((a, b) => a.rev - b.rev).map((r) => [r.corte, r]));
  return [...porHora.values()].filter((r) => r.valor !== null && r.corte <= vigente.corte).sort((a, b) => (a.corte < b.corte ? -1 : 1))
    .map(({ corte, valor, comentario }) => ({ corte, valor, comentario }));
}
