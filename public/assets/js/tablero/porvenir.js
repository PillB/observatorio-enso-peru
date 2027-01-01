// «Lo que viene» en los mismos cinco temas que «Cómo amaneció»: qué puede pasar, dónde y qué día. Funciones puras, sin HTML.
// Todo número sale de un modelo o de una lista ya publicada, y lleva el suyo. Lo que nadie pronostica no se inventa.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { corregida } from './acierto.js';
import { enumera, PALABRA } from './modelo1.js';
import { banda, corridaDe, creibles, FUERTE, lluvia, porciento, queLeFalta } from './modelo2.js';
import { TEMAS } from './temas.js';
import { diaLima, diaSemana, fechaCorta, ms, rangoDeDias, sumaDias } from './tiempo.js';

/** Desde qué probabilidad se cuenta una ciudad y desde cuál el tema no puede ir en verde. Corregida, casi nunca pasa de 50 %: con el corte de
 * 60 % el número sería siempre cero y parecería calma. Se cuenta desde 40 %, que es lo alto para verificacion.py, y el nombre lo dice. El
 * verde se quita desde 20 %, porque lo que el modelo da como 60 % sale corregido en 26 %: la luz no queda menos cauta que antes. */
const SIN_CORREGIR = { cuenta: 0.6, alerta: 0.6, que: 'ciudades con lluvia fuerte probable' };
const CORREGIDA = { cuenta: 0.4, alerta: 0.2, que: 'ciudades con 40 % o más de lluvia fuerte' };
/** Hasta dónde se mira para decidir: hoy y los tres días que siguen. Es lo que dicen los números y el mapa al entrar. */
const CERCA = 3;
export const JUNTOS = 'cerca';
const SEMANA = 'semana';
const SIN_PELIGRO = 'sin peligro previsto';
const LLENAS = 85;

const dep = (codigo) => codigo.slice(0, 2);
const mayor = (lista, de) => lista.reduce((a, b) => (a === null || de(b) > de(a) ? b : a), null);
const elDia = (dia, hoy) => (dia === hoy ? 'hoy' : `el ${diaSemana(dia)}`);

// --- Las capas del mapa ------------------------------------------------------------------------------------------------

/** ``fuente``: la corrida que la da. ``publica``: cuántos días trae entera, los mismos que lee pro_senamhi.py. ``niveles``: 'oficial' (los pone el SENAMHI para su modelo) o los tramos de una cuenta. */
export const PREVISTAS = {
  'lluvia-viene': { tema: 'inundacion', titulo: 'Lluvia fuerte', fuente: 'ecmwf-ens', quien: 'ECMWF', niveles: [5, 20, 40, 60], unidad: '% de probabilidad de más de 20 mm en un día' },
  'rios-viene': { tema: 'inundacion', titulo: 'Crecida de ríos', fuente: 'senamhi-sonics', quien: 'SENAMHI', publica: 7, peligro: 'inundacion_fluvial', niveles: 'oficial' },
  'masa-viene': { tema: 'huaicos', titulo: 'Deslizamientos', fuente: 'senamhi-silvia', quien: 'SENAMHI', publica: 3, peligro: 'movimiento_masa', niveles: 'oficial' },
  'dengue-viene': { tema: 'enfermedades', titulo: 'Dengue', quien: 'Pronóstico de este observatorio', niveles: [1, 5, 10, 20], unidad: 'Distritos donde puede empezar un brote' },
};
const tramoDe = (cortes, v) => cortes.filter((c) => v >= c).length;

