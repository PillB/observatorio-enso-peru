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

/** Lo que dice cada nivel de este tablero. No son avisos oficiales: por eso van en contorno y con otra palabra que «Naranja» o «Rojo». */
export const NIVEL = ['Sin señal', 'Vigilar', 'Alto', 'Muy alto'];

// --- Un nivel por tema y departamento: {nivel, dice}. ``nivel`` null: no hay dato -------------------------------------------

const con = (d, estado) => d.acceso.entradas.filter((e) => e.estado === estado).length;
const cerradas = (d) => con(d, 'cerrada');
/** Sin ninguna entrada nacional abierta. Lo deduce de sus entradas, y no de una etiqueta del documento. */
const sinEntrada = (d) => d.acceso.entradas.length > 0 && cerradas(d) === d.acceso.entradas.length;

/** «sus 3 entradas, restringidas», «1 de 6 entradas cerradas; 2 restringidas». */
function diceEntradas(d) {
  const n = d.acceso.entradas.length, c = cerradas(d), r = con(d, 'restringida');
  if (!c && !r) return `sus ${n} entradas, sin cierre reportado`;
  if (!c) return r === n ? `sus ${n} entradas, restringidas` : `${r} de ${n} entradas restringidas; ninguna cerrada`;
  return `${c} de ${n} entradas cerradas${r ? `; ${r} ${r === 1 ? 'restringida' : 'restringidas'}` : ''}`;
}

/** Arequipa tiene muchas salidas: aunque el cálculo lo diera, la página cuenta sus entradas y no habla de aislamiento. */
const SIN_ESA_PALABRA = new Set(['04']);
/** Con una vía menor en el mapa, un lugar no está aislado: es probable que quede así. Con ninguna conocida se dice lo mismo, porque el mapa no trae todas. */
function diceSinEntrada(d) {
  const cuales = d.acceso.entradas.length === 1 ? 'su única entrada nacional está cerrada' : `sus ${d.acceso.entradas.length} entradas nacionales están cerradas`;
  return SIN_ESA_PALABRA.has(d.codigo) ? cuales : `muy alta probabilidad de aislamiento: ${cuales}`;
}

/** Las entradas propias: rutas nacionales que cruzan su límite. No importa si se llega a Lima. */
function acceso(d) {
  const n = d.acceso.entradas.length, c = cerradas(d);
  if (d.acceso.red === 'sin_via' && !c) return { nivel: null, dice: `sin carretera del resto del país a su capital, que se abastece por río y aire${n ? `; a otras provincias, ${diceEntradas(d)}` : ''}` };
  if (sinEntrada(d)) return { nivel: 3, dice: diceSinEntrada(d) };
  const algo = c > 0 || con(d, 'restringida') === n;
  return { nivel: c && 2 * c >= n ? 2 : +algo, dice: diceEntradas(d) };
}

/** Desde cuántos puntos sobre el alza del país sube cada nivel, y desde cuánta inseguridad alimentaria se agrega uno. */
export const SOBRE_EL_PAIS = [2, 4];
export const INSEGURIDAD = 28.6;
const deInseguridad = (v, sube) => (v === null ? 'sin dato de inseguridad alimentaria' : `inseguridad alimentaria, ${fmtNumber(v, 1)}${NBSP}%${sube ? ', que sube un nivel' : ''}`);
function alimentos(d, pais) {
  if (d.canasta.anual === null) return { nivel: null, dice: 'sin dato del alza de precios' };
  const mas = +(d.canasta.anual - pais.canasta.anual).toFixed(2), alza = SOBRE_EL_PAIS.filter((c) => mas >= c).length;
  const dificil = (d.inseguridad ?? 0) > INSEGURIDAD;
  return { nivel: Math.min(2, alza + dificil), dice: `alza de precios de todo el consumo, ${pct(d.canasta.anual)} en un año; ${deInseguridad(d.inseguridad, dificil && alza < 2)}` };
}

