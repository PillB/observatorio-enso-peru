// Pantalla 2, «Lo que viene»: probabilidad por zona, exposición, capacidad de hoy, recuperación, medidas y señales.
// Funciones puras, sin HTML. Los días se cuentan desde hoy en Lima, no desde que se armó el documento.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { indicadores, internoQueCuenta } from './afuera.js';
import { esAntiguo, esCorte, esEvento } from './reciente.js';
import { porLugar, sedesActivas } from './contraste.js';
import { deBoletin } from './cifras.js';
import { cifra, enumera, esEmbalse, masVacio, mayuscula, nombreDe, PALABRA } from './modelo1.js';
import { diaLima, diaSemana, fechaConAno, fechaCorta, finDelDia, horasDesde, ms, sumaDias } from './tiempo.js';

export const FUERTE = 'lluvia24h>20mm';
export const EXTREMA = 'lluvia24h>50mm';
/** Bandas provisionales para ordenar zonas: menos de 5 %, 5 a 19, 20 a 39, 40 a 59 y 60 o más. */
const CORTES = [0.05, 0.2, 0.4, 0.6];
export const banda = (p) => CORTES.filter((c) => p >= c).length;
export const porciento = (p) => (p < 0.01 ? 'menos de 1 %' : `${Math.round(p * 100)} %`);
const PALABRAS = ['Muy poco probable', 'Poco probable', 'Posible', 'Tan probable como no', 'Probable'];

/** «hoy» o «el vie 25». */
const elDia = (dia, ahora) => (dia === diaLima(ahora) ? 'hoy' : `el ${diaSemana(dia)}`);
const p = (x, evento) => x.probabilidades.find((q) => q.evento === evento)?.p ?? null;
const diasEntre = (a, b) => Math.round((ms(`${b}T00:00:00Z`) - ms(`${a}T00:00:00Z`)) / 86400e3);

const esProbabilidad = ({ p: v }) => Number.isFinite(v) && v >= 0 && v <= 1;
const esNivel = (n) => [0, 1, 2, 3].includes(n?.rango);
/** Lo que se puede creer de un pronóstico: sin probabilidades imposibles ni niveles que no existen. ``null`` si no queda nada o si su lugar no es de ningún
 * departamento. El recolector ya lo rechaza: es por si un día no lo hace, porque «600 %» o un rojo sin lugar se leerían como ciertos. */
function creible(x) {
  const probabilidades = x.probabilidades.filter(esProbabilidad), nivel = esNivel(x.nivel) ? x.nivel : null;
  return Object.hasOwn(DEP_NAMES, x.ambito.codigo.slice(0, 2)) && (nivel || probabilidades.length) ? { ...x, probabilidades, nivel } : null;
}
const YA = new WeakMap();
/** Los pronósticos creíbles de un documento. Todo lo que lee pronósticos pasa por aquí. */
export function creibles(doc) {
  if (!doc?.pronosticos) return [];
  if (!YA.has(doc)) YA.set(doc, doc.pronosticos.map(creible).filter(Boolean));
  return YA.get(doc);
}
/** Los pronósticos que todavía sirven, con su distancia a hoy. */
function pronosticos(doc, ahora) {
  const hoy = diaLima(ahora);
  return creibles(doc).map((x) => ({ ...x, en: diasEntre(hoy, x.dia) })).filter((x) => x.en >= 0 && x.en <= 14);
}

export const diasTabla = (ahora) => Array.from({ length: 8 }, (_, k) => ({ en: k, dia: sumaDias(diaLima(ahora), k), tramo: k <= 3 ? '1-3' : '4-7' }));

/** Días 8 a 14 en una frase: el rango de la semana, sin decir qué día es el más alto. */
export function semana(lista) {
  const v = lista.map((x) => p(x, FUERTE)).filter((x) => x !== null);
  if (!v.length) return null;
  const min = Math.min(...v), max = Math.max(...v);
  if (max < 0.05) return { palabra: PALABRAS[0], rango: 'menos de 5 % cada día' };
  return { palabra: PALABRAS[banda(max)], rango: Math.round(min * 100) === Math.round(max * 100) ? `${porciento(max)} cada día` : `entre ${Math.round(min * 100)} y ${porciento(max)} cada día` };
}

function celda(x, accion) {
  if (!x) return null;
  const fuerte = p(x, FUERTE), extrema = p(x, EXTREMA);
  return { fuerte, extrema, banda: banda(fuerte ?? 0), actua: extrema !== null && extrema >= accion, x };
}

