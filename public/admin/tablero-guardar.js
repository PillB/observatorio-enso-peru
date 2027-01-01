// Llenar y guardar uno o varios registros: el formulario, sus fallas y el choque con lo que guardó otra persona.
import { camposEditables, TIPOS } from './tablero-campos.js';
import { avisosDe, cambioEnGrupo, enHistorial, habitual, principal, queChoca, reenvio } from './tablero-envio.js';
import { formulario, marcaFallas, validar } from './tablero-form.js';
import { comparador, SIN_COMPARAR } from './tablero-parecidos.js';
import { coincide } from './tablero-pegar.js';
import { ahoraZ, api, cuando, h, mostrar, tabla } from './tablero-piezas.js';

const DEL_SERVIDOR = ['tipo', 'id', 'rev', 'autor'];
/** Un registro del servidor sin lo que pone el servidor: lo que se vuelve a enviar. */
export const editable = (r) => Object.fromEntries(Object.entries(r).filter(([k]) => !DEL_SERVIDOR.includes(k)));

/** En demostración todo es inventado, menos los indicadores del frente interno y, si el sitio ya los admite de verdad, los hechos externos. */
export const esInventado = (cx, tipo) => cx.me.modo === 'demo' && tipo !== 'indicador' && !(tipo === 'registro_externo' && cx.me.hechos === 'real');

/** Envía una o varias filas. Una sola va por `registros`; varias, por `lote`: todas o ninguna. → {ya: ¿ya estaba guardado?, historial: cuántas no cambiaron lo vigente} */
export async function enviar(cx, tipo, filas) {
  const base = { tipo, demo: esInventado(cx, tipo) };
  const r = await (filas.length === 1 ? api('registros', { ...base, ...filas[0] }) : api('registros/lote', { ...base, filas }));
  return { ya: r.repetido === true || r.guardadas === 0, historial: r.soloHistorial ?? 0 };
}

/** ¿Pudo llegar aunque la respuesta diga que no? */
export const quizaLlego = (e) => e.status === 0 || e.status >= 500;

// --- Choque entre dos personas ----------------------------------------------------------------------------------------

/** Lo que cambia entre las dos versiones, a la vista; lo que es igual, plegado. */
function comparacion(tipo, vigente, mia) {
  const campos = camposEditables(tipo).filter((c) => !c.automatico && !(TIPOS[tipo].clave || []).includes(c.id));
  const filas = campos.map((c) => ({ c, otra: mostrar(c, vigente[c.id], vigente), esta: mostrar(c, mia[c.id], mia) }));
  const cambia = (f) => f.c.id !== 'corte' && f.otra !== f.esta;
  const enTabla = (que) => tabla(['Dato', 'La guardada', 'La suya'], que.map((f) => [h('th', { scope: 'row' }, f.c.etiqueta), h('td', {}, f.otra), h('td', {}, f.esta)]));
  const distintas = filas.filter(cambia), iguales = filas.filter((f) => !cambia(f));
  return h('div', { class: 'tc-caja', tabindex: '0', role: 'region', 'aria-label': 'Las dos versiones' },
    h('p', { class: 'muted' }, `La guardada es de ${vigente.autor ?? 'otra cuenta'}, ${cuando(vigente.corte)}.`),
    distintas.length ? enTabla(distintas) : h('p', {}, 'Las dos dicen lo mismo.'),
    h('details', { class: 'tc-iguales' }, h('summary', {}, `Ver lo demás (${iguales.length})`), enTabla(iguales)));
}

const CHOQUES_ABIERTOS = 5;

/** Las dos versiones. Lo escrito sigue en el formulario: elegir no borra nada hasta guardar. */
function panelConflicto(tipo, conflictos, filas, { mia, otra }) {
  const uno = conflictos.length === 1;
  const bloque = (c) => [uno ? null : h('h3', {}, c.d.titulo), comparacion(tipo, c.vigente, filas[c.fila].registro)];
  const resto = conflictos.slice(CHOQUES_ABIERTOS);
  return h('section', { class: 'tc-aviso', 'aria-labelledby': 't-choque' },
    h('h2', { id: 't-choque', tabindex: '-1' }, uno ? 'Otra persona guardó este dato mientras usted escribía' : `Otra persona guardó ${conflictos.length} de estos datos mientras usted escribía`),
    h('p', {}, 'Lo suyo no se perdió. Compare y elija.'),
    conflictos.slice(0, CHOQUES_ABIERTOS).map(bloque),
    resto.length > 0 && h('details', {}, h('summary', {}, `Ver los otros ${resto.length}`), resto.map(bloque)),
    h('div', { class: 'gc-actions' }, h('button', { type: 'button', class: 'btn btn-primary', onclick: mia }, uno ? 'Guardar la mía' : 'Guardar las mías'),
      h('button', { type: 'button', class: 'btn', onclick: otra }, uno ? 'Quedarme con la guardada' : 'Quedarme con las guardadas')));
}