/** La nacional rige también donde no hay una propia: ahí no se pinta de verde. */
function combustible(d, pais) {
  if (d.emergencia.length) return { nivel: 2, dice: 'emergencia propia de gas natural, además de la nacional' };
  return pais.emergencia.length ? { nivel: 1, dice: 'rige la emergencia nacional; sin una propia' } : { nivel: 0, dice: 'sin emergencia declarada' };
}

function produccion(d) {
  if (!d.produccion) return { nivel: null, dice: 'sin producción agrícola registrada' };
  const n = d.produccion.caidas.length;
  return { nivel: n >= 3 ? 2 : Math.min(n, 1), dice: n ? cuantos(n, 'caída grave de un alimento básico', 'caídas graves de alimentos básicos') : 'ningún alimento básico con una caída grave' };
}

export const AREA = 30;
const enRiesgo = (c) => c.alto + c.muyAlto;
const mayor = (l, de) => l.reduce((a, b) => (de(b) > de(a) ? b : a));
/** Nombra el cultivo y la categoría que dieron el nivel, que no siempre son los del área más grande. */
function cultivos(d) {
  if (!d.cultivos?.length) return { nivel: null, dice: 'el SENAMHI no traza cultivos aquí' };
  const muy = mayor(d.cultivos, (c) => c.muyAlto), los = mayor(d.cultivos, enRiesgo);
  if (muy.muyAlto >= AREA) return { nivel: 2, dice: `${muy.cultivo.toLowerCase()}, ${entero(muy.muyAlto)} de su área en riesgo muy alto` };
  return { nivel: +(enRiesgo(los) >= AREA), dice: `${los.cultivo.toLowerCase()}, ${entero(enRiesgo(los))} de su área en riesgo alto o muy alto` };
}

/** Los temas, en el orden en que salen. ``fuentes``: las que lo sostienen; si una venció, el tema no se suma, salvo que
 * ``persista``: una vía cerrada sigue cerrada hasta que un reporte más nuevo diga otra cosa. ``tope``: el nivel más alto al que puede llegar. */
export const TEMAS = [
  { id: 'acceso', nombre: 'Vías de acceso', corto: 'Vías', tope: 3, fuentes: ['acceso'], nivel: acceso, persiste: true, regla: '1: alguna entrada cerrada, o todas restringidas; 2: cerrada la mitad o más; 3: cerradas todas. Son sus propias entradas: las rutas nacionales que cruzan su límite. Una cuenta como cerrada si hay un corte entre las capitales de las dos provincias que une. Lo calcula el equipo con el reporte del MTC; no es una declaración oficial.' },
  { id: 'alimentos', nombre: 'Precio de los alimentos', corto: 'Precio', tope: 2, fuentes: ['canasta', 'pobreza', 'inseguridad'], nivel: alimentos, regla: `1: los precios de todo el consumo suben en un año ${SOBRE_EL_PAIS[0]} puntos más que en el país; 2: ${SOBRE_EL_PAIS[1]} puntos más. Se agrega 1 si la inseguridad alimentaria pasa de ${fmtNumber(INSEGURIDAD, 1)}${NBSP}%, sin pasar de 2. La canasta es una estimación: la línea de pobreza de 2025 por el alza de precios de su ciudad, para cuatro personas.` },
  { id: 'combustible', nombre: 'Combustible', corto: 'Comb.', tope: 2, fuentes: ['combustible'], nivel: combustible, regla: '1: rige la emergencia nacional de combustibles; 2: el MINEM declaró además una para ese departamento.' },
  { id: 'produccion', nombre: 'Producción agrícola', corto: 'Prod.', tope: 2, fuentes: ['produccion'], nivel: produccion, regla: `1: una o dos caídas graves de un alimento básico frente al año anterior; 2: tres o más. Es grave si pierde 2 000 toneladas o más, pesa en el país o en su departamento y suma 5 puntos o más: de 1 a 3 por el porcentaje (desde 10, 20 y 35${NBSP}%), de 1 a 3 por las toneladas (desde 2 000, 10 000 y 50 000) y 1 o 2 por su peso (3${NBSP}% del país o 5${NBSP}% del departamento; 10 o 15${NBSP}%). Mira cada producto y no el valor total, que puede caer por uno que no es un alimento básico.` },
  { id: 'cultivos', nombre: 'Riesgo de cultivos por clima', corto: 'Cultivos', tope: 2, fuentes: ['cultivos'], nivel: cultivos, regla: `1: algún cultivo tiene ${AREA}${NBSP}% o más de su área en riesgo alto o muy alto; 2: ${AREA}${NBSP}% o más en riesgo muy alto. Es un pronóstico del mes, no un daño.` },
];

