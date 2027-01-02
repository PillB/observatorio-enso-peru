// K13: cuánto aguanta cada cultivo.
import { dias, enlaceWeb, enLima, esFecha, exige, firmado, num, unicos, VIEJO } from './reglas-base.js';

/** Cuánto aguanta cada cultivo. El límite sale de un estudio y la temperatura es una estimación. Cuánto se perdería no se dice, ni por mes ni en kilos: con 2023 escondido, esa cuenta no acertó
 *  (``docs/tablero/cadenas/cultivos-2023.md``). Un documento de antes del 2 de enero de 2027 todavía la trae, y nadie la lee. */
const ESTADOS = ['pasa', 'en el límite', 'dentro'], MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const conSitio = (x) => /^\d{4}$/.test(x.lugar) && Boolean(x.nombre) && num(x.valor) && num(x.usual);
/** La temperatura falla unos 0,9 °C (``ERROR``) y con menos del 2 % de lo sembrado en esa etapa no hay qué dañar (``POCOS``): los de ``cultivos_limites.py``.
 *  Cada cifra llega redondeada a una décima: justo en un corte valen los dos lados. */
const ERROR = 0.9, POCOS = 2, MEDIA = 0.051, seaCual = (v, f) => [v - MEDIA, v, v + MEDIA].some(f);
const estadoDe = (sobre) => (sobre > ERROR ? 'pasa' : sobre < -ERROR ? 'dentro' : 'en el límite');
const cuadraSobre = (x, limite) => num(limite) && num(x.sobre) && Math.abs(x.valor - limite - x.sobre) < 0.11;
/** ``cuenta``: se pasa el límite y hay campos en esa etapa. Pasarlo fuera de etapa no daña nada. */
const esCuenta = (x) => typeof x.cuenta === 'boolean' && seaCual(x.enEtapa ?? 0, (v) => x.cuenta === (x.estado === 'pasa' && v >= POCOS));
const esSitio = (x, limite) => conSitio(x) && cuadraSobre(x, limite) && ESTADOS.includes(x.estado) && seaCual(x.sobre, (v) => estadoDe(v) === x.estado) && esCuenta(x);
const esCosecha = (c) => conSitio(c) && MES.test(c.siembra) && MES.test(c.cosecha) && c.siembra < c.cosecha && typeof c.completa === 'boolean';
/** Ninguna se cosecha a más de un año de sembrada, ni se sembró hace más de un año. */
const meses = (a, b) => 12 * (b.slice(0, 4) - a.slice(0, 4)) + Number(b.slice(5, 7)) - a.slice(5, 7);
const deEsteAño = (c, l) => meses(c.siembra, c.cosecha) <= 12 && meses(c.siembra, l.hasta) <= 12 && l.lugares.some((x) => x.lugar === c.lugar);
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
/** De aquí a un año, y un mes más: la última semana que se leyó puede ser del mes anterior. */
const MESES = 13, mesesDespues = (mes, dia) => 12 * (mes.slice(0, 4) - dia.slice(0, 4)) + (mes.slice(5, 7) - dia.slice(5, 7));
const enUnAno = (mes, l) => MES.test(mes) && mesesDespues(mes, l.hasta) <= MESES;
const conSitioDe = (c, l) => Boolean(c.nombre) && l.lugares.some((x) => x.lugar === c.lugar);
/** Los meses en que se pasa el límite salen de sus grados. Uno a una centésima del margen puede ir de los dos lados. */
const cuadraPasa = ({ valores, pasa }, l) => TRES.every((i) => valores.every(({ mes, da }) => seaCual(da[i] - l.limite, (v) => pasa[i].includes(mes) === v > ERROR)));
/** El verano que ya empezó no se compara con el de aquellos años: los meses van de abril a diciembre. */
const PASADO_EL_VERANO = '04';
const mesesPorVenir = ({ valores }, l) => valores.every(({ mes }, i) => mes.slice(5) >= PASADO_EL_VERANO && enUnAno(mes, l) && `${mes}-01` > l.hasta && (i === 0 || valores[i - 1].mes < mes));
const sonMeses = (m, l) => conSitioDe(m, l) && Array.isArray(m.valores) && m.pasa?.length === TRES.length && mesesPorVenir(m, l) && m.valores.every(({ da }) => sonTres(da));
const sonLugares = (ms, l) => ms.every((m) => sonMeses(m, l) && cuadraPasa(m, l)) && unicos(ms.map((m) => m.lugar));
/** ``ahora``: las últimas cuatro semanas contra las mismas de aquellos años, en °C sobre lo usual. Lo usual de ``lugares`` es del mes y el de aquí, de esos días: por eso medio grado de holgura. */
const CUATRO = 27, esTramo = (t) => [t?.desde, t?.hasta].every(esFecha) && dias(t.desde, t.hasta) === CUATRO;
const deAquelVerano = (t, hasta, ano) => esTramo(t) && t.hasta.slice(5) === hasta.slice(5) && ano - t.hasta.slice(0, 4) === ([t.desde, t.hasta].every((d) => d.slice(5, 7) >= '08') ? 1 : 0);
const vaAsi = (x, l) => { const s = l.lugares.find((y) => y.lugar === x.lugar); return s !== undefined && Boolean(x.nombre) && sonTres(x.da) && Math.abs(x.da[0] - (s.valor - s.usual)) < 0.6; };
const sonAhora = (a, k, l) => esTramo(a) && a.hasta === l.hasta && a.entonces?.length === 2 && a.entonces.every((t, i) => deAquelVerano(t, a.hasta, k.nombres[i + 1]))
  && a.lugares.every((x) => vaAsi(x, l)) && unicos(a.lugares.map((x) => x.lugar));
