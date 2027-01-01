// En «Indicadores», cuánto suma o promedia cada métrica en el periodo que se mira. Una sin historia no dice nada aquí: queda lo último que se leyó.
import { cifra } from './cifras.js';
import { indicadorDe } from './formulas.js';
import { MEDIDAS } from './medidas.js';
import { cambioDe, cifraEn, comoSeLlama, HECHOS } from './periodo-temas.js';
import { enPeriodo, hechosEn, periodoDe, tramoEn } from './periodo.js';
import { rangoDeDias } from './tiempo.js';

const juntos = (...son) => son.filter(Boolean).join('; ');
const dice = (que, m, tramo, p, minimo) => (tramo.falta ? '' : juntos(`${minimo || tramo.minimo ? 'al menos ' : ''}${cifraEn(m, tramo)} ${que}, ${rangoDeDias(tramo)}`, tramo.nota, cambioDe(m, tramo, p, minimo).texto));

/** Lo que se mide en cada sitio y no se suma entre ellos: vale el mayor. */
const PICOS = new Set(['caudal-maximo']);
/** El mayor de cada estación en el periodo, el más alto primero. */
export function picosDe(lista, periodo) {
  if (periodo === 'hoy' || !PICOS.has(lista[0].familia)) return [];
  return lista.map((i) => ({ i, tramo: tramoEn({}, i, [], periodo) })).filter(({ i, tramo }) => i.periodos && !tramo.falta).sort((a, b) => b.tramo.valor - a.tramo.valor);
}
export const dicePico = ({ i, tramo }) => juntos(`${tramo.minimo ? 'al menos ' : ''}${cifra({ ...i, valor: tramo.valor, denominador: null })}, ${rangoDeDias(tramo)}`, tramo.nota);
const elMayor = ([x]) => (x ? `el mayor, ${x.i.ambito.nombre}: ${dicePico(x)}` : '');

/** «113.340 en total, 1 nov–19 dic; +98.000 (+640 %) vs. hace un año», o vacío. */
export function enSuPeriodo(lista, filas, periodo) {
  const m = periodo !== 'hoy' && !PICOS.has(lista[0].familia) && MEDIDAS.find((x) => x.familia === lista[0].familia && !x.saca), i = m && indicadorDe(m, m.sitio || 'PE', filas);
  if (!i) return elMayor(picosDe(lista, periodo));
  const p = periodoDe(periodo), tramo = tramoEn(m, i, filas, periodo), hechos = Object.values(HECHOS).filter((h) => h.medida === m.id);
  return juntos(...hechos.map((h) => { const suyo = hechosEn(i, h.cual, periodo); return dice(comoSeLlama(h, suyo.valor).que.replace(', al menos', ''), { ...m, tipo: 'conteo' }, suyo, p, h.minimo); }), dice(m.junta?.[tramo.valor === 1 ? 0 : 1] || (tramo.promedio ? 'en promedio' : 'en total'), enPeriodo(m), tramo, p));
}
