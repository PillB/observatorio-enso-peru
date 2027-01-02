// La lista de un tipo de registro: qué está al día, qué venció, qué nunca se reportó, y cómo se carga cada cosa.
import { camposEditables, TIPOS } from './tablero-campos.js';
import { abreCatalogo } from './tablero-catalogo.js';
import { cambiosEntre, queChoca, reenvio } from './tablero-envio.js';
import { abreFormulario, claveNueva, editable, enviar } from './tablero-guardar.js';
import { coincide } from './tablero-pegar.js';
import { api, bajaCsv, cuando, h, mostrar, nombresDeUbigeo, plazo, pon, tabla } from './tablero-piezas.js';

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

/** Con qué se encuentra una fila además de su título: el distrito, la provincia y el departamento de la sede. */
function lugarDe(cx, tipo, ambito, r) {
  if (tipo === 'sede') return nombresDeUbigeo(r.ubigeo).join(' ');
  return TIPOS[tipo].clave?.[0] === 'sede' ? cx.sedes.find((x) => x.id === ambito.split(':')[0])?.lugar ?? '' : '';
}

function filaDe(cx, tipo, r, mas) {
  const ambito = r.id.slice(tipo.length + 1), titulo = tituloDe(cx, tipo, ambito, r);
  return { ambito, id: r.id, rev: r.rev, r, titulo, busca: `${titulo} ${lugarDe(cx, tipo, ambito, r)}`, clave: TIPOS[tipo].libre ? ambito : null, ...mas };
}

