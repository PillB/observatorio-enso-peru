// La lista de un tipo de registro: qué está al día, qué venció, qué nunca se reportó, y cómo se carga cada cosa.
import { camposEditables, TIPOS } from './tablero-campos.js';
import { abreCatalogo } from './tablero-catalogo.js';
import { abreFormulario, claveNueva, editable, enviar } from './tablero-guardar.js';
import { ahoraZ, api, cuando, h, mostrar, pon, urlDe } from './tablero-piezas.js';

const PALABRA = { vigente: 'Al día', vencido: 'Venció', falta: 'Sin reporte', fijo: 'Guardado' };
const CONFIRMACIONES_MAX = 3; // a la cuarta, el servidor pide revisar campo por campo
const BUSCA_DESDE = 12;

const nombreSede = (cx, codigo) => { const s = cx.sedes.find((x) => x.id === codigo); return s ? s.etiqueta : codigo; };
const nombreDep = (cx, codigo) => cx.departamentos.find((x) => x.id === codigo)?.etiqueta ?? codigo;

const palabraDe = (tipo, campo, valor) => TIPOS[tipo].campos.find((c) => c.id === campo).opciones?.find((o) => o.id === valor)?.etiqueta ?? valor;

/** El título de una fila: la sede, el departamento (con su función y turno) o el texto propio del registro. */
function tituloDe(cx, tipo, ambito, r) {
  const { clave } = TIPOS[tipo];
  if (tipo === 'sede') return `${r.sede} · ${r.nombre}`;
  if (!clave) return r.titulo || r.hecho;
  const [primero, ...resto] = ambito.split(':');
  if (clave[0] === 'sede') return nombreSede(cx, primero);
  return [nombreDep(cx, primero), ...resto.map((v, i) => palabraDe(tipo, clave[i + 1], v))].join(' · ');
}

/** Una fila por registro y una por cada lugar que nunca reportó. Primero lo que falta. */
export function filasDe(cx, tipo, data) {
  const vencidos = new Set(data.faltantes.filter((f) => f.ultimoCorte).map((f) => f.ambito));
  const ambito = (r) => r.id.slice(tipo.length + 1);
  const hay = data.registros.map((r) => {
    const estado = data.maxHoras === null ? 'fijo' : vencidos.has(ambito(r)) ? 'vencido' : 'vigente';
    return { ambito: ambito(r), id: r.id, rev: r.rev, r, estado, confirmaciones: data.confirmaciones[r.id] || 0, titulo: tituloDe(cx, tipo, ambito(r), r), clave: TIPOS[tipo].libre ? ambito(r) : null };
  });
  const nunca = data.faltantes.filter((f) => !f.ultimoCorte)
    .map((f) => ({ ambito: f.ambito, id: `${tipo}:${f.ambito}`, rev: 0, r: null, estado: 'falta', confirmaciones: 0, titulo: tituloDe(cx, tipo, f.ambito, null) }));
  const orden = { falta: 0, vencido: 1, vigente: 2, fijo: 2 };
  return [...nunca, ...hay].sort((a, b) => orden[a.estado] - orden[b.estado] || a.titulo.localeCompare(b.titulo, 'es'));
}

/** Los valores en una línea: lo que se confirma o se edita, sin la clave ni lo vacío. */
export function resumen(tipo, r) {
  const clave = TIPOS[tipo].clave || [];
  const campos = camposEditables(tipo).filter((c) => !c.automatico && c.id !== 'corte' && !clave.includes(c.id) && !['titulo', 'hecho'].includes(c.id));
  const dice = (c) => (r[c.id] === null && c.suprime) || !(r[c.id] === null || r[c.id] === '' || r[c.id].length === 0);
  return campos.filter(dice).map((c) => `${c.etiqueta}: ${mostrar(c, r[c.id], r)}`).join(' · ');
}

// --- Historial ------------------------------------------------------------------------------------------------------

export async function abreHistorial(cx, tipo, f) {
  const { revisiones } = await api(`historial?id=${encodeURIComponent(f.id)}`);
  cx.dialogo(`Historial: ${f.titulo}`, h('ol', { class: 'gc-list' }, revisiones.map((x) => h('li', { class: 'gc-item' },
    h('p', {}, h('strong', {}, cuando(x.corte)), ` · ${x.autor}${x.confirmaciones ? ' · confirmado sin cambios' : ''}`), h('p', { class: 'gc-summary' }, resumen(tipo, x))))));
}

