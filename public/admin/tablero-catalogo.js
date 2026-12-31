// La pantalla de «Pegar desde Excel»: se pega, se ve qué cambia y recién entonces se guarda.
import { TIPOS } from './tablero-campos.js';
import { queChoca } from './tablero-envio.js';
import { enviar } from './tablero-guardar.js';
import { revisar } from './tablero-pegar.js';
import { h, mostrar, pon, tabla } from './tablero-piezas.js';

const PALABRA = { error: 'Corregir', nueva: 'Nueva', cambia: 'Cambia' };
const A_LA_VISTA = 20;

const leer = (url) => fetch(url, { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

function detalle(f) {
  if (f.fallas.length) return f.fallas.map((x) => h('p', { class: 'tc-falla' }, x.mensaje));
  if (f.que === 'cambia') return f.cambios.map((c) => h('p', {}, `${c.etiqueta}: ${mostrar(c, f.antes[c.id])} → ${mostrar(c, f.registro[c.id])}`));
  return TIPOS.sede.campos.filter((c) => ['ubigeo', 'lat', 'lon', 'respaldo', 'umbralRio'].includes(c.id) && (c.id !== 'umbralRio' || f.registro.umbralRio)).map((c) => `${c.etiqueta}: ${mostrar(c, f.registro[c.id])}`).join(' · ');
}

const orden = { error: 0, cambia: 1, nueva: 2 };

/** Lo que hay que mirar, con las fallas primero. Se ven veinte; las demás, si se piden. */
function vistaPrevia(filas, resumida) {
  const ver = filas.filter((f) => f.que !== 'igual').sort((a, b) => orden[a.que] - orden[b.que] || Boolean(b.aviso) - Boolean(a.aviso) || a.linea - b.linea);
  if (!ver.length) return null;
  const fila = (f) => [h('td', {}, f.linea), h('td', {}, h('span', { class: `tc-chip tc-chip-${f.que}` }, PALABRA[f.que])),
    h('th', { scope: 'row' }, `${f.registro.sede ?? ''} · ${f.registro.nombre ?? ''}`), h('td', {}, detalle(f), f.aviso && h('p', {}, h('strong', {}, 'Aviso: '), f.aviso))];
  const caja = h('div', { class: 'tc-caja', tabindex: '0', role: 'region', 'aria-label': 'Vista previa' });
  const dibuja = (cuales) => {
    const t = tabla(['Fila', 'Qué pasa', 'Sede', 'Detalle'], cuales.map(fila));
    cuales.forEach((f, i) => t.querySelector('tbody').children[i].setAttribute('data-linea', f.linea));
    const todas = h('button', { type: 'button', class: 'btn btn-small', onclick: () => { dibuja(ver); caja.focus(); } }, 'Ver todas');
    const arriba = h('button', { type: 'button', class: 'btn btn-small', onclick: () => resumida.focus() }, 'Volver al resumen');
    pon(caja, t, cuales.length < ver.length && h('p', { class: 'muted' }, `Se ven ${cuales.length} de ${ver.length}. `, todas), cuales.length > A_LA_VISTA && h('p', {}, arriba));
  };
  dibuja(ver.slice(0, A_LA_VISTA));
  return caja;
}

function resumen(filas) {
  const n = (q) => filas.filter((f) => f.que === q).length;
  const avisos = filas.filter((f) => f.aviso).length;
  const partes = [['Nuevas', n('nueva')], ['cambian', n('cambia')], ['iguales', n('igual')], ['por corregir', n('error')], ['con aviso', avisos]];
  return `${partes.filter(([, v], i) => i < 3 || v).map(([t, v]) => `${t}: ${v}`).join(' · ')}.`;
}

export async function abreCatalogo(raiz, cx, vigentes, { termina, vuelve }) {
  const area = h('textarea', { id: 't-pegar', class: 'tc-pegar', spellcheck: 'false', autocomplete: 'off', oninput: () => alEscribir() });
  const resumida = h('div', { 'aria-live': 'polite', tabindex: '-1' }), previa = h('div');
  const alerta = h('p', { class: 'gc-error', role: 'alert' });
  const guardar = h('button', { type: 'submit', class: 'btn btn-primary', disabled: true }, 'Guardar');
  const [nomenclator, cajas] = await Promise.all([leer(new URL('../data/geo/ubigeo.json', import.meta.url)), leer(new URL('tablero-distritos.json', import.meta.url))]);
  const saber = { vigentes, distritos: nomenclator?.districts ?? null, cajas };
  let listas = [];

  function ensena(r) {
    listas = r.filas.filter((f) => ['nueva', 'cambia'].includes(f.que));
    const malas = r.filas.some((f) => f.que === 'error');
    guardar.disabled = malas || !listas.length;
    guardar.textContent = listas.length && !malas ? `Guardar ${listas.length}` : 'Guardar';
    pon(resumida, h('p', {}, h('strong', {}, resumen(r.filas)), malas ? ' Corrija arriba o en Excel y vuelva a pegar: se guarda todo o nada.' : listas.length ? '' : ' No hay nada que guardar.'),
      r.ignoradas.length > 0 && h('p', { class: 'muted' }, `Columnas que no se usan ni se envían: ${r.ignoradas.join(', ')}.`));
    pon(previa, vistaPrevia(r.filas, resumida));
  }

  function alEscribir() {
    alerta.textContent = '';
    pon(previa);
    pon(resumida);
    guardar.disabled = true;
    if (!area.value.trim()) return;
    const r = revisar(area.value, saber);
    if (r.error) { pon(resumida, h('p', { class: 'tc-falla' }, r.error)); return; }
    ensena(r);
  }

  /** ¿Es este mismo envío, que ya había llegado sin que volviera la respuesta? */
  const yaEsta = (e) => (e.data.conflictos || []).length === listas.length
    && e.data.conflictos.every((c) => queChoca('sede', c.vigente, { registro: listas[c.fila].registro, expectedRev: listas[c.fila].rev }, { usuario: cx.me.usuario }) === 'guardado');

  /** Lo que solo sabe el servidor (por ejemplo, que en demostración los códigos empiezan con DEMO-). */
  function alFallar(e) {
    if (yaEsta(e)) { termina('El catálogo ya estaba guardado.'); return; }
    if (e.status === 401) cx.sinSesion();
    alerta.textContent = e.data.conflictos ? 'Otra persona cambió alguna de estas sedes. Vuelva a la lista y pegue de nuevo para ver qué cambia.' : e.message;
    const vistas = new Set();
    const nuevas = (e.data.fallas || []).filter((f) => !vistas.has(f.mensaje) && vistas.add(f.mensaje));
    if (nuevas.length) alerta.textContent += ` ${nuevas.map((f) => `${listas[f.fila].registro.sede}: ${f.mensaje}`).join(' ')}`;
  }

  async function guarda(ev) {
    ev.preventDefault();
    guardar.disabled = true;
    try {
      const { ya: yaEstaba } = await enviar(cx, 'sede', listas.map((f) => ({ expectedRev: f.rev, registro: f.registro })));
      termina(`${yaEstaba ? 'El catálogo ya estaba guardado' : 'Catálogo guardado'}: ${listas.length} ${listas.length === 1 ? 'sede' : 'sedes'}.`);
    } catch (e) {
      alFallar(e);
      guardar.disabled = false;
    }
  }

  const seVa = () => vuelve((texto) => { alerta.textContent = texto; });
  cx.muestra(seVa);
  // Los botones van junto al resumen y no al final: con doscientas sedes, el final queda a treinta pantallas.
  pon(raiz, h('div', { class: 'tc-cab' }, h('h1', {}, 'Pegar el catálogo desde Excel')),
    h('form', { onsubmit: guarda, oninput: cx.toca }, h('label', { class: 'tc-etiqueta', for: 't-pegar' }, 'La tabla, con su fila de títulos'),
      h('p', { class: 'tc-ayuda', id: 't-pegar-a' }, `Columnas: ${TIPOS.sede.campos.filter((c) => c.tipo !== 'objeto').map((c) => c.etiqueta).join(', ')} y Nota. El orden no importa. Lo que no venga en la tabla queda como está.`),
      area, resumida, alerta, h('div', { class: 'tc-pie tc-pie-arriba' }, guardar, h('button', { type: 'button', class: 'btn', onclick: seVa }, 'Volver sin guardar')), previa));
  area.setAttribute('aria-describedby', 't-pegar-a');
  area.focus();
}