/** Una fila por registro y una por cada lugar que nunca reportó. Primero lo que falta. */
export function filasDe(cx, tipo, data) {
  const vencidos = new Set(data.faltantes.filter((f) => f.ultimoCorte).map((f) => f.ambito));
  const estado = (r) => (data.maxHoras === null ? 'fijo' : vencidos.has(r.id.slice(tipo.length + 1)) ? 'vencido' : 'vigente');
  const hay = data.registros.map((r) => filaDe(cx, tipo, r, { estado: estado(r), confirmaciones: data.confirmaciones[r.id] || 0 }));
  const nunca = data.faltantes.filter((f) => !f.ultimoCorte)
    .map((f) => ({ ...filaDe(cx, tipo, { id: `${tipo}:${f.ambito}`, rev: 0 }, { estado: 'falta', confirmaciones: 0 }), r: null }));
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

/** Una revisión: cuándo se supo, cuándo se guardó, quién, y qué cambió de la anterior. */
function revision(tipo, x, anterior) {
  const cambios = anterior ? cambiosEntre(tipo, anterior, x) : [];
  return h('li', { class: 'gc-item' },
    h('p', {}, h('strong', {}, `Dato de ${cuando(x.corte)}`), ` · guardado ${cuando(x.guardadoEn)} · ${x.autor ?? 'otra cuenta'}${x.confirmaciones ? ' · confirmado sin cambios' : ''}`),
    cambios.length > 0 && h('p', { class: 'tc-cambio' }, h('strong', {}, 'Cambió: '), cambios.map((c) => `${c.etiqueta}: ${c.antes} → ${c.despues}`).join(' · ')),
    h('p', { class: 'gc-summary' }, resumen(tipo, x)));
}

export async function abreHistorial(cx, tipo, f) {
  const pide = (antes) => api(`historial?id=${encodeURIComponent(f.id)}${antes ? `&antes=${antes}` : ''}`);
  const lista = h('ol', { class: 'gc-list' }), cuantas = h('p', { class: 'muted', role: 'status' }), alerta = h('p', { class: 'gc-error', role: 'alert' });
  const mas = h('button', { type: 'button', class: 'btn', onclick: verMas }, 'Ver cambios anteriores');
  let desde = null, pidiendo = false;

  function agrega({ revisiones, anterior, sigue }) {
    const primera = desde === null; // no por cuántas se ven: una parte puede venir vacía para esta cuenta
    const nuevas = revisiones.map((x, i) => revision(tipo, x, revisiones[i + 1] ?? anterior));
    lista.append(...nuevas);
    desde = sigue;
    mas.hidden = !sigue;
    const van = lista.children.length;
    if (sigue) pon(cuantas, `Cambios a la vista: ${van}. Hay más, anteriores.`);
    else if (!primera) pon(cuantas, `Cambios a la vista: ${van}. No hay más que su cuenta pueda ver.`);
    return nuevas[0];
  }
  async function verMas() {
    if (pidiendo) return;
    pidiendo = true;
    pon(alerta);
    try {
      const foco = agrega(await pide(desde)) || cuantas; // una parte puede no traer nada que esta cuenta vea
      foco.setAttribute('tabindex', '-1');
      foco.focus(); // se sigue leyendo donde se estaba, aunque el botón ya no esté
    } catch (e) {
      cx.falla(e, (texto) => pon(alerta, texto));
    } finally {
      pidiendo = false;
    }
  }
  agrega(await pide());
  cx.dialogo(`Historial: ${f.titulo}`, h('div', {}, cuantas, lista, alerta, mas));
}

// --- «Sin cambios desde la última carga» -----------------------------------------------------------------------------

const porConfirmar = (f) => f.confirmaciones < CONFIRMACIONES_MAX;
const REVISADAS = 'Revisé cada campo y siguen igual';

/** Todos los campos, también los que dicen «No se sabe»: es lo que hay que revisar a la cuarta vez. */
const campoPorCampo = (tipo, r) => h('ul', { class: 'tc-todo' }, camposEditables(tipo)
  .filter((c) => !c.automatico && c.id !== 'corte' && !(TIPOS[tipo].clave || []).includes(c.id)).map((c) => h('li', {}, `${c.etiqueta}: ${mostrar(c, r[c.id], r)}`)));

/** Muestra los valores que se van a confirmar: nadie renueva un dato sin verlo. Las que ya se confirmaron tres veces van aparte. */
function abreConfirmar(raiz, cx, tipo, filas, { termina, vuelve }) {
  const casillas = new Map(filas.map((f) => [f, h('input', { type: 'checkbox', checked: true, 'aria-label': `Confirmar ${f.titulo}` })]));
  const revise = h('input', { type: 'checkbox' });
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const boton = h('button', { type: 'submit', class: 'btn btn-primary' }, 'Siguen igual: confirmar');
  const corrientes = filas.filter(porConfirmar), aRevisar = filas.filter((f) => !porConfirmar(f));
  const aMano = reenvio();

  /** Se quita la marca de lo que cambió otra persona; lo demás se puede confirmar enseguida. */
  function alChoque(e, van, enviadas) {
    const de = e.data.conflictos.map((c) => ({ f: van[c.fila], que: queChoca(tipo, c.vigente, enviadas[c.fila], { usuario: cx.me.usuario }) }));
    const ajenas = de.filter((x) => x.que !== 'guardado').map((x) => x.f);
    for (const x of de) casillas.get(x.f).checked = false;
    if (ajenas.length) alerta.textContent = `Otra persona cambió ${ajenas.map((f) => f.titulo).join(', ')}. Quedó sin marcar: véalo en la lista. Lo demás se puede confirmar.`;
    else if (de.length === van.length) termina('Ya estaba confirmado.');
    else form.requestSubmit();
  }

  async function confirma(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    const van = filas.filter((f) => casillas.get(f).checked && (porConfirmar(f) || revise.checked));
    if (!van.length) { alerta.textContent = aRevisar.length ? `Marque al menos una fila. Las que se confirmaron ${CONFIRMACIONES_MAX} veces piden además «${REVISADAS}».` : 'Marque al menos una fila.'; return; }
    const enviadas = aMano((hora) => van.map((f) => ({ expectedRev: f.rev, registro: { ...editable(f.r), corte: hora }, ...(f.clave ? { clave: f.clave } : {}), ...(porConfirmar(f) ? {} : { revisado: true }) })));
    boton.disabled = true;
    try {
      await enviar(cx, tipo, enviadas);
      const quedan = aRevisar.filter((f) => !van.includes(f)).length;
      termina(`${van.length === 1 ? 'Confirmado 1 registro' : `Confirmados ${van.length} registros`} con la hora de ahora.${quedan ? ` Quedan ${quedan} por revisar campo por campo.` : ''}`);
    } catch (e) {
      if (e.data.conflictos) { alChoque(e, van, enviadas); return; }
      if (e.status === 401) cx.sinSesion();
      alerta.textContent = e.message;
    } finally {
      boton.disabled = false;
    }
  }

  const enTabla = (que, dice) => h('div', { class: 'tc-caja' }, tabla(['', 'Lugar', 'Lo que se confirma', 'Último dato'],
    que.map((f) => [h('td', {}, casillas.get(f)), h('th', { scope: 'row' }, f.titulo), h('td', {}, dice(f)), h('td', {}, cuando(f.r.corte))])));
  const seVa = () => vuelve((texto) => { alerta.textContent = texto; });
  const form = h('form', { onsubmit: confirma, onchange: cx.toca },
    corrientes.length > 0 && enTabla(corrientes, (f) => resumen(tipo, f.r) || 'Sin detalle'),
    aRevisar.length > 0 && h('section', { class: 'tc-aviso' }, h('h2', {}, `Se confirmaron ${CONFIRMACIONES_MAX} veces seguidas: lea cada campo (${aRevisar.length})`),
      enTabla(aRevisar, (f) => campoPorCampo(tipo, f.r)), h('label', { class: 'tc-opcion' }, revise, h('span', {}, REVISADAS))),
    alerta, h('div', { class: 'tc-pie' }, boton, h('button', { type: 'button', class: 'btn', onclick: seVa }, 'Volver sin confirmar')));
  cx.muestra(seVa);
  raiz.replaceChildren(h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, '¿Sigue todo igual?'), h('p', { class: 'muted' }, 'Lea cada valor. Quite la marca de lo que cambió y edítelo después.')), form);
  (corrientes.length ? boton : raiz.querySelector('h1')).focus();
}

