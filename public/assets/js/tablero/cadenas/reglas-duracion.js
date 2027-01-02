// K22: cuánto puede durar este El Niño frente a la costa, mes por mes, según el último informe del ENFEN.
import { CAUSA, dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';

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
/** Los dos El Niño más fuertes acaban en su último mes cálido. El tercer camino es el peor caso: no acaba, y dice de qué años se arma. */
const CALIDO = 0.5, esCalido = (v) => num(v) && v > CALIDO, doce = (l) => l?.length === 12;
const comoFue = ({ termina: t, mar }) => esMes(t) && doce(mar) && mar.every(num) && mar.findLastIndex(esCalido) + 1 === Number(t.slice(5));
/** Sigue a 1983 hasta que cambia de año: si no, sus meses no son de ninguno de los dos. */
const deDosAnos = ({ anos: [uno, otro, ...mas] = [], mar }, de1983) => uno?.ano === 1983 && mas.length === 0 && Number.isInteger(otro?.ano) && esMes(otro.desde) && otro.desde.startsWith(`${ANO}-`)
  && mar.every((v, i) => i >= Number(otro.desde.slice(5)) - 1 || v === de1983.mar[i]);
const todoElAno = (c, de1983) => c.termina === null && doce(c.mar) && c.mar.every(esCalido) && deDosAnos(c, de1983);
const tresCaminos = (l) => l?.map((c) => c.id).join() === '1998,1983,largo' && comoFue(l[0]) && comoFue(l[1]) && todoElAno(l[2], l[1]);
/** Los caminos son de un solo año. Pasado, no van: «termina en agosto» hablaría de uno que ya fue. */
const ANO = 2027;
const susCaminos = (x) => (x.meses[0].mes.slice(0, 4) > `${ANO}` ? x.caminos?.length === 0 : tresCaminos(x.caminos));
/** Lo que costó la comida el año de ese camino: es lo que pasó una vez. Sin la segunda frase, la del año que fue distinto, se lee como lo que va a pasar. */
const deDoce = (l) => doce(l) && l.every(num);
const loQueDice = ({ ano, frases: l }) => l?.length === 2 && l.every((t) => t && !CAUSA.test(t)) && l[0].startsWith(`En ${ano}, `) && !l[1].includes(`${ano}`);
const conSusMeses = ({ meses, alimentos }) => deDoce(meses) && Object.values(alimentos).every(deDoce);
const deQuien = (c) => firmado(c) && Boolean(c.usual && c.que && c.fuente?.institucion) && enlaceWeb(c.fuente.url);
/** Cuánto se cosechó ese año de lo que más se encareció, en miles de toneladas: la frase cuenta cada tramo del año contra el de antes, y dice desde cuándo ya estaba caro. Con más cosecha en el año y el precio al doble, todos preguntaban por qué. */
const CARA = 25, ALGO = 10, NO_LO_EXPLICA = / no lo explica:/u, cambio = ([antes, ese]) => Math.round((ese / antes - 1) * 100), enPct = (v) => `${Math.abs(v)} % ${v > 0 ? 'más' : 'menos'}`;
const susTramos = ({ dice, miles: { ano = [1, 0], ...tramos } = {} }) => cambio(ano) > 0 && cambio(ano) < ALGO && dice.includes('algo más') && dice.match(/\d+ %/gu)?.length === Object.keys(tramos).length && Object.keys(tramos).length > 1 && Object.entries(tramos).every(([k, v]) => dice.includes(`de ${k}, ${enPct(cambio(v))}`));
const desdeCuando = ({ dice }, precios) => new RegExp(`cara desde ${MES[precios.findIndex((v) => v >= CARA)]}\\.$`, 'u').test(dice);
const suCosecha = ({ cosecha: c, alimentos, ano }) => c === undefined || (firmado(c) && enlaceWeb(c.fuente?.url) && c.dice.startsWith(`En ${ano} `) && NO_LO_EXPLICA.test(c.dice) && !CAUSA.test(c.dice.replace(NO_LO_EXPLICA, '')) && susTramos(c) && desdeCuando(c, alimentos[c.alimento]));
const loCaro = ({ caro: c, id }) => c === undefined || (`${c.ano}` === id && deQuien(c) && conSusMeses(c) && loQueDice(c) && suCosecha(c));
/** Los meses cálidos seguidos se cuentan de su primer mes, y cada caso dice el mes en que acaba: una cifra suelta no se puede comprobar. */
const van = (c, caso) => esMes(caso?.mes) && caso.meses === cuenta(caso.mes) - cuenta(c.desde) + 1;
/** Van todos los meses que nombra el ENFEN, o ninguno: con uno solo de los dos, la comparación con los más largos sale distinta. */
const losDelEnfen = (l, termina) => Array.isArray(l) && (l.length === 0 || l.map((x) => x.mes).join() === [...new Set(termina)].join());
const suFin = ({ siAcaba: l, siSigue: s, hasta }, termina) => losDelEnfen(l, termina) && (!s || (s.mes === `${ANO}-12` && s.mes > (l.at(-1)?.mes ?? hasta)));
const casos = (c) => [{ mes: c.hasta, meses: c.meses }, ...c.siAcaba, c.siSigue].filter(Boolean);
/** «Ninguno duró tanto» con 18 o 19 meses depende de desde cuánto se llama cálido. */
const SIN_DUDA = 20, sinExagerar = (c) => !/ninguno|más que|récord/i.test(c.dice) || casos(c).some((x) => x.meses >= SIN_DUDA);
const dicho = (c) => [...casos(c).map((x) => x.meses), c.masLargos?.meses].every((n) => Number.isInteger(n) && new RegExp(`(^|\\D)${n}(\\D|$)`).test(c.dice));
/** Ninguna cifra que no sea de sus casos, aparte de los años, y nada «llegará» ni «durará»: es lo que pasaría si. */
const FIRME = /\p{L}rán?(?!\p{L})/u, esAno = (n) => n >= 1950 && n <= ANO;
const soloLasSuyas = (c) => c.dice.match(/\d+/gu).map(Number).every((n) => esAno(n) || n === c.masLargos.meses || casos(c).some((x) => x.meses === n)) && !FIRME.test(c.dice);
const yaMedidos = (c, hoy) => esMes(c.desde) && c.umbral === CALIDO && c.hasta < hoy.slice(0, 7);
const suFrase = (c) => dicho(c) && soloLasSuyas(c) && sinExagerar(c) && firmado(c) && enlaceWeb(c.fuente?.url);
const losCalidos = (c, termina, hoy) => c === undefined || (yaMedidos(c, hoy) && suFin(c, termina) && casos(c).every((x) => van(c, x)) && suFrase(c));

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
  exige(susCaminos(x), 'K22', `${donde}: los caminos no son 1998, 1983 y todo el año, cada uno con el mar de sus doce meses, o son de un año que ya pasó`);
  exige(x.caminos.every(loCaro), 'K22', `${donde}: lo que costó la comida en ese año va sin firma, sin sus doce meses o sin la frase del año que fue distinto`);
  exige(losCalidos(x.calido, x.termina, hoy), 'K22', `${donde}: los meses cálidos seguidos van sin firma, no suman desde su primer mes, acaban en otros meses que los del ENFEN, o dicen «ninguno duró tanto» con menos de ${SIN_DUDA}`);
}
