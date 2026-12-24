// Quién lee y quién escribe cada tipo de registro del tablero. Es la única lista: la lógica solo la consulta.
// Cambiar un permiso es cambiar una fila aquí y su copia a mano en python/tests/js/tablero_api.test.mjs.

export const ROLES = ['lectura', 'canales', 'mantenimiento', 'personas', 'seguridad', 'gestion_riesgo', 'seguimiento', 'admin'];

const TODOS = ROLES;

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
  registro_externo: [['seguimiento', 'gestion_riesgo'], TODOS],
};

/** ¿Alguno de `roles` puede `accion` («leer» o «escribir») los registros de `tipo`? */
export function puede(roles, accion, tipo) {
  if (!Object.hasOwn(MATRIZ, tipo)) return false;
  const [escriben, leen] = MATRIZ[tipo];
  const permitidos = accion === 'escribir' ? escriben : accion === 'leer' ? [...escriben, ...leen] : [];
  return roles.some((r) => permitidos.includes(r));
}

export const tiposQuePuede = (roles, accion) => Object.keys(MATRIZ).filter((t) => puede(roles, accion, t));

/** El documento completo trae los nueve tipos: solo lo ve quien puede leerlos todos (lectura y seguimiento). */
export const veTodo = (roles) => Object.keys(MATRIZ).every((t) => puede(roles, 'leer', t));
