// Revisa el documento de «Alimentos y cosechas» antes de dibujar nada. Lo que falta tiene que notarse: si no llega un departamento, la página
// lo dice y no muestra un mapa de 24 como si fuera completo. Un número que no llega queda en null, que se lee «sin dato», y nunca en 0.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { partidas, total, variacion } from './alimentos-costo.js';

export const ESQUEMA = 'tablero-alimentos/3';
export const FUENTES = ['precio', 'carnes', 'pescado', 'lima', 'produccion', 'consumo'];
const TIPOS = ['precio', 'carne', 'envio'], FECHA = /^\d{4}-\d{2}-\d{2}$/;

const exige = (bien, que) => { if (!bien) throw new Error(`precios.json no se puede usar: ${que}`); };
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f));
const numero = (v) => (Number.isFinite(v) ? v : null);
const conCifras = (x, cuales) => ({ ...x, ...Object.fromEntries(cuales.map((k) => [k, numero(x[k])])) });
const esDepto = (c) => Object.hasOwn(DEP_NAMES, c);

function codigos(l) {
  const van = l.map((d) => d.codigo), faltan = Object.keys(DEP_NAMES).filter((c) => !van.includes(c));
  exige(!faltan.length, `no trae ${faltan.map((c) => DEP_NAMES[c]).join(', ')}`);
  exige(van.length === new Set(van).size && van.length === Object.keys(DEP_NAMES).length, 'repite un departamento o trae uno que no existe');
}

/** Un alimento renombrado, repetido o sin precio dejaría una cifra que ya no sale de lo que se ve al lado. */
function costoQueCuadra(d) {
  const donde = DEP_NAMES[d.codigo], { kilos, cambio, costo } = d.conjunto, basicos = Object.keys(kilos ?? {});
  exige(basicos.length, `el costo de ${donde} vino sin las cantidades`);
  const sinPrecio = basicos.filter((n) => { const x = d.alimentos.find((y) => y.n === n); return !(x?.precio > 0 && Number.isFinite(x.mes) && x.mes > -100); });
  exige(!sinPrecio.length, `en ${donde} falta el precio o el cambio del mes de ${sinPrecio.join(', ')}`);
  const l = partidas(d), da = variacion(l);
  exige(Math.abs(da - cambio) < 0.1 && Math.abs(total(l) - costo) < 0.6, `el costo de ${donde} no sale de sus precios: dice ${cambio} % y S/ ${costo}, y da ${da.toFixed(2)} % y S/ ${total(l).toFixed(0)}`);
}

/** Sin costo tiene que venir el porqué: un departamento que se calla no es un departamento tranquilo. */
function costo(d) {
  if (d.conjunto) costoQueCuadra(d);
  else exige(d.falta, `${DEP_NAMES[d.codigo]} vino sin su costo y sin decir por qué`);
}

function produccion(p, donde) {
  exige(!p || (Number.isFinite(p.cambio) && Array.isArray(p.baja) && Array.isArray(p.sube)), `la producción de ${donde} vino incompleta`);
  return p ?? null;
}

function departamento(d) {
  exige(d.alimentos.every((x) => x.n), `los alimentos de ${DEP_NAMES[d.codigo]} vienen de otra forma`);
  exige(new Set(d.alimentos.map((x) => x.n)).size === d.alimentos.length, `${DEP_NAMES[d.codigo]} repite un alimento`);
  exige(!d.conjunto || (['cambio', 'costo', 'mas'].every((k) => Number.isFinite(d.conjunto[k])) && Array.isArray(d.conjunto.empuja)), `el conjunto de ${DEP_NAMES[d.codigo]} vino incompleto`);
  exige(d.hasta === undefined || esFecha(d.hasta), `${DEP_NAMES[d.codigo]} no dice bien hasta qué día llegan sus precios`);
  exige(d.conjunto?.otraFuente === undefined || Number.isFinite(d.conjunto.otraFuente), `la cifra de ${DEP_NAMES[d.codigo]} con la otra fuente no es un número`);
  costo(d);
  return { ...d, conjunto: d.conjunto ?? null, produccion: produccion(d.produccion, DEP_NAMES[d.codigo]), alimentos: d.alimentos.map((x) => conCifras(x, ['precio', 'mes', 'anual'])) };
}

