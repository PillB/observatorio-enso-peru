// Los indicadores y las fórmulas de una pantalla aparte, en su ventana de «Personalizar»: las mismas piezas de «Cómo amaneció» (elegir.js) con lo que esa
// pantalla ofrece. Qué se puede elegir y cómo se calcula lo dice su módulo; aquí se elige, se quita, se arma y se borra. Lo guardado, en pantallas-suyas.js.
import { html } from '../lib/dom.js';
import { armada, puesto, QUEDA_UNO, quitar } from './elegir.js';
import { CUANTAS_F } from './pantallas-suyas.js';
import { nombreNuevo } from './preferencias.js';

const opcion = (valor, texto, elegida) => html`<option value="${valor}" ${valor === elegida ? html`selected` : ''}>${texto}</option>`;

/** Los ids de una sección: los que eligió la persona y existen; si ninguno, los de siempre. ``perdidos``: los que ya no están. */
export function elegidosDe(seccion, s) {
  const son = seccion.opciones(s.formulas), hay = new Set(son.map((x) => x.id)), suyos = s.numeros[seccion.id] ?? [], ids = suyos.filter((id) => hay.has(id)).slice(0, seccion.caben);
  return { son, ids: ids.length ? ids : seccion.siempre(), perdidos: suyos.filter((id) => !hay.has(id)) };
}
/** ``ids`` en ``numeros``; si son los de siempre, no se guardan. */
function conIds(numeros, seccion, ids) {
  const { [seccion.id]: _, ...demas } = numeros;
  return ids.join() === seccion.siempre().join() || !ids.length ? demas : { ...demas, [seccion.id]: ids };
}
/** Cambia el que está en el lugar ``k``; vacío, lo quita; al final, lo agrega. */
function enLugar(ids, k, nuevo) {
  if (nuevo && ids.includes(nuevo)) return ids;
  return [...ids.slice(0, k), ...(nuevo ? [nuevo] : []), ...ids.slice(k + 1)];
}

/**
 * ``mandos``: lo que declara el módulo de la pantalla: {secciones, metodos, formulas}. ``suya()``: su vista de ahora. ``pon(hace, dicho)``: guarda el cambio. ``alDia()``: dibuja otra
 * vez la ventana. ``dialogo``: la ventana, para dejar el foco donde sigue la persona.
 */
