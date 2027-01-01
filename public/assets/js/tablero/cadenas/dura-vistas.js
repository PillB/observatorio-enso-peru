// «El Niño en 2027»: lo que se dibuja. Todo va sobre el mismo año, de enero a diciembre: arriba, la tabla del ENFEN como un tubo que se angosta; abajo, cada siembra, de la tierra a la cosecha.
// El fondo tibio es lo que duraría El Niño en el camino elegido. Las dos rayas de cuándo se espera que termine no se mueven nunca.
import { html } from '../../lib/dom.js';
import { MES_CORTO } from '../../lib/format.js';
import { conMas, mesDe } from './chacra-dice.js';
import { deViva, enElBoton, enPalabras, enUnaLinea, entonces, laTablaDeViva, siDurara, suLargo } from './dura-dice.js';
import { deMas, enElEje, hastaDonde, seguidos, suParte, suPasa } from './dura-modelo.js';
import { entera } from './arrastre-dice.js';
import { banda } from './viaje-vistas.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString(), n2 = (v) => (Math.round(v * 100) / 100).toString();
/** El año mide 1200 a lo ancho: 100 cada mes. */
const MES = 100, TODO = 12 * MES, en = (mes) => `${n1((mes * 100) / 12)}%`;
const mezcla = (a, b, t) => a + (b - a) * t;
/** ``va``: de qué camino a cuál, y cuánto lleva. Así lo que se mueve sale siempre de donde estaba. */
const entreDos = ({ de, a, t }, cual) => mezcla(cual(de), cual(a), t);

// --- El año, debajo de todo --------------------------------------------------------------------------------------------------------

/** Lo que tienen todas las franjas: el fondo de lo que dura, el sitio en que se espera que termine y las rayas de los meses. ``baja``: desde dónde van las dos rayas; más arriba hay un letrero, y cruzado por ellas parece tachado. ``sin``: desde qué mes no van las de los meses, por lo mismo. */
function fondo(m, va, alto, { baja = 0, sin = 12 }) {
  const [a, b] = m.fin.map((ym, k) => enElEje(m, ym) + k), hasta = entreDos(va, (c) => hastaDonde(m, c));
  return html`<rect class="dur-dura" x="0" y="0" width="${n1(hasta * MES)}" height="${n1(alto)}"/>${m.eje.slice(1, sin).map((_, i) => html`<path class="dur-raya" d="M${(i + 1) * MES} 0V${n1(alto)}"/>`)}<rect class="dur-fin" x="${n1(a * MES)}" y="0" width="${n1((b - a) * MES)}" height="${n1(alto)}"/><path class="dur-orilla" d="M${n1(a * MES)} ${n1(baja)}V${n1(alto)}M${n1(b * MES)} ${n1(baja)}V${n1(alto)}"/>`;
}
/** Con la letra al doble, en un teléfono las cifras no caben en su mes: ``dice`` va escrito debajo.
 *  ``hasta``: por qué mes va el año cuando se cuenta mes a mes. Lo que no ha llegado queda tapado a medias. */
const franja = (m, va, alto, dibujo, { rotulos = '', clase = '', dice = '', ...rayas } = {}) => html`<svg class="dur-franja ${clase}" height="${n1(alto)}" ${dice ? html`role="img" aria-label="${dice}"` : html`aria-hidden="true"`}><svg viewBox="0 0 ${TODO} ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">${fondo(m, va, alto, rayas)}${dibujo}</svg>${rotulos}${va.hasta < 12 ? html`<rect class="dur-luego" x="${en(va.hasta)}" width="${en(12 - va.hasta)}" height="100%"/><rect class="dur-ahora" x="${en(va.hasta)}" width="2" height="100%"/>` : ''}</svg>${dice ? html`<p class="dur-letras" data-desde="1" aria-hidden="true">${dice}</p>` : ''}`;

// --- La tabla del ENFEN ------------------------------------------------------------------------------------------------------------