// --- La lista -------------------------------------------------------------------------------------------------------

const cuenta = (filas, e) => filas.filter((f) => f.estado === e).length;

function balance(filas, data) {
  if (data.maxHoras === null) return `${filas.length} ${filas.length === 1 ? 'registro' : 'registros'}`;
  const [dia, vencidas, faltan] = ['vigente', 'vencido', 'falta'].map((e) => cuenta(filas, e));
  return `${dia} de ${filas.length} al día${vencidas ? `; ${vencidas} ${vencidas === 1 ? 'venció' : 'vencieron'}` : ''}${faltan ? `; ${faltan} sin reporte` : ''}. Cada dato vale ${plazo(data.maxHoras)}.`;
}

const boton = (texto, onclick, clase = '') => h('button', { type: 'button', class: `btn ${clase}`, onclick }, texto);

function filaLista(f, tipo, acciones) {
  return h('li', { class: 'gc-item tc-fila', 'data-id': f.id },
    h('div', {}, h('h2', {}, f.titulo, ' ', h('span', { class: `tc-chip tc-chip-${f.estado}` }, PALABRA[f.estado])), f.r ? h('p', { class: 'gc-summary' }, resumen(tipo, f.r)) : null,
      f.r ? h('p', { class: 'gc-meta' }, `Dato de ${cuando(f.r.corte)} · ${f.r.autor ?? 'otra cuenta'}`) : null),
    h('div', { class: 'gc-actions' }, acciones(f)));
}

/** Los tipos que no salen de la lista de sedes: se agregan con «Nuevo». */
const seAgrega = (tipo) => TIPOS[tipo].clave?.join() !== 'sede' || tipo === 'sede';
const NUEVO = { sede: 'Agregar una sede', medida: 'Agregar una medida', registro_externo: 'Agregar un hecho' };

/** Con qué empieza un registro nuevo. Un hecho externo empieza por confirmar y vale un día: lo que nadie renueva deja la pantalla. */
const enUnDia = () => new Date(Date.now() + 24 * 3600e3).toISOString().replace(/\.\d{3}Z$/, 'Z');
const EMPIEZA = {
  registro_externo: () => ({ ambito: { nivel: 'distrito' }, situacion: 'en_curso', confirmacion: 'por_confirmar', vigenteHasta: enUnDia() }),
};

