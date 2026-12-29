// De la vista completa a la que se dibuja: qué temas se ven, en qué orden y en qué secciones. No cambia ningún dato ni la
// vista original: el titular, el detalle, la hoja impresa y el Modo sala salen siempre de la completa.
import { FISICAS } from './afuera.js';
import { rangoDe, ultimoRango } from './modelo1.js';
import { AL_MENOS, FILAS_AFUERA } from './paneles.js';
import { conOculto, enOrden, renglones } from './preferencias.js';

// --- Lo que no se puede quitar de la vista --------------------------------------------------------------------------

/** Lo que se ve siempre, sea cual sea su nivel. Los muertos y desaparecidos no llevan color oficial, y el estado de El Niño
 * tampoco: de 3 a 600, o de «No activo» a «Alerta», ninguna regla de niveles los traería de vuelta. Y cuántas agencias
 * atienden es lo primero que se pregunta. */
const FIJOS = ['impacto', 'enfen', 'continuidad'];
export const esFijo = (id) => FIJOS.includes(id);

/** Los grupos en que «Afuera» puede venir partido y que sí admiten quitar temas. Uno que no se conoce no lo admite. */
const SIN_URGENCIA = ['riesgo', 'calma'];

/** Naranja o rojo hoy, o lo último que se supo, o una crisis en curso. */
export const esAlta = (f) => ultimoRango(f) >= 2 || Boolean(f.grupo && !SIN_URGENCIA.includes(f.grupo));

const sinSaber = (x) => ['sin_dato', 'atrasado'].includes(x.chip) || Boolean(x.falta) || Boolean(x.vencidos);
/** Cuánto pesa un tema o un bloque que se puede quitar: 2 en amarillo, 1 si le falta un dato, 0 lo demás. */
export const gravedad = (x) => (x.chip === 'r1' ? 2 : Number(sinSaber(x)));

/** Los temas que estuvieron altos en esta visita y no se sabe que hayan bajado, porque su fuente dejó de nombrarlos: a cada uno,
 * el último nivel que se le conoció. */
export function recuerda(filas, antes) {
  const bajo = (f) => ['r0', 'r1'].includes(f.chip) && !f.falta, son = new Map(antes);
  for (const f of filas) {
    if (esAlta(f)) son.set(f.id, Math.max(2, ultimoRango(f)));
    else if (bajo(f)) son.delete(f.id);
  }
  return son;
}

/** Lo que se quitó pesando algo y hoy no pesa nada, se anota sin peso: si después sube, es un aviso nuevo y vuelve. */
export function aligera(pref, { filas, bloques }, altos) {
  const quedan = { temas: filas.filter((f) => !esAlta(f) && !altos.has(f.id)), bloques: bloques || [] };
  return Object.entries(quedan).reduce((p, [lista, son]) => son.filter((x) => p.ocultos[lista]?.[x.id] && !gravedad(x)).reduce((q, x) => conOculto(q, lista, x.id, 0), p), pref);
}

/** Por qué se ve aunque la persona lo haya quitado cuando pesaba ``peso``; vacío si queda fuera. */
export function porQueSigue(f, altos, peso = 0) {
  if (esFijo(f.id)) return 'se ve siempre';
  if (esAlta(f)) return rangoDe(f) >= 2 || f.grupo ? 'en alerta' : 'lo último que se supo era una alerta';
  if (altos.has(f.id)) return 'estuvo en alerta y no se sabe si bajó';
  if (FISICAS.includes(f.id) && sinSaber(f)) return 'falta su dato';
  return gravedad(f) > peso ? 'empeoró desde que lo quitó' : '';
}

// --- El orden de la persona ------------------------------------------------------------------------------------------

/** Reordena sin cambiar lo que la lista ya decide: cada elemento se mueve solo entre los lugares de su misma ``clase``. */
export function reparte(lista, clase, pos) {
  const porClase = new Map();
  for (const x of lista) porClase.set(clase(x), [...(porClase.get(clase(x)) || []), x]);
  for (const suyos of porClase.values()) suyos.sort((a, b) => pos.indexOf(a.id) - pos.indexOf(b.id));
  return lista.map((x) => porClase.get(clase(x)).shift());
}

const urgencia = (f, altos) => (ultimoRango(f) >= 2 ? ultimoRango(f) : altos.get(f.id) || 0);

