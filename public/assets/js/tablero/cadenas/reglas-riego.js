// K20: el canal que riega una parte de un alimento, cuando pasa más de una semana casi sin agua.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';

/** Un hecho: cuánto lleva, cuánto suele llevar en estas semanas y desde cuándo casi nada. No habla del precio, que en los cortes de antes no se movió con él, y por qué se cortó solo lo
 *  dice con sus fuentes. Las dos frases van juntas: sin la lluvia de esas semanas y sin quién riega de otro lado, se leería que al alimento le falta agua. */
const SEMANA = 7, VENCE = 7, CON_ANOS = 8;
const PRECIO = /preci|cuesta|cost[óo]|\bsol(es)?\b|car[oa]s?\b|barat/iu, DE_OTRA = /riega de otra/u, MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'];
const enFrase = (f) => `${Number(f.slice(8))} de ${MES[Number(f.slice(5, 7)) - 1]}`;
/** Sin repetir el mes si es el de la fecha de al lado. */
const sinMes = (f, otra) => (f.slice(0, 7) === otra.slice(0, 7) ? String(Number(f.slice(8))) : enFrase(f));
/** Un día por fila y sin saltos: el que no se midió va sin cifra, y no en cero. */
const diaPorDia = (l, hoy) => l?.length > SEMANA && l.every(([f, v], i) => esFecha(f) && (v === null || (num(v) && v >= 0)) && (i === 0 || dias(l[i - 1][0], f) === 1)) && l.at(-1)[0] === hoy.fecha && Math.abs(l.at(-1)[1] - hoy.valor) < 0.01;
/** Desde ese día no volvió a pasar de la raya, y el último medido antes sí. */
const desdeEseDia = ({ serie, bajo, hoy }) => {
  const antes = serie.filter(([f, v]) => f < bajo.desde && v !== null).at(-1), corte = serie.filter(([f, v]) => f >= bajo.desde && v !== null);
  return antes?.[1] >= bajo.de && corte[0]?.[0] === bajo.desde && corte.every(([, v]) => v < bajo.de) && bajo.dias === dias(bajo.desde, hoy.fecha) + 1 && bajo.dias > SEMANA;
};
const esBanda = ([f, de, a]) => esFecha(f) && ordenados([0, de, a]);
/** Lo usual es de estas semanas, y la última banda que se dibuja es esa misma. */
const conLoUsual = ({ normal: n, usuales: l, bajo, hoy }) => n?.anos >= CON_ANOS && n.dentro === n.anos - 2 && ordenados([bajo.de, n.desde, n.hasta]) && n.desde > bajo.de
  && l?.length > 0 && l.every(esBanda) && l.at(-1).join() === [hoy.fecha, n.desde, n.hasta].join();
const cifra = (t) => Number(t?.replace(',', '.')), cerca = (a, b, cuanto) => Math.abs(a - b) <= cuanto;
/** Las cifras de la frase son las de al lado, y la causa, la que trae sus fuentes. */
const diceLoMismo = ({ frases: { lleva }, hoy, bajo, normal: n, causa }) => {
  const [, cuanto, dia, raya, desde, que] = /llevó (\d+,\d) m³\/s el (.+?), y menos de (\d+) desde el (.+?)(?:: (.+?))?\. En estas/u.exec(lleva) ?? [], [, dentro, anos, de, a] = /en (\d+) de los (\d+) años anteriores, llevó de (\d+) a (\d+)\.$/u.exec(lleva) ?? [];
  return [[cuanto, hoy.valor, 0.1], [raya, bajo.de, 0], [dentro, n.dentro, 0], [anos, n.anos, 0], [de, n.desde, 0.5], [a, n.hasta, 0.5]].every(([t, v, x]) => cerca(cifra(t), v, x))
    && dia === enFrase(hoy.fecha) && desde === sinMes(bajo.desde, hoy.fecha) && que === causa?.que;
};
const conFuentes = (l) => l?.length > 0 && l.every((f) => f.institucion && enlaceWeb(f.url) && esFecha(f.fecha));
const conCausa = ({ causa }) => causa === null || (Boolean(causa?.que) && conFuentes(causa.fuentes));
/** Semanas enteras, desde la del primer día del corte: la lluvia de antes no dice si en esos días hizo falta el canal. */
const enSemanas = ({ desde, hasta }, corte, hoy) => dias(desde, corte) >= 0 && dias(desde, corte) < 7 && dias(desde, hasta) % 7 === 6 && hasta < hoy;
const conLluvia = ({ lluvia: l, bajo }, hoy) => l?.mm >= 0 && enSemanas(l, bajo.desde, hoy) && Boolean(l.fuente?.institucion) && enlaceWeb(l.fuente.url);
const diceLaLluvia = ({ frases: { riega }, lluvia: l }) => {
  const [, desde, hasta, mm] = /donde del (.+?) al (.+?) (?:llovieron cerca de (\d+) mm|casi no llovió)\./u.exec(riega) ?? [];
  return desde === sinMes(l.desde, l.hasta) && hasta === enFrase(l.hasta) && (mm === undefined ? l.mm < 10 : cerca(Number(mm), l.mm, 5));
};
const conFirmaYFuente = (x) => x.evidencia === 'cuenta' && firmado(x) && x.alimento && x.unidad && x.fuente?.institucion && enlaceWeb(x.fuente.url);
const hastaLoMedido = (x, hoy) => esFecha(x.hoy?.fecha) && x.hoy.fecha <= hoy && diaPorDia(x.serie, x.hoy);
const lasDos = ({ frases: f }) => typeof f?.lleva === 'string' && DE_OTRA.test(f.riega ?? '');

export function riego(x, doc) {
  const donde = `el canal «${x.id}»`, hoy = enLima(doc.generado);
  exige(conFirmaYFuente(x), 'K20', `${donde} no dice que es una cuenta, de qué alimento, quién lo mide o quién la revisó aparte`);
  exige(hastaLoMedido(x, hoy), 'K20', `${donde} no trae sus días uno por uno hasta el último medido`);
  exige(dias(x.hoy.fecha, x.vence) <= VENCE && hoy <= x.vence, 'K20', `${donde} ya venció, o vale más de ${VENCE} días desde lo último medido`);
  exige(x.bajo?.de > 0 && desdeEseDia(x), 'K20', `${donde} no lleva más de una semana por debajo de la raya, o no desde el día que dice`);
  exige(conLoUsual(x), 'K20', `${donde} no dice cuánto lleva otros años en estas semanas, o suele llevar así de poco`);
  exige(lasDos(x), 'K20', `${donde} trae una frase sin la otra: falta cuánto lleva, o quién riega de otro lado`);
  exige(conLluvia(x, hoy) && diceLaLluvia(x), 'K20', `${donde} no dice cuánto llovió ahí desde la semana del corte: «${x.frases.riega}»`);
  exige(conCausa(x), 'K20', `${donde} dice por qué se cortó y no quién lo cuenta`);
  exige(diceLoMismo(x), 'K20', `${donde}: la frase no dice las cifras de al lado: «${x.frases.lleva}»`);
  exige(Object.values(x.frases).every((t) => !CAUSA.test(t) && !PRECIO.test(t)), 'K20', `${donde}: una frase dice que una cosa sube o baja por otra, o habla del precio`);
}
