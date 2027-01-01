// K21: un alimento que lleva un mes al doble de lo usual, y qué pasó las otras veces.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, VIEJO } from './reglas-base.js';

/** Cuenta lo que pasó, no lo que pasará: no nombra al que está caro ni dice cuándo volverá. Vale seis meses desde que empezó, que es lo que se contó, y mientras el precio de la
 *  página siga sobre lo usual. El limón nunca: en los años de lluvia volvió y subió otra vez. ``TARDAN``: al lado de estos va siempre también la cuenta de los que tardan en crecer,
 *  que vuelven más despacio. */
const SEIS_MESES = 182, TARDAN = ['papa', 'cebolla', 'tomate'], NUNCA = 'limon', PROMETE = /\p{L}(ará|erá|irá|[bdr]rá)n?(?!\p{L})|(?:^|\P{L})van? a (?!la\b)/iu;
const numeros = (t) => (t.match(/\d+(,\d+)?/gu) ?? []).map((n) => Number(n.replace(',', '.')));
const sonIguales = (a, b) => a.length === b.length && a.every((n, i) => n === b[i]);
const lunes = (f) => esFecha(f) && new Date(f).getUTCDay() === 1, domingo = (f) => esFecha(f) && new Date(f).getUTCDay() === 0;
const conFuentes = (x) => x.evidencia === 'cuenta' && firmado(x) && x.fuentes?.length > 0 && x.fuentes.every((f) => f.institucion && enlaceWeb(f.url));
const enSuTiempo = (x, doc) => lunes(x.desde) && domingo(x.hasta) && x.desde < x.hasta && x.hasta <= doc.datosHasta && dias(x.hasta, doc.datosHasta) <= VIEJO
  && dias(x.desde, x.seisMeses) === SEIS_MESES && enLima(doc.generado) <= x.seisMeses;
/** El promedio de las últimas cuatro semanas con dato, contra el de lo usual de la página. */
const mes = (serie) => { const v = (serie ?? []).slice(-4).map((s) => s[1]).filter(Number.isFinite); return v.length ? v.reduce((s, y) => s + y, 0) / v.length : NaN; };
const sigueCaro = (n) => n?.grupo === 'precio' && mes(n.serie) > mes(n.usuales);
/** «La mitad», «13 de 20»: los números de la frase son los de la cuenta, y la mitad lo es. */
const diceTodas = ({ todas: t, frases: f }) => t?.casos > 0 && 2 * t.usualOMenos >= t.casos && f.todas.includes('la mitad') && sonIguales(numeros(f.todas), [t.casos, t.alDoble]);
const diceLentas = ({ lentas: l, frases: f }) => l?.casos > 0 && sonIguales(numeros(f.lentas ?? ''), [l.casos, l.hastaUnCuarto, l.alDoble, l.aLosTresMeses]);
/** En cuántas había El Niño: va siempre al lado de las demás, porque «la mitad volvió» se contó casi toda con uno más débil. */
const diceNino = ({ todas: t, conNino: n, frases: f }) => n?.casos > 0 && n.casos <= t.casos && n.usualOMenos <= n.casos && sonIguales(numeros(f.nino ?? ''), [n.casos, t.casos, n.usualOMenos]);
const sinLentas = (x) => x.lentas === null && x.frases.lentas === null;
const sinTildes = (t) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const soloCuenta = (x) => [x.frases?.todas, x.frases?.ultimas, x.frases?.nino].every(Boolean) && Object.values(x.frases).every((t) => t === null || !(CAUSA.test(t) || PROMETE.test(t) || sinTildes(t).includes(x.id)));

export function cara(x, doc) {
  const donde = `lo que dura caro «${x.id}»`;
  exige(conFuentes(x) && x.id !== NUNCA, 'K21', `${donde} no dice que es una cuenta, de dónde sale o quién la revisó aparte, o es del limón`);
  exige(enSuTiempo(x, doc), 'K21', `${donde} no empezó un lunes, es de hace más de ${VIEJO} días o ya pasó sus seis meses`);
  exige(sigueCaro(doc.nodos.find((n) => n.id === x.nodo)), 'K21', `${donde}: el precio de la página ya no está sobre lo usual`);
  exige(soloCuenta(x), 'K21', `${donde}: le falta una frase, nombra al que está caro, cuenta una causa o promete`);
  exige(diceTodas(x) && diceNino(x) && (TARDAN.includes(x.id) ? diceLentas(x) : sinLentas(x)), 'K21', `${donde}: los números de la frase no son los de la cuenta, o falta la de los que tardan en crecer`);
}