/** El tubo mide en cada mes lo que dice la tabla, y entre mes y mes pasa derecho de uno a otro. */
function tubo(m, que, { arriba, alto }) {
  const medio = arriba + alto / 2, puntos = m.tabla.map((x) => [(enElEje(m, x.mes) + 0.5) * MES, (x[que] * alto) / 200]), [x0, y0] = puntos[0], [x1, y1] = puntos.at(-1), l = [[x0 - MES / 2, y0], ...puntos, [x1 + MES / 2, y1]];
  return banda(l.map(([x, y]) => [x, medio - y]), l.map(([x, y]) => [x, medio + y]));
}
const HASTA_AHI = { larga: ['La tabla del ENFEN', 'llega a '], corta: ['La tabla', 'del ENFEN', 'llega a '] };
/** Después del último mes no hay tabla: se dice ahí, para que el vacío no se lea como que ya terminó. */
function hastaAhi(m, { corta, letra, medio }) {
  const ultimo = m.tabla.at(-1).mes, desde = enElEje(m, ultimo) + 1, l = HASTA_AHI[corta ? 'corta' : 'larga'];
  return desde > 11 ? '' : l.map((t, k) => html`<text class="dur-rotulo" x="${en((desde + 12) / 2)}" y="${n1(medio + (k - (l.length - 1) / 2) * letra * 1.15 + letra * 0.3)}" text-anchor="middle">${t}${k === l.length - 1 ? (corta ? MES_CORTO[Number(ultimo.slice(5)) - 1] : mesDe(ultimo)) : ''}</text>`);
}
/** Arriba de todo, en qué meses se espera que termine y hasta dónde llega el camino elegido. En un teléfono, o con la letra grande, van en dos renglones. */
function letreros(m, c, { corta, letra }) {
  const [a, b] = m.fin.map((ym, k) => enElEje(m, ym) + k), largo = hastaDonde(m, c);
  return html`<text class="dur-rotulo dur-espera" x="${en((a + b) / 2)}" y="${n1(letra)}" text-anchor="middle">${m.termina ? 'se espera que termine' : 'es más probable que siga'}</text>${c.base ? '' : html`<text class="dur-rotulo dur-largo" x="${en(largo)}" y="${n1(letra * (corta ? 2.15 : 1))}" text-anchor="end">si durara ${suLargo(m, c)}</text>`}`;
}
export function cinta(m, c, va, { corta, letra, alto }) {
  const sobre = letra * (corta ? 2.65 : 1.5), fila = letra * 1.25, arriba = sobre + fila, medio = arriba + alto / 2, todo = arriba + alto + fila, x = (q) => en(enElEje(m, q.mes) + 0.5), fin = (enElEje(m, m.tabla.at(-1).mes) + 1) * MES;
  const cifras = (que, y, clase) => m.tabla.map((q) => html`<text class="dur-cifra ${clase}" x="${x(q)}" y="${n1(y)}" text-anchor="middle">${q[que]}</text>`);
  return franja(m, va, todo, html`<path class="dur-calida" d="${tubo(m, 'calida', { arriba, alto })}"/><path class="dur-fuerte" d="${tubo(m, 'fuerte', { arriba, alto })}"/><path class="dur-corte" d="M${fin} ${n1(arriba)}V${n1(arriba + alto)}"/>`, {
    clase: 'dur-cinta', baja: sobre, sin: enElEje(m, m.tabla.at(-1).mes) + 1, dice: laTablaDeViva(m), rotulos: html`${letreros(m, c, { corta, letra })}${cifras('calida', sobre + fila * 0.8, '')}${cifras('fuerte', arriba + alto + fila * 0.8, 'dur-c-fuerte')}${hastaAhi(m, { corta, letra, medio })}`,
  });
}
/** Un año que ya pasó: sin el fondo ni las rayas de este, que lo harían leer como lo que viene. */
const sola = (alto, dibujo, { rotulos = '', clase = '', dice = '' } = {}) => html`<svg class="dur-franja ${clase}" height="${n1(alto)}" ${dice ? html`role="img" aria-label="${dice}"` : html`aria-hidden="true"`}><svg viewBox="0 0 ${TODO} ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">${dibujo}</svg>${rotulos}</svg>${dice ? html`<p class="dur-letras" data-desde="1" aria-hidden="true">${dice}</p>` : ''}`;
/** Los meses. En un teléfono, sus iniciales. */
const losMeses = ({ ancha, letra }) => ({ clase: 'dur-eje', rotulos: MES_CORTO.map((t, i) => html`<text class="dur-mes" x="${en(i + 0.5)}" y="${n1(letra * 1.15)}" text-anchor="middle">${ancha ? t : t[0].toUpperCase()}</text>`) });
export const meses = (m, va, mide) => franja(m, va, mide.letra * 1.6, '', losMeses(mide));
export const mesesDeAntes = (mide) => sola(mide.letra * 1.6, '', losMeses(mide));

