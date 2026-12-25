// La línea de dengue en «Lo que viene». Las sedes se cuentan aquí, en el navegador; no se envían a ningún lado.
import { caduca } from './dengue-textos.js';

const ENLACE = '#/publico/dengue', CABEN = 95;
const cuenta = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/** Con una advertencia, la línea la anuncia: quien solo lee el tablero no ve la página, donde se explica. */
const cierre = (doc) => (doc.avisos.length ? '(modelo; ver aviso)' : '(modelo)');

function conSedes(doc, sedes) {
  const en = (codigos) => sedes.filter((s) => codigos.includes(s.ubigeo)).length;
  const a = en(doc.alto.codigos), b = en(doc.entra.codigos);
  if (!a && !b) return { texto: `Ninguna sede en las dos listas; puede haber dengue igual ${cierre(doc)}`, hay: false };
  return { texto: `${cuenta(a, 'sede', 'sedes')} donde se esperan más casos y ${b} donde puede empezar un brote ${cierre(doc)}`, hay: true };
}

/** Con el nombre del primer distrito si cabe en un renglón y nada advierte sobre los datos; si no, con cuántos son. */
function sinSedes(doc) {
  const { alto, entra, avisos } = doc;
  if (!alto.total && !entra.total) return { texto: `Ningún distrito en las dos listas ${cierre(doc)}`, hay: false };
  const y = `puede empezar un brote en ${entra.total} ${cierre(doc)}`, sinNombre = `Más casos en ${cuenta(alto.total, 'distrito', 'distritos')}; ${y}`;
  const conNombre = alto.total > 1 && !avisos.length ? `Más casos en ${alto.primeros[0]} y ${alto.total - 1} más; ${y}` : sinNombre;
  return { texto: conNombre.length <= CABEN ? conNombre : sinNombre, hay: true };
}

function lee(doc, sedes, ahora) {
  if (!doc) return { texto: 'Sin dato: no llegó la lista de distritos', hay: false };
  if (caduca(doc, ahora)) return { texto: 'Sin dato al día: la lista de distritos no se ha actualizado', hay: false };
  return sedes.length ? conSedes(doc, sedes) : sinSedes(doc);
}

export const tarjeta = (doc, sedes, ahora) => ({ ...lee(doc, sedes, ahora), enlace: ENLACE });
