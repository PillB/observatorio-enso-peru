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

const RELOJ = 5 * 60e3; // la misma medida del servidor (tablero-registros.js): hasta 5 minutos antes es una corrección, no un valor pasado
/**
 * Las revisiones que siguen valiendo, por su hora: una por hora, la última guardada. Un valor guardado pocos minutos antes del más nuevo lo reemplaza: el
 * corregido no vuelve a salir cuando llega otro. Solo mira `rev` y `corte`, que no van cifrados: el servidor elige con esto qué valores abrir.
 */
export function queValen(vigente, revisiones) {
  const porHora = new Map();
  let nueva = '';
  for (const r of [...new Map([vigente, ...revisiones].map((x) => [x.rev, x])).values()].sort((a, b) => a.rev - b.rev)) {
    if (nueva > r.corte && Date.parse(nueva) - Date.parse(r.corte) <= RELOJ) {
      for (const k of [...porHora.keys()]) if (k > r.corte) porHora.delete(k);
      nueva = '';
    }
    if (r.corte > nueva) nueva = r.corte;
    porHora.set(r.corte, r);
  }
  return [...porHora.values()].filter((r) => r.corte <= vigente.corte).sort((a, b) => (a.corte < b.corte ? -1 : 1));
}
/** Las que tienen número, como las lee la pantalla: sin número es un valor quitado. */
export const enSerie = (revisiones) => revisiones.filter((r) => r.valor !== null).map(({ corte, valor, comentario }) => ({ corte, valor, comentario }));
/** Los valores de un indicador en orden, a partir de su registro vigente y sus revisiones. */
export const valoresDe = (vigente, revisiones) => enSerie(queValen(vigente, revisiones));

const DIA = 864e5;
/** El valor con que se compara el último de una lista en orden: el más nuevo de entre 7 y 14 días antes; undefined si no hay. */
export function deHaceUnaSemana(lista) {
  const ultimo = Date.parse(lista.at(-1)?.corte), dias = (p) => (ultimo - Date.parse(p.corte)) / DIA;
  return lista.findLast((p) => dias(p) >= 7 && dias(p) < 14);
}