/** Los niveles de un modelo del SENAMHI por departamento y día, desde hoy: [{codigo, dia, rango}]. */
function nivelesDe(doc, peligro, hoy) {
  return creibles(doc).filter((x) => x.peligro === peligro && x.clase === 'modelo_oficial' && x.nivel && x.dia >= hoy).map((x) => ({ codigo: dep(x.ambito.codigo), dia: x.dia, rango: x.nivel.rango }));
}
/** Los días que se pueden pedir de una capa: los que trae, hasta el séptimo, y la semana que sigue solo para la lluvia. */
function diasDe(id, { tabla, niveles, hoy }) {
  if (id === 'dengue-viene') return [];
  const dias = id === 'lluvia-viene' ? [...new Set(tabla.flatMap((z) => z.dias.filter(Boolean).map((c) => c.x.dia)))] : [...new Set(niveles[id].map((x) => x.dia))];
  return dias.filter((d) => d <= sumaDias(hoy, 7)).sort();
}
const enPlazo = (dia, pedido, hoy) => (pedido === JUNTOS ? dia <= sumaDias(hoy, CERCA) : dia === pedido);

/** La lluvia por departamento: su ciudad con más probabilidad. Son 35 ciudades, y no todo el departamento. */
function deLluvia({ tabla, hoy }, pedido) {
  const deptos = new Map();
  for (const z of tabla) {
    const c = mayor(z.dias.filter((x) => x && x.fuerte !== null && enPlazo(x.x.dia, pedido, hoy)), (x) => x.fuerte);
    if (!c || (deptos.get(dep(z.codigo))?.p ?? -1) >= c.fuerte) continue;
    deptos.set(dep(z.codigo), { p: c.fuerte, tramo: banda(c.fuerte), valor: Math.round(c.fuerte * 100), donde: `en ${z.nombre} ${elDia(c.x.dia, hoy)}`, dice: `${porciento(c.fuerte)} en ${z.nombre} ${elDia(c.x.dia, hoy)}` });
  }
  return deptos;
}
function deSemana({ tabla }) {
  const deptos = new Map();
  for (const z of tabla.filter((x) => x.semana)) {
    const p = Math.max(...z.lejos.flatMap((x) => x.probabilidades.filter((q) => q.evento === FUERTE).map((q) => q.p)));
    if ((deptos.get(dep(z.codigo))?.p ?? -1) < p) deptos.set(dep(z.codigo), { p, tramo: banda(p), valor: Math.round(p * 100), donde: `en ${z.nombre}, en el día más probable`, dice: `${porciento(p)} en ${z.nombre}, en el día más probable` });
  }
  return deptos;
}
/** El peor nivel de cada departamento en el plazo y el primer día en que llega. */
const deNivel = (id) => ({ niveles, hoy }, pedido) => {
  const deptos = new Map();
  for (const x of niveles[id].filter((y) => enPlazo(y.dia, pedido, hoy)).sort((a, b) => a.dia.localeCompare(b.dia))) {
    if ((deptos.get(x.codigo)?.rango ?? -1) < x.rango) deptos.set(x.codigo, { rango: x.rango, donde: x.rango ? elDia(x.dia, hoy) : SIN_PELIGRO, dice: x.rango ? `${PALABRA[x.rango].toLowerCase()} ${elDia(x.dia, hoy)}` : SIN_PELIGRO });
  }
  return deptos;
};
/** Los distritos de las dos listas del pronóstico de dengue. Un departamento sin ninguno sí se miró: es cero y no «sin dato». */
function deDengue({ dengue }) {
  if (!dengue) return new Map();
  const cuenta = (codigos, c) => codigos.filter((x) => dep(x) === c).length;
  return new Map(Object.keys(DEP_NAMES).map((c) => {
    const entra = cuenta(dengue.entra.codigos, c), alto = cuenta(dengue.alto.codigos, c);
    return [c, { tramo: tramoDe(PREVISTAS['dengue-viene'].niveles, entra), valor: entra, alto, donde: `${entra === 1 ? 'distrito' : 'distritos'} donde puede empezar; ${fmtNumber(alto)} entre los de más casos`, dice: `${fmtNumber(entra)} donde puede empezar; ${fmtNumber(alto)} entre los de más casos` }];
  }));
}
const LEE = { 'lluvia-viene': (x, pedido) => (pedido === SEMANA ? deSemana(x) : deLluvia(x, pedido)), 'rios-viene': deNivel('rios-viene'), 'masa-viene': deNivel('masa-viene'), 'dengue-viene': deDengue };

