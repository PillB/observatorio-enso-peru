// Llenar y guardar uno o varios registros: el formulario, sus fallas y el choque con lo que guardó otra persona.
import { camposEditables, TIPOS } from './tablero-campos.js';
import { formulario, marcaFallas, validar } from './tablero-form.js';
import { ahoraZ, api, cuando, h, mostrar } from './tablero-piezas.js';

const DEL_SERVIDOR = ['tipo', 'id', 'rev', 'autor'];
/** Un registro del servidor sin lo que pone el servidor: lo que se vuelve a enviar. */
export const editable = (r) => Object.fromEntries(Object.entries(r).filter(([k]) => !DEL_SERVIDOR.includes(k)));

/** Envía una o varias filas. Una sola va por `registros`; varias, por `lote`: todas o ninguna. */
export function enviar(cx, tipo, filas) {
  const base = { tipo, demo: cx.me.modo === 'demo' };
  return filas.length === 1 ? api('registros', { ...base, ...filas[0] }) : api('registros/lote', { ...base, filas });
}

// --- Choque entre dos personas ----------------------------------------------------------------------------------------

function comparacion(tipo, vigente, mia) {
  const campos = camposEditables(tipo).filter((c) => !c.automatico && !(TIPOS[tipo].clave || []).includes(c.id));
  const fila = (c) => {
    const otra = mostrar(c, vigente[c.id], vigente), esta = mostrar(c, mia[c.id], mia);
    const clase = otra !== esta && c.id !== 'corte' ? 'tc-distinto' : null;
    return h('tr', {}, h('th', { scope: 'row' }, c.etiqueta), h('td', { class: clase }, otra), h('td', { class: clase }, esta));
  };
  return h('div', { class: 'tc-caja', tabindex: '0', role: 'region', 'aria-label': 'Las dos versiones' }, h('table', { class: 'tc-tabla' },
    h('thead', {}, h('tr', {}, h('td'), h('th', { scope: 'col' }, `La guardada: ${vigente.autor}, ${cuando(vigente.corte)}`), h('th', { scope: 'col' }, 'La suya'))),
    h('tbody', {}, campos.map(fila))));
}

/** Las dos versiones lado a lado. Lo escrito sigue en el formulario: elegir no borra nada hasta guardar. */
function panelConflicto(tipo, conflictos, filas, { mia, otra }) {
  const uno = conflictos.length === 1;
  return h('section', { class: 'tc-aviso', 'aria-labelledby': 't-choque' },
    h('h2', { id: 't-choque', tabindex: '-1' }, uno ? 'Otra persona guardó este dato mientras usted escribía' : `Otra persona guardó ${conflictos.length} de estos datos mientras usted escribía`),
    h('p', {}, 'Lo suyo no se perdió. Compare y elija.'),
    conflictos.map((c) => [uno ? null : h('h3', {}, c.id.split(':').slice(1).join(' ')), comparacion(tipo, c.vigente, filas[c.fila].registro)]),
    h('div', { class: 'gc-actions' }, h('button', { type: 'button', class: 'btn btn-primary', onclick: mia }, uno ? 'Guardar la mía' : 'Guardar las mías'),
      h('button', { type: 'button', class: 'btn', onclick: otra }, uno ? 'Quedarme con la guardada' : 'Quedarme con las guardadas')));
}

// --- El formulario ----------------------------------------------------------------------------------------------------

function paraQuien(destinos) {
  if (destinos.length < 2) return { nodo: null, elegidos: () => destinos, quita() {} };
  const casillas = destinos.map((d) => h('input', { type: 'checkbox', checked: true, value: d.ambito }));
  const nodo = h('fieldset', { class: 'tc-para' }, h('legend', {}, 'Se guarda lo mismo para'),
    h('p', { class: 'tc-ayuda' }, 'Quite las que están distinto y llénelas después, una por una.'),
    h('div', { class: 'tc-opciones' }, destinos.map((d, i) => h('label', { class: 'tc-opcion' }, casillas[i], h('span', {}, d.titulo)))));
  return {
    nodo,
    elegidos: () => destinos.filter((d, i) => casillas[i].checked),
    quita: (ids) => destinos.forEach((d, i) => { if (ids.has(d.id)) casillas[i].checked = false; }),
  };
}

/** Las fallas de las filas, una vez cada una. Con varias sedes, dice de cuál es si no es de todas. */
function juntaFallas(fallas, elegidos) {
  const por = new Map();
  for (const f of fallas) {
    const k = `${f.campo}|${f.mensaje}`;
    por.set(k, { ...f, filas: [...(por.get(k)?.filas || []), f.fila] });
  }
  return [...por.values()].map((f) => (f.filas.length === elegidos.length ? f
    : { ...f, mensaje: `${f.filas.map((i) => elegidos[i].ambito).join(', ')}: ${f.mensaje}` }));
}

