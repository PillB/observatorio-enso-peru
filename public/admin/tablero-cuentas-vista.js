// La pestaña «Cuentas», solo para quien administra: quién tiene acceso, a qué, hasta cuándo, y cómo dárselo o quitárselo.
// La lista de permisos y sus reglas están en tablero-accesos.js; aquí solo se dibujan. El servidor las vuelve a comprobar.
import { dichoCarga, dichoVe, leeSalud } from './tablero-accesos.js';
import { dichoPlazo, paisDe, SITUACION, veces } from './tablero-cuentas-dichos.js';
import { formulario } from './tablero-cuentas-form.js';
import { vistaIngresos, vistaRegistro } from './tablero-cuentas-registro.js';
import { api, bajaCsv, cuando, h, pon } from './tablero-piezas.js';

const PRONTO_MS = 7 * 864e5;
const venceProxima = (c) => c.situacion === 'activa' && c.vence && Date.parse(c.vence) - Date.now() < PRONTO_MS;
const llana = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

const FILTROS = {
  todas: ['Con acceso o por tenerlo', (c) => !['baja', 'suspendida', 'vencida'].includes(c.situacion)],
  plazo: ['Con plazo', (c) => Boolean(c.vence)],
  atencion: ['Por atender', (c) => c.porRevisar || c.cerradaPorSalud || Boolean(c.paisNuevo) || venceProxima(c) || c.situacion === 'pendiente'],
  sin: ['Sin acceso', (c) => ['baja', 'suspendida', 'vencida'].includes(c.situacion)],
  salud: ['Lee salud del personal', (c) => leeSalud(c) && !['baja', 'suspendida', 'vencida'].includes(c.situacion)],
  toda: ['Todas', () => true],
};

// --- Cuadros ------------------------------------------------------------------------------------------------------------------

/** Un cuadro que devuelve lo que se eligió, o null si se cerró. `pie(cierra)` da sus botones. */
function cuadro(titulo, cuerpo, pie) {
  const d = document.getElementById('t-dialogo');
  return new Promise((listo) => {
    let dicho = null;
    const cierra = (v) => { dicho = v; d.close(); };
    // El vaciado de tablero.js y este aviso llegan juntos: el cuadro siguiente se abre recién después.
    d.addEventListener('close', () => setTimeout(() => listo(dicho)), { once: true });
    pon(d, h('h2', { id: 't-dialogo-titulo', tabindex: '-1' }, titulo), cuerpo, h('div', { class: 'tc-pie' }, pie(cierra)));
    d.showModal();
    (d.querySelector('input:not([readonly])') || d.querySelector('h2')).focus();
  });
}

const boton = (texto, clase, onclick) => h('button', { type: 'button', class: clase, onclick }, texto);
const confirma = (titulo, texto, si) => cuadro(titulo, h('p', {}, texto), (cierra) => [boton('Cancelar', 'btn', () => cierra(null)), boton(si, 'btn btn-primary', () => cierra(true))]);

/** Pide otra vez la contraseña de quien administra. true si entró. */
function pideClave(cx) {
  const clave = h('input', { id: 'tu-clave', type: 'password', autocomplete: 'current-password', maxlength: 200, required: true });
  const falla = h('p', { class: 'gc-error', role: 'alert' });
  let cierra;
  const envia = async (ev) => {
    ev.preventDefault();
    falla.textContent = '';
    try {
      await api('login', { username: cx.me.usuario, password: clave.value });
      cierra(true);
    } catch (e) {
      falla.textContent = e.message;
      clave.select();
    }
  };
  const form = h('form', { id: 'tu-clave-form', onsubmit: envia }, h('p', {}, 'Han pasado más de 15 minutos desde que entró. Es para que nadie cambie accesos en una computadora que quedó abierta.'),
    h('input', { type: 'text', autocomplete: 'username', value: cx.me.usuario, hidden: true, readonly: true }), h('label', { class: 'tc-campo', for: 'tu-clave' }, h('span', { class: 'tc-etiqueta' }, `Contraseña de ${cx.me.usuario}`), clave), falla);
  return cuadro('Escriba otra vez su contraseña', form, (c) => { cierra = c; return [boton('Cancelar', 'btn', () => c(null)), h('button', { type: 'submit', form: 'tu-clave-form', class: 'btn btn-primary' }, 'Continuar')]; });
}