/** La semana trae cuántos suben y cuántos bajan: un 0 a secas puede esconder a varios que suben y varios que bajan. */
function semana(s) {
  if (!s) return null;
  exige(['cambio', 'suben', 'bajan', 'de'].every((k) => Number.isFinite(s[k])), 'una semana vino sin cuántos suben y bajan');
  return s;
}

/** Lo que llega a Lima y lo que se produce: null si la fuente no lo da; a medias, falla. */
function ficha({ n, lima, produccion: p }) {
  const partes = (l) => Array.isArray(l) && l.every(([c, v]) => esDepto(c) && Number.isFinite(v));
  exige(lima !== undefined && p !== undefined, `${n} vino sin su ingreso a Lima o sin su producción`);
  exige(!lima || (['toneladas', 'mes', 'anual'].every((k) => Number.isFinite(lima[k])) && partes(lima.origen)), `el ingreso a Lima de ${n} vino incompleto`);
  exige(!p || (Number.isFinite(p.cambio) && partes(p.principales)), `la producción de ${n} vino incompleta`);
}
/** El porqué de un cambio necesita quién lo dice y cuándo. Sin eso la página pone «motivo sin confirmar». */
const conFuente = (m) => m === undefined || (Boolean(m.texto) && /^https:\/\//.test(m.url) && Boolean(m.fuente) && esFecha(m.fecha));
function motivos(doc) {
  exige([...doc.criticas, ...doc.alimentos].every((x) => conFuente(x.motivo)), 'un motivo vino sin fuente o sin fecha');
  exige((doc.hechos ?? []).every(conFuente), 'un hecho de la semana vino sin fuente o sin fecha');
}

/** Las cifras que cada tarjeta escribe además de su cambio. */
const ESCRIBE = { precio: ({ de, a, mayorista, registros }) => [de, a, mayorista, registros?.[0], registros?.[1]], carne: ({ de, a, hasta, registros }) => [de, a, Date.parse(hasta?.[0]), hasta?.[1], registros?.[0], registros?.[1]], envio: ({ toneladas, menos, mes, precio, envios }) => [toneladas, menos, mes, precio, ...(envios ?? [null]).flatMap((e) => [e?.hoy, e?.antes])] };
/** Una variación sin su cifra o de un lugar que no existe no se dibuja a medias. */
function critica(c) {
  exige(TIPOS.includes(c.tipo) && c.id && c.alimento && Number.isFinite(c.cambio), 'una variación crítica vino incompleta');
  exige(ESCRIBE[c.tipo](c).every(Number.isFinite), `a la variación de «${c.alimento}» le falta una de sus cifras`);
  const lugares = [...(c.tipo === 'envio' ? c.envios : [c]), ...(c.otros ?? [])];
  exige(lugares.every((x) => esDepto(x.departamento)), `«${c.alimento}» nombra un departamento que no existe`);
}

/** Básicos en riesgo y básicos que una ciudad dejó de reportar: una lista vacía dice «ninguno»; que no llegue la lista es otra cosa y se avisa. */
function riesgo(r) {
  exige(Array.isArray(r?.alimentos) && Array.isArray(r.callan), 'no trae los básicos en riesgo');
  exige(r.alimentos.every((x) => x.alimento && ['mes', 'ingreso', 'hogares'].every((k) => Number.isFinite(x[k]))), 'un básico en riesgo vino incompleto');
  exige(r.callan.every((x) => esDepto(x.departamento) && x.alimentos.length), 'un básico sin reporte no dice de dónde es');
}

/** Quiénes enviaron menos, del que más toneladas quitó al que menos: sale de los envíos, y así no se queda fuera uno que pasó a cero. */
const menosEnvian = (envios) => envios.filter((e) => e.hoy < e.antes).sort((a, b) => a.hoy - a.antes - (b.hoy - b.antes)).map((e) => ({ departamento: e.departamento, cambio: 100 * (e.hoy / e.antes - 1), sinRegistro: !e.hoy }));
/** Los demás donde esa carne sube tanto como la tarjeta dice: salen de sus precios, y así no falta uno. */
const DESDE = 20;
const tambienSube = (c, deptos) => deptos.filter((d) => d.codigo !== c.departamento).map((d) => ({ departamento: d.codigo, cambio: numero(d.alimentos.find((x) => x.n === c.alimento)?.mes) ?? 0 })).filter((x) => x.cambio >= DESDE).sort((a, b) => b.cambio - a.cambio);
const OTROS = { precio: () => undefined, carne: tambienSube, envio: (c) => menosEnvian(c.envios) };
const conLosDemas = (c, deptos) => ({ ...c, otros: OTROS[c.tipo](c, deptos) });

const conFecha = (f, id) => exige(f && esFecha(f.datosHasta) && f.maxDias > 0, `la fuente «${id}» no trae hasta qué día llega`);

/** Los textos de la página dicen «diciembre» y «noviembre». Con precios de otro mes mentirían: mejor que falle y se cambien los dos juntos. */
const MES = '2026-12', DEL_MES = ['precio', 'carnes', 'pescado', 'lima'];
function fechas({ extraido, fuentes }) {
  FUENTES.forEach((id) => conFecha(fuentes.find((x) => x.id === id), id));
  exige(esFecha(extraido), 'no trae qué día se extrajo');
  const despues = fuentes.find((f) => f.datosHasta > extraido), deOtroMes = fuentes.find((f) => DEL_MES.includes(f.id) && !f.datosHasta.startsWith(MES));
  exige(!despues, `la fuente «${despues?.id}» llega a un día posterior al de la extracción (${extraido})`);
  exige(!deOtroMes, `la fuente «${deOtroMes?.id}» llega al ${deOtroMes?.datosHasta} y los textos de la página comparan diciembre con noviembre de 2026`);
}

/** Una lista vacía bien formada se leería como «no subió nada». */
function conContenido({ alimentos, departamentos }) {
  for (const d of departamentos) exige(Array.isArray(d.alimentos), `los alimentos de ${DEP_NAMES[d.codigo]} vienen de otra forma`);
  const nombres = new Set(departamentos.flatMap((d) => d.alimentos.map((x) => x.n))), ajenos = alimentos.filter((x) => !nombres.has(x.n)).map((x) => x.n);
  exige(alimentos.length, 'la lista de alimentos vino vacía');
  exige(departamentos.some((d) => d.conjunto), 'ningún departamento trae el costo de sus alimentos básicos');
  exige(!ajenos.length, `la lista nombra ${ajenos.join(', ')}, que no está en ningún departamento`);
}

/** Devuelve el documento listo para dibujar, o falla diciendo qué le falta. */
export function revisa(doc) {
  exige(doc?.schema === ESQUEMA, `vino con otro formato (${doc?.schema})`);
  exige(['departamentos', 'fuentes', 'criticas', 'alimentos'].every((k) => Array.isArray(doc[k])), 'le faltan listas');
  codigos(doc.departamentos);
  fechas(doc);
  conContenido(doc);
  doc.criticas.forEach(critica);
  riesgo(doc.riesgo);
  doc.alimentos.forEach(ficha);
  motivos(doc);
  const departamentos = doc.departamentos.map(departamento);
  return { ...doc, hechos: doc.hechos ?? [], criticas: doc.criticas.map((c) => conLosDemas(c, departamentos)), porCiudad: doc.porCiudad ?? {}, alimentos: doc.alimentos.map((x) => ({ ...conCifras(x, ['precio', 'mes', 'anual']), semana: semana(x.semana) })), departamentos };
}

/** El mapa del país, o un error: con otra forma, el dibujo fallaría más tarde y nadie lo atraparía. */
export function revisaMapa(m) {
  const bien = Array.isArray(m?.departments) && m.departments.length === Object.keys(DEP_NAMES).length && m.departments.every((x) => esDepto(x.code) && x.d && x.label) && m.width > 0 && m.height > 0;
  if (!bien) throw new Error('llegó con otra forma');
  return m;
}
