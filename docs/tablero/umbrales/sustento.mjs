// El párrafo que sustenta cada umbral, escrito con los mismos números de la cuenta: si cambia la historia, cambia el texto. Los enlaces van como [nombre](dirección).
import { PLAZOS, BASTAN, PISO, TOPE } from './calcula.mjs';

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic'];
export const n = (x) => {
  const a = Math.abs(x), dec = a >= 100 || Number.isInteger(a) ? 0 : a >= 10 ? 1 : 2, [e, f = ''] = a.toFixed(dec).split('.'), fin = f.replace(/0+$/, '');
  return `${x < 0 && Number(a.toFixed(dec)) ? '−' : ''}${e.length > 4 ? e.replace(/\B(?=(\d{3})+$)/g, '\u00a0') : e}${fin ? `,${fin}` : ''}`;
};
export const fecha = (s, cada) => { const [a, m, d] = s.split('-'); return cada === 'ano' ? a : cada === 'mes' ? `${MESES[m - 1]} ${a}` : `${Number(d)} ${MESES[m - 1]} ${a}`; };
const UNOS = { dia: ['día', 'días'], semana: ['semana', 'semanas'], mes: ['mes', 'meses'], ano: ['año', 'años'] };
const deCada100 = (x) => (x > 0 && x < 1 ? 'menos de 1' : x > 99 && x < 100 ? 'más de 99' : String(Math.round(x)));
const BASE = { oficial: 'Corte oficial.', publicada: 'Apoyado en una fuente publicada.', historia: 'Calculado con su propia historia.', derivada: 'Cuenta nuestra a partir de otro dato.', juicio: 'Juicio nuestro.' };

const poca = (h) => (h.n < 60 ? ' Es poca historia para darlo por firme.' : '');
function loQueHabriaSido({ pasaMedio, pasaAlto }) {
  if (!pasaMedio) return 'Con esta propuesta, el nivel siempre habría sido bajo.';
  return `Con esta propuesta, el nivel habría sido medio o alto en ${deCada100(pasaMedio)} de cada 100, y alto, ${pasaAlto ? `en ${deCada100(pasaAlto)}` : 'nunca'}.`;
}
/** La cuenta del nivel. ``h``: {n, cada, desde, hasta, p75, p95, max, maxEn, pasaMedio, pasaAlto}. */
function cuentaDelNivel(h, u) {
  const une = UNOS[h.cada][1], [p75, p95] = [h.p75, h.p95].map(n), baja = u.peor === 'baja';
  const reparto = `En ${n(h.n)} ${une} (${fecha(h.desde, h.cada)} a ${fecha(h.hasta, h.cada)})${h.nota || ''}, 3 de cada 4 ${baja ? 'no bajaron de' : 'no pasaron de'} ${p75} y 19 de cada 20, de ${p95}`;
  if (u.base === 'historia') return `${reparto}; redondeado, ${n(u.nivel[0])} y ${n(u.nivel[1])}. ${baja ? 'Lo más bajo' : 'Lo más alto'} fue ${n(h.max)}${h.maxEn ? ` (${fecha(h.maxEn, h.cada)})` : ''}.${poca(h)}`;
  return `Contra la historia: ${reparto.replace(/^En/, 'en')}. ${loQueHabriaSido(h)}${poca(h)}`;
}
const POCA = (h) => `Contra la historia no se puede probar todavía: ${h.n ? `hay ${h.n} ${UNOS[h.cada][h.n === 1 ? 0 : 1]} de historia` : 'no hay historia guardada'}.`;
export function delNivel(u, h, cfg) {
  const cuenta = !h || 'regla' in (cfg.cambio || {}) ? '' : h.n < 5 ? POCA(h) : cuentaDelNivel(h, u);
  return [BASE[u.base], cfg.texto, cfg.nota, cuenta].filter(Boolean).join(' ');
}

