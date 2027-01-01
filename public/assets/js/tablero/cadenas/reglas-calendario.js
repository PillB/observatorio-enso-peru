// K24: lo que se siembra y se cosecha este año, según cuánto dure El Niño.
import { dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados, unicos, VIEJO } from './reglas-base.js';

/** Los tres caminos, en este orden: primero lo que espera el ENFEN. Ninguno lleva una probabilidad; la que hay es la del ENFEN y va en ``duracion``: sin ella no sale nada.
 *  ``FIRMADOS``: desde qué mes manda qué año en cada uno, los que firmó quien valida. 2026 repetido no es un camino. */
const CAMINOS = ['1998', '1983', 'largo'], FIRMADOS = JSON.stringify([[[1, 1998]], [[1, 1983]], [[1, 1983], [9, 2015]]]), DOCE = Array.from({ length: 12 }, (_, i) => i), MES = /^\d{4}-(0[1-9]|1[0-2])$/;
/** Una décima redondeada en cada parte, y una unidad en cada cien. */
const MEDIA = 0.051, UNO = 0.51, TODO = 100;
const deTres = (l, mira) => l?.length === CAMINOS.length && l.every(mira);
const entero = (v, tope = TODO) => Number.isInteger(v) && v >= 0 && v <= tope;
const deAlguien = (f) => Boolean(f?.institucion) && enlaceWeb(f.url);
const meses = (a, b) => 12 * (b.slice(0, 4) - a.slice(0, 4)) + Number(b.slice(5, 7)) - a.slice(5, 7);

const esCuenta = (x) => x.evidencia === 'cuenta' && firmado(x) && deAlguien(x.fuente) && deAlguien(x.estimada) && Boolean(x.riesgo) && ['siembra', 'flor'].includes(x.de);
/** El del año que viene se ve desde diciembre; el 1 de enero que sigue ya no sirve. */
const deEsteAno = (ano, hoy) => ano === Number(hoy.slice(0, 4)) || (ano === Number(hoy.slice(0, 4)) + 1 && hoy.slice(5, 7) === '12');
const esDeHoy = (x, doc) => esFecha(x.hasta) && x.hasta <= enLima(doc.generado) && dias(x.hasta, doc.datosHasta) <= VIEJO && deEsteAno(x.ano, enLima(doc.generado));

/** ``sobre``: °C sobre lo usual por mes. Un mes que no se sabe no se sabe en ninguno de los tres, y uno que ya pasó es igual en los tres. */
const yaFue = (mes, hasta) => mes < hasta.slice(0, 7);
const delMes = (x, m) => `${x.ano}-${String(m + 1).padStart(2, '0')}`;
const sinCaminosAtras = (x) => DOCE.every((m) => !yaFue(delMes(x, m), x.hasta) || x.sobre.every((c) => c[m] === x.sobre[0][m]));
const esSobre = (s) => deTres(s, (c) => c.length === DOCE.length && c.every((v) => v === null || num(v))) && DOCE.every((m) => s.every((c) => (c[m] === null) === (s[0][m] === null)));
const esLugar = (l) => /^\d{4}$/.test(l.lugar) && Boolean(l.nombre) && l.manda >= 0 && l.pasa.every((c) => CAMINOS.includes(c)) && unicos(l.pasa);
const suman = ({ lugares, otros }) => otros >= 0 && Math.abs(lugares.reduce((s, l) => s + l.manda, otros) - TODO) <= MEDIA * (lugares.length + 1);

