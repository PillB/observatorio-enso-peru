// Las ocho reglas del contraste: ¿lo de afuera y lo de adentro dicen lo mismo?
//
// Cada regla es una función pura: recibe un caso ya armado (docs/tablero/contrato/casos-contraste.json es la tabla de
// verdad, escrita a mano antes que este código) y devuelve uno de tres resultados:
//   cuadra      las dos partes dicen lo mismo
//   no_cuadra   se contradicen: alguien debe verificar
//   falta_dato  una parte no tiene dato vigente: no se afirma nada
// Un dato que falta nunca da «cuadra». Quién arma los casos a partir de los documentos: contraste.js.

/** Horas que vale cada registro interno si la configuración no dice otra cosa (contrato v1, valores provisionales). */
export const MAX_HORAS = { continuidad: 12, infraestructura: 24, salud_personal: 24, equipo_seguridad: 12, entorno: 6, inspeccion: 720 };
/** Causas de cierre que el clima puede explicar. Una falla de comunicaciones o un problema de efectivo, no. */
export const CAUSAS_CLIMA = ['agua', 'acceso', 'estructura', 'sanitario'];
/** Cuánto debe crecer el dengue en una semana para esperar algún enfermo en el personal del departamento. */
export const CRECIMIENTO = 0.2;

const CIERTO = (cuadra) => (cuadra ? 'cuadra' : 'no_cuadra');

/** Si un registro existe y su antigüedad no pasa del máximo. Sin antigüedad (casos R6) cuenta como vigente. */
const fresco = (r, horas) => Boolean(r) && (r.horas === undefined || r.horas <= horas);

/** Rojo afuera y abierta: solo cuadra si alguien confirmó hace poco que se puede llegar. */
function r1({ ext, entorno }, { max }) {
  if (ext === null) return 'falta_dato';
  return CIERTO(ext < 3 || (fresco(entorno, max.entorno) && entorno.acceso === 'libre'));
}

/** Cerrada por algo que el clima explica: afuera debe haber al menos un aviso; si no, puede ser un punto ciego. */
function r2({ ext, continuidad }) {
  if (!continuidad.causas.some((c) => CAUSAS_CLIMA.includes(c))) return 'cuadra';
  return ext === null ? 'falta_dato' : CIERTO(ext >= 1);
}

/** Abierta, pero nadie puede llegar. */
function r3({ continuidad, entorno }, { max }) {
  if (!fresco(entorno, max.entorno) || entorno.acceso === 'sin_dato') return 'falta_dato';
  return CIERTO(!(continuidad.estado === 'abierta' && entorno.acceso === 'isla'));
}

/** Cerrada: sus clientes van al respaldo, que tiene que estar atendiendo. */
function r4({ respaldo }, { max }) {
  if (!fresco(respaldo, max.continuidad)) return 'falta_dato';
  return CIERTO(['abierta', 'restringida'].includes(respaldo.estado));
}

/** Si un conteo vacío lo está por ser de 1 a 4 personas. ``suprimidos`` dice qué campos; un registro viejo trae una sola
 * marca para todos. Un campo vacío que no figura ahí es «sin dato», no «menos de 5». */
export const esSuprimido = (r, campo) => (r.suprimidos ? r.suprimidos.includes(campo) : Boolean(r.suprimido));

/** El dengue sube en el departamento y el personal reporta cero enfermos. Un conteo suprimido (1 a 4) no es cero. */
function r5({ dengueCambio, salud }, { max, crecimiento }) {
  if (dengueCambio === null || !fresco(salud, max.salud_personal)) return 'falta_dato';
  if (salud.enfermos === null && !esSuprimido(salud, 'enfermos')) return 'falta_dato';
  return CIERTO(!(dengueCambio >= crecimiento && salud.enfermos === 0));
}

/** La inspección dice crítica y mantenimiento dice que no hay daño. */
function r6({ inspeccion, infraestructura }) {
  if ([undefined, null, 'no_evaluado'].includes(infraestructura) || !inspeccion) return 'falta_dato';
  return CIERTO(!(inspeccion === 'critica' && infraestructura === 'sin_dano'));
}

/** ¿El último dato interno sigue vigente? Uno vencido no contradice a nadie: falta. */
const r7 = ({ continuidad }, { max }) => (fresco(continuidad, max.continuidad) ? 'cuadra' : 'falta_dato');

/** El aviso oficial es bajo y las estaciones ya midieron más que su umbral. */
function r8({ aviso, sobreUmbral }) {
  if (aviso === null || sobreUmbral === null) return 'falta_dato';
  return CIERTO(!(sobreUmbral > 0 && aviso <= 1));
}

export const REGLAS = { R1: r1, R2: r2, R3: r3, R4: r4, R5: r5, R6: r6, R7: r7, R8: r8 };

/** El resultado de una regla sobre un caso. ``config``: ``configuracion`` del documento interno. */
export function evaluar(regla, caso, config = {}) {
  const ajustes = { max: { ...MAX_HORAS, ...config.maxHoras }, crecimiento: config.reglas?.['C5.crecimiento'] ?? CRECIMIENTO };
  return REGLAS[regla](caso, ajustes);
}
