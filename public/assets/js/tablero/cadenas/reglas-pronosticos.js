// K7: cuándo se publica un pronóstico.
import { dentro, esFecha, exige, firmado, FRENO, num, ordenados, unicos } from './reglas-base.js';

/** Los cortes de la validación, fijados antes de probar ningún modelo (docs/tablero/cadenas/contrato.md). De todo el examen junto, la banda del
 *  80 % contiene de 75 a 85 de cada 100 valores reales; de un alimento solo, de 70 a 90; en las semanas de crisis, 65 o más. */
export const JUNTO = [75, 85], SOLO = [70, 90], CRISIS = 65, MEJORA = 5, ORIGENES = 104, NIVELES = 5;
/** Del 29 de noviembre al 23 de enero la simple de toneladas contiene 64 de cada 100 valores todos los años: de una época que se conoce de antemano no hay
 *  disculpa. Y los rangos que se pueden dibujar: el que no pasó su prueba no se dibuja. */
export const FIN_DE_ANIO = 70, RANGOS = [50, 80, 90];
/** Los pronósticos simples a los que un modelo tiene que ganarles, uno por uno. Si mira otros indicadores, también a sí mismo sin ellos: es lo que dice si
 *  las conexiones ayudan. */
export const RIVALES = ['ultimo', 'ultimo-dia', 'estacional', 'ets', 'arima', 'promedio-4'], SIN_OTROS = 'sin-otros';
const BANDAS = ['p05', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95'];
function semanas(p, donde) {
  exige(p.semanas?.length && p.semanas.every((s) => esFecha(s.fecha) && s.fecha > p.corte && ordenados(BANDAS.map((k) => s[k])) && num(s.base)), 'K7', `${donde} trae una semana ya pasada, sin referencia o con sus rangos en desorden`);
  exige(p.semanas.every((s, i) => i === 0 || p.semanas[i - 1].fecha < s.fecha), 'K7', `${donde} repite o desordena semanas`);
  exige(p.semanas.every((s) => Object.values(s.pasa ?? {}).every((v) => num(v) && v >= 0 && v <= 1)), 'K7', `${donde} trae una probabilidad que no está entre 0 y 1`);
}
/** ``rivales``: cuánto menos falla que cada pronóstico simple, no solo que el elegido de antemano. */
const ganaATodos = ({ rivales = [], usa }) => [...RIVALES, ...(usa.length ? [SIN_OTROS] : [])].every((m) => rivales.some((r) => r.modelo === m)) && rivales.every((r) => r.mejora > 0);
/** ``emergencia``: lo mismo, solo en las semanas de ahora. Son pocas para aprobar y alcanzan para frenar. */
const frenado = (x) => !(x?.origenes > 0 && x.mejora >= FRENO && x.ls95 >= 0);
/** El examen de todos los alimentos juntos, que corre una sola vez quien valida: sin él, ningún modelo se publica. Vale para el modelo examinado. */
const aprobo = (x, modelo) => x?.modelo === modelo && x.origenes >= ORIGENES && x.mejora >= MEJORA && x.li95 > 0 && dentro(x.cobertura80, JUNTO) && ganaATodos(x) && !frenado(x.emergencia);
/** Con qué gana cada pronóstico su lugar. El simple (repetir el último precio) no presume de mejora: solo de que su margen es cierto. */
const enFinDeAnio = (corte) => { const lunes = new Date(Date.parse(corte) + 864e5).toISOString().slice(5, 10); return lunes >= '11-29' || lunes <= '01-23'; };
const malasSemanas = (a, corte) => a.crisis?.cobertura80 >= CRISIS && a.crisis.episodios > 0 && (!enFinDeAnio(corte) || a.finDeAnio?.cobertura80 >= FIN_DE_ANIO);
const margen = (a, corte) => a.origenes >= ORIGENES && dentro(a.cobertura80, SOLO) && malasSemanas(a, corte);
/** Un alimento que se mueve mucho tiene otro rango, más ancho, con su propio examen: solo de semanas agitadas, de muchos alimentos juntos. Por eso pide
 *  menos casos, y no pide aparte las semanas de crisis. ``movido``: cuántas veces la mitad de su rango de una semana cambió, en promedio, en las últimas cuatro. */
const MOVIDO = 1.6, DEMASIADO = 2.5, AGITADAS = 20;
const margenAncho = (a) => a.origenes >= AGITADAS && dentro(a.cobertura80, JUNTO);
const anchoQueToca = (p) => num(p.movido) && p.movido >= 0 && p.movido <= DEMASIADO && (p.movido > MOVIDO) === (p.rangoAncho === true);
const GANA = { simple: (p) => (p.rangoAncho ? margenAncho(p.acierto) : margen(p.acierto, p.corte)), modelo: (p, examen) => margen(p.acierto, p.corte) && p.acierto.mejora > 0 && aprobo(examen, p.modelo) };
/** Cómo le fue en las últimas semanas, de ese alimento: un margen cierto en dos años puede estar fallando justo ahora, y eso no se calla. */
const diceAhora = (a) => esFecha(a.ahora?.desde) && a.ahora.casos > 0 && num(a.ahora.cobertura80);
/** Si el alimento viene subiendo y ahí su rango de 80 % contuvo menos de lo pedido, viene cuánto: es lo que la pantalla dice en vez de «8 de cada 10». */
const SUBIENDO = 'cobertura80,de,a,casos,episodios,desde,hasta', EPISODIOS = 8;
const diceSubiendo = ({ subiendo: s }) => s === undefined || (Object.keys(s ?? {}).join() === SUBIENDO && [s.de, s.cobertura80, s.a].every(num) && ordenados([0, s.de, s.cobertura80, s.a, 100])
  && s.cobertura80 < JUNTO[0] && s.casos >= s.episodios && s.episodios >= EPISODIOS && esFecha(s.desde) && esFecha(s.hasta) && s.desde < s.hasta);
const conRangos = (l) => Array.isArray(l) && l.includes(80) && unicos(l) && l.every((n) => RANGOS.includes(n));
/** El examen que le toca: el de su pregunta, precio o abasto. */
const suGrupo = (p, doc) => doc.nodos.find((n) => n.id === p.nodo)?.grupo;
const suExamen = (p, doc) => doc.examen?.[suGrupo(p, doc)];
/** A las toneladas el examen no les encontró un tramo que pida freno: no dicen cuánto se movieron. Un precio lo dice siempre. */
const noSeFrena = (p, doc) => suGrupo(p, doc) === 'abasto' && p.movido === undefined && p.rangoAncho === undefined;
function publicable(p, doc, donde) {
  exige(GANA[p.clase](p, suExamen(p, doc)) && firmado(p), 'K7', `${donde} se da por publicable sin haber ganado su prueba o sin firma`);
  exige(noSeFrena(p, doc) || anchoQueToca(p), 'K7', `${donde} no lleva el rango que le toca a un alimento que se movió ${p.movido} veces la mitad de su rango`);
  exige(p.rangoAncho || diceAhora(p.acierto), 'K7', `${donde} no dice cómo le fue en las últimas semanas`);
  exige(diceSubiendo(p.acierto), 'K7', `${donde} dice que viene subiendo sin decir cuánto contuvo su rango, en cuántos casos y desde cuándo, o donde cumple como siempre`);
  exige(conRangos(p.rangos), 'K7', `${donde} no dice cuáles de sus rangos (${RANGOS.join(', ')}) pasaron su prueba`);
}
export function pronostico(p, nodos, doc) {
  const donde = `el pronóstico de «${p.nodo}»`;
  exige(nodos.has(p.nodo) && esFecha(p.corte) && p.modelo && Object.hasOwn(GANA, p.clase), 'K7', `${donde} no dice de qué, desde cuándo o con qué modelo`);
  exige(p.corte <= doc.datosHasta && p.semanas?.at(-1)?.fecha > doc.datosHasta, 'K7', `${donde} se hizo con datos hasta el ${p.corte}, y los de la página llegan al ${doc.datosHasta}`);
  exige(p.acierto && ['origenes', 'mejora', 'li95', 'ls95', 'cobertura80'].every((k) => num(p.acierto[k])), 'K7', `${donde} no dice cuánto acertó`);
  semanas(p, donde);
  exige(p.publicable === false ? Boolean(p.motivo) : p.publicable === true, 'K7', `${donde} no dice si se puede publicar, o por qué no`);
  if (p.publicable) publicable(p, doc, donde);
}
/** Lo último que se sabe de un nodo: su último día suelto si es un precio; si no, su última semana con dato. */
const loUltimo = (n) => (n.reciente ? [n.reciente.fecha, n.reciente.indice] : n.serie.findLast(([, v]) => v !== null) ?? ['', null]);

/** Lo que ya pasó después de hacerse un pronóstico va a su lado, también cuando lo desmiente; y el desmentido ya no se publica. */
export function yaPaso(p, doc) {
  const donde = `el pronóstico de «${p.nodo}»`, n = doc.nodos.find((x) => x.id === p.nodo), [fecha, valor] = loUltimo(n);
  exige(!p.publicable || !['precio', 'consumo'].includes(n.grupo) || n.reciente, 'K7', `${donde} es de un precio que no trae su último día: no se sabe si ya lo desmintió`);
  if (fecha <= p.corte) return;
  const s = p.semanas.find((x) => x.fecha >= fecha) ?? p.semanas.at(-1);
  exige(p.paso?.fecha === fecha && p.paso.valor === valor, 'K7', `${donde} es del ${p.corte} y calla lo que pasó el ${fecha}`);
  // ``dentro`` habla del rango que se dibuja; salirse del de 90 es lo que lo desmiente.
  exige(p.paso.dentro === dentro(valor, [s.p10, s.p90]) && p.paso.dentro90 === dentro(valor, [s.p05, s.p95]), 'K7', `${donde} no dice bien si lo que pasó quedó dentro de su rango`);
  exige(p.paso.dentro90 || !p.publicable, 'K7', `${donde} ya se salió de su rango y se da por publicable`);
}