// --- El calor de cada mes ----------------------------------------------------------------------------------------------------------

const enEsteAno = (m, va) => (alto, dibujo, mas) => franja(m, va, alto, dibujo, mas);
/** Doce casillas, una por mes, más encendidas mientras más lejos de lo usual. El mes que no se sabe no lleva nada. ``pinta``: cuánto se enciende cada una, de −1 a 1; ``sobre``: encima de qué año van. */
function tira(m, l, pinta, sobre, { letra, cifra, clase, bajo }) {
  const alto = letra * 1.7, hay = m.eje.map((_, i) => i).filter((i) => Number.isFinite(l[i])), fuerza = (v) => n2(Math.min(0.7, Math.abs(v) * 0.7 + 0.04));
  return sobre(alto, hay.map((i) => html`<rect class="dur-celda ${pinta(i) < 0 ? bajo : clase}" fill-opacity="${fuerza(pinta(i))}" x="${i * MES + 3}" y="2" width="${MES - 6}" height="${n1(alto - 4)}"/>`), {
    dice: hay.map((i) => `${mesDe(m.eje[i])}, ${cifra(l[i])}`).join('; '), rotulos: hay.map((i) => html`<text class="dur-cifra" x="${en(i + 0.5)}" y="${n1(letra * 1.2)}" text-anchor="middle">${cifra(l[i])}</text>`),
  });
}
/** Cuánto más calor que el usual, en el mar o donde se siembra. El mes más caluroso de los tres caminos es el más encendido: así se comparan con la misma vara. ``de``: los doce meses de un camino. */
export function calor(m, de, c, va, mide) {
  const mucho = Math.max(...m.caminos.flatMap(de));
  return tira(m, de(c), (i) => entreDos(va, (x) => de(x)[i] ?? 0) / mucho, enEsteAno(m, va), { ...mide, clase: 'dur-tibia', bajo: 'dur-fresca', cifra: mide.ancha ? conMas : (v) => conMas(v).replace('+', '') });
}
/** De cada 100 kg, cuántos vendrían de donde llueve fuerte. Son partes de cien: la casilla se enciende con su cifra. ``de``: los doce meses de un camino, o los de un año usual para todos. */
export const agua = (m, de, c, va, mide) => tira(m, de(c), (i) => entreDos(va, (x) => de(x)[i] ?? 0) / 100, enEsteAno(m, va), { ...mide, clase: 'dur-fresca', bajo: 'dur-fresca', cifra: String });
/** Lo que costó de más en un año que ya pasó. De 5 en 5: lo usual son dos años. Del doble para arriba, la casilla va encendida del todo: la misma vara para todos los alimentos. */
export const loCaro = (m, l, mide) => tira(m, l, (i) => l[i] / 100, sola, { ...mide, clase: 'dur-caro', bajo: 'dur-barato', cifra: (v) => conSigno(v, mide.ancha) });
const deA5 = (v) => Math.round(Math.abs(v) / 5) * 5, conSigno = (v, ancha) => (deA5(v) ? `${v < 0 ? '−' : ancha ? '+' : ''}${deA5(v)}` : '0');

// --- De la siembra a la cosecha -----------------------------------------------------------------------------------------------------

