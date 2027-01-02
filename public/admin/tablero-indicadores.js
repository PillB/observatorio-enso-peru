// «Frente interno: indicadores»: escribir directamente el total de un indicador, crear uno nuevo, agregar un valor de una fecha pasada o corregirlo.
// Se guarda un valor por hora y nada vence: el último queda vigente hasta que alguien escribe otro.
import { TEMAS_INTERNOS, valoresDe } from '../assets/js/tablero/indicadores-base.js';
import { cuadroCifrado } from './tablero-cifrado.js';
import { claveNueva, editable, enviar, quizaLlego } from './tablero-guardar.js';
import { marcaFallas } from './tablero-form.js';
import { claveDe, enTandas, fallasDe, leerVarios, opcionesDe, porNombre, registroDe, temaDe } from './tablero-indicadores-datos.js';
import { abreHistorial } from './tablero-lista.js';
import { ahoraZ, aLima, api, aUtc, cuando, h, pon, tabla } from './tablero-piezas.js';

const CREAR = '+';
const cifra = (v, unidad) => `${v.toLocaleString('es-PE')}${unidad ? ` ${unidad}` : ''}`;
const boton = (texto, onclick, clase = '') => h('button', { type: 'button', class: `btn ${clase}`, onclick }, texto);
const pideTodo = () => api('registros?tipo=indicador');
const pideRegistros = async () => (await pideTodo()).registros;

/** Un campo con su etiqueta, su ayuda y el lugar de su falla: el mismo dibujo que los demás formularios de la consola. */
const campo = (id, etiqueta, control, ayuda) => h('div', { class: 'tc-campo', 'data-campo': id }, h('label', { class: 'tc-etiqueta', for: `ti-${id}` }, etiqueta),
  ayuda && h('p', { class: 'tc-ayuda', id: `ti-${id}-a` }, ayuda), control, h('p', { class: 'tc-falla', id: `ti-${id}-e` }));
const entrada = (id, mas = {}) => h('input', { id: `ti-${id}`, type: 'text', autocomplete: 'off', 'aria-describedby': `ti-${id}-a ti-${id}-e`, ...mas });
const lista = (id, opciones, onchange) => h('select', { id: `ti-${id}`, 'aria-describedby': `ti-${id}-e`, onchange }, opciones.map(([v, t]) => h('option', { value: v }, t)));

// --- El formulario ----------------------------------------------------------------------------------------------------