// --- «Sin cambios desde la última carga» -----------------------------------------------------------------------------

/** Muestra los valores que se van a confirmar: nadie renueva un dato sin verlo. */
function abreConfirmar(raiz, cx, tipo, filas, { termina, vuelve }) {
  const puede = (f) => f.confirmaciones < CONFIRMACIONES_MAX;
  const casillas = new Map(filas.map((f) => [f, h('input', { type: 'checkbox', checked: puede(f), disabled: !puede(f), 'aria-label': `Confirmar ${f.titulo}` })]));
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const boton = h('button', { type: 'submit', class: 'btn btn-primary' }, 'Siguen igual: confirmar');
  async function confirma(ev) {
    ev.preventDefault();
    const van = filas.filter((f) => casillas.get(f).checked);
    if (!van.length) { alerta.textContent = 'Marque al menos una fila.'; return; }
    boton.disabled = true;
    try {
      await enviar(cx, tipo, van.map((f) => ({ expectedRev: f.rev, registro: { ...editable(f.r), corte: ahoraZ() }, ...(f.clave ? { clave: f.clave } : {}) })));
      termina(`${van.length === 1 ? 'Confirmado 1 registro' : `Confirmados ${van.length} registros`} con la hora de ahora.`);
    } catch (e) {
      if (e.status === 401) cx.sinSesion();
      alerta.textContent = e.data.conflictos ? 'Otra persona cambió alguno de estos datos. Vuelva a la lista para verlo.' : e.message;
      boton.disabled = false;
    }
  }
  const fila = (f) => h('tr', {}, h('td', {}, casillas.get(f)), h('th', { scope: 'row' }, f.titulo), h('td', {}, resumen(tipo, f.r) || 'Sin detalle'),
    h('td', {}, puede(f) ? cuando(f.r.corte) : 'Se confirmó 3 veces: ábralo y revise cada campo'));
  raiz.replaceChildren(h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, '¿Sigue todo igual?'), h('p', { class: 'muted' }, 'Lea cada valor. Quite la marca de lo que cambió y edítelo después.')),
    h('form', { onsubmit: confirma }, h('div', { class: 'tc-caja' }, h('table', { class: 'tc-tabla' },
      h('thead', {}, h('tr', {}, ['', 'Lugar', 'Lo que se confirma', 'Último dato'].map((t) => (t ? h('th', { scope: 'col' }, t) : h('td'))))), h('tbody', {}, filas.map(fila)))),
    alerta, h('div', { class: 'tc-pie' }, boton, h('button', { type: 'button', class: 'btn', onclick: vuelve }, 'Volver sin confirmar'))));
  boton.focus();
}

// --- La lista -------------------------------------------------------------------------------------------------------

const cuenta = (filas, e) => filas.filter((f) => f.estado === e).length;

function balance(filas, data) {
  if (data.maxHoras === null) return `${filas.length} ${filas.length === 1 ? 'registro' : 'registros'}`;
  const [dia, vencidas, faltan] = ['vigente', 'vencido', 'falta'].map((e) => cuenta(filas, e));
  return `${dia} de ${filas.length} al día${vencidas ? `; ${vencidas} ${vencidas === 1 ? 'venció' : 'vencieron'}` : ''}${faltan ? `; ${faltan} sin reporte` : ''}. Cada dato vale ${data.maxHoras} horas.`;
}

const boton = (texto, onclick, clase = '') => h('button', { type: 'button', class: `btn ${clase}`, onclick }, texto);

function filaLista(f, tipo, acciones) {
  return h('li', { class: 'gc-item tc-fila', 'data-id': f.id },
    h('div', {}, h('h2', {}, f.titulo, ' ', h('span', { class: `tc-chip tc-chip-${f.estado}` }, PALABRA[f.estado])), f.r ? h('p', { class: 'gc-summary' }, resumen(tipo, f.r)) : null,
      f.r ? h('p', { class: 'gc-meta' }, `Dato de ${cuando(f.r.corte)} · ${f.r.autor}`) : null),
    h('div', { class: 'gc-actions' }, acciones(f)));
}

