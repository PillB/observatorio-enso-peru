// Los números de los cinco temas en el periodo que se mira: cuánto suma o promedia cada uno, cuánto cambió y su color. Con «Hoy» no toca nada. Lo que hoy
// decía cada número queda en ``deHoy``: con eso se calcula otro periodo, y nada de lo anterior se pierde.
import { fmtNumber } from '../lib/format.js';
import { aHoyDe, deSalud, loQueVa } from './a-hoy.js';
import { n } from './capas.js';
import { colorDe } from './color-tema.js';
import { cortesDe } from './cortes-periodo.js';
import { capaDe, conHoy, dondeDe, FALLECIDOS_DE } from './donde.js';
import { conTotalFijo, deLugares, enColumnas } from './dos-columnas.js';
import { cifraDe, indicadorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { DE_BASE_PERIODO, enPeriodo, hechosEn, periodoDe, tramoEn } from './periodo.js';
import { conSemaforo, medidaDelNumero, semaforoDe } from './semaforo.js';
import { deLejos, enVictimas } from './temas.js';
import { diaLima, fechaCorta, rangoDeDias } from './tiempo.js';
import { serieParaPronostico } from './pronostico-indicador.js';
import { variacionPais } from './variacion.js';

const OJO_COEN = 'Cuenta cada emergencia con reporte del COEN una vez, el día en que ocurrió. Es un mínimo: no todas tienen reporte, y los de los últimos días pueden faltar.';
/** Los números que cuentan hechos: se suman los que empezaron, y no los que siguen abiertos cada día. ``alLado``: lo de hoy también va en la tarjeta. */
export const HECHOS = {
  lluvia: { medida: 'avisos-lluvia', cual: 'rojos', uno: { que: 'día con aviso de lluvia rojo del SENAMHI', corto: 'día con aviso rojo', lejos: 'día con aviso de lluvia rojo' }, que: 'días con aviso de lluvia rojo del SENAMHI', corto: 'días con aviso rojo', lejos: 'días con aviso de lluvia rojo', hoy: 'con aviso naranja o rojo hoy', alLado: true, ojo: 'Cuenta los días en que algún distrito tuvo un aviso rojo, no cuántos avisos ni cuántos lugares. El color es el del aviso de hoy.' },
  'avisos-lluvia': { medida: 'avisos-lluvia', cual: 'nuevos', uno: { que: 'aviso de lluvia que empezó', lejos: 'aviso de lluvia' }, que: 'avisos de lluvia que empezaron', lejos: 'avisos de lluvia', hoy: 'vigentes hoy', ojo: 'Una ampliación lleva otro número y cuenta como otro aviso. No cuentan los cancelados ni los que otro reemplazó por completo.' },
  agua: { medida: 'agua-cortes', cual: 'nuevos', uno: { que: 'corte de agua nuevo', lejos: 'corte de agua' }, que: 'cortes de agua nuevos', lejos: 'cortes de agua', hoy: 'en curso hoy', ojo: 'Cada código de la SUNASS cuenta una vez, el día en que empezó. Es un mínimo: algunas empresas dejan de registrar. El que parece anotado dos veces, con otro código, cuenta una: se deduce de sus registros y la SUNASS no lo ha confirmado. El color mira cuántos hay abiertos a la vez.' },
  luz: { medida: 'luz-cortes', cual: 'nuevos', uno: { que: 'registro de cortes de luz', lejos: 'registro de luz' }, que: 'registros de cortes de luz', lejos: 'registros de luz', hoy: 'en 24 h', ojo: 'Son registros, y no apagones distintos: una misma falla puede dejar uno por cada empresa y zona. Cada registro cuenta una vez, el día en que empezó. Las empresas registran tarde.' },
  transporte: { medida: 'vias', cual: 'nuevos', uno: { que: 'tramo de vía que se cerró', lejos: 'cierre de vías' }, que: 'tramos de vía que se cerraron', lejos: 'cierres de vías', dos: 'cierres de vías', hoy: 'cerrados hoy', alLado: true, ojo: 'Cada tramo cuenta una vez, el primer día en que un reporte lo da por cerrado. El 20 de diciembre entran también los que ya lo estaban.' },
  'huaicos-vias': { medida: 'vias', cual: 'huaicos', uno: { que: 'tramo dañado por huaico, al menos', corto: 'tramo dañado por huaico', nota: 'al menos', lejos: 'vía dañada, al menos' }, que: 'tramos dañados por huaico, al menos', corto: 'tramos dañados por huaico', nota: 'al menos', lejos: 'vías dañadas, al menos', sala: 'vías, al menos', minimo: true, hoy: 'esta semana o aún cerrados', ojo: 'Es un mínimo: lo que se reparó antes del 20 de diciembre no está. Un tramo cerrado por un huaico está también en «tramos de vía que se cerraron»: no se suman.' },
  'emergencias-lluvias': { medida: 'emergencias-lluvias', cual: 'nuevos', uno: { que: 'emergencia por lluvias o inundaciones, al menos', corto: 'emergencia por lluvias o inundación', nota: 'al menos', lejos: 'evento, al menos' }, que: 'emergencias por lluvias o inundaciones, al menos', corto: 'emergencias por lluvias o inundación', nota: 'al menos', lejos: 'eventos, al menos', dos: 'emergencias por lluvias', hoy: 'desde noviembre', ojo: OJO_COEN },
  'emergencias-huaicos': { medida: 'emergencias-huaicos', cual: 'nuevos', uno: { que: 'huaico o deslizamiento, al menos', corto: 'huaico o deslizamiento', nota: 'al menos', lejos: 'evento, al menos' }, que: 'huaicos y deslizamientos, al menos', corto: 'huaicos y deslizamientos', nota: 'al menos', lejos: 'eventos, al menos', hoy: 'desde noviembre', ojo: OJO_COEN },
};
/** Un número que hoy es una comparación, y en un periodo se mira con la cantidad. */
const OTRA_MEDIDA = { alimentos: 'mercado-total' };
/** Cómo se llama en un periodo lo que se promedia o lo que ya no es de una semana. */
const NOMBRE = {
  camas: { que: 'camas libres, en promedio', corto: 'camas libres', nota: 'prom.' }, uviclin: { que: 'camas libres para dengue, en promedio', corto: 'camas libres para dengue', nota: 'prom.' }, 'camas-dengue': { que: 'camas con dengue, en promedio', corto: 'camas con dengue', nota: 'prom.' },
  alimentos: { que: 'de alimentos al día en el mercado mayorista de Lima, en promedio', corto: 'al día, en promedio', lejos: 'de alimentos al día', unidad: ' t' },
  medicinas: { que: 'lugares con falta de medicinas', nota: 'Contraloría' },
  papa: { que: 'el kilo de papa al por mayor en Lima, en promedio', corto: 'el kilo, en promedio' },
};
const nombreDe = (x) => NOMBRE[x.id] || { que: x.que.replace(/ en una semana$| en el año$| en 30 días$/, '') };

const conMinimo = (nombre, { minimo }) => (minimo && !/como mínimo$/.test(nombre.que) ? { ...nombre, que: `${nombre.que}, al menos` } : nombre);

const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const FALTA_PREVIO = { temporada: 'sin 2025 para comparar', mes: 'sin 4 semanas antes para comparar', semana: 'sin semana anterior para comparar' };
const puntos = (dicho) => (dicho === '1' ? ' punto' : ' puntos');
/** La cantidad que cambió, sin su signo. Un porcentaje cambia en puntos. */
const cantidad = (m, v) => (m.tipo === 'porcentaje' ? `${fmtNumber(Math.abs(v), 1)}${puntos(fmtNumber(Math.abs(v), 1))}` : m.tipo === 'precio' ? cifraDe(m, Math.abs(v)) : fmtNumber(Math.abs(v), 0));
/** «, sin la falla del 26 dic»: el cambio no cuenta lo que un solo hecho anotó muchas veces. */
const sinEsaFalla = ({ quitados = [] }) => (quitados.length ? `, sin la falla del ${quitados.map((j) => fechaCorta(j.dia)).join(' ni la del ')}` : '');
/** Un mínimo puede haber crecido porque se leyó más, y la cifra que ya viene calculada no trae otra con que compararla. */
const noSeCompara = ({ calculado }, minimo) => Boolean(minimo || calculado);
/** «vs. sem. antes» o «vs. 2025». */
const contraQue = (tramo, p) => p.breve || `vs. ${tramo.desde.slice(0, 4) - 1}`;
const conSuContra = (pct, tramo, p) => pct && `${pct} ${contraQue(tramo, p)}`;
/** {delta, pct, unidad, texto}: «+3.420 (+39 %) vs. sem. anterior». Un mínimo no se compara: puede haber crecido porque se leyó más. */
export function cambioDe(m, tramo, p, minimo) {
  const t = tramo[p.contra];
  if (noSeCompara(tramo, minimo)) return { texto: '' };
  if (t.antes === undefined) return { texto: FALTA_PREVIO[p.id] };
  const delta = t.ahora - t.antes, pct = Number.isFinite(t.valor) && m.tipo !== 'porcentaje' ? ` (${signo(Math.round(t.valor))}${fmtNumber(Math.abs(t.valor), 0)} %)` : '';
  const enPuntos = m.tipo === 'porcentaje';
  return { delta, pct: enPuntos ? delta : t.valor ?? null, unidad: enPuntos ? ' puntos' : ' %', texto: `${signo(delta)}${cantidad(m, delta)}${pct} ${contraQue(tramo, p)}${tramo.sube ? `, al ${fechaCorta(tramo.completo)}` : ''}${sinEsaFalla(tramo)}` };
}
/** Subir es peor, salvo en las camas libres. */
const subirEsPeor = (x, m) => !(m.mejora || ['camas', 'uviclin', 'alimentos'].includes(x.id));

/** Las muertes de una enfermedad en el periodo, si su sala las da por semana; si no, las del año, que ya dicen «en 2026». */
function fallecidosEn(x, filas, p) {
  const m = medidaDe(FALLECIDOS_DE[x.id]), i = m && indicadorDe(m, 'PE', filas), t = i && enPeriodo(m).serie ? tramoEn(m, i, filas, p.id) : { falta: true };
  if (!x.fallecidos || t.falta) return x.fallecidos;
  return { ...x.fallecidos, grande: fmtNumber(t.valor), anio: p.muertes, resto: juntos(t.nota, 'incluye los que se investigan') };
}
// --- Dónde, en el periodo ---------------------------------------------------------------------------------------------------

/** [código, su fila, su cuenta] de cada departamento, por la historia de su propia fila. */
const porFila = (cuenta) => (m, i, filas) => filas.flatMap((f) => f.lista).filter((d) => d.familia === m.familia && d.ambito.nivel === 'departamento').map((d) => [d.ambito.codigo, d, cuenta(m, d, filas)]);
/** Lo mismo de los hechos, que vienen repartidos en la fila del país (ext_acumulado.py). */
const porHechos = ({ cual }, p) => (m, i) => {
  const { deptos, atraso } = i.acumula[cual];
  return Object.entries(deptos?.son || {}).map(([codigo, valores]) => [codigo, i, hechosEn({ ...i, acumula: { [cual]: { desde: deptos.desde, dias: 1, valores, ...(atraso && { atraso }) } } }, cual, p.id)]);
};
const MENOS_DE_5 = 'No está el departamento que tuvo alguna semana con menos de 5 personas: ahí no se da el número.';
/** Lo que hay que saber de esa lista. El total del país puede empezar antes que el de sus departamentos, o llegar a una semana más. */
function notaDe({ m, tramo, h }, son) {
  const desde = son.map(([, , t]) => t.desde).sort()[0], hasta = son.map(([, , t]) => t.hasta).sort().at(-1), luego = h && desde > tramo.desde && `Por departamento solo se sabe desde el ${fechaCorta(desde)}: no suman el total del país.`;
  const antes = hasta < tramo.hasta && `Por departamento solo se sabe hasta el ${fechaCorta(hasta)}: el total del país llega al ${fechaCorta(tramo.hasta)}.`;
  return [`Suma lo del ${fechaCorta(desde)} al ${fechaCorta(hasta)}.`, luego, antes, h?.medida === 'luz-cortes' && 'Uno que toca dos departamentos va en los dos.', !h && m.serie === true && MENOS_DE_5].filter(Boolean).join(' ');
}
/** Cómo se reparte entre los departamentos lo que cuenta un número en el periodo, si se puede: los hechos, lo que se suma por semana y lo que ya viene calculado. */
function deptosDe({ h, m }, i, filas, p) {
  if (h) return porHechos(h, p)(m, i);
  return m.lugar && (m.serie === true || i.periodos) ? porFila((de, d, todas) => tramoEn(de, d, todas, p.id))(m, i, filas) : [];
}
function enDeptos(x, cuenta, filas, p) {
  const saben = deptosDe(cuenta, cuenta.i, filas, p).filter(([, , t]) => !t.falta), son = saben.filter(([, , t]) => t.valor > 0).sort((a, b) => b[2].valor - a[2].valor), { que } = cuenta.nombre;
  if (!saben.length) return null;
  const lugares = son.map(([codigo, i, t]) => ({ codigo, depto: codigo, valor: t.valor, dice: fmtNumber(t.valor), que: `${fmtNumber(t.valor)} ${p.id === 'semana' ? 'en la semana' : 'en el periodo'}, ${rangoDeDias(t)}${t.nota ? `, ${t.nota}` : ''}`, hora: i.datosHasta, quien: i.institucion, enlace: i.enlace }));
  return { capa: x.donde?.capa ?? capaDe(x), que, lugares, porValor: true, cuenta: false, reparte: true, vacio: 'Ninguno en el periodo.', nota: notaDe(cuenta, saben) };
}
/** Las notas de la Contraloría que son del periodo: la fuente las trae una por una, solo las de los últimos 30 días. */
function enNotas(x, { tramo }, filas) {
  const todas = dondeDe({ id: x.id }, filas), lugares = todas.lugares.filter((l) => l.hora && diaLima(Date.parse(l.hora)) >= tramo.desde), faltan = tramo.desde < todas.lugares.map((l) => diaLima(Date.parse(l.hora))).sort()[0];
  return { ...todas, capa: capaDe(x), lugares, vacio: 'Ninguna nota en el periodo. La Contraloría visita pocos lugares: no quiere decir que no falten medicinas.', reparte: true, nota: `Son ${n(lugares.length, 'nota', 'notas')} de los últimos 30 días${faltan ? ', y el número también cuenta las anteriores' : ''}. ${todas.nota}` };
}
const HAY_NOTAS = new Set(['medicinas']);
/** Lo que se sabe hoy, dicho así: con el nombre del periodo encima, 21 cortes en curso parecían los 2491 desde noviembre. */
function dondeHoy(x, filas) {
  const hoy = dondeDe(x, filas);
  return hoy.lugares.length ? { reparte: true, cuenta: false, ...hoy, capa: capaDe(x), que: conHoy(x.donde?.que || x.que), rotulo: 'Hoy', nota: `La lista es la de hoy: no se sabe cómo se reparte el periodo. ${hoy.nota}`.trim() } : x.donde;
}
/** Los departamentos con lo que suman en el periodo; si no se sabe, los de hoy, y lo dice. */
function dondeEn(x, cuenta, filas, p) {
  if (x.donde?.cuenta) return x.donde;
  if (HAY_NOTAS.has(x.id)) return enNotas(x, cuenta, filas);
  return enDeptos(x, cuenta, filas, p) || dondeHoy(x, filas);
}

const hechoDe = (x) => (x.elegido ? Object.values(HECHOS).find((h) => h.medida === x.id && h.cual === 'nuevos') : HECHOS[x.id]);
/** «1 día con aviso rojo» y «2 días con aviso rojo». */
export const comoSeLlama = ({ que, corto, lejos, nota, uno }, valor) => (valor === 1 ? { corto: undefined, ...uno } : { que, corto, lejos, nota });
function deHechos(h, m, i, p) {
  const tramo = hechosEn(i, h.cual, p.id);
  return { m: { ...m, tipo: 'conteo' }, tramo, h, nombre: comoSeLlama(h, tramo.valor) };
}
/** Desde noviembre, una enfermedad suma también la semana en curso, que su historia no trae. Su cambio sigue siendo entre semanas completas. Se busca por su
 * medida: por el nombre de la tarjeta, la misma diarrea elegida en Personalizar daba 201 285 al lado de 232 904. */
function hastaHoy(x, m, tramo, filas, p) {
  const hoy = p.id === 'temporada' && x.boletin && !tramo.falta ? aHoyDe(m.familia.replace(/-se$/, ''), deSalud(filas)) : null;
  return hoy && hoy.hasta > tramo.hasta ? { ...tramo, valor: hoy.valor, hasta: hoy.hasta, sube: true } : tramo;
}
/** {medida, su cuenta en el periodo, sus nombres}, o ``null`` si el número no se suma ni se promedia. */
function cuentaDe(x, filas, p) {
  const h = hechoDe(x), m = medidaDe(h?.medida || OTRA_MEDIDA[x.id] || medidaDelNumero(x)), i = m && indicadorDe(m, m.sitio || 'PE', filas);
  if (!i || x.formula) return null;
  const cuenta = h ? deHechos(h, m, i, p) : { m: enPeriodo(m), tramo: hastaHoy(x, m, tramoEn(m, i, filas, p.id), filas, p), nombre: conMinimo(nombreDe(x), tramoEn(m, i, filas, p.id)) };
  return cuenta.tramo.falta ? null : { ...cuenta, i };
}
/** Lo de hoy, al lado de un total de hechos o de un promedio. Una semana ya no es «hoy», y no se repite. */
function loDeHoy(x, { h, m, tramo }) {
  if (!x.hay || x.viejo || !(h || tramo.promedio)) return '';
  if (h) return `${x.grande} ${h.hoy}`;
  return m.tipo === 'precio' || x.id === 'alimentos' ? '' : `${x.elegido ? 'promedio; ' : ''}ahora ${x.grande}`;
}
/** Un total, o un promedio con la precisión de su medida: las camas no se dan con decimales. */
export const cifraEn = (m, { promedio, valor }) => (promedio ? cifraDe(m, m.tipo === 'conteo' ? Math.round(valor) : valor) : fmtNumber(valor));
const juntos = (...son) => son.filter(Boolean).join('; ');
/** Con dos días o más sin llegar, la tarjeta dice hasta cuándo cuenta: uno puede ser solo que todavía no se leyó la tabla de hoy. */
const hastaCuando = ({ atraso = 0, completo }) => atraso > 1 && `hasta ${fechaCorta(completo)}`;
const deUnaFalla = ({ juntos = [] }) => juntos.map((j) => `${fmtNumber(j.cuantos)} son de una sola falla, ${fechaCorta(j.dia)}`).join('; ');
/** Lo que dice la tarjeta debajo del número. El periodo ya lo dice el selector: aquí va solo lo que no calza con él. Lo demás, en su ventana. */
const enTarjeta = ({ tramo, h, nombre }, hoy) => juntos(nombre.nota, tramo.nota, tramo.parcial && `desde ${fechaCorta(tramo.desde)}`, hastaCuando(tramo), cuantosDeFalla(tramo), h?.alLado && hoy);
/** Todo lo que se sabe de la cuenta, para la ventana del número. */
const enteroDe = ({ tramo }, cambio) => juntos(tramo.nota, tramo.parcial && `hay datos desde el ${fechaCorta(tramo.desde)}`, tramo.atraso > 1 && `su tabla se quedó en el ${fechaCorta(tramo.completo)}: lo de después no se sabe`, deUnaFalla(tramo), tramo.sube && `las semanas después del ${fechaCorta(tramo.completo)} pueden subir`, cambio.texto);
/** «+39 %», «−2 puntos», o vacío si no hay con qué comparar. */
const enPorcentaje = ({ pct, unidad }) => {
  if (!Number.isFinite(pct)) return '';
  const dicho = fmtNumber(Math.abs(pct), 0);
  return `${signo(Math.round(pct))}${dicho}${unidad === ' puntos' ? puntos(dicho) : unidad}`;
};
/** Lo que cambia entre una enfermedad, que lleva debajo hasta qué día suma, y los demás. */
const susFechas = (x, cuenta, hoy) => (x.boletin ? { extra: '', acumulado: juntos(loQueVa(cuenta.tramo, cuenta.tramo.sube), cuenta.tramo.nota), deSemana: true } : { extra: enTarjeta(cuenta, hoy), acumulado: '', deSemana: false });
/** «65 de una falla»: en la tarjeta y en un renglón, qué día fue lo dice su ventana. */
const cuantosDeFalla = ({ juntos: son = [] }) => (son.length ? `${fmtNumber(son.reduce((a, j) => a + j.cuantos, 0))} de ${son.length === 1 ? 'una falla' : `${son.length} fallas`}` : '');
/** En un renglón, el cambio dice al lado que no cuenta la falla: «−4 % sin contar 65 de una falla». Solo, «220 −4 %» parecía salir de los 220. */
function enRenglon(pct, tramo, sin = 'sin contar') {
  const falla = cuantosDeFalla(tramo), resto = juntos(tramo.nota, tramo.parcial && `desde ${fechaCorta(tramo.desde)}`, hastaCuando(tramo));
  const partes = pct && falla ? [`${pct} ${sin} ${falla}`, resto] : [pct && `${pct}${sinEsaFalla(tramo)}`, resto, falla];
  return juntos(...partes).replaceAll('; ', ' · ');
}
/** En la tarjeta, el cambio que no cuenta una falla lo dice una vez. */
const sinLaFalla = (pct, tramo, p) => (pct && tramo.juntos?.length ? enRenglon(`${pct} ${contraQue(tramo, p)}`, tramo, 'sin') : '');
/** Una enfermedad lleva en grande cuánto cambió su última semana, y su flecha dice eso mismo; los demás números, cuánto cambió el periodo. */
/** Sin nada con qué comparar el periodo («sin 2025»), el que eligió la persona conserva la suya de ahora, que dice contra qué va. Los hechos no: en el periodo
 * cuentan los que empezaron, y su flecha es de los que siguen. */
const flechaDe = (x, m, { h, variacion, cambio, pct, frente }) => (variacion ? { delta: Math.round(variacion.semana), unidad: ' %', frente: 'la semana anterior', subirEsPeor: true }
  : pct ? { delta: cambio.pct, unidad: cambio.unidad, frente, subirEsPeor: subirEsPeor(x, m) } : x.elegido && !h && x.cambio || null);
function conTramo(x, cuenta, filas, p) {
  const { m, tramo, h, nombre } = cuenta, cambio = cambioDe(m, tramo, p, h?.minimo), pct = enPorcentaje(cambio), hoy = loDeHoy(x, cuenta), variacion = x.boletin ? variacionPais(m, filas) : null;
  const con = {
    ...x, desdeNov: '', enSemana: '', suma: null, ...nombre, variacion, corto: nombre.corto, deHoy: x, certeza: h ? 'ocurre' : x.certeza, grande: `${cifraEn(m, tramo)}${nombre.unidad || ''}`, hay: true, viejo: false, motivo: '', ...susFechas(x, cuenta, hoy), velocidad: h && !pct ? '' : cambio.texto, hasta: '', turno: false,
    largo: [juntos(rangoDeDias(tramo), hoy, enteroDe(cuenta, cambio), x.aparte?.largo), h?.ojo].filter(Boolean).join('. '), breve: enRenglon(conSuContra(pct, tramo, p), tramo), sinFalla: sinLaFalla(pct, tramo, p), tramo: { ...tramo, periodo: p.id }, foto: h?.hoy.replace(/ hoy$/, ''), donde: dondeEn(x, cuenta, filas, p), fallecidos: fallecidosEn(x, filas, p),
    cambio: flechaDe(x, m, { h, variacion, cambio, pct, frente: `${p.frente}${sinEsaFalla(tramo)}` }),
  };
  return conColumnas(con, { ...cuenta, de: x }, filas, p);
}
const conColumnas = (con, cuenta, filas, p) => (p.id === DE_BASE_PERIODO ? enColumnas(con, cuenta, filas) : conTotalFijo(con, desdeElInicio(cuenta.de, filas), cuenta, filas, p.id));
/** El mismo número mirado desde noviembre: el total que la tarjeta deja fijo cuando se elige un mes o una semana. */
function desdeElInicio(x, filas) {
  const p = periodoDe(DE_BASE_PERIODO), cuenta = cuentaDe(x, filas, p);
  return cuenta && conTramo(x, cuenta, filas, p);
}
// --- Lo del COEN -----------------------------------------------------------------------------------------------------------------

const DEL_COEN = /^(?:fallecidos|desaparecidos|viviendas-destruidas|damnificados|afectados|heridos)-(?:lluvias|huaicos)$/;
/** Las filas con lo que cada una del COEN lleva en el periodo, en vez de lo que lleva desde noviembre. */
const conLoSuyo = (filas, id) => filas.map((f) => ({ ...f, lista: f.lista.map((i) => (DEL_COEN.test(i.familia) ? { ...i, valor: i.periodos?.[id]?.valor ?? null, periodo: i.periodos?.[id] } : i)) }));
/** Los fallecidos por lluvias o por huaicos en el periodo, con los desaparecidos y los daños de los mismos días, o ``null`` si el documento no los trae. */
function victimasEn(x, filas, p) {
  const suyas = conLoSuyo(filas, p.id), i = suyas.flatMap((f) => f.lista).find((y) => y.familia === `fallecidos-${x.id.replace('victimas-', '')}` && y.ambito.nivel === 'nacional');
  if (!i?.periodo) return null;
  const tramo = tramoEn({}, i, filas, p.id), suyo = enVictimas(x.id.replace('victimas-', ''), () => `COEN, ${rangoDeDias(tramo)}`)(null, suyas), donde = dondeDe({ id: x.id }, suyas);
  const nota = `Cuenta las emergencias que ocurrieron del ${fechaCorta(tramo.desde)} al ${fechaCorta(tramo.hasta)}. ${donde.nota}`;
  return { ...x, ...suyo, cambio: p.id === 'temporada' ? x.cambio : null, deHoy: x, tramo: { ...tramo, periodo: p.id }, largo: suyo.extra, donde: { ...donde, capa: capaDe(x), que: suyo.que, cuenta: false, reparte: true, nota } };
}

// --- Lo que el robot anota cada día ----------------------------------------------------------------------------------------------

/** Los ríos y los avisos de huaico: su fuente solo da lo de ahora, y el robot anota cada día qué lugares están altos (ext_altos.py). */
const ALTOS = {
  rios: { familia: 'rio-umbral', que: 'estaciones de río que llegaron a naranja o rojo', corto: 'estaciones de río', dice: (rojos, naranjas) => `${rojos} llegaron a rojo y ${naranjas}, a naranja` },
  quebradas: { familia: 'quebradas-distritos', que: 'distritos que tuvieron aviso de huaico naranja o rojo', corto: 'distritos con aviso', dice: (rojos, naranjas) => `${rojos} rojo, ${naranjas} naranja` },
};
/** Las dos columnas de esos lugares, con el total desde que se anotan. */
function lugaresEnColumnas(x, altos, periodo, { dice, corto }) {
  const c = deLugares(x, altos, periodo), fijo = altos.temporada;
  return c && { columnas: { ...c, pie: juntos(fijo.minimo && 'al menos', dice(fmtNumber(fijo.rojos), fmtNumber(fijo.valor - fijo.rojos)), `desde ${fechaCorta(fijo.desde)}`), corto, lejos: corto } };
}
/** Cuántos lugares distintos estuvieron altos en el periodo, o ``null`` si el documento no lo trae. */
function altosEn(x, filas, p) {
  const { familia, dice, ...nombre } = ALTOS[x.id] || {}, i = familia && filas.flatMap((f) => f.lista).find((y) => y.familia === familia && y.ambito.nivel === 'nacional'), suyo = i?.altos?.[p.id];
  if (!suyo) return null;
  const tramo = tramoEn({}, { periodos: i.altos }, filas, p.id), extra = juntos(suyo.minimo && 'al menos', dice(fmtNumber(suyo.rojos), fmtNumber(suyo.valor - suyo.rojos)), tramo.parcial && `desde ${fechaCorta(tramo.desde)}`);
  const lugares = Object.entries(suyo.deptos).map(([codigo, valor]) => ({ codigo, depto: codigo, valor, que: `${fmtNumber(valor)} en el periodo, ${rangoDeDias(tramo)}`, hora: i.datosHasta, quien: i.institucion, enlace: i.enlace })).sort((a, b) => b.valor - a.valor);
  const nota = `Cada lugar cuenta una vez, aunque haya estado alto varios días. El Tablero los anota desde el ${fechaCorta(i.altos.temporada.desde)}: su fuente no da los de antes.`;
  return { ...x, ...nombre, ...lugaresEnColumnas(x, i.altos, p.id, { dice, corto: nombre.corto }), lejos: nombre.corto, deHoy: x, certeza: 'ocurre', grande: fmtNumber(suyo.valor), hay: true, viejo: false, motivo: '', extra, breve: extra, largo: juntos(rangoDeDias(tramo), extra), cambio: null, tramo: { ...tramo, periodo: p.id },
    donde: { capa: capaDe(x), que: nombre.que, lugares, porValor: true, cuenta: false, reparte: true, vacio: 'Ninguno en el periodo.', nota } };
}

/** ¿Es una foto de ahora? No lo son lo semanal, lo que ya dice su plazo («en 30 días»), una fórmula, que trae el suyo, ni lo del COEN, que suma desde una fecha. */
const esDeAhora = (x) => x.hay && !(x.boletin || x.deSemana || x.formula || x.victimas) && !/\d+ (?:días|horas|h)\b|en \d{4}|en el año/.test(`${x.que} ${x.extra || ''}`);
/** Un número en el periodo. El que no se suma ni se promedia (los avisos, los ríos) queda como hoy, y con ``deAhora`` lo dice. */
export function numeroEn(x, filas, periodo) {
  const de = x.deHoy || x;
  if (periodo === 'hoy') return de;
  const p = periodoDe(periodo), suyo = de.victimas ? victimasEn(de, filas, p) : altosEn(de, filas, p), cuenta = !suyo && cuentaDe(de, filas, p);
  return suyo || (cuenta ? conTramo(de, cuenta, filas, p) : { ...de, soloHoy: true, deAhora: esDeAhora(de) });
}
/** ¿El número junta más de una semana? Entonces lo de la próxima se le suma: «120.850 · ≈ 25.833» parecía una caída. */
const juntaSemanas = ({ tramo, desdeNov }, s) => (tramo ? !tramo.promedio && tramo.periodo !== 'semana' : Boolean(s.nuevos || desdeNov));
/** La tarjeta y su ventana usan la misma historia, y el pronóstico dice qué mide si no es lo mismo que el número: de los cortes de agua, el periodo cuenta los
 * nuevos y la historia es de los que siguen en curso (``foto``). */
function conPronostico(x, filas) {
  const s = serieParaPronostico(x, filas);
  return { ...x, seriePronostico: s && (s.promedio ? { ...s, foto: x.foto } : { ...s, nuevos: juntaSemanas(x, s) }) };
}
/** Un número suelto con su color: el que eligió la persona. */
export const conColorEn = (x, filas, periodo) => ({ ...conPronostico(numeroEn(x, filas, periodo), filas), semaforo: semaforoDe(x.deHoy || x, filas, cortesDe(periodo)) });

/** En la sala, la nota del tema dice qué va con lo del año: «diarrea en 2026» al lado de su cifra lo repetía, y no cabía. */
const sinRepetirAno = (numeros) => (numeros.some((x) => x.boletin && x.tramo) ? numeros.map((x) => (x.soloHoy && x.boletin ? { ...x, que: x.que.replace('de episodios de diarrea', 'de diarreas'), lejos: deLejos(x).replace(/ en \d{4}$/, '') } : x)) : numeros);
/** Los temas en el periodo, con el color de cada uno vuelto a calcular. Los avisos oficiales no cambian: no se suman. */
export function conPeriodo(temas, filas, periodo) {
  const cortes = cortesDe(periodo), base = (t) => ({ ...t, numeros: t.numeros.map((x) => x.deHoy || x), despues: t.despues.map((x) => x.deHoy || x) });
  return conSemaforo(temas.map(base), filas, cortes).map((t) => {
    const pone = (x) => ({ ...conPronostico(numeroEn(x, filas, periodo), filas), semaforo: x.semaforo, sinColor: x.sinColor });
    const con = { ...t, numeros: sinRepetirAno(t.numeros.map(pone)), despues: t.despues.map(pone) };
    return { ...con, color: colorDe(con, deLejos) };
  });
}
