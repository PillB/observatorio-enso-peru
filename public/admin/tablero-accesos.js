// Qué puede tener una cuenta del tablero: pantallas, frente interno, áreas que carga y plazo. La usan el servidor
// (functions/_lib/tablero-cuentas.js) y la consola (tablero-cuentas-vista.js): una sola lista y una sola validación.

/** Las pantallas con cuenta. Lo público (`#/publico/…`) no está aquí porque se ve sin cuenta. */
export const PANTALLAS = [
  { id: 'amanecio', nombre: 'Cómo amaneció', ruta: '#/' },
  { id: 'viene', nombre: 'Lo que viene', ruta: '#/viene' },
  { id: 'detalle', nombre: 'Detalle', ruta: '#/detalle' },
  { id: 'indicadores', nombre: 'Indicadores', ruta: '#/indicadores' },
];
export const IDS_PANTALLAS = PANTALLAS.map((p) => p.id);

/** Los permisos de carga y de administración. `lectura` no está: mirar se da por pantalla. */
export const PERMISOS = [
  { id: 'canales', nombre: 'Canales', ayuda: 'Carga la continuidad de las agencias y su entorno.' },
  { id: 'mantenimiento', nombre: 'Mantenimiento', ayuda: 'Carga la infraestructura.' },
  { id: 'personas', nombre: 'Personas', ayuda: 'Carga los totales de salud del personal.' },
  { id: 'seguridad', nombre: 'Seguridad', ayuda: 'Carga el equipo de seguridad y el entorno.' },
  { id: 'gestion_riesgo', nombre: 'Gestión del riesgo', ayuda: 'Carga el catálogo de sedes, la continuidad, el entorno y las inspecciones.' },
  { id: 'seguimiento', nombre: 'Seguimiento', ayuda: 'Carga las medidas y los indicadores del frente interno, y lee todo lo interno en la consola.' },
  { id: 'externo', nombre: 'Frente externo', ayuda: 'Anota hechos y conteos de afuera. No lee nada interno.' },
  { id: 'pedir_datos', nombre: 'Pedir datos nuevos', ayuda: 'Pide desde las pantallas una lectura de las fuentes de afuera, una vez cada 12 horas. No carga ni cambia nada.' },
  { id: 'probador', nombre: 'Prueba el sitio', ayuda: 'Envía reportes de problemas con capturas y lee los del sitio público. No ve nada del tablero.' },
  { id: 'supervisor', nombre: 'Supervisa los reportes', ayuda: 'Clasifica y cierra los reportes de problemas, y ve quién los envió.' },
  { id: 'admin', nombre: 'Administra', ayuda: 'Maneja las cuentas, la configuración, el catálogo de sedes, las medidas, los indicadores del frente interno y los reportes de problemas.' },
];
export const IDS_PERMISOS = PERMISOS.map((p) => p.id);

/** Puntos de partida del formulario. No se guardan: lo que vale es lo que queda marcado. La primera es la de una cuenta nueva: la que
 * menos muestra. Administrar no trae pantallas: quien administra no ve la salud del personal si nadie se la da aparte. */
export const PLANTILLAS = [
  { id: 'afuera', nombre: 'Solo ver, sin lo interno', permisos: { roles: [], pantallas: IDS_PANTALLAS, interno: false } },
  { id: 'ver', nombre: 'Solo ver, todo', permisos: { roles: [], pantallas: IDS_PANTALLAS, interno: true } },
  { id: 'anota', nombre: 'Solo anotar lo externo', permisos: { roles: ['externo'], pantallas: [], interno: false } },
  { id: 'carga', nombre: 'Solo cargar datos', permisos: { roles: ['canales'], pantallas: [], interno: false } },
  { id: 'admin', nombre: 'Administra', permisos: { roles: ['admin'], pantallas: [], interno: false } },
];