/** El tubo más grueso casi llena su mes. */
const LLENO = 0.86 * MES, TRAMOS = 18;
/** Casi derecho: con las puntas más verticales, un tubo de cinco meses se vuelve un hilo a la mitad. */
const CURVA = 0.3, anda = (t) => mezcla(t, t * t * (3 - 2 * t), CURVA);
const pierde = (x, que) => (Number.isFinite(x?.[que]) ? Math.min(1, Math.abs(x.alMenos && que === 'mas' ? 100 : x[que]) / 100) : 0);
/** Un tubo que baja de su mes de siembra, arriba, al de su cosecha, abajo. ``desde`` y ``hasta``: qué parte de su ancho, de 0 a 1, contada desde la derecha; cada una cambia con lo que lleva andado. */
function baja([x0, x1], ancho, alto, desde, hasta) {
  const lado = (parte) => Array.from({ length: TRAMOS + 1 }, (_, k) => { const t = k / TRAMOS, x = mezcla(x0, x1, anda(t)); return `${n1(x + ancho * (0.5 - parte(x)))} ${n1(t * alto)}`; });
  return `M${lado(hasta).join('L')}L${lado(desde).reverse().join('L')}Z`;
}
/** Después de sus días de calor, lo anaranjado es lo que viene de donde hizo más del que le conviene, y lo morado, lo que rinde de menos. */
function tuboDe(m, f, s, va, { alto, mayor }) {
  const de = [s.siembra, s.cosecha].map((ym) => (enElEje(m, ym) + 0.5) * MES), ancho = Math.max(4, (LLENO * s.parte) / mayor), a = Math.max(de[0], enElEje(m, s.riesgo[0]) * MES), b = Math.max(a + 1, Math.min(de[1], (enElEje(m, s.riesgo[1]) + 1) * MES));
  const lleva = (x) => Math.max(0, Math.min(1, (x - a) / (b - a))), nada = () => 0, hasta = (v) => (x) => v * lleva(x), parte = (v) => entreDos(va, (c) => v(suParte(f, s, c)));
  const rinde = (que) => (x) => suPasa(s, x) * pierde(x, que); // lo que rinde de menos es parte de lo que pasa calor, no de todo el tubo
  const trozo = (clase, v) => (v > 0.004 ? html`<path class="${clase}" d="${baja(de, ancho, alto, nada, hasta(v))}"/>` : '');
  return html`<path class="${suParte(f, s, va.a) ? 'dur-hay' : 'dur-segun'}" d="${baja(de, ancho, alto, nada, () => 1)}"/>${trozo('dur-pasa', parte((x) => suPasa(s, x)))}${trozo('dur-papel', parte(rinde('mas')))}${trozo('dur-quiza', parte(rinde('mas')))}${trozo('dur-menos', parte(rinde('menos')))}`;
}
export function tubos(m, f, va, { tubos: alto }) {
  const mayor = Math.max(...f.siembras.map((s) => s.parte));
  return franja(m, va, alto, f.siembras.map((s) => tuboDe(m, f, s, va, { alto, mayor })), { clase: 'dur-tubos' });
}

// --- Cada cosecha -------------------------------------------------------------------------------------------------------------------