/** Qué reparo lleva un modelo: si le faltan días, si se atrasó o de cuándo es. Un pronóstico de hace días se lee distinto. */
function tarde(doc, fuente, ahora) {
  const c = fuente && corridaDe(doc, fuente, ahora);
  return c?.vieja ? queLeFalta(doc, [fuente], ahora) || `modelo del ${fechaCorta(diaLima(ms(c.corrida)))}` : '';
}

/** Todo lo que se lee una vez: la tabla de ciudades, los dos modelos del SENAMHI y las listas de dengue si su periodo no terminó. */
export function leeLoQueViene(docs, dengue, ahora) {
  const hoy = diaLima(ahora), doc = docs.prospectiva;
  return { doc, hoy, ahora, tabla: lluvia(docs, ahora), dengue: dengue && dengue.periodo?.hasta >= hoy ? dengue : null,
    niveles: { 'rios-viene': nivelesDe(doc, 'inundacion_fluvial', hoy), 'masa-viene': nivelesDe(doc, 'movimiento_masa', hoy) } };
}

/** Los días 8 a 14 del pronóstico, con su fecha: «Días 8 a 14» junto a «mié 6» se leía como del 8 al 14 de enero, y eran del 7 al 13. Sale de
 * los días que llegaron: con la corrida de ayer, el último no está. */
export function laSemana(zonas, hoy) {
  const hay = zonas.flatMap((z) => (z.lejos || []).map((x) => x.dia)).sort();
  return rangoDeDias({ desde: hay[0] || sumaDias(hoy, 8), hasta: hay.at(-1) || sumaDias(hoy, 14) });
}
const rotulo = (dia, hoy) => (dia === hoy ? 'Hoy' : diaSemana(dia));
/** Los botones de día. Con un solo día no hay qué elegir. ``semana``: su rótulo, si la capa la trae. */
function botones(dias, semana, hoy) {
  if (dias.length < 2) return [];
  const hasta = dias.findLast((d) => enPlazo(d, JUNTOS, hoy));
  return [...(hasta ? [[JUNTOS, `Hasta el ${diaSemana(hasta)}`]] : []), ...dias.map((d) => [d, rotulo(d, hoy)]), ...(semana ? [[SEMANA, semana]] : [])];
}
const plazoDengue = ({ dengue }) => (dengue ? `Del ${fechaCorta(dengue.periodo.desde)} al ${fechaCorta(dengue.periodo.hasta)}` : '');
/** El día que se muestra y, si de los cercanos no llegó ninguno, el primero que sí. */
function queDia(pedido, dias, semana, hoy) {
  const lejano = dias.length && !dias.some((d) => enPlazo(d, JUNTOS, hoy)) ? dias[0] : '', vale = dias.includes(pedido) || (pedido === SEMANA && semana);
  return { lejano, vale: vale ? pedido : lejano || JUNTOS };
}
const delDia = (pedido, hoy, semana) => (pedido === SEMANA ? `del ${semana}` : pedido === hoy ? 'de hoy' : `del ${diaSemana(pedido)}`);
/** El día que se pidió y esta capa no trae: «sin dato del dom 10». Se muestran los cercanos, pero callarlo haría creer que son los de ese día. */
const sinEse = (pedido, vale, dias, hoy, semana) => (!dias.length || [vale, JUNTOS].includes(pedido) ? '' : `sin dato ${delDia(pedido, hoy, semana)}`);
const plazoDe = (id, leido, dias) => (id === 'dengue-viene' ? plazoDengue(leido) : dias.length === 1 ? `Solo ${elDia(dias[0], leido.hoy)}` : '');
/** Los días que un modelo debió traer para lo que se pide. Vacío si no hay ficha de su corrida o si llegó atrasada o con error: no se sabe qué falta. */
function esperados({ doc, hoy, ahora }, { fuente, publica }, pedido) {
  const c = corridaDe(doc, fuente, ahora);
  if (!c || c.vieja) return [];
  const ultimo = sumaDias(diaLima(ms(c.corrida)), publica - 1);
  return pedido === JUNTOS ? Array.from({ length: CERCA + 1 }, (_, k) => sumaDias(hoy, k)).filter((d) => d <= ultimo) : [pedido];
}
const EN_LO_LEIDO = 'sin peligro en los días leídos';
/** Un departamento está en verde si llegó cada día que se esperaba. Si falta uno, el peor nivel puede ser ese: el mapa lo pinta sin dato y lo dice. Lo que
 * sí llegó en amarillo, naranja o rojo se queda. */