/** La tabla de lluvia: una fila por zona, de la más a la menos probable en los próximos siete días. */
export function lluvia(docs, ahora) {
  const { prospectiva } = docs, accion = internoQueCuenta(docs)?.configuracion.reglas['P.accion'] ?? 0.2;
  const zonas = new Map();
  for (const x of pronosticos(prospectiva, ahora).filter((q) => q.peligro === 'lluvia')) {
    const z = zonas.get(x.ambito.codigo) || { codigo: x.ambito.codigo, nombre: x.ambito.nombre, dias: Array(8).fill(null), lejos: [] };
    if (x.en <= 7) z.dias[x.en] = celda(x, accion);
    else z.lejos.push(x);
    zonas.set(x.ambito.codigo, z);
  }
  const alto = (z, campo) => Math.max(0, ...z.dias.map((c) => c?.[campo] ?? 0));
  return [...zonas.values()].map((z) => ({ ...z, semana: semana(z.lejos), max: alto(z, 'fuerte'), maxExtrema: alto(z, 'extrema') }))
    .sort((a, b) => b.max - a.max || b.maxExtrema - a.maxExtrema || a.nombre.localeCompare(b.nombre, 'es'));
}

/** Lo que hay que saber de la corrida de un modelo que no llegó entera o a su hora. */
const REPARO = { error: 'modelo; faltan días', atrasado: 'modelo atrasado' };
const NO_LLEGO = 'no llegó un pronóstico vigente', FALTA = { error: 'faltan días del modelo', atrasado: 'modelo atrasado' };
/** El robot arma la proyección varias veces al día. Si la última tiene más de un día se detuvo, y lo que anotó «a su hora» ya no lo está. */
export const HORAS_SIN_ROBOT = 24;
/** Sin una hora que se lea también cuenta como detenido. */
const detenida = (doc, ahora) => !(horasDesde(doc?.generadoEn, ahora) <= HORAS_SIN_ROBOT);
function reparo(doc, fuentes, ahora) {
  const estados = fuentes.map((f) => corridaDe(doc, f, ahora)?.estado);
  return Object.keys(REPARO).find((x) => estados.includes(x)) || (fuentes.length && detenida(doc, ahora) ? 'atrasado' : undefined);
}

/** El reparo para el renglón bajo la tabla. Un modelo atrasado dice de qué día es: no pesa igual uno de ayer que uno de hace cuatro días. */
export function queLeFalta(doc, fuentes, ahora) {
  const como = reparo(doc, fuentes, ahora), [primera] = fuentes.map((f) => corridaDe(doc, f, ahora)?.corrida).filter(Boolean).sort();
  return `${FALTA[como] || ''}${como === 'atrasado' && primera ? `, del ${fechaCorta(diaLima(ms(primera)))}` : ''}`;
}

/** « (modelo)», con lo que le falta a su corrida. Un aviso oficial no lo lleva. */
const esModelo = (x) => x.clase !== 'aviso_oficial';
const deQuien = (son, como) => (!son.some(esModelo) ? '' : ` (${REPARO[como] || 'modelo'})`);

/** El peor nivel que un modelo oficial prevé para un peligro: cuándo empieza y dónde. Con días que faltan no se puede decir que no hay
 * ninguno: el SENAMHI publica una capa por día, y un día que no se leyó puede ser el peor. ``falta``: qué no trajo, aunque lo demás diga un nivel. */
export function peorModelo(doc, peligro, ahora) {
  const suyos = pronosticos(doc, ahora).filter((x) => x.peligro === peligro && x.nivel);
  if (!suyos.length) return { texto: `Sin dato: ${NO_LLEGO}`, rango: null, falta: NO_LLEGO };
  const rango = Math.max(...suyos.map((x) => x.nivel.rango ?? 0)), suyas = suyos.filter(esModelo).map((x) => x.fuente), como = reparo(doc, suyas, ahora);
  const falta = suyas.length || !SE_ESPERAN.includes(peligro) ? queLeFalta(doc, suyas, ahora) : NO_LLEGO; // un aviso oficial no reemplaza al modelo que no llegó
  if (!rango && !suyas.length) return { texto: `Sin dato: ${NO_LLEGO}`, rango: null, falta };
  if (!rango && como === 'error') return { texto: `Sin dato: ${falta}`, rango: null, falta };
  if (!rango) return { texto: `Ninguna zona con nivel (${REPARO[como] || 'modelo'})`, rango, falta };
  const enNivel = suyos.filter((x) => x.nivel.rango === rango).sort((a, b) => a.en - b.en);
  const primero = enNivel.filter((x) => x.en === enNivel[0].en);
  return { texto: `${PALABRA[rango]} ${elDia(primero[0].dia, ahora)} en ${enumera(primero.map((x) => x.ambito.nombre), 3)}${deQuien(primero, como)}`, rango, falta };
}

