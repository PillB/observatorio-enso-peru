// Alimentos y combustibles (#/publico/alimentos): qué nivel tiene cada tema en cada departamento, qué se suma y qué se dice.
// Funciones puras, sin HTML. Los niveles son criterio del equipo, no de una institución. Reglas y fuentes: docs/tablero/alimentos.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { quinto } from '../capas.js';
import { DIA, fechaCorta, finDelDia } from '../tiempo.js';

const NBSP = '\u00a0';
export const pct = (v, dec = 1) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmtNumber(Math.abs(v), dec)}${NBSP}%`;
const entero = (v) => `${fmtNumber(v)}${NBSP}%`;
export const cuantos = (n, uno, varios) => `${fmtNumber(n)} ${n === 1 ? uno : varios}`;
/** «Piura, Lambayeque y Tumbes». */
export const lista = (l) => (l.length < 2 ? l.join('') : `${l.slice(0, -1).join(', ')} y ${l.at(-1)}`);
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);

// --- Un nivel por tema y departamento: {nivel, dice}. ``nivel`` null: no hay dato -------------------------------------------

const cerradas = (d) => d.acceso.entradas.filter((e) => e.estado === 'cerrada').length;

/** Las entradas propias: rutas nacionales que cruzan su límite. No importa si se llega a Lima. */
function acceso(d) {
  const { red, entradas } = d.acceso, n = cerradas(d);
  if (red === 'sin_via') return { nivel: null, dice: 'sin carretera al resto del país; se llega por río o aire' };
  if (red === 'aislado') return { nivel: 3, dice: 'aislado: ninguna carretera lo une a otro departamento' };
  if (!n) return { nivel: 0, dice: `sus ${entradas.length} entradas, sin cierre reportado` };
  return { nivel: 2 * n >= entradas.length ? 2 : 1, dice: `${n} de ${entradas.length} entradas cerradas` };
}

/** Desde cuántos puntos sobre el alza del país sube cada nivel, y desde cuánta inseguridad alimentaria se agrega uno. */
export const SOBRE_EL_PAIS = [2, 4];
export const INSEGURIDAD = 28.6;
function alimentos(d, pais) {
  const mas = +(d.canasta.anual - pais.canasta.anual).toFixed(2), alza = SOBRE_EL_PAIS.filter((c) => mas >= c).length;
  const dificil = d.inseguridad > INSEGURIDAD;
  return { nivel: Math.min(2, alza + dificil), dice: `canasta ${pct(d.canasta.anual)} en un año; inseguridad alimentaria, ${fmtNumber(d.inseguridad, 1)}${NBSP}%` };
}

const combustible = (d) => (d.emergencia.length ? { nivel: 2, dice: 'emergencia propia de gas natural' } : { nivel: 0, dice: 'sin emergencia propia' });

function produccion(d) {
  if (!d.produccion) return { nivel: null, dice: 'sin producción agrícola registrada' };
  const n = d.produccion.caidas.length;
  return { nivel: n >= 3 ? 2 : Math.min(n, 1), dice: n ? cuantos(n, 'caída grave', 'caídas graves') : 'sin caídas graves' };
}

export const AREA = 30;
function cultivos(d) {
  if (!d.cultivos) return { nivel: null, dice: 'el SENAMHI no traza cultivos aquí' };
  const muy = d.cultivos.filter((c) => c.muyAlto >= AREA), alto = d.cultivos.filter((c) => c.alto + c.muyAlto >= AREA), [peor] = d.cultivos;
  const dice = `${peor.cultivo.toLowerCase()}, ${entero(peor.alto + peor.muyAlto)} de su área en riesgo alto o muy alto`;
  return { nivel: muy.length ? 2 : +(alto.length > 0), dice };
}

/** Los temas, en el orden en que salen. ``fuentes``: las que lo sostienen; si una venció, el tema no se suma. */
export const TEMAS = [
  { id: 'acceso', nombre: 'Vías de acceso', corto: 'Vías', fuentes: ['acceso'], nivel: acceso, regla: '1: alguna entrada cerrada; 2: la mitad o más; 3: aislado. Son sus propias entradas: las rutas nacionales que cruzan su límite. Una cuenta como cerrada si hay un corte entre las capitales de las dos provincias que une.' },
  { id: 'alimentos', nombre: 'Precio de los alimentos', corto: 'Precio', fuentes: ['canasta', 'pobreza', 'inseguridad'], nivel: alimentos, regla: `1: la canasta sube en un año ${SOBRE_EL_PAIS[0]} puntos más que la del país; 2: ${SOBRE_EL_PAIS[1]} puntos más. Se agrega 1 si la inseguridad alimentaria pasa de ${fmtNumber(INSEGURIDAD, 1)}${NBSP}%, sin pasar de 2. La canasta es una estimación: la línea de pobreza de 2025 por el alza de precios de su ciudad, para cuatro personas.` },
  { id: 'combustible', nombre: 'Combustible', corto: 'Comb.', fuentes: ['combustible'], nivel: combustible, regla: '2: el MINEM declaró una emergencia para ese departamento. La emergencia nacional rige en todos y no se suma.' },
  { id: 'produccion', nombre: 'Producción agrícola', corto: 'Prod.', fuentes: ['produccion'], nivel: produccion, regla: `1: una o dos caídas graves de un alimento básico frente al año anterior; 2: tres o más. Cuentan las de 10${NBSP}% y 500 toneladas o más, con puntos por la caída, las toneladas y su peso en el país.` },
  { id: 'cultivos', nombre: 'Riesgo de cultivos por clima', corto: 'Cultivos', fuentes: ['cultivos'], nivel: cultivos, regla: `1: algún cultivo tiene ${AREA}${NBSP}% o más de su área en riesgo alto o muy alto; 2: ${AREA}${NBSP}% o más en riesgo muy alto. Es un pronóstico del mes, no un daño.` },
];

// --- Vigencia ---------------------------------------------------------------------------------------------------------------

/** Una foto no se vuelve cierta por seguir publicada: pasado su plazo, la fuente está atrasada. */
export const vigente = (f, ahora) => ahora <= finDelDia(f.datosHasta) + f.maxDias * DIA;
const fuentesDe = (t, doc) => t.fuentes.map((id) => doc.fuentes.find((f) => f.id === id));

// --- El panorama ------------------------------------------------------------------------------------------------------------

/** Lo peor primero: lo aislado, después la suma, y con la misma suma, el peor acceso. */
const porGravedad = (a, b) => b.aislado - a.aislado || b.suma - a.suma || (b.temas.acceso.nivel ?? -1) - (a.temas.acceso.nivel ?? -1) || a.nombre.localeCompare(b.nombre, 'es');

function fila(d, doc, van) {
  const temas = Object.fromEntries(TEMAS.map((t) => [t.id, t.nivel(d, doc.nacional)])), suman = TEMAS.filter((t) => van.has(t.id));
  return { codigo: d.codigo, nombre: DEP_NAMES[d.codigo], d, temas, aislado: van.has('acceso') && temas.acceso.nivel === 3, suma: suman.reduce((n, t) => n + (temas[t.id].nivel ?? 0), 0) };
}

/** Todo lo que muestra la página. Un tema atrasado enseña lo último que se supo, con su fecha, pero no entra en la suma. */
export function panorama(doc, ahora) {
  const temas = TEMAS.map((t) => {
    const suyas = fuentesDe(t, doc), viejas = suyas.filter((f) => !vigente(f, ahora));
    return { ...t, atrasado: viejas.length > 0, hasta: (viejas[0] || suyas[0]).datosHasta, url: suyas[0].url, institucion: suyas[0].institucion };
  });
  const van = new Set(temas.filter((t) => !t.atrasado).map((t) => t.id));
  const filas = doc.departamentos.map((d) => fila(d, doc, van)).sort(porGravedad);
  return { doc, temas: temas.map((t) => ({ ...t, ...cifra(t, doc, filas) })), filas, maximo: 3 * van.size, frase: frase(filas, temas[0]) };
}

function frase(filas, vias) {
  const nombres = (n) => filas.filter((f) => f.temas.acceso.nivel === n).map((f) => f.nombre), [solos, medios] = [nombres(3), nombres(2)];
  const partes = [solos.length ? `${lista(solos)} ${solos.length > 1 ? 'están aislados' : 'está aislado'} por carretera` : '', medios.length ? `${lista(medios)} ${medios.length > 1 ? 'tienen' : 'tiene'} cerradas la mitad o más de sus entradas` : ''].filter(Boolean);
  const dicho = partes.join('; ') || 'ningún departamento tiene cerradas la mitad o más de sus entradas';
  return vias.atrasado ? `Al ${fechaCorta(vias.hasta)}, y sin dato más nuevo: ${dicho}` : mayuscula(dicho);
}

// --- La cifra de cada tema --------------------------------------------------------------------------------------------------

const conNivel = (filas, id, n) => filas.filter((f) => (f.temas[id].nivel ?? 0) >= n);
const CIFRA = {
  acceso: (doc, filas) => [filas.reduce((n, f) => n + cerradas(f.d), 0), 'entradas a departamentos cerradas', `En ${conNivel(filas, 'acceso', 1).length} departamentos. Una vía entre dos departamentos cuenta en los dos.`],
  alimentos: (doc) => [`S/ ${fmtNumber(doc.nacional.canasta.familia)}`, 'canasta al mes, cuatro personas', `${pct(doc.nacional.canasta.anual)} en un año, en el país. Estimación.`],
  combustible: (doc, filas) => [conNivel(filas, 'combustible', 2).length, 'departamentos con emergencia de gas', `${lista(conNivel(filas, 'combustible', 2).map((f) => f.nombre).sort((a, b) => a.localeCompare(b, 'es')))}. Además rige la nacional.`],
  produccion: (doc, filas) => [filas.reduce((n, f) => n + (f.d.produccion?.caidas.length ?? 0), 0), 'caídas graves de un alimento básico', `En ${conNivel(filas, 'produccion', 1).length} departamentos, frente al año anterior.`],
  cultivos: (doc, filas) => [conNivel(filas, 'cultivos', 2).length, 'departamentos con un cultivo en riesgo muy alto', `En ${AREA}${NBSP}% o más del área de ese cultivo.`],
};
function cifra(t, doc, filas) {
  const [grande, que, nota] = CIFRA[t.id](doc, filas);
  return { grande: String(grande), que, nota };
}

// --- El mapa ----------------------------------------------------------------------------------------------------------------

/** Una capa con la forma que dibuja mapa.js. Sin tema, la suma en cinco tonos, como «Temas juntos» de «Cómo amaneció». */
export function capa(p, id) {
  const t = p.temas.find((x) => x.id === id);
  const deptos = new Map(p.filas.map((f) => [f.codigo, t ? deTema(f.temas[id]) : { tramo: quinto(f.suma, p.maximo), valor: f.suma, temas: f.suma ? [1] : [], lider: f.aislado, dice: `intensidad ${f.suma} de ${p.maximo}${f.aislado ? ', aislado' : ''}` }]));
  return { id: `alimentos-${id || 'temas'}`, titulo: t ? t.nombre : 'Temas juntos', niveles: t ? 'nivel' : 'temas', maximo: p.maximo, deptos, finos: new Map() };
}
const deTema = ({ nivel, dice }) => (nivel === null ? null : { rango: nivel, dice });

/** La dirección guarda qué se mira: «24» o «24/cultivos» o «cultivos». Lo que no se entiende se ignora. */
export function pedido(resto) {
  const partes = resto.split('/');
  return { depto: partes.find((x) => x in DEP_NAMES) || '', tema: partes.find((x) => TEMAS.some((t) => t.id === x)) || '' };
}
export const direccion = (depto, tema) => [depto, tema].filter(Boolean).join('/');
