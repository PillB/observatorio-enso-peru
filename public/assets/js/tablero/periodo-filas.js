// En «Indicadores», cuánto suma o promedia cada métrica en el periodo que se mira. Una sin historia no dice nada aquí: queda lo último que se leyó.
import { indicadorDe } from './formulas.js';
import { MEDIDAS } from './medidas.js';
import { cambioDe, cifraEn, comoSeLlama, HECHOS, rangoDeDias } from './periodo-temas.js';
import { enPeriodo, hechosEn, periodoDe, tramoEn } from './periodo.js';

const juntos = (...son) => son.filter(Boolean).join('; ');
const dice = (que, m, tramo, p, minimo) => (tramo.falta ? '' : juntos(`${minimo || tramo.minimo ? 'al menos ' : ''}${cifraEn(m, tramo)} ${que}, ${rangoDeDias(tramo)}`, tramo.nota, cambioDe(m, tramo, p, minimo).texto));

/** «113.340 en total, 1 nov–19 dic; +98.000 (+640 %) vs. hace un año», o vacío. */
export function enSuPeriodo(lista, filas, periodo) {
  const m = periodo !== 'hoy' && MEDIDAS.find((x) => x.familia === lista[0].familia && !x.saca), i = m && indicadorDe(m, m.sitio || 'PE', filas);
  if (!i) return '';
  const p = periodoDe(periodo), tramo = tramoEn(m, i, filas, periodo), hechos = Object.values(HECHOS).filter((h) => h.medida === m.id);
  return juntos(...hechos.map((h) => { const suyo = hechosEn(i, h.cual, periodo); return dice(comoSeLlama(h, suyo.valor).que.replace(', al menos', ''), { ...m, tipo: 'conteo' }, suyo, p, h.minimo); }), dice(m.junta?.[tramo.valor === 1 ? 0 : 1] || (tramo.promedio ? 'en promedio' : 'en total'), enPeriodo(m), tramo, p));
}
