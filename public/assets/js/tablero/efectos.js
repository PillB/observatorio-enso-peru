// Qué cambió en la pantalla y a qué se le llama la atención. Compara lo que se leía antes con lo que se lee ahora, y no el dibujo, que se rehace
// cada minuto. Funciones puras, sin HTML; lo que se mueve está en efectos-vista.js. Todo vive en la memoria de la página: nada se guarda.
//
// No dice «subió» ni «bajó»: una cifra también cambia porque su fuente la corrigió o empezó otra semana. Dice qué se leía antes.
import { DEP_NAMES } from '../lib/departamentos.js';
import { giro, PALABRA } from './cifras.js';
import { tinta } from './mapa.js';
import { RANGO } from './semaforo.js';
import { deLejos, TEMAS } from './temas.js';

/** Lo que se puede prender en «Personalizar», en su orden. De siempre, nada. */
export const EFECTOS = [
  { id: 'brillo', nombre: 'Brillo en lo que cambió', nota: 'El número que cambió brilla unos segundos y queda con un borde punteado 15 minutos. Los fallecidos no brillan: solo llevan el borde.' },
  { id: 'mapa', nombre: 'Onda en el mapa', nota: 'El departamento que cambió de color o de intensidad, en la capa que mira, se marca con una onda y conserva su borde 15 minutos.' },
  { id: 'rojo', nombre: 'Rojo nuevo hasta que lo vea', nota: 'Lo que pasa a rojo late tres veces y queda marcado hasta que toque «Visto» o deje de estar en rojo.' },
  { id: 'novedades', nombre: 'Repaso de novedades', nota: 'Abajo, en lugar de «Lo próximo», pasa una por una lo que cambió: al abrir, frente a la lectura anterior; después, lo que cambie en la pantalla.' },
  { id: 'pulso', nombre: 'Latido de cada lectura', nota: 'Una línea arriba se enciende un segundo cada vez que el Tablero lee sus datos. Si se corta la lectura, deja de latir.' },
  { id: 'fuerte', nombre: 'Más marcados', nota: 'Bordes y brillos más gruesos, para verlos de lejos.' },
];
const IDS = EFECTOS.map((x) => x.id);
/** Lo guardado, sin lo que no se entiende ni lo repetido. */
export const revisaEfectos = (x) => (Array.isArray(x) ? IDS.filter((id) => x.includes(id)) : []);

/** Cuánto sigue marcado un cambio que no es un rojo nuevo. */
export const FRESCA = 15 * 60e3;
/** Cuántos se mueven a la vez. Si todo brilla, nada llama la atención; los demás llevan solo su borde. */
export const TOPE = 5;

// --- Lo que se lee en un momento --------------------------------------------------------------------------------------------

const mayuscula = (s) => s[0].toUpperCase() + s.slice(1);
const rangoDe = (x) => (x.semaforo ? RANGO[x.semaforo.color] : x.rango) ?? null;
/** En qué se cuenta. De provincias a departamentos, o de una semana a lo que va del año o desde noviembre, son cifras distintas y no un cambio. */
const unidadDe = (x) => [Boolean(x.deSemana), Boolean(x.boletin && (x.suma || x.tramo)), x.extra === 'acumulado', /^millones/.test(x.que), !x.tramo && ['lluvia', 'quebradas'].includes(x.id) && x.que.split(' ')[0]].join();
const CORTO = Object.fromEntries(TEMAS.map((t) => [t.id, t.corto]));
/** Solo, fuera de su tarjeta: «departamentos con aviso» no dice de qué, ni «libres para dengue» qué está libre. */
const SUELTO = { lluvia: (x) => `Lluvia: ${deLejos(x)}`, quebradas: (x) => `Huaicos: ${deLejos(x)}`, uviclin: () => 'Camas libres para dengue' };
const nombreDe = (x, tema) => (x.victimas ? `${CORTO[tema]}: fallecidos` : mayuscula(SUELTO[x.id]?.(x) || x.linea || deLejos(x)));

