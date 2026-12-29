// Lo que lista la pestaña «Detalle» de lo propio: cada agencia con lo que tiene afuera, y cada peligro con lo que ya pasó
// y lo que viene. Funciones puras, sin HTML.
import { DEP_NAMES } from '../lib/departamentos.js';
import { afueraDe, indicadores, termino } from './afuera.js';
import { nombreSede, porLugar, sedesActivas, vigente } from './contraste.js';
import { PALABRA } from './modelo1.js';
import { peorModelo } from './modelo2.js';
import { diaLima, diaSemana, fechaCorta, horasDesde, ms, reloj } from './tiempo.js';
import { cierresPorDepto, tramoDe } from './vias.js';

const PEOR_PRIMERO = ['no_aperturo', 'cerrada', null, 'restringida', 'abierta'];

function loQueFalta(i) {
  const nombre = i.nombre.toLowerCase();
  if (termino(i)) return `${nombre} del ${fechaCorta(diaLima(ms(i.datosHasta)))}: ya venció`;
  return `sin dato: ${nombre}${i.rango > 0 ? `, que estaba en ${PALABRA[i.rango].toLowerCase()}` : ''}`;
}

/** Qué hay afuera de una sede, con su etiqueta. «Sin aviso» solo se dice si llegó todo lo que da nivel; un nivel
 * confirmado conserva su color, igual que en «Frente externo», y nombra lo que falta. */
export function enSuZona(peor, falta) {
  const hueco = falta ? loQueFalta(falta) : '';
  if (!peor) return { chip: 'sin_dato', palabra: 'Sin dato', texto: hueco };
  if (falta && peor.rango === 0) return { chip: 'sin_dato', palabra: 'Incompleto', texto: `Sin aviso por ${peor.nombre.toLowerCase()}; ${hueco}` };
  return { chip: `r${peor.rango}`, palabra: PALABRA[peor.rango], texto: [peor.nombre, hueco].filter(Boolean).join('; ') };
}

/** Cuándo reabre. Una fecha que ya pasó con la agencia todavía cerrada se dice así: es lo que hay que preguntar. */
export function reapertura(iso, ahora) {
  if (!iso) return 'sin fecha de reapertura';
  const dia = diaLima(ms(iso));
  if (ms(iso) < ahora) return `debió reabrir el ${diaSemana(dia)}`;
  return dia === diaLima(ahora) ? `reabre hoy a las ${reloj(iso)}` : `reabre el ${diaSemana(dia)}`;
}

/** Cómo atiende una sede según su último reporte; si venció, solo queda su hora. */
function atencion(c, horas, ahora, nombre) {
  if (!vigente(c, horas)) return { estado: null, causas: [], corte: c ? c.corte : null, clientes: null, cajeros: null, atiende: null, reabre: '' };
  const abierta = c.estado === 'abierta', cerrada = PEOR_PRIMERO.indexOf(c.estado) < 2;
  return {
    estado: c.estado, causas: c.causas, corte: c.corte, clientes: c.clientesImpactados, cajeros: c.cajerosSinServicio,
    atiende: abierta || !c.atiendeEn ? null : nombre(c.atiendeEn), reabre: cerrada ? reapertura(c.reaperturaEstimada, ahora) : '',
  };
}

/** Una fila por sede activa: su estado, el nivel más alto que la toca y su acceso. Primero la que no atiende y, entre
 * iguales, la que tiene afuera el nivel más alto. Un reporte vencido no dice cómo está hoy: su estado queda en null. */