/** Cuántos meses seguidos dependen de un verano que no ha pasado: llevan un solo letrero. */
const segun = (f, c) => seguidos(f.cosechas, (s) => s && !suParte(f, s, c));
/** En cuántos meses seguidos cabe el letrero. */
const CABE = { larga: 3, corta: 5 };
/** Es lo mismo en los tres caminos: va una sola vez, a todo el alto. */
function delVerano(f, c, { letra, corta }, alto) {
  const l = segun(f, c);
  return {
    dibujo: l.map((z) => html`<rect class="dur-segun" x="${z.desde * MES + 3}" y="2" width="${(z.hasta - z.desde) * MES - 6}" height="${n1(alto - 4)}"/>`),
    rotulos: l.filter((z) => z.hasta - z.desde >= CABE[corta ? 'corta' : 'larga']).map((z) => html`<text class="dur-rotulo" x="${en((z.desde + z.hasta) / 2)}" y="${n1(alto / 2 + letra * 0.35)}" text-anchor="middle">${corta ? 'según este verano' : 'según el calor de este verano'}</text>`),
  };
}
/** Los meses de los que no hay cuenta, a rayas: en blanco, o del gris de lo que depende del verano, se leían como que no pasa nada. Las rayas van en la capa que no se estira. */
function sinDato(f, { letra }, alto) {
  const l = seguidos(f.cosechas, (s) => !s), id = `dur-rayas-${f.alimento}`, pc = (v) => `${n2(v / 12)}%`;
  return {
    dibujo: '',
    rotulos: !l.length ? '' : html`<defs><pattern id="${id}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="dur-rayita" width="2" height="7"/></pattern></defs>${l.map((z) => html`<rect class="dur-sindato" fill="url(#${id})" x="${pc(z.desde * MES + 3)}" y="2" width="${pc((z.hasta - z.desde) * MES - 6)}" height="${n1(alto - 4)}"/>`)}${l.filter((z) => z.hasta - z.desde >= CABE.larga).map((z) => html`<text class="dur-rotulo dur-entre-rayas" x="${en((z.desde + z.hasta) / 2)}" y="${n1(alto / 2 + letra * 0.35)}" text-anchor="middle">sin dato</text>`)}`,
  };
}
/** Los meses seguidos sin calor de más van en una sola casilla; los demás, cada uno en la suya. */
function juntos(hay) {
  const l = [];
  for (const h of hay) { const u = l.at(-1); if (u?.hasta === h.i && !u.x.pasa && !h.x.pasa) u.hasta = h.i + 1; else l.push({ ...h, desde: h.i, hasta: h.i + 1 }); }
  return l;
}
/** Lo ancho de una letra, contra su alto, para saber si un letrero cabe en su casilla; en la que no cabe queda el dibujo. */
const LETRA = 0.55;
/** ``t``: sus renglones. Caben a lo ancho, y uno sobre otro en lo alto de la casilla. */
const RENGLON = 1.1, cabe = (t, n, { letra, mes, alto }) => t.length * letra * RENGLON <= alto && t.every((x) => x.length * letra * LETRA <= n * mes - 6);
/** Una casilla por cosecha, y es siempre la de 100 kg entera: lo verde viene de otros lugares y lo anaranjado, de donde haría calor de más. Con una cifra suelta se leía que eso iba a faltar. ``cuales``: las que van en este renglón. */
function renglon(f, c, cuales, { y, alto, ...mide }) {
  const hay = juntos(f.cosechas.map((s, i) => ({ s, i, x: s && suParte(f, s, c) })).filter(({ s, x }) => x && cuales(s))), caja = (clase, z, parte) => html`<rect class="dur-celda ${clase}" x="${z.desde * MES + 3}" y="${n1(y + 2)}" width="${n1(((z.hasta - z.desde) * MES - 6) * parte)}" height="${n1(alto - 4)}"/>`;
  return {
    dibujo: hay.map((z) => html`${caja('dur-entera', z, 1)}${z.x.pasa ? caja(deMas(z.s, z.x) ? 'dur-pasa' : 'dur-siempre', z, z.x.pasa / 100) : ''}`),
    rotulos: hay.map((z) => { const t = enPalabras(z.s, z.x).find((x) => cabe(x, z.hasta - z.desde, { ...mide, alto })) ?? []; return t.map((x, k) => html`<text class="dur-cifra" x="${en((z.desde + z.hasta) / 2)}" y="${n1(y + alto / 2 + mide.letra * (0.35 + (k - (t.length - 1) / 2) * RENGLON))}" text-anchor="middle">${x}</text>`); }),
  };
}
/** Un alimento: cada cosecha con lo que se espera y, debajo y con la misma letra, con el camino elegido. ``doble``: lo que mide un renglón cuando van dos, para que en los dos quepa «calor en casi todo». */
export function cosechas(m, f, c, va, mide, puesto) {
  const l = c.base ? [c] : [m.base, c], fila = c.base ? mide.fila : mide.doble, alto = 2 * fila, suyo = (k) => ({ ...mide, y: k * fila, alto: fila }), entero = { ...mide, y: 0, alto };
  const r = [sinDato(f, mide, alto), delVerano(f, c, mide, alto), renglon(f, c, (s) => s.decidida, entero), ...l.map((x, k) => renglon(f, x, (s) => !s.decidida, l.length > 1 ? suyo(k) : entero))]; // lo que ya se decidió es uno solo
  return html`<li class="dur-alimento"><button type="button" class="dur-quien" data-cosecha="${f.alimento}" aria-pressed="${String(f === puesto)}">${f.nombre}</button><span class="dur-con" aria-hidden="true">${c.base ? html`<span>calor de más</span>` : l.map((x) => html`<span>${siDurara(m, x).replace(/^Con /, '').toLowerCase()}</span>`)}</span><div>${franja(m, va, alto, r.map((x) => x.dibujo), { rotulos: r.map((x) => x.rotulos), dice: l.map((x) => deViva(m, f, x)).join(' ') })}</div>${!mide.ancha && enUnaLinea(m, f, c) ? html`<p class="dur-dicho" data-desde="1">${enUnaLinea(m, f, c)}</p>` : ''}${entonces(f) ? html`<p class="dur-entonces" data-desde="1">${entonces(f)}</p>` : ''}</li>`;
}

