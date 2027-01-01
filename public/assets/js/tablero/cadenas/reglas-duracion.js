// K22: cuánto puede durar este El Niño frente a la costa, mes por mes, según el último informe del ENFEN.
import { dias, enlaceWeb, enLima, esFecha, exige, num, ordenados } from './reglas-base.js';

/** Cinco semanas: el ENFEN saca unos dos informes al mes. El mes redondeado de ocho intensidades puede sumar 99 o 101, y alguna vez 98 o 102. */
const VENCE = 35, REDONDEO = 2, INTENSIDADES = ['extraordinaria', 'fuerte', 'moderada', 'debil', 'neutra', 'fria'];
const MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'se[pt]*iembre', 'octubre', 'noviembre', 'diciembre'];
const esMes = (m) => /^20\d\d-(0[1-9]|1[0-2])$/.test(m ?? ''), cuenta = (m) => 12 * Number(m.slice(0, 4)) + Number(m.slice(5));
const esParte = (v) => Number.isInteger(v) && v >= 0 && v <= 100;
const suma = (m) => INTENSIDADES.reduce((s, k) => s + m[k], 0);
/** La tabla del Pacífico central viene al lado, en la misma página, y se enfría meses antes: en el lugar de la de la costa, El Niño costero parecería más corto. */
const deLaCosta = (x) => x.id === 'costa' && x.indice === 'ICEN' && /1\s*\+\s*2/.test(x.titulo) && !/3[.,]4/.test(x.titulo);
const deSuInforme = (x) => Number.isInteger(x.numero) && x.pagina > 0 && Boolean(x.fuente?.institucion?.includes(`N.° ${x.numero} de `)) && enlaceWeb(x.fuente.url);
const alDia = (x, hoy) => esFecha(x.fecha) && esFecha(x.vence) && x.fecha <= hoy && hoy <= x.vence && dias(x.fecha, x.vence) <= VENCE;
const seguidos = (l) => l?.length > 0 && l.every((m, i) => esMes(m.mes) && (i === 0 || cuenta(m.mes) === cuenta(l[i - 1].mes) + 1));
/** Cuándo acaba lo dice el ENFEN con sus palabras: los dos meses, y el año del último, tienen que estar en la oración que se cita. */
const nombra = (cita, mes) => new RegExp(`${MES[Number(mes.slice(5)) - 1]}(?!\\p{L})`, 'iu').test(cita);
const acaba = ({ termina: t, comunicado: { cita } }) => t === null || (t?.length === 2 && t.every(esMes) && ordenados(t.map(cuenta)) && t.every((m) => nombra(cita, m)) && cita.includes(t[1].slice(0, 4)));
const delComunicado = (x, hoy) => /^\d{1,2}-20\d\d$/.test(x.comunicado?.numero) && esFecha(x.comunicado.fecha) && x.comunicado.fecha <= hoy && (x.proximo === null || (esFecha(x.proximo) && x.proximo > x.comunicado.fecha));
/** Los dos El Niño más fuertes acaban en su último mes cálido. El tercer camino es el peor caso: no acaba, y un mes que nadie midió va en ``null``, no en frío. */
const CALIDO = 0.5, esCalido = (v) => num(v) && v > CALIDO, doce = (l) => l?.length === 12;
const comoFue = ({ termina: t, mar }) => esMes(t) && doce(mar) && mar.every(num) && mar.findLastIndex(esCalido) + 1 === Number(t.slice(5));
const todoElAno = ({ termina: t, mar }) => t === null && doce(mar) && mar.every((v) => v === null || esCalido(v));
const tresCaminos = (l) => l?.map((c) => c.id).join() === '1998,1983,largo' && comoFue(l[0]) && comoFue(l[1]) && todoElAno(l[2]);

export function duracion(x, doc) {
  const hoy = enLima(doc.generado), donde = `cuánto dura El Niño según el informe ${x.numero}`;
  exige(deLaCosta(x), 'K22', `${donde}: la tabla no es la de la costa: «${x.titulo}»`);
  exige(deSuInforme(x), 'K22', `${donde}: no dice de qué informe y de qué página sale`);
  exige(alDia(x, hoy), 'K22', `${donde}: ya venció, o dura más de ${VENCE} días desde su último dato`);
  exige(seguidos(x.meses), 'K22', `${donde}: sus meses no van uno tras otro`);
  exige(x.meses[0].mes >= hoy.slice(0, 7), 'K22', `${donde}: trae ${x.meses[0].mes}, que ya pasó`);
  x.meses.forEach((m) => exige(INTENSIDADES.every((k) => esParte(m[k])) && Math.abs(suma(m) - 100) <= REDONDEO, 'K22', `${donde}: ${m.mes} no suma 100`));
  exige(delComunicado(x, hoy), 'K22', `${donde}: no dice de qué comunicado sale cuándo acaba, o qué día sale el que sigue`);
  exige(acaba(x), 'K22', `${donde}: cuándo acaba no es lo que dice la oración del ENFEN`);
  exige(tresCaminos(x.caminos), 'K22', `${donde}: los caminos no son 1998, 1983 y todo el año, cada uno con el mar de sus doce meses`);
}