const CONTRA = { dia: 'cada día con el anterior', semana: 'cada semana con la anterior', mes: 'cada 4 semanas con las 4 anteriores', ano: 'cada fecha con la misma del año anterior' };
const contra = (plazo, cada) => (cada === 'mes' ? { mes: 'cada mes con el anterior', ano: 'cada mes con el del año anterior' }[plazo] : CONTRA[plazo]);
const dice = (x, puntos) => `${n(Number(x.toPrecision(3)))}${puntos ? '' : ' %'}`;
function unPlazo(plazo, c, u) {
  return `${contra(plazo, u.cada)} (${n(c.n)} veces), 3 de cada 4 no pasaron de ${dice(c.p75, u.puntos)} y 19 de cada 20, de ${dice(c.p95, u.puntos)}: quedan ${n(c.corte[0])} y ${n(c.corte[1])}${u.puntos ? ' puntos' : ' %'}`;
}
/** El piso y el tope solo se nombran si cambiaron algo. */
function ajustes(cuentas, piso) {
  const son = Object.values(cuentas), hay = (f) => son.some(f), d = [];
  if (hay((c) => c.p75 < piso[0] || c.p95 < piso[1])) d.push(`por debajo de ${n(piso[0])} % no se marca medio, ni alto por debajo de ${n(piso[1])} %, aunque sea raro, porque no cambia una decisión`);
  if (hay((c) => c.p75 > TOPE[0] || c.p95 > TOPE[1])) d.push(`subir la mitad (${TOPE[0]} %) siempre es medio y duplicarse (${TOPE[1]} %) siempre es alto, aunque haya pasado seguido`);
  return d.length ? ` Con dos límites nuestros: ${d.join('; y ')}.`.replace('dos límites nuestros', d.length > 1 ? 'dos límites nuestros' : 'un límite nuestro') : '';
}
const lista = (plazos) => plazos.map((p) => ({ dia: 'un día', semana: 'una semana', mes: 'un mes', ano: 'un año' })[p]).join(', ').replace(/, ([^,]+)$/, ' y $1');
export function deLaHistoria(cuentas, u, prestados) {
  const van = PLAZOS.filter((p) => cuentas[p]), pocos = Math.min(...van.map((p) => cuentas[p].n)) < 60;
  return `Se comparó ${van.map((p) => unPlazo(p, cuentas[p], u)).join('; ')}.${u.puntos ? ' En puntos y no en porcentaje, porque el dato ya es un porcentaje o una temperatura.' : ajustes(cuentas, u.piso || PISO)}${u.peor === 'baja' ? ' Lo que cuenta es cuánto baja.' : ''}${prestados.length ? ` Para ${lista(prestados)} no hay ${BASTAN} comparaciones y se usa el plazo más cercano.` : ''}${pocos ? ' Es poca historia: puede moverse al juntar más.' : ''}`;
}
export const delAzar = (c) => `Su historia todavía no alcanza para comparar cambios. Mientras tanto se usa lo que una cuenta de ${n(c.x)} cambia por pura casualidad de una lectura a otra (Poisson): 1,28 × √(2 ÷ ${n(c.x)}) = ${dice(c.p75)} y 1,96 × √(2 ÷ ${n(c.x)}) = ${dice(c.p95)}. ${c.p75 > TOPE[0] || c.p95 > TOPE[1] ? `Con el tope nuestro (subir la mitad ya es medio y duplicarse, alto), quedan ${n(c.corte[0])} y ${n(c.corte[1])} %.` : `Redondeado, ${n(c.corte[0])} y ${n(c.corte[1])} %.`} Vale para cualquier plazo hasta que haya ${BASTAN} lecturas.`;
export const delOtro = (nombre, cortes) => `${nombre ? `No tiene historia propia que comparar: usa los de «${nombre}», que cuenta lo mismo o se mueve con él` : ''}: ${cortes}.`;
export const enPlazos = (cambio, puntos) => PLAZOS.filter((p) => cambio[p]).map((p) => `${{ dia: 'día', semana: 'semana', mes: 'mes', ano: 'año' }[p]}, ${n(cambio[p][0])} y ${n(cambio[p][1])}${puntos ? ' puntos' : ' %'}`).join('; ');
export const elMinimo = (m, unidad) => (m ? ` Si antes había menos de ${n(m)} ${unidad}, se compara contra ${n(m)}, para que una cifra chica no dé un porcentaje grande.` : '');