// --- Cuántos meses seguidos --------------------------------------------------------------------------------------------------------

/** Una vara por lo que duraría: lleno, lo que ya pasó; claro, hasta donde llegaría; más claro, lo que va del primero al último mes en que se espera que acabe. */
const vara = ([dice, n, clase], ya, todo) => html`<li><span>${dice}</span><svg aria-hidden="true">${[...n].reverse().map((v, i) => html`<rect class="${clase}" fill-opacity="${n.length > 1 && !i ? 0.5 : 1}" width="${n1((v / todo) * 100)}%" height="100%"/>`)}${ya ? html`<rect class="dur-ya" width="${n1((ya / todo) * 100)}%" height="100%"/>` : ''}</svg><b>${n.join(' o ')}</b></li>`;
/** Cuántos meses seguidos llevaría cálido el mar, al lado de los que más duraron. La frase viene firmada y va entera. */
export function cuantoDuraria({ calido: c, ano }) {
  if (!c) return '';
  const suyos = c.siAcaba.map((x) => x.meses), l = [['Los más largos desde 1950', [c.masLargos.meses], 'dur-otro'], suyos.length && [`Si acaba en ${c.siAcaba.map((x) => mesDe(x.mes)).join(' o ')}`, suyos, 'dur-seria'], c.siSigue && [`Si llegara a ${mesDe(c.siSigue.mes)} de ${ano}`, [c.siSigue.meses], 'dur-seria']].filter(Boolean), todo = Math.max(...l.flatMap(([, n]) => n));
  return html`<div class="dur-calido"><div><h3>Meses seguidos con el mar cálido, de cualquier fuerza</h3><p class="cad-clave" data-desde="1"><span><i class="dur-c-fuerte"></i>ya van ${c.meses}, hasta ${mesDe(c.hasta)}</span></p><ul>${l.map((x) => vara(x, x[2] === 'dur-seria' ? c.meses : 0, todo))}</ul></div><p data-desde="1">${entera(c.dice)}</p></div>`;
}

// --- Los caminos -------------------------------------------------------------------------------------------------------------------

/** El año en doce casillas: llenas, las que dura. */
const casillas = (m, c) => { const n = hastaDonde(m, c); return html`<svg class="dur-casillas" viewBox="0 0 120 8" preserveAspectRatio="none" aria-hidden="true">${m.eje.map((_, i) => html`<rect class="${i < n ? 'dur-si' : 'dur-no'}" x="${i * 10}" width="9" height="8"/>`)}</svg>`; };
export const caminos = (m, c) => html`<div class="dur-caminos" role="group" aria-label="Cuánto duraría El Niño">${m.caminos.map((x) => { const t = enElBoton(m, x); return html`<button type="button" data-dura="${x.id}" aria-pressed="${String(x === c)}"><b>${t.nombre}</b>${casillas(m, x)}<span>${t.dice}</span></button>`; })}</div>`;