// --- Para quién se guarda -----------------------------------------------------------------------------------------------

const BUSCA_DESDE = 12;

/**
 * El buscador de esa lista. Escribir aquí no es llenar el formulario: ni lo marca como cambiado ni lo envía con Enter.
 * Buscar esconde casillas, no las quita: mientras haya marcadas que no se ven, se dice cuántas y se ofrece dejarlas fuera.
 *   → {nodo, dice()}: `dice` vuelve a contar cuando cambia alguna casilla
 */
function buscaDestinos(opciones, casillas, destinos) {
  const estado = h('span', { role: 'status' }), solo = h('button', { type: 'button', class: 'btn', hidden: true });
  const campo = h('input', { id: 't-buscar-para', type: 'search', autocomplete: 'off' });
  const marcadas = (oculta) => casillas.filter((x, i) => x.checked && opciones[i].hidden === oculta);
  const dice = () => {
    const aqui = marcadas(false).length, fuera = marcadas(true).length;
    const nada = opciones.every((o) => o.hidden) && `Ninguna coincide con «${campo.value.trim()}».`;
    estado.textContent = [nada, fuera && `${nada ? '' : `${aqui} ${aqui === 1 ? 'marcada' : 'marcadas'} a la vista. `}También se guardará en ${fuera} que no se ${fuera === 1 ? 've' : 'ven'}.`].filter(Boolean).join(' ');
    solo.hidden = !fuera;
    solo.textContent = aqui ? `Dejar solo ${aqui === 1 ? 'esta' : `estas ${aqui}`}` : `Quitar ${fuera === 1 ? 'esa' : `esas ${fuera}`}`;
  };
  campo.addEventListener('input', (ev) => {
    ev.stopPropagation();
    opciones.forEach((o, i) => { o.hidden = !coincide(destinos[i].busca, campo.value); });
    dice();
  });
  campo.addEventListener('change', (ev) => ev.stopPropagation());
  campo.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') ev.preventDefault(); });
  solo.addEventListener('click', () => {
    for (const x of marcadas(true)) x.checked = false;
    // Lo mismo que quitarlas a mano: se vuelve a contar y el formulario queda con cambios sin guardar.
    casillas[0].dispatchEvent(new Event('change', { bubbles: true }));
    campo.focus(); // el botón ya no está
  });
  return { nodo: [h('p', { class: 'tc-buscar' }, h('label', { for: 't-buscar-para' }, 'Buscar en esta lista'), campo), h('p', { class: 'tc-ayuda' }, estado, ' ', solo)], dice };
}

/**
 * Las casillas de a quiénes se les guarda lo mismo. De las que ya tenían dato se dice cuál era, y la que estaba distinto
 * de las demás empieza sin marcar: una agencia cerrada no pasa a «Abierta» por no haberla visto en la lista.
 */
function paraQuien(tipo, destinos) {
  if (destinos.length < 2) return { nodo: null, elegidos: () => destinos, quita() {} };
  const c = principal(tipo), comun = habitual(tipo, destinos);
  const comoTodas = (d) => !d.r || d.r[c.id] === comun;
  const casillas = destinos.map((d) => h('input', { type: 'checkbox', checked: comoTodas(d), value: d.ambito }));
  const opciones = destinos.map((d, i) => h('label', { class: 'tc-opcion' }, casillas[i], h('span', {}, d.titulo, d.r && h('small', {}, ` · ${mostrar(c, d.r[c.id])}, ${cuando(d.r.corte)}`))));
  const titulo = h('legend');
  const cuenta = () => {
    titulo.textContent = `Se guarda lo mismo para ${casillas.filter((x) => x.checked).length} de ${destinos.length}`;
    buscador?.dice();
  };
  const buscador = destinos.length > BUSCA_DESDE ? buscaDestinos(opciones, casillas, destinos) : null;
  cuenta();
  const nodo = h('fieldset', { class: 'tc-para', onchange: cuenta }, titulo,
    h('p', { class: 'tc-ayuda' }, 'Quite las que están distinto y llénelas después, una por una.',
      !destinos.every(comoTodas) && ` Empiezan sin marcar las que la última vez no decían «${mostrar(c, comun)}».`),
    buscador?.nodo, h('div', { class: 'tc-opciones' }, opciones));
  return {
    nodo,
    elegidos: () => destinos.filter((d, i) => casillas[i].checked),
    quita: (cuales) => { destinos.forEach((d, i) => { if (cuales.includes(d)) casillas[i].checked = false; }); cuenta(); },
  };
}

