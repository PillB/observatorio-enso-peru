// Pantalla 2, «Lo que viene»: probabilidad por zona, exposición, capacidad de hoy, recuperación, medidas y señales.
// Funciones puras, sin HTML. Los días se cuentan desde hoy en Lima, no desde que se armó el documento.
import { fmtNumber } from '../lib/format.js';
import { indicadores } from './afuera.js';
import { porLugar, sedesActivas } from './contraste.js';
import { cifra, enumera, PALABRA } from './modelo1.js';
import { diaLima, diaSemana, fechaCorta, finDelDia, horasDesde, ms, sumaDias } from './tiempo.js';

export const FUERTE = 'lluvia24h>20mm';
export const EXTREMA = 'lluvia24h>50mm';
/** Bandas provisionales para ordenar zonas: menos de 5 %, 5 a 19, 20 a 39, 40 a 59 y 60 o más. */
const CORTES = [0.05, 0.2, 0.4, 0.6];
export const banda = (p) => CORTES.filter((c) => p >= c).length;
export const porciento = (p) => (p < 0.01 ? 'menos de 1 %' : `${Math.round(p * 100)} %`);
const PALABRAS = ['Muy poco probable', 'Poco probable', 'Posible', 'Tan probable como no', 'Probable'];

const p = (x, evento) => x.probabilidades.find((q) => q.evento === evento)?.p ?? null;
const diasEntre = (a, b) => Math.round((ms(`${b}T00:00:00Z`) - ms(`${a}T00:00:00Z`)) / 86400e3);

