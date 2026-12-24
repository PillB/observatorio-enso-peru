// La pantalla de «Pegar desde Excel»: se pega, se ve qué cambia y recién entonces se guarda.
import { TIPOS } from './tablero-campos.js';
import { enviar } from './tablero-guardar.js';
import { revisar } from './tablero-pegar.js';
import { h, mostrar, pon } from './tablero-piezas.js';

const PALABRA = { error: 'Corregir', nueva: 'Nueva', cambia: 'Cambia' };
const A_LA_VISTA = 200;

const leer = (url) => fetch(url, { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);

function detalle(f) {
  if (f.fallas.length) return f.fallas.map((x) => h('p', { class: 'tc-falla' }, x.mensaje));
  if (f.que === 'cambia') return f.cambios.map((c) => h('p', {}, `${c.etiqueta}: ${mostrar(c, f.antes[c.id])} → ${mostrar(c, f.registro[c.id])}`));
  return TIPOS.sede.campos.filter((c) => ['ubigeo', 'lat', 'lon', 'respaldo', 'umbralRio'].includes(c.id) && (c.id !== 'umbralRio' || f.registro.umbralRio)).map((c) => `${c.etiqueta}: ${mostrar(c, f.registro[c.id])}`).join(' · ');
}

const orden = { error: 0, cambia: 1, nueva: 2 };

function tabla(filas) {
  const ver = filas.filter((f) => f.que !== 'igual').sort((a, b) => orden[a.que] - orden[b.que] || Boolean(b.aviso) - Boolean(a.aviso) || a.linea - b.linea);
  if (!ver.length) return null;
  const fila = (f) => h('tr', { 'data-linea': f.linea }, h('td', {}, f.linea), h('td', {}, h('span', { class: `tc-chip tc-chip-${f.que}` }, PALABRA[f.que])),
    h('th', { scope: 'row' }, `${f.registro.sede ?? ''} · ${f.registro.nombre ?? ''}`), h('td', {}, detalle(f), f.aviso && h('p', {}, h('strong', {}, 'Aviso: '), f.aviso)));
  return h('div', { class: 'tc-caja', tabindex: '0', role: 'region', 'aria-label': 'Vista previa' }, h('table', { class: 'tc-tabla' },
    h('thead', {}, h('tr', {}, ['Fila', 'Qué pasa', 'Sede', 'Detalle'].map((t) => h('th', { scope: 'col' }, t)))), h('tbody', {}, ver.slice(0, A_LA_VISTA).map(fila))),
  ver.length > A_LA_VISTA && h('p', { class: 'muted' }, `Se ven las primeras ${A_LA_VISTA}; hay ${ver.length - A_LA_VISTA} más.`));
}

function resumen(filas) {
  const n = (q) => filas.filter((f) => f.que === q).length;
  const avisos = filas.filter((f) => f.aviso).length;
  const partes = [['Nuevas', n('nueva')], ['cambian', n('cambia')], ['iguales', n('igual')], ['por corregir', n('error')], ['con aviso', avisos]];
  return `${partes.filter(([, v], i) => i < 3 || v).map(([t, v]) => `${t}: ${v}`).join(' · ')}.`;
}

export async function abreCatalogo(raiz, cx, vigentes, { termina, vuelve }) {
  const area = h('textarea', { id: 't-pegar', class: 'tc-pegar', spellcheck: 'false', autocomplete: 'off', oninput: () => alEscribir() });
  const previa = h('div', { 'aria-live': 'polite' });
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
    pon(previa, h('p', {}, h('strong', {}, resumen(r.filas)), malas ? ' Corrija arriba o en Excel y vuelva a pegar: se guarda todo o nada.' : listas.length ? '' : ' No hay nada que guardar.'),
      r.ignoradas.length > 0 && h('p', { class: 'muted' }, `Columnas que no se usan ni se envían: ${r.ignoradas.join(', ')}.`), tabla(r.filas));
  }

  function alEscribir() {
    alerta.textContent = '';
    if (!area.value.trim()) { pon(previa); guardar.disabled = true; return; }
    const r = revisar(area.value, saber);
    if (r.error) { guardar.disabled = true; pon(previa, h('p', { class: 'tc-falla' }, r.error)); return; }
    ensena(r);
  }

  /** Lo que solo sabe el servidor (por ejemplo, que en demostración los códigos empiezan con DEMO-). */
  function alFallar(e) {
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
      await enviar(cx, 'sede', listas.map((f) => ({ expectedRev: f.rev, registro: f.registro })));
      termina(`Catálogo guardado: ${listas.length} ${listas.length === 1 ? 'sede' : 'sedes'}.`);
    } catch (e) {
      alFallar(e);
      guardar.disabled = false;
    }
  }

  pon(raiz, h('div', { class: 'tc-cab' }, h('h1', {}, 'Pegar el catálogo desde Excel')),
    h('form', { onsubmit: guarda }, h('label', { class: 'tc-etiqueta', for: 't-pegar' }, 'La tabla, con su fila de títulos'),
      h('p', { class: 'tc-ayuda', id: 't-pegar-a' }, `Columnas: ${TIPOS.sede.campos.filter((c) => c.tipo !== 'objeto').map((c) => c.etiqueta).join(', ')} y Nota. El orden no importa. Lo que no venga en la tabla queda como está.`),
      area, previa, alerta, h('div', { class: 'tc-pie' }, guardar, h('button', { type: 'button', class: 'btn', onclick: vuelve }, 'Volver sin guardar'))));
  area.setAttribute('aria-describedby', 't-pegar-a');
  area.focus();
}
