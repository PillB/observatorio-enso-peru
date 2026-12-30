// El formulario de una cuenta: quién es, qué ve, qué carga y hasta cuándo.
import { dichoCarga, dichoVe, fallasDeCuenta, leeSalud, normaliza, PANTALLAS, PERMISOS, PLANTILLAS, USUARIO_RE } from './tablero-accesos.js';
import { aLima, aUtc, h, pon } from './tablero-piezas.js';

const PLAZOS = [['24 horas', 24], ['7 días', 7 * 24], ['30 días', 30 * 24]];
const enHoras = (n) => aLima(new Date(Date.now() + n * 3600e3).toISOString());

function campo(id, etiqueta, ayuda, input) {
  return h('div', { class: 'tc-campo', 'data-campo': id }, h('label', { class: 'tc-etiqueta', for: `c-${id}` }, etiqueta), ayuda && h('p', { class: 'tc-ayuda', id: `c-${id}-a` }, ayuda), input, h('p', { class: 'tc-falla', id: `c-${id}-e` }));
}
const escribe = (id, valor, extra = {}) => h('input', { id: `c-${id}`, name: id, type: 'text', autocomplete: 'off', value: valor || '', 'aria-describedby': `c-${id}-a c-${id}-e`, ...extra });
const casilla = (nombre, valor, marcada, titulo, ayuda) => h('label', { class: 'tc-opcion tu-opcion' }, h('input', { type: 'checkbox', name: nombre, value: valor, checked: marcada }), h('span', {}, titulo, ayuda && h('small', {}, ayuda)));
const grupo = (id, titulo, ayuda, ...hijos) => h('fieldset', { class: 'tc-para', 'data-campo': id }, h('legend', {}, titulo), h('p', { class: 'tc-ayuda' }, ayuda), ...hijos, h('p', { class: 'tc-falla' }));

function marca(form, fallas) {
  let primera = null;
  for (const c of form.querySelectorAll('[data-campo]')) {
    const f = fallas.find((x) => x.campo === c.dataset.campo), input = c.querySelector('input');
    c.querySelector(':scope > .tc-falla').textContent = f ? f.mensaje : '';
    input.toggleAttribute('aria-invalid', false);
    if (f) { input.setAttribute('aria-invalid', 'true'); primera ??= input; }
  }
  primera?.focus();
}

/**
 *   cuenta: la que se cambia, o null para una nueva
 *   real: el tablero tiene datos de verdad
 *   envia(usuario, datos): guarda; lanza el error de la API si no se pudo
 */
