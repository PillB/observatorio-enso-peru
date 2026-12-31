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
/** ¿La ruta rodea ese punto? Una sin confirmar de la que solo se sabe la provincia no vale para cada distrito: puede ser por otra vía. */
const rodea = (r, c) => r.codigo.length > 2 && c.codigo.length > 2 && mismoLugar(r.codigo, c.codigo) && (r.estado !== 'duda' || r.codigo.length >= c.codigo.length);
/** Por dónde ir si esa vía está cerrada: las rutas que rodean ese punto. */
export const rutasDelCierre = (c, rutas) => rutas.filter((r) => r.id === c.id || rodea(r, c));

/** El reporte del MTC trae algunas vías por su nombre y no por su código (NOMBRES, en ext_mtc_tabla.py): un nombre puede ser varias vías. */
const NOMBRES = [[/panamericana sur/i, ['PE-1S']], [/panamericana norte/i, ['PE-1N']], [/carretera central/i, ['PE-22', 'PE-3N', 'PE-3S']], [/interoce[aá]nic/i, ['PE-30A', 'PE-30C', 'PE-34B', 'PE-36A']]];
/** «PE-03S», «PE 3S» y «pe-3s» son la misma vía. */
const escritos = (via) => [...via.matchAll(/\bPE[-\s]?0*(\d+[A-Z]*)/gi)].map(([, c]) => `PE-${c.toUpperCase()}`);
const nombrados = (via) => NOMBRES.filter(([regla]) => regla.test(via)).flatMap(([, codigos]) => codigos);
/** Qué tan seguro es que un cierre y la ruta usan la misma vía: true, false (puede ser) o null (es otra). ``vias``: las de la ruta en ese
 * lugar, con «» donde el mapa de calles no trae el código: ahí no se puede descartar. */
function mismaVia(via, vias) {
  const codigos = escritos(via), nombres = nombrados(via);
  if (codigos.some((c) => vias.includes(c)) || nombres.some((c) => vias.some((v) => v.startsWith(c)))) return true;
  const seParece = codigos.some((c) => vias.some((v) => mismoLugar(c, v)));
  return seParece || vias.includes('') || !(codigos.length + nombres.length) ? false : null;
}
/** Los códigos por los que la ruta cruza el lugar del cierre, con «» por cada distrito que no trae ninguno, o null si no pasa por ahí. */
function cruza(pasa, codigo) {
  const suyos = Object.keys(pasa).filter((d) => d.startsWith(codigo));
  return suyos.length ? suyos.flatMap((d) => (pasa[d].length ? pasa[d] : [''])) : null;
}

/** El cierre que la ruta rodea no es un corte de la ruta. Uno más preciso que el lugar de la ruta sí puede serlo: está en una de sus provincias. */
const loRodea = (c, ruta) => c.codigo.length <= ruta.codigo.length && mismoLugar(c.codigo, ruta.codigo);
/** Los cierres que caen en la propia ruta alterna. ``segura``: es la misma vía. Si el cierre no dice su vía, solo se sabe que es el mismo
 * distrito; si dice otra, no cuenta. Sin línea trazada no se sabe por dónde pasa, y no se dice nada. */
export function cortesDe(ruta, trazos, cerradas) {
  const pasa = trazos?.carretera?.[ruta.id]?.pasa;
  if (!pasa) return [];
  return cerradas.filter((c) => c.codigo.length > 2 && !loRodea(c, ruta)).flatMap((c) => {
    const vias = cruza(pasa, c.codigo), segura = vias && mismaVia(c.via || '', vias);
    return segura === null ? [] : [{ ...c, segura }];
  });
}

/** ¿Hay un cierre de la lista o del reporte en su misma vía? */
export const conCierre = (r) => Boolean(r.cortes?.some((c) => c.segura && c.estado === 'cerrado'));
/** ¿Tiene un corte en su propio recorrido? Por un cierre, o porque quien la publica la marca ``interrumpida``. No se ofrece para rodear otro cierre. */
export const cortada = (r) => Boolean(r.interrumpida) || conCierre(r);

/** Por qué no se sabe si la propia ruta alterna está cerrada, o vacío si se comparó. Callarlo la haría parecer libre. */
export function sinComparar(ruta, trazos, hayReporte) {
  if (ruta.tipo !== 'alterna' || ruta.delDia) return ''; // las del MTC ya lo dicen en su nota
  if (!trazos) return 'Todavía no se compara esta ruta con las vías cerradas: su recorrido no ha cargado.';
  if (!trazos.carretera?.[ruta.id]?.pasa) return 'No tenemos el recorrido exacto de esta ruta, así que no se comparó con las vías cerradas.';
  return hayReporte ? '' : 'El reporte de vías del MTC no llegó: esta ruta solo se comparó con los cierres de nuestra lista.';
}
