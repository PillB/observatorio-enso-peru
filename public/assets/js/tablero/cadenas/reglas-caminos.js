// K11: por dónde viene cada alimento, qué tiene cortado y cuánto cuesta la vuelta.
import { dias, enLima, esFecha, exige, num, ordenados, unicos, VIEJO } from './reglas-base.js';

const DESVIOS = ['abierto', 'cortado', 'no-hay'], OTROS = 'otros';
const esCorte = (c) => c.via && /^\d{4}$/.test(c.lugar) && c.que && esFecha(c.desde) && (c.hasta === undefined || Number(c.hasta) >= Number(c.km)) && [undefined, true].includes(c.protesta);
/** Puntos dañados uno tras otro son un solo cierre: contarlos como cortes lo hace ver tantas veces peor. */
const MISMO_CIERRE = 50;
const separados = (cortes) => cortes.every((a) => cortes.every((b) => a === b || a.via !== b.via || !a.km || !b.km || Number(a.km) > Number(b.km) || Number(b.km) - Number(a.hasta ?? a.km) > MISMO_CIERRE));
/** El combustible de un viaje dando la vuelta, contra el de antes por la vía de siempre: la vuelta sola, el diésel solo y lo que agregan por ir juntos suman el total, y el total
 *  sale de los kilómetros y de los dos precios. Solo con la vía cortada y otra abierta: una vuelta que nadie tiene que dar no es noticia. */
const suman = (p) => [p?.via, p?.diesel, p?.extra, p?.juntos].every(Number.isInteger) && p.via + p.diesel + p.extra === p.juntos;
/** Con los kilómetros redondeados, el total puede diferir en lo que pesa medio kilómetro de cada ruta: mucho en una corta, casi nada en una larga. */
const deMedioKm = (v) => (100 + v.pct.juntos) * (0.5 / v.km + 0.5 / v.kmLarga);
const salenDe = (v) => v.kmLarga > v.km && v.km > 0 && Math.abs(100 * ((v.kmLarga / v.km) * (v.hoy.valor / v.antes.valor) - 1) - v.pct.juntos) <= 0.6 + deMedioKm(v);
const COSAS = ['via', 'diesel', 'juntos'];
/** Los céntimos son esos mismos porcentajes de lo que costaba el viaje de antes, con el camión que gasta poco (0) y con el que gasta mucho (1). Lo que baja lleva primero al que
 *  gasta mucho. Ese costo sale de la cosa que más pesa: de una que casi no cambia, el redondeo lo haría cualquier número. */
const delCamion = (v, k, i) => v.centimos[k][v.pct[k] < 0 ? 1 - i : i];
function mismaCuenta(v) {
  const mayor = COSAS.reduce((a, b) => (Math.abs(v.pct[b]) > Math.abs(v.pct[a]) ? b : a));
  return [0, 1].every((i) => COSAS.every((k) => Math.abs(delCamion(v, k, i) - (delCamion(v, mayor, i) * v.pct[k]) / (v.pct[mayor] || 1)) <= 0.6));
}
const enCentimos = (v) => COSAS.every((k) => v.centimos?.[k]?.length === 2 && ordenados(v.centimos[k])) && mismaCuenta(v);
const conPrecios = (v, doc) => [v.antes, v.hoy].every((x) => esFecha(x?.fecha) && x.valor > 0) && v.antes.fecha < v.hoy.fecha && v.hoy.fecha <= enLima(doc.generado) && dias(v.hoy.fecha, doc.datosHasta) <= VIEJO;
function viaje(o, doc, donde) {
  exige(o.cortes?.length > 0 && o.desvio === 'abierto', 'K11', `${donde}: cuenta la vuelta desde «${o.nombre}», que no tiene la vía cortada u otra abierta`);
  exige(conPrecios(o.viaje, doc), 'K11', `${donde}: la vuelta desde «${o.nombre}» no dice de qué días son los dos precios del diésel, o el último es de hace más de dos semanas`);
  exige(suman(o.viaje.pct) && salenDe(o.viaje) && enCentimos(o.viaje), 'K11', `${donde}: las partes de la vuelta desde «${o.nombre}» no dan el total`);
}