export function formulario({ cuenta, real, envia, toca, vuelve }) {
  const c = cuenta || { ...PLANTILLAS[0].permisos };
  const pone = { usuario: escribe('usuario', '', { autocapitalize: 'none', spellcheck: 'false', maxlength: 32 }), nombre: escribe('nombre', c.nombre, { maxlength: 80 }), correo: escribe('correo', c.correo, { type: 'email', autocapitalize: 'none', maxlength: 254 }) };
  const vence = escribe('vence', c.vence && aLima(c.vence), { type: 'datetime-local' }), desde = escribe('desde', c.desde && aLima(c.desde), { type: 'datetime-local' });
  const resumen = h('div', { class: 'tc-aviso', role: 'status' }), alerta = h('p', { class: 'gc-error', role: 'alert' });
  const marcadas = (n) => [...form.querySelectorAll(`input[name="${n}"]:checked`)].map((x) => x.value);
  const lee = () => normaliza({
    nombre: pone.nombre.value, correo: pone.correo.value, roles: marcadas('rol'), pantallas: marcadas('pantalla'), interno: marcadas('interno').length > 0 && marcadas('pantalla').length > 0,
    vence: vence.value ? aUtc(vence.value) : null, desde: desde.value ? aUtc(desde.value) : null,
  });
  const usuario = () => (cuenta ? cuenta.usuario : pone.usuario.value.trim().toLowerCase());

  function actualiza() {
    const d = lee();
    form.querySelector('input[name="interno"]').disabled = !d.pantallas.length;
    pon(resumen, h('strong', {}, 'Va a poder: '), `ver ${dichoVe(d).replace(/^./, (x) => x.toLowerCase())}. Cargar: ${dichoCarga(d).replace('No carga nada', 'nada')}.`.replace('ver no ve las pantallas', 'ninguna pantalla'),
      leeSalud(d) && h('p', { class: 'tu-salud' }, h('strong', {}, 'Lee la salud del personal'), ` (totales por grupo). ${real ? 'Con datos reales, darla necesita la aprobación de una segunda persona, y la consola todavía no la tiene: el servidor no lo va a guardar.' : 'Délo solo a quien lo necesita para su trabajo: queda marcado en la lista y en el registro.'}`));
  }

  function usa({ permisos }) {
    for (const x of form.querySelectorAll('input[type="checkbox"]')) x.checked = { rol: permisos.roles, pantalla: permisos.pantallas, interno: permisos.interno ? ['si'] : [] }[x.name].includes(x.value);
    actualiza();
    toca();
  }

  async function guarda(ev) {
    ev.preventDefault();
    alerta.textContent = '';
    const d = lee(), quien = usuario();
    const fallas = [...(USUARIO_RE.test(quien) ? [] : [{ campo: 'usuario', mensaje: 'De 3 a 32 letras minúsculas sin tilde, números, puntos o guiones.' }]), ...fallasDeCuenta(d, Date.now())];
    marca(form, fallas);
    if (fallas.length) return;
    const boton = form.querySelector('[type="submit"]');
    boton.disabled = true;
    try {
      await envia(quien, d);
    } catch (e) {
      marca(form, e.data?.fallas || []);
      alerta.textContent = e.message;
    } finally {
      boton.disabled = false;
    }
  }

  /** «maria.perez@…» → «maria.perez», hasta que alguien escriba otro. */
  function propone() {
    if (cuenta || pone.usuario.dataset.escrito) return;
    pone.usuario.value = pone.correo.value.split('@')[0].normalize('NFD').toLowerCase().replace(/[^a-z0-9._-]/g, '').slice(0, 32);
  }
  pone.correo.addEventListener('change', propone);
  pone.usuario.addEventListener('input', () => { pone.usuario.dataset.escrito = pone.usuario.value ? 'si' : ''; });

  const form = h('form', { novalidate: true, class: 'tu-form', onsubmit: guarda, oninput: () => { toca(); actualiza(); } },
    h('div', { class: 'tc-campos' },
      campo('nombre', 'Nombre y apellido (opcional)', 'Sin él, la lista y el registro solo muestran el usuario.', pone.nombre),
      campo('correo', 'Correo (opcional)', 'El sitio no le escribe: usted le envía la invitación. Sin él, el usuario se escribe a mano.', pone.correo),
      !cuenta && campo('usuario', 'Usuario', 'Con él entra. No se puede cambiar después.', pone.usuario)),
    h('div', { class: 'tu-plantillas', role: 'group', 'aria-label': 'Empezar con' }, h('span', { class: 'gc-label' }, 'Empezar con'), PLANTILLAS.map((p) => h('button', { type: 'button', class: 'btn btn-small', onclick: () => usa(p) }, p.nombre))),
    grupo('permisos', 'Qué pantallas ve', 'Lo público se ve sin cuenta. Los datos oficiales de afuera salen en todas.',
      h('div', { class: 'tc-opciones' }, PANTALLAS.map((p) => casilla('pantalla', p.id, c.pantallas.includes(p.id), p.nombre)))),
    grupo('interno', 'Información interna', 'Agencias, personal, seguridad y medidas. Sin esto, ve solo lo de afuera.', h('div', { class: 'tc-opciones' }, casilla('interno', 'si', c.interno, 'Ve también lo interno'))),
    grupo('roles', 'Qué puede cargar o cambiar', 'Cada cambio queda con su usuario. Se puede marcar más de uno, o ninguno.', h('div', { class: 'tc-opciones tu-areas' }, PERMISOS.map((p) => casilla('rol', p.id, c.roles.includes(p.id), p.nombre, p.ayuda)))),
    h('fieldset', { class: 'tc-para' }, h('legend', {}, 'Por cuánto tiempo'),
      campo('vence', 'Hasta cuándo (hora de Lima)', 'Vacío: sin plazo. Al llegar esa hora se cierra su sesión.', vence),
      h('div', { class: 'gc-actions' }, PLAZOS.map(([t, n]) => h('button', { type: 'button', class: 'btn btn-small', onclick: () => { vence.value = enHoras(n); toca(); } }, t)), h('button', { type: 'button', class: 'btn btn-small', onclick: () => { vence.value = ''; toca(); } }, 'Sin plazo')),
      h('details', { open: Boolean(c.desde) }, h('summary', {}, 'Empezar otro día'), campo('desde', 'Desde cuándo (hora de Lima)', 'Vacío: desde ahora.', desde))),
    resumen, alerta,
    h('div', { class: 'tc-pie' }, h('button', { type: 'submit', class: 'btn btn-primary' }, cuenta ? 'Guardar los cambios' : 'Crear y dar la invitación'), h('button', { type: 'button', class: 'btn', onclick: vuelve }, 'Volver sin guardar')));
  actualiza();
  return form;
}
