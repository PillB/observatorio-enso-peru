// K13: cuánto aguanta cada cultivo.
import { dias, enlaceWeb, enLima, esFecha, exige, firmado, num, ordenados, unicos, VIEJO } from './reglas-base.js';

/** Cuánto aguanta cada cultivo. El límite sale de un estudio y la temperatura es una estimación. Una regla que no se sostuvo en el Perú no trae cuánto se pierde
 *  (``pierde`` en null), y entonces tampoco trae cosechas: la cifra no entra por otro lado. */
const ESTADOS = ['pasa', 'en el límite', 'dentro'], MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const esPerdida = (p) => ordenados([p.mas, p.pct, p.menos, 0]);
const conSitio = (x) => /^\d{4}$/.test(x.lugar) && Boolean(x.nombre) && num(x.valor) && num(x.usual);
/** La temperatura falla unos 0,9 °C (``ERROR``) y con menos del 2 % de lo sembrado en esa etapa no hay qué dañar (``POCOS``): los de ``cultivos_limites.py``.
 *  Cada cifra llega redondeada a una décima: justo en un corte valen los dos lados. */
const ERROR = 0.9, POCOS = 2, MEDIA = 0.051, seaCual = (v, f) => [v - MEDIA, v, v + MEDIA].some(f);
const estadoDe = (sobre) => (sobre > ERROR ? 'pasa' : sobre < -ERROR ? 'dentro' : 'en el límite');
const cuadraSobre = (x, limite) => num(limite) && num(x.sobre) && Math.abs(x.valor - limite - x.sobre) < 0.11;
/** ``cuenta``: se pasa el límite y hay campos en esa etapa. Pasarlo fuera de etapa no daña nada. */
const esCuenta = (x) => typeof x.cuenta === 'boolean' && seaCual(x.enEtapa ?? 0, (v) => x.cuenta === (x.estado === 'pasa' && v >= POCOS));
const esSitio = (x, limite) => conSitio(x) && cuadraSobre(x, limite) && ESTADOS.includes(x.estado) && seaCual(x.sobre, (v) => estadoDe(v) === x.estado) && esCuenta(x);
const esCosecha = (c) => conSitio(c) && MES.test(c.siembra) && MES.test(c.cosecha) && c.siembra < c.cosecha && esPerdida(c) && typeof c.completa === 'boolean';
/** Ninguna se cosecha a más de un año de sembrada, ni se sembró hace más de un año. */
const meses = (a, b) => 12 * (b.slice(0, 4) - a.slice(0, 4)) + Number(b.slice(5, 7)) - a.slice(5, 7);
const deEsteAño = (c, l) => meses(c.siembra, c.cosecha) <= 12 && meses(c.siembra, l.hasta) <= 12 && l.lugares.some((x) => x.lugar === c.lugar);
/** Cuánto se pierde es una cuenta: lo que quita cada grado sobre el límite, hasta lo más caliente que se probó, contra un año normal. Con noches más frescas que lo usual es 0. Nadie la escribe a mano. */
const queda = (grados, cada, l) => Math.max(0, 100 + cada * Math.max(0, Math.min(grados, l.probadoHasta) - l.limite));
const pierdeDe = (c, cada, l, d) => Math.min(0, 100 * queda(c.valor + d, cada, l) / queda(c.usual - d, cada, l) - 100);
const saleDe = (c, l) => ['pct', 'menos', 'mas'].every((k) => c[k] >= pierdeDe(c, l.pierde[k], l, MEDIA) - MEDIA && c[k] <= pierdeDe(c, l.pierde[k], l, -MEDIA) + MEDIA);
const conMinimo = (c, l) => seaCual(c.valor, (v) => c.alMenos === v > l.probadoHasta);
const seProbo = (l) => num(l.limite) && num(l.probadoHasta) && l.probadoHasta > l.limite;
/** De qué días es la temperatura de una cosecha: semanas enteras, después de sembrar, antes de cosechar y ya pasadas. Un documento de antes no las trae. */
const conDias = (c, hasta) => [c.desde, c.hasta].every((f) => f === undefined) || (esFecha(c.desde) && esFecha(c.hasta) && dias(c.desde, c.hasta) % 7 === 6 && c.desde > c.siembra && c.hasta < c.cosecha && c.hasta <= hasta);
const conEstudio = (l) => l.alimento && l.unidad && l.etapa && l.quePasa && l.estudio?.cita && enlaceWeb(l.estudio.url);
const deEstosDias = (l, doc) => l.fuente?.institucion && esFecha(l.hasta) && l.hasta <= enLima(doc.generado) && dias(l.hasta, doc.datosHasta) <= VIEJO;
/** ``semanas26``: los domingos de atrás, seguidos, hasta ``hasta``. En cada uno, ``serie`` y ``usuales`` son lo que ``valor`` y ``usual`` decían ese día: el último es el de hoy.
 *  Una semana que no se pudo leer viene en blanco. Un documento de antes de que existieran no las trae. */