export function agencias(docs, ahora, estaciones = {}) {
  const { interno } = docs;
  if (!interno) return [];
  const lista = indicadores(docs, ahora), registro = porLugar(interno, ahora), max = interno.configuracion.maxHoras, nombre = nombreSede(interno), cierres = cierresPorDepto(lista);
  const opciones = { estaciones, radio: interno.configuracion.reglas['C2.radioKm'] };
  return sedesActivas(interno).map((s) => {
    const e = registro('entorno', s.sede), { peor, falta } = afueraDe(s, lista, opciones);
    return {
      sede: s.sede, nombre: s.nombre, departamento: DEP_NAMES[s.ubigeo.slice(0, 2)], clase: s.clase, ...atencion(registro('continuidad', s.sede), max.continuidad, ahora, nombre), peor, falta, rango: peor ? peor.rango : null,
      afuera: enSuZona(peor, falta), orden: Math.max(...[peor, falta].map((i) => i?.rango ?? -1)), acceso: e && horasDesde(e.corte, ahora) <= max.entorno ? e.acceso : 'sin_dato', cierres: cierres(s.ubigeo.slice(0, 2)),
    };
  }).sort((a, b) => PEOR_PRIMERO.indexOf(a.estado) - PEOR_PRIMERO.indexOf(b.estado) || b.orden - a.orden || a.nombre.localeCompare(b.nombre, 'es', { numeric: true }));
}

// --- Peligros -----------------------------------------------------------------------------------------------------

/** De dónde sale cada peligro: la fila de afuera que lo observa, el modelo que lo prevé y la causa con que un vigilante lo
 * anota en el entorno de una sede. Lo que no tiene fuente se dice. */
const PELIGRO = {
  lluvias: { fila: 'lluvia', modelo: 'lluvia' },
  quebradas: { fila: 'quebradas', modelo: 'movimiento_masa' },
  huaicos: { fila: 'quebradas', modelo: 'movimiento_masa', causa: 'huaico' },
  deslizamientos: { vias: /deslizamiento/, modelo: 'movimiento_masa' },
  derrumbes: { vias: /derrumbe/, modelo: 'movimiento_masa' },
  inundaciones: { fila: 'rios', modelo: 'inundacion_fluvial', causa: 'inundacion' },
  aniegos: { causa: 'desague' },
};
const SIN_FUENTE = 'Ninguna fuente oficial lo mide';

const TRAMOS = new Set(['tramo', 'via-limitada', 'via-demora']);

/** Tramos de vías nacionales que el MTC reporta afectados por ese peligro. De los que solo demoran, el robot lista los de los
 * últimos 7 días. Solo dice lo que afectó una vía: ninguno no es «sin peligro», y si no llegó el reporte no se dice que no haya. */
function enVias(causa, lista) {
  const reporte = lista.find((i) => i.familia === 'vias' && i.ambito.codigo === 'PE' && i.estado !== 'sin_dato');
  if (!reporte) return { chip: 'sin_dato', palabra: 'Sin dato', texto: 'No llegó el reporte de vías del MTC, lo único que lo registra' };
  const tramos = lista.filter((i) => TRAMOS.has(i.familia) && i.estado !== 'sin_dato');
  if (reporte.denominador > 0 && !tramos.length) return { chip: 'sin_dato', palabra: 'Sin dato', texto: 'El reporte de vías del MTC llegó sin la lista de tramos: no se sabe la causa de cada uno' };
  const suyos = tramos.filter((i) => causa.test(tramoDe(i)?.que.toLowerCase()));
  const n = suyos.length, cerrados = suyos.filter((i) => i.familia === 'tramo').length;
  if (!n) return { chip: 'sin_dato', palabra: 'Sin dato', texto: 'Ninguna vía nacional cerrada, ni con demora reciente, por esta causa (MTC); fuera de ellas nadie lo mide' };
  const [chip, palabra] = reporte.estado === 'atrasado' ? ['atrasado', 'Atrasado'] : ['conteo', 'Conteo'];
  return { chip, palabra, texto: `Tramos de vías nacionales afectados por esta causa: ${n}; cerrados: ${cerrados} (MTC)` };
}

function ahoraDe(origen, { docs, filas, t }) {
  if (origen.vias) return enVias(origen.vias, indicadores(docs, t));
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
    return { ...x, ahora: ahoraDe(origen, vista), viene: vieneDe(origen, vista), propio: propioDe(origen, interno, vista.t) };
  });
}