/** Lo que pasa su límite sale de esa siembra: no puede ser más de lo que ella manda ese mes. */
const cabe = (v, s) => entero(v) && v <= (TODO * (s.parte + MEDIA)) / (s.mes - MEDIA) + UNO;
/** Solo lo que tiene una pérdida probada dice cuánto se pierde, y el rango va de menos a más. Es lo que pierden los que pasan: si no pasa nadie, no hay nada que decir. */
const esPerdida = (d, conPerdida) => (conPerdida && d.pasa > 0 ? ordenados([d.mas, d.menos, 0]) && d.mas >= -TODO : d.menos === undefined && d.mas === undefined);
const sonDa = (s, conPerdida) => deTres(s.da, (d) => d === null) || deTres(s.da, (d) => d !== null && cabe(d.pasa, s) && esPerdida(d, conPerdida));
const enOrden = (s) => [s.siembra, s.cosecha, ...(s.riesgo ?? [])].every((m) => MES.test(m)) && s.riesgo.length === 2 && ordenados([0, meses(s.siembra, s.riesgo[0]), meses(s.siembra, s.riesgo[1]), meses(s.siembra, s.cosecha)]);
/** Lo que ya pasó es igual en los tres caminos, y no se cuenta como algo que se espera. */
const iguales = (da) => da.every((d) => JSON.stringify(d) === JSON.stringify(da[0]));
const cuadraDecidida = (s, hasta) => typeof s.decidida === 'boolean' && (s.decidida || !yaFue(s.riesgo[1], hasta)) && (!s.decidida || (s.riesgo[1] <= hasta.slice(0, 7) && s.da[0] !== null && iguales(s.da)));
const esSiembra = (s, x) => enOrden(s) && s.parte > 0 && s.mes >= s.parte - MEDIA && cabe(s.siempre, s) && cuadraDecidida(s, x.hasta);
const mismaEspera = (l) => new Set(l.map((s) => meses(s.siembra, s.cosecha))).size === 1;

/** Un cero en todo el año habla de los lugares que se miran: si son los menos, se leería como que al alimento no le pasa nada. Hasta 2 puntos sobre un año usual es redondeo. */
const CASI_NADA = 2, pasaAlgo = (x) => x.siembras.some((s) => s.da.some((d) => d?.pasa > s.siempre + CASI_NADA)), hablaDeCasiTodo = (x) => pasaAlgo(x) || x.otros <= TODO / 2;
/** De enero a marzo los tres años se quedan cortos, y se dice; desde abril, ya no. */
const esPiso = (x, hoy) => (hoy <= `${x.ano}-03-31` ? /^Hasta marzo, .*1983.*1998/u.test(x.piso ?? '') : x.piso === undefined);

/** ``lima``: lo que esos lugares dejarían de mandar; ``null`` si ninguno pierde nada. El tope no es un camino: se dice aparte, y diciendo que ningún pronóstico lo da. */
const esRango = (v) => v?.length === 2 && v.every((n) => entero(n)) && ordenados(v);
const esTope = ({ tope, da }) => tope === undefined || (esRango(tope.da) && da.every((v) => v === null || v[1] <= tope.da[1]) && /ningún pronóstico/u.test(tope.frase ?? '') && tope.frase.includes(`de ${tope.da[0]} a ${tope.da[1]} de cada 100 kg`));
const esLima = (l, x) => l === undefined || (l.meses?.every((m) => MES.test(m) && m.startsWith(`${x.ano}`)) && deTres(l.da, (v) => v === null || esRango(v)) && esTope(l));
const suLimite = (x, doc) => (doc.limites ?? []).find((l) => l.regla === x.regla);
/** Solo dice cuánto se pierde lo que en su límite trae una pérdida que se sostiene. */
const dicePerdida = (x) => x.siembras.some((s) => s.da.some((d) => d?.mas !== undefined)), puedeDecirla = (x, suyo) => !dicePerdida(x) || !suyo || Boolean(suyo.pierde);
/** La misma suma está en ``casos``: si es de los mismos meses, dice lo mismo en las dos pantallas. */
const dicenLoMismo = (x, otra) => !x.lima || !otra || otra.meses.join() !== x.lima.meses.join() || [0, 1].every((i) => JSON.stringify(x.lima.da[i]) === JSON.stringify(otra.da[i + 1]));
/** La de un mes que ya pasó va en ``null``: lo que llovió entonces ya no es un camino. */
const llueve = (x) => (c) => c.length === DOCE.length && c.every((v, m) => (yaFue(delMes(x, m), x.hasta) ? v === null : entero(v)));
const esLluvia = (l, x) => l === undefined || (deAlguien(l.fuente) && l.mm > 0 && deTres(l.caminos, llueve(x)) && l.usual?.length === DOCE.length && l.usual.every((v) => entero(v)));
/** ``entonces``: la cosecha del país en esos dos años contra el anterior, y las hectáreas; en ``null`` si nadie las publicó. Son dos casos: no dice por qué. */
const esCambio = (v) => Number.isInteger(v) && v >= -TODO;
/** ``meses``, si el total del año esconde cuándo se cosechó: la frase firmada dice cada parte con la cifra que sale de sus toneladas. La del año va sin cifra si es menos de 10 %, porque con y sin un departamento dudoso salen dos.
 *  Lo que se cosechó no explica un precio él solo, y la frase lo dice. */
