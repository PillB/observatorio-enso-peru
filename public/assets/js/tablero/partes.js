// Los dos temas que juntan cosas distintas van en bloques con su nombre: la lluvia y los ríos en «Inundación»; lo que se proyecta y lo que ya
// dañó en «Movimiento en masa». Solo reparte lo que ya trae el tema (temas.js): no cuenta nada de nuevo. Funciones puras, sin HTML.
//
// Definiciones: Manual para la evaluación de riesgos del CENEPRED (EVAR). Pluvial: la lluvia se acumula donde cae. Fluvial: el agua sale del río.
// Un huaico es un flujo de detritos, y el manual lo pone entre los movimientos en masa: por eso el aviso de activación de quebradas no va en ninguna
// de las dos inundaciones.
import { colorDe } from './color-tema.js';
import { medidaDe } from './medidas.js';
import { deLejos, nivelDe } from './temas.js';

const filaDe = (t, id) => (t.filas || []).some((f) => f.id === id && f.lista.length > 0);
const DEL_COEN = ['danos-huaicos', 'victimas-huaicos'];
/** ``numeros`` y ``filas``: lo que va en cada bloque, cada cosa en uno solo; ``capas`` y ``previstas``: las suyas en los dos mapas; ``quien``: de
 * quién sale, en la tarjeta; ``nota``: qué es y qué no, al abrir el tema. */
export const PARTES = {
  inundacion: [
    { id: 'pluvial', titulo: 'Pluvial', quien: 'lluvia', numeros: ['lluvia'], filas: ['lluvia'], capas: ['lluvia-gente', 'lluvia', 'lluvia-medida'], previstas: ['lluvia-viene'],
      nota: 'Solo lluvia: los avisos del SENAMHI y lo que midieron sus estaciones de lluvia.' },
    { id: 'fluvial', titulo: 'Fluvial', quien: 'ríos y desbordes', numeros: ['rios'], filas: ['rios'], capas: ['rios'], previstas: ['rios-viene'],
      nota: 'Solo ríos y embalses: cuánto se acerca cada río a su nivel de desborde. Una estación en rojo no confirma que el río se haya salido.' },
  ],
  huaicos: [
    { id: 'proyeccion', titulo: 'Proyección', quien: 'SENAMHI, INAIGEM', sin: { INAIGEM: (t) => !filaDe(t, 'lagunas') }, numeros: ['quebradas', 'lagunas'], filas: ['quebradas', 'lagunas'], capas: ['quebradas-gente', 'quebradas', 'lagunas'], previstas: ['masa-viene'],
      nota: 'Lo que dicen las entidades técnico-científicas: el aviso de activación de quebradas del SENAMHI y el semáforo de lagunas glaciares del INAIGEM, que es una medición. No dice que ya haya caído un huaico. Para este tema el Tablero todavía no lee al INGEMMET, al CENEPRED ni al IGP.' },
    { id: 'danos', titulo: 'Daños', quien: 'COEN-INDECI, MTC', sin: { 'COEN-INDECI': (t) => ![...t.numeros, ...(t.despues || [])].some((x) => DEL_COEN.includes(x.id)) }, numeros: ['huaicos-vias', ...DEL_COEN], filas: ['impacto'], capas: [], previstas: [],
      nota: 'Lo que ya pasó: personas y viviendas, de los reportes del COEN (INDECI), y vías nacionales, del MTC. No se suman entre sí. Cada emergencia del COEN cuenta una vez, por su código SINPAD, aunque tenga varios reportes. Los reportes de los COER no se leen aparte: solo está lo que el COEN publica.' },
  ],
};

const esDe = (parte, x) => parte.numeros.includes(x.id) || parte.filas.includes(x.de || medidaDe(x.id)?.fila);
/** Un número por su nombre antes que por su fila: el de las vías dañadas sale de la fila de quebradas y es un daño. */
const parteDe = (son, x) => son.find((p) => p.numeros.includes(x.id)) || son.find((p) => esDe(p, x)) || null;

/** El color de un bloque, con lo suyo y nada más: el del tema es el peor de todos y no dice de cuál viene. */
function colorSuyo(t, parte, numeros) {
  const filas = (t.filas || []).filter((f) => parte.filas.includes(f.id));
  return colorDe({ filas, numeros, despues: [], nivel: nivelDe(filas, numeros) }, deLejos);
}
/** «MTC; COEN-INDECI, sin dato»: nombrar a quien hoy no dijo nada haría pensar que no hubo daños. */
function quienes({ quien, sin = {} }, t) {
  const faltan = Object.keys(sin).filter((q) => sin[q](t)), hay = quien.split(', ').filter((q) => !faltan.includes(q));
  return [hay.join(', '), ...faltan.map((q) => `${q}, sin dato`)].join('; ');
}
/** {partes: [{…parte, numeros, mas, color}], resto: {numeros, mas}}, o ``null`` si el tema no se reparte. Lo que no es de un solo bloque queda en
 * ``resto``: las personas afectadas que el COEN informa por «lluvias e inundaciones», sin decir cuál, y una fórmula de la persona. */
export function enPartes(t) {
  const son = PARTES[t.id];
  if (!son) return null;
  const de = (lista, parte) => lista.filter((x) => parteDe(son, x) === parte), masDe = (parte) => t.mas.filter((x) => (son.find((p) => p.filas.includes(x.de)) || null) === parte);
  return { partes: son.map((p) => { const numeros = de(t.numeros, p); return { ...p, quien: quienes(p, t), numeros, mas: masDe(p), color: colorSuyo(t, p, numeros) }; }), resto: { numeros: de(t.numeros, null), mas: masDe(null) } };
}
/** Las capas de un tema en grupos, cada una en uno solo. ``cuales``: 'capas' (Cómo amaneció) o 'previstas' (Lo que viene). */
export function capasEnPartes(id, suyas, cuales = 'capas') {
  const grupos = (PARTES[id] || []).map((p) => ({ ...p, son: suyas.filter((c) => p[cuales].includes(c)) })).filter((p) => p.son.length);
  return grupos.length > 1 ? grupos : [{ titulo: '', son: suyas }];
}
/** De qué bloque es una capa, para decirlo en la tabla: «Rojo, fluvial». */
export const parteDeCapa = (tema, capa) => (PARTES[tema]?.length && tema === 'inundacion' ? PARTES[tema].find((p) => p.capas.includes(capa)) : null) || null;
