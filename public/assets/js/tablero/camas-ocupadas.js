// Dónde están más llenos los hospitales: el departamento y la región natural con mayor parte de sus camas ocupadas. Se suman las camas y después se divide: promediar
// porcentajes daría el mismo peso a Tacna, con 189 camas, que a Lima, con 6000. Son las del MINSA y de los gobiernos regionales.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { camasOcupadas, sinSubir } from './cifras.js';

/** Cada departamento entero va en la región natural de su capital. Es un criterio del Tablero: varios tienen dos o tres regiones, y el panel no dice la de cada hospital. */
export const REGIONES = [
  { id: 'costa', nombre: 'costa', son: ['07', '11', '13', '14', '15', '18', '20', '23', '24'] },
  { id: 'sierra', nombre: 'sierra', son: ['01', '02', '03', '04', '05', '06', '08', '09', '10', '12', '19', '21'] },
  { id: 'selva', nombre: 'selva', son: ['16', '17', '22', '25'] },
];
const vivo = (i) => i.estado === 'vigente';
const enPorciento = (v) => `${sinSubir(v, 0)} %`;
const deMayor = (a, b) => b.pct - a.pct;
function junta(son) {
  const libres = son.reduce((a, i) => a + i.valor, 0), todas = son.reduce((a, i) => a + i.denominador, 0);
  return { ocupadas: todas - libres, todas, pct: camasOcupadas(libres, todas) };
}
/** {departamentos, regiones, faltan, diris}, del más lleno al menos lleno. */
export function ocupacionDe(lista) {
  const son = lista.filter((i) => i.familia === 'camas-disponibles' && i.ambito.nivel === 'departamento' && vivo(i) && camasOcupadas(i.valor, i.denominador) !== null), hay = new Map(son.map((i) => [i.ambito.codigo, i]));
  return {
    departamentos: son.map((i) => ({ codigo: i.ambito.codigo, nombre: i.ambito.nombre, i, ...junta([i]) })).sort(deMayor),
    regiones: REGIONES.map((r) => ({ ...r, suyos: r.son.filter((c) => hay.has(c)) })).filter((r) => r.suyos.length).map((r) => ({ id: r.id, nombre: r.nombre, ...junta(r.suyos.map((c) => hay.get(c))) })).sort(deMayor),
    faltan: Object.keys(DEP_NAMES).sort().filter((c) => !hay.has(c)).map((c) => DEP_NAMES[c]),
    diris: lista.filter((i) => i.familia === 'camas-ocupacion-diris' && vivo(i)).map((i) => ({ nombre: i.ambito.nombre, pct: i.valor, todas: i.denominador })).sort(deMayor),
  };
}
const conCuantas = ({ nombre, pct, ocupadas, todas }) => `${nombre} ${enPorciento(pct)} (${fmtNumber(ocupadas)} de ${fmtNumber(todas)})`;
/** Todo lo que no cabe en la tarjeta: cada región, el país, Lima por dentro, quién falta y cómo se cuenta. */
export function explicaOcupacion({ regiones, faltan, diris }, pais) {
  return [
    `Regiones: ${regiones.map(conCuantas).join(', ')}`,
    pais && `Todo el país: ${conCuantas({ nombre: '', ...junta([pais]) }).trim()}`,
    diris.length && `Lima por dirección de salud: ${diris.map((d) => `${d.nombre} ${enPorciento(d.pct)} de ${fmtNumber(d.todas)}`).join(', ')}`,
    'Camas de hospitalización del MINSA y de los gobiernos regionales que declararon ese día, por cualquier enfermedad; EsSalud y las clínicas no están',
    'Cada departamento cuenta entero en la región natural de su capital: es un criterio del Tablero',
    faltan.length && `Sin dato: ${faltan.join(', ')}`,
  ].filter(Boolean).join('. ');
}
/** Los departamentos para su lista y su mapa. */
export const lugaresOcupados = (lista) => ocupacionDe(lista).departamentos.map(({ i, pct, ocupadas, todas }) => ({ i, valor: pct, dice: enPorciento(pct), que: `${enPorciento(pct)} ocupadas: ${fmtNumber(ocupadas)} de ${fmtNumber(todas)}` }));
/** Los dos porcentajes de la tarjeta, o ``null`` si ningún departamento declaró. */
export function losMasLlenos(lista) {
  const son = ocupacionDe(lista), [d] = son.departamentos, [r] = son.regiones;
  return d ? { son, depto: { grande: enPorciento(d.pct), nombre: d.nombre, codigo: d.codigo }, region: { grande: enPorciento(r.pct), nombre: r.nombre } } : null;
}
