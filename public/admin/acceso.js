// La invitación: la persona crea su contraseña y la ve una sola vez.
//
// El token llega después de «#» y se quita de la barra al leerlo: así no queda en el historial ni se va en una captura. Abrir la página no
// lo gasta; lo gasta el botón, porque los correos y los chats abren los enlaces para revisarlos.
import { api, cuando, h, pon } from './tablero-piezas.js';

const caja = document.getElementById('a-caja');
let token = '';

function muestra(titulo, ...resto) {
  pon(caja, h('h1', { tabindex: '-1' }, titulo), ...resto);
  caja.querySelector('h1').focus();
}

const pedirOtra = (e) => muestra('No se puede usar este enlace', h('p', { role: 'alert' }, e.message));
const sinRed = (e, otraVez) => muestra('No se pudo conectar', h('p', { role: 'alert' }, e.message), h('button', { type: 'button', class: 'btn btn-primary', onclick: otraVez }, 'Volver a intentar'));
const falla = (e, otraVez) => ([400, 410].includes(e.status) ? pedirOtra(e) : sinRed(e, otraVez));

function lista({ usuario, clave }) {
  token = '';
  const campo = h('input', { id: 'a-clave', type: 'text', readonly: true, value: clave, class: 'tu-clave', spellcheck: 'false', autocomplete: 'off', onfocus: () => campo.select() });
  const aviso = h('p', { role: 'status', class: 'gc-meta' });
  const copia = async () => {
    try { await navigator.clipboard.writeText(clave); aviso.textContent = 'Copiada.'; } catch { campo.select(); aviso.textContent = 'El navegador no dejó copiar. Quedó marcada: cópiela con el teclado.'; }
  };
  muestra('Guarde su contraseña ahora', h('p', {}, 'No se vuelve a mostrar, y nadie más la conoce. Guárdela en su administrador de contraseñas.'), h('p', {}, 'Su usuario: ', h('strong', {}, usuario)),
    h('label', { for: 'a-clave' }, 'Su contraseña'), campo, h('div', { class: 'gc-actions' }, h('button', { type: 'button', class: 'btn btn-primary', onclick: copia }, 'Copiar la contraseña')), aviso,
    h('p', {}, 'Cuando la tenga guardada: ', h('a', { href: '../tablero/' }, 'entrar al tablero'), ' o ', h('a', { href: 'tablero.html' }, 'a la consola de carga'), '.'));
}

async function crea(ev) {
  ev.target.disabled = true;
  try {
    lista(await api('invitacion', { token, crear: true }));
  } catch (e) {
    // Sin respuesta no se sabe si se creó: el enlace ya puede estar gastado, y la contraseña no se puede volver a mostrar.
    falla(e.status === 0 ? Object.assign(new Error('Sin conexión. Vuelva a intentar. Si el enlace dice que ya se usó, pida otro.'), { status: 0 }) : e, abre);
  }
}

async function abre() {
  try {
    const { usuario, nombre, venceEn, desde, vence } = await api('invitacion', { token });
    muestra(`Hola, ${nombre || usuario}`, h('p', {}, 'Con el botón se crea su contraseña del tablero y se muestra una sola vez. Tenga a mano dónde guardarla.'),
      desde && Date.parse(desde) > Date.now() && h('p', {}, `Su acceso empieza ${cuando(desde)}.`), vence && h('p', {}, `Su acceso vence ${cuando(vence)}.`),
      h('p', { class: 'muted small' }, `El enlace sirve una vez, hasta ${cuando(venceEn)} (hora de Lima). Su usuario, lo que haga en el tablero y, si los dieron, su nombre y su correo se guardan en Cloudflare, una empresa de Estados Unidos, para saber quién hizo cada cambio. Los ve quien administra. A los dos años de darse de baja la cuenta se borran el nombre y el correo.`),
      h('button', { type: 'button', class: 'btn btn-primary', onclick: crea }, 'Crear mi contraseña'));
  } catch (e) {
    falla(e, abre);
  }
}

function lee() {
  token = location.hash.slice(1);
  history.replaceState(null, '', location.pathname);
  if (token) abre();
  else pedirOtra(new Error('El enlace está incompleto, o la página se recargó. Ábralo otra vez desde el mensaje que le enviaron.'));
}
// Con la página abierta, otro enlace solo cambia lo que va después de «#»: el navegador no la vuelve a cargar.
window.addEventListener('hashchange', lee);
lee();