const QUE = { lluvia: 'lluvia', inundacion_fluvial: 'ríos', movimiento_masa: 'deslizamientos', quebrada: 'quebradas', dengue: 'dengue' };
/** Uno que esta página no conoce va con su nombre del documento: un televisor queda abierto semanas y el contrato puede crecer. */
const queEs = (peligro) => QUE[peligro] || peligro.replaceAll('_', ' ');
/** Los dos modelos del SENAMHI: si uno no llegó, también se dice. */
const SE_ESPERAN = ['inundacion_fluvial', 'movimiento_masa'];
/** El peor nivel de cada peligro que trae alguno, o cuyo modelo no llegó entero o a su hora: [{titulo, texto, rango, falta}]. Salen de lo que llegó y no de una lista escrita: así un modelo
 * nuevo se lee sin que nadie se acuerde de agregarlo. */
export function modelos(doc, ahora) {
  const seDicen = pronosticos(doc, ahora).filter((x) => x.nivel && (x.nivel.rango || (esModelo(x) && reparo(doc, [x.fuente], ahora)))).map((x) => x.peligro);
  return [...new Set([...SE_ESPERAN, ...seDicen])].map((id) => ({ titulo: mayuscula(queEs(id)), ...peorModelo(doc, id, ahora) }));
}

// --- Riesgo, capacidad y recuperación por zona --------------------------------------------------------------------

const depto = (codigo) => codigo.slice(0, 2);
/** Si una fuente dejó algo utilizable: una que falló del todo no cuenta como «nada que mostrar». */
const llego = (doc, fuente) => (doc?.corridas || []).some((c) => c.fuente === fuente && (c.estado === 'ok' || creibles(doc).some((x) => x.fuente === fuente)));

function queViene(codigo, zona, { oficiales, doc }, ahora) {
  const partes = [];
  const mejor = zona?.dias.filter((c) => c && c.fuerte !== null).sort((a, b) => b.fuerte - a.fuerte)[0];
  if (mejor) partes.push(`${porciento(mejor.fuerte)} de más de 20 mm ${elDia(mejor.x.dia, ahora)}${zona.codigo.length > 2 ? ` en ${zona.nombre}` : ''}`);
  const [peor] = oficiales.filter((x) => depto(x.ambito.codigo) === codigo && x.nivel?.rango).sort((a, b) => b.nivel.rango - a.nivel.rango || a.en - b.en);
  if (peor) partes.push(`${queEs(peor.peligro)} en ${PALABRA[peor.nivel.rango].toLowerCase()} ${elDia(peor.dia, ahora)}${deQuien([peor], reparo(doc, [peor.fuente], ahora))}`);
  return { texto: partes.join('; ') || 'Sin proyección para esta zona', p: mejor ? mejor.fuerte : 0, rango: peor ? peor.nivel.rango : 0 };
}

const EXPUESTO = { establecimientos_salud: 'centros de salud', centros_poblados: 'centros poblados', escuelas: 'escuelas', km_vias: 'km de vía' };

const COLOR_SONICS = ['', 'amarillo', 'naranja', 'rojo'];

/** «hoy: 7 de 9 centros de salud y 5 de 8 km de vía» o, si el peor día de cada uno es otro, cada uno con el suyo. */
function conSuDia(lista, ahora) {
  const dice = (e) => `${fmtNumber(Math.round(e.cantidad))} de ${fmtNumber(Math.round(e.total))} ${EXPUESTO[e.que] || e.que.replaceAll('_', ' ')}`;
  const uno = new Set(lista.map((e) => e.dia)).size === 1;
  return uno ? `, ${elDia(lista[0].dia, ahora)}: ${lista.map(dice).join(' y ')}` : `: ${lista.map((e) => `${dice(e)} ${elDia(e.dia, ahora)}`).join(' y ')}`;
}

/** Lo expuesto en el peor día de cada cosa: primero el nivel, después la cantidad. Va con su día: al lado de «ríos en rojo hoy», 709 centros de salud
 * de Piura se leían como de hoy, y eran del cuarto día (hoy, 310). Si el modelo no llegó, se dice; no es «nada». */
