// De cada número grande, los departamentos que más pesan en él. Es una versión del mismo diseño, que se prende y se apaga: el
// número no cambia, solo se ve de dónde sale. Funciones puras, sin HTML.
import { DEP_NAMES } from '../lib/departamentos.js';
import { danadaPorHuaico } from './temas.js';

const vivo = (i) => i.estado === 'vigente';
const dep = (i) => i.ambito.codigo.slice(0, 2);
const alta = (i) => vivo(i) && i.rango >= 2;
const CODIGO = new Map(Object.entries(DEP_NAMES).map(([codigo, nombre]) => [nombre, codigo]));
/** Una estación no trae el código de su departamento: lo dice entre paréntesis, «Tambogrande (Piura)». */
const deEstacion = (i) => CODIGO.get(/\(([^()]+)\)$/.exec(i.ambito.nombre)?.[1]) || '';

/** Cuántos de ``lista`` hay en cada departamento. */
function cuenta(lista, de = dep) {
  const m = new Map();
  for (const i of lista) m.set(de(i), (m.get(de(i)) || 0) + 1);
  return m;
}
const valores = (lista, familia, sirve = vivo) => new Map(lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento' && sirve(i) && i.valor !== null).map((i) => [dep(i), i.valor]));
const conDato = () => true; // un boletín atrasado se da con su fecha, y su desglose también

/** Por número: la fila de donde sale, cómo se reparte y, si no es la misma cuenta, qué dice el valor. */
const DE = {
  dengue: ['salud', (l) => valores(l, 'dengue-se', conDato)],
  diarreas: ['enfermedades', (l) => valores(l, 'diarreas-casos', conDato), 'episodios en el año'],
  rios: ['rios', (l) => cuenta(l.filter((i) => i.familia === 'rio-estacion' && alta(i)), deEstacion)],
  lluvia: ['lluvia', (l) => cuenta(l.filter((i) => i.familia === 'aviso-lluvia' && i.ambito.nivel === 'provincia' && alta(i)))],
  'huaicos-vias': ['transporte', (l) => cuenta(l.filter((i) => vivo(i) && danadaPorHuaico(i)))],
  quebradas: ['quebradas', (l) => cuenta(l.filter((i) => i.familia === 'aviso-quebradas' && alta(i)))],
  agua: ['agua', (l) => valores(l, 'agua-cortes')],
  transporte: ['transporte', (l) => valores(l, 'vias')],
  medicinas: ['medicinas', (l) => cuenta(l.filter((i) => i.familia === 'medicina-falta' && vivo(i)))],
};

/** Un número que ya cuenta departamentos no se reparte entre ellos. */
const EN_DEPTOS = /^departamentos/;

/** {hay, que, lugares: [{codigo, nombre, valor}]}, del que más tiene al que menos. Sin reparto por departamento, ``hay`` es falso: se dice. */
export function desglosa(numero, filas) {
  const [fila, reparte, que = ''] = (EN_DEPTOS.test(numero.que) ? null : DE[numero.id]) || [];
  const m = reparte ? reparte(filas.find((f) => f.id === fila)?.lista || []) : new Map();
  const lugares = [...m].filter(([codigo, valor]) => DEP_NAMES[codigo] && valor > 0).map(([codigo, valor]) => ({ codigo, nombre: DEP_NAMES[codigo], valor }))
    .sort((a, b) => b.valor - a.valor || a.nombre.localeCompare(b.nombre, 'es'));
  return { hay: Boolean(reparte), que, lugares };
}
