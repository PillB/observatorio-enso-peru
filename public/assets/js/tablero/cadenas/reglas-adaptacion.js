// K27: cómo se adaptan los agricultores y las empresas a un El Niño largo. Son hechos que otros publicaron, y ninguno aconseja: la pantalla no sabe qué le conviene a quien la lee.
import { dentro, dias, enLima, enlaceWeb, esFecha, exige, firmado, num, unicos } from './reglas-base.js';

const MAXIMO = 8, LEJOS = 123, GRUPOS = ['haciendo', 'cuesta', 'otras-veces'], HACEN = ['agricultores', 'empresas'], CUANDO = /^\d{4}(-\d{2}(-\d{2})?)?$/;
const CONSEJO = /(?:^|\P{L})(convien\p{L}+|convendr\p{L}+|deb(?:en?|er[ií]an?|emos)|hay que|habr[ií]a que|tienen? que|recom(?:iend|end)\p{L}+|aconsej\p{L}+|(?:es|lo) mejor)(?!\p{L})/iu;
/** Lo que pensaban sembrar en mayo no es lo sembrado: la papa iba a subir, y la cifra oficial bajó. */
const SEGUN = /^Según /u, PENSABAN = /pensaban? sembrar/u, SEMBRARON = /sembr(ó|aron|ad[ao]s)(?!\p{L})/iu;
const CLASES = {
  medido: (t) => !SEGUN.test(t) && !PENSABAN.test(t),
  encuesta: (t) => PENSABAN.test(t),
  'lo dice': (t) => SEGUN.test(t),
};
const escrito = (...l) => l.every((t) => typeof t === 'string' && t.trim().length > 0);
const conFuente = (f) => escrito(f.quien, f.cita) && CUANDO.test(f.fecha) && enlaceWeb(f.url);

/** Los números que la frase dice, sin los años: «249 952», «21,2». */
const ANO = /^(19|20)\d{2}$/;
const dichos = (t) => (t.match(/\d{1,3}(?: \d{3})+|\d+(?:,\d+)?/gu) ?? []).filter((n) => !ANO.test(n)).map((n) => Number(n.replaceAll(' ', '').replace(',', '.')));
const enOrden = (l) => l.toSorted((a, b) => a - b).join();
const mismosNumeros = ({ dice, cifras }) => enOrden(dichos(dice)) === enOrden(cifras.map((c) => Math.abs(c.valor)));
const suPalabra = (dice) => (c) => (c.valor >= 0 || /\b(menos|menor)\b/u.test(dice)) && (!c.masDe || dice.includes('más de'));

/** Lo de ahora caduca antes de cuatro meses, que es lo que tarda en salir otra cuenta de lo sembrado; lo que pasó otra vez dice cuándo fue, y no caduca. */
const enSuFecha = (h, hoy) => (h.grupo === 'otras-veces' ? CUANDO.test(h.cuando) && !h.vence : !h.cuando && escrito(h.vence?.que) && esFecha(h.vence.fecha) && dentro(dias(hoy, h.vence.fecha), [0, LEJOS]));

function hecho(h, hoy, cajas) {
  const donde = `el hecho «${h.id}»`;
  exige(GRUPOS.includes(h.grupo) && HACEN.includes(h.hace) && escrito(h.id, h.dice), 'K27', `${donde} no dice quién lo hace, en qué grupo va o qué pasa`);
  exige(h.fuentes?.length > 0 && h.fuentes.every(conFuente), 'K27', `${donde} no dice de dónde sale`);
  exige(!CONSEJO.test(h.dice), 'K27', `${donde} da un consejo: «${h.dice}»`);
  exige(Object.hasOwn(CLASES, h.clase) && CLASES[h.clase](h.dice) && !SEMBRARON.test(h.dice), 'K27', `${donde} se presenta como algo que no es: «${h.dice}» va como «${h.clase}»`);
  exige(h.cifras.every((c) => num(c.valor) && escrito(c.unidad)) && mismosNumeros(h) && h.cifras.every(suPalabra(h.dice)), 'K27', `${donde}: la frase no dice las cifras de al lado: «${h.dice}»`);
  exige(enSuFecha(h, hoy), 'K27', `${donde} ya venció, vale por más de cuatro meses, o no dice hasta cuándo vale o cuándo fue`);
  exige(!h.caja || cajas.has(h.caja), 'K27', `${donde} va en una caja de la cadena que no está`);
}

export function adaptacion(x, doc) {
  const donde = 'cómo se adaptan', cajas = new Set((doc.arrastre ?? []).flatMap((a) => a.cajas.map((c) => c.id))), turnos = x.hechos.map((h) => GRUPOS.indexOf(h.grupo));
  exige(firmado(x), 'K27', `${donde}: no dice quién lo revisó aparte`);
  exige(dentro(x.hechos.length, [1, MAXIMO]) && unicos(x.hechos.map((h) => h.id)), 'K27', `${donde}: repite un hecho, o no trae de 1 a ${MAXIMO}`);
  x.hechos.forEach((h) => hecho(h, enLima(doc.generado), cajas));
  exige(turnos[0] === 0 && turnos.every((t, i) => i === 0 || turnos[i - 1] <= t), 'K27', `${donde}: no empieza por lo que ya hacen, o los grupos van mezclados`);
}
