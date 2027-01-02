// La capa de vías: cuántos tramos están con tránsito interrumpido y cuántos con tránsito restringido, las dos palabras del MTC, en el país, en cada
// departamento y en cada provincia. Funciones puras. Todas las cuentas salen de los conteos del reporte y no de los tramos que se listan: el robot no
// lista las que solo demoran hace más de una semana, y contar la lista daba 9 en Piura donde el reporte dice 48.
import { fmtNumber } from '../lib/format.js';
import { PROVINCIA } from './lugares-peru.js';
import { colorPropio, eventosDe } from './reciente.js';
import { diaLima, fechaCorta, horasDesde, ms } from './tiempo.js';
import { tramoDe } from './vias.js';

const vivo = (i) => i.estado === 'vigente' && i.valor !== null;
/** Cuánto se sigue mostrando el último reporte del MTC si no publica otro, con su fecha a la vista: una vía cerrada no se abre porque falte un reporte. Es lo que
 * cubre un feriado largo, y lo mismo que lista el robot (``HORAS_LISTA``, en ext_mtc.py). */
export const HORAS_ULTIMO = 120;
export const valeElUltimo = (lista, ahora) => lista.some((i) => i.familia === 'vias' && i.datosHasta && horasDesde(i.datosHasta, ahora) <= HORAS_ULTIMO);
const NADA = Object.freeze({ cerrados: 0, restringidos: 0 });
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const suma = (l) => l.reduce((a, x) => ({ cerrados: a.cerrados + x.cerrados, restringidos: a.restringidos + x.restringidos }), NADA);
const menos = (a, b) => ({ cerrados: Math.max(0, a.cerrados - b.cerrados), restringidos: Math.max(0, a.restringidos - b.restringidos) });
export const totalDe = ({ cerrados, restringidos }) => cerrados + restringidos;

const deConteo = (i) => ({ cerrados: i.valor, restringidos: Math.max(0, (i.denominador ?? i.valor) - i.valor) });
const NINGUNA = 'ninguna vía nacional afectada, según el MTC';
const dice = (c) => [c.cerrados && n(c.cerrados, 'interrumpido', 'interrumpidos'), c.restringidos && n(c.restringidos, 'restringido', 'restringidos')].filter(Boolean).join(' y ');
/** Los hechos sueltos contados por un trozo de su código: 2, el departamento; 4, la provincia; 6, el distrito. */
function deHechos(hechos, cifras) {
  const m = new Map();
  for (const i of hechos.filter((x) => x.ambito.codigo.length >= cifras)) {
    const c = i.ambito.codigo.slice(0, cifras), antes = m.get(c) || { ...NADA, rango: 0 }, cerrada = i.familia === 'tramo';
    m.set(c, { cerrados: antes.cerrados + cerrada, restringidos: antes.restringidos + !cerrada, rango: Math.max(antes.rango, colorPropio(i)) });
  }
  return m;
}
/** Lo que dice el reporte de cada lugar, con el color del peor de sus hechos; sin conteo, lo que se listó. */
function cuentas(conteos, hechos, cifras) {
  const listados = deHechos(hechos, cifras), leidos = new Map(conteos.map((i) => [i.ambito.codigo, deConteo(i)]));
  return new Map((leidos.size ? [...leidos] : [...listados]).map(([codigo, c]) => {
    const rango = Math.max(c.cerrados ? 3 : 0, c.restringidos ? 1 : 0, listados.get(codigo)?.rango || 0);
    return [codigo, { ...c, rango, dice: dice(c) || NINGUNA }]; // un cero leído no es «sin aviso»: el MTC cuenta vías, no avisa
  }));
}

const deMasAMenos = (a, b) => b.cerrados - a.cerrados || b.restringidos - a.restringidos || a.nombre.localeCompare(b.nombre, 'es');
/** Las provincias de un departamento y, si no suman lo suyo, un renglón más con lo que falta: así la lista siempre da el total. */
const provinciasDe = (deptos, provincias) => (depto) => {
  const suyas = [...provincias].filter(([c, v]) => c.startsWith(depto) && totalDe(v)).map(([codigo, v]) => ({ codigo, nombre: PROVINCIA[codigo] || codigo, ...v })).sort(deMasAMenos);
  const resto = menos(deptos.get(depto) || NADA, suma(suyas));
  return totalDe(resto) ? [...suyas, { codigo: '', nombre: 'Provincia sin precisar', ...resto, rango: resto.cerrados ? 3 : 1, dice: dice(resto) }] : suyas;
};

/** Cada vía cerrada con su lugar. Un texto que no se entiende no saca a la vía de la lista: va tal cual. */
const cerrada = (i) => ({ ...(tramoDe(i) || { id: i.id, codigo: i.ambito.codigo, lugar: i.ambito.nombre, texto: i.nombre }), depto: i.ambito.codigo.slice(0, 2), provincia: PROVINCIA[i.ambito.codigo.slice(0, 4)] || '' });

const HECHOS = ['tramo', 'via-limitada', 'via-demora'];
const seLeyo = (i) => i.estado !== 'sin_dato';
/** Lo que se cerró lo sigue diciendo un reporte atrasado; que no se haya cerrado nada más, ya no: ese cero va como lo que no se sabe. */
const sinCeros = (cuentas, dia) => new Map([...cuentas].map(([c, v]) => [c, totalDe(v) ? v : { ...v, aMedias: true, dice: `ninguna en el reporte del ${dia}` }]));

/** Los conteos y los hechos que valen. ``conUltimo``: si no llegó un reporte nuevo, los del último (``valeElUltimo``). ``tarde`` dice entonces de qué día es. */
function loLeido(lista, conUltimo) {
  const conteos = lista.filter((i) => ['vias', 'vias-provincia'].includes(i.familia) && i.valor !== null && seLeyo(i)), delPais = conteos.filter((i) => i.familia === 'vias');
  if (!conUltimo || !delPais.length || delPais.some(vivo)) return { conteos: conteos.filter(vivo), hechos: eventosDe(lista, ...HECHOS), tarde: '' };
  return { conteos, hechos: lista.filter((i) => HECHOS.includes(i.familia) && seLeyo(i)), tarde: fechaCorta(diaLima(ms(delPais[0].datosHasta))) };
}

export function leeVias(lista, { conUltimo = false } = {}) {
  const { conteos, hechos: todos, tarde } = loLeido(lista, conUltimo), hechos = todos.filter((i) => i.ambito.codigo !== 'PE');
  const pais = conteos.find((i) => i.ambito.codigo === 'PE'), leidos = conteos.filter((i) => i.familia === 'vias' && i.ambito.nivel === 'departamento');
  const segunSuLista = cuentas(leidos, hechos, 2), deptos = tarde ? sinCeros(segunSuLista, tarde) : segunSuLista, provincias = cuentas(conteos.filter((i) => i.familia === 'vias-provincia'), hechos, 4);
  return {
    deptos, finos: new Map([...cuentas([], hechos, 6)].map(([c, { rango, dice: dicho }]) => [c, { rango, dice: dicho }])), corte: 'distrito', de: leidos.length ? leidos : hechos,
    tarde, ...(tarde && { incompletos: new Set(deptos.keys()) }), provincias: provinciasDe(deptos, provincias), pais: pais ? deConteo(pais) : suma([...deptos.values()]), cerradas: hechos.filter((i) => i.familia === 'tramo').map(cerrada),
  };
}
