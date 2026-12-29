// Existencias de medicinas en los establecimientos del MINSA y de los gobiernos regionales, según DIGEMID. Es una foto de un mes, que se
// carga a mano: DIGEMID no permite leerla sola. Funciones puras, sin HTML.
import { fmtNumber } from '../lib/format.js';
import { sinSubir } from './cifras.js';
import { MES_PROVINCIA, MES_REGION, POR_DEPARTAMENTO, POR_PROVINCIA } from './existencias-datos.js';

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const mesDe = (mes) => { const [anio, n] = mes.split('-'); return `${MESES[n - 1]} de ${anio}`; };
export const EN_REGION = mesDe(MES_REGION), EN_PROVINCIA = mesDe(MES_PROVINCIA);
const NO_ESTAN = 'EsSalud y las clínicas no están.';

/** El dato es del mes entero: su hora es el mediodía de Lima del último día. */
const cierre = (mes) => { const [anio, n] = mes.split('-').map(Number); return new Date(Date.UTC(anio, n, 0, 17)).toISOString(); };
const de = (mes) => [{ estado: 'vigente', institucion: 'DIGEMID, MINSA', datosHasta: cierre(mes) }];

/** Parte de los establecimientos con 80 % o menos de sus medicamentos esenciales (de 100, cuántos no llegan a lo óptimo). */
export const BAJO_80 = [10, 20, 35, 50];
/** Parte de los establecimientos con 60 % o menos de sus productos. */
export const HASTA_60 = [5, 15, 30, 50];
const tramoDe = (cortes, v) => cortes.filter((c) => v >= c).length;
const parte = (son, total) => `${son ? sinSubir(100 * son / total, 0) : 0} %`;

/** El indicador oficial, por departamento. */
export function enDepartamentos() {
  const valor = ([total, medio, critico]) => { const v = 100 * (medio + critico) / total; return { tramo: tramoDe(BAJO_80, v), valor: v,
    dice: `${parte(medio + critico, total)} de sus establecimientos, ${fmtNumber(medio + critico)} de ${fmtNumber(total)}${critico ? `; ${fmtNumber(critico)} con 60 % o menos` : ''}` }; };
  return { deptos: new Map(Object.entries(POR_DEPARTAMENTO).map(([c, x]) => [c, valor(x)])), finos: new Map(), corte: 'departamento', de: de(MES_REGION),
    nota: `Foto de ${EN_REGION}: no se actualiza sola. ${NO_ESTAN}` };
}

/** Los archivos por establecimiento, contados por provincia. El departamento suma también los que no se ubicaron en una. */
export function enProvincias() {
  const valor = ([total, critico]) => { const v = 100 * critico / total; return { tramo: tramoDe(HASTA_60, v), valor: v, dice: `${parte(critico, total)} de sus establecimientos, ${fmtNumber(critico)} de ${fmtNumber(total)}` }; };
  const suma = new Map();
  for (const [codigo, [total, critico]] of Object.entries(POR_PROVINCIA)) { const d = codigo.slice(0, 2), s = suma.get(d) || [0, 0]; suma.set(d, [s[0] + total, s[1] + critico]); }
  return { deptos: new Map([...suma].sort().map(([c, x]) => [c, valor(x)])), finos: new Map(Object.entries(POR_PROVINCIA).filter(([c]) => c.length === 4).map(([c, x]) => [c, valor(x)])),
    corte: 'provincia', de: de(MES_PROVINCIA), nota: `Foto de ${EN_PROVINCIA}: no se actualiza sola, y suma insumos: no se compara con la de ${EN_REGION}. ${NO_ESTAN}` };
}

const masAlto = (a, b) => b.valor - a.valor || a.codigo.localeCompare(b.codigo);
const lista = (m) => [...m].map(([codigo, x]) => ({ codigo, ...x })).sort(masAlto);
/** Para el detalle: ``son``, los departamentos o las provincias con algún faltante, del peor al mejor; ``cero``, los que no tienen ninguno. */
const separa = (l) => ({ son: l.filter((x) => x.valor > 0), cero: l.filter((x) => !x.valor) });
export const enOrden = () => ({ departamentos: separa(lista(enDepartamentos().deptos)), provincias: separa(lista(enProvincias().finos)) });
