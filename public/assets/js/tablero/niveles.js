// Qué significa cada color, para quien no es especialista: qué dice, si ya pasa o puede pasar, y qué tan probable es.
//
// El SENAMHI no publica una probabilidad en sus avisos. Su color mide qué tan fuerte puede ser el fenómeno, no qué tan
// seguro es, y aquí se dice así: poner un porcentaje sería inventarlo. Definiciones leídas el 28 de diciembre de 2026:
//   avisos: https://www.gob.pe/9323-consultar-los-avisos-meteorologicos-mas-recientes-en-peru
//   quebradas: https://www.senamhi.gob.pe/main.php?dp=amazonas&p=silvia
// Las tres preguntas son las del protocolo de alertas CAP 1.2 (severidad, urgencia, certeza), que usa la OMM.
import { PALABRA } from './cifras.js';

const SIN_PROBABILIDAD = 'No se publica. El color dice qué tan fuerte puede ser, no qué tan seguro es.';
const MEDIDO = 'Es un hecho informado, no un pronóstico.';
const ACUERDO = 'El color es un acuerdo del equipo del Tablero, no un nivel oficial.';

/** Por capa: ``que`` dice cada rango (1 amarillo, 2 naranja, 3 rojo); ``pasa``, si ya ocurre; ``probable``, qué tan seguro es. */
export const SENTIDO = {
  lluvia: {
    titulo: 'Aviso de lluvia', quien: 'SENAMHI', certeza: 'aviso',
    que: ['', 'Pueden ocurrir lluvias peligrosas, aunque normales para la región.', 'Se esperan lluvias peligrosas.', 'Se esperan lluvias de gran magnitud: es el nivel más alto.'],
    pasa: 'Todavía no se sabe. Es un pronóstico oficial que rige hoy; no confirma que ya llueva así.', probable: SIN_PROBABILIDAD,
  },
  rios: {
    titulo: 'Nivel de los ríos', quien: 'SENAMHI', certeza: 'ocurre',
    que: ['', 'El río creció y pasó su primer umbral: hay que vigilarlo.', 'El río pasó su segundo umbral: puede afectar zonas vulnerables.', 'El río pasó su umbral más alto: el riesgo de desborde es alto.'],
    pasa: 'Sí: lo midió una estación. No confirma que el río se haya desbordado.', probable: MEDIDO,
  },
  quebradas: {
    titulo: 'Aviso de posible huaico', quien: 'SENAMHI', certeza: 'aviso',
    que: ['', 'Es probable que se activen quebradas. Es el nivel 2 de 4.', 'Es probable que se activen quebradas. Es el nivel 3 de 4.', 'Es probable que se activen quebradas, con magnitud extrema: es el nivel 4, el más alto.'],
    pasa: 'No se sabe. Ningún nivel, ni el rojo, confirma que ya haya un huaico.', probable: 'El SENAMHI dice «probable», sin un porcentaje.',
  },
  victimas: { titulo: 'Fallecidos', quien: 'COEN, INDECI', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: están en los reportes de emergencia del COEN. Es un mínimo: puede haber más sin reportar todavía.', probable: MEDIDO },
  lagunas: {
    titulo: 'Lagunas glaciares', quien: 'INAIGEM', certeza: 'ocurre',
    que: ['El INAIGEM la tiene en verde. Si la laguna no publica su nivel, ese verde no tiene una medición a la vista; la fila dice cuántas son.', 'El nivel del agua subió más de lo normal. No es un desborde.', 'El nivel del agua es crítico: podría desbordarse.', 'El desborde es inminente y podría causar un aluvión.'],
    pasa: 'El nivel del agua, sí: lo mide una estación. No confirma un desborde.', probable: 'No se publica. Rige la alerta oficial del INAIGEM y del INDECI: el Tablero se actualiza cada hora y no sirve de alerta temprana.',
  },
  agua: {
    titulo: 'Cortes de agua', quien: 'SUNASS', certeza: 'ocurre',
    que: ['', 'Hay un corte de 4 a 8 horas, según cuánta gente viva ahí.', 'Hay un corte de 6 a 8 horas en un distrito muy poblado.', 'Hay un corte de más de 8 horas seguidas, o uno imprevisto sin hora de retorno conocida.'],
    pasa: 'Sí: la empresa de agua lo registró. La hora de retorno es la que ella anuncia.', probable: `${MEDIDO} ${ACUERDO}`,
  },
  luz: {
    titulo: 'Cortes de luz', quien: 'OSINERGMIN', certeza: 'ocurre',
    que: ['No hay registrado un corte imprevisto de las últimas 24 horas, ni uno con el retorno anunciado y pendiente, que siga sin luz. Puede haber cortes programados, con el retorno ya anotado, o más antiguos y sin hora de retorno.', '', 'Hay un corte imprevisto aún sin retorno.', 'Hay un corte imprevisto aún sin retorno que afecta a 50 000 usuarios o más, o que pasa de 8 horas y cuyo retorno anunciado no llega.'],
    pasa: 'Sí: lo registró la empresa eléctrica. Pudo volver la luz sin que lo anotara, y los cortes de las últimas horas pueden faltar.', probable: `${MEDIDO} ${ACUERDO}`,
  },
  transporte: {
    titulo: 'Vías nacionales', quien: 'MTC', certeza: 'ocurre',
    que: ['', 'Se pasa con demora.', 'Se pasa por un carril, por horas o por un puente dañado.', 'Vía cerrada: no se pasa.'],
    pasa: 'Sí, según el último reporte. Puede haberse abierto después.', probable: `${MEDIDO} ${ACUERDO}`,
  },
  combustible: {
    titulo: 'Energía', quien: 'MINEM', certeza: 'ocurre',
    que: ['', '', '', 'Hay una emergencia de suministro declarada: puede faltar, y se prioriza a los hogares.'],
    pasa: 'Sí: la declaratoria está vigente. No quiere decir que ya no haya.', probable: `${MEDIDO} ${ACUERDO}`,
  },
  dengue: { titulo: 'Dengue', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son casos ya notificados. La semana más reciente todavía puede subir: siguen llegando casos unas tres semanas.', probable: `${MEDIDO} El CDC no le pone un nivel de alerta.` },
  leptospirosis: { titulo: 'Leptospirosis', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son casos ya notificados, confirmados y probables. Suele subir después de inundaciones, y la semana más reciente todavía puede subir.', probable: `${MEDIDO} El CDC no le pone un nivel de alerta.` },
  muertes: { titulo: 'Fallecidos por dengue', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son muertes notificadas en el año, con las que todavía se investigan.', probable: MEDIDO },
  camas: { titulo: 'Camas ocupadas', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: lo informan los hospitales del MINSA y de los gobiernos regionales. EsSalud y las clínicas no están.', probable: `${MEDIDO} ${ACUERDO} Desde 85 % ocupado, estudios de otros países ven más riesgo de no encontrar cama.` },
  uviclin: { titulo: 'Camas solo para dengue', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí. Son las unidades abiertas solo para dengue; un hospital también atiende dengue en otros servicios.', probable: `${MEDIDO} ${ACUERDO}` },
  uci: { titulo: 'Cuidados intensivos', quien: 'MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son las camas UCI que informan los hospitales del MINSA y de los gobiernos regionales, para cualquier enfermedad.', probable: `${MEDIDO} ${ACUERDO}` },
  'dengue-pico': { titulo: 'Dengue frente a su peor semana', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí. Se compara con la semana que más casos tuvo cada departamento entre 2023 y 2025. Con 100 % la iguala, y con más la supera. La semana más reciente todavía puede subir.', probable: `${MEDIDO} ${ACUERDO}` },
  'lluvia-gente': { titulo: 'Gente en aviso de lluvia', quien: 'SENAMHI e INEI', certeza: 'aviso', que: ['', '', '', ''], pasa: 'No se sabe: es cuánta gente vive donde hay aviso naranja o rojo, no cuánta está afectada.', probable: SIN_PROBABILIDAD },
  'quebradas-gente': { titulo: 'Gente en aviso de huaico', quien: 'SENAMHI e INEI', certeza: 'aviso', que: ['', '', '', ''], pasa: 'No se sabe: cuenta a todo el distrito, y no solo a quien vive junto a una quebrada.', probable: SIN_PROBABILIDAD },
  'agua-gente': { titulo: 'Conexiones sin agua', quien: 'SUNASS', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son las conexiones que declara cada empresa de agua. Algunos cortes no lo dicen, y el total es «al menos».', probable: MEDIDO },
  diarreas: { titulo: 'Diarreas', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones de una semana ya cerrada. Una persona puede tener más de un episodio.', probable: `${MEDIDO} El CDC no le pone un nivel de alerta.` },
  'lluvia-medida': { titulo: 'Lluvia ya medida', quien: 'SENAMHI', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: en esas estaciones ya llovió tanto como su umbral de la hora o del día. Donde no hay estación, no se sabe.', probable: `${MEDIDO} El umbral es del SENAMHI; el color solo cuenta estaciones.` },
  neumonias: { titulo: 'Neumonía, toda la población', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones de una semana ya cerrada, de todas las edades. No incluye gripes ni otras infecciones respiratorias.', probable: `${MEDIDO} El CDC solo la publica para todo el país.` },
  respiratorias: { titulo: 'Infecciones respiratorias, menores de 5', quien: 'CDC Perú', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: son atenciones ya registradas, solo de menores de 5 años. Un niño puede tener más de un episodio.', probable: `${MEDIDO} El CDC no le pone un nivel de alerta.` },
  medicinas: { titulo: 'Falta de medicinas', quien: 'Contraloría', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Sí: la Contraloría lo encontró en una visita de los últimos 30 días.', probable: `${MEDIDO} Visita pocos establecimientos: donde no hay nota, no se sabe.` },
  existencias: { titulo: 'Existencias de medicinas', quien: 'DIGEMID, MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Pasaba al cierre de ese mes. Cuenta los establecimientos con 80 % o menos de sus medicamentos esenciales. EsSalud y las clínicas no están.', probable: `${MEDIDO} ${ACUERDO}` },
  'existencias-provincia': { titulo: 'Existencias por provincia', quien: 'DIGEMID, MINSA', certeza: 'ocurre', que: ['', '', '', ''], pasa: 'Pasaba al cierre de ese mes. Cuenta los establecimientos con 60 % o menos de sus productos, con insumos. Algunos se ubicaron por su red, y los que no tienen provincia solo suman en su departamento.', probable: `${MEDIDO} ${ACUERDO}` },
};

/** Las dos capas que juntan otras. */
const JUNTAS = {
  coinciden: { titulo: 'Dónde coinciden más temas', lineas: [
    ['Qué dice', 'Cuánto pesan juntos los cinco temas en cada lugar. Cada tema suma de 0 a 3 según su intensidad, y el máximo es 15. Al lado va cuántos están en alerta.'],
    ['Cuánto suma un tema', '1 en amarillo, 2 en naranja y 3 en rojo, con su peor nivel en el lugar. Dengue: 1 desde 10 casos por 100 000 habitantes en la semana, 2 desde 50 y 3 desde 100. Leptospirosis: 1 desde 5 y 2 desde 10. Camas: 1 desde 70 % ocupadas, 2 desde 85 % y 3 desde 95 %. Una vía con paso restringido hace más de una semana suma 1.'],
    ['Cuándo cuenta un tema', 'Cuando suma 2 o 3. Las diarreas no cuentan: hay todo el año y nadie fija desde cuántas es una alerta. Tampoco cuidados intensivos ni las notas de medicinas: se ven en su capa.'],
    ['Por provincia', 'Se cuentan lluvia, huaico, agua y vías. Dengue, ríos, combustible y camas solo se saben por departamento.'],
    ['En qué orden', 'Primero, la intensidad más alta; si empatan, donde hay más temas en alerta y más en rojo; luego, donde más provincias tienen alguno; y al final, donde vive más gente.'],
    ['Qué no dice', 'No mide el daño. Sumar temas distintos es una simplificación para ordenar lugares: 12 no es el doble de grave que 6. Los datos son de fechas distintas: el dengue es de la última semana que terminó y los avisos, de hoy. En un departamento, los temas pueden estar en provincias distintas: acérquese para ver cuáles coinciden.'],
    ['De quién es', `${ACUERDO} Junta avisos, que pueden pasar, con hechos, que ya pasan.`]] },
  grave: { titulo: 'Lo más grave', lineas: [
    ['Qué dice', 'El nivel más alto que el SENAMHI puso hoy en cada lugar, entre lluvia, posible huaico y ríos.'],
    ['¿Ya pasa?', 'Los ríos, sí: los mide una estación. La lluvia y los huaicos son avisos de lo que puede pasar.'],
    ['¿Qué tan probable?', SIN_PROBABILIDAD]] },
};
const SIN_AVISO = 'La fuente respondió y no incluye este lugar. No garantiza que no pase nada.';
const SIN_DATO = 'No se sabe. La fuente no respondió, está atrasada o no cubre este lugar. No es lo mismo que estar en calma.';

/** La explicación de un nivel, en cuatro renglones: [[pregunta, respuesta]]. ``rango`` nulo: sin dato. */
export function explica(capa, rango) {
  const s = SENTIDO[capa];
  if (!s) return { titulo: 'Sin explicación', lineas: [['Qué dice', `Esta página todavía no conoce «${capa}».`]] };
  if (rango === null) return { titulo: `${s.titulo}: sin dato`, lineas: [['Qué dice', SIN_DATO], ['Quién lo dice', s.quien]] };
  if (rango === 0) return { titulo: `${s.titulo}: sin aviso`, lineas: [['Qué dice', s.que[0] || SIN_AVISO], ['Quién lo dice', s.quien]] };
  return { titulo: `${s.titulo}: ${PALABRA[rango].toLowerCase()}`, lineas: [['Qué dice', s.que[rango]], ['¿Ya pasa?', s.pasa], ['¿Qué tan probable?', s.probable], ['Quién lo dice', s.quien]] };
}

/** Lo mismo para una cifra sin nivel. */
export function explicaCifra(capa) {
  const s = SENTIDO[capa];
  if (JUNTAS[capa]) return JUNTAS[capa];
  return s ? { titulo: s.titulo, lineas: [['¿Ya pasa?', s.pasa], ['¿Qué tan probable?', s.probable], ['Quién lo dice', s.quien]] } : explica(capa, null);
}

/** Los niveles que una capa usa de verdad: una emergencia de suministro solo existe en rojo. */
export const nivelesDe = (capa) => [3, 2, 1].filter((r) => SENTIDO[capa === 'grave' ? 'quebradas' : capa]?.que[r]);