const SEMANAS = 26, sonDomingos = (d, hasta) => d.length === SEMANAS && d.at(-1) === hasta && new Date(hasta).getUTCDay() === 0 && d.every((f, i) => i === 0 || dias(d[i - 1], f) === 7);
const esHistoria = (x, n) => [x.serie, x.usuales].every((s) => s?.length === n) && x.usuales.every(num) && x.serie.every((v) => v === null || num(v)) && x.serie.at(-1) === x.valor && x.usuales.at(-1) === x.usual;
/** ``etapas``: lo que ``enEtapa`` decía cada uno de esos domingos. Un documento de antes no las trae. */
const esParte = (v) => num(v) && v >= 0 && v <= 100;
const conEtapas = ({ etapas: e, enEtapa }, n) => e === undefined || (e.length === n && e.every((v) => v === null || esParte(v)) && e.at(-1) === (enEtapa ?? null));
const conHistoria = ({ semanas26: d, lugares, hasta }) => d === undefined || (lugares.length === 0 ? d.length === 0 : sonDomingos(d, hasta) && lugares.every((x) => esHistoria(x, d.length) && conEtapas(x, d.length)));
/** ``casos``: lo que puede pasar con lo que todavía no pasó, si el calor fuera el de un año usual o el que de verdad hubo en otros dos años. */
const unDeAntes = (a, doc) => /^(19|20)\d\d$/u.test(a) && a < doc.generado.slice(0, 4);
const nombrados = ([usual, ...anos], doc) => usual === 'usual' && anos.length === 2 && unicos(anos) && anos.every((a) => unDeAntes(a, doc));
const deAntes = (k, doc) => nombrados(k.nombres ?? [], doc) && k.fuente?.institucion && enlaceWeb(k.fuente.url) && k.evidencia === 'cuenta' && firmado(k);
const TRES = [0, 1, 2], sonTres = (da) => da?.length === TRES.length && da.every(num);
const esCasoDe = (c, l) => (x) => cuadraSobre(x, l.limite) && esPerdida(x) && saleDe({ ...x, usual: c.usual }, l) && conMinimo(x, l);
/** De aquí a un año, y un mes más: la última semana que se leyó puede ser del mes anterior. */
const MESES = 13, mesesDespues = (mes, dia) => 12 * (mes.slice(0, 4) - dia.slice(0, 4)) + (mes.slice(5, 7) - dia.slice(5, 7));
const enUnAno = (mes, l) => MES.test(mes) && mesesDespues(mes, l.hasta) <= MESES;
const porPasar = (c, l) => [c.desde, c.hasta].every(esFecha) && dias(c.desde, c.hasta) % 7 === 6 && c.hasta > l.hasta && MES.test(c.siembra) && c.siembra < c.cosecha && enUnAno(c.cosecha, l);
/** Si no pasó ni una de sus semanas, el primer caso es lo usual. */
const empiezaUsual = (c, l) => c.desde <= l.hasta || Math.abs(c.da[0].valor - c.usual) < 0.11;
const conSitioDe = (c, l) => Boolean(c.nombre) && l.lugares.some((x) => x.lugar === c.lugar);
const esCosechaDeCasos = (c, l) => conSitioDe(c, l) && num(c.usual) && sonTres(c.da?.map((x) => x?.valor)) && porPasar(c, l) && c.da.every(esCasoDe(c, l)) && empiezaUsual(c, l);
/** Los meses en que se pasa el límite salen de sus grados. Uno a una centésima del margen puede ir de los dos lados. */
const cuadraPasa = ({ valores, pasa }, l) => TRES.every((i) => valores.every(({ mes, da }) => seaCual(da[i] - l.limite, (v) => pasa[i].includes(mes) === v > ERROR)));
/** El verano que ya empezó no se compara con el de aquellos años: los meses van de abril a diciembre. */
const PASADO_EL_VERANO = '04';
const mesesPorVenir = ({ valores }, l) => valores.every(({ mes }, i) => mes.slice(5) >= PASADO_EL_VERANO && enUnAno(mes, l) && `${mes}-01` > l.hasta && (i === 0 || valores[i - 1].mes < mes));
const sonMeses = (m, l) => conSitioDe(m, l) && Array.isArray(m.valores) && m.pasa?.length === TRES.length && mesesPorVenir(m, l) && m.valores.every(({ da }) => sonTres(da));
/** Lo que tiene una pérdida que se sostiene se cuenta por cosecha; lo demás, por mes. */
const unaLista = (k, l) => (l.pierde === null ? [k.meses, k.cosechas] : [k.cosechas, k.meses]);
const sonCosechas = (cs, l) => cs.every((c) => esCosechaDeCasos(c, l)) && unicos(cs.map((c) => `${c.lugar} ${c.siembra}`));
/** ``juntas``: todas las cosechas de un lugar como una sola. Cada una pesa su parte de la siembra. */
const pesada = (suyas, i, k) => suyas.reduce((s, c) => s + c.parte * c.da[i][k], 0) / suyas.reduce((s, c) => s + c.parte, 0);
const casiIgual = (a, b) => Math.abs(a - b) < 0.11;
const cuadraJunta = (x, suyas, i) => ['pct', 'menos', 'mas'].every((k) => casiIgual(x[k], pesada(suyas, i, k))) && x.alMenos === suyas.some((c) => c.da[i].alMenos);
const esJunta = (j, suyas) => suyas.length > 0 && Boolean(j.nombre) && casiIgual(j.parte, suyas.reduce((s, c) => s + c.parte, 0)) && j.da?.length === TRES.length && TRES.every((i) => cuadraJunta(j.da[i], suyas, i));
const sonJuntas = ({ juntas, cosechas }) => Array.isArray(juntas) && unicos(juntas.map((j) => j.lugar)) && juntas.length === new Set(cosechas.map((c) => c.lugar)).size
  && juntas.every((j) => esJunta(j, cosechas.filter((c) => c.lugar === j.lugar)));