/** Los tipos que no salen de la lista de sedes: se agregan con «Nuevo». */
const seAgrega = (tipo) => TIPOS[tipo].clave?.join() !== 'sede' || tipo === 'sede';
const NUEVO = { sede: 'Agregar una sede', medida: 'Agregar una medida', registro_externo: 'Agregar un hecho' };

export async function vistaTipo(raiz, cx, tipo, mensaje = '') {
  const data = await api(`registros?tipo=${tipo}`);
  if (tipo === 'sede') cx.ponSedes(data.registros);
  const filas = filasDe(cx, tipo, data);
  const vuelve = (texto = '') => vistaTipo(raiz, cx, tipo, texto).catch(cx.falla);
  const fin = { termina: vuelve, vuelve: () => vuelve() };
  const llena = (destinos, r) => abreFormulario(raiz, cx, tipo, destinos, r ? editable(r) : {}, fin);
  const nuevo = () => abreFormulario(raiz, cx, tipo, [{ ambito: '', id: null, titulo: '', rev: 0, clave: TIPOS[tipo].libre ? claveNueva() : null }], {}, fin);
  const acciones = (f) => [
    boton(f.r ? 'Editar' : 'Llenar', () => llena([f], f.r && { ...f.r, corte: undefined }), 'btn-small'),
    f.r && boton('Historial', () => abreHistorial(cx, tipo, f).catch(cx.falla), 'btn-small'),
  ];
  const abre = {
    juntas: (nunca) => llena(nunca), nuevo, confirmar: (cuales) => abreConfirmar(raiz, cx, tipo, cuales, fin), pegar: () => abreCatalogo(raiz, cx, data.registros, fin),
  };
  const lista = h('ol', { class: 'gc-list' }, filas.map((f) => filaLista(f, tipo, acciones)));
  pon(raiz,
    h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, TIPOS[tipo].titulo), h('p', { class: 'muted' }, balance(filas, data))),
    barra(tipo, filas, data, abre), filas.length > BUSCA_DESDE && buscador(lista, filas),
    filas.length ? lista : h('p', { class: 'muted' }, vacio(tipo, cx)));
  cx.di(mensaje);
  (raiz.querySelector('.tc-barra .btn-primary') || raiz.querySelector('h1')).focus();
}

/** Lo que se puede hacer con el tipo entero. El botón destacado es el siguiente paso de la mañana. */
function barra(tipo, filas, data, abre) {
  const nunca = filas.filter((f) => f.estado === 'falta'), confirmables = data.maxHoras === null ? [] : filas.filter((f) => f.r);
  return h('div', { class: 'tc-barra' },
    nunca.length > 1 && seLlenaJunto(tipo) && boton(`Llenar las ${nunca.length} que faltan`, () => abre.juntas(nunca), 'btn-primary'),
    confirmables.length > 0 && boton('Sin cambios desde la última carga', () => abre.confirmar(confirmables), nunca.length ? '' : 'btn-primary'),
    seAgrega(tipo) && boton(NUEVO[tipo] || 'Agregar', abre.nuevo),
    tipo === 'sede' && boton('Pegar desde Excel', abre.pegar),
    filas.some((f) => f.r) && h('a', { class: 'btn', href: urlDe(`exportar?tipo=${tipo}`), download: `tablero-${tipo}.csv` }, 'Descargar CSV'));
}

function buscador(lista, filas) {
  const filtra = (ev) => {
    const q = ev.target.value.trim().toLowerCase();
    [...lista.children].forEach((li, i) => { li.hidden = !filas[i].titulo.toLowerCase().includes(q); });
  };
  return h('p', { class: 'tc-buscar' }, h('label', { for: 't-buscar' }, 'Buscar'), h('input', { id: 't-buscar', type: 'search', oninput: filtra }));
}

const seLlenaJunto = (tipo) => TIPOS[tipo].clave?.join() === 'sede' && tipo !== 'sede';

function vacio(tipo, cx) {
  if (tipo === 'sede') return 'Todavía no hay sedes. Pegue el catálogo desde Excel o agregue la primera.';
  return cx.sedes.length ? 'Todavía no hay nada aquí.' : 'Todavía no hay sedes en el catálogo. Pida a Gestión del riesgo que las cargue.';
}
