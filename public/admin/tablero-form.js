// El único dibujante de formularios de la consola: recibe la tabla de campos de un tipo (tablero-campos.js) y devuelve
// los controles, cómo leerlos y cómo mostrar las fallas. Un campo nuevo en la tabla aparece aquí sin tocar este archivo.
import { COMUNES, fallasDeCampos, reglasDeRegistro, suprimir, TIPOS } from './tablero-campos.js';
import { conBuscador } from './tablero-lugar.js';
import { ahoraZ, aLima, aUtc, h, numeroDe } from './tablero-piezas.js';

const POCAS = 6; // hasta aquí, botones de opción; con más, una lista

// --- Leer lo escrito ------------------------------------------------------------------------------------------------

const POCOS = /^(<\s*5|menos de 5)$/i;
const lista = (s) => s.split(/[,;\s]+/).map((x) => x.trim().toUpperCase()).filter(Boolean);

const LECTURA = {
  numero: numeroDe,
  entero: numeroDe,
  utc: (s) => (s ? aUtc(s) : null),
  rango: (s) => Number(s),
  codigo: (s) => s.toUpperCase(),
  sedes: lista,
};

// --- Controles por clase de campo -----------------------------------------------------------------------------------
// Cada uno devuelve {nodo, lee()}. `nodo` lleva el id del campo para que la etiqueta y las fallas lo encuentren.

function deTexto(c, v, id, extra = {}) {
  const maxlength = c.tipo === 'texto' ? c.max : null; // en un número, `max` es el valor más alto y no cuántas letras caben
  const el = c.id === 'nota' || maxlength > 200 ? h('textarea', { id, rows: 2, maxlength, ...extra }) : h('input', { id, type: 'text', maxlength, autocomplete: 'off', ...extra });
  el.value = v === null || v === undefined ? '' : Array.isArray(v) ? v.join(', ') : String(v).replace('.', c.tipo === 'numero' ? ',' : '.');
  const lee = () => {
    const s = el.value.trim();
    if (!s && c.nulo) return null;
    return LECTURA[c.tipo] && s ? LECTURA[c.tipo](s, c) : c.tipo === 'sedes' ? [] : s;
  };
  return { nodo: el, lee };
}

/** Un total de personas: de 1 a 4 se convierte en «menos de 5» en cuanto se deja el campo. */
function deConteo(c, v, id, r) {
  const x = deTexto(c, v === null && r.suprimidos?.includes(c.id) ? 'menos de 5' : v, id, { inputmode: 'numeric' });
  x.nodo.addEventListener('change', () => { if (['1', '2', '3', '4'].includes(x.nodo.value.trim()) || POCOS.test(x.nodo.value.trim())) x.nodo.value = 'menos de 5'; });
  return { ...x, lee: () => (POCOS.test(x.nodo.value.trim()) ? 1 : x.lee()) }; // 1 solo dice «pocos»: suprimir() lo quita antes de enviar
}

const deFecha = (type, aCampo) => (c, v, id) => {
  const x = deTexto(c, '', id);
  x.nodo.type = type;
  x.nodo.value = v ? aCampo(v) : '';
  return x;
};

function deLista(c, v, id, opciones) {
  const el = h('select', { id }, h('option', { value: '' }, c.nulo ? 'Ninguna o no se sabe' : 'Elija…'), opciones.map((o) => h('option', { value: String(o.id) }, o.etiqueta)));
  el.value = v === null || v === undefined ? '' : String(v);
  return { nodo: el, lee: () => (el.value === '' ? null : LECTURA[c.tipo] ? LECTURA[c.tipo](el.value) : el.value) };
}

const marcas = (type, c, id, marcada) => h('div', { id, class: 'tc-opciones', role: type === 'radio' ? 'radiogroup' : 'group', 'aria-labelledby': `${id}-t`, tabindex: '-1' },
  c.opciones.map((o) => h('label', { class: 'tc-opcion' }, h('input', { type, name: id, value: String(o.id), checked: marcada(o.id) }), h('span', {}, o.etiqueta))));

