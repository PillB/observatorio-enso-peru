// Qué significa cada color, para quien no es especialista: qué dice, si ya pasa o puede pasar, y qué tan probable es.
//
// El SENAMHI no publica una probabilidad en sus avisos. Su color mide qué tan fuerte puede ser el fenómeno, no qué tan
// seguro es, y aquí se dice así: poner un porcentaje sería inventarlo. Definiciones leídas el 28 de diciembre de 2026:
//   avisos: https://www.gob.pe/9323-consultar-los-avisos-meteorologicos-mas-recientes-en-peru
//   quebradas: https://www.senamhi.gob.pe/main.php?dp=amazonas&p=silvia
// Las tres preguntas son las del protocolo de alertas CAP 1.2 (severidad, urgencia, certeza), que usa la OMM.
import { PALABRA } from './cifras.js';

const SIN_PROBABILIDAD = 'No se publica. El color dice qué tan fuerte puede ser, no qué tan seguro es.';
const ACUERDO = 'Lo pone el equipo del Tablero, no es un nivel oficial.';

/** Por capa: ``que`` dice cada rango (1 amarillo, 2 naranja, 3 rojo); ``pasa``, si ya ocurre; ``probable``, qué tan
 * seguro es, solo si es un pronóstico: de un hecho no se pregunta; ``color``, quién pone el color cuando no es la institución. */
