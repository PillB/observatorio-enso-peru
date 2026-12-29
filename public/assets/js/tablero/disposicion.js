// De la vista completa a la que se dibuja: qué temas se ven, en qué orden y en qué secciones. No cambia ningún dato ni la
// vista original: el titular, el detalle, la hoja impresa y el Modo sala salen siempre de la completa.
import { rangoDe, ultimoRango } from './modelo1.js';
import { conOculto, enOrden, renglones } from './preferencias.js';

// --- Lo que no se puede quitar de la vista --------------------------------------------------------------------------

/** Lo que se ve siempre, sea cual sea su nivel. Las muertes, las camas y el dengue no llevan color oficial: de 3 a
 * 600, ninguna regla de niveles los traería de vuelta. Y cuántas agencias
 * atienden es lo primero que se pregunta. */
const FIJOS = ['sanitario', 'continuidad'];
/** Los temas de un peligro físico: si falta su dato, se ven. */
const FISICOS = ['inundacion', 'huaicos', 'servicios'];
export const esFijo = (id) => FIJOS.includes(id);

/** Los grupos en que «Frente externo» puede venir partido y que sí admiten quitar temas. Uno que no se conoce no lo admite. */
const SIN_URGENCIA = ['riesgo', 'calma'];

/** Sus números traen fallecidos. No tienen color: si suben, ningún nivel devolvería un tema que alguien quitó. */
const conFallecidos = (f) => [...(f.numeros || []), ...(f.despues || [])].some((x) => x.id.startsWith('victimas-') ? x.grande !== '0' : /[1-9]/.test(x.fallecidos?.grande || ''));
const enCrisis = (f) => Boolean(f.grupo && !SIN_URGENCIA.includes(f.grupo));
/** Naranja o rojo hoy, o lo último que se supo, o una crisis en curso. */
export const esAlta = (f) => ultimoRango(f) >= 2 || enCrisis(f);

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
export function aligera(pref, { temas, bloques }, altos) {
  const quedan = { tarjetas: temas.filter((f) => !esAlta(f) && !altos.has(f.id)), bloques: bloques || [] };
  return Object.entries(quedan).reduce((p, [lista, son]) => son.filter((x) => p.ocultos[lista]?.[x.id] && !gravedad(x)).reduce((q, x) => conOculto(q, lista, x.id, 0), p), pref);
}

function porSusDatos(f) {
  if (FISICOS.includes(f.id) && sinSaber(f)) return 'falta su dato';
  return conFallecidos(f) ? 'tiene fallecidos' : '';
}
/** Por qué se ve aunque la persona lo haya quitado cuando pesaba ``peso``; vacío si queda fuera. */
export function porQueSigue(f, altos, peso = 0) {
  if (esFijo(f.id)) return 'se ve siempre';
  if (esAlta(f)) return rangoDe(f) >= 2 || enCrisis(f) ? 'en alerta' : 'lo último que se supo era una alerta';
  if (altos.has(f.id)) return 'estuvo en alerta y no se sabe si bajó';
  return porSusDatos(f) || (gravedad(f) > peso ? 'empeoró desde que lo quitó' : '');
}

// --- El orden de la persona ------------------------------------------------------------------------------------------

const urgencia = (f, altos) => (ultimoRango(f) >= 2 ? ultimoRango(f) : altos.get(f.id) || 0);

/** Los temas en el orden de la persona, con lo rojo primero y lo naranja después: en un orden propio, un rojo puede haber
 * quedado último. Cuenta también el que estuvo alto y cuya fuente calló. */
function enOrdenPropio(filas, ids, guardado, altos) {
  if (!guardado?.length) return filas;
  const pos = enOrden(ids, guardado);
  return [...filas].sort((a, b) => urgencia(b, altos) - urgencia(a, altos) || pos.indexOf(a.id) - pos.indexOf(b.id));
}

// --- Lo que se dibuja -------------------------------------------------------------------------------------------------

/** Parte la lista en lo que queda y lo que se quitó. ``siguen``: lo quitado que se ve igual, con el motivo. */
function separa(lista, ocultos = {}, motivo) {
  const quitados = lista.filter((x) => x.id in ocultos).map((x) => ({ ...x, porque: motivo(x, ocultos[x.id]) }));
  const fuera = quitados.filter((x) => !x.porque);
  return { quedan: lista.filter((x) => !fuera.some((y) => y.id === x.id)), fuera, siguen: quitados.filter((x) => x.porque) };
}

/** Por qué un bloque de «Frente interno» se ve aunque la persona lo haya quitado. */
export function porQueSigueBloque(b, peso = 0) {
  if (esFijo(b.id)) return 'se ve siempre';
  return gravedad(b) > peso ? 'tiene datos vencidos' : '';
}

/** Las filas que entran de más en «Lo que viene» cuando las dos de abajo se pliegan. Medido a 1366 × 768 con un mal día. Con una sola, no: con
 * los modelos del SENAMHI de verdad, otra zona ya no entraba. */
const deMas = (plegadas) => (['zonas', 'medidas'].every((id) => plegadas.includes(id)) ? { tabla: 9 } : {});

/** La vista que se dibuja en pantalla. ``quitado`` lleva lo que la persona quitó, para decirlo donde estaba. */
export function personaliza(v, pref, { altos, ids, apilada = false }) {
  const temas = separa(enOrdenPropio(v.temas, ids, pref.orden.tarjetas, altos), pref.ocultos.tarjetas, (f, peso) => porQueSigue(f, altos, peso));
  const suyos = v.bloques || [], pos = enOrden(suyos.map((b) => b.id), pref.orden.bloques);
  const bloques = separa(pos.map((id) => suyos.find((b) => b.id === id)), pref.ocultos.bloques, porQueSigueBloque);
  const { plegadas } = pref;
  return {
    ...v, temas: temas.quedan, bloques: v.bloques && bloques.quedan, quitado: { temas, bloques }, caben: apilada ? {} : deMas(plegadas),
    disposicion: { amanecio: renglones(pref, 'amanecio'), viene: renglones(pref, 'viene'), plegadas, pliega: true },
  };
}