/** Envía un cambio; si el servidor pide la contraseña otra vez, la pide y lo repite una vez. */
async function manda(cx, cuerpo) {
  try {
    return await api('cuentas', cuerpo);
  } catch (e) {
    if (!e.data?.confirmar) throw e;
    if (!await pideClave(cx)) throw new Error('Sin su contraseña no se guardó nada.');
    return api('cuentas', cuerpo);
  }
}

/** true si quedó copiado. */
async function copia(texto, campo, aviso) {
  try {
    await navigator.clipboard.writeText(texto);
    aviso.textContent = 'Copiado.';
    return true;
  } catch {
    campo.select();
    aviso.textContent = 'El navegador no dejó copiar. El enlace quedó marcado: cópielo con el teclado.';
    return false;
  }
}

/** Muestra el enlace, que no vuelve a salir. Devuelve lo que falta decir si se cerró sin copiarlo. */
async function daInvitacion({ cuenta, invitacion }) {
  const nombre = cuenta.nombre || cuenta.usuario;
  const mensaje = `Hola, ${nombre}:\n\nAbra este enlace para crear su contraseña del tablero. Sirve una sola vez, hasta el ${cuando(invitacion.venceEn)} (hora de Lima).\n\n${invitacion.enlace}\n\nSu usuario es: ${cuenta.usuario}\n`;
  const campo = h('input', { type: 'text', readonly: true, value: invitacion.enlace, 'aria-label': 'Enlace de la invitación', onfocus: () => campo.select() });
  const aviso = h('p', { role: 'status', class: 'gc-meta' });
  let copiado = false;
  const lleva = async (que) => { copiado = await copia(que, campo, aviso) || copiado; };
  // El primer Esc avisa; el segundo cierra, para no encerrar a nadie.
  const frena = (ev) => { if (!copiado && !aviso.textContent) { ev.preventDefault(); aviso.textContent = 'Todavía no copió el enlace, y no se vuelve a mostrar. Esc otra vez lo cierra.'; } };
  const d = document.getElementById('t-dialogo');
  d.addEventListener('cancel', frena);
  await cuadro(`Invitación para ${nombre}`, h('div', { class: 'tc-campo' }, h('p', {}, `Envíesela por un medio que solo lea esa persona. Quien abra el enlace primero se queda con la cuenta. Vence ${cuando(invitacion.venceEn)} y no se vuelve a mostrar.`), campo, aviso),
    (cierra) => [boton('Copiar el mensaje', 'btn btn-primary', () => lleva(mensaje)), boton('Copiar solo el enlace', 'btn', () => lleva(invitacion.enlace)),
      cuenta.correo && h('a', { class: 'btn', href: `mailto:${encodeURIComponent(cuenta.correo)}?subject=${encodeURIComponent('Su acceso al tablero')}&body=${encodeURIComponent(mensaje)}`, onclick: () => { copiado = true; } }, 'Escribirle un correo'), boton('Listo', 'btn', () => cierra(true))]);
  d.removeEventListener('cancel', frena);
  return copiado ? '' : ' Si no copió el enlace, «Nueva invitación» da otro.';
}

// --- La lista -----------------------------------------------------------------------------------------------------------------

const quien = (c) => c.nombre || c.usuario;
const PREGUNTA = {
  suspender: (c) => [`¿Suspender a ${quien(c)}?`, 'Se cierra su sesión ahora mismo y no puede entrar hasta que la reactive. Conserva su contraseña y sus permisos.', 'Suspender'],
  baja: (c) => [`¿Dar de baja a ${quien(c)}?`, 'Se cierra su sesión y se borra su contraseña. Lo que cargó y el registro quedan. Su nombre y su correo se borran a los dos años.', 'Dar de baja'],
  invitar: (c) => [`¿Dar una invitación nueva a ${quien(c)}?`, 'Su contraseña de ahora deja de servir y se cierra su sesión. Va a crear otra con el enlace.', 'Dar invitación'],
  'cerrar-sesiones': (c) => [`¿Cerrar las sesiones de ${quien(c)}?`, 'Tiene que volver a entrar en cada equipo, con la misma contraseña.', 'Cerrar sesiones'],
};
const HECHO = { suspender: 'quedó suspendida', baja: 'quedó de baja', invitar: 'tiene una invitación nueva', reactivar: 'quedó activa', revisar: 'quedó revisada', 'cerrar-sesiones': 'ya no tiene sesiones abiertas', crear: 'quedó creada', cambiar: 'quedó guardada' };

