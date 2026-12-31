// Los números de los cinco temas en el periodo que se mira: cuánto suma o promedia cada uno, cuánto cambió y su color. Con «Hoy» no toca nada. Lo que hoy
// decía cada número queda en ``deHoy``: con eso se calcula otro periodo, y nada de lo anterior se pierde.
import { fmtNumber } from '../lib/format.js';
import { deLaSemana } from './aumento.js';
import { aHoyDe, deSalud, loQueVa, muertesAHoy, tiposDe } from './a-hoy.js';
import { sinSubir } from './cifras.js';
import { colorDe } from './color-tema.js';
import { cortesDe } from './cortes-periodo.js';
import { capaDe, FALLECIDOS_DE } from './donde.js';
import { cifraDe, indicadorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { enPeriodo, hechosEn, periodoDe, tramoEn } from './periodo.js';
import { conSemaforo, medidaDelNumero, semaforoDe } from './semaforo.js';
import { deLejos, DENGUE_DESDE_NOV } from './temas.js';
import { fechaCorta, rangoDeDias } from './tiempo.js';
import { variacionPais } from './variacion.js';

/** Los números que cuentan hechos: se suman los que empezaron, y no los que siguen abiertos cada día. ``alLado``: lo de hoy también va en la tarjeta. */
export const HECHOS = {
  lluvia: { medida: 'avisos-lluvia', cual: 'rojos', uno: { que: 'día con aviso de lluvia rojo del SENAMHI', corto: 'día con aviso rojo', lejos: 'día con aviso de lluvia rojo' }, que: 'días con aviso de lluvia rojo del SENAMHI', corto: 'días con aviso rojo', lejos: 'días con aviso de lluvia rojo', hoy: 'con aviso naranja o rojo hoy', alLado: true, ojo: 'Cuenta los días en que algún distrito tuvo un aviso rojo, no cuántos avisos ni cuántos lugares. El color es el del aviso de hoy.' },
  'avisos-lluvia': { medida: 'avisos-lluvia', cual: 'nuevos', uno: { que: 'aviso de lluvia que empezó', lejos: 'aviso de lluvia' }, que: 'avisos de lluvia que empezaron', lejos: 'avisos de lluvia', hoy: 'vigentes hoy', ojo: 'Una ampliación lleva otro número y cuenta como otro aviso. No cuentan los cancelados ni los que otro reemplazó por completo.' },
  agua: { medida: 'agua-cortes', cual: 'nuevos', uno: { que: 'corte de agua nuevo', lejos: 'corte de agua' }, que: 'cortes de agua nuevos', lejos: 'cortes de agua', hoy: 'en curso hoy', ojo: 'Cada código de la SUNASS cuenta una vez, el día en que empezó. Es un mínimo: algunas empresas dejan de registrar. El que parece anotado dos veces, con otro código, cuenta una: se deduce de sus registros y la SUNASS no lo ha confirmado. El color mira cuántos hay abiertos a la vez.' },
  luz: { medida: 'luz-cortes', cual: 'nuevos', uno: { que: 'registro de cortes de luz', corto: 'registro de cortes,', lejos: 'registro de cortes de luz' }, que: 'registros de cortes de luz', corto: 'registros de cortes,', lejos: 'registros de cortes de luz', hoy: 'en 24 h', ojo: 'Son registros, y no apagones distintos: una misma falla puede dejar uno por cada empresa y zona. Cada registro cuenta una vez, el día en que empezó. Las empresas registran tarde.' },
  transporte: { medida: 'vias', cual: 'nuevos', uno: { que: 'tramo de vía que se cerró', lejos: 'cierre de vías' }, que: 'tramos de vía que se cerraron', lejos: 'cierres de vías', hoy: 'cerrados hoy', alLado: true, ojo: 'Cada tramo cuenta una vez, el primer día en que un reporte lo da por cerrado. El 20 de diciembre entran también los que ya lo estaban.' },
  'huaicos-vias': { medida: 'vias', cual: 'huaicos', uno: { que: 'tramo dañado por huaico, al menos', corto: 'tramo dañado por huaico', nota: 'al menos', lejos: 'vía dañada, al menos' }, que: 'tramos dañados por huaico, al menos', corto: 'tramos dañados por huaico', nota: 'al menos', lejos: 'vías dañadas, al menos', minimo: true, hoy: 'esta semana o aún cerrados', ojo: 'Es un mínimo: lo que se reparó antes del 20 de diciembre no está. Un tramo cerrado por un huaico está también en «tramos de vía que se cerraron»: no se suman.' },
};
/** Un número que hoy es una comparación, y en un periodo se mira con la cantidad. */
const OTRA_MEDIDA = { alimentos: 'mercado-total' };
/** Cómo se llama en un periodo lo que se promedia o lo que ya no es de una semana. */
const NOMBRE = {
  uviclin: { que: 'camas libres para dengue, en promedio', corto: 'camas libres para dengue', nota: 'prom.' }, 'camas-dengue': { que: 'camas con dengue, en promedio', corto: 'camas con dengue', nota: 'prom.' },
  alimentos: { que: 'de alimentos al día en el mercado mayorista de Lima, en promedio', corto: 'al día, en promedio', lejos: 'de alimentos al día', unidad: ' t' },
  papa: { que: 'el kilo de papa al por mayor en Lima, en promedio', corto: 'el kilo, en promedio' },
};
/** «28 %, prom.»: qué parte de las camas estuvo libre, en promedio. Sin cuántas había cada día, no se sabe y no se dice. */
const OCUPADAS = { uviclin: 'camas-uviclin-ocupacion' };
function conLibres(nombre, x, filas, p) {
  const m = medidaDe(OCUPADAS[x.id]), t = m ? tramoEn(m, indicadorDe(m, 'PE', filas), filas, p.id) : { falta: true };
  return t.falta ? nombre : { ...nombre, nota: `${sinSubir(100 - t.valor)} %, ${nombre.nota}` };
}
const nombreDe = (x) => NOMBRE[x.id] || { que: x.que.replace(/ en una semana$| en el año$| en 30 días$/, '') };

const conMinimo = (nombre, { minimo }) => (minimo ? { ...nombre, que: `${nombre.que}, al menos` } : nombre);

const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const FALTA_PREVIO = { temporada: 'sin 2025 para comparar', mes: 'sin 4 semanas antes para comparar', semana: 'sin semana anterior para comparar' };
const puntos = (dicho) => (dicho === '1' ? ' punto' : ' puntos');
/** La cantidad que cambió, sin su signo. Un porcentaje cambia en puntos. */
const cantidad = (m, v) => (m.tipo === 'porcentaje' ? `${fmtNumber(Math.abs(v), 1)}${puntos(fmtNumber(Math.abs(v), 1))}` : m.tipo === 'precio' ? cifraDe(m, Math.abs(v)) : fmtNumber(Math.abs(v), 0));
/** «, sin la falla del 26 dic»: el cambio no cuenta lo que un solo hecho anotó muchas veces. */
const sinEsaFalla = ({ quitados = [] }) => (quitados.length ? `, sin la falla del ${quitados.map((j) => fechaCorta(j.dia)).join(' ni la del ')}` : '');
/** Un mínimo puede haber crecido porque se leyó más, y la cifra que ya viene calculada no trae otra con que compararla. */
const noSeCompara = ({ calculado }, minimo) => Boolean(minimo || calculado);
/** {delta, pct, unidad, texto}: «+3.420 (+39 %) vs. sem. anterior». Un mínimo no se compara: puede haber crecido porque se leyó más. */
export function cambioDe(m, tramo, p, minimo) {
  const t = tramo[p.contra];
  if (noSeCompara(tramo, minimo)) return { texto: '' };
  if (t.antes === undefined) return { texto: FALTA_PREVIO[p.id] };
  const delta = t.ahora - t.antes, pct = Number.isFinite(t.valor) && m.tipo !== 'porcentaje' ? ` (${signo(Math.round(t.valor))}${fmtNumber(Math.abs(t.valor), 0)} %)` : '';
  const enPuntos = m.tipo === 'porcentaje';
  return { delta, pct: enPuntos ? delta : t.valor ?? null, unidad: enPuntos ? ' puntos' : ' %', texto: `${signo(delta)}${cantidad(m, delta)}${pct} ${p.breve || `vs. ${tramo.desde.slice(0, 4) - 1}`}${tramo.sube ? `, al ${fechaCorta(tramo.completo)}` : ''}${sinEsaFalla(tramo)}` };
}
/** Subir es peor, salvo en las camas libres. */
const subirEsPeor = (x, m) => !(m.mejora || ['camas', 'uviclin', 'alimentos'].includes(x.id));

/** Las muertes de una enfermedad en el periodo, si su sala las da por semana; si no, las del año, que ya dicen «en 2026». */
function fallecidosEn(x, filas, p) {
  const hoy = p.id === 'temporada' && x.fallecidos && muertesAHoy(x.id, deSalud(filas));
  if (hoy) return { ...x.fallecidos, grande: fmtNumber(hoy.valor), anio: p.muertes, resto: 'incluye los que se investigan', hora: hoy.hora };
  const m = medidaDe(FALLECIDOS_DE[x.id]), i = m && indicadorDe(m, 'PE', filas), t = i && enPeriodo(m).serie ? tramoEn(m, i, filas, p.id) : { falta: true };
  if (!x.fallecidos || t.falta) return x.fallecidos;
  return { ...x.fallecidos, grande: fmtNumber(t.valor), anio: p.muertes, resto: juntos(t.nota, 'incluye los que se investigan') };
}
/** Los departamentos con lo que suman en el periodo. Uno con semanas de menos de 5 casos tiene un mínimo, y lo dice. */
function dondeEn(x, m, filas, p) {
  if (m.serie !== true || !m.lugar || x.donde?.cuenta) return x.donde;
  const lista = filas.flatMap((f) => f.lista).filter((i) => i.familia === m.familia && i.ambito.nivel === 'departamento');
  const lugares = lista.map((i) => [i, tramoEn(m, i, filas, p.id)]).filter(([, t]) => !t.falta && t.valor > 0).map(([i, t]) => ({
    codigo: i.ambito.codigo, depto: i.ambito.codigo, valor: t.valor, dice: fmtNumber(t.valor), que: `${fmtNumber(t.valor)} ${p.id === 'semana' ? 'en la semana' : 'en el periodo'}, ${rangoDeDias(t)}${t.nota ? `, ${t.nota}` : ''}`, hora: i.datosHasta, quien: i.institucion, enlace: i.enlace,
  })).sort((a, b) => b.valor - a.valor);
  if (!lugares.length) return x.donde;
  return { capa: x.donde?.capa ?? capaDe(x), lugares, porValor: true, cuenta: false, reparte: true, vacio: '', nota: `Suma ${p.nombre.toLowerCase()}. No está el departamento que tuvo alguna semana con menos de 5 personas: ahí no se da el número.` };
}

const hechoDe = (x) => (x.elegido ? Object.values(HECHOS).find((h) => h.medida === x.id && h.cual === 'nuevos') : HECHOS[x.id]);
/** «1 día con aviso rojo» y «2 días con aviso rojo». */
export const comoSeLlama = ({ que, corto, lejos, nota, uno }, valor) => (valor === 1 ? { corto: undefined, ...uno } : { que, corto, lejos, nota });
function deHechos(h, m, i, p) {
  const tramo = hechosEn(i, h.cual, p.id);
  return { m: { ...m, tipo: 'conteo' }, tramo, h, nombre: comoSeLlama(h, tramo.valor) };
}
/** Desde noviembre, una enfermedad suma también la semana en curso, que su historia no trae. Su cambio sigue siendo entre semanas completas. */
function hastaHoy(x, tramo, filas, p) {
  const hoy = p.id === 'temporada' && x.boletin && !tramo.falta ? aHoyDe(x.id, deSalud(filas)) : null;
  return hoy && hoy.hasta > tramo.hasta ? { ...tramo, valor: hoy.valor, hasta: hoy.hasta, sube: true } : tramo;
}
/** Una fórmula, lo que es de este momento y lo que ya es del año dicen lo mismo en cualquier periodo. */
const noCambia = (x) => Boolean(x.formula || x.deAhora || x.delAnio);
/** {medida, su cuenta en el periodo, sus nombres}, o ``null`` si el número no se suma ni se promedia. */
function cuentaDe(x, filas, p) {
  if (noCambia(x)) return null;
  const h = hechoDe(x), m = medidaDe(h?.medida || OTRA_MEDIDA[x.id] || medidaDelNumero(x)), i = m && indicadorDe(m, m.sitio || 'PE', filas);
  if (!i) return null;
  const cuenta = h ? deHechos(h, m, i, p) : { m: enPeriodo(m), tramo: hastaHoy(x, tramoEn(m, i, filas, p.id), filas, p), nombre: conMinimo(conLibres(nombreDe(x), x, filas, p), tramoEn(m, i, filas, p.id)) };
  return cuenta.tramo.falta ? null : cuenta;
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
const enTarjeta = ({ tramo, h, nombre }, hoy) => juntos(nombre.nota, tramo.nota, tramo.parcial && `desde ${fechaCorta(tramo.desde)}`, hastaCuando(tramo), deUnaFalla(tramo), h?.alLado && hoy);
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
/** «65 de una falla»: en un renglón, qué día fue lo dice su ventana. */
const cuantosDeFalla = ({ juntos: son = [] }) => (son.length ? `${fmtNumber(son.reduce((a, j) => a + j.cuantos, 0))} de ${son.length === 1 ? 'una falla' : `${son.length} fallas`}` : '');
/** En un renglón, el cambio dice al lado que no cuenta la falla: «−4 % sin contar 65 de una falla». Solo, «220 −4 %» parecía salir de los 220. */
function enRenglon(pct, tramo) {
  const falla = cuantosDeFalla(tramo), resto = juntos(tramo.nota, tramo.parcial && `desde ${fechaCorta(tramo.desde)}`, hastaCuando(tramo));
  const partes = pct && falla ? [`${pct} sin contar ${falla}`, resto] : [pct && `${pct}${sinEsaFalla(tramo)}`, resto, falla];
  return juntos(...partes).replaceAll('; ', ' · ');
}
/** Una enfermedad lleva en grande cuánto cambió su última semana, y su flecha dice eso mismo; los demás números, cuánto cambió el periodo. */
const flechaDe = (x, m, { variacion, cambio, pct, frente }) => (variacion ? { delta: Math.round(variacion.semana), unidad: ' %', frente: 'la semana anterior', subirEsPeor: true }
  : pct ? { delta: cambio.pct, unidad: cambio.unidad, frente, subirEsPeor: subirEsPeor(x, m) } : null);
/** El dengue lleva su periodo en el nombre: en la sala no hay otro renglón que lo diga. */
const suNombre = (x, nombre, p) => ({ ...nombre, ...(x.id === 'dengue' && { lejos: 'dengue', ...(p.id === 'temporada' && DENGUE_DESDE_NOV) }) });
const susTipos = (x, filas, tramo) => ({ desdeNov: '', enSemana: '', suma: null, tipos: tiposDe(x.id, deSalud(filas), tramo.valor, tramo) });
const delHecho = ({ h, tramo }) => ({ minimo: Boolean(h?.minimo || tramo.minimo), ...(h && { certeza: 'ocurre' }) });
/** El del dengue es el de su última semana completa. Con el dato atrasado no hay aumento, en ningún periodo: diría que sigue subiendo lo que ya no se sabe. */
const suAumento = (x, variacion) => (x.id === 'dengue' && !x.viejo ? deLaSemana(variacion) : null);
function conTramo(x, cuenta, filas, p) {
  const { m, tramo, h, nombre } = cuenta, cambio = cambioDe(m, tramo, p, h?.minimo), pct = enPorcentaje(cambio), hoy = loDeHoy(x, cuenta), variacion = x.boletin ? variacionPais(m, filas) : null;
  return {
    ...x, ...susTipos(x, filas, tramo), corto: undefined, ...suNombre(x, nombre, p), variacion, aumento: suAumento(x, variacion), ...delHecho(cuenta), deHoy: x, grande: `${cifraEn(m, tramo)}${nombre.unidad || ''}`, hay: true, viejo: false, motivo: '', ...susFechas(x, cuenta, hoy), velocidad: h && !pct ? '' : cambio.texto, hasta: '', turno: false,
    largo: [juntos(rangoDeDias(tramo), hoy, enteroDe(cuenta, cambio), x.aparte?.largo), h?.ojo].filter(Boolean).join('. '), breve: enRenglon(pct, tramo), tramo: { ...tramo, periodo: p.id }, donde: dondeEn(x, m, filas, p), fallecidos: fallecidosEn(x, filas, p),
    cambio: flechaDe(x, m, { variacion, cambio, pct, frente: `${p.frente}${sinEsaFalla(tramo)}` }),
  };
}
/** En «Hoy», el dengue lleva el mismo aumento que en los periodos: el de su última semana completa. */
const conSuSemana = (x, filas) => (x.id === 'dengue' && x.hay ? { ...x, aumento: suAumento(x, variacionPais(medidaDe('dengue-se'), filas)) } : x);
/** Un número en el periodo. El que no se suma ni se promedia (los avisos, los ríos, lo del COEN) queda como hoy. */
export function numeroEn(x, filas, periodo) {
  const de = x.deHoy || x;
  if (periodo === 'hoy') return conSuSemana(de, filas);
  const p = periodoDe(periodo), cuenta = cuentaDe(de, filas, p);
  return cuenta ? conTramo(de, cuenta, filas, p) : { ...de, soloHoy: true };
}
/** Un número suelto con su color: el que eligió la persona. */
export const conColorEn = (x, filas, periodo) => ({ ...numeroEn(x, filas, periodo), semaforo: semaforoDe(x.deHoy || x, filas, cortesDe(periodo)) });

/** En la sala, la nota del tema dice qué va con lo del año: «diarrea en 2026» al lado de su cifra lo repetía, y no cabía. */
const sinRepetirAno = (numeros) => (numeros.some((x) => x.boletin && x.tramo) ? numeros.map((x) => (x.soloHoy && x.boletin ? { ...x, que: x.que.replace('de episodios de diarrea', 'de diarreas'), lejos: deLejos(x).replace(/ en \d{4}$/, '') } : x)) : numeros);
/** Los temas en el periodo, con el color de cada uno vuelto a calcular. Los avisos oficiales no cambian: no se suman. */
export function conPeriodo(temas, filas, periodo) {
  const cortes = cortesDe(periodo), base = (t) => ({ ...t, numeros: t.numeros.map((x) => x.deHoy || x), despues: t.despues.map((x) => x.deHoy || x) });
  return conSemaforo(temas.map(base), filas, cortes).map((t) => {
    const pone = (x) => { const suyo = numeroEn(x, filas, periodo); return { ...suyo, semaforo: x.semaforo, sinColor: x.sinColor }; };
    const con = { ...t, numeros: sinRepetirAno(t.numeros.map(pone)), despues: t.despues.map(pone) };
    return { ...con, color: colorDe(con, deLejos) };
  });
}