export function mandosSuyos({ mandos, suya, pon, dice, alDia, dialogo }) {
  let borrador = null; // {seccion, x}: la fórmula a medio armar. No se guarda
  const seccion = (id) => mandos.secciones.find((x) => x.id === id), { formulas: arma } = mandos;

  function deSeccion(sec, s) {
    const { son, ids, perdidos } = elegidosDe(sec, s), huecos = Math.min(sec.caben, ids.length + 1), abierto = borrador?.seccion === sec.id, t = { id: sec.id, titulo: sec.nombre };
    return html`<section class="tb-elige"><h4>${sec.nombre}</h4>${Array.from({ length: huecos }, (_, k) => html`<div class="tb-numero-p">${puesto(t, son, ids, k)}${quitar(t, son, ids, k, sec.minimo)}</div>`)}
      ${perdidos.length ? html`<p class="tb-porque" data-desde="1">${perdidos.length === 1 ? 'Uno que eligió ya no existe y no se ve.' : `${perdidos.length} que eligió ya no existen y no se ven.`}</p>` : ''}
      ${sec.formulas ? html`<button type="button" class="tb-link" data-arma="${sec.id}" aria-expanded="${String(abierto)}">${abierto ? 'Cerrar la fórmula' : html`Crear uno con una fórmula<span class="visually-hidden"> para ${sec.nombre}</span>`}</button>` : ''}
      ${abierto ? arma.html(borrador.x, sec.id, ids.length < sec.caben) : ''}</section>`;
  }
  const metodo = (s) => (m) => html`<section class="tb-elige"><h4>${m.nombre}</h4><label class="tb-campo"><span>Comparación<span class="visually-hidden">: ${m.nombre}</span></span><select data-metodo="${m.id}">${m.opciones.map(([id, n]) => opcion(id, n, s.opciones[m.id] ?? m.opciones[0][0]))}</select></label><p class="tb-nota" data-desde="2">${m.nota}</p></section>`;
  const lasArmadas = (s) => (s.formulas.length ? html`<section class="tb-elige"><h4>Los que armó</h4><ul class="tb-armadas" aria-label="Los que armó">${s.formulas.map((f) => armada({ id: f.id, numero: { que: arma.titulo(f), grande: grandeDe(f) } }))}</ul></section>` : '');
  /** Una fórmula que hoy no se puede calcular se sigue viendo, para poder borrarla. */
  function grandeDe(f) {
    const x = arma.calcula && mandos.secciones.find((y) => y.formulas).opciones([f]).find((y) => y.id === f.id);
    return x ? x.numero.grande : 's/d';
  }
  const guardada = (id) => suya().formulas.find((f) => f.id === id);

  return {
    html: (s) => html`<section class="tb-grupo-p"><h3>Indicadores</h3><p class="tb-nota" data-desde="3">Los de esta pantalla. Elegir otro no quita ninguna alerta: las variaciones críticas se ven igual.</p>${mandos.secciones.map((x) => deSeccion(x, s))}${lasArmadas(s)}</section>
      <section class="tb-grupo-p"><h3>Fórmulas de la página</h3>${mandos.metodos.map(metodo(s))}</section>`,
    /** Pone un número en un lugar de la sección; vacío, lo quita. */
    numero({ dataset, value }) {
      const [id, k] = dataset.numero.split(':'), sec = seccion(id);
      pon((s) => { const ids = enLugar(elegidosDe(sec, s).ids, Number(k), value); return ids.length < sec.minimo ? {} : { numeros: conIds(s.numeros, sec, ids) }; }, () => `${sec.nombre}: ${elegidosDe(sec, suya()).ids.length}.`);
    },
    /** Quita uno, por su nombre y no por su lugar. */
    saca(cual) {
      const [id, x] = cual.split(':'), sec = seccion(id), son = () => elegidosDe(sec, suya()).ids, k = son().indexOf(x);
      let quedan = null;
      pon((s) => { const { ids } = elegidosDe(sec, s); quedan = ids.includes(x) && ids.length > sec.minimo ? ids.filter((y) => y !== x) : null; return quedan ? { numeros: conIds(s.numeros, sec, quedan) } : {}; }, () => (quedan ? `${sec.nombre}: se quitó. Quedan ${son().length}.` : `${sec.nombre}: no se quitó. ${QUEDA_UNO}.`));
      const botones = [...dialogo.querySelectorAll(`[data-saca^="${id}:"]`)];
      (botones[k] || botones.at(-1) || dialogo.querySelector(`[data-numero="${id}:0"]`))?.focus();
    },
    metodo: ({ dataset, value }) => pon((s) => { const m = mandos.metodos.find((x) => x.id === dataset.metodo), { [m.id]: _, ...demas } = s.opciones; return { opciones: value === m.opciones[0][0] ? demas : { ...demas, [m.id]: value } }; }, () => 'Cambió la forma de comparar.'),
    campo(el) { if (!borrador) return; borrador = { ...borrador, x: arma.conCampo(borrador.x, el) }; this.alArmar(); },
    donde(el) { if (!borrador) return; borrador = { ...borrador, x: arma.conLugar(borrador.x, el.dataset.donde, el.checked) }; this.alArmar(); },
    alArmar() {
      alDia();
      const f = arma.deBorrador(borrador.x), x = f && arma.calcula(f);
      dice(x ? `Resultado: ${x.grande} ${x.que}.` : 'Todavía falta algo para calcularlo.');
    },
    arma(id) {
      borrador = borrador?.seccion === id ? null : { seccion: id, x: arma.nuevo() };
      alDia();
      if (borrador) dialogo.querySelector('[data-campo]').focus();
    },
    /** La fórmula se guarda y se pone en su sección: en el primer lugar libre o, si no hay, en el último. */
    agrega(id) {
      const sec = seccion(id), f = arma.deBorrador(borrador.x, nombreNuevo());
      if (!f) { dice(`No se agregó. ${arma.falta(borrador.x)}`); return; }
      if (suya().formulas.length >= CUANTAS_F) { dice(`Ya armó ${CUANTAS_F} indicadores: borre uno para agregar otro.`); return; }
      borrador = null;
      pon((s) => ({ formulas: [...s.formulas, f], numeros: conIds(s.numeros, sec, [...elegidosDe(sec, s).ids.slice(0, sec.caben - 1), f.id]) }), () => `Agregado a ${sec.nombre}: ${arma.titulo(f)}.`);
      dialogo.querySelector(`[data-arma="${id}"]`)?.focus();
    },
    borra(id) {
      const f = guardada(id);
      if (!f) return;
      const titulo = arma.titulo(f);
      pon((s) => ({ formulas: s.formulas.filter((x) => x.id !== id), numeros: Object.entries(s.numeros).reduce((q, [k, ids]) => conIds(q, seccion(k) ?? { id: k, siempre: () => [] }, ids.filter((x) => x !== id)), s.numeros) }), () => `Borrado: ${titulo}. Con «Deshacer estos cambios» vuelve, mientras no cierre esta ventana.`);
      dialogo.querySelector('h2').focus();
    },
    cierra() { borrador = null; },
  };
}