// --- Vigencia ---------------------------------------------------------------------------------------------------------------

/** Una foto no se vuelve cierta por seguir publicada: pasado su plazo, la fuente está atrasada. */
export const vigente = (f, ahora) => ahora <= finDelDia(f.datosHasta) + f.maxDias * DIA;
const fuentesDe = (t, doc) => t.fuentes.map((id) => doc.fuentes.find((f) => f.id === id));

// --- El panorama ------------------------------------------------------------------------------------------------------------

/** Lo peor primero: lo que se quedó sin entrada nacional abierta; después, qué parte de lo que se sabe está en alerta, y no la suma a secas: con ella, un tema sin dato
 * valdría cero y el lugar se vería mejor de lo que se sabe. Si empatan, el peor acceso. */
const porGravedad = (a, b) => b.aislado - a.aislado || b.parte - a.parte || (b.temas.acceso.nivel ?? -1) - (a.temas.acceso.nivel ?? -1) || a.nombre.localeCompare(b.nombre, 'es');

const topeDe = (temas) => temas.reduce((n, t) => n + t.tope, 0);

/** Que un dato venza no quita una alerta sin resolver: solo un dato más nuevo la quita. Pero un «sin señal» vencido ya no se afirma. */
function sinConfirmar(t, n) {
  if (!t.atrasado || !t.persiste || n.nivel === null) return n;
  const dice = `${n.dice}; al ${fechaCorta(t.hasta)}, sin confirmar`;
  return n.nivel ? { nivel: n.nivel, dice, viejo: true } : { nivel: null, dice, viejo: true };
}

function fila(d, doc, todos) {
  const temas = Object.fromEntries(todos.map((t) => [t.id, sinConfirmar(t, t.nivel(d, doc.nacional))])), suman = todos.filter((t) => t.suma);
  const hay = suman.filter((t) => temas[t.id].nivel !== null), suma = hay.reduce((n, t) => n + temas[t.id].nivel, 0), de = topeDe(hay);
  return { codigo: d.codigo, nombre: DEP_NAMES[d.codigo], d, temas, aislado: temas.acceso.nivel === 3, suma, de, parte: de ? suma / de : 0, faltan: suman.filter((t) => !hay.includes(t)).map((t) => t.nombre) };
}

/** Todo lo que muestra la página. Un tema atrasado enseña lo último que se supo, con su fecha. Entra en la suma solo si ``persiste``. */
export function panorama(doc, ahora) {
  const temas = TEMAS.map((t) => {
    const suyas = fuentesDe(t, doc), viejas = suyas.filter((f) => !vigente(f, ahora)), atrasado = viejas.length > 0;
    return { ...t, atrasado, suma: !atrasado || Boolean(t.persiste), hasta: (viejas[0] || suyas[0]).datosHasta, url: suyas[0].url, institucion: suyas[0].institucion };
  });
  const filas = doc.departamentos.map((d) => fila(d, doc, temas)).sort(porGravedad);
  return { doc, temas: temas.map((t) => ({ ...t, ...cifra(t, doc, filas) })), filas, maximo: topeDe(temas.filter((t) => t.suma)), frase: frase(filas, temas[0]) };
}