function deNumero(x, tema) {
  const suyo = { tipo: 'numero', id: x.id, tema };
  const son = [[`numero:${x.id}`, { ...suyo, nombre: nombreDe(x, tema), dice: x.hay ? x.grande : 'sin dato', unidad: x.hay ? unidadDe(x) : '', rango: rangoDe(x), sobrio: Boolean(x.victimas) }]];
  if (x.fallecidos?.hora) son.push([`muertes:${x.id}`, { ...suyo, nombre: `Fallecidos por ${deLejos(x).replace(/ en \d{4}$/, '')}`, dice: x.fallecidos.grande, unidad: x.fallecidos.anio, rango: null, sobrio: true }]);
  return son;
}
const deTema = (t) => [[`tema:${t.id}`, { tipo: 'tema', id: t.id, tema: t.id, nombre: t.titulo, dice: '', unidad: '', rango: t.color.rango, sobrio: false }], ...[...t.numeros, ...t.despues].flatMap((x) => deNumero(x, t.id))];
const deBloque = (b) => [`bloque:${b.id}`, { tipo: 'bloque', id: b.id, tema: '', nombre: b.titulo, dice: b.vencidos ? 'dato vencido' : b.cifras || b.grande, unidad: '', rango: null, sobrio: false }];

/** Lo que se lee en «Cómo amaneció»: clave → {tipo, id, nombre, dice, rango}. ``suyos``: los temas con los números de la persona. Los de siempre van
 * también, aunque los haya quitado: un rojo nuevo no depende de lo que alguien eligió ver. */
export const foto = (temas, suyos = [], bloques = []) => new Map([...suyos.flatMap((t) => [...t.numeros, ...t.despues].flatMap((x) => deNumero(x, t.id))), ...temas.flatMap(deTema), ...(bloques || []).map(deBloque)]);

// --- Qué cambió -------------------------------------------------------------------------------------------------------------

/** Dos cifras se comparan si cuentan lo mismo; que falte una sí es una novedad. */
const otraCifra = (a, b) => a.dice !== b.dice && (a.unidad === b.unidad || !a.unidad || !b.unidad);
function cambioDe(clave, a, b, hora) {
  const cifra = otraCifra(a, b), color = a.rango !== b.rango;
  return cifra || color ? { ...b, clave, antes: cifra ? a.dice : '', unidadAntes: a.unidad, rangoAntes: a.rango, rojo: b.rango === 3 && a.rango !== 3, hora } : null;
}
/** El color de un tema sale de sus números: si uno de ellos ya lo explica, el tema no se repite. */
const sinRepetir = (son) => son.filter((x) => x.tipo !== 'tema' || !son.some((y) => y.tipo === 'numero' && y.tema === x.tema && y.rango !== y.rangoAntes));
/** Lo que cambió entre dos fotos. Lo que no estaba en la primera no es un cambio: no se sabe cómo estaba. */
export const compara = (antes, ahora, hora) => sinRepetir([...ahora].map(([clave, b]) => antes.has(clave) && cambioDe(clave, antes.get(clave), b, hora)).filter(Boolean));

/** Si ahora se cuenta otra cosa (departamentos y no provincias), lo que decía antes ya no se compara; su cambio de color, sí. */
const siCuentaLoMismo = (x, b) => (x.antes && x.unidadAntes && b?.unidad && x.unidadAntes !== b.unidad ? { ...x, dice: b.dice, unidad: b.unidad, antes: '' } : x);
/** Suma lo de esta vuelta a lo que nadie vio todavía. Lo que ya no se lee se olvida; lo que volvió a como estaba, también; y un rojo que dejó de serlo ya no es un rojo nuevo. */
export function junta(pendientes, nuevas, ahora) {
  const son = new Map(pendientes.map((x) => [x.clave, siCuentaLoMismo(x, ahora.get(x.clave))]));
  for (const x of nuevas) {
    const era = son.get(x.clave);
    son.set(x.clave, era ? { ...x, antes: era.antes || x.antes, unidadAntes: era.antes ? era.unidadAntes : x.unidadAntes, rangoAntes: era.rangoAntes, rojo: x.rojo || era.rojo } : x);
  }
  return [...son.values()].filter((x) => ahora.has(x.clave)).map((x) => ({ ...x, rojo: x.rojo && ahora.get(x.clave).rango === 3 }))
    .filter((x) => x.antes !== '' && x.antes !== x.dice || x.rango !== x.rangoAntes);
}