function conReparo(deptos, capa, leido, pedido) {
  if (capa.niveles !== 'oficial') return deptos;
  const dias = esperados(leido, capa, pedido), hay = new Set(leido.niveles[capa.id].map((x) => `${x.codigo} ${x.dia}`));
  const entero = (c) => dias.length > 0 && dias.every((d) => hay.has(`${c} ${d}`));
  return new Map([...deptos].map(([c, v]) => [c, v.rango > 0 || entero(c) ? v : { ...v, aMedias: true, donde: EN_LO_LEIDO, dice: EN_LO_LEIDO }]));
}
/** Una capa en un plazo. Si se pide un día que esa capa no trae, da los días cercanos: cambiar de capa no puede dejar el mapa vacío. Si lo
 * primero que trae ya es del quinto día en adelante, muestra ese día y lo dice (``lejano``): no es que el pronóstico no llegó. */
export function capaPrevista(id, pedido, leido) {
  const { hoy, doc, ahora } = leido, capa = { id, ...PREVISTAS[id] }, dias = diasDe(id, leido), rotuloSemana = laSemana(leido.tabla, hoy), semana = id === 'lluvia-viene' && leido.tabla.some((z) => z.semana) && rotuloSemana;
  const { lejano, vale } = queDia(pedido, dias, semana, hoy), reparo = tarde(doc, capa.fuente, ahora), deptos = conReparo(LEE[id](leido, vale), capa, leido, vale);
  return { ...capa, deptos, finos: new Map(), corte: 'departamento', falta: !deptos.size, pedido: vale, cifras: capa.niveles !== 'oficial', tarde: reparo,
    lejano: lejano && elDia(lejano, hoy), sinEse: sinEse(pedido, vale, dias, hoy, rotuloSemana), seVe: vale === JUNTOS ? cubre(dias, hoy) : elDia(vale, hoy), dias: botones(dias, semana, hoy), periodo: plazoDe(id, leido, dias) };
}
/** Los departamentos de una capa, del peor al menor, sin los que están en cero. */
export const enOrdenDe = (capa) => [...capa.deptos].map(([codigo, v]) => ({ codigo, nombre: DEP_NAMES[codigo], ...v }))
  .filter((x) => (x.rango ?? x.tramo) > 0).sort((a, b) => (b.rango ?? b.p ?? b.valor) - (a.rango ?? a.p ?? a.valor) || (b.alto ?? 0) - (a.alto ?? 0) || a.nombre.localeCompare(b.nombre, 'es'));

// --- Los números de cada tema -------------------------------------------------------------------------------------------

const falta = (id, que, capa = '') => ({ id, que, capa, grande: 's/d', hay: false, extra: 'No llegó su pronóstico' });
/** De los días cercanos no llegó nada, pero de más adelante sí. */
const sinCerca = (id, que, capa, leido) => { const { lejano } = capaPrevista(capa, JUNTOS, leido), nada = falta(id, que, capa); return lejano ? { ...nada, extra: `Solo llegó desde ${lejano}` } : nada; };
const juntos = (...partes) => partes.filter(Boolean).join(' · ');

/** Quién lo proyecta y para cuándo, en un renglón: es lo que la sala muestra debajo de cada número. */
const QUIEN = { 'lluvia-viene': 'ECMWF', 'rios-viene': 'SENAMHI', 'masa-viene': 'SENAMHI', 'dengue-viene': 'propia' };
const deLejos = (capa, cuando, tarde = '') => [`Proy. ${QUIEN[capa]}`, cuando.replace(/\bel /, ''), REPARO.reduce((x, [largo, corto]) => x.replace(largo, corto), tarde)].filter(Boolean).join(', ');
const REPARO = [[/^modelo atrasado.*/, 'atrasado'], [/^faltan días.*/, 'faltan días'], [/^modelo /, '']];
const enCorto = ({ periodo: p }) => `${fechaCorta(p.desde)}–${fechaCorta(p.hasta)}`;