/** `elige({tema, clave, valor, corte, comentario})` lo llena desde la lista de abajo o para corregir un valor. */
function formulario(cx, registros, { alGuardar }) {
  const tema = lista('tema', TEMAS_INTERNOS.map((t) => [t.id, t.nombre]), () => cambiaTema());
  const indicador = lista('indicador', [], () => cambiaIndicador());
  const nombre = entrada('nombre', { maxlength: 80 }), valor = entrada('valor', { inputmode: 'decimal' }), unidad = entrada('unidad', { maxlength: 20 });
  const sentido = lista('sentido', [['peor', 'Empeora la situación'], ['mejor', 'Mejora la situación'], ['neutro', 'Ni una ni otra']]);
  const corte = entrada('corte', { type: 'datetime-local' }), comentario = h('textarea', { id: 'ti-comentario', rows: 2, maxlength: 280, 'aria-describedby': 'ti-comentario-a ti-comentario-e' });
  const deNuevo = h('div', { class: 'tc-grupo' }, campo('nombre', 'Nombre del indicador nuevo', nombre, 'Qué se cuenta, sin el número: «Colaboradores en trabajo remoto».'), campo('sentido', 'Si el número sube', sentido));
  const ahora = h('p', { class: 'tc-ayuda', role: 'status' }), alerta = h('p', { class: 'gc-error', role: 'alert' });
  const guardar = h('button', { type: 'submit', class: 'btn btn-primary' }, 'Guardar');
  const claveSuya = claveNueva(); // una por formulario: si la respuesta se pierde, guardar otra vez es el mismo indicador y no otro
  let delIntento = null; // la hora del envío que quizá llegó: repetirlo con otra sería otro valor
  let sinTocar = ''; // la hora con que se abrió: si nadie la cambia, se guarda con la de enviar

  const elegida = () => opcionesDe(tema.value, registros).find((o) => o.clave === indicador.value) ?? null;
  const ponHora = (utc) => { corte.value = aLima(utc ?? ahoraZ()); sinTocar = utc ? '' : corte.value; };
  function cambiaTema(clave) {
    const son = opcionesDe(tema.value, registros);
    pon(indicador, [...son.map((o) => h('option', { value: o.clave }, o.nombre)), h('option', { value: CREAR }, 'Crear uno nuevo…')]);
    indicador.value = clave ?? son[0]?.clave ?? CREAR;
    cambiaIndicador();
  }
  function cambiaIndicador() {
    const o = elegida();
    deNuevo.hidden = Boolean(o);
    unidad.value = o?.vigente?.unidad ?? '';
    pon(ahora, o ? (o.vigente ? diceVigente(o.vigente) : 'Todavía no tiene ningún valor.') : '');
  }
  function elige({ tema: suyo, clave, valor: v = '', corte: utc = null, comentario: dice = '' }) {
    tema.value = suyo;
    cambiaTema(clave);
    valor.value = String(v).replace('.', ',');
    comentario.value = dice ?? '';
    ponHora(utc);
    marcaFallas(form, []);
    alerta.textContent = '';
    valor.focus();
  }

  function laHora() {
    if (!corte.value) return null;
    return corte.value === sinTocar ? delIntento ?? ahoraZ() : aUtc(corte.value);
  }
  /** Lo escrito: el registro, su clave y sobre qué revisión va. */
  function lee() {
    const o = elegida(), { clave, nombre: suyo, vigente } = o ?? { clave: claveSuya, nombre: nombre.value, vigente: null };
    const registro = registroDe({ tema: tema.value, nombre: suyo, valor: valor.value, unidad: unidad.value, corte: laHora(), comentario: comentario.value, sentido: sentido.value }, vigente);
    return { clave, expectedRev: vigente ? vigente.rev : 0, registro, crea: !o, vigente };
  }
  const repetido = ({ crea, registro }) => (crea && porNombre(opcionesDe(registro.tema, registros), registro.nombre) ? [{ campo: 'nombre', mensaje: 'Ese indicador ya está en la lista de este tema: elíjalo arriba.' }] : []);

  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    const { crea, vigente, ...fila } = lee(), fallas = [...repetido({ crea, registro: fila.registro }), ...fallasDe(fila.registro, ahoraZ())];
    if (fallas.length) { alerta.textContent = marcaFallas(form, fallas).map((x) => x.mensaje).join(' ') || 'Revise lo marcado. No se guardó nada.'; return; }
    marcaFallas(form, []);
    guardar.disabled = true;
    try {
      const { ya, historial } = await enviar(cx, 'indicador', [fila]);
      await alGuardar(diceGuardado(fila.registro, vigente, { ya, historial }), { tema: fila.registro.tema, clave: fila.clave });
    } catch (e) {
      if (quizaLlego(e)) delIntento = fila.registro.corte;
      alFallar(e, form, alerta, cx);
    } finally {
      guardar.disabled = false;
    }
  }

  const alTocar = () => { delIntento = null; cx.toca(); };
  const form = h('form', { novalidate: true, onsubmit: guarda, oninput: alTocar, onchange: alTocar }, h('div', { class: 'tc-campos ti-campos' },
    campo('tema', 'Tema', tema), h('div', {}, campo('indicador', 'Indicador', indicador), ahora), deNuevo,
    campo('valor', 'Valor', valor), campo('unidad', 'Unidad (opcional)', unidad, 'Por ejemplo %. Vacía si el nombre ya dice qué se cuenta.'),
    campo('corte', 'Fecha y hora del dato', corte, 'En hora de Lima. Con una fecha pasada, el valor se agrega al historial y el más nuevo sigue vigente.'),
    campo('comentario', 'Comentario (opcional)', comentario, 'Se ve en el tablero, debajo del número. Sin nombres de personas.')), alerta, h('div', { class: 'tc-pie' }, guardar));
  cambiaTema();
  ponHora();
  return { form, elige };
}

const diceVigente = (r) => (r.valor === null ? 'Se quitó su último valor.' : `Último valor: ${cifra(r.valor, r.unidad)}, ${cuando(r.corte)}.${r.visible ? '' : ' No se ve en el tablero: vuelve al guardar un valor más nuevo.'}`);
function diceGuardado(r, vigente, { ya, historial }) {
  const que = `${r.nombre}: ${cifra(r.valor, r.unidad)}, ${cuando(r.corte)}`;
  if (ya) return `Ya estaba guardado. ${que}.`;
  if (historial) return `Guardado en el historial. ${que}. El tablero sigue con el más nuevo.`;
  return `Guardado. ${que}.${vigente && vigente.valor !== null ? ` Antes: ${cifra(vigente.valor, vigente.unidad)}.` : ''}`;
}

const CHOQUE = 'Otra persona guardó este indicador mientras usted escribía. Recargue la página para ver su valor antes de guardar el suyo.';
function alFallar(e, form, alerta, cx) {
  if (e.data?.fallas) alerta.textContent = marcaFallas(form, e.data.fallas).map((x) => x.mensaje).join(' ') || 'Revise lo marcado. No se guardó nada.';
  else if (e.data?.conflictos) alerta.textContent = CHOQUE;
  else cx.falla(e, (texto) => { alerta.textContent = texto; });
}

