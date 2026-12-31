// Las vías cerradas y las rutas que las rodean, juntas: qué está cerrado hoy, por dónde ir, y si la ruta alterna también tiene un corte.
// Solo decide; lo dibuja desvios-vista.js. Tres orígenes: el reporte del MTC, la lista revisada a mano y el cierre que rodea cada ruta en uso.
import { vigentesDelMtc } from './desvios-mtc.js';

const PASO = { tramo: 'cerrado', 'via-limitada': 'restringido', 'via-demora': 'restringido' };
/** Una ruta que se está usando dice, ella misma, que su vía principal está cerrada. Un plan no. */
const EN_USO = { indicada: 'cerrado', limitada: 'restringido' };

const delReporte = ({ lista, fecha, enlace }) => lista.map(({ i, t }) => ({ id: `mtc:${t.id}`, codigo: t.codigo, lugar: t.lugar, via: `${t.via}, ${t.km}`, estado: PASO[i.familia], dice: `Por ${t.que}.`, fecha, tarde: i.estado === 'atrasado', enlace, delDia: true, fuentes: [] }));
const deRuta = (r) => ({ id: r.id, codigo: r.codigo, lugar: r.lugar, via: '', estado: EN_USO[r.estado], dice: `${r.porque}.`, fecha: r.confirmada || r.fecha, fuentes: r.fuentes });

/** Todo lo cerrado o con límite. El cierre de una ruta entra solo si nadie más lo trae en ese lugar. */
export function cerradasDe(filas, doc) {
  const suyos = [...delReporte(vigentesDelMtc(filas)), ...(doc?.cierres || [])], ya = new Set(suyos.map((c) => c.codigo));
  for (const r of doc?.rutas || []) if (EN_USO[r.estado] && !ya.has(r.codigo)) { ya.add(r.codigo); suyos.push(deRuta(r)); }
  return suyos;
}

const mismoLugar = (a, b) => a.startsWith(b) || b.startsWith(a);
/** Por dónde ir si esa vía está cerrada: las rutas que rodean ese punto. */
export const rutasDelCierre = (c, rutas) => rutas.filter((r) => r.id === c.id || (r.codigo.length > 2 && c.codigo.length > 2 && mismoLugar(r.codigo, c.codigo)));

const NOMBRES = [[/panamericana sur/i, 'PE-1S'], [/panamericana norte/i, 'PE-1N'], [/carretera central/i, 'PE-22']];
/** Los códigos de vía que se leen en un texto. Vacío: no se sabe qué vía es. */
const codigosDe = (via) => [...(via.match(/PE-\d+[A-Z]*/g) || []), ...NOMBRES.filter(([regla]) => regla.test(via)).map(([, c]) => c)];
/** Los códigos por los que la ruta cruza el lugar del cierre, o null si no pasa por ahí. */
function cruza(pasa, codigo) {
  const suyos = Object.keys(pasa).filter((d) => d.startsWith(codigo));
  return suyos.length ? suyos.flatMap((d) => pasa[d]) : null;
}

/** Los cierres que caen en la propia ruta alterna. ``segura``: es la misma vía. Si el cierre no dice su vía, solo se sabe que es el mismo
 * distrito; si dice otra, no cuenta. Sin línea trazada no se sabe por dónde pasa, y no se dice nada. */
export function cortesDe(ruta, trazos, cerradas) {
  const pasa = trazos?.carretera?.[ruta.id]?.pasa;
  if (!pasa) return [];
  return cerradas.filter((c) => c.codigo.length > 2 && !mismoLugar(c.codigo, ruta.codigo)).flatMap((c) => {
    const vias = cruza(pasa, c.codigo), dichas = codigosDe(c.via || '');
    if (!vias) return [];
    const segura = dichas.some((d) => vias.some((v) => mismoLugar(d, v)));
    return segura || !dichas.length ? [{ ...c, segura }] : [];
  });
}