const LOS_MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'], ALGO = 10;
const suCambio = ({ antes, ese }) => Math.round(TODO * (ese / antes - 1)), masOMenos = (v) => (v < 0 ? 'menos' : 'más');
const esDelAno = (p) => p.de === 1 && p.a === DOCE.length;
const diceParte = (frase) => (p) => { const v = suCambio(p); return esDelAno(p) ? v !== 0 && Math.abs(v) < ALGO && frase.includes(`algo ${masOMenos(v)}`) : frase.includes(`de ${LOS_MESES[p.de - 1]} a ${LOS_MESES[p.a - 1]}, ${Math.abs(v)} % ${masOMenos(v)}`); };
const cuantasCifras = (frase) => frase.match(/\d+ %/gu)?.length ?? 0;
const esMeses = (m, a) => m === undefined || (firmado(m) && deAlguien(m.fuente) && m.da?.length > 1 && m.da.every(diceParte(m.frase)) && m.da.filter(esDelAno).some((p) => a.pct.includes(suCambio(p))) && cuantasCifras(m.frase) === m.da.length - 1 && m.frase.includes('no lo explica'));
const esAno = (a) => (a.ha === null || esCambio(a.ha)) && CAMINOS.slice(0, 2).includes(a.ano) && [1, 2].includes(a.pct?.length) && a.pct.every(esCambio) && ordenados(a.pct) && esMeses(a.meses, a);
const esEntonces = (e) => deAlguien(e?.fuente) && e.anos?.length > 0 && e.anos.every(esAno) && unicos(e.anos.map((a) => a.ano));

/** Lo que mandan esos lugares cada mes es lo que dice «De dónde llega» de los mismos meses de otros años. Una cuenta es de cuatro años y la otra de cinco: se llevan hasta 4 de cada 100.
 *  De menos puede faltar más, porque un lugar que manda en un mes y no sembró en el suyo no está en ninguna siembra; nunca más de la mitad. */
const DE_MAS = 6, SEMANAS = 4;
const usuales = (l, sonDelMes) => l.reduce((t, x) => t + sonDelMes.reduce((s, i) => s + (x.usual[i] ?? 0), 0), 0);
function cuadraMes(s, origen, suyos) {
  const sonDelMes = origen.semanas.flatMap((f, i) => (f.slice(5, 7) === s.cosecha.slice(5) ? [i] : [])), todo = usuales(origen.departamentos, sonDelMes);
  if (sonDelMes.length < SEMANAS || !todo) return true;
  const suya = (TODO * s.parte) / s.mes, alla = (TODO * usuales(origen.provincias.filter((p) => suyos.has(p.lugar)), sonDelMes)) / todo;
  return suya <= alla + DE_MAS && suya >= alla / 2;
}
const cuadraOrigen = (x, origen) => !origen || x.siembras.every((s) => cuadraMes(s, origen, new Set(x.lugares.map((l) => l.lugar))));

/** «En Lima ya estaba cara desde marzo»: el primer mes en que ese alimento costó un cuarto más que lo usual, en la tira de precios de ese mismo año. */
const CARA = 25, tiraDe = (doc, x, ano) => (doc.duracion ?? []).flatMap((t) => t.caminos).find((c) => `${c.caro?.ano}` === ano)?.caro.alimentos?.[x.alimento];
const desdeCuando = ({ ano, meses: m }, x, doc) => { const tira = m && tiraDe(doc, x, ano); return !tira || m.frase.endsWith(`desde ${LOS_MESES[tira.findIndex((v) => v >= CARA)]}.`); };