// --- Varios a la vez ------------------------------------------------------------------------------------------------

const FORMATO = 'Tema; Indicador; Valor; Unidad; Fecha y hora; Comentario; Si sube';
/** Pegar varias filas, ver qué se va a guardar y guardarlas juntas. */
function pegarVarios(cx, registros, { alGuardar }) {
  const area = h('textarea', { id: 'ti-pegar', class: 'tc-pegar', spellcheck: 'false', autocomplete: 'off', oninput: () => mira(), 'aria-describedby': 'ti-pegar-a' });
  const previa = h('div', { 'aria-live': 'polite' }), alerta = h('p', { class: 'gc-error', role: 'alert' });
  const guardar = h('button', { type: 'submit', class: 'btn btn-primary', disabled: true }, 'Guardar');
  const claves = new Map(); // de los que se crean: siguen siendo los mismos aunque se retoque lo pegado
  let filas = [], hechas = 0; // cuántas tandas ya entraron: al reintentar se sigue desde ahí
  const detalle = (f) => (f.fallas.length ? f.fallas.map((x) => h('p', { class: 'tc-falla' }, x.mensaje)) : `${f.crea ? 'Se crea. ' : ''}${f.registro.comentario ?? ''}`);
  const enFila = (f) => [h('td', {}, f.linea), h('th', { scope: 'row' }, f.nombre), h('td', {}, f.fallas.length ? '' : cifra(f.registro.valor, f.registro.unidad)), h('td', {}, f.fallas.length ? '' : cuando(f.registro.corte)), h('td', {}, detalle(f))];
  function mira() {
    cx.toca();
    hechas = 0;
    filas = leerVarios(area.value, { registros, ahora: ahoraZ(), claveNueva, claves });
    const malas = filas.filter((f) => f.fallas.length).length;
    guardar.disabled = !filas.length || malas > 0;
    guardar.textContent = filas.length && !malas ? `Guardar ${filas.length}` : 'Guardar';
    pon(previa, filas.length > 0 && h('div', { class: 'tc-caja', tabindex: '0', role: 'region', 'aria-label': 'Lo que se va a guardar' }, tabla(['Fila', 'Indicador', 'Valor', 'Fecha', 'Detalle'], filas.map(enFila))));
  }
  /** Entre una tanda y otra se vuelve a leer sobre qué revisión va cada uno. */
  async function manda() {
    const tandas = enTandas(filas);
    for (; hechas < tandas.length; hechas += 1) {
      const rev = new Map((hechas ? await pideRegistros() : registros).map((r) => [claveDe(r), r.rev]));
      await enviar(cx, 'indicador', tandas[hechas].map((f) => ({ clave: f.clave, expectedRev: rev.get(f.clave) ?? 0, registro: f.registro })));
    }
  }
  function cuantoEntro(e) {
    const van = enTandas(filas).slice(0, hechas).flat().length;
    if (van) return ` Se guardaron ${van} de ${filas.length}.`;
    return quizaLlego(e) ? ' Si guarda otra vez, nada se repite.' : ' No se guardó nada.';
  }
  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    guardar.disabled = area.disabled = true; // retocar lo pegado a mitad del envío volvería a empezar por la primera tanda
    try {
      await manda();
      await alGuardar(`Guardados ${filas.length} ${filas.length === 1 ? 'valor' : 'valores'}.`);
    } catch (e) {
      cx.falla(e, (texto) => { alerta.textContent = `${e.data?.conflictos ? CHOQUE : texto}${cuantoEntro(e)}`; });
    } finally {
      guardar.disabled = area.disabled = false; // también si se guardó y lo que falló fue recargar la lista
    }
  }
  return h('details', { class: 'ti-varios' }, h('summary', {}, 'Pegar varios a la vez'), h('form', { onsubmit: guarda },
    h('label', { class: 'tc-etiqueta', for: 'ti-pegar' }, 'Una fila por valor'),
    h('p', { class: 'tc-ayuda', id: 'ti-pegar-a' }, `${FORMATO}. También sirve pegar desde Excel, con las columnas en ese orden. Sin fecha, vale la hora de ahora; con fecha, así: 31/12/2026 14:30. «Si sube» dice si empeora o mejora la situación; vacía, queda como estaba, y en uno nuevo es «empeora».`), area, previa, alerta, h('div', { class: 'tc-pie' }, guardar)));
}

// --- Los que ya tienen valor ------------------------------------------------------------------------------------------