export async function vistaTipo(raiz, cx, tipo, mensaje = '') {
  const data = await api(`registros?tipo=${tipo}`);
  if (tipo === 'sede') cx.ponSedes(data.registros);
  const filas = filasDe(cx, tipo, data);
  const lista = (texto = '') => vistaTipo(raiz, cx, tipo, texto);
  /** Ya se guardó: si la lista no llega, se dice eso y no «sin conexión» sobre un formulario que parece sin enviar. */
  function sinLista(texto, e) {
    cx.muestra();
    pon(raiz, h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, texto)), h('p', {}, boton('Volver a la lista', () => cx.trae(() => lista(texto)), 'btn-primary')));
    raiz.querySelector('h1').focus();
    cx.falla(e);
  }
  const fin = {
    termina: (texto) => cx.trae(() => lista(texto), (e) => sinLista(texto, e)),
    vuelve: async (avisa) => { if (await cx.deja()) await cx.trae(lista, (e) => cx.falla(e, avisa)); },
    existente: (r) => { const f = filaDe(cx, tipo, r); return { titulo: f.titulo, abre: () => llena([f], { ...r, corte: undefined }) }; },
  };
  const llena = (destinos, r) => abreFormulario(raiz, cx, tipo, destinos, r ? editable(r) : {}, fin);
  const nuevo = () => abreFormulario(raiz, cx, tipo, [{ ambito: '', id: null, titulo: '', rev: 0, clave: TIPOS[tipo].libre ? claveNueva() : null }], EMPIEZA[tipo]?.() ?? {}, fin);
  const acciones = (f) => [
    boton(f.r ? 'Editar' : 'Llenar', () => llena([f], f.r && { ...f.r, corte: undefined }), 'btn-small'),
    f.r && boton('Historial', () => abreHistorial(cx, tipo, f).catch(cx.falla), 'btn-small'),
  ];
  const abre = {
    juntas: (cuales) => llena(cuales), nuevo, confirmar: (cuales) => abreConfirmar(raiz, cx, tipo, cuales, fin), pegar: () => abreCatalogo(raiz, cx, data.registros, fin), baja: () => bajaCsv(`exportar?tipo=${tipo}`, `tablero-${tipo}.csv`).catch(cx.falla),
  };
  const ol = h('ol', { class: 'gc-list' }, filas.map((f) => filaLista(f, tipo, acciones)));
  cx.muestra();
  pon(raiz,
    h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, TIPOS[tipo].titulo), h('p', { class: 'muted' }, balance(filas, data))),
    barra(tipo, filas, data, abre), filas.length > BUSCA_DESDE && buscador(ol, filas),
    filas.length ? ol : h('p', { class: 'muted' }, vacio(tipo, cx)));
  cx.di(mensaje);
  (raiz.querySelector('.tc-barra .btn-primary') || raiz.querySelector('h1')).focus();
}

/** Lo que se puede hacer con el tipo entero. El botón destacado es el siguiente paso de la mañana. */
function barra(tipo, filas, data, abre) {
  const de = (estado) => (seLlenaJunto(tipo) ? filas.filter((f) => f.estado === estado) : []);
  const nunca = de('falta'), vencidas = de('vencido'), confirmables = data.maxHoras === null ? [] : filas.filter((f) => f.r);
  return h('div', { class: 'tc-barra' },
    nunca.length > 1 && boton(`Llenar las ${nunca.length} que faltan`, () => abre.juntas(nunca), 'btn-primary'),
    confirmables.length > 0 && boton('Sin cambios desde la última carga', () => abre.confirmar(confirmables), nunca.length > 1 ? '' : 'btn-primary'),
    vencidas.length > 1 && boton(`Llenar las ${vencidas.length} que vencieron`, () => abre.juntas(vencidas)),
    seAgrega(tipo) && boton(NUEVO[tipo] || 'Agregar', abre.nuevo),
    tipo === 'sede' && boton('Pegar desde Excel', abre.pegar),
    filas.some((f) => f.r) && boton('Descargar CSV', abre.baja));
}

function buscador(ol, filas) {
  const cuantas = h('span', { class: 'muted', role: 'status' });
  const filtra = (ev) => {
    const q = ev.target.value.trim(), estan = filas.map((f) => coincide(f.busca, q));
    [...ol.children].forEach((li, i) => { li.hidden = !estan[i]; });
    const n = estan.filter(Boolean).length;
    cuantas.textContent = !q ? '' : n ? `${n} de ${filas.length}` : `Ninguna fila coincide con «${q}».`;
  };
  return h('p', { class: 'tc-buscar' }, h('label', { for: 't-buscar' }, 'Buscar por código, nombre o lugar'), h('input', { id: 't-buscar', type: 'search', oninput: filtra }), cuantas);
}

/** Cada inspección tiene su fecha y su resultado: llenar doscientas con lo mismo sería inventarlas. */
const seLlenaJunto = (tipo) => TIPOS[tipo].clave?.join() === 'sede' && !['sede', 'inspeccion'].includes(tipo);

function vacio(tipo, cx) {
  if (tipo === 'sede') return 'Todavía no hay sedes. Pegue el catálogo desde Excel o agregue la primera.';
  return cx.sedes.length ? 'Todavía no hay nada aquí.' : 'Todavía no hay sedes en el catálogo. Pida a Gestión del riesgo que las cargue.';
}
