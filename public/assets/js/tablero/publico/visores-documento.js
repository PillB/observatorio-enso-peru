// Revisa los dos archivos de los visores antes de dibujar. La página y la prueba de lo publicado llaman a esta misma función:
// un archivo que no cumple se dice con palabras y no se dibuja a medias.

import { joinEs } from '../../lib/lista.js';

const DIA = /^\d{4}-\d{2}-\d{2}$/;
const ESTADOS = ['al_dia', 'tarde', 'sin_dato'];
const SIEMPRE = ['alimento', 'bloques', 'periodo', 'pruebas'];
const exige = (bien, dice) => { if (!bien) throw new Error(dice); };
/** Recorre todo el archivo y pasa cada texto con forma de fecha, con el camino hasta él. */
function fechas(x, camino, ve) {
  if (typeof x === 'string') { if (DIA.test(x)) ve(x, camino); return; }
  if (x && typeof x === 'object') for (const [k, v] of Object.entries(x)) fechas(v, `${camino}.${k}`, ve);
}

function revisaBloque([id, b], hoy) {
  exige(b && b.t && b.fuente, `el bloque «${id}» no dice qué es o de dónde sale`);
  exige(ESTADOS.includes(b.estado), `el bloque «${id}» trae un estado que no se conoce: ${b.estado}`);
  exige(b.hasta === null || DIA.test(b.hasta), `el bloque «${id}» no dice hasta qué día llega`);
  exige(b.hasta === null || b.hasta <= hoy, `el bloque «${id}» dice llegar hasta el ${b.hasta}, después del ${hoy}`);
  exige(b.tope > 0, `el bloque «${id}» no dice cuántos días aguanta sin renovarse`);
}

/** El día siguiente a la fecha del documento es lo más lejos que puede llegar una fecha: aquí no se publica nada del futuro. */
const MIRAR = '.historia.parecidas.gatillo.'; // los días en que toca volver a mirar: son de un calendario, no datos
const siguiente = (dia) => new Date(Date.parse(`${dia}T00:00:00Z`) + 864e5).toISOString().slice(0, 10);

export function revisa(d) {
  exige(d && d.esquema === 2, 'los datos de los visores tienen otra forma: recargue la página');
  exige(DIA.test(d.hoy), 'los datos de los visores no traen su fecha');
  for (const k of SIEMPRE) exige(d[k] && typeof d[k] === 'object', `a los datos de los visores les falta «${k}»`);
  for (const b of Object.entries(d.bloques)) revisaBloque(b, d.hoy);
  fechas(d, 'datos', (dia, camino) => exige(dia <= siguiente(d.hoy) || camino.includes(MIRAR), `${camino} trae una fecha del futuro: ${dia}`));
  return d;
}

export function revisaGeografia(g, d) {
  exige(g?.RELIEVE && g.rutas && Array.isArray(g.LIMA), 'el mapa de los visores llegó incompleto');
  const sin = (d.rios?.r ?? []).filter((x) => !g.rutas[x.u]?.p).map((x) => x.n);
  exige(!sin.length, `el mapa de los visores no trae la ruta de ${joinEs(sin, 3)}`);
  return g;
}