export const USUARIO_RE = /^[a-z0-9._-]{3,32}$/;
const CORREO_RE = /^[^\s@<>"',;:\\]{1,64}@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,24}$/;
const HORA_RE = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/;

const falla = (campo, mensaje) => ({ campo, mensaje });
const horaBien = (s) => HORA_RE.test(s) && !Number.isNaN(Date.parse(s));
const subconjunto = (lista, de) => Array.isArray(lista) && lista.every((x) => de.includes(x)) && new Set(lista).size === lista.length;
const limpia = (s) => (typeof s === 'string' ? s.normalize('NFC').replace(/\s+/g, ' ').trim() : s);

const ordena = (lista, de) => (subconjunto(lista, de) ? de.filter((x) => lista.includes(x)) : lista);

/** Un dato opcional sin escribir es null, nunca '': el índice que impide repetir un correo solo deja fuera los nulos. */
const opcional = (s) => limpia(s) || null;

/** Lo escrito, como se guarda: sin espacios de más, el correo en minúsculas y las listas en su orden de siempre. */
export function normaliza(cuenta) {
  const c = cuenta || {}, correo = opcional(c.correo);
  return {
    nombre: opcional(c.nombre), correo: typeof correo === 'string' ? correo.toLowerCase() : correo,
    roles: ordena(c.roles, IDS_PERMISOS), pantallas: ordena(c.pantallas, IDS_PANTALLAS), interno: c.interno,
    desde: c.desde || null, vence: c.vence || null,
  };
}

// Ni caracteres de control ni los que cambian el sentido de lectura: con ellos un nombre se puede disfrazar de otro.
// eslint-disable-next-line no-control-regex -- es justo lo que se busca
const RARO_RE = /[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/;
const correoBien = (c) => typeof c === 'string' && c.length <= 254 && CORREO_RE.test(c);
const nombreBien = (n) => typeof n === 'string' && n.length >= 2 && n.length <= 80 && !RARO_RE.test(n);

/** El nombre y el correo son opcionales, cada uno por separado (compensación T581). Lo que se escribe se revisa. */
function fallasDePersona(c) {
  return [
    c.nombre === null || nombreBien(c.nombre) ? null : falla('nombre', 'Escriba el nombre, de 2 a 80 letras, o deje el campo vacío.'),
    c.correo === null || correoBien(c.correo) ? null : falla('correo', 'Escriba un correo como nombre@organizacion.pe, o deje el campo vacío.'),
  ];
}

function fallasDePermisos(c) {
  const formas = subconjunto(c.roles, IDS_PERMISOS) && subconjunto(c.pantallas, IDS_PANTALLAS) && typeof c.interno === 'boolean';
  if (!formas) return [falla('permisos', 'Hay un permiso o una pantalla que no existe. Recargue la página.')];
  if (!c.roles.length && !c.pantallas.length) return [falla('permisos', 'Marque al menos una pantalla o un área que carga. Para lo público no hace falta cuenta.')];
  if (c.pantallas.length) return [];
  return [c.interno ? falla('interno', 'El frente interno se ve en las pantallas: marque al menos una.') : null,
    c.roles.includes('pedir_datos') ? falla('roles', 'Los datos nuevos se piden desde las pantallas: marque al menos una.') : null];
}

function fallasDePlazo(c, ahora) {
  if ([c.desde, c.vence].some((x) => x !== null && !horaBien(x))) return [falla('vence', 'Esa fecha no se entiende.')];
  if (c.vence !== null && Date.parse(c.vence) <= ahora) return [falla('vence', 'El vencimiento ya pasó. Elija una fecha futura, o suspenda la cuenta.')];
  return [c.desde !== null && c.vence !== null && c.desde >= c.vence ? falla('desde', 'Empieza después de vencer.') : null];
}

/** Lo que está mal en una cuenta ya normalizada, [] si nada. */
export const fallasDeCuenta = (c, ahora) => [...fallasDePersona(c), ...fallasDePermisos(c), ...fallasDePlazo(c, ahora)].filter(Boolean);

/** ¿Con esos permisos se lee la salud del personal? Se avisa al darlo y se marca en la lista. Es la misma cuenta que hace el servidor
 * con sus propias tablas (tablero-permisos.js); una prueba compara las dos en todas las combinaciones. */
export const leeSalud = ({ roles, pantallas, interno }) => roles.some((r) => r === 'personas' || r === 'seguimiento') || (interno && pantallas.some((p) => p !== 'viene'));

const enumera = (l) => (l.length < 2 ? l.join('') : `${l.slice(0, -1).join(', ')} y ${l.at(-1)}`);
const nombres = (ids, de) => de.filter((x) => ids.includes(x.id)).map((x) => x.nombre);

/** «Ve: Cómo amaneció y Lo que viene, sin lo interno». */
export function dichoVe({ pantallas, interno }) {
  if (!pantallas.length) return 'No ve las pantallas';
  const cuales = pantallas.length === PANTALLAS.length ? 'Todas las pantallas' : enumera(nombres(pantallas, PANTALLAS));
  return `${cuales}, ${interno ? 'con lo interno' : 'sin lo interno'}`;
}

/** «Canales y Seguridad», con «; pide datos nuevos» si puede: eso no es cargar. */
export function dichoCarga({ roles }) {
  const carga = enumera(nombres(roles.filter((r) => r !== 'pedir_datos'), PERMISOS)) || 'No carga nada';
  return `${carga}${roles.includes('pedir_datos') ? '; pide datos nuevos' : ''}`;
}