export const SENTIDO = {
  lluvia: {
    titulo: 'Aviso de lluvia', quien: 'SENAMHI', certeza: 'aviso',
    que: ['', 'Pueden ocurrir lluvias peligrosas, aunque normales para la región.', 'Se esperan lluvias peligrosas.', 'Se esperan lluvias de gran magnitud: es el nivel más alto.'],
    pasa: 'Todavía no se sabe. Es un pronóstico oficial que rige hoy; no confirma que ya llueva así.', probable: SIN_PROBABILIDAD,
  },
  rios: {
    titulo: 'Nivel de los ríos', quien: 'SENAMHI', certeza: 'ocurre',
    que: ['', 'El río creció y pasó su primer umbral: hay que vigilarlo.', 'El río pasó su segundo umbral: puede afectar zonas vulnerables.', 'El río pasó su umbral más alto: el riesgo de desborde es alto.'],
    pasa: 'Sí: lo midió una estación. No confirma que el río se haya desbordado.',
  },
  quebradas: {
    titulo: 'Aviso de posible huaico', quien: 'SENAMHI', certeza: 'aviso',
    que: ['', 'Es probable que se activen quebradas. Es el nivel 2 de 4.', 'Es probable que se activen quebradas. Es el nivel 3 de 4.', 'Es probable que se activen quebradas, con magnitud extrema: es el nivel 4, el más alto.'],
    pasa: 'No se sabe. Ningún nivel, ni el rojo, confirma que ya haya un huaico.', probable: 'El SENAMHI dice «probable», sin un porcentaje.',
  },
  danos: { titulo: 'Daños por huaicos', quien: 'COEN, INDECI', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: están en los reportes de emergencia del COEN. Es un mínimo: puede haber más sin reportar todavía.' },
  victimas: { titulo: 'Fallecidos', quien: 'COEN, INDECI', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: están en los reportes de emergencia del COEN. Es un mínimo: puede haber más sin reportar todavía.' },
  lagunas: {
    titulo: 'Lagunas glaciares', quien: 'INAIGEM', certeza: 'ocurre',
    que: ['El INAIGEM la tiene en verde. Si la laguna no publica su nivel, ese verde no tiene una medición a la vista; la fila dice cuántas son.', 'El nivel del agua subió más de lo normal. No es un desborde.', 'El nivel del agua es crítico: podría desbordarse.', 'El desborde es inminente y podría causar un aluvión.'],
    pasa: 'El nivel del agua, sí: lo mide una estación. No confirma un desborde.', probable: 'No se publica. Rige la alerta oficial del INAIGEM y del INDECI: el Tablero se actualiza cada hora y no sirve de alerta temprana.',
  },
  agua: {
    titulo: 'Cortes de agua', quien: 'SUNASS', certeza: 'ocurre',
    que: ['', 'Hay un corte de 4 a 8 horas, según cuánta gente viva ahí.', 'Hay un corte de 6 a 8 horas en un distrito muy poblado.', 'Hay un corte de más de 8 horas seguidas, o uno imprevisto sin hora de retorno conocida.'],
    pasa: 'Sí: la empresa de agua lo registró. La hora de retorno es la que ella anuncia.', color: ACUERDO,
  },
  luz: {
    titulo: 'Cortes de luz', quien: 'OSINERGMIN', certeza: 'ocurre',
    que: ['No hay registrado un corte imprevisto de las últimas 24 horas, ni uno con el retorno anunciado y pendiente, que siga sin luz. Puede haber cortes programados, con el retorno ya anotado, o más antiguos y sin hora de retorno.', '', 'Hay un corte imprevisto aún sin retorno.', 'Hay un corte imprevisto aún sin retorno que afecta a 50 000 usuarios o más, o que pasa de 8 horas y cuyo retorno anunciado no llega.'],
    pasa: 'Sí: lo registró la empresa eléctrica. Pudo volver la luz sin que lo anotara, y los cortes de las últimas horas pueden faltar.', color: ACUERDO,
  },
  transporte: {
    titulo: 'Vías nacionales', quien: 'MTC', certeza: 'ocurre',
    que: ['', 'Se pasa con demora.', 'Se pasa por un carril, por horas o por un puente dañado.', 'Vía cerrada: no se pasa.'],
    pasa: 'Sí, según el último reporte. Puede haberse abierto después.', color: ACUERDO,
  },
  combustible: {
    titulo: 'Energía', quien: 'MINEM', certeza: 'ocurre',
    que: ['', '', '', 'Hay una emergencia de suministro declarada: puede faltar, y se prioriza a los hogares.'],
    pasa: 'Sí: la declaratoria está vigente. No quiere decir que ya no haya.', color: ACUERDO,
  },
  dengue: { titulo: 'Dengue', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son casos ya notificados. La semana más reciente todavía puede subir: siguen llegando casos unas tres semanas.', color: 'El CDC no le pone un nivel de alerta.' },
  leptospirosis: { titulo: 'Leptospirosis', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son casos ya notificados, confirmados y probables. Suele subir después de inundaciones, y la semana más reciente todavía puede subir.', color: 'El CDC no le pone un nivel de alerta.' },
  muertes: { titulo: 'Fallecidos por dengue', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son muertes notificadas en el año, con las que todavía se investigan.' },
  camas: { titulo: 'Camas ocupadas', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: lo informan los hospitales del MINSA y de los gobiernos regionales. EsSalud y las clínicas no están. Desde 85 % ocupado, estudios de otros países ven más riesgo de no encontrar cama.', color: ACUERDO },
  uviclin: { titulo: 'Camas solo para dengue', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí. Son las unidades abiertas solo para dengue; un hospital también atiende dengue en otros servicios.', color: ACUERDO },
  uci: { titulo: 'Cuidados intensivos', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son las camas UCI que informan los hospitales del MINSA y de los gobiernos regionales, para cualquier enfermedad.', color: ACUERDO },
  'dengue-pico': { titulo: 'Dengue frente a su peor semana', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí. Se compara con la semana que más casos tuvo cada departamento entre 2023 y 2025. Con 100 % la iguala, y con más la supera. La semana más reciente todavía puede subir.', color: ACUERDO },
  'lluvia-gente': { titulo: 'Gente en aviso de lluvia', quien: 'SENAMHI e INEI', certeza: 'aviso', que: ['', '', '', ''], pasa: 'No se sabe: es cuánta gente vive donde hay aviso naranja o rojo, no cuánta está afectada.', probable: SIN_PROBABILIDAD },
  'quebradas-gente': { titulo: 'Gente en aviso de huaico', quien: 'SENAMHI e INEI', certeza: 'aviso', que: ['', '', '', ''], pasa: 'No se sabe: cuenta a todo el distrito, y no solo a quien vive junto a una quebrada.', probable: SIN_PROBABILIDAD },
  'agua-gente': { titulo: 'Conexiones sin agua', quien: 'SUNASS', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son las conexiones que declara cada empresa de agua. Algunos cortes no lo dicen, y el total es «al menos».' },
  diarreas: { titulo: 'Diarreas', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones de una semana ya cerrada. Una persona puede tener más de un episodio.', color: 'El CDC no le pone un nivel de alerta.' },
  'lluvia-medida': { titulo: 'Lluvia ya medida', quien: 'SENAMHI', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: en esas estaciones ya llovió tanto como su umbral de la hora o del día. Donde no hay estación, no se sabe.', color: 'El umbral es del SENAMHI; el color solo cuenta estaciones.' },
  neumonias: { titulo: 'Neumonía, toda la población', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones de una semana ya cerrada, de todas las edades. No incluye gripes ni otras infecciones respiratorias. El CDC solo la publica para todo el país.' },
  respiratorias: { titulo: 'Infecciones respiratorias, menores de 5', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones ya registradas, solo de menores de 5 años. Un niño puede tener más de un episodio.', color: 'El CDC no le pone un nivel de alerta.' },
  medicinas: { titulo: 'Falta de medicinas', quien: 'Contraloría', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: la Contraloría lo encontró en una visita de los últimos 30 días. Visita pocos establecimientos: donde no hay nota, no se sabe.' },
};

/** Las dos capas que juntan otras. */
const JUNTAS = {
  coinciden: { titulo: 'Dónde coinciden más temas', lineas: [
    ['Qué dice', 'Cuánto pesan juntos los cinco temas en cada lugar, de 0 a 15. Más alto y más oscuro, más temas en alerta o más graves.'],
    ['Cómo se suma', 'Cada tema suma lo de su peor indicador en el lugar: 1 en amarillo, 2 en naranja o ámbar y 3 en rojo. Está en alerta desde 2. Si falta un dato, no suma y se dice «sin dato».'],
    ['Qué no suma', 'Cuidados intensivos, las notas de medicinas y la neumonía. Una vía con paso restringido hace más de una semana suma 1.'],
    ['Por provincia', 'Solo lluvia, huaico, agua y vías: lo demás se sabe por departamento.'],
    ['Si empatan', 'Va primero donde hay más temas en alerta y más en rojo; después, donde más provincias tienen alguno y donde vive más gente.'],
    ['Ojo', 'Sirve para ordenar, no mide el daño: 12 no es el doble de grave que 6. Junta avisos, que pueden pasar, con hechos, que ya pasan, y son de fechas distintas.'],
    ['De quién es', 'La suma la hace el equipo del Tablero, no es un nivel oficial. Los colores de enfermedades, vías, agua y camas también son del equipo.']] },
  grave: { titulo: 'Lo más grave', lineas: [
    ['Qué dice', 'El nivel más alto que el SENAMHI puso hoy en cada lugar, entre lluvia, posible huaico y ríos.'],
    ['¿Ya pasa?', 'Los ríos, sí: los mide una estación. La lluvia y los huaicos son avisos de lo que puede pasar.'],
    ['¿Qué tan probable?', SIN_PROBABILIDAD]] },
};
const JUNTAN = 'Junta varias fuentes: debajo del mapa dice cuáles faltan.';
const SIN_AVISO = 'La fuente respondió y no incluye este lugar. No garantiza que no pase nada.';
const SIN_DATO = 'No se sabe. La fuente no respondió, está atrasada o no cubre este lugar. No es lo mismo que estar en calma.';

const siempre = (s) => [['¿Ya pasa?', s.pasa], ['¿Qué tan probable?', s.probable], ['Color', s.color], ['Quién lo dice', s.quien]].filter(([, dice]) => dice);

/** La explicación de un nivel: [[pregunta, respuesta]]. ``rango`` nulo: sin dato. */
export function explica(capa, rango) {
  const s = SENTIDO[capa] || (rango === null && JUNTAS[capa] ? { ...JUNTAS[capa], quien: JUNTAN } : null);
  if (!s) return { titulo: 'Sin explicación', lineas: [['Qué dice', `Esta página todavía no conoce «${capa}».`]] };
  if (rango === null) return { titulo: `${s.titulo}: sin dato`, lineas: [['Qué dice', SIN_DATO], ['Quién lo dice', s.quien]] };
  if (rango === 0) return { titulo: `${s.titulo}: sin aviso`, lineas: [['Qué dice', s.que[0] || SIN_AVISO], ['Quién lo dice', s.quien]] };
  return { titulo: `${s.titulo}: ${PALABRA[rango].toLowerCase()}`, lineas: [['Qué dice', s.que[rango]], ...siempre(s)] };
}

/** Lo mismo para una cifra sin nivel: ahí no hay un color del equipo que explicar. */
export function explicaCifra(capa) {
  const s = SENTIDO[capa];
  if (JUNTAS[capa]) return JUNTAS[capa];
  return s ? { titulo: s.titulo, lineas: siempre({ ...s, color: s.color === ACUERDO ? '' : s.color }) } : explica(capa, null);
}

/** Los niveles que una capa usa de verdad: una emergencia de suministro solo existe en rojo. */
export const nivelesDe = (capa) => [3, 2, 1].filter((r) => SENTIDO[capa === 'grave' ? 'quebradas' : capa]?.que[r]);
