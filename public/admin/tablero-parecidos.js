// Antes de guardar un hecho externo se mira si ya está: entre lo oficial y entre lo que anotó otra persona. Solo avisa. Si no se pudo comparar,
// lo dice y deja guardar: en una emergencia, perder el hecho es peor que anotarlo dos veces.
import { indicadores } from '../assets/js/tablero/afuera.js';
import { cifra, nombreDe } from '../assets/js/tablero/cifras.js';
import { aceptar, vacio } from '../assets/js/tablero/consulta.js';
import { anotadosIguales, oficiales } from '../assets/js/tablero/parecidos.js';
import { api, cuando } from './tablero-piezas.js';

const PLAZO = 15e3;
const A_LA_VISTA = 3;
const mira = (campo, mensaje, mas = {}) => ({ campo, mensaje, ...mas });

/** Lo oficial listo para comparar. Si el documento falta o cambió de forma, un error que dice cuál de las dos. */
function leeOficial(externo) {
  if (!externo) throw new Error('todavía no llegó ningún dato oficial');
  const { docs, raros } = aceptar(vacio(), { externo });
  if (raros.length) throw new Error('lo oficial llegó con una forma que esta página no conoce; recárguela');
  return indicadores(docs, Date.now());
}

const POR_QUE = { TimeoutError: 'tardó demasiado', AbortError: 'tardó demasiado', TypeError: 'lo oficial cambió de forma' };
/** Lo que se pidió, o por qué no se pudo. */
const intenta = async (f) => {
  try {
    return { lista: await f() };
  } catch (e) {
    return { lista: [], error: POR_QUE[e.name] || String(e.message).replace(/\.$/, '') };
  }
};

const masDe = (n) => (n > A_LA_VISTA ? ` Hay ${n - A_LA_VISTA} más parecidos.` : '');
const deOficial = (i) => [nombreDe(i), i.ambito.nombre, cifra(i), cuando(i.datosHasta)].filter(Boolean).join(', ');

function avisosOficiales(r, { lista, error }) {
  if (error) return [mira('hecho', `No se pudo comparar con lo oficial: ${error}. Mire en el tablero si ya está.`)];
  if (r.referencia) return lista.some((i) => i.id === r.referencia) ? [] : [mira('referencia', 'El dato oficial que detalla no está en lo último que llegó. Si ya no corresponde, déjelo vacío.')];
  const son = oficiales(r, lista);
  return son.slice(0, A_LA_VISTA).map(({ i }, k, a) => mira('referencia', `Quizá ya está en lo oficial: ${deOficial(i)}.${k === a.length - 1 ? masDe(son.length) : ''}`, { referencia: i.id }));
}

function avisosAnotados(r, id, { lista, error }) {
  if (error) return [mira('hecho', `No se pudo comparar con lo que anotó el equipo: ${error}.`)];
  const son = anotadosIguales(r, lista, id);
  return son.slice(0, A_LA_VISTA).map((o, k, a) => mira('hecho', `Ya hay uno parecido: «${o.hecho}», ${o.ambito.nombre}, dato de ${cuando(o.corte)}. Si es el mismo, vuelva sin guardar y edite ese.${k === a.length - 1 ? masDe(son.length) : ''}`));
}

/**
 * Pide lo oficial y lo ya anotado mientras la persona escribe.
 *   → {listo: promesa, avisos(registro, id)}; `id`, el del hecho que se edita
 */
export function comparador(pide = (ruta) => api(ruta, undefined, AbortSignal.timeout(PLAZO))) {
  let suyos = null;
  const listo = Promise.all([intenta(async () => leeOficial(await pide('externo'))), intenta(async () => (await pide('registros?tipo=registro_externo')).registros)])
    .then(([oficial, anotados]) => { suyos = { oficial, anotados }; });
  return { listo, avisos: (r, id) => (r.situacion === 'anulado' ? [] : [...avisosOficiales(r, suyos.oficial), ...avisosAnotados(r, id, suyos.anotados)]) };
}
/** Los demás tipos no se comparan con nada. */
export const SIN_COMPARAR = { listo: Promise.resolve(), avisos: () => [] };