/** Si la lluvia llegó y ninguna de sus cifras puede ser cierta, no es lo mismo que «no llegó». */
const conMotivo = (x, doc) => (doc?.pronosticos?.some((y) => y.peligro === 'lluvia') && !creibles(doc).some((y) => y.peligro === 'lluvia') ? { ...x, extra: 'Su pronóstico llegó con cifras imposibles' } : x);
function ciudades(leido) {
  const { tabla, hoy, doc, ahora } = leido;
  const corte = corregida(doc) ? CORREGIDA : SIN_CORREGIR, id = 'ciudades-lluvia', { que } = corte, capa = 'lluvia-viene';
  const con = tabla.map((z) => ({ nombre: z.nombre, c: mayor(z.dias.slice(0, CERCA + 1).filter((x) => x && x.fuerte !== null), (x) => x.fuerte) })).filter((x) => x.c);
  if (!con.length) return conMotivo(sinCerca(id, que, capa, leido), doc);
  const plazo = cubre(tabla.flatMap((z) => z.dias.filter((x) => x && x.fuerte !== null).map((x) => x.x.dia)), hoy);
  const alta = mayor(con, (x) => x.c.fuerte), n = con.filter((x) => x.c.fuerte >= corte.cuenta).length;
  return { id, que, capa, hay: true, alerta: alta.c.fuerte >= corte.alerta, grande: fmtNumber(n), sala: deLejos(capa, plazo, tarde(doc, 'ecmwf-ens', ahora)), extra: juntos(`de ${fmtNumber(con.length)}, ${plazo}; la más alta, ${alta.nombre}: ${porciento(alta.c.fuerte)} ${elDia(alta.c.x.dia, hoy)}`, tarde(doc, 'ecmwf-ens', ahora)) };
}
const hastaEl = (hoy) => `hasta el ${diaSemana(sumaDias(hoy, CERCA))}`;

/** Cuántos están en el nivel más alto, si el número no los cuenta ya: «; 10 en naranja». Sin esto, un «0 en rojo» con luz ámbar no se entiende. */
function enElPeor(rangos, peor, desde) {
  const son = rangos.filter((r) => r === peor).length;
  return peor > 0 && peor !== desde ? `; ${fmtNumber(son)} en ${PALABRA[peor].toLowerCase()}` : '';
}
/** Verde es que se leyó todo el país, cada día que el modelo publica y a su hora. */
const entero = ({ deptos }) => deptos.size === Object.keys(DEP_NAMES).length && ![...deptos.values()].some((v) => v.aMedias);
/** ``desde``: el nivel que se cuenta. La luz (``rango``) es la del peor departamento, lo cuente o no el número. En cero y a medias no lleva ninguna. */
function departamentos(leido, id, capa, que, desde) {
  const c = capaPrevista(capa, JUNTOS, leido), rangos = [...c.deptos.values()].map((v) => v.rango), peor = Math.max(0, ...rangos);
  if (c.falta || c.lejano) return sinCerca(id, que, capa, leido);
  const plazo = cubre(leido.niveles[capa].map((x) => x.dia), leido.hoy), aMedias = peor === 0 && !entero(c);
  return { id, que, capa, hay: true, grande: fmtNumber(rangos.filter((r) => r >= desde).length), rango: aMedias ? null : peor, sala: deLejos(capa, plazo, c.tarde), extra: juntos(`de ${fmtNumber(rangos.length)}, ${plazo}${enElPeor(rangos, peor, desde)}${aMedias ? '; solo en los días leídos' : ''}`, c.tarde) };
}