/** Los valores de un indicador, del más nuevo al más viejo, para corregir uno o quitarlo. */
async function abreValores(cx, r, { elige, guardaUno }) {
  const { revisiones, sigue } = await api(`historial?id=${encodeURIComponent(r.id)}`), alerta = h('p', { class: 'gc-error', role: 'alert' });
  const cierra = () => document.getElementById('t-dialogo').close();
  const quita = (v) => (ev) => {
    if (!ev.target.dataset.seguro) { ev.target.dataset.seguro = '1'; ev.target.textContent = 'Sí, quitarlo'; return; }
    guardaUno({ ...editable(r), corte: v.corte, valor: null, comentario: null }, r, `Se quitó el valor de ${cuando(v.corte)}.`).then(cierra).catch((e) => cx.falla(e, (texto) => pon(alerta, texto)));
  };
  const fila = (v) => [h('th', { scope: 'row' }, cuando(v.corte)), h('td', {}, cifra(v.valor, r.unidad)), h('td', {}, v.comentario ?? ''),
    h('td', {}, boton('Corregir', () => { cierra(); elige({ tema: r.tema, clave: claveDe(r), ...v }); }, 'btn-small'), ' ', boton('Quitar', quita(v), 'btn-small'))];
  const valores = valoresDe(r, revisiones).reverse();
  cx.dialogo(`Valores: ${r.nombre}`, h('div', {}, valores.length ? h('div', { class: 'tc-caja' }, tabla(['Fecha', 'Valor', 'Comentario', 'Cambiar'], valores.map(fila))) : h('p', {}, 'No tiene ningún valor.'),
    sigue && h('p', { class: 'muted' }, 'Salen los de los últimos 200 cambios. Los demás están en el historial.'), alerta));
}

function filaDe(r, acciones) {
  const chip = !r.visible ? h('span', { class: 'tc-chip' }, 'No se ve') : null;
  return h('li', { class: 'gc-item tc-fila', 'data-id': r.id }, h('div', {}, h('h3', {}, r.nombre, ' ', chip), h('p', { class: 'ti-valor' }, h('strong', {}, r.valor === null ? 'Sin valor' : cifra(r.valor, r.unidad)), ` · ${cuando(r.corte)}`),
    r.comentario && h('p', { class: 'gc-meta' }, r.comentario)), h('div', { class: 'gc-actions' }, acciones(r)));
}

export async function vistaIndicadores(raiz, cx, mensaje = '', elegido = null) {
  const { registros, ilegibles = [] } = await pideTodo();
  const alGuardar = (texto, cual) => cx.trae(() => vistaIndicadores(raiz, cx, texto, cual));
  const guardaUno = async (registro, r, texto) => { await enviar(cx, 'indicador', [{ clave: claveDe(r), expectedRev: r.rev, registro }]); await alGuardar(texto, null); };
  const f = formulario(cx, registros, { alGuardar });
  /** Cambiar de indicador con algo escrito pregunta antes, igual que salir. */
  const elige = async (que) => { if (await cx.deja()) { f.elige(que); f.form.scrollIntoView({ block: 'start' }); } };
  const acciones = (r) => [
    boton('Actualizar', () => elige({ tema: r.tema, clave: claveDe(r) }), 'btn-small'),
    boton('Valores', () => abreValores(cx, r, { elige, guardaUno }).catch(cx.falla), 'btn-small'),
    boton('Historial', () => abreHistorial(cx, 'indicador', { id: r.id, titulo: r.nombre }).catch(cx.falla), 'btn-small'),
    boton(r.visible ? 'Quitar del tablero' : 'Volver a mostrar', () => guardaUno({ ...editable(r), visible: !r.visible }, r, `${r.nombre}: ${r.visible ? 'ya no se ve en el tablero. Sus valores siguen guardados' : 'se ve otra vez'}.`).catch(cx.falla), 'btn-small'),
  ];
  const deTema = (t) => { const suyos = opcionesDe(t.id, registros).filter((o) => o.vigente); return suyos.length > 0 && h('section', {}, h('h2', {}, temaDe(t.id).nombre), h('ol', { class: 'gc-list' }, suyos.map((o) => filaDe(o.vigente, acciones)))); };
  cx.muestra();
  pon(raiz, h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, 'Indicadores del frente interno'), h('p', { class: 'muted' }, 'El último valor queda en el tablero hasta que se escriba otro, con su fecha.')),
    ilegibles.length > 0 && h('div', { class: 'tc-aviso', role: 'alert' }, h('h2', {}, `No se pueden leer ${ilegibles.length === 1 ? 'un indicador' : `${ilegibles.length} indicadores`}`), [...new Set(ilegibles.map((x) => x.dice))].map((x) => h('p', {}, x))),
    f.form, pegarVarios(cx, registros, { alGuardar }), registros.length ? TEMAS_INTERNOS.map(deTema) : !ilegibles.length && h('p', { class: 'muted' }, 'Todavía no hay ningún valor guardado.'),
    cx.me.roles.includes('admin') && cuadroCifrado(cx, (texto) => alGuardar(texto)));
  if (elegido) f.elige(elegido);
  else raiz.querySelector('h1').focus();
  cx.di(mensaje);
}
