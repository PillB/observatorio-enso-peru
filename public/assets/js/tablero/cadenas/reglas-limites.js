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
const conHistoria = ({ semanas26: d, lugares, hasta }) => d === undefined || (lugares.length === 0 ? d.length === 0 : sonDomingos(d, hasta) && lugares.every((x) => esHistoria(x, d.length)));
/** ``casos``: lo que puede pasar con lo que todavía no pasó, si el calor vuelve a lo usual, si el mar queda como lo espera el ENFEN y con un grado más que eso. Donde el mar no
 *  ayuda a acertar, los dos últimos vienen en blanco, juntos. */
const TRES = ['usual', 'espera', 'unoMas'], sonTres = (da) => da?.length === TRES.length && num(da[0]) && (num(da[1]) ? num(da[2]) : da[1] === null && da[2] === null);
const deFuente = (k, doc) => k.fuente?.institucion && enlaceWeb(k.fuente.url) && esFecha(k.fuente.fecha) && k.fuente.fecha <= enLima(doc.generado) && esFecha(k.vence) && k.vence >= doc.datosHasta;
const nombrados = (k) => k.nombres?.join() === TRES.join() && k.unGradoSobre === 'espera' && MES.test(k.hasta) && firmado(k);
/** Lo que ya pasó pesa igual en los tres: el grado de más se nota menos mientras más semanas pasaron, y nunca más de un grado. */
const unoMas = ([, b, c], menos) => b === null || (c - b > menos && c - b < 1.11);
const esCasoDe = (c, l) => (x) => x === null || (cuadraSobre(x, l.limite) && esPerdida(x) && saleDe({ ...x, usual: c.usual }, l) && conMinimo(x, l));
const porPasar = (c, l, k) => [c.desde, c.hasta].every(esFecha) && dias(c.desde, c.hasta) % 7 === 6 && c.hasta > l.hasta && c.hasta.slice(0, 7) <= k.hasta && c.siembra < c.cosecha;
/** Si no pasó ni una de sus semanas, el primer caso es lo usual. */
const empiezaUsual = (c, l) => c.desde <= l.hasta || Math.abs(c.da[0].valor - c.usual) < 0.11;
const esCosechaDeCasos = (c, l, k) => conSitioDe(c, l) && MES.test(c.siembra) && MES.test(c.cosecha) && num(c.usual) && sonTres(c.da?.map((x) => x?.valor ?? null)) && porPasar(c, l, k)
  && c.da.every(esCasoDe(c, l)) && empiezaUsual(c, l) && unoMas(c.da.map((x) => x?.valor ?? null), 0);
const conSitioDe = (c, l) => Boolean(c.nombre) && l.lugares.some((x) => x.lugar === c.lugar);
/** Los meses en que se pasa el límite salen de sus grados. Uno a una centésima del margen puede ir de los dos lados. */
const cuadraPasa = ({ valores, pasa }, l) => TRES.every((_, i) => valores.every(({ mes, da }) => (da[i] === null ? !pasa[i].includes(mes) : seaCual(da[i] - l.limite, (v) => pasa[i].includes(mes) === v > ERROR))));
const mesesPorVenir = ({ valores }, l, k) => valores.every(({ mes }, i) => MES.test(mes) && `${mes}-01` > l.hasta && mes <= k.hasta && (i === 0 || valores[i - 1].mes < mes));
const sonMeses = (m, l, k) => conSitioDe(m, l) && Array.isArray(m.valores) && m.pasa?.length === TRES.length && mesesPorVenir(m, l, k) && m.valores.every(({ da }) => sonTres(da) && unoMas(da, 0.89));
/** Lo que tiene una pérdida que se sostiene se cuenta por cosecha; lo demás, por mes. */
const unaLista = (k, l) => (l.pierde === null ? [k.meses, k.cosechas] : [k.cosechas, k.meses]);
const sonCosechas = (cs, l, k) => cs.every((c) => esCosechaDeCasos(c, l, k)) && unicos(cs.map((c) => `${c.lugar} ${c.siembra}`));
const sonLugares = (ms, l, k) => ms.every((m) => sonMeses(m, l, k) && cuadraPasa(m, l)) && unicos(ms.map((m) => m.lugar));
function casos(l, doc) {
  const k = l.casos, donde = `los tres casos de «${l.regla}»`;
  exige(nombrados(k) && deFuente(k, doc), 'K13', `${donde} no dicen cuáles son, de qué pronóstico salen, hasta cuándo vale o quién los revisó aparte`);
  const [una, otra] = unaLista(k, l);
  exige(Array.isArray(una) && otra === undefined, 'K13', `${donde}: solo lo que tiene una pérdida que se sostiene se cuenta por cosecha`);
  exige(l.pierde === null || sonCosechas(una, l, k), 'K13', `${donde}: una cosecha ya está decidida, está repetida, o cuánto pierde no sale de sus grados`);
  exige(l.pierde !== null || sonLugares(una, l, k), 'K13', `${donde}: un mes ya pasó, o los meses en que se pasa el límite no salen de sus grados`);
}
export function limite(l, doc) {
  const donde = `el límite «${l.regla}»`;
  exige(conEstudio(l), 'K13', `${donde} no dice de qué alimento, en qué unidad, en qué etapa, qué pasa o de qué estudio sale`);
  exige(l.lugares.every((x) => esSitio(x, l.limite)) && unicos(l.lugares.map((x) => x.lugar)), 'K13', `${donde} trae un lugar repetido, sin nombre o que dice pasarlo y no lo pasa`);
  exige(l.lugares.length === 0 || deEstosDias(l, doc), 'K13', `${donde} no dice de quién es la temperatura, o es de hace más de dos semanas`);
  exige(conHistoria(l), 'K13', `${donde}: las semanas de atrás no son seguidas, o la última no es la de hoy`);
  exige(l.pierde === null ? l.cosechas.length === 0 : esPerdida(l.pierde) && l.pierde.por, 'K13', `${donde} trae cosechas sin una pérdida que se sostenga, o su rango en desorden`);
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