/**
 * Abre el formulario para `destinos` ({ambito, id, titulo, rev, clave}); con uno solo parte de `inicial`.
 *   termina(mensaje): se guardó o se eligió lo guardado; vuelve(): sin guardar
 */
export function abreFormulario(raiz, cx, tipo, destinos, inicial, { termina, vuelve }) {
  const { clave } = TIPOS[tipo];
  const nuevo = destinos.length === 1 && !destinos[0].id;
  // «20» en el equipo de seguridad es solo el departamento: la función y el turno se preguntan.
  const sin = nuevo || !clave ? [] : clave.slice(0, destinos[0].ambito.split(':').length);
  const f = formulario(tipo, inicial, { sin, ctx: cx });
  const para = paraQuien(destinos);
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const extra = h('div');
  const boton = h('button', { type: 'submit', class: 'btn btn-primary' }, 'Guardar');
  let revisado = null;

  const filaDe = (d, r) => {
    const partes = sin.length ? Object.fromEntries(sin.map((k, i) => [k, d.ambito.split(':')[i]])) : {};
    return { expectedRev: d.rev, registro: { ...r, ...partes }, ...(d.clave ? { clave: d.clave } : {}), ...(revisado?.checked ? { revisado: true } : {}) };
  };

  function muestraFallas(fallas, elegidos) {
    const sueltas = marcaFallas(form, juntaFallas(fallas, elegidos));
    alerta.textContent = sueltas.length ? sueltas.map((x) => x.mensaje).join(' ') : 'Revise lo marcado. No se guardó nada.';
  }

  function alChoque(e, filas, elegidos) {
    const lista = e.data.conflictos.map((c) => ({ ...c, d: elegidos[c.fila] }));
    const ids = new Set(lista.map((c) => c.d.id ?? c.id));
    const mia = () => { for (const c of lista) c.d.rev = c.vigente.rev; form.requestSubmit(); };
    const otra = () => {
      if (lista.length === elegidos.length) { termina('Quedó lo que guardó la otra persona.'); return; }
      para.quita(ids);
      extra.replaceChildren();
      form.requestSubmit();
    };
    extra.replaceChildren(panelConflicto(tipo, lista, filas, { mia, otra }));
    extra.querySelector('h2').focus();
  }

  /** Tras tres confirmaciones iguales, el servidor pide mirar campo por campo. */
  function pideRevision(e) {
    revisado = h('input', { type: 'checkbox' });
    extra.replaceChildren(h('div', { class: 'tc-aviso' }, h('p', {}, e.message), h('label', { class: 'tc-opcion' }, revisado, h('span', {}, 'Revisé cada campo y sigue igual'))));
    revisado.focus();
  }

  function alFallar(e, filas, elegidos) {
    if (e.data.fallas) return muestraFallas(e.data.fallas, elegidos);
    if (e.data.conflictos) return alChoque(e, filas, elegidos);
    if (e.data.revisar) return pideRevision(e);
    if (e.status === 401) cx.sinSesion();
    alerta.textContent = e.message;
    return undefined;
  }

  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    const elegidos = para.elegidos(), r = f.lee();
    if (!elegidos.length) { alerta.textContent = 'Elija al menos una sede.'; return; }
    const filas = elegidos.map((d) => filaDe(d, r));
    const fallas = filas.flatMap((x, fila) => validar(tipo, x.registro).map((y) => ({ fila, ...y })));
    if (fallas.length) { muestraFallas(fallas, elegidos); return; }
    boton.disabled = true;
    try {
      await enviar(cx, tipo, filas);
      termina(`Guardado a las ${cuando(ahoraZ()).split(' ').at(-1)}: ${elegidos.length === 1 ? elegidos[0].titulo || 'registro nuevo' : `${elegidos.length} registros`}.`);
    } catch (e) {
      alFallar(e, filas, elegidos);
    } finally {
      boton.disabled = false;
    }
  }

  const form = h('form', { novalidate: true, onsubmit: guarda }, para.nodo, f.nodo, extra, alerta,
    h('div', { class: 'tc-pie' }, boton, h('button', { type: 'button', class: 'btn', onclick: vuelve }, 'Volver sin guardar')));
  const titulo = nuevo ? `${TIPOS[tipo].titulo}: nuevo` : destinos.length === 1 ? destinos[0].titulo : `${TIPOS[tipo].titulo}: ${destinos.length} a la vez`;
  raiz.replaceChildren(h('div', { class: 'tc-cab' }, h('h1', {}, titulo)), form);
  form.querySelector('.tc-campos input, .tc-campos select, .tc-campos textarea').focus();
}

export const claveNueva = () => crypto.randomUUID();