/** Un rojo nuevo primero, después lo que empeoró de color y después lo más reciente. */
const peso = (x) => (x.rojo ? 2 : (x.rango ?? -1) > (x.rangoAntes ?? -1) && x.rango > 0 ? 1 : 0);
export const enOrdenDePeso = (son) => [...son].sort((a, b) => peso(b) - peso(a) || b.hora - a.hora);
export const esFresca = (x, ahora) => ahora - x.hora < FRESCA;
/** Los que se mueven en esta vuelta: pocos, los de más peso, y ninguno que cuente muertes. */
export const seMueven = (nuevas) => enOrdenDePeso(nuevas.filter((x) => !x.sobrio)).slice(0, TOPE);

const color = (rango) => (rango === null ? 'sin color' : rango ? PALABRA[rango].toLowerCase() : 'verde');
/** «24, antes decía 23; pasó de naranja a rojo». */
export const diceCambio = (x) => [x.dice && (x.antes ? `${x.dice}, antes decía ${x.antes}` : x.dice), x.rango !== x.rangoAntes && `pasó de ${color(x.rangoAntes)} a ${color(x.rango)}`].filter(Boolean).join('; ');

// --- El repaso al abrir -----------------------------------------------------------------------------------------------------

/** Lo que cada fuente cambió desde su lectura anterior, según sus propios datos: lo que empeoró, primero. Sin lectura anterior no hay nada que decir. */
export function repaso(temas, ahora) {
  const son = temas.flatMap((t) => t.numeros.map((x) => ({ x, tema: t.id, g: x.hay && !x.viejo ? giro(x.cambio, ahora) : null }))).filter(({ g }) => g && g.tono !== 'igual');
  return son.sort((a, b) => (b.g.tono === 'peor') - (a.g.tono === 'peor') || (rangoDe(b.x) ?? -1) - (rangoDe(a.x) ?? -1))
    .map(({ x, tema, g }) => ({ clave: `numero:${x.id}`, tipo: 'numero', id: x.id, tema, nombre: nombreDe(x, tema), texto: `${x.grande}. ${g.dice}` }));
}

// --- El mapa ----------------------------------------------------------------------------------------------------------------

/** Lo que se ve de un departamento: su tono y, al juntar temas, también la intensidad escrita encima. Una tasa que se mueve un poco dentro de su tramo no es una novedad. */
const seVe = (capa, v) => ({ tono: `${tinta(v)}${capa.niveles === 'temas' && v ? ` ${v.valor}` : ''}`, alto: v?.valor ?? v?.rango ?? -1 });
/** Lo que se ve de cada departamento en la capa que se mira. ``clave`` cambia con la capa, con lo que se cuenta, con «Por habitante»
 * y cuando llega su primer dato: entonces no hay con qué comparar. Uno que la capa no trae se dibuja con la trama, y que se quede sin dato, o que vuelva, también se ve. */
export const tonos = ({ capa, activos }) => ({ clave: `${capa.id}:${capa.porCasos ? 'casos' : ''}:${capa.falta || !capa.deptos.size ? 'falta' : ''}:${activos.join()}`, son: new Map(Object.keys(DEP_NAMES).map((codigo) => [codigo, seVe(capa, capa.deptos.get(codigo))])) });
/** Los departamentos que se ven distintos, los más altos primero. */
export function otroTono(antes, ahora) {
  if (!antes || antes.clave !== ahora.clave) return [];
  return [...ahora.son].filter(([codigo, t]) => antes.son.get(codigo).tono !== t.tono).sort(([, a], [, b]) => b.alto - a.alto).map(([codigo]) => codigo);
}
