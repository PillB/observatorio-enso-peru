// Lo que lista la pestaña «Detalle» de lo propio: cada agencia con lo que tiene afuera, y cada peligro con lo que ya pasó
// y lo que viene. Funciones puras, sin HTML.
import { afueraDe, indicadores } from './afuera.js';
import { porLugar, sedesActivas, vigente } from './contraste.js';
import { peorModelo } from './modelo2.js';
import { horasDesde } from './tiempo.js';

const PEOR_PRIMERO = ['no_aperturo', 'cerrada', null, 'restringida', 'abierta'];

/** Una fila por sede activa: su estado, el nivel más alto que la toca y su acceso. Primero la que no atiende y, entre
 * iguales, la que tiene afuera el nivel más alto. Un reporte vencido no dice cómo está hoy: su estado queda en null. */
export function agencias(docs, ahora, estaciones = {}) {
  const { interno } = docs;
  if (!interno) return [];
  const lista = indicadores(docs, ahora), registro = porLugar(interno, ahora), max = interno.configuracion.maxHoras;
  const opciones = { estaciones, radio: interno.configuracion.reglas['C2.radioKm'] };
  return sedesActivas(interno).map((s) => {
    const c = registro('continuidad', s.sede), e = registro('entorno', s.sede), { peor, falta } = afueraDe(s, lista, opciones);
    const alDia = vigente(c, max.continuidad);
    return {
      sede: s.sede, nombre: s.nombre, clase: s.clase, estado: alDia ? c.estado : null, causas: alDia ? c.causas : [], corte: c ? c.corte : null,
      clientes: alDia ? c.clientesImpactados : null, atiende: alDia && c.estado !== 'abierta' ? c.atiendeEn : null,
      peor, falta, rango: peor ? peor.rango : null, acceso: e && horasDesde(e.corte, ahora) <= max.entorno ? e.acceso : 'sin_dato',
    };
  }).sort((a, b) => PEOR_PRIMERO.indexOf(a.estado) - PEOR_PRIMERO.indexOf(b.estado) || (b.rango ?? -1) - (a.rango ?? -1) || a.nombre.localeCompare(b.nombre, 'es', { numeric: true }));
}

// --- Peligros -----------------------------------------------------------------------------------------------------

/** De dónde sale cada peligro: la fila de afuera que lo observa, el modelo que lo prevé y la causa con que un vigilante lo
 * anota en el entorno de una sede. Lo que no tiene fuente se dice. */
const PELIGRO = {
  lluvias: { fila: 'lluvia', modelo: 'lluvia' },
  quebradas: { fila: 'quebradas', modelo: 'movimiento_masa' },
  huaicos: { fila: 'quebradas', modelo: 'movimiento_masa', causa: 'huaico' },
  deslizamientos: { modelo: 'movimiento_masa' },
  derrumbes: { modelo: 'movimiento_masa' },
  inundaciones: { fila: 'rios', modelo: 'inundacion_fluvial', causa: 'inundacion' },
  aniegos: { causa: 'desague' },
};
const SIN_FUENTE = 'Ninguna fuente oficial lo mide';

function ahoraDe(origen, filas) {
  const f = filas.find((x) => x.id === origen.fila);
  return f ? { chip: f.chip, palabra: f.palabra, texto: f.texto } : { chip: 'sin_dato', palabra: 'Sin dato', texto: SIN_FUENTE };
}

function vieneDe(origen, { docs, proximo, t }) {
  if (!origen.modelo) return 'Sin modelo que lo prevea';
  if (origen.modelo === 'lluvia') return proximo ? `${proximo.texto} (modelo)` : 'Sin proyección vigente';
  return peorModelo(docs.prospectiva, origen.modelo, t).texto;
}

/** En cuántas sedes alguien lo vio, solo con revisiones del entorno que no vencieron. */
function propioDe(origen, interno, ahora) {
  if (!origen.causa) return 'No se anota por sede';
  const l = interno.registros.filter((r) => r.tipo === 'entorno' && horasDesde(r.corte, ahora) <= interno.configuracion.maxHoras.entorno);
  if (!l.length) return 'Sin entorno revisado';
  const n = new Set(l.filter((r) => r.causas.includes(origen.causa)).map((r) => r.sede)).size;
  return `${n} de ${l.length} sedes revisadas`;
}

/** Los peligros en el orden acordado: qué dicen hoy las instituciones, qué se ve en lo propio y qué viene. */
export function peligros(vista) {
  const { interno } = vista.docs;
  return [...interno.configuracion.peligros].sort((a, b) => a.orden - b.orden).map((x) => {
    const origen = PELIGRO[x.id] || {};
    return { ...x, ahora: ahoraDe(origen, vista.filas), viene: vieneDe(origen, vista), propio: propioDe(origen, interno, vista.t) };
  });
}
