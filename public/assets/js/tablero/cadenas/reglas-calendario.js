// K24: lo que se siembra y se cosecha este año, según cuánto dure El Niño.
import { dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados, unicos, VIEJO } from './reglas-base.js';

/** Los tres caminos, en este orden: primero lo que espera el ENFEN. Ninguno lleva una probabilidad; la que hay es la del ENFEN y va en ``duracion``. */
const CAMINOS = ['1998', '1983', 'largo'], DOCE = Array.from({ length: 12 }, (_, i) => i), MES = /^\d{4}-(0[1-9]|1[0-2])$/;
/** Una décima redondeada en cada parte, y una unidad en cada cien. */
const MEDIA = 0.051, UNO = 0.51, TODO = 100;
const deTres = (l, mira) => l?.length === CAMINOS.length && l.every(mira);
const entero = (v, tope = TODO) => Number.isInteger(v) && v >= 0 && v <= tope;
const deAlguien = (f) => Boolean(f?.institucion) && enlaceWeb(f.url);
const meses = (a, b) => 12 * (b.slice(0, 4) - a.slice(0, 4)) + Number(b.slice(5, 7)) - a.slice(5, 7);

const esCuenta = (x) => x.evidencia === 'cuenta' && firmado(x) && deAlguien(x.fuente) && deAlguien(x.estimada) && Boolean(x.riesgo) && ['siembra', 'flor'].includes(x.de);
const esDeHoy = (x, doc) => esFecha(x.hasta) && x.hasta <= enLima(doc.generado) && dias(x.hasta, doc.datosHasta) <= VIEJO && meses(`${x.ano}-01`, x.hasta) >= -1 && meses(`${x.ano}-12`, x.hasta) <= 0;

/** ``sobre``: °C sobre lo usual por mes. Un mes que no se sabe no se sabe en ninguno de los tres. */
const esSobre = (s) => deTres(s, (c) => c.length === DOCE.length && c.every((v) => v === null || num(v))) && DOCE.every((m) => s.every((c) => (c[m] === null) === (s[0][m] === null)));
const esLugar = (l) => /^\d{4}$/.test(l.lugar) && Boolean(l.nombre) && l.manda >= 0 && l.pasa.every((c) => CAMINOS.includes(c)) && unicos(l.pasa);
const suman = ({ lugares, otros }) => otros >= 0 && Math.abs(lugares.reduce((s, l) => s + l.manda, otros) - TODO) <= MEDIA * (lugares.length + 1);

/** Lo que pasa su límite sale de esa siembra: no puede ser más de lo que ella manda ese mes. */
const cabe = (v, s) => entero(v) && v <= (TODO * (s.parte + MEDIA)) / (s.mes - MEDIA) + UNO;
/** Solo lo que tiene una pérdida probada dice cuánto se pierde, y el rango va de menos a más. */
const esPerdida = (d, conPerdida) => (conPerdida ? ordenados([d.mas, d.menos, 0]) && d.mas >= -TODO : d.menos === undefined);
const sonDa = (s, conPerdida) => deTres(s.da, (d) => d === null) || deTres(s.da, (d) => d !== null && cabe(d.pasa, s) && esPerdida(d, conPerdida));
const enOrden = (s) => [s.siembra, s.cosecha, ...(s.riesgo ?? [])].every((m) => MES.test(m)) && s.riesgo.length === 2 && ordenados([0, meses(s.siembra, s.riesgo[0]), meses(s.siembra, s.riesgo[1]), meses(s.siembra, s.cosecha)]);
/** Lo que ya pasó es igual en los tres caminos, y no se cuenta como algo que se espera. */
const iguales = (da) => da.every((d) => JSON.stringify(d) === JSON.stringify(da[0]));
const cuadraDecidida = (s, hasta) => typeof s.decidida === 'boolean' && (!s.decidida || (s.riesgo[1] <= hasta.slice(0, 7) && s.da[0] !== null && iguales(s.da)));
const esSiembra = (s, x) => enOrden(s) && s.parte > 0 && s.mes >= s.parte - MEDIA && cabe(s.siempre, s) && cuadraDecidida(s, x.hasta);
const mismaEspera = (l) => new Set(l.map((s) => meses(s.siembra, s.cosecha))).size === 1;

/** ``total``: lo que falta decidir de las cosechas de este año, de más sobre un año usual. */
const delAno = (x) => x.siembras.filter((s) => !s.decidida && s.da[0] !== null && s.cosecha.startsWith(`${x.ano}`));
const sumaDe = (x, i) => delAno(x).reduce((t, s) => t + ((s.da[i].pasa - s.siempre) * s.mes) / TODO, 0);
const cuadraTotal = (x) => deTres(x.total, Number.isInteger) && x.total.every((v, i) => Math.abs(v - sumaDe(x, i)) <= UNO + MEDIA * delAno(x).length);