function alLado(x, suyo, donde) {
  exige(esLima(x.lima, x) && dicenLoMismo(x, suyo?.casos?.lima), 'K24', `${donde}: lo que faltaría en Lima no va de menos a más, pasa del tope o dice otra cosa que los tres casos`);
  exige(esEntonces(x.entonces), 'K24', `${donde}: no dice qué pasó con la cosecha de aquellos años, o de dónde sale`);
  exige(esLluvia(x.lluvia, x), 'K24', `${donde}: a la lluvia de aquellos años le falta un mes o un camino, trae uno que ya pasó, o no dice desde cuántos milímetros cuenta o de quién es`);
}

function conLoDemas(x, doc, donde) {
  exige(x.entonces.anos.every((a) => desdeCuando(a, x, doc)), 'K24', `${donde}: dice que estaba caro desde un mes que no es el de su tira de precios`);
  exige(hablaDeCasiTodo(x), 'K24', `${donde}: dice que nada pasa su límite, y más de la mitad viene de donde no se mira`);
  exige(cuadraOrigen(x, doc.origenes.find((o) => o.nodo === `abasto-${x.alimento}`)), 'K24', `${donde}: lo que mandan esos lugares no cuadra con «De dónde llega»`);
  exige(esPiso(x, enLima(doc.generado)), 'K24', `${donde}: hasta marzo falta decir que los tres años se quedan cortos, o se sigue diciendo después`);
}

/** La línea del mar y estas siembras son del mismo camino: cambian de año el mismo mes. */
const susAnos = ({ anos: l = [] } = {}) => l.map(({ ano, desde }) => [desde ? Number(desde.slice(5)) : 1, ano]);
const mismoCamino = (x, t) => JSON.stringify(susAnos(t.caminos.find((c) => c.anos))) === JSON.stringify(x.anos.at(-1));
const conSuTabla = (x, tablas = []) => tablas.some((t) => t.meses.some((m) => m.mes.startsWith(`${x.ano}-`)) && mismoCamino(x, t));
function susCaminos(x, doc, donde) {
  exige(esDeHoy(x, doc), 'K24', `${donde} no es de este año, o es de hace más de dos semanas`);
  exige(x.caminos?.join() === CAMINOS.join() && JSON.stringify(x.anos) === FIRMADOS, 'K24', `${donde}: los caminos no son los tres, con el que se espera primero, o no son de los años firmados`);
  exige(conSuTabla(x, doc.duracion), 'K24', `${donde} viene sin una tabla del ENFEN que hable de su año y de los mismos caminos: el peor caso quedaría sin su número`);
  exige(esSobre(x.sobre) && sinCaminosAtras(x), 'K24', `${donde}: a un mes le falta su calor en un camino y en otro no, o uno que ya pasó sale distinto en cada uno`);
}

export function calendario(x, doc) {
  const donde = `el calendario de «${x.alimento}»`;
  exige(esCuenta(x), 'K24', `${donde} no dice que es una cuenta, de quién es la temperatura, qué calor mira o quién lo revisó aparte`);
  susCaminos(x, doc, donde);
  exige(x.lugares.every(esLugar) && unicos(x.lugares.map((l) => l.lugar)) && suman(x), 'K24', `${donde}: lo que manda cada lugar no suma 100, o un lugar se repite`);
  exige(x.siembras.length > 0 && x.siembras.every((s) => esSiembra(s, x)) && mismaEspera(x.siembras) && unicos(x.siembras.map((s) => s.siembra)), 'K24', `${donde}: una siembra está repetida, sus meses no van en orden o da por pasado lo que falta`);
  exige(x.siembras.every((s) => sonDa(s, dicePerdida(x))) && puedeDecirla(x, suLimite(x, doc)), 'K24', `${donde}: una siembra dice que pasa más de lo que manda, o cuánto se pierde sin una pérdida probada`);
  alLado(x, suLimite(x, doc), donde);
  conLoDemas(x, doc, donde);
}