const sonLugares = (ms, l) => ms.every((m) => sonMeses(m, l) && cuadraPasa(m, l)) && unicos(ms.map((m) => m.lugar));
/** ``ahora``: las últimas cuatro semanas contra las mismas de aquellos años, en °C sobre lo usual. Lo usual de ``lugares`` es del mes y el de aquí, de esos días: por eso medio grado de holgura. */
const CUATRO = 27, esTramo = (t) => [t?.desde, t?.hasta].every(esFecha) && dias(t.desde, t.hasta) === CUATRO;
const deAquelVerano = (t, hasta, ano) => esTramo(t) && t.hasta.slice(5) === hasta.slice(5) && ano - t.hasta.slice(0, 4) === ([t.desde, t.hasta].every((d) => d.slice(5, 7) >= '08') ? 1 : 0);
const vaAsi = (x, l) => { const s = l.lugares.find((y) => y.lugar === x.lugar); return s !== undefined && Boolean(x.nombre) && sonTres(x.da) && Math.abs(x.da[0] - (s.valor - s.usual)) < 0.6; };
const sonAhora = (a, k, l) => esTramo(a) && a.hasta === l.hasta && a.entonces?.length === 2 && a.entonces.every((t, i) => deAquelVerano(t, a.hasta, k.nombres[i + 1]))
  && a.lugares.every((x) => vaAsi(x, l)) && unicos(a.lugares.map((x) => x.lugar));
/** ``anos``: por lugar, cada mes de esos dos años en °C sobre lo usual, y desde cuál el segundo dejó atrás al primero por más de lo que falla la temperatura. */
const MESES_DEL_ANO = 12, seApartan = (sobre) => { const i = sobre.findIndex(([a, b]) => Math.round(10 * Math.abs(b - a)) > 10 * ERROR); return i < 0 || sobre[i][1] < sobre[i][0] ? null : String(i + 1).padStart(2, '0'); };
const esAno = (x, l) => conSitioDe(x, l) && x.sobre?.length === MESES_DEL_ANO && x.sobre.every((m) => m?.length === 2 && m.every(num)) && x.separan === seApartan(x.sobre);
const sonAnos = (a, l) => a === undefined || (a.every((x) => esAno(x, l)) && unicos(a.map((x) => x.lugar)));
/** ``abasto``: de lo que llegó a Lima en los meses de esas cosechas, qué parte salió de esos lugares, en las últimas temporadas que ya terminaron. El total es la suma de los lugares. */
const delAno = (meses) => [...new Set(meses.map((m) => m.slice(5)))].sort().join();
const esTemporada = (t, cosechas, hoy) => t.every((m) => MES.test(m) && m < hoy.slice(0, 7)) && delAno(t) === delAno(cosechas.map((c) => c.cosecha));
const sonPartes = (pct, n) => pct?.length === n && pct.every(esParte);
const cuadraAbasto = ({ pct, lugares, temporadas }) => sonPartes(pct, temporadas.length) && lugares.every((x) => x.nombre && sonPartes(x.pct, temporadas.length))
  && pct.every((v, i) => Math.abs(v - lugares.reduce((s, x) => s + x.pct[i], 0)) < MEDIA * (lugares.length + 1));
