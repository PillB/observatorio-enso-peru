// Cómo se dice en la pestaña «Cuentas» cada situación, evento y lugar.
import { dichoCarga, dichoVe, leeSalud } from './tablero-accesos.js';
import { cuando } from './tablero-piezas.js';

export const SITUACION = { activa: 'Activa', pendiente: 'Falta que abra la invitación', futura: 'Todavía no empieza', vencida: 'Venció', suspendida: 'Suspendida', baja: 'De baja' };

const nombrePais = new Intl.DisplayNames('es', { type: 'region', fallback: 'code' });
export const paisDe = (p) => (p === 'T1' ? 'la red Tor' : nombrePais.of(p));
export const veces = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/** «Lima, Perú», o que no se sabe. */
export function lugarDe({ ciudad, pais }) {
  return [ciudad, pais && paisDe(pais)].filter(Boolean).join(', ') || 'Lugar no conocido';
}

/** «Hasta el 5 ene 18:00», con el comienzo si no empezó. */
export function dichoPlazo({ desde, vence, situacion }) {
  const partes = [situacion === 'futura' && `Desde ${cuando(desde)}`, vence && `${situacion === 'vencida' ? 'Venció' : 'Hasta'} ${cuando(vence)}`].filter(Boolean);
  return partes.join('. ') || 'Sin plazo';
}

export const EVENTOS = {
  login: 'Entró', 'login-fallido': 'Contraseña equivocada', 'login-bloqueado': 'Bloqueada 15 minutos por intentos', 'login-cuenta-cerrada': 'Quiso entrar sin acceso vigente',
  logout: 'Salió', vio: 'Miró', 'sin-permiso': 'Pidió algo que su cuenta no permite', registro: 'Guardó un dato', exportar: 'Descargó', 'pide-datos': 'Pidió datos nuevos', configuracion: 'Cambió la configuración',
  cuenta: 'Cambió una cuenta', 'clave-creada': 'Creó su contraseña',
};

const ACCION = { crear: 'Creó la cuenta', cambiar: 'Cambió la cuenta', suspender: 'Suspendió', reactivar: 'Reactivó', baja: 'Dio de baja', invitar: 'Dio una invitación nueva', revisar: 'Revisó los permisos', 'cerrar-sesiones': 'Cerró las sesiones' };
const dichoTodo = (p) => [dichoVe(p), `carga: ${dichoCarga(p)}`, dichoPlazo(p)].join('; ');

const daSalud = (antes, ahora) => Boolean(ahora) && leeSalud(ahora) && !(antes && leeSalud(antes));

/** Qué se cambió en una cuenta: solo lo que es distinto. */
function dichoCambio({ accion, antes, ahora, cambio = [] }) {
  const partes = [ACCION[accion] || accion];
  if (ahora && (!antes || dichoTodo(antes) !== dichoTodo(ahora))) partes.push(antes ? `Antes: ${dichoTodo(antes)}. Ahora: ${dichoTodo(ahora)}` : dichoTodo(ahora));
  if (daSalud(antes, ahora)) partes.push('Le dio acceso a la salud del personal');
  if (cambio.length) partes.push(`Cambió ${cambio.join(' y ')}`);
  return partes.join('. ');
}

const CON_LUGAR = /^(login|clave-creada)/;
/** El detalle de una fila del registro, en una frase. */
export function dichoDetalle({ evento, detalle, sobre }) {
  if (evento === 'cuenta' && detalle?.accion) return `${String(sobre).replace('cuenta:', '')}: ${dichoCambio(detalle)}.`;
  if (CON_LUGAR.test(evento) && detalle?.equipo) return `${lugarDe(detalle)}. ${detalle.equipo}.`;
  return sobre || (detalle?.que ? `${detalle.que}, ${veces(detalle.filas, 'fila', 'filas')}` : '');
}