function chips(c) {
  const lista = [[SITUACION[c.situacion], c.situacion === 'activa' ? '' : 'tc-chip-falta'], c.origen === 'rescate' && ['De rescate', ''], c.origen === 'secreto' && ['De Cloudflare', ''], leeSalud(c) && (c.cerradaPorSalud ? ['Cerrada: quítele la salud del personal', 'tc-chip-error'] : ['Lee salud del personal', '']), venceProxima(c) && ['Vence pronto', 'tc-chip-falta'],
    c.porRevisar && ['Por revisar', 'tc-chip-falta'], c.paisNuevo && [`Entró desde ${paisDe(c.paisNuevo.pais)}`, 'tc-chip-error']];
  return lista.filter(Boolean).map(([t, clase]) => h('span', { class: `tc-chip ${clase}` }, t));
}

const uso = (c) => [c.ultimoIngreso ? `Último ingreso ${cuando(c.ultimoIngreso)}` : 'Nunca entró', c.ultimoIngreso && `${veces(c.ingresosMes, 'vez', 'veces')} en 30 días`, c.fallidosMes > 0 && veces(c.fallidosMes, 'intento fallido', 'intentos fallidos'), c.sesiones > 0 && veces(c.sesiones, 'sesión abierta', 'sesiones abiertas')].filter(Boolean).join(' · ');

/** Lo que se puede hacer con una cuenta, según cómo está. */
function accionesDe(c, yo) {
  if (c.origen === 'rescate' || c.usuario === yo) return [];
  const activa = !['suspendida', 'baja'].includes(c.situacion);
  return [activa && 'cambiar', activa && 'suspender', !activa && 'reactivar', c.sesiones > 0 && 'cerrar-sesiones', activa && 'invitar', c.porRevisar && 'revisar', c.situacion !== 'baja' && 'baja'].filter(Boolean);
}
const BOTON = { cambiar: 'Cambiar', suspender: 'Suspender', reactivar: 'Reactivar', 'cerrar-sesiones': 'Cerrar sesiones', invitar: 'Nueva invitación', revisar: 'Marcar como revisada', baja: 'Dar de baja' };

function porQueNo(c, yo) {
  if (c.origen === 'rescate') return 'Está en Cloudflare (TABLERO_USERS) y solo se cambia ahí: así nadie pierde el control del tablero.';
  return c.usuario === yo ? 'Es la suya. La cambia otra persona que administre.' : '';
}

function ficha(c, yo, toca) {
  return h('li', { class: 'gc-item tu-cuenta', 'data-usuario': c.usuario }, h('h2', {}, quien(c), c.nombre && h('span', { class: 'gc-meta' }, ` ${c.usuario}`)), h('div', { class: 'gc-places' }, chips(c)),
    h('dl', { class: 'tu-datos' }, h('dt', {}, 'Ve'), h('dd', {}, dichoVe(c)), h('dt', {}, 'Carga'), h('dd', {}, dichoCarga(c)), h('dt', {}, 'Acceso'), h('dd', {}, dichoPlazo(c)), c.correo && [h('dt', {}, 'Correo'), h('dd', {}, c.correo)]),
    h('p', { class: 'gc-meta' }, uso(c)), porQueNo(c, yo) && h('p', { class: 'tc-ayuda' }, porQueNo(c, yo)),
    h('div', { class: 'gc-actions' }, [...accionesDe(c, yo), 'ingresos'].map((a) => h('button', { type: 'button', class: 'btn btn-small', 'data-accion': a, 'aria-label': `${BOTON[a] || 'Ver ingresos'}: ${c.usuario}`, onclick: () => toca(a, c) }, BOTON[a] || 'Ver ingresos'))));
}

const suma = (cuentas) => {
  const [, porAtender] = FILTROS.atencion, activas = cuentas.filter((c) => c.situacion === 'activa' && !c.cerradaPorSalud).length, n = cuentas.filter(porAtender).length;
  return `${veces(activas, 'cuenta puede', 'cuentas pueden')} entrar ahora.${n ? ` ${veces(n, 'está', 'están')} por atender.` : ''} Lo público se ve sin cuenta.`;
};