function deOpcion(c, v, id) {
  if (c.opciones.length > POCAS) return deLista(c, v, id, c.opciones);
  const nodo = marcas('radio', c, id, (o) => o === v);
  return { nodo, lee: () => nodo.querySelector('input:checked')?.value ?? null };
}

function deVarias(c, v, id) {
  const nodo = marcas('checkbox', c, id, (o) => (v || []).includes(o));
  return { nodo, lee: () => [...nodo.querySelectorAll('input:checked')].map((x) => x.value) };
}

function deSiNo(c, v, id) {
  const el = h('input', { id, type: 'checkbox', checked: v !== false });
  return { nodo: h('label', { class: 'tc-opcion' }, el, h('span', {}, 'Sí')), lee: () => el.checked };
}

/** Un grupo de campos. Si puede faltar, una casilla lo abre: cerrado se guarda como «no hay». */
function deObjeto(c, v, id, r, ctx) {
  const dentro = dibujaCampos(c.campos, v || {}, ctx, `${id}.`);
  const casilla = c.nulo ? h('input', { type: 'checkbox', id, checked: Boolean(v) }) : null;
  const cuerpo = h('div', { class: 'tc-grupo' }, dentro.nodos);
  if (casilla) {
    cuerpo.hidden = !casilla.checked;
    casilla.addEventListener('change', () => { cuerpo.hidden = !casilla.checked; });
  }
  return {
    nodo: h('div', {}, casilla && h('label', { class: 'tc-opcion' }, casilla, h('span', {}, 'Agregar')), cuerpo),
    lee: () => (casilla && !casilla.checked ? null : dentro.lee()),
  };
}

const aLista = (que) => (c, v, id, r, ctx) => deLista(c, v, id, ctx[que]);

const CONTROLES = {
  entero: (c, v, id, r) => (c.suprime ? deConteo(c, v, id, r) : deTexto(c, v, id, { inputmode: 'numeric' })),
  numero: (c, v, id) => deTexto(c, v, id, { inputmode: 'text' }), // «numeric» esconde el signo menos en varios teléfonos
  utc: deFecha('datetime-local', aLima),
  dia: deFecha('date', (d) => d),
  sede: aLista('sedes'),
  departamento: aLista('departamentos'),
  rango: (c, v, id) => deLista(c, v, id, c.opciones),
  opcion: deOpcion,
  varias: deVarias,
  booleano: deSiNo,
  objeto: deObjeto,
  lugar: (c, v, id, r, ctx) => conBuscador(deObjeto(c, v, id, r, ctx), id),
};
const EN_GRUPO = new Set(['opcion', 'varias', 'booleano', 'objeto']);

// --- Dibujar --------------------------------------------------------------------------------------------------------

/** El campo con las opciones que admite este sitio. */
function enEsteSitio(c, ctx) {
  const menos = ctx.me && c.quita?.(ctx.me);
  return menos ? { ...c, ayuda: menos.ayuda, opciones: c.opciones.filter((o) => !menos.opciones.includes(o.id)) } : c;
}

function dibujaCampo(campo, r, ctx, prefijo) {
  const c = enEsteSitio(campo, ctx);
  const id = prefijo + c.id;
  const control = (CONTROLES[c.control ?? c.tipo] || deTexto)(c, r[c.id], id, r, ctx);
  const describe = `${c.ayuda ? `${id}-a ` : ''}${id}-e`;
  (control.nodo.matches('input, select, textarea, [role]') ? control.nodo : control.nodo.querySelector('input'))?.setAttribute('aria-describedby', describe);
  const grupo = EN_GRUPO.has(c.tipo) && !control.nodo.matches('select');
  const titulo = grupo ? h('p', { class: 'tc-etiqueta', id: `${id}-t` }, c.etiqueta) : h('label', { class: 'tc-etiqueta', for: id }, c.etiqueta);
  const nodo = h('div', { class: `tc-campo tc-de-${c.tipo}`, 'data-campo': id }, titulo, c.ayuda && h('p', { class: 'tc-ayuda', id: `${id}-a` }, c.ayuda), control.nodo, h('p', { class: 'tc-falla', id: `${id}-e` }));
  return { c, nodo, lee: control.lee };
}