/** Qué días cercanos trae de verdad un modelo: «hasta el lun», «solo el mié» o «con 3 de los 4 días». Un día que falta no es un día sin peligro. */
export function cubre(dias, hoy) {
  const son = [...new Set(dias)].filter((d) => enPlazo(d, JUNTOS, hoy)).sort(), ultimo = son.at(-1);
  if (!son.length) return '';
  if (son.length === 1) return `solo ${elDia(ultimo, hoy)}`;
  return son[0] === hoy && ultimo === sumaDias(hoy, son.length - 1) ? `hasta ${elDia(ultimo, hoy)}` : `con ${son.length} de los ${CERCA + 1} días ${hastaEl(hoy)}`;
}
/** [día, cuánto] del día en que más queda junto a un río en rojo; ``[null, 0]`` si ninguno. */
function peorDia(suyos) {
  const dias = new Map();
  for (const e of suyos.filter((x) => x.nivelMinimo === 3)) dias.set(e.dia, (dias.get(e.dia) || 0) + e.cantidad);
  return mayor([...dias], ([, v]) => v) || [null, 0];
}
/** De qué ríos en rojo no llegó lo expuesto en rojo: el día, si falta entero, o el departamento. pro_senamhi.py saca el rojo de esas mismas filas, así que un
 * departamento en rojo sin ninguna fila en rojo es una lista que falta, y no un cero. Una en naranja no prueba que la otra llegó. */
function sinLista({ niveles, hoy }, lista) {
  const con = new Set(lista.filter((x) => x.nivelMinimo === 3).flatMap((x) => [x.dia, `${dep(x.ambito.codigo)} ${x.dia}`])), rojos = niveles['rios-viene'].filter((x) => x.rango === 3 && enPlazo(x.dia, JUNTOS, hoy));
  const dias = rojos.filter((x) => !con.has(x.dia)).map((x) => x.dia).sort(), deptos = rojos.filter((x) => con.has(x.dia) && !con.has(`${x.codigo} ${x.dia}`)).map((x) => DEP_NAMES[x.codigo]);
  return [...new Set([...dias.map((d) => elDia(d, hoy)), ...deptos])];
}
/** Cuándo es lo más alto y, si a un río en rojo le falta su lista, que es «al menos» y cuál falta. ``luego``: [día, cuánto] de un día más lejano con más. */
function cuandoExpuesto(dia, plazo, faltan, hoy, luego) {
  const sube = luego && `; ${elDia(luego[0], hoy)} sube a ${fmtNumber(Math.round(luego[1]))}`;
  if (!dia) return `${plazo}${sube || ''}`;
  return faltan.length ? `al menos, ${elDia(dia, hoy)}; falta la lista de ${enumera(faltan, 3)}`.replace('de el ', 'del ') : `${elDia(dia, hoy)}${sube || ', el peor día'}`;
}
/** Lo que queda junto a ríos en rojo, el día en que más queda. Se suma por día y no entre días: es la misma posta. */
function expuesto(leido, id, cual, que) {
  const { doc, hoy, ahora, niveles } = leido, capa = 'rios-viene';
  const todos = (doc?.expuestos || []).filter((x) => x.dia >= hoy), lista = todos.filter((x) => enPlazo(x.dia, JUNTOS, hoy)), suyos = lista.filter((x) => x.que === cual);
  const plazo = cubre([...suyos, ...niveles[capa]].map((x) => x.dia), hoy);
  if (!plazo) return sinCerca(id, que, capa, leido);
  const [dia, cuantos] = peorDia(suyos), lejos = peorDia(todos.filter((x) => x.que === cual)), luego = lejos[1] > cuantos ? lejos : null, faltan = sinLista(leido, lista), reparo = tarde(doc, 'senamhi-sonics', ahora);
  if (faltan.length && !dia) return { ...falta(id, que, capa), extra: 'No llegó la lista de lo expuesto' };
  const cuando = `${faltan.length ? 'al menos, ' : ''}${dia ? elDia(dia, hoy) : plazo}`;
  return { id, que, capa, hay: true, grande: fmtNumber(Math.round(cuantos)), sala: deLejos(capa, cuando, reparo), extra: juntos(cuandoExpuesto(dia, plazo, faltan, hoy, luego), reparo) };
}

