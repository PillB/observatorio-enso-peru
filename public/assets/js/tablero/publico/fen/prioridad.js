// Qué departamentos van primero: cuántas alertas tiene cada uno a la vez, cuáles son y con qué regla se cuentan.
//
// El conteo lo hace python/tools/tablero_fen_peligro.py. Aquí no se suma ni se pondera nada: no es un índice de gravedad.
import { html } from '../../../lib/dom.js';

export const CAPA = 'alertas';
const PRIMEROS = 3;
export const CAUTELA = 'Todas las alertas valen uno: el número dice cuántos problemas hay a la vez, no qué tan grave es cada uno. '
  + 'En un empate va antes el que tiene más alertas de producción. Un departamento grande suma con más facilidad, y un mismo hecho puede sumar varias veces: '
  + 'el huaico de San Gabán le da a Puno el huaico, la vía cortada y los fallecidos.';

/** El conteo como un indicador más, para que el mapa y la lista lo dibujen igual que a los otros. */
export function indicadorAlertas({ alertas, departamentos }, corte) {
  return {
    id: CAPA, titulo: 'Alertas a la vez, por departamento', corto: '', cortoDepartamento: `Alertas a la vez, de ${alertas.length}`, estado: 'vigente',
    valor: departamentos[0].total, unidad: 'alertas', corte, porDepartamento: Object.fromEntries(departamentos.map((d) => [d.ubigeo, d.total])),
    orden: departamentos.map((d) => d.ubigeo),
    cuenta: `cuántas de ${alertas.length} alertas se cumplen a la vez en cada departamento`, fuente: 'conteo propio con las fuentes de cada alerta', url: '', nota: CAUTELA,
  };
}

/** Las alertas de un departamento, juntas por tema: [[tema, [nombres]]]. */
export function porTema(dep, alertas) {
  const temas = new Map();
  for (const a of alertas.filter((x) => dep.alertas.includes(x.id))) temas.set(a.tema, [...(temas.get(a.tema) || []), a.nombre]);
  return [...temas];
}

const nombres = (ids, alertas, campo = 'nombre') => alertas.filter((a) => ids.includes(a.id)).map((a) => a[campo]).join(', ');

/** La fila de botones de la vista única: los que tienen más alertas, y el enlace a la lista completa. */
export function primerosEnPeligro({ departamentos }, ruta, elegido) {
  const boton = (d) => html`<button type="button" data-prio="${d.ubigeo}" aria-pressed="${String(d.ubigeo === elegido)}">${d.nombre} <b>${d.total}</b></button>`;
  return html`<span>Más alertas a la vez</span>${departamentos.slice(0, PRIMEROS).map(boton)}<a href="${ruta}">Ver los ${departamentos.length}</a>`;
}

const NO_PRUEBA = 'Ahí, que un departamento no aparezca no prueba que no pase.';
const parciales = (alertas, campo) => alertas.filter((a) => a.parcial).map((a) => a[campo]).join(', ');

/** La clave del mapa de alertas: qué es más color y qué alertas no cubren todo el país. */
export const claveAlertas = ({ alertas }) => `Más color: más alertas, no más gravedad. Fuentes parciales: ${parciales(alertas, 'corto')}. ${NO_PRUEBA}`;

/** Bajo el mapa de alertas: cuáles son las del departamento elegido o, si no hay ninguno, las del primero. */
export function cuales({ alertas, departamentos }, elegido) {
  const d = departamentos.find((x) => x.ubigeo === elegido) || departamentos[0];
  const falta = d.sinDato.length ? ` Sin dato: ${nombres(d.sinDato, alertas, 'corto')}.` : '';
  return html`<strong>${d.nombre}, ${d.total} de ${alertas.length}:</strong> ${nombres(d.alertas, alertas, 'corto')}.${falta}`;
}

function fila(d, alertas) {
  return html`<tr data-dep="${d.ubigeo}"><th scope="row">${d.nombre}</th><td><strong class="fen-num">${d.total}</strong> <span class="small">de ${alertas.length}, ${d.produccion} de producción</span></td>
    <td>${porTema(d, alertas).map(([tema, cuales]) => html`<div><strong>${tema}:</strong> ${cuales.join(', ')}</div>`)}</td>
    <td class="small">${d.sinDato.length ? nombres(d.sinDato, alertas) : 'ninguna de las que se miden en todo el país'}</td></tr>`;
}

/** La página «Prioridad»: todos los departamentos en orden y la regla de cada alerta, con el enlace a su dato. */
export function paginaPrioridad({ alertas, departamentos }, rutaDe) {
  return html`<section class="card" aria-labelledby="fen-pri-h"><h3 id="fen-pri-h">Departamentos, del que tiene más alertas al que tiene menos</h3>
    <p class="small">${CAUTELA}</p><p class="small"><strong>Fuentes parciales:</strong> ${parciales(alertas, 'nombre')}. ${NO_PRUEBA}</p>
    <div class="table-wrap" role="region" tabindex="0" aria-labelledby="fen-pri-h"><table class="fen-res"><thead><tr><th scope="col">Departamento</th><th scope="col">Alertas a la vez</th><th scope="col">Cuáles</th><th scope="col">Sin dato</th></tr></thead>
    <tbody>${departamentos.map((d) => fila(d, alertas))}</tbody></table></div></section>
    <section class="card" aria-labelledby="fen-reg-h"><h3 id="fen-reg-h">Cuándo se cuenta cada alerta</h3>
    <ul class="fen-reglas">${alertas.map((a) => html`<li><strong>${a.tema}, ${a.nombre}.</strong> ${a.regla}${a.parcial ? ` Fuente parcial: ${a.parcial}.` : ''} <a href="${rutaDe(a.indicador)}">Ver el dato<span class="visually-hidden"> de ${a.nombre}</span></a></li>`)}</ul></section>`;
}