const sonDe = (l, uno, varios) => (l.length ? `${lista(l.map((f) => f.nombre))} ${l.length > 1 ? varios : uno}` : '');
/** El titular es un cálculo del equipo, y lo dice. */
function frase(filas, vias) {
  const solos = filas.filter((f) => f.aislado), otro = (f) => SIN_ESA_PALABRA.has(f.codigo), medios = filas.filter((f) => f.temas.acceso.nivel === 2 || (f.aislado && otro(f)));
  const partes = [sonDe(solos.filter((f) => !otro(f)), 'tiene', 'tienen') && `${sonDe(solos.filter((f) => !otro(f)), 'tiene', 'tienen')} muy alta probabilidad de aislamiento por carretera`, medios.length && `${sonDe(medios, 'tiene', 'tienen')} cerradas la mitad o más de sus entradas`].filter(Boolean);
  const dicho = partes.join('; ') || 'ningún departamento tiene cerradas la mitad o más de sus entradas';
  return `Según nuestro cálculo${vias.atrasado ? `, al ${fechaCorta(vias.hasta)} y sin confirmar desde entonces` : ''}: ${dicho}`;
}

// --- La cifra de cada tema --------------------------------------------------------------------------------------------------

const conNivel = (filas, id, n) => filas.filter((f) => (f.temas[id].nivel ?? 0) >= n);
const CIFRA = {
  acceso: (doc, filas) => [filas.reduce((n, f) => n + cerradas(f.d), 0), 'entradas a departamentos cerradas', `En ${filas.filter((f) => cerradas(f.d)).length} departamentos; una vía entre dos cuenta en los dos. El MTC cuenta tramos, no entradas.`],
  alimentos: (doc) => [`S/ ${fmtNumber(doc.nacional.canasta.familia)}`, 'canasta al mes, cuatro personas', `${pct(doc.nacional.canasta.anual)} en un año, en el país. Estimación.`],
  combustible: (doc, filas) => [conNivel(filas, 'combustible', 2).length, 'departamentos con emergencia de gas', `${lista(conNivel(filas, 'combustible', 2).map((f) => f.nombre).sort((a, b) => a.localeCompare(b, 'es')))}. En los demás rige solo la nacional.`],
  produccion: (doc, filas) => [filas.reduce((n, f) => n + (f.d.produccion?.caidas.length ?? 0), 0), 'caídas graves de un alimento básico', `En ${conNivel(filas, 'produccion', 1).length} departamentos, de enero a setiembre frente al año anterior.`],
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
  const deptos = new Map(p.filas.map((f) => [f.codigo, t ? deTema(f.temas[id]) : deSuma(f)]));
  return { id: `alimentos-${id || 'temas'}`, titulo: t ? t.nombre : 'Temas juntos', niveles: t ? 'nivel' : 'temas', maximo: p.maximo, deptos, finos: new Map() };
}
/** Un tema sin dato no suma ni resta: el tono es la parte de lo que se sabe, y el asterisco avisa que falta algo. */
const deSuma = (f) => (f.de ? { tramo: quinto(f.suma, f.de), valor: `${f.suma}${f.faltan.length ? '*' : ''}`, temas: f.suma ? [1] : [], lider: f.aislado, dice: `suma ${dichaSuma(f)}${f.aislado ? '; sin entrada nacional abierta' : ''}` } : null);
export const dichaSuma = (f) => `${f.suma} de ${f.de}${f.faltan.length ? `, sin dato de ${lista(f.faltan.map((t) => t.toLowerCase()))}` : ''}`;
const deTema = ({ nivel, dice }) => (nivel === null ? null : { rango: nivel, palabra: NIVEL[nivel], dice });

/** La dirección guarda qué se mira: «24» o «24/cultivos» o «cultivos». Lo que no se entiende se ignora. */
export function pedido(resto) {
  const partes = resto.split('/');
  return { depto: partes.find((x) => Object.hasOwn(DEP_NAMES, x)) || '', tema: partes.find((x) => TEMAS.some((t) => t.id === x)) || '' };
}
export const direccion = (depto, tema) => [depto, tema].filter(Boolean).join('/');