export async function vistaCuentas(raiz, cx, mensaje = '', foco = null) {
  const { cuentas } = await api('cuentas');
  const vuelve = (texto = '', usuario = null) => cx.trae(() => vistaCuentas(raiz, cx, texto, usuario));
  const vuelveSiPuede = async () => { if (await cx.deja()) await vuelve(); };
  const lista = h('ul', { class: 'gc-list' }), cuantas = h('p', { class: 'muted', role: 'status' });
  let filtro = 'todas', busca = '';

  async function hace(accion, c) {
    if (accion === 'ingresos') return cx.trae(() => vistaIngresos(raiz, cx, c.usuario, vuelveSiPuede));
    if (accion === 'cambiar') return edita(c);
    if (PREGUNTA[accion] && !await confirma(...PREGUNTA[accion](c))) return null;
    cx.di('');
    try {
      const r = await manda(cx, { accion, usuario: c.usuario, expectedRev: c.rev });
      const falta = r.invitacion ? await daInvitacion(r) : '';
      return await vuelve(`La cuenta ${c.usuario} ${HECHO[accion]}.${falta}`, c.usuario);
    } catch (e) {
      return cx.falla(e);
    }
  }

  function edita(c) {
    const accion = c ? 'cambiar' : 'crear';
    const envia = async (usuario, cuenta) => {
      try {
        const r = await manda(cx, { accion, usuario, expectedRev: c ? c.rev : 0, cuenta });
        const falta = r.invitacion ? await daInvitacion(r) : '';
        await vuelve(`La cuenta ${usuario} ${HECHO[accion]}.${falta}`, usuario);
      } catch (e) {
        if (e.status === 401) cx.sinSesion();
        throw e;
      }
    };
    cx.muestra(vuelveSiPuede);
    pon(raiz, h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, c ? `Cambiar a ${quien(c)}` : 'Cuenta nueva'),
      c?.origen === 'secreto' && h('p', { class: 'tc-aviso' }, 'Esta cuenta vive en Cloudflare. Al guardar pasa a manejarse aquí: conserva su contraseña, y tiene que volver a entrar.')), formulario({ cuenta: c, real: cx.me.modo === 'real', envia, toca: cx.toca, vuelve: vuelveSiPuede }));
    raiz.querySelector('h1').focus();
  }

  function dibuja() {
    const van = cuentas.filter((c) => FILTROS[filtro][1](c) && llana([c.usuario, c.nombre, c.correo].filter(Boolean).join(' ')).includes(llana(busca)));
    pon(lista, van.map((c) => ficha(c, cx.me.usuario, hace)));
    cuantas.textContent = van.length ? `Se ven ${van.length} de ${cuentas.length}.` : 'Ninguna cuenta con ese filtro.';
  }

  cx.muestra();
  pon(raiz, h('div', { class: 'tc-cab' }, h('h1', { tabindex: '-1' }, 'Cuentas'), h('p', { class: 'muted' }, suma(cuentas))),
    h('div', { class: 'tc-barra' }, boton('Cuenta nueva', 'btn btn-primary', () => edita(null)), boton('Registro de uso', 'btn', () => cx.trae(() => vistaRegistro(raiz, cx, cuentas.map((c) => c.usuario), vuelveSiPuede))), boton('Descargar CSV', 'btn', () => bajaCsv('cuentas/exportar?que=cuentas', 'tablero-cuentas.csv').catch(cx.falla))),
    h('div', { class: 'tc-barra' }, h('label', { class: 'tc-buscar' }, 'Buscar por nombre, usuario o correo', h('input', { type: 'search', oninput: (ev) => { busca = ev.target.value; dibuja(); } })),
      h('label', { class: 'tc-buscar' }, 'Mostrar', h('select', { onchange: (ev) => { filtro = ev.target.value; dibuja(); } }, Object.entries(FILTROS).map(([v, [t]]) => h('option', { value: v }, t))))), cuantas, lista);
  dibuja();
  cx.di(mensaje);
  (foco && lista.querySelector(`[data-usuario="${foco}"] button`) || raiz.querySelector('h1')).focus();
}