/** Los pronósticos que todavía sirven, con su distancia a hoy. */
function pronosticos(doc, ahora) {
  const hoy = diaLima(ahora);
  return (doc?.pronosticos || []).map((x) => ({ ...x, en: diasEntre(hoy, x.dia) })).filter((x) => x.en >= 0 && x.en <= 14);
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
export function lluvia({ prospectiva, interno }, ahora) {
  const accion = interno?.configuracion.reglas['P.accion'] ?? 0.2;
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

// --- Riesgo, capacidad y recuperación por zona --------------------------------------------------------------------

const depto = (codigo) => codigo.slice(0, 2);
const QUE = { inundacion_fluvial: 'ríos', movimiento_masa: 'deslizamientos', quebrada: 'quebradas', dengue: 'dengue' };

function queViene(codigo, zona, oficiales) {
  const partes = [];
  const mejor = zona?.dias.filter((c) => c && c.fuerte !== null).sort((a, b) => b.fuerte - a.fuerte)[0];
  if (mejor) partes.push(`${porciento(mejor.fuerte)} de más de 20 mm el ${diaSemana(mejor.x.dia)}`);
  const [peor] = oficiales.filter((x) => depto(x.ambito.codigo) === codigo && x.nivel?.rango).sort((a, b) => b.nivel.rango - a.nivel.rango || a.en - b.en);
  if (peor) partes.push(`${QUE[peor.peligro] || 'lluvia'} en ${PALABRA[peor.nivel.rango].toLowerCase()} el ${diaSemana(peor.dia)}${peor.clase === 'aviso_oficial' ? '' : ' (modelo)'}`);
  return { texto: partes.join('; ') || 'Sin proyección para esta zona', p: mejor ? mejor.fuerte : 0, rango: peor ? peor.nivel.rango : 0 };
}

const EXPUESTO = { establecimientos_salud: 'centros de salud', centros_poblados: 'centros poblados', escuelas: 'escuelas', vias_km: 'km de vía' };

function expuesto(codigo, doc, ahora) {
  const hoy = diaLima(ahora), mayor = new Map();
  for (const e of (doc?.expuestos || []).filter((x) => depto(x.ambito.codigo) === codigo && x.dia >= hoy && x.cantidad > 0)) {
    if (!mayor.has(e.que) || e.cantidad > mayor.get(e.que).cantidad) mayor.set(e.que, e);
  }
  const partes = [...mayor.values()].map((e) => `${fmtNumber(e.cantidad)} de ${fmtNumber(e.total)} ${EXPUESTO[e.que] || e.que.replaceAll('_', ' ')} en nivel ${e.nivelMinimo}`);
  return partes.join('; ') || 'Nada en el nivel más alto del modelo';
}

/** Agencias que atienden hoy. Una sin dato vigente no cuenta como capacidad: se dice aparte. */
function capacidad(codigo, interno, ahora) {
  if (!interno) return { texto: 'Sin datos internos', perdida: 0 };
  const registro = porLugar(interno, ahora), max = interno.configuracion.maxHoras.continuidad;
  const estados = sedesActivas(interno).filter((s) => s.clase === 'agencia' && depto(s.ubigeo) === codigo)
    .map((s) => registro('continuidad', s.sede)).map((c) => (c && c.estado && c.horas <= max ? c.estado : null));
  if (!estados.length) return { texto: 'Sin agencias en la zona', perdida: 0 };
  const abren = estados.filter((e) => e === 'abierta' || e === 'restringida').length, sinDato = estados.filter((e) => !e).length;
  return { texto: `${abren} de ${estados.length} agencias${sinDato ? `; ${sinDato} sin dato` : ''}`, perdida: 1 - abren / estados.length };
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
  const tabla = new Map(lluvia(docs, ahora).map((z) => [depto(z.codigo), z]));
  const oficiales = pronosticos(docs.prospectiva, ahora).filter((x) => x.nivel);
  const nombres = new Map([...oficiales, ...pronosticos(docs.prospectiva, ahora)].filter((x) => x.ambito.nivel === 'departamento').map((x) => [x.ambito.codigo, x.ambito.nombre]));
  for (const [codigo, z] of tabla) if (!nombres.has(codigo)) nombres.set(codigo, z.nombre);
  return [...nombres].map(([codigo, nombre]) => {
    const viene = queViene(codigo, tabla.get(codigo), oficiales), cap = capacidad(codigo, docs.interno, ahora);
    return { codigo, nombre, viene: viene.texto, p: viene.p, rango: viene.rango, expuesto: expuesto(codigo, docs.prospectiva, ahora), capacidad: cap.texto, perdida: cap.perdida, recuperar: recuperacion(codigo, docs.interno) };
  }).sort((a, b) => urgencia(b) - urgencia(a) || b.perdida - a.perdida || b.p - a.p || a.nombre.localeCompare(b.nombre, 'es'));
}

// --- Medidas y señales --------------------------------------------------------------------------------------------

export const AREA = { seguridad: 'Seguridad', canales: 'Canales', mantenimiento: 'Mantenimiento', personas: 'Personas', gestion_riesgo: 'Gestión del riesgo', otra: 'Otra área' };
export const PLAZO = { corto: 'Corto plazo', mediano: 'Mediano plazo', largo: 'Largo plazo' };
const ORDEN_PLAZO = ['corto', 'mediano', 'largo'];

/** Las medidas vivas, las vencidas primero. Una medida vence al terminar su día en Lima. */
export function medidas(interno, ahora) {
  const vivas = (interno?.registros || []).filter((r) => r.tipo === 'medida' && !['terminada', 'descartada'].includes(r.estado));
  return vivas.map((m) => ({ ...m, vencida: Boolean(m.vence) && ahora >= finDelDia(m.vence) }))
    .sort((a, b) => b.vencida - a.vencida || ORDEN_PLAZO.indexOf(a.plazo) - ORDEN_PLAZO.indexOf(b.plazo) || (a.vence || '9').localeCompare(b.vence || '9'));
}

const SENALES = [['Sociales', ['social']], ['Ambientales', ['agua', 'quebradas']], ['Alimentos', ['alimentos']], ['Producción', []]];

/** Señales que no tienen un modelo detrás: se cuenta lo que hay, sin probabilidad ni porcentaje. */
export function senales(docs, ahora) {
  const todos = indicadores(docs, ahora);
  return SENALES.map(([titulo, dimensiones]) => {
    const [i] = todos.filter((x) => dimensiones.includes(x.dimension) && x.estado === 'vigente').sort((a, b) => (b.rango ?? -1) - (a.rango ?? -1));
    if (!i) return { titulo, texto: 'Sin dato: se registra a mano', hay: false };
    const numero = i.unidad.includes('%') ? '' : cifra(i);
    return { titulo, texto: `${i.nombre.replace(/\s*%/g, '')}${numero ? `: ${numero}` : ''} (${i.ambito.nombre})`, hay: true };
  });
}

// --- Titular y corridas -------------------------------------------------------------------------------------------

/** Horas desde que empezó la corrida más nueva de lluvia y si ya es vieja para confiar en los días 1 a 3. */
export function corridaDe(doc, fuente, ahora) {
  const c = (doc?.corridas || []).filter((x) => !fuente || x.fuente === fuente).sort((a, b) => b.corrida.localeCompare(a.corrida))[0];
  return c ? { ...c, horas: horasDesde(c.corrida, ahora), vieja: c.estado !== 'ok' || horasDesde(c.corrida, ahora) > 36 } : null;
}

/** Lo más importante de los próximos tres días, para el titular y para la banda de la pantalla 1. */
export function proximo(docs, ahora) {
  const candidatos = lluvia(docs, ahora).flatMap((z) => z.dias.slice(0, 4).filter(Boolean).map((c) => ({ zona: z.nombre, c })));
  if (!candidatos.length) return null;
  const mejor = (campo) => candidatos.filter((x) => x.c[campo] !== null).sort((a, b) => b.c[campo] - a.c[campo])[0];
  const extrema = mejor('extrema'), fuerte = mejor('fuerte');
  const usa = extrema && extrema.c.extrema >= 0.05 ? [extrema, 'extrema', 50] : fuerte ? [fuerte, 'fuerte', 20] : null;
  if (!usa) return null;
  const [x, campo, mm] = usa;
  return { zona: x.zona, dia: x.c.x.dia, p: x.c[campo], mm, titular: `${porciento(x.c[campo])} de probabilidad de más de ${mm} mm de lluvia en ${x.zona} el ${diaSemana(x.c.x.dia)}`, texto: `${diaSemana(x.c.x.dia)}: ${porciento(x.c[campo])} de pasar de ${mm} mm en ${x.zona}` };
}

export const calibrados = (doc) => (doc?.pronosticos || []).some((x) => x.calibrado);
export { enumera };
