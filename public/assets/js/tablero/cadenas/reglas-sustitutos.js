// K16: lo que se come en lugar de lo que falta.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, unicos, VIEJO } from './reglas-base.js';

/** Una cuenta con dos mitades que van juntas: cambiar sale más barato, y no alcanza. La página la vuelve a hacer con las cifras que trae, porque una sola mitad aconseja mal:
 *  «cuesta la tercera parte» sin «no hay» manda a comprar lo que no está. ``NADA``: lo que las cifras redondeadas pueden apartarse de la cuenta. */
const FALTA = 0.1, CONVIENE = 0.5, CUATRO_SEMANAS = 27, RAICES = ['camote', 'yuca'], NADA = { soles: 0.02, toneladas: 2 };
const deAlguien = (f, hoy) => f?.institucion && enlaceWeb(f.url) && (!hoy || (esFecha(f.fecha) && f.fecha <= hoy));
/** Lo que nombra quien lo recomienda está entre las comidas: la pantalla lo escribe con sus nombres. */
const nombraDeAqui = ({ recomienda, comidas }) => recomienda.comidas?.length > 0 && recomienda.comidas.every((id) => comidas.some((c) => c.id === id));
const conFirmaYFuentes = (x, hoy) => x.evidencia === 'cuenta' && firmado(x) && x.fuentes?.length > 0 && x.fuentes.every((f) => deAlguien(f)) && deAlguien(x.recomienda, hoy);
/** Lo que queda de un kilo al pelarlo, en miles de kilocalorías. */
const rinde = (c) => (c.kcal / 100) * (1 - (c.bota ?? 0) / 100);
/** Lo que se bota, en %. ``null`` es que nadie lo midió, y la pantalla dice «sin pelar»: callarlo lo haría pasar por cero. */
const sePuedeBotar = (b) => b === null || b >= 0;
const conSuEnergia = (c) => c.kilo > 0 && c.kcal > 0 && sePuedeBotar(c.bota) && Math.abs(c.energia - c.kilo / rinde(c)) <= NADA.soles;
const conSuPrecio = ({ ultimo }, hoy) => ultimo?.valor > 0 && esFecha(ultimo.fecha) && ultimo.fecha <= hoy;
const esComida = (c, hoy) => c.nombre && conSuEnergia(c) && conSuPrecio(c, hoy) && (c.toneladas === null || c.toneladas > 0);
const sonCuatroSemanas = (x, doc) => [x.desde, x.hasta].every(esFecha) && new Date(x.hasta).getUTCDay() === 0 && dias(x.desde, x.hasta) === CUATRO_SEMANAS
  && x.hasta <= doc.datosHasta && dias(x.hasta, doc.datosHasta) <= VIEJO;
const faltaDeVerdad = ({ toneladas, usual }, llego) => usual > 0 && toneladas >= FALTA * usual - NADA.toneladas && Math.abs(usual - toneladas - llego) <= NADA.toneladas;
/** Cuánto tendrían que traer entre las dos, por kilo o por lo que alimentan, lo que pida menos: si eso ya pasó alguna vez, no se dice que no alcanza. */
const tendrianQueTraer = (falta, papa, raices) => {
  const juntas = raices.reduce((s, c) => s + c.toneladas, 0), comen = raices.reduce((s, c) => s + c.toneladas * rinde(c), 0);
  return juntas * (1 + Math.min(falta / juntas, (falta * rinde(papa)) / comen));
};
const nuncaTrajeronTanto = (f, papa, raices) => esFecha(f.record?.hasta) && f.record.toneladas > 0 && tendrianQueTraer(f.toneladas, papa, raices) > f.record.toneladas - NADA.toneladas;
const PRECIO = /al por mayor en Lima/u, NO_ALCANZA = /no alcanzan/u;
const lasDosMitades = (f) => /mismas calorías cuestan/u.test(f?.titular ?? '') && NO_ALCANZA.test(f.titular) && NO_ALCANZA.test(f.falta ?? '') && f.energia && (f.kilo === null || PRECIO.test(f.kilo ?? ''));
/** Las toneladas de la frase son las de al lado, a la centena y en su orden: lo que faltó, lo que llegó de los dos, lo que bastaría y lo más que ha llegado (desde 2019). */
const cifras = (t) => (t.replace(/(\d)\.(\d{3})/gu, '$1$2').match(/\d+/gu) ?? []).map(Number).filter((n) => n !== 2019).slice(-4);
const dicenLoMismo = (x, papa, raices) => {
  const son = [x.falta.toneladas, raices.reduce((s, c) => s + c.toneladas, 0), x.falta.bastaria, x.falta.record.toneladas], dice = cifras(x.frases.falta);
  return Math.abs(x.falta.bastaria - tendrianQueTraer(x.falta.toneladas, papa, raices)) <= 2 * NADA.toneladas && son.every((v, i) => Math.abs(v - dice[i]) <= 50 + NADA.toneladas);
};
/** Lo que se dice del arroz y del olluco es cierto con los precios de al lado. */
const siguenCiertas = ({ arroz, olluco }, de, raices) => (!arroz || raices.every((c) => de('arroz')?.energia < c.energia)) && (!olluco || de('olluco')?.energia > de('papa').energia);
const sinCausa = (frases) => Object.values(frases).every((t) => t === null || (typeof t === 'string' && !CAUSA.test(t)));

export function sustituto(x, doc) {
  const donde = `lo que se come en lugar de «${x.id}»`, hoy = enLima(doc.generado), de = (id) => x.comidas?.find((c) => c.id === id), papa = de(x.id), raices = RAICES.map(de);
  exige(conFirmaYFuentes(x, hoy), 'K16', `${donde} no dice que es una cuenta, de dónde sale, quién lo recomienda y cuándo, o quién la revisó aparte`);
  exige(doc.nodos.some((n) => n.id === x.nodo && n.grupo === 'abasto') && sonCuatroSemanas(x, doc), 'K16', `${donde} no es de las últimas cuatro semanas, o de algo que no está en la página`);
  exige(papa && raices.every((c) => c?.toneladas > 0) && unicos(x.comidas.map((c) => c.id)) && x.comidas.every((c) => esComida(c, hoy)), 'K16', `${donde}: a una comida le falta algo, o su precio por energía no sale de su precio por kilo`);
  exige(nombraDeAqui(x), 'K16', `${donde}: quien lo recomienda no nombra ninguna comida, o nombra una que no está`);
  exige(x.falta && faltaDeVerdad(x.falta, papa.toneladas), 'K16', `${donde}: falta menos de 10 % de lo usual, o lo que falta no es lo usual menos lo que llegó`);
  exige(raices.every((c) => c.energia <= CONVIENE * papa.energia + NADA.soles), 'K16', `${donde}: la misma energía no cuesta menos de la mitad`);
  exige(nuncaTrajeronTanto(x.falta, papa, raices), 'K16', `${donde}: dice que no alcanza y alguna vez llegó eso o más`);
  exige(lasDosMitades(x.frases) && sinCausa(x.frases), 'K16', `${donde}: dice que es más barato sin decir que no alcanza, no dice de qué precio habla, o cuenta una causa`);
  exige(dicenLoMismo(x, papa, raices) && siguenCiertas(x.frases, de, raices), 'K16', `${donde}: una frase no sale de las toneladas o de los precios que trae`);
}