/** Los temas en el orden de la persona, con lo rojo primero y lo naranja después: en un orden propio, un rojo puede haber
 * quedado último. Cuenta también el que estuvo alto y cuya fuente calló. Si «Afuera» ya viene en grupos, de lo más a lo menos grave, el orden vale dentro de cada grupo y nivel. */
function enOrdenPropio(filas, ids, guardado, altos) {
  if (!guardado?.length) return filas;
  const pos = enOrden(ids, guardado);
  if (filas.some((f) => f.grupo)) return reparte(filas, (f) => `${f.grupo} ${rangoDe(f)}`, pos);
  return [...filas].sort((a, b) => urgencia(b, altos) - urgencia(a, altos) || pos.indexOf(a.id) - pos.indexOf(b.id));
}

// --- Lo que se dibuja -------------------------------------------------------------------------------------------------

/** Parte la lista en lo que queda y lo que se quitó. ``siguen``: lo quitado que se ve igual, con el motivo. */
function separa(lista, ocultos = {}, motivo) {
  const quitados = lista.filter((x) => x.id in ocultos).map((x) => ({ ...x, porque: motivo(x, ocultos[x.id]) }));
  const fuera = quitados.filter((x) => !x.porque);
  return { quedan: lista.filter((x) => !fuera.some((y) => y.id === x.id)), fuera, siguen: quitados.filter((x) => x.porque) };
}

/** Por qué un bloque de «Adentro» se ve aunque la persona lo haya quitado. */
export function porQueSigueBloque(b, peso = 0) {
  if (esFijo(b.id)) return 'se ve siempre';
  return gravedad(b) > peso ? 'tiene datos vencidos' : '';
}

/** Las filas que entran de más en «Lo que viene» cuando las dos de abajo se pliegan. Medido a 1366 × 768 con un mal día. Con una sola, no: con
 * los modelos del SENAMHI de verdad, otra zona ya no entraba. */
const deMas = (plegadas) => (['zonas', 'medidas'].every((id) => plegadas.includes(id)) ? { tabla: 9 } : {});

/** Cuántas filas de «Afuera» se leen completas; las menos graves van en una línea, con su nivel y su nombre. Con «No
 * cuadra» abierta cada fila se parte en más renglones, decir qué se quitó ocupa otro, y en una ventana ``baja`` caben menos. Apiladas se baja la
 * página: van todas las de siempre. */
const completas = ({ menos = 0, ancha, quitados, apilada, baja }) => (apilada ? FILAS_AFUERA : Math.max(AL_MENOS, FILAS_AFUERA - (ancha ? 0 : 1) - (quitados ? 1 : 0) - (baja ? 2 : 0) - menos));

/** Los casos de «No cuadra» que entran en una ventana baja, con la cinta arriba; los demás siguen en «Ver todo». */
const CASOS_BAJA = 3;
const casos = (contraste, menos) => (menos && contraste ? { contraste: { ...contraste, caben: CASOS_BAJA } } : {});

/** La vista que se dibuja en pantalla. ``alto``: si la ventana es ``baja`` y cuántas filas ``menos`` entran hoy. ``quitado`` lleva lo que la persona quitó, para decirlo donde estaba. */
export function personaliza(v, pref, { altos, ids, apilada = false, ...alto }) {
  const temas = separa(enOrdenPropio(v.filas, ids, pref.orden.temas, altos), pref.ocultos.temas, (f, peso) => porQueSigue(f, altos, peso));
  const suyos = v.bloques || [], pos = enOrden(suyos.map((b) => b.id), pref.orden.bloques);
  const bloques = separa(pos.map((id) => suyos.find((b) => b.id === id)), pref.ocultos.bloques, porQueSigueBloque);
  const { plegadas } = pref, holgada = !apilada && ['nocuadra', 'adentro'].some((id) => plegadas.includes(id));
  return {
    ...v, ...casos(v.contraste, alto.baja && !apilada), filas: temas.quedan, bloques: v.bloques && bloques.quedan, quitado: { temas, bloques }, caben: apilada ? {} : deMas(plegadas),
    disposicion: { completas: completas({ ancha: plegadas.includes('nocuadra'), quitados: temas.fuera.length + temas.siguen.length, apilada, ...alto }), amanecio: renglones(pref, 'amanecio', apilada), viene: renglones(pref, 'viene'), plegadas, holgada, pliega: true, temas: pref.orden.temas?.length ? enOrden(ids, pref.orden.temas) : [] },
  };
}