/** ``lima``: lo que esos lugares dejarían de mandar; ``null`` si ninguno pierde nada. El tope no es un camino: se dice aparte, y diciendo que ningún pronóstico lo da. */
const esRango = (v) => v?.length === 2 && v.every((n) => entero(n)) && ordenados(v);
const esTope = ({ tope, da }) => tope === undefined || (esRango(tope.da) && da.every((v) => v === null || v[1] <= tope.da[1]) && /ningún pronóstico/u.test(tope.frase ?? '') && tope.frase.includes(`de ${tope.da[0]} a ${tope.da[1]} de cada 100 kg`));
const esLima = (l, x) => l === undefined || (l.meses?.every((m) => MES.test(m) && m.startsWith(`${x.ano}`)) && deTres(l.da, (v) => v === null || esRango(v)) && esTope(l));
const suLimite = (x, doc) => (doc.limites ?? []).find((l) => l.regla === x.regla);
/** Solo dice cuánto se pierde lo que en su límite trae una pérdida que se sostiene. */
const dicePerdida = (x) => x.siembras.some((s) => s.da.some((d) => d?.mas !== undefined)), puedeDecirla = (x, suyo) => !dicePerdida(x) || !suyo || Boolean(suyo.pierde);
/** La misma suma está en ``casos``: si es de los mismos meses, dice lo mismo en las dos pantallas. */
const dicenLoMismo = (x, otra) => !x.lima || !otra || otra.meses.join() !== x.lima.meses.join() || [0, 1].every((i) => JSON.stringify(x.lima.da[i]) === JSON.stringify(otra.da[i + 1]));
const esLluvia = (l) => l === undefined || (deAlguien(l.fuente) && deTres(l.caminos, (c) => c.length === DOCE.length && c.every((v) => entero(v))) && l.usual?.length === DOCE.length && l.usual.every((v) => entero(v)));
/** ``entonces``: la cosecha del país en esos dos años contra el anterior. Son dos casos: no dice por qué. */
const esAno = (a) => CAMINOS.slice(0, 2).includes(a.ano) && [1, 2].includes(a.pct?.length) && a.pct.every((v) => Number.isInteger(v) && v >= -TODO) && ordenados(a.pct);
const esEntonces = (e) => deAlguien(e?.fuente) && e.anos?.length > 0 && e.anos.every(esAno) && unicos(e.anos.map((a) => a.ano));

function alLado(x, suyo, donde) {
  exige(esLima(x.lima, x) && dicenLoMismo(x, suyo?.casos?.lima), 'K24', `${donde}: lo que faltaría en Lima no va de menos a más, pasa del tope o dice otra cosa que los tres casos`);
  exige(esEntonces(x.entonces), 'K24', `${donde}: no dice qué pasó con la cosecha de aquellos años, o de dónde sale`);
  exige(esLluvia(x.lluvia), 'K24', `${donde}: a la lluvia de aquellos años le falta un mes, un camino o su fuente`);
}

export function calendario(x, doc) {
  const donde = `el calendario de «${x.alimento}»`;
  exige(esCuenta(x), 'K24', `${donde} no dice que es una cuenta, de quién es la temperatura, qué calor mira o quién lo revisó aparte`);
  exige(esDeHoy(x, doc), 'K24', `${donde} no es de este año, o es de hace más de dos semanas`);
  exige(x.caminos?.join() === CAMINOS.join(), 'K24', `${donde}: los caminos no son los tres, con el que se espera primero`);
  exige(esSobre(x.sobre), 'K24', `${donde}: a un mes le falta su calor en un camino y en otro no`);
  exige(x.lugares.every(esLugar) && unicos(x.lugares.map((l) => l.lugar)) && suman(x), 'K24', `${donde}: lo que manda cada lugar no suma 100, o un lugar se repite`);
  exige(x.siembras.length > 0 && x.siembras.every((s) => esSiembra(s, x)) && mismaEspera(x.siembras) && unicos(x.siembras.map((s) => s.siembra)), 'K24', `${donde}: una siembra está repetida, sus meses no van en orden o da por pasado lo que falta`);
  exige(x.siembras.every((s) => sonDa(s, dicePerdida(x))) && puedeDecirla(x, suLimite(x, doc)), 'K24', `${donde}: una siembra dice que pasa más de lo que manda, o cuánto se pierde sin una pérdida probada`);
  exige(cuadraTotal(x), 'K24', `${donde}: lo de todo el año no sale de sus siembras`);
  alLado(x, suLimite(x, doc), donde);
}