/** ``sinNombrar``: los lugares que el mercado nunca nombra. Lo suyo llega a nombre de otro, y un cero diría que de ahí no viene nada. ``sinPerder``: los que no pierden nada en ninguno de los casos: no suman. */
const pierdeAlgo = (nombre, cosechas) => cosechas.some((c) => c.nombre === nombre && c.da.some((v) => v.mas !== 0));
const sonSusLugares = ({ lugares, sinPerder, sinNombrar }, cosechas) => unicos(lugares.map((x) => x.lugar)) && Array.isArray(sinNombrar) && Array.isArray(sinPerder)
  && lugares.every((x) => pierdeAlgo(x.nombre, cosechas)) && !sinPerder.some((n) => pierdeAlgo(n, cosechas))
  && [...lugares.map((x) => x.nombre), ...sinPerder, ...sinNombrar].sort().join() === [...new Set(cosechas.map((c) => c.nombre))].sort().join();
const esAbasto = (a, { cosechas }, hoy) => a === undefined || (a.temporadas?.length > 0 && a.temporadas.every((t) => esTemporada(t, cosechas, hoy)) && cuadraAbasto(a) && sonSusLugares(a, cosechas));
/** ``lima``: por caso, de cada 100 kg que entran en los meses de esas cosechas, entre cuántos y cuántos faltarían. Nunca más de lo que sale de esos lugares; ``null`` si ninguno de los que el mercado nombra pierde. */
const esFalta = (v, tope) => v?.length === 2 && v.every(Number.isInteger) && ordenados([0, ...v, tope]);
const pierdenEn = ({ cosechas, abasto }, i) => cosechas.some((c) => c.da[i].mas !== 0 && !abasto.sinNombrar.includes(c.nombre));
/** ``paso``: lo que esos lugares y los demás mandaron en la última temporada que terminó, en % contra lo usual, y la frase que lo dice. */
const esCambio = (v) => Number.isInteger(v) && v >= -100;
const dice = (frase, ...cifras) => Boolean(frase) && cifras.every((v) => v === 0 || new RegExp(`(^|\\D)${Math.abs(v)}( a \\d+)? %`).test(frase));
const deEsaTemporada = ({ meses, hasta }, suya) => meses?.join() === suya.join() && hasta?.slice(0, 7) === suya.at(-1);
const entreLosDos = ({ estos, demas, todo }) => [estos, demas, todo].every(esCambio) && ordenados([Math.min(estos, demas) - 1, todo, Math.max(estos, demas) + 1]);
/** ``calor``: el mes en que esos lugares bajaron más de lo que quita el calor de esas noches. Si no bajaron más, no viene. */
const esCalor = (c, { meses, porMes }) => c === undefined || (porMes[meses.indexOf(c.mes)] < 0 && esCambio(c.mandaron) && c.quita?.length === 2 && c.quita.every(Number.isInteger) && ordenados([0, ...c.quita, -c.mandaron - 1]) && dice(c.frase, c.mandaron, ...c.quita));
const esPaso = (x, { abasto }) => x === undefined || (deEsaTemporada(x, abasto.temporadas.at(-1)) && entreLosDos(x) && dice(x.frase, x.estos, x.demas) && x.porMes?.length === x.meses.length && x.porMes.every(esCambio) && esCalor(x.calor, x));
const esLima = (x, k) => x === undefined || (Boolean(k.abasto) && esPaso(x.paso, k) && x.meses?.join() === [...new Set(k.cosechas.map((c) => c.cosecha))].sort().join() && x.da?.length === TRES.length
  && TRES.every((i) => (pierdenEn(k, i) ? esFalta(x.da[i], Math.ceil(Math.max(...k.abasto.pct))) : x.da[i] === null)));