function expuesto(codigo, doc, ahora) {
  if (!llego(doc, 'senamhi-sonics')) return 'Sin dato: no llegó el modelo de ríos';
  if (!pronosticos(doc, ahora).some((x) => x.fuente === 'senamhi-sonics')) return 'Sin dato: el pronóstico de ríos ya venció';
  const hoy = diaLima(ahora), mayor = new Map();
  const suyos = doc.expuestos.filter((x) => depto(x.ambito.codigo) === codigo && x.dia >= hoy && x.cantidad > 0);
  for (const e of suyos.sort((a, b) => b.nivelMinimo - a.nivelMinimo || b.cantidad - a.cantidad)) if (!mayor.has(e.que)) mayor.set(e.que, e);
  if (!mayor.size) return reparo(doc, ['senamhi-sonics'], ahora) === 'error' ? 'Sin dato: faltan días del modelo de ríos' : 'Nada junto a ríos con crecida prevista';
  const alto = Math.max(...[...mayor.values()].map((e) => e.nivelMinimo));
  const orden = Object.keys(EXPUESTO); // siempre en el mismo orden: primero las personas
  const partes = [...mayor.values()].filter((e) => e.nivelMinimo === alto).sort((x, y) => orden.indexOf(x.que) - orden.indexOf(y.que));
  return `Junto a ríos en ${COLOR_SONICS[alto]}${conSuDia(partes, ahora)}`;
}

/** Agencias que atienden hoy. Una sin dato vigente no cuenta como abierta ni como perdida: se dice aparte. */
function capacidad(codigo, interno, ahora) {
  if (!interno) return { texto: 'Sin datos internos', perdida: 0 };
  const registro = porLugar(interno, ahora), max = interno.configuracion.maxHoras.continuidad;
  const estados = sedesActivas(interno).filter((s) => s.clase === 'agencia' && depto(s.ubigeo) === codigo)
    .map((s) => registro('continuidad', s.sede)).map((c) => (c && c.estado && c.horas <= max ? c.estado : null));
  if (!estados.length) return { texto: 'Sin agencias en la zona', perdida: 0 };
  const abren = estados.filter((e) => e === 'abierta' || e === 'restringida').length, sinDato = estados.filter((e) => !e).length;
  if (sinDato === estados.length) return { texto: `Sin dato (${sinDato} ${sinDato === 1 ? 'agencia' : 'agencias'})`, perdida: 0 };
  return { texto: `${abren} de ${estados.length} agencias${sinDato ? `; ${sinDato} sin dato` : ''}`, perdida: (estados.length - sinDato - abren) / estados.length };
}

function recuperacion(codigo, interno) {
  if (!interno) return 'Sin datos internos';
  const suyas = new Set(sedesActivas(interno).filter((s) => depto(s.ubigeo) === codigo).map((s) => s.sede));
  const abiertas = interno.registros.filter((r) => r.tipo === 'infraestructura' && suyas.has(r.sede) && r.dano !== 'sin_dano' && !['terminado', 'no_aplica'].includes(r.avance));
  if (!abiertas.length) return 'Nada pendiente';
  const fechas = abiertas.map((r) => r.terminoEstimado).filter(Boolean).sort();
  const hasta = fechas.length === abiertas.length ? `, hasta el ${fechaCorta(fechas.at(-1))}` : ', sin fecha de término';
  return `${abiertas.length} ${abiertas.length === 1 ? 'sede' : 'sedes'}${hasta}`;
}

/** Un nivel rojo del modelo de ríos pesa como la banda de 40 a 59 %: una crecida puede llegar sin que llueva en la
 * ciudad. Es el mayor de dos órdenes, no una suma ni un producto. Provisional, como las bandas. */
export const urgencia = (z) => Math.max(banda(z.p), z.rango);

