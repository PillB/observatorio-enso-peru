// K18: el canal que riega una parte de un alimento, cuando pasa más de una semana casi sin agua.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';

/** Un hecho: cuánto lleva, cuánto suele llevar en estas semanas y desde cuándo casi nada. No dice por qué ni habla del precio, que en los cortes de antes no se movió con él.
 *  Las dos frases van juntas: sin la que dice quién riega de otro lado, se leería que todo el alimento se quedó sin agua. */
const SEMANA = 7, VENCE = 7, CON_ANOS = 8;
const PRECIO = /preci|cuesta|cost[óo]|\bsol(es)?\b|car[oa]s?\b|barat/iu, DE_OTRA = /riega de otra/u, MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'];
const enFrase = (f) => `${Number(f.slice(8))} de ${MES[Number(f.slice(5, 7)) - 1]}`;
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
/** Las cifras de la frase son las de al lado. */
const diceLoMismo = ({ frases: { lleva }, hoy, bajo, normal: n }) => {
  const [, cuanto, raya] = /llevó (\d+,\d) m³\/s el .* y menos de (\d+) desde/u.exec(lleva) ?? [], [, dentro, anos, de, a] = /en (\d+) de los (\d+) años anteriores, llevó de (\d+) a (\d+)\./u.exec(lleva) ?? [];
  return [[cuanto, hoy.valor, 0.1], [raya, bajo.de, 0], [dentro, n.dentro, 0], [anos, n.anos, 0], [de, n.desde, 0.5], [a, n.hasta, 0.5]].every(([t, v, x]) => cerca(cifra(t), v, x))
    && [hoy.fecha, bajo.desde].every((f) => lleva.includes(`el ${enFrase(f)}`));
};
const conFirmaYFuente = (x) => x.evidencia === 'cuenta' && firmado(x) && x.alimento && x.unidad && x.fuente?.institucion && enlaceWeb(x.fuente.url);
const hastaLoMedido = (x, hoy) => esFecha(x.hoy?.fecha) && x.hoy.fecha <= hoy && diaPorDia(x.serie, x.hoy);
const lasDos = ({ frases: f }) => typeof f?.lleva === 'string' && DE_OTRA.test(f.riega ?? '');

export function riego(x, doc) {
  const donde = `el canal «${x.id}»`, hoy = enLima(doc.generado);
  exige(conFirmaYFuente(x), 'K18', `${donde} no dice que es una cuenta, de qué alimento, quién lo mide o quién la revisó aparte`);
  exige(hastaLoMedido(x, hoy), 'K18', `${donde} no trae sus días uno por uno hasta el último medido`);
  exige(dias(x.hoy.fecha, x.vence) <= VENCE && hoy <= x.vence, 'K18', `${donde} ya venció, o vale más de ${VENCE} días desde lo último medido`);
  exige(x.bajo?.de > 0 && desdeEseDia(x), 'K18', `${donde} no lleva más de una semana por debajo de la raya, o no desde el día que dice`);
  exige(conLoUsual(x), 'K18', `${donde} no dice cuánto lleva otros años en estas semanas, o suele llevar así de poco`);
  exige(lasDos(x), 'K18', `${donde} trae una frase sin la otra: falta cuánto lleva, o quién riega de otro lado`);
  exige(diceLoMismo(x), 'K18', `${donde}: la frase no dice las cifras de al lado: «${x.frases.lleva}»`);
  exige(Object.values(x.frases).every((t) => !CAUSA.test(t) && !PRECIO.test(t)), 'K18', `${donde}: una frase cuenta una causa o habla del precio`);
}
