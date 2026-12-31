// Lo que trae el reporte del MTC sobre las vías: los tramos que se entienden, con su fecha. Lo leen las rutas alternas y los cierres.
import { diaLima, ms } from './tiempo.js';
import { tramoDe } from './vias.js';

/** Un reporte sin una hora que se entienda va sin día, y entonces no cuenta como reciente. */
const diaDe = (iso) => (Number.isFinite(ms(iso)) ? diaLima(ms(iso)) : '');
const VIAS = new Set(['tramo', 'via-limitada', 'via-demora']);
/** {lista: [{i, t}], fecha, enlace}. Un tramo cuyo texto no se entiende no sale. */
export function vigentesDelMtc(filas) {
  const fila = filas?.find((f) => f.id === 'transporte'), lista = [...(fila?.lista || []), ...(fila?.antiguos || [])];
  const total = lista.find((i) => i.familia === 'vias' && i.ambito.codigo === 'PE');
  const suyos = lista.filter((i) => VIAS.has(i.familia) && i.estado !== 'sin_dato').map((i) => ({ i, t: tramoDe(i) })).filter(({ t }) => t);
  if (!suyos.length) return { lista: [], fecha: '', enlace: '' };
  const { datosHasta, enlace } = total || suyos[0].i;
  return { lista: suyos, fecha: diaDe(datosHasta), enlace: enlace || suyos[0].i.enlace || '' };
}
/** ¿Llegó el reporte de vías de hoy? Sin él, que no haya un cierre no dice nada. */
export const llegoDelMtc = (filas) => Boolean(filas?.find((f) => f.id === 'transporte')?.lista?.some((i) => i.familia === 'vias' && i.ambito.codigo === 'PE' && i.estado === 'vigente'));
