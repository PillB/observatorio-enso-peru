// Tres zonas que se siguen aparte, debajo de «Lo más crítico»: con 25 departamentos en una sola lista, el sur queda fuera de los primeros
// justo cuando se le cierran las vías. Son una agrupación de este Tablero, no una región oficial.
import { DEP_NAMES } from '../lib/departamentos.js';
import { enLugar } from './capas.js';

export const ZONAS_PAIS = [
  { id: 'norte', nombre: 'Costa norte', son: ['24', '20', '14', '13'] },
  { id: 'centro', nombre: 'Lima e Ica', son: ['15', '07', '11'] },
  { id: 'sur', nombre: 'Arequipa y Moquegua', son: ['04', '18'] },
];
/** El departamento más alto de cada zona. Uno sin dato no cuenta como cero: se dice cuántos faltan. */
export function porZona(capa) {
  return ZONAS_PAIS.map(({ id, nombre, son }) => {
    const con = son.map((codigo) => ({ codigo, nombre: DEP_NAMES[codigo], v: enLugar(capa, codigo) })), hay = con.filter((x) => x.v);
    const [peor] = [...hay].sort((a, b) => b.v.valor - a.v.valor);
    return { id, nombre, faltan: son.length - hay.length, peor: peor ? { ...peor.v, codigo: peor.codigo, nombre: peor.nombre } : null };
  });
}
