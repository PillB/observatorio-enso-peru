// K1 y K2: la portada del documento, y cada cosa que se mide.
import { dias, enlaceWeb, esFecha, ESQUEMA, exige, GRUPOS, num, ordenados } from './reglas-base.js';

/** Un examen por pregunta: aprobar en precios no dice nada de las toneladas. */
const EXAMINA = ['precio', 'abasto', 'consumo'];
const esExamen = (x) => Boolean(x?.modelo) && Array.isArray(x.usa) && ordenados([x.li95, x.mejora, x.ls95]);
export function portada(doc) {
  exige(doc?.schema === ESQUEMA, 'K1', `se esperaba ${ESQUEMA} y llegó «${doc?.schema}»`);
  exige(typeof doc.demo === 'boolean', 'K1', 'no dice si sus cifras son de ejemplo (demo)');
  exige(esFecha(doc.datosHasta) && !Number.isNaN(Date.parse(doc.generado)), 'K1', 'no dice cuándo se hizo o hasta qué día llegan sus datos');
  exige(doc.examen === null || EXAMINA.every((g) => doc.examen?.[g] === null || esExamen(doc.examen?.[g])), 'K1', 'no trae el examen de los precios al por mayor, de las toneladas y de los precios al consumidor, ni dice con null que no hubo');
  for (const l of ['nodos', 'origenes', 'caminos', 'enlaces', 'juntos', 'aportes', 'pronosticos', 'respuestas']) exige(Array.isArray(doc[l]), 'K1', `falta la lista «${l}»`);
}
/** ``reciente`` es el último día suelto, que puede ir después de la última semana entera. Es de una variedad con nombre, y trae al lado el índice que se pronostica. */
const esDia = (x) => num(x?.valor) && esFecha(x.fecha);
const esPrecio = (x) => esDia(x) && x.valor > 0;
const conNormal = (r) => !r.normal || (r.normal.valor > 0 && Boolean(r.normal.como));
/** La semana termina en domingo y ese día no hay precio: el último puede ser de dentro de ella, y no de antes. */
const esReciente = (r, semana) => esPrecio(r) && esPrecio(r.antes) && r.antes.fecha < r.fecha && dias(r.fecha, semana) < 7 && r.indice > 0 && Boolean(r.variedad) && conNormal(r);
/** Del primero al último de los años con que se compara. */
const esAnos = (a) => a === undefined || (a.length === 2 && a.every(Number.isInteger) && a[0] < a[1]);
/** Sin valor, con su motivo; y de qué semana es, también el hueco. Solo lo que no tiene historia no tiene fecha. */
const conMotivo = ({ valor, motivo }) => (valor === null ? Boolean(motivo) : num(valor));
const esHoy = ({ hoy, serie: l }) => Boolean(hoy) && conMotivo(hoy) && (esFecha(hoy.fecha) || l?.length === 0);

/** Una lectura sin valor se dice con null y su motivo; nunca con 0. */
function lectura(n) {
  exige(!n.reciente || esReciente(n.reciente, n.hoy?.fecha), 'K2', `el último día de «${n.id}» es anterior a su semana, o no dice cuánto, cuándo, de qué variedad o cómo se calculó lo usual`);
  exige(esHoy(n), 'K2', `«${n.id}» no trae su valor con fecha, ni dice por qué falta`);
  exige(!n.normal || (num(n.normal.valor) && n.normal.como && esAnos(n.normal.anos)), 'K2', `lo usual de «${n.id}» no dice cómo se calculó`);
}
function serie(n, hasta) {
  exige(Array.isArray(n.serie) && n.serie.every(([f, v]) => esFecha(f) && (v === null || num(v))), 'K2', `la serie de «${n.id}» trae una fecha o un valor que no se lee`);
  exige(n.serie.every(([f], i) => i === 0 || n.serie[i - 1][0] < f), 'K2', `la serie de «${n.id}» repite o desordena fechas`);
  exige(n.serie.every(([f]) => f <= hasta), 'K2', `la serie de «${n.id}» trae días posteriores al ${hasta}, cuando se hizo el documento`);
}

/** ``usuales``: lo usual de cada semana, al lado de la serie; ``usualesQueVienen``: lo de las cuatro que siguen, al lado del pronóstico. ``sueltos``: los días después de la última semana entera, cada uno con lo menos y lo más que trajo
 *  ese mismo día en las cinco semanas anteriores. */
function alLado(n) {
  const fechas = new Set(n.serie.map(([f]) => f)), ultima = n.serie.at(-1)?.[0] ?? '';
  exige((n.usuales ?? []).every(([f, v]) => fechas.has(f) && (v === null || num(v))), 'K2', `lo usual de «${n.id}» trae una semana que su serie no tiene`);
  exige([n, n.reciente].every((x) => (x?.usualesQueVienen ?? []).every(([f, v], k) => esFecha(f) && dias(ultima, f) === 7 * (k + 1) && (v === null || num(v)))), 'K2', `lo usual de las semanas que vienen de «${n.id}» no sigue a la última, una por una`);
  exige((n.sueltos ?? []).every((d) => esDia(d) && d.fecha > ultima && ordenados([0, d.desde, d.hasta])), 'K2', `los días sueltos de «${n.id}» no siguen a su última semana, o no dicen con qué se comparan`);
}
/** ``suele``: entre cuántas veces y cuántas veces lo usual queda un precio en 8 de cada 10 semanas corrientes; null, si no hay con qué decirlo. */
const esRango = (r) => r === null || (r.length === 2 && ordenados(r) && r[0] > 0);
const esSuele = ({ suele: r, grupo }) => r === undefined || (['precio', 'consumo'].includes(grupo) && esRango(r));
/** ``visitas``: los precios de una misma variedad al por mayor y en el puesto, día por día. */
const diaADia = (l, hasta) => Array.isArray(l) && l.every(([f, v], i) => esFecha(f) && f <= hasta && v > 0 && (i === 0 || l[i - 1][0] < f));
const esVisitas = (n, hasta) => n.visitas === undefined || (n.grupo === 'consumo' && Boolean(n.visitas.variedad) && diaADia(n.visitas.mayor, hasta) && diaADia(n.visitas.puesto, hasta));
/** Sin ningún dato no hay fuente que nombrar; con uno solo, sí. */
const sinNada = (n) => n.fuente === null && n.hoy?.valor === null && n.serie?.length === 0;
const conFuente = (n) => Boolean(n.fuente?.institucion) && enlaceWeb(n.fuente.url) && num(n.maxDias);
export function nodo(n, hasta) {
  exige(n.id && n.nombre && n.unidad && n.lugar && GRUPOS.includes(n.grupo), 'K2', `«${n.id}» vino sin nombre, unidad, lugar o grupo`);
  exige(sinNada(n) || conFuente(n), 'K2', `«${n.id}» no dice su fuente, su enlace o cuándo vence`);
  lectura(n);
  serie(n, hasta);
  alLado(n);
  exige(esSuele(n), 'K2', `«${n.id}» no dice bien entre cuántas veces lo usual suele quedar, o no es un precio`);
  exige(esVisitas(n, hasta), 'K2', `los precios día por día de «${n.id}» no dicen de qué variedad son, vienen en desorden o no son de un puesto`);
}