/** Una fila por departamento con cuatro lecturas y ningún total. Misma urgencia: primero donde falta más capacidad. */
export function zonas(docs, ahora) {
  // `lluvia` viene de mayor a menor: por departamento queda su ciudad con más probabilidad.
  const tabla = new Map(lluvia(docs, ahora).reverse().map((z) => [depto(z.codigo), z]));
  const oficiales = pronosticos(docs.prospectiva, ahora).filter((x) => x.nivel);
  const nombres = new Map([...oficiales, ...pronosticos(docs.prospectiva, ahora)].filter((x) => x.ambito.nivel === 'departamento').map((x) => [x.ambito.codigo, x.ambito.nombre]));
  for (const [codigo, z] of tabla) if (!nombres.has(codigo)) nombres.set(codigo, z.codigo.length > 2 ? `Zona de ${z.nombre}` : z.nombre);
  return [...nombres].map(([codigo, nombre]) => {
    const viene = queViene(codigo, tabla.get(codigo), { oficiales, doc: docs.prospectiva }, ahora), cap = capacidad(codigo, docs.interno, ahora);
    return { codigo, nombre, viene: viene.texto, p: viene.p, rango: viene.rango, expuesto: expuesto(codigo, docs.prospectiva, ahora), capacidad: cap.texto, perdida: internoQueCuenta(docs) ? cap.perdida : 0, recuperar: recuperacion(codigo, docs.interno) };
  }).sort((a, b) => urgencia(b) - urgencia(a) || b.perdida - a.perdida || b.p - a.p || a.nombre.localeCompare(b.nombre, 'es'));
}

// --- Medidas y señales --------------------------------------------------------------------------------------------

export const AREA = { seguridad: 'Seguridad', canales: 'Canales', mantenimiento: 'Mantenimiento', personas: 'Personas', gestion_riesgo: 'Gestión del riesgo', otra: 'Otra área' };
export const MEDIDA = { propuesta: 'Por decidir', aprobada: 'Aprobada', en_curso: 'En curso', terminada: 'Terminada', descartada: 'Descartada' };
export const PLAZO = { corto: 'Corto plazo', mediano: 'Mediano plazo', largo: 'Largo plazo' };
const ORDEN_PLAZO = ['corto', 'mediano', 'largo'];

/** Lo que espera una decisión: una propuesta, o una medida que ya venció. */
const espera = (m) => m.vencida || m.estado === 'propuesta';
export const porDecidir = (lista) => lista.filter((m) => m.estado === 'propuesta').length;

/** Las medidas vivas: primero las que esperan una decisión, de la que vence antes a la que vence después. Una medida vence al
 * terminar su día en Lima. */
export function medidas(interno, ahora) {
  const vivas = (interno?.registros || []).filter((r) => r.tipo === 'medida' && !['terminada', 'descartada'].includes(r.estado));
  return vivas.map((m) => ({ ...m, fecha: m.vence ? fechaConAno(m.vence, ahora) : 'Sin fecha', vencida: Boolean(m.vence) && ahora >= finDelDia(m.vence) }))
    .sort((a, b) => espera(b) - espera(a) || (espera(a) ? (a.vence || '9').localeCompare(b.vence || '9') : 0) || ORDEN_PLAZO.indexOf(a.plazo) - ORDEN_PLAZO.indexOf(b.plazo) || (a.vence || '9').localeCompare(b.vence || '9'));
}

const SENALES = [['Sociales', ['social']], ['Ambientales', ['agua', 'quebradas']], ['Alimentos', ['alimentos']]];

/** Qué señal va: la de más nivel; si ninguna está en aviso, el embalse más vacío, que es el que puede dejar sin agua. */
function primeroSenal(a, b) {
  return (b.rango || 0) - (a.rango || 0) || esEmbalse(b) - esEmbalse(a) || (esEmbalse(a) ? masVacio(a, b) : (b.rango ?? -1) - (a.rango ?? -1));
}

/** Un porcentaje observado se dice; el de un modelo, no: aquí se leería como la probabilidad de que pase. */
function dichoSenal(i, todos) {
  if (esEmbalse(i)) return `Embalse ${i.ambito.nombre}: lleno al ${fmtNumber(i.valor, 1)} %`;
  const calla = i.clase === 'modelo' && i.unidad.includes('%');
  const numero = calla ? '' : cifra(i), nombre = calla ? i.nombre.replace(/\s*%/g, '') : nombreDe(i);
  // El total cuenta también los amarillos: sin decirlo, «1073 distritos» al lado de los 665 en naranja o rojo de «Cómo amaneció» parecía otro dato.
  const rojos = i.familia === 'quebradas-distritos' && i.ambito.codigo === 'PE' ? todos.filter((x) => x.familia === 'aviso-quebradas' && x.rango === 3).length : 0;
  return `${nombre}${numero ? `: ${numero}` : ''}${rojos ? `, ${fmtNumber(rojos)} en rojo` : ''}${nombre.includes(i.ambito.nombre) ? '' : ` (${i.ambito.nombre})`}`;
}

