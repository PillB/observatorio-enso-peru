// El modo de pruebas: el enlace con «?pruebas=1» muestra «Reportar un problema» en este navegador; «?pruebas=0» lo quita.
// No da ningún permiso. Mientras vale, la visita no se cuenta en la medición de uso (ab.js). Ver docs/qa-reportes.md.
import { storage } from './dom.js';

export const CLAVE = 'enso-pruebas';

/** Lee el pedido de la dirección y lo recuerda. Devuelve si esta página está en modo de pruebas. */
export function leePruebas(search, guarda = storage) {
  const v = new URLSearchParams(search).get('pruebas');
  if (v === '0') { guarda(CLAVE, null); return false; }
  if (v === '1') { guarda(CLAVE, '1'); return true; }
  return guarda(CLAVE) === '1';
}

/** Se decide una vez por carga: apagarlo a mitad de la visita no hace contar lo que se hizo probando. */
export const enPruebas = typeof location === 'undefined' ? false : leePruebas(location.search);

/** Lo quita también de la dirección: si quedara «?pruebas=1», recargar lo volvería a encender. */
export function apagaPruebas() {
  storage(CLAVE, null);
  const u = new URL(location.href);
  u.searchParams.delete('pruebas');
  history.replaceState(history.state, '', u.href);
}
