// Un aviso del SENAMHI y sus copias (la del INDECI): el mismo aviso, contado una vez en el mapa de alertas y en Mi zona.

/** El número en la tabla del SENAMHI de una publicación que es un aviso. Un mensaje «en este momento…» que cita un aviso
 * no lo es. */
const tableKey = (a) => (a.kind === 'pronostico' && a.aviso?.num ? `${a.aviso.year}-${a.aviso.num}` : null);
/** El número del mapa del SENAMHI del que sale su nivel («aviso N° 526-2026»). */
function mapKey(a) {
  const m = /\baviso N° (\d+)-(\d{4})\b/.exec(a.severity?.basis || '');
  return m ? `${m[2]}-${m[1]}` : null;
}

/** El aviso del SENAMHI que es una publicación («2026-526»): el SENAMHI lo publica en Telegram y el INDECI lo difunde
 * como «Aviso meteorológico N° 526 del SENAMHI»; son el mismo aviso. */
export const avisoKey = (a) => (a ? tableKey(a) || mapKey(a) : null);

/** Los lugares de las dos publicaciones del mismo aviso: cada una nombra los departamentos que leyó de su texto o
 * de su PDF (el 21-12-2026, el aviso 526 del SENAMHI nombraba 21 lugares y su copia del INDECI 10), y ninguno sobra. */
function joinPlaces(a = {}, b = {}) {
  const seen = new Set((a?.places || []).map((p) => p.code));
  return { ...a, places: [...(a?.places || []), ...(b?.places || []).filter((p) => !seen.has(p.code) && seen.add(p.code))] };
}

/** De quién son los datos de un aviso que llega por varias vías: de la lista del SENAMHI, si está; si no, de un mensaje del
 * SENAMHI, y después de quien lo difunda. La misma regla que ``boletin.precedence`` (python/enso/boletin.py). */
const precedence = (a) => (a.source === 'news-senamhi-avisos' ? 2 : Number(a.institution === 'SENAMHI'));

/** La vigencia de un aviso que llega por varias vías: la de la lista del SENAMHI (``main``), si está. Si no, la que termina más
 * tarde: si el SENAMHI alarga un aviso, el mensaje viejo no lo da por terminado. */
function validOf(main, copy) {
  if (main.valid && precedence(main) === 2) return main.valid;
  return Date.parse(copy.valid?.until) > Date.parse(main.valid?.until) ? { ...main.valid, until: copy.valid.until } : main.valid || copy.valid;
}

/** Las otras instituciones que difundieron un aviso, sin repetir. */
const others = (names, main) => [...new Set(names)].filter((i) => i !== main);

/** Un aviso una sola vez: la publicación del SENAMHI (o la primera), con ``alsoBy`` = las otras instituciones que lo
 * difundieron. Sin número de aviso, cada publicación queda como está. */
export function mergeCopies(list) {
  const out = [], byKey = new Map();
  for (const a of list) {
    const k = avisoKey(a), first = k && byKey.get(k);
    if (!first) { const x = { ...a, alsoBy: others((a.copies || []).map((c) => c.institution), a.institution) }; out.push(x); if (k) byKey.set(k, x); continue; }
    const keepNew = precedence(a) > precedence(first);
    const [main, copy] = keepNew ? [a, first] : [first, a];
    Object.assign(first, { ...main, geo: joinPlaces(main.geo, copy.geo), valid: validOf(main, copy), severity: main.severity || copy.severity,
      alsoBy: others([...first.alsoBy, ...(a.copies || []).map((c) => c.institution), copy.institution], main.institution) });
  }
  return out;
}