const CUATRO = 4, CASI = 0.1, COMO = { ahora: 'serie', suele: 'usual' };
const suma = (series) => series.flatMap((s) => s.slice(-CUATRO)).reduce((a, v) => a + v, 0);
/** La parte que ese lugar tiene en la tabla de «De dónde llega», en las mismas cuatro semanas: de lo que llegó (``ahora``) o de lo que suele llegar (``suele``). */
function enLaTabla(tabla, lugar, cual) {
  const campo = COMO[cual], suyo = tabla?.provincias.find((p) => p.lugar === lugar);
  return suyo ? (100 * suma([suyo[campo]])) / suma([...tabla.departamentos.map((d) => d[campo]), ...(cual === 'ahora' ? [tabla.sinLugar] : [])]) : NaN;
}
/** Dos partes del mismo lugar contadas de dos maneras se contradicen en la pantalla: la leyenda decía «suele mandar el 4 %» encima de una tabla que dice 3. */
const comoLaTabla = (o, tabla) => Object.keys(COMO).filter((k) => o[k] !== undefined).every((k) => num(o[k]) && Math.abs(o[k] - enLaTabla(tabla, o.lugar, k)) <= CASI);

/** Qué parte de lo usual tiene hoy una vía cortada en su camino a Lima. Es una cuenta: el camino y el corte coinciden. No dice que la carga dejó de llegar. */
export function camino(x, doc) {
  const donde = `los caminos de «${x.nodo}»`, hoy = enLima(doc.generado), l = x.origenes;
  exige(doc.nodos.find((n) => n.id === x.nodo)?.grupo === 'abasto' && esFecha(x.fecha) && x.fecha <= hoy, 'K11', `${donde} no son de un alimento, o no dicen de qué día`);
  exige(l?.length > 0 && unicos(l.map((o) => o.lugar)) && l.every((o) => o.parte >= 0 && (o.lugar === OTROS || (o.nombre && DESVIOS.includes(o.desvio) && Array.isArray(o.cortes)))), 'K11', `${donde} repiten un origen, o no dicen cuánto pesa o si hay otro camino`);
  exige(Math.abs(l.reduce((s, o) => s + o.parte, 0) - 100) <= 0.05 * l.length + 0.051, 'K11', `${donde} no suman 100`);
  l.forEach((o) => exige([...(o.cortes ?? []), ...(o.restringida ?? [])].every((c) => esCorte(c) && c.desde <= x.fecha), 'K11', `${donde}: un corte en el de «${o.nombre}» vino sin vía, provincia, motivo o fecha`));
  exige(l.every((o) => o.desvioRestringido === undefined || (o.desvio === 'abierto' && Number.isInteger(o.desvioRestringido) && o.desvioRestringido > 0)), 'K11', `${donde}: dice cuántos pasos a medias tiene la otra ruta, y no hay otra ruta o no es una cuenta`);
  exige(l.every((o) => comoLaTabla(o, doc.origenes.find((t) => t.nodo === x.nodo))), 'K11', `${donde}: lo que un origen mandó o suele mandar no es lo que dice la tabla de dónde llega`);
  l.forEach((o) => exige(separados(o.cortes ?? []) && separados(o.restringida ?? []), 'K11', `${donde}: el de «${o.nombre}» cuenta varias veces un mismo cierre`));
  l.filter((o) => o.viaje).forEach((o) => viaje(o, doc, donde));
  exige(l.every((o) => o.lugar !== OTROS || !(o.cortes?.length || o.restringida?.length)), 'K11', `${donde}: «otros» junta caminos distintos y no puede traer un corte`);
}
