// Las alertas viales de la SUTRAN que deja el equipo. Van aparte de los tramos del MTC: las dos listas pueden traer el mismo cierre, así
// que no entran en la cifra, el color ni el conteo de «Transporte». Funciones puras.
import { fmtNumber } from '../lib/format.js';
import { horasDesde, ms } from './tiempo.js';

const FUENTE = 'sutran-alertas';
/** También el hueco que deja su fuente si no se pudo leer («sutran-alertas:PE»). */
export const esViaSutran = (i) => /^(?:via-sutran|sutran-alertas):/.test(i.id);

/** Los mismos plazos que ``ext_sutran.py``, contados a la hora de mirar: con el robot detenido, la lista también vence. */
const AL_DIA = 24, LISTA = 72;
const RANGO = { interrumpido: 3, restringido: 2 };

/** ``_fila`` en ext_sutran.py escribe cuatro líneas: el estado, la vía con su kilómetro, la causa y desde cuándo. */
const TEXTO = /^(interrumpido|restringido)\n(.+)\n(.+)\n(.+)$/;

function deUna(i) {
  const m = TEXTO.exec(i.nombre);
  return m && { id: i.id, rango: RANGO[m[1]], via: m[2], causa: m[3], desde: m[4] === 'sin fecha' ? null : m[4], codigo: i.ambito.codigo, lugar: i.ambito.nombre, enlace: i.enlace };
}

const orden = (a, b) => b.rango - a.rango || (b.desde ?? '').localeCompare(a.desde ?? '') || a.id.localeCompare(b.id);

/** ``{ alertas, corte, detalle, tarde, vencida, sinLeer, enlace }``, las interrumpidas primero, o ``null`` antes de la primera entrega. Una
 * que no se pudo leer sale sin alertas y con su motivo: callarla haría creer que las vías se despejaron. */
export function sutranDe({ externo }, ahora) {
  const f = externo?.fuentes.find((x) => x.id === FUENTE);
  if (f?.estado === 'error') return { alertas: [], corte: null, detalle: f.detalle ?? '', tarde: true, vencida: false, sinLeer: true, enlace: f.url };
  if (!f?.datosHasta) return null;
  const edad = horasDesde(f.datosHasta, ahora);
  const alertas = edad > LISTA ? [] : externo.indicadores.filter(esViaSutran).map(deUna).filter(Boolean).sort(orden);
  return { alertas, corte: f.datosHasta, detalle: f.detalle ?? '', tarde: edad > AL_DIA, vencida: edad > LISTA, sinLeer: false, enlace: f.url };
}

const porDepartamento = (l, nombre) => {
  const m = new Map();
  for (const x of l) m.set(nombre(x), (m.get(nombre(x)) ?? 0) + 1);
  return [...m].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'es'));
};
/** «Ocoña (Arequipa)» y «Arequipa» son del mismo departamento. */
const departamento = (x) => /\(([^()]+)\)$/.exec(x.lugar)?.[1] ?? x.lugar;

/** Para la cinta: una sola línea con las interrumpidas de una entrega de menos de un día. El rojo es un acuerdo del equipo. */
export function cierresSutran({ id, titulo, sutran }) {
  const l = sutran && !sutran.tarde ? sutran.alertas.filter((x) => x.rango === 3) : [];
  if (!l.length) return [];
  const que = l.length === 1 ? 'alerta de vía interrumpida' : 'alertas de vía interrumpida';
  return [{ tema: id, titulo, tipoOrigen: 'propio', emisor: 'SUTRAN', texto: `${fmtNumber(l.length)} ${que}: ${porDepartamento(l, departamento).map(([d, k]) => `${d} ${fmtNumber(k)}`).join(', ')}`, hora: sutran.corte }];
}