/** Las fallas o avisos de las filas, una vez cada uno. Con varias sedes, dice de cuáles es si no es de todas. */
function junta(fallas, elegidos) {
  const por = new Map();
  for (const f of fallas) {
    const k = `${f.campo}|${f.mensaje}`;
    por.set(k, { ...f, filas: [...(por.get(k)?.filas || []), f.fila] });
  }
  return [...por.values()].map((f) => (f.filas.length === elegidos.length ? f
    : { ...f, mensaje: `${f.filas.map((i) => elegidos[i].ambito).join(', ')}: ${f.mensaje}` }));
}

// --- El formulario ----------------------------------------------------------------------------------------------------

const alCargo = (elegidos) => (elegidos.length === 1 ? elegidos[0].titulo || 'registro nuevo' : `${elegidos.length} registros`);

/**
 * Abre el formulario para `destinos` ({ambito, id, titulo, rev, clave, r}); con uno solo parte de `inicial`.
 *   termina(mensaje): se guardó o se eligió lo guardado; vuelve(avisa): sin guardar, y pregunta si hay algo escrito
 *   existente(registro): {titulo, abre()} de uno que ya está, cuando se quiso agregar de nuevo
 */
export function abreFormulario(raiz, cx, tipo, destinos, inicial, { termina, vuelve, existente }) {
  const { clave } = TIPOS[tipo];
  const nuevo = destinos.length === 1 && !destinos[0].id;
  // «20» en el equipo de seguridad es solo el departamento: la función y el turno se preguntan.
  const sin = nuevo || !clave ? [] : clave.slice(0, destinos[0].ambito.split(':').length);
  const f = formulario(tipo, inicial, { sin, ctx: cx });
  const para = paraQuien(tipo, destinos);
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const extra = h('div'), raros = h('div');
  const boton = h('button', { type: 'submit', class: 'btn btn-primary' }, 'Guardar');
  const parecidos = tipo === 'registro_externo' ? comparador() : SIN_COMPARAR;
  const abrio = ahoraZ(), aMano = reenvio(), perdidos = new Map();
  let revisado = null, aceptado = '';

  /** Espera la comparación si aún no llegó. Mientras tanto no se puede enviar dos veces. */
  async function compara() {
    if (parecidos === SIN_COMPARAR) return;
    boton.disabled = true;
    await parecidos.listo;
    boton.disabled = false;
  }

  const filaDe = (d, r) => {
    const partes = sin.length ? Object.fromEntries(sin.map((k, i) => [k, d.ambito.split(':')[i]])) : {};
    return { expectedRev: d.rev, registro: { ...r, ...partes }, ...(d.clave ? { clave: d.clave } : {}), ...(revisado?.checked ? { revisado: true } : {}) };
  };

  function muestraFallas(fallas, elegidos) {
    const sueltas = marcaFallas(form, junta(fallas, elegidos));
    alerta.textContent = sueltas.length ? sueltas.map((x) => x.mensaje).join(' ') : 'Revise lo marcado. No se guardó nada.';
  }

  /** Enlaza el hecho con el dato oficial que la persona reconoce, y sigue guardando. */
  const botonEsEste = (x) => h('button', { type: 'button', class: 'btn btn-small', 'aria-label': `Es este: ${x.referencia}`, onclick: () => {
    form.querySelector('[id="referencia"]').value = x.referencia;
    cx.toca();
    form.requestSubmit();
  } }, 'Es este');

  /** Lo raro se enseña una vez, antes de enviar. Si cambia lo que se avisa, se vuelve a enseñar. */
  function pasaAvisos(filas, elegidos, ahora) {
    const de = (x, i) => [...(destinos.length > 1 ? cambioEnGrupo(tipo, elegidos[i].r, x.registro) : []), ...avisosDe(tipo, x.registro, { sedes: cx.sedes, ahora, antes: elegidos[i].corte ?? elegidos[i].r?.corte, abrio }), ...parecidos.avisos(x.registro, elegidos[i].id)];
    const avisos = junta(filas.flatMap((x, fila) => de(x, fila).map((y) => ({ fila, ...y }))), elegidos);
    const firma = JSON.stringify(avisos.map((x) => x.mensaje));
    raros.replaceChildren();
    if (!avisos.length || firma === aceptado) return true;
    const sigue = h('button', { type: 'button', class: 'btn', onclick: () => { aceptado = firma; form.requestSubmit(); } }, 'Está bien: guardar así');
    raros.append(h('section', { class: 'tc-aviso', 'aria-labelledby': 't-raros' }, h('h2', { id: 't-raros', tabindex: '-1' }, 'Mire esto antes de guardar'),
      h('ul', {}, avisos.map((x) => h('li', {}, x.mensaje, x.referencia && [' ', botonEsEste(x)]))), sigue));
    raros.querySelector('h2').focus();
    return false;
  }

  function yaExiste(vigente) {
    const { titulo, abre } = existente(vigente);
    const abrir = h('button', { type: 'button', class: 'btn btn-primary', onclick: async () => { if (await cx.deja()) abre(); } }, 'Abrir el guardado');
    extra.replaceChildren(h('div', { class: 'tc-aviso' },
      h('p', {}, tipo === 'sede' ? `Ese código ya existe: ${titulo}. Cámbielo, o abra el guardado para editarlo.` : `${titulo} ya tiene un registro de ${cuando(vigente.corte)}: ábralo para editarlo.`), abrir));
    abrir.focus();
  }

  function panel(lista, filas, elegidos) {
    const mia = () => { for (const c of lista) Object.assign(c.d, { rev: c.vigente.rev, corte: c.vigente.corte }); extra.replaceChildren(); form.requestSubmit(); };
    const otra = () => {
      if (lista.length === elegidos.length) { termina('Quedó lo que guardó la otra persona.'); return; }
      para.quita(lista.map((c) => c.d));
      extra.replaceChildren();
      form.requestSubmit();
    };
    extra.replaceChildren(panelConflicto(tipo, lista, filas, { mia, otra }));
    extra.querySelector('h2').focus();
  }

  /** No todo choque es con otra persona: también choca lo propio que llegó sin que volviera la respuesta. */
  function alChoque(e, filas, elegidos) {
    const lista = e.data.conflictos.map((c) => {
      const d = elegidos[c.fila];
      return { ...c, d, que: queChoca(tipo, c.vigente, { ...filas[c.fila], nuevo }, { usuario: cx.me.usuario, perdidos: perdidos.get(d) }) };
    });
    const de = (que) => lista.filter((c) => c.que === que);
    if (de('existe').length) { yaExiste(de('existe')[0].vigente); return; }
    for (const c of de('corrige')) c.d.rev = c.vigente?.rev ?? 0;
    const listos = de('guardado').map((c) => c.d);
    if (listos.length === elegidos.length) { termina(`Ya estaba guardado: ${alCargo(elegidos)}.`); return; }
    para.quita(listos);
    if (de('ajeno').length) panel(de('ajeno'), filas, elegidos.filter((d) => !listos.includes(d)));
    else form.requestSubmit();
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

  async function manda(filas, elegidos) {
    boton.disabled = true;
    try {
      const { ya, historial } = await enviar(cx, tipo, filas);
      termina(`${ya ? 'Ya estaba guardado' : `Guardado a las ${cuando(ahoraZ()).split(' ').at(-1)}`}: ${alCargo(elegidos)}.${enHistorial(historial, filas.length)}`);
    } catch (e) {
      if (quizaLlego(e)) elegidos.forEach((d, i) => perdidos.set(d, [...(perdidos.get(d) || []), filas[i].registro]));
      alFallar(e, filas, elegidos);
    } finally {
      boton.disabled = false;
    }
  }

  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    await compara();
    if (!form.isConnected) return; // la persona ya salió del formulario
    const elegidos = para.elegidos();
    if (!elegidos.length) { alerta.textContent = 'Elija al menos una sede.'; return; }
    const arma = (hora) => { const r = f.lee(hora); return elegidos.map((d) => filaDe(d, r)); };
    const ahora = ahoraZ(), filas = arma(ahora);
    const fallas = filas.flatMap((x, fila) => validar(tipo, x.registro).map((y) => ({ fila, ...y })));
    if (fallas.length) { muestraFallas(fallas, elegidos); return; }
    marcaFallas(form, []);
    if (pasaAvisos(filas, elegidos, ahora)) manda(aMano(arma), elegidos);
  }

  const seVa = () => vuelve((texto) => { alerta.textContent = texto; });
  const form = h('form', { novalidate: true, onsubmit: guarda, oninput: cx.toca, onchange: cx.toca }, para.nodo, f.nodo, raros, extra, alerta,
    destinos[0].r?.autor === null && h('p', { class: 'tc-ayuda' }, 'Lo guardó otra cuenta. Si llevaba una nota, usted no la ve: queda en el historial y la que escriba aquí la reemplaza.'),
    h('div', { class: 'tc-pie' }, boton, h('button', { type: 'button', class: 'btn', onclick: seVa }, 'Volver sin guardar')));
  const titulo = nuevo ? `${TIPOS[tipo].titulo}: nuevo` : destinos.length === 1 ? destinos[0].titulo : `${TIPOS[tipo].titulo}: ${destinos.length} a la vez`;
  cx.muestra(seVa);
  raiz.replaceChildren(h('div', { class: 'tc-cab' }, h('h1', {}, titulo)), form);
  form.querySelector('.tc-campos input, .tc-campos select, .tc-campos textarea').focus();
}

export const claveNueva = () => crypto.randomUUID();
