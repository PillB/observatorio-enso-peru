// Quién lee y quién escribe cada tipo de registro del tablero, y qué parte de los documentos necesita cada pantalla. Es la
// única lista: la lógica solo la consulta. Cambiar un permiso es cambiar una fila aquí y su copia a mano en
// python/tests/js/tablero_api.test.mjs (tipos) o python/tests/js/tablero_cuentas.test.mjs (pantallas).

import { IDS_PANTALLAS } from '../../public/admin/tablero-accesos.js';

export const ROLES = ['lectura', 'canales', 'mantenimiento', 'personas', 'seguridad', 'gestion_riesgo', 'seguimiento', 'externo', 'pedir_datos', 'probador', 'supervisor', 'admin'];

/** Quienes trabajan con lo interno. Escritos uno por uno: un rol nuevo no lee nada hasta que alguien lo ponga aquí. `externo` no
 * está: quien solo anota hechos de afuera no lee el catálogo de sedes ni las medidas. `pedir_datos` tampoco: no da a leer nada. `probador` y `supervisor` son de los
 * reportes de problemas (qa.js) y en el tablero no dan nada. */
const TODOS = ['lectura', 'canales', 'mantenimiento', 'personas', 'seguridad', 'gestion_riesgo', 'seguimiento', 'admin'];

/** tipo → [quién escribe, quién lee además]. Quien escribe también lee. */
const MATRIZ = {
  sede: [['gestion_riesgo', 'admin'], TODOS],
  continuidad: [['canales', 'gestion_riesgo'], ['lectura', 'seguimiento', 'seguridad']],
  infraestructura: [['mantenimiento'], ['lectura', 'seguimiento', 'gestion_riesgo', 'canales']],
  salud_personal: [['personas'], ['lectura', 'seguimiento']],
  equipo_seguridad: [['seguridad'], ['lectura', 'seguimiento']],
  entorno: [['seguridad', 'gestion_riesgo', 'canales'], ['lectura', 'seguimiento']],
  inspeccion: [['gestion_riesgo'], ['lectura', 'seguimiento', 'mantenimiento']],
  medida: [['seguimiento', 'admin'], TODOS],
  registro_externo: [['externo'], TODOS],
  indicador: [['seguimiento', 'admin'], ['lectura']],
};

/** Las cuentas del secreto de Cloudflare que anotaban hechos de afuera por su área siguen haciéndolo. En las de la consola,
 * editar lo externo es un permiso aparte y se da por su nombre. */
const ANOTABAN_LO_EXTERNO = ['seguimiento', 'gestion_riesgo'];
export const rolesDelSecreto = (roles) => ROLES.filter((r) => roles.includes(r) || (r === 'externo' && ANOTABAN_LO_EXTERNO.some((x) => roles.includes(x))));

/** ¿Alguno de `roles` puede `accion` («leer» o «escribir») los registros de `tipo`? */
export function puede(roles, accion, tipo) {
  if (!Object.hasOwn(MATRIZ, tipo)) return false;
  const [escriben, leen] = MATRIZ[tipo];
  const permitidos = accion === 'escribir' ? escriben : accion === 'leer' ? [...escriben, ...leen] : [];
  return roles.some((r) => permitidos.includes(r));
}

export const tiposQuePuede = (roles, accion) => Object.keys(MATRIZ).filter((t) => puede(roles, accion, t));

const TIPOS = Object.keys(MATRIZ);

/** Las cuentas del secreto no dicen pantallas: ve todo quien puede leer todos los tipos (lectura y seguimiento), como siempre. */
export function vistaDeRoles(roles) {
  const todo = TIPOS.every((t) => puede(roles, 'leer', t));
  return { pantallas: todo ? IDS_PANTALLAS : [], interno: todo };
}

/**
 * Qué tipos internos usa cada pantalla. «Lo que viene» pone la capacidad de las agencias y las medidas, pero no la salud del
 * personal ni el equipo de seguridad: a quien solo tiene esa pantalla no le llegan.
 */
const USA = {
  amanecio: TIPOS,
  viene: ['sede', 'continuidad', 'infraestructura', 'medida', 'registro_externo'],
  detalle: TIPOS,
  indicadores: TIPOS,
};

/** Los tipos internos que se envían a quien tiene esas pantallas: ninguno sin el frente interno. */
export function tiposEnPantallas({ pantallas, interno }) {
  const usa = new Set(interno ? pantallas.flatMap((p) => (Object.hasOwn(USA, p) ? USA[p] : [])) : []);
  return TIPOS.filter((t) => usa.has(t));
}

/** Quien ve todos los tipos en sus pantallas también lee sus listas en la consola, como `lectura`: son los mismos datos. */
export const rolesConVista = ({ roles, pantallas, interno }) => (TIPOS.length === tiposEnPantallas({ pantallas, interno }).length ? ROLES.filter((r) => r === 'lectura' || roles.includes(r)) : roles);

/** ¿Puede pedir una lectura de las fuentes? Se pide desde las pantallas: sin ninguna, el permiso no sirve. */
export const pideDatos = ({ roles, pantallas }) => roles.includes('pedir_datos') && pantallas.length > 0;

/** La proyección es de «Lo que viene». Lo externo va entero a toda pantalla: son datos oficiales ya publicados, y todas llevan
 * arriba la cinta de alertas, que no se le puede esconder a nadie. */
export const veProyeccion = ({ pantallas }) => pantallas.includes('viene');
