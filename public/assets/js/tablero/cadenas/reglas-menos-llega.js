// K18: cuando llega menos, cuánto más arriba suele estar el precio a la semana siguiente, y cómo se apaga.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, JUNTAS, num } from './reglas-base.js';

/** Dos frases que van juntas: la primera sola haría creer que el precio se queda arriba. Es de otras verduras y solo una asociación: no nombra a la que está al lado.
 *  El número de la frase es el borde de abajo, no el centro, y las cuatro semanas son lo que se dibuja. ``VENCE``: cada enero se vuelve a contar. */
const VENCE = 400, CINCO = /papa|cebolla|lim[oó]n|tomate|zanahoria/iu;
const esCifra = (x) => x?.rango?.length === 2 && [x.rango[0], x.valor, x.rango[1]].every((v, i, l) => num(v) && (i === 0 || l[i - 1] <= v));
const vigente = (x, hoy) => [x.desde, x.hasta, x.hecha].every(esFecha) && x.desde < x.hasta && x.hasta < x.hecha && x.hecha <= hoy && dias(x.hecha, hoy) <= VENCE;
const numeros = (t) => (t.match(/\d+/gu) ?? []).map(Number);
const deOtras = (t) => typeof t === 'string' && !CINCO.test(t) && !CAUSA.test(t);
const diceLoMedido = (x) => {
  const [verduras, menos, sube, ...mas] = numeros(x.frase);
  return mas.length === 0 && x.frase.includes(`otras ${x.verduras} verduras`) && verduras === x.verduras && menos === x.menos && sube > 0 && sube <= x.sube.rango[0];
};
/** «Ya no se nota»: a la última semana el cero está dentro de su rango, y ni su borde de arriba llega a la mitad de la primera. */
const seApaga = ([primera, ...resto]) => primera.rango[0] > 0 && resto.at(-1).rango[0] <= 0 && resto.at(-1).rango[1] < primera.valor / 2;

const deAlguien = (x) => x.evidencia === 'asociacion' && firmado(x) && x.fuente?.institucion && enlaceWeb(x.fuente.url);
const lasDos = (x) => [x.frase, x.vuelve?.frase].every(deOtras) && JUNTAS.test(x.frase);

export function menosLlega(x, doc) {
  const donde = '«cuando llega menos»';
  exige(deAlguien(x), 'K18', `${donde} no dice que solo va junto, de quién es el dato o quién la revisó aparte`);
  exige(vigente(x, enLima(doc.generado)), 'K18', `${donde} no dice de cuándo a cuándo, o hace más de ${VENCE} días que no se vuelve a contar`);
  exige(lasDos(x), 'K18', `${donde} trae una sola de sus dos frases, nombra a un alimento de la página o cuenta una causa`);
  exige(esCifra(x.sube) && diceLoMedido(x), 'K18', `${donde}: los números de la frase no son los medidos, o promete más que el borde de abajo`);
  exige(x.semanas?.length === 4 && x.semanas.every(esCifra) && seApaga(x.semanas), 'K18', `${donde}: las cuatro semanas no están, o a la cuarta todavía se nota`);
}