/** ``frescas``: las provincias que mandan ese alimento a Lima, no están en ``lugares`` y se miden lejos del límite. ``sinDecir``: las demás que lo mandan, por su nombre. Un documento de antes no las trae. */
const esFresca = (x, l) => /^\d{4}$/.test(x.lugar) && Boolean(x.nombre) && num(x.valor) && x.valor < l.limite - ERROR;
const sonFrescas = (l) => (l.frescas === undefined && l.sinDecir === undefined)
  || (num(l.limite) && [l.frescas, l.sinDecir].every(Array.isArray) && l.frescas.every((x) => esFresca(x, l)) && l.sinDecir.every(Boolean) && unicos([...l.lugares.map((x) => x.nombre), ...l.frescas.map((x) => x.nombre), ...l.sinDecir]));
/** Uno de antes contaba la papa por cosecha (``cosechas``), con lo que perdería: pasa, y de esos casos no se dibuja nada. */
const deOtraEpoca = (k) => k.meses === undefined && Array.isArray(k.cosechas);
function casos(l, doc) {
  const k = l.casos, donde = `los tres casos de «${l.regla}»`;
  exige(deAntes(k, doc), 'K13', `${donde} no dicen de qué años son, de quién es esa temperatura o quién los revisó aparte, o no son una cuenta`);
  exige(k.ahora === undefined || sonAhora(k.ahora, k, l), 'K13', `${donde}: las últimas semanas no son las de hoy, o no se comparan con las mismas de aquellos años`);
  exige(deOtraEpoca(k) || (Array.isArray(k.meses) && sonLugares(k.meses, l)), 'K13', `${donde}: un mes ya pasó o es de verano, o los meses en que se pasa el límite no salen de sus grados`);
}
export function limite(l, doc) {
  const donde = `el límite «${l.regla}»`;
  exige(conEstudio(l), 'K13', `${donde} no dice de qué alimento, en qué unidad, en qué etapa, qué pasa o de qué estudio sale`);
  exige(l.lugares.every((x) => esSitio(x, l.limite)) && unicos(l.lugares.map((x) => x.lugar)), 'K13', `${donde} trae un lugar repetido, sin nombre o que dice pasarlo y no lo pasa`);
  exige(l.lugares.length === 0 || deEstosDias(l, doc), 'K13', `${donde} no dice de quién es la temperatura, o es de hace más de dos semanas`);
  exige(conHistoria(l), 'K13', `${donde}: las semanas de atrás no son seguidas, o la última no es la de hoy`);
  exige(sonFrescas(l), 'K13', `${donde}: una provincia que dice estar fresca está cerca del límite, o sale dos veces`);
  cosechasDe(l, donde);
  if (l.casos !== undefined) casos(l, doc);
}
function cosechasDe(l, donde) {
  exige(l.cosechas.every(esCosecha), 'K13', `${donde} trae una cosecha sin su lugar o sin sus meses en orden`);
  exige(l.cosechas.every((c) => deEsteAño(c, l)) && unicos(l.cosechas.map((c) => `${c.lugar} ${c.siembra}`)), 'K13', `${donde} trae una cosecha repetida, de otro año o de un lugar que no está en la lista`);
  exige(l.cosechas.every((c) => cuadraSobre(c, l.limite)), 'K13', `${donde}: cuánto se pasa una cosecha no sale de su temperatura`);
  exige(l.cosechas.every((c) => conDias(c, l.hasta)), 'K13', `${donde}: los días de la temperatura de una cosecha no son semanas ya pasadas, entre la siembra y la cosecha`);
}