const periodoDe = ({ periodo: p }) => `del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}`;
function brotes({ dengue }) {
  const id = 'dengue-brotes', que = 'distritos donde puede empezar un brote de dengue', capa = 'dengue-viene';
  return dengue ? { id, que, capa, hay: true, grande: fmtNumber(dengue.entra.total), lejos: 'distritos con posible brote de dengue', sala: deLejos(capa, enCorto(dengue)), extra: periodoDe(dengue) } : falta(id, que, capa);
}
/** Dónde se concentra lo que más pesará: el departamento con más distritos entre los de más casos esperados. */
function concentra({ dengue }) {
  if (!dengue) return null;
  const cuenta = new Map();
  for (const c of dengue.alto.codigos) cuenta.set(dep(c), (cuenta.get(dep(c)) || 0) + 1);
  const peor = mayor([...cuenta], ([, v]) => v);
  return peor && { id: 'dengue-alto', capa: 'dengue-viene', hay: true, grande: fmtNumber(peor[1]), que: `de los ${fmtNumber(dengue.alto.codigos.length)} distritos con más casos esperados están en ${DEP_NAMES[peor[0]]}`, lejos: `de ${fmtNumber(dengue.alto.codigos.length)} distritos con más dengue, en ${DEP_NAMES[peor[0]]}`, sala: deLejos('dengue-viene', enCorto(dengue)), extra: periodoDe(dengue) };
}
/** Los departamentos donde se espera dengue, con sus camas de hoy, y los que no las tienen. El dato de otro departamento no dice nada de estos. */
function camasDonde(dengue, camas) {
  const con = [...new Set([...dengue.alto.codigos, ...dengue.entra.codigos].map(dep))], leidos = con.map((c) => [DEP_NAMES[c], camas.deptos.get(c)]).filter(([, v]) => v?.deHoy);
  const hay = new Set(leidos.map(([nombre]) => nombre));
  return { leidos, faltan: con.map((c) => DEP_NAMES[c]).filter((nombre) => !hay.has(nombre)) };
}
const queFalta = (faltan) => (faltan.length ? `falta la ocupación de ${faltan.length > 3 ? `${fmtNumber(faltan.length)} departamentos` : enumera(faltan, 3)}` : '');
/** Donde las camas para dengue ya están casi llenas y el pronóstico pone más casos. Cruza lo de hoy con lo que viene: no predice camas. */
function sinHolgura({ dengue }, camas) {
  const que = `departamentos con más dengue por venir y ${LLENAS}\u00a0% o más de sus camas para dengue ocupadas`, nada = { ...falta('sin-holgura', que, 'dengue-viene'), lejos: 'dep. con más dengue y camas casi llenas' };
  if (!dengue || !camas || camas.falta) return nada;
  const { leidos, faltan } = camasDonde(dengue, camas);
  if (faltan.length && !leidos.length) return { ...nada, extra: queFalta(faltan) };
  const son = leidos.filter(([, v]) => v.valor >= LLENAS).sort((a, b) => b[1].valor - a[1].valor), dicho = son.length ? enumera(son.map(([nombre]) => nombre), 3) : `de ${fmtNumber(leidos.length)} con dato`;
  return { ...nada, hay: true, grande: fmtNumber(son.length), sala: deLejos('dengue-viene', enCorto(dengue), faltan.length ? `faltan ${fmtNumber(faltan.length)} dep.` : ''), extra: juntos(faltan.length && son.length ? `al menos: ${dicho}` : dicho, queFalta(faltan), periodoDe(dengue)) };
}