/** ``frescas``: las provincias que mandan ese alimento a Lima, no están en ``lugares`` y se miden lejos del límite. ``sinDecir``: las demás que lo mandan, por su nombre. Un documento de antes no las trae. */
const esFresca = (x, l) => /^\d{4}$/.test(x.lugar) && Boolean(x.nombre) && num(x.valor) && x.valor < l.limite - ERROR;
const sonFrescas = (l) => (l.frescas === undefined && l.sinDecir === undefined)
  || (num(l.limite) && [l.frescas, l.sinDecir].every(Array.isArray) && l.frescas.every((x) => esFresca(x, l)) && l.sinDecir.every(Boolean) && unicos([...l.lugares.map((x) => x.nombre), ...l.frescas.map((x) => x.nombre), ...l.sinDecir]));
function contexto(l, doc, donde) {
  const k = l.casos;
  exige(sonAnos(k.anos, l), 'K13', `${donde}: los meses de aquellos años están incompletos, o el mes en que se separan no sale de ellos`);
  exige(esAbasto(k.abasto, k, enLima(doc.generado)), 'K13', `${donde}: lo que llega a Lima de esos lugares no es de los meses de sus cosechas, no ha terminado o no suma`);
  exige(esLima(k.lima, k), 'K13', `${donde}: lo que faltaría en Lima no es de esos meses, no va de menos a más o pasa de lo que esos lugares mandan`);
}
function casos(l, doc) {
  const k = l.casos, donde = `los tres casos de «${l.regla}»`;
  exige(deAntes(k, doc), 'K13', `${donde} no dicen de qué años son, de quién es esa temperatura o quién los revisó aparte, o no son una cuenta`);
  exige(k.ahora === undefined || sonAhora(k.ahora, k, l), 'K13', `${donde}: las últimas semanas no son las de hoy, o no se comparan con las mismas de aquellos años`);
  const [una, otra] = unaLista(k, l);
  exige(Array.isArray(una) && otra === undefined, 'K13', `${donde}: solo lo que tiene una pérdida que se sostiene se cuenta por cosecha`);
  exige(l.pierde === null || sonCosechas(una, l), 'K13', `${donde}: una cosecha ya está decidida, está repetida, o cuánto pierde no sale de sus grados`);
  exige(l.pierde === null || sonJuntas(k), 'K13', `${donde}: las cosechas juntas de un lugar no salen de las suyas`);
  contexto(l, doc, donde);
  exige(l.pierde !== null || sonLugares(una, l), 'K13', `${donde}: un mes ya pasó o es de verano, o los meses en que se pasa el límite no salen de sus grados`);
}
export function limite(l, doc) {
  const donde = `el límite «${l.regla}»`;
  exige(conEstudio(l), 'K13', `${donde} no dice de qué alimento, en qué unidad, en qué etapa, qué pasa o de qué estudio sale`);
  exige(l.lugares.every((x) => esSitio(x, l.limite)) && unicos(l.lugares.map((x) => x.lugar)), 'K13', `${donde} trae un lugar repetido, sin nombre o que dice pasarlo y no lo pasa`);
  exige(l.lugares.length === 0 || deEstosDias(l, doc), 'K13', `${donde} no dice de quién es la temperatura, o es de hace más de dos semanas`);
  exige(conHistoria(l), 'K13', `${donde}: las semanas de atrás no son seguidas, o la última no es la de hoy`);
  exige(l.pierde === null ? l.cosechas.length === 0 : esPerdida(l.pierde) && l.pierde.por, 'K13', `${donde} trae cosechas sin una pérdida que se sostenga, o su rango en desorden`);
  exige(sonFrescas(l), 'K13', `${donde}: una provincia que dice estar fresca está cerca del límite, o sale dos veces`);
  cosechasDe(l, donde);
  if (l.casos !== undefined) casos(l, doc);
}
function cosechasDe(l, donde) {
  exige(l.pierde === null || seProbo(l), 'K13', `${donde} dice cuánto se pierde sin decir desde dónde, o hasta dónde se probó`);
  exige(l.cosechas.every(esCosecha), 'K13', `${donde} trae una cosecha sin su lugar, sus meses o su rango en orden`);
  exige(l.cosechas.every((c) => deEsteAño(c, l)) && unicos(l.cosechas.map((c) => `${c.lugar} ${c.siembra}`)), 'K13', `${donde} trae una cosecha repetida, de otro año o de un lugar que no está en la lista`);
  exige(l.cosechas.every((c) => cuadraSobre(c, l.limite) && conMinimo(c, l) && saleDe(c, l)), 'K13', `${donde}: cuánto se pierde en una cosecha no sale de su temperatura`);
  exige(l.cosechas.every((c) => conDias(c, l.hasta)), 'K13', `${donde}: los días de la temperatura de una cosecha no son semanas ya pasadas, entre la siembra y la cosecha`);
}
