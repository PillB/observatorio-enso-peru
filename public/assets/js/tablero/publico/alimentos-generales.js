// «Alimentos»: la franja de indicadores y los números que cada persona agrega a una sección. Solo dibuja: cuáles hay y cuánto valen, en alimentos-indicadores.js.
import { html } from '../../lib/dom.js';
import { elegidosDe } from '../mandos-suyos.js';
import { chip, enlace } from '../piezas.js';
import { fechaConAno } from '../tiempo.js';
import { mandosDeAlimentos } from './alimentos-armador.js';
import { calculaDe, listos, revisaFormulaDe } from './alimentos-indicadores.js';

const mandos = (e) => mandosDeAlimentos(() => ({ doc: e.doc, extra: e.extra.es, ahora: e.ahora }));
/** Los ids que van en una sección, con lo que eligió la persona. */
export const idsPuestos = (e, id) => elegidosDe(mandos(e).secciones.find((x) => x.id === id), e.suya).ids;
const todos = (e) => [...listos(e.doc, e.extra.es, e.ahora), ...e.suya.formulas.map((f) => revisaFormulaDe(f, e.doc)).filter(Boolean).map((f) => calculaDe(e.doc, f))];

const deCuando = (x, ahora) => (x.fijo ? html`<small>${x.viejo ? html`${chip('atrasado', 'Atrasado')} ` : ''}${enlace(x.url, x.fuente)}, al ${fechaConAno(x.hasta, ahora)}${x.estimado ? '. Estimado' : ''}</small>` : '');
/** Uno. Sin dato no se escribe un cero: dice «s/d» y por qué, en su «i». */
const numero = (ahora) => (x) => html`<li class="tb-dato" data-explica="alimentos:num-${x.id}"><button type="button" class="tb-i" data-explica="alimentos:num-${x.id}" aria-label="Nota: ${x.que}">i</button><b>${x.grande}</b> <strong>${x.que}</strong>${x.extra ? html`<span>${x.extra}</span>` : ''}${deCuando(x, ahora)}</li>`;
const lista = (e, ids, que) => { const son = todos(e); return html`<ul class="tb-datos ali-numeros" aria-label="${que}">${ids.map((id) => son.find((x) => x.id === id)).filter(Boolean).map(numero(e.ahora))}</ul>`; };

/** Los que agregó a una sección; de siempre, ninguno. */
export function numerosEn(e, id) {
  const ids = idsPuestos(e, id);
  return ids.length ? lista(e, ids, 'Los que usted agregó') : '';
}
export function generales(e) {
  return html`<header class="ali-cab"><h2>Indicadores de alimentación</h2><button type="button" class="tb-btn" data-personalizar="indicadores">Elegir o crear indicadores</button>${e.extra.falla ? html`<span class="tb-nota" data-desde="1">No llegaron los datos generales (${e.extra.falla}).</span>` : ''}</header>${lista(e, idsPuestos(e, 'generales'), 'Indicadores de alimentación')}`;
}
/** Lo que dice el globo de un número: «num-g-inflacion». null si no es uno de estos. */
export function notaDeNumero(e, tipo) {
  const x = tipo.startsWith('num-') && todos(e).find((y) => y.id === tipo.slice(4));
  return x ? { titulo: `${x.grande} ${x.que}`, lineas: x.lineas } : null;
}