/** Una emergencia de suministro que ya tiene fecha: «Suministro de electricidad en emergencia, 034-2026-EM (rige del 01/01/2027 al …)». */
function emergencias(filas, hoy) {
  const son = filas.flatMap((f) => f.lista).filter((i) => ['emergencia-suministro', 'emergencia-anunciada'].includes(i.familia) && i.estado === 'vigente').map((i) => {
    const [, d, m, a] = /rige del (\d\d)\/(\d\d)\/(\d{4})/.exec(i.nombre) || [];
    return a && `${a}-${m}-${d}` > hoy ? { titulo: i.nombre.split(',')[0], texto: `desde el ${fechaCorta(`${a}-${m}-${d}`)}` } : null;
  }).filter(Boolean);
  return [...new Map(son.map((x) => [x.titulo, x])).values()];
}

/** Un departamento cuenta por un solo lugar, y un deslizamiento pide una de cada diez cuencas: sin decirlo, los dos números parecen lo mismo. */
const RIOS_EN_ROJO = 'departamentos con al menos un centro de salud o una vía junto a un río en rojo';

const NUMEROS = {
  enfermedades: (l) => [brotes(l), concentra(l)],
  inundacion: (l) => [ciudades(l), { ...departamentos(l, 'rios-rojo', 'rios-viene', RIOS_EN_ROJO, 3), lejos: 'departamentos con ríos en rojo' }],
  huaicos: (l) => [departamentos(l, 'deslizamientos', 'masa-viene', 'departamentos con deslizamientos en naranja o rojo', 2)],
  servicios: (l) => [expuesto(l, 'km-vias', 'km_vias', 'km de vía nacional junto a ríos en rojo')],
  sanitario: (l, camas) => [expuesto(l, 'centros-salud', 'establecimientos_salud', 'centros de salud junto a ríos en rojo'), sinHolgura(l, camas)],
};

const SOLO = { ciudades: 'ciudad', departamentos: 'departamento', distritos: 'distrito', centros: 'centro' };
/** «1 departamento con ríos en rojo», y no «1 departamentos». */
const deUno = (que) => que.replace(/^(ciudades|departamentos|distritos|centros)\b/, (y) => SOLO[y]).replace(' están en ', ' está en ');
const enUno = (x) => (x.grande === '1' ? { ...x, que: deUno(x.que), ...(x.lejos && { lejos: deUno(x.lejos) }) } : x);

/** La luz del tema: el peor nivel de su modelo oficial. En verde pero con lluvia fuerte probable no lleva ninguna: diría «Sin peligro» junto a un 49 %. */
function luzPrevista(numeros) {
  const rango = Math.max(...numeros.map((x) => x.rango ?? -1));
  return rango < 0 || (rango === 0 && numeros.some((x) => x.alerta)) ? null : rango;
}
/** Los cinco temas con lo que se espera de cada uno. ``camas``: la capa de camas para dengue de hoy; ``filas``: las de modelo1.js. */
export function temasPrevistos(leido, { camas = null, filas = [] } = {}) {
  return TEMAS.map(({ id, titulo }) => {
    const numeros = NUMEROS[id](leido, camas).filter(Boolean).map(enUno);
    return { id, titulo, numeros, rango: luzPrevista(numeros), mas: id === 'servicios' ? emergencias(filas, leido.hoy) : [] };
  });
}

/** Todo lo de un departamento: sus ciudades día por día y cada capa en los días cercanos. ``pedido``: el día elegido en el mapa; las capas que lo traen
 * lo dicen aparte en ``elegido``, porque puede estar más allá de los días cercanos. */
export function delDepartamento(codigo, leido, pedido = JUNTOS) {
  const uno = (id) => {
    const capa = capaPrevista(id, JUNTOS, leido), otra = capaPrevista(id, pedido, leido);
    return { capa, v: capa.deptos.get(codigo) || null, elegido: pedido === JUNTOS || otra.pedido !== pedido ? null : { capa: otra, v: otra.deptos.get(codigo) || null, cuando: otra.dias.find(([d]) => d === otra.pedido)?.[1] || (pedido === SEMANA ? laSemana(leido.tabla, leido.hoy) : diaSemana(pedido)) } };
  };
  return { ciudades: leido.tabla.filter((z) => dep(z.codigo) === codigo), capas: Object.keys(PREVISTAS).map(uno) };
}
