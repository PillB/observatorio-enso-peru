// Configuración del tablero, solo para quien lo administra: vencimientos, orden de los peligros y cortes de las reglas.
import { TIPOS } from './tablero-campos.js';
import { api, cuando, h, numeroDe, pon } from './tablero-piezas.js';

const REGLA = {
  'C2.radioKm': ['Radio de estaciones cercanas (km)', 'Hasta qué distancia una estación de lluvia o de río cuenta para una sede.'],
  'C5.crecimiento': ['Aumento del dengue que llama la atención', '0,2 es 20 % en una semana.'],
  'P.accion': ['Probabilidad desde la que conviene actuar', '0,2 es 20 %.'],
};

function campo(id, etiqueta, ayuda, valor) {
  const input = h('input', { id, type: 'text', inputmode: 'text', autocomplete: 'off', 'aria-describedby': `${id}-a ${id}-e`, value: String(valor).replace('.', ',') });
  return { id, input, nodo: h('div', { class: 'tc-campo tc-num', 'data-campo': id }, h('label', { class: 'tc-etiqueta', for: id }, etiqueta), h('p', { class: 'tc-ayuda', id: `${id}-a` }, ayuda), input, h('p', { class: 'tc-falla', id: `${id}-e` })) };
}

/** La lista de peligros, que se ordena con dos botones: funciona igual con teclado, dedo o lector de pantalla. */
function peligros(iniciales, alMover) {
  let lista = [...iniciales].sort((a, b) => a.orden - b.orden).map((p) => ({ ...p }));
  const nodo = h('ol', { class: 'gc-list' });
  function mueve(i, d) {
    const j = i + d;
    if (j < 0 || j >= lista.length) return;
    [lista[i], lista[j]] = [lista[j], lista[i]];
    dibuja();
    alMover();
    nodo.children[j].querySelector(d < 0 ? '[data-sube]' : '[data-baja]').focus();
  }
  const dibuja = () => pon(nodo, lista.map((p, i) => h('li', { class: 'gc-item tc-fila' }, h('h3', {}, `${i + 1}. ${p.nombre}`), h('div', { class: 'gc-actions' },
    h('button', { type: 'button', class: 'btn btn-small', 'data-sube': true, 'aria-label': `Subir ${p.nombre}`, onclick: () => mueve(i, -1) }, 'Subir'),
    h('button', { type: 'button', class: 'btn btn-small', 'data-baja': true, 'aria-label': `Bajar ${p.nombre}`, onclick: () => mueve(i, 1) }, 'Bajar')))));
  dibuja();
  return { nodo, lee: (origen) => lista.map((p, i) => ({ ...p, orden: i + 1, origen })) };
}

function marca(form, fallas) {
  let primero = null;
  for (const c of form.querySelectorAll('[data-campo]')) {
    const f = fallas.find((x) => x.campo === c.dataset.campo);
    c.querySelector('.tc-falla').textContent = f ? f.mensaje : '';
    const input = c.querySelector('input');
    input.toggleAttribute('aria-invalid', false);
    if (f) { input.setAttribute('aria-invalid', 'true'); primero ??= input; }
  }
  primero?.focus();
}

export async function vistaConfig(raiz, cx, mensaje = '') {
  const { rev, config, autor, guardadoEn } = await api('config');
  const horas = Object.entries(config.maxHoras).map(([t, v]) => campo(`maxHoras.${t}`, TIPOS[t].titulo, 'Horas que vale cada dato.', v));
  const reglas = Object.entries(config.reglas).map(([k, v]) => campo(`reglas.${k}`, ...(REGLA[k] || [k, 'Número de la regla.']), v));
  const orden = peligros(config.peligros, cx.toca);
  const votada = h('input', { type: 'checkbox', checked: config.peligros.every((p) => p.origen === 'votacion') });
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const lee = (campos, pre) => Object.fromEntries(campos.map((c) => [c.id.slice(pre.length), numeroDe(c.input.value.trim(), { min: 0, max: 8760 })]));

  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    const nueva = { maxHoras: lee(horas, 'maxHoras.'), peligros: orden.lee(votada.checked ? 'votacion' : 'provisional'), reglas: lee(reglas, 'reglas.') };
    const malas = Object.entries(nueva.reglas).filter(([, v]) => typeof v !== 'number').map(([k]) => ({ campo: `reglas.${k}`, mensaje: 'Escriba un número.' }));
    if (malas.length) { marca(form, malas); return; }
    try {
      await api('config', { expectedRev: rev, config: nueva });
      await vistaConfig(raiz, cx, 'Configuración guardada. Las pantallas la toman en el próximo minuto.');
    } catch (e) {
      if (e.status === 401) cx.sinSesion();
      marca(form, e.data?.fallas || []);
      alerta.textContent = e.status === 409 ? 'Otra persona cambió la configuración. Copie sus cambios, recargue la página y vuelva a hacerlos.' : e.message;
    }
  }

  const form = h('form', { novalidate: true, onsubmit: guarda, oninput: cx.toca, onchange: cx.toca },
    h('h2', { class: 'dc-h' }, 'Cuánto vale cada dato'), h('div', { class: 'tc-campos' }, horas.map((c) => c.nodo)),
    h('h2', { class: 'dc-h' }, 'Orden de los peligros'), h('label', { class: 'tc-opcion' }, votada, h('span', {}, 'Este orden salió de la votación')), h('p', { class: 'tc-ayuda' }, 'Sin marcar, las pantallas dicen que es provisional.'), orden.nodo,
    h('h2', { class: 'dc-h' }, 'Cortes de las reglas'), h('div', { class: 'tc-campos' }, reglas.map((c) => c.nodo)),
    alerta, h('div', { class: 'tc-pie' }, h('button', { type: 'submit', class: 'btn btn-primary' }, 'Guardar la configuración')));
  cx.muestra();
  pon(raiz, h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, 'Configuración'), h('p', { class: 'muted' }, rev ? `Último cambio: ${autor}, ${cuando(guardadoEn)}.` : 'Valores provisionales: nadie los confirmó todavía.')), form);
  cx.di(mensaje);
  raiz.querySelector('h1').focus();
}