/** Señales que no tienen un modelo detrás: se cuenta lo que hay, sin probabilidad. */
export function senales(docs, ahora) {
  const todos = indicadores(docs, ahora).filter((i) => !esAntiguo(i, ahora) && !esCorte(i));
  // Un aviso oficial, aunque sea amarillo, va antes que el rojo del tablero: los cortes imprevistos los hay casi todos los días.
  const propio = (i) => i.familia === 'agua-imprevistos' && i.ambito.codigo === 'PE' && i.valor > 0;
  const orden = (i) => (i.rango ? i.rango + 1 : propio(i) ? 1 : 0);
  const antes = (i) => orden(i) * 2 + esEvento(i);
  return SENALES.map(([titulo, dimensiones]) => {
    const [i] = todos.filter((x) => dimensiones.includes(x.dimension) && x.estado === 'vigente').sort((a, b) => antes(b) - antes(a) || primeroSenal(a, b) || b.datosHasta.localeCompare(a.datosHasta));
    if (!i) return { titulo, texto: 'Sin dato: se registra a mano', hay: false };
    return { titulo, texto: dichoSenal(i, todos), hay: true, quien: i.institucion, hora: i.datosHasta, boletin: deBoletin(i) };
  });
}

// --- Titular y corridas -------------------------------------------------------------------------------------------

/** Horas de una corrida para confiar en los días 1 a 3. El de ríos del SENAMHI no dice su hora, va con las 00:00, y lo normal es que empiece ayer
 * (``pro_senamhi.sonics``; el de deslizamientos empieza hoy): con 36, cada mediodía la corrida de siempre pasaba a vieja, y el mapa de ríos quitaba el verde de departamentos leídos. */
const HORAS_CORRIDA = { 'senamhi-sonics': 48 }, HORAS_COMUN = 36;
/** Horas desde que empezó la corrida más nueva de lluvia y si ya es vieja. */
export function corridaDe(doc, fuente, ahora) {
  const c = (doc?.corridas || []).filter((x) => !fuente || x.fuente === fuente).sort((a, b) => b.corrida.localeCompare(a.corrida))[0];
  return c ? { ...c, horas: horasDesde(c.corrida, ahora), vieja: c.estado !== 'ok' || horasDesde(c.corrida, ahora) > (HORAS_CORRIDA[c.fuente] ?? HORAS_COMUN) || detenida(doc, ahora) } : null;
}

/** La de más de 50 mm va como la da el modelo. Desde 40 % suele dar de más: del 13 al 27 de diciembre de 2026 dijo 51 % en promedio y pasó 23 de
 * cada 100 veces (docs/tablero/prueba-lluvia.json). Con menos de 40 % no está medido, y no se dice. */
const DE_MAS = 0.4;
const deMas = (p, mm) => (mm === 50 && p >= DE_MAS ? '; el modelo suele dar de más' : '');

/** Lo más importante de los próximos tres días, para el titular y para la banda de la pantalla 1. */
export function proximo(docs, ahora) {
  const candidatos = lluvia(docs, ahora).flatMap((z) => z.dias.slice(0, 4).filter(Boolean).map((c) => ({ zona: z.nombre, c })));
  if (!candidatos.length) return null;
  const mejor = (campo) => candidatos.filter((x) => x.c[campo] !== null).sort((a, b) => b.c[campo] - a.c[campo])[0];
  const extrema = mejor('extrema'), fuerte = mejor('fuerte');
  const usa = extrema && extrema.c.extrema >= 0.05 ? [extrema, 'extrema', 50] : fuerte ? [fuerte, 'fuerte', 20] : null;
  if (!usa) return null;
  const [x, campo, mm] = usa;
  return { zona: x.zona, dia: x.c.x.dia, p: x.c[campo], mm, titular: `${porciento(x.c[campo])} de probabilidad de más de ${mm} mm de lluvia en ${x.zona} ${elDia(x.c.x.dia, ahora)}${deMas(x.c[campo], mm)}`, texto: `${x.c.x.dia === diaLima(ahora) ? 'hoy' : diaSemana(x.c.x.dia)}: ${porciento(x.c[campo])} de pasar de ${mm} mm en ${x.zona}${deMas(x.c[campo], mm)}` };
}

/** ¿Ya hay casos para decir cuánto acierta una fila de la verificación? El panel y su detalle usan la misma regla. */
export const comprobada = (v) => v.casos >= 30 && v.brier !== null;
export const comprobado = (doc) => (doc?.verificacion || []).some(comprobada);
export { enumera };