/** Lo que vale un campo que no se muestra: nada, según su clase. */
const oculto = (c) => (c.tipo === 'varias' ? [] : c.tipo === 'fijo' ? c.valor : null);

function dibujaCampos(campos, r, ctx, prefijo = '') {
  const partes = campos.filter((c) => c.tipo !== 'fijo' && !c.automatico).map((c) => dibujaCampo(c, r, ctx, prefijo));
  const fijos = Object.fromEntries(campos.filter((c) => c.tipo === 'fijo').map((c) => [c.id, c.valor]));
  const crudo = () => Object.fromEntries(partes.map((p) => [p.c.id, p.lee()]));
  const refresca = () => { const v = crudo(); for (const p of partes) if (p.c.visible) p.nodo.hidden = !p.c.visible(v); };
  const lee = () => { const v = crudo(); return { ...fijos, ...Object.fromEntries(partes.map((p) => [p.c.id, p.c.visible && !p.c.visible(v) ? oculto(p.c) : v[p.c.id]])) }; };
  refresca();
  return { nodos: partes.map((p) => p.nodo), lee, refresca };
}

/** Los campos que la persona llena de un tipo. `sin`: los que ya se eligieron fuera del formulario (la sede). */
function camposDe(tipo, sin) {
  const [corte, nota] = COMUNES;
  return [...TIPOS[tipo].campos.filter((c) => !sin.includes(c.id)), ...(TIPOS[tipo].sinNota ? [] : [nota]), corte];
}

function limpiaFallas(form) {
  for (const p of form.querySelectorAll('.tc-falla')) p.textContent = '';
  for (const el of form.querySelectorAll('[aria-invalid]')) el.removeAttribute('aria-invalid');
}

/** Escribe cada falla junto a su campo y lleva el foco a la primera. Devuelve las que no tienen un campo a la vista. */
export function marcaFallas(form, fallas) {
  limpiaFallas(form);
  const sueltas = [];
  let primero = null;
  for (const f of fallas) {
    const caja = form.querySelector(`[data-campo="${CSS.escape(f.campo)}"]`);
    if (!caja || caja.closest('[hidden]')) { sueltas.push(f); continue; }
    const aviso = caja.querySelector(':scope > .tc-falla');
    if (!aviso.textContent) aviso.textContent = f.mensaje;
    const control = caja.querySelector('input, select, textarea');
    control.setAttribute('aria-invalid', 'true');
    primero ??= control;
  }
  primero?.focus();
  return sueltas;
}

/**
 * El formulario de un tipo.
 *   inicial: valores de partida; sin: campos que no se preguntan; ctx: {sedes, departamentos} para las listas
 * → {nodo, lee(ahora): registro listo para enviar; `ahora` es la hora que lleva si la persona no escribió otra}
 */
export function formulario(tipo, inicial, { sin = [], ctx }) {
  const abierta = aLima(ahoraZ());
  const partes = dibujaCampos(camposDe(tipo, sin), { ...inicial, corte: inicial.corte ?? ahoraZ() }, ctx);
  const caja = h('div', { class: 'tc-campos', onchange: () => partes.refresca() }, partes.nodos);
  const lee = (ahora = ahoraZ()) => {
    const r = partes.lee();
    // La hora que nadie tocó es «ahora», la de enviar y no la de abrir.
    if (r.corte && aLima(r.corte) === abierta) r.corte = ahora;
    if (TIPOS[tipo].sinNota) r.nota = '';
    return tipo === 'salud_personal' ? suprimir(r) : r;
  };
  return { nodo: caja, lee };
}

/** Las mismas reglas del servidor, antes de enviar. Lo del navegador es comodidad: el servidor las repite todas. */
export function validar(tipo, r) {
  const estructura = fallasDeCampos([...COMUNES, ...TIPOS[tipo].campos], r);
  return estructura.length ? estructura : reglasDeRegistro(tipo, r);
}
