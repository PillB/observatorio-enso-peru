// Lo que un aviso oficial dice de un lugar: si llega allí, con qué nivel, hasta cuándo y qué pide ese nivel. Lo usan Mi
// zona y la tarjeta «Su lugar» de la portada. Sin DOM: se prueba con node.
//
// Hasta el 28-12-2026 un aviso tocaba el lugar o no lo tocaba. El de quebradas de nivel 4 trae la lista de sus 118
// distritos, y se leía solo la de sus departamentos: Chiclayo, que no está en la lista, salía con «Nivel 4». Y el de
// peligro extremo de incendios nombra a Lima entera sin decir qué parte. Ahora hay dos casos más: es de otra parte del
// departamento (``otra``), o no dice qué parte (``parte``), y entonces la página dice que no sabe si llega.

import { zoneLevels, zoneSplit, rankAt } from './zones.js';

/** Las razones que sí descartan un nivel: la institución no lo asigna a ese tipo de aviso (``severity.STATUS``). */
export const SIN_NIVEL = new Set(['sin-escala', 'no-aplica', 'no-calculado']);
/** Entre naranja y rojo: el aviso tiene, o puede tener, un nivel que el sitio no conoce («Nivel no leído», «Nivel
 * pendiente», «Varios niveles», «En evaluación»). Puede ser rojo, así que no va detrás de un amarillo. */
export const POR_SABER = 2.5;

// --- ¿Llega aquí? -------------------------------------------------------------------------------------------------

/** Los lugares que nombra un aviso sin zonas: los de su tabla (las quebradas por distrito, las provincias del boletín
 * del COEN) o, si no trae, los que se leyeron de su texto. La tabla manda solo si todas sus filas tienen código. */
function nombrados(a) {
  const areas = a.detail?.areas || [];
  if (areas.length && areas.every((x) => x.code)) return areas;
  return (a.geo?.places || []).filter((p) => p.code);
}

/** Si la tabla de quebradas no suma las que anuncia el título, falta alguna fila: no se puede descartar un distrito. */
function tablaCompleta(a) {
  const m = /:\s*([\d\s.]+) quebradas? en\b/.exec(a.title || '');
  const total = m ? Number(m[1].replace(/\D/g, '')) : 0;
  return !total || (a.detail?.areas || []).reduce((n, x) => n + (x.n || 0), 0) >= total;
}

const enSuRegion = (codes, code) => codes.some((c) => c.slice(0, 2) === code.slice(0, 2));
/** Los departamentos que nombra el aviso, aunque su tabla no llegue al lugar. */
const regiones = (a) => (a.geo?.places || []).map((p) => p.code || '');

function porNombre(a, code) {
  const codes = nombrados(a).map((p) => p.code);
  if (!codes.length) return 'sin-lugar';
  if (codes.some((c) => c.startsWith(code))) return 'aqui';
  if (codes.some((c) => code.startsWith(c))) return 'parte';
  if (!enSuRegion([...codes, ...regiones(a)], code)) return '';
  return tablaCompleta(a) ? 'otra' : 'parte';
}

/** Dónde está un aviso respecto de un lugar:
 * ``aqui``: sus zonas, o un código suyo, caen en el lugar (o son el lugar);
 * ``parte``: solo nombra un lugar más grande y no dice qué parte: no se sabe si llega;
 * ``sin-lugar``: no dice en qué lugares (una amenaza de tsunami «para el litoral»);
 * ``otra``: es de otra parte del mismo departamento; '' si no es de este departamento.
 * Un aviso por zonas (``detail.zones``) toca solo los distritos de sus zonas que siguen vigentes: los lugares del texto
 * nombran regiones enteras («la sierra centro») y la zona dice cuáles (docs/niveles-de-aviso.md). */
export function donde(a, code, now = Date.now()) {
  const z = zoneLevels(a, now);
  if (!z.size) return porNombre(a, code);
  if (rankAt(z, code) > 0) return 'aqui';
  return enSuRegion([...z.keys()], code) ? 'otra' : '';
}

/** Si un aviso toca el lugar o puede tocarlo: lo nombra, nombra algo de adentro o nombra un lugar que lo contiene. */
export const touches = (a, code, now = Date.now()) => ['aqui', 'parte'].includes(donde(a, code, now));

/** Lo que nombra un aviso ``parte`` alrededor del lugar: «el departamento de Lambayeque». */
export function nombraA(a, code) {
  const p = nombrados(a).filter((x) => code.startsWith(x.code)).sort((x, y) => y.code.length - x.code.length)[0];
  if (!p) return '';
  return p.code.length === 2 ? `el departamento de ${p.name}` : `la provincia de ${p.name}`;
}

// --- ¿Con qué nivel? ----------------------------------------------------------------------------------------------

const ZONE_LABEL = { 1: 'Amarillo', 2: 'Naranja', 3: 'Rojo' };
/** El nombre del nivel de una zona. Los avisos de incendios no usan colores: su nivel es «Peligro extremo». */
const nombreNivel = (a, rank) => (a.severity?.scale === 'senamhi-fwi' && a.severity.rank === rank ? a.severity.label : ZONE_LABEL[rank]);

/** El nivel de un aviso en el lugar: el de sus zonas de hoy allí (el más alto de sus distritos) o el del aviso. Si en
 * los días siguientes del aviso sube, lo dice («luego Rojo»), como las rayas del mapa; si hoy no llega, el próximo. */
export function levelHere(a, code, now = Date.now()) {
  const z = code ? zoneLevels(a, now) : new Map();
  if (!z.size) return a.severity && Number.isFinite(a.severity.rank) ? { rank: a.severity.rank, label: a.severity.label, title: a.severity.scaleLabel || '' } : null;
  return zoneLevelHere(a, code, now);
}

function zoneLevelHere(a, code, now) {
  const { now: today, later } = zoneSplit(a, now);
  const n = rankAt(today, code), l = rankAt(later, code);
  const title = `Nivel más alto de las zonas del aviso en este lugar${a.severity ? `; el aviso llega a ${a.severity.label}` : ''}`;
  if (!n) return { rank: l, label: `${nombreNivel(a, l)} próximo aquí`, title: `${title}. Hoy no llega aquí; es el de sus próximos días.`, later: 0, today: 0 };
  return { rank: n, label: `${nombreNivel(a, n)} aquí${l > n ? `, luego ${nombreNivel(a, l)}` : ''}`, title, later: l > n ? l : 0 };
}

/** El nivel que alcanza un aviso en el lugar, hoy o en sus próximos días («Naranja aquí, luego Rojo» alcanza rojo). */
export function reach(a, code, now) {
  const l = levelHere(a, code, now);
  if (l) return Math.max(l.rank, l.later || 0);
  return SIN_NIVEL.has(a.levelStatus?.code) ? -1 : POR_SABER;
}

/** La etiqueta del nivel de hoy, o la del que alcanza después (``despues``), sin la otra mitad. */
export function etiqueta(a, code, now, despues = false) {
  const l = levelHere(a, code, now);
  if (!l) return null;
  if (l.later) return { rank: despues ? l.later : l.rank, label: despues ? nombreNivel(a, l.later) : `${nombreNivel(a, l.rank)} aquí`, title: l.title };
  return { rank: l.rank, label: l.label.replace(' próximo aquí', ''), title: l.title };
}

// --- ¿Hasta cuándo? -----------------------------------------------------------------------------------------------

const H = 36e5;
const formato = (o) => new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', ...o });
const DIA = formato({ weekday: 'long', day: 'numeric' }), FECHA = formato({ day: 'numeric', month: 'long', year: 'numeric' });
const HORA = formato({ hour: '2-digit', minute: '2-digit', hour12: false }), CLAVE = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Lima' });
const esFecha = (iso) => Boolean(iso) && Number.isFinite(Date.parse(iso));

/** Una hora del Perú dicha como se habla: «hoy viernes 25, 13:00», «mañana sábado 26, 23:59», «el domingo 27, 13:00» y,
 * a más de seis días, con su mes: «jueves 24» puede ser el de hace tres meses. */
export function dicho(iso, now) {
  const t = Date.parse(iso), dias = Math.round((Date.parse(CLAVE.format(t)) - Date.parse(CLAVE.format(now))) / (24 * H));
  const hora = HORA.format(t).replace(/^24/, '00');
  const cerca = { '-1': 'ayer ', 0: 'hoy ', 1: 'mañana ' }[dias] ?? 'el ';
  return `${Math.abs(dias) > 6 ? `el ${FECHA.format(t)}` : `${cerca}${DIA.format(t).replace(',', '')}`}, ${hora}`;
}

/** Los tramos de un aviso por zonas en el lugar, desde el que corre: [{from, until, rank}, …]. Dos días seguidos con el
 * mismo nivel son un tramo; un día en que no llega al lugar no está. */
export function tramos(a, code, now) {
  const dias = (a.detail?.zones || []).map((z) => ({ from: z?.from || '', until: z?.until || '', rank: rankAt(zoneLevels({ detail: { zones: [z] } }, now), code) }))
    .filter((d) => d.rank).sort((x, y) => (x.from < y.from ? -1 : 1));
  return dias.reduce((out, d) => {
    const u = out.at(-1);
    if (u && u.rank === d.rank && Date.parse(d.from) - Date.parse(u.until) <= H) u.until = d.until > u.until ? d.until : u.until;
    else out.push({ ...d });
    return out;
  }, []);
}

const rige = (from, now) => !(Date.parse(from) > now);
const plazo = ({ from, until }, now) => {
  const fin = esFecha(until) ? `hasta ${dicho(until, now)}` : '';
  return rige(from, now) ? fin : `desde ${dicho(from, now)}${fin ? ` ${fin}` : ''}`;
};

/** «hasta hoy viernes 25, 23:59; después Amarillo hasta el domingo 27, 23:59». */
function plazoPorZonas(a, code, now) {
  return tramos(a, code, now).map((t, i, l) => {
    // El que aún no empieza y después cambia dice su nivel: la etiqueta de la línea es la del más alto que viene.
    if (!i) return `${l.length > 1 && !rige(t.from, now) ? `${nombreNivel(a, t.rank)} ` : ''}${plazo(t, now)}`;
    const sigue = Date.parse(t.from) - Date.parse(l[i - 1].until) <= H;
    return `${sigue ? 'después' : 'otra vez,'} ${nombreNivel(a, t.rank)} ${sigue ? plazo({ until: t.until }, now) : plazo(t, now)}`;
  }).filter(Boolean).join('; ');
}

/** Hasta cuándo vale un aviso en el lugar, o desde cuándo y hasta cuándo si aún no empieza. Si la fuente no lo dice (un
 * aviso de río), cuándo lo publicó y que no dice hasta cuándo: antes solo salía la fecha de publicación, y un aviso de
 * ayer que vale hasta mañana parecía viejo. */
export function vigencia(a, code, now) {
  const z = plazoPorZonas(a, code, now);
  if (z) return z;
  if (esFecha(a.valid?.until)) return `${a.valid.observed && Date.parse(a.valid.until) < now ? 'detectado ' : ''}${plazo(a.valid, now)}`;
  const falta = a.note ? '' : 'no dice hasta cuándo'; // el de un río lo dice en su nota (enso/rios.py)
  return [esFecha(a.date) && `publicado ${dicho(a.date, now)}`, falta].filter(Boolean).join('; ');
}

/** Cuándo termina lo de hoy: el fin del tramo que corre o el del aviso; '' si no se sabe. */
export function finDeHoy(a, code, now) {
  const t = tramos(a, code, now)[0];
  const fin = t ? t.until : a.valid?.until;
  return esFecha(fin) ? dicho(fin, now) : '';
}

/** Desde cuándo rige el nivel más alto que alcanza (el rojo de mañana de un aviso hoy amarillo); '' si ya rige o no se sabe. */
export function desdeCuando(a, code, now) {
  const t = tramos(a, code, now), top = Math.max(0, ...t.map((x) => x.rank));
  const from = t.length ? t.find((x) => x.rank === top).from : a.valid?.from;
  return esFecha(from) && !rige(from, now) ? dicho(from, now) : '';
}

// --- ¿Qué pide ese nivel? -----------------------------------------------------------------------------------------

/** Qué hacer con cada nivel: las mismas pautas del Boletín (``GUIDANCE`` de python/enso/boletin.py, tomadas del INDECI;
 * lo comprueba tests/test_zona.py). Las de lluvias, ríos, huaicos y mar completas; para los demás peligros, la parte
 * que no habla de quebradas ni de techos: «aléjese de los cauces» no sirve ante un incendio. */
export const QUE_HACER = {
  agua: {
    3: 'Siga las indicaciones de su municipalidad y del INDECI. Aléjese de quebradas, cauces y riberas, y tenga a mano su mochila de emergencia y su ruta de evacuación.',
    2: 'Prepárese: limpie techos y desagües, ubique las zonas seguras de su barrio y revise los avisos del SENAMHI y del INDECI.',
    1: 'Esté atento a los avisos y a si suben de nivel.',
  },
  otro: {
    3: 'Siga las indicaciones de su municipalidad y del INDECI.',
    2: 'Prepárese y revise los avisos del SENAMHI y del INDECI.',
    1: 'Esté atento a los avisos y a si suben de nivel.',
  },
};
export const QUE_HACER_POR_SABER = 'No pudimos leer su nivel: puede ser rojo. Abra el aviso para verlo.';
/** De ``motivoDe`` (avisos-hoy.js). «Otros avisos» es un aviso que no dice de qué es: vale la pauta completa. */
const SIN_AGUA = new Set(['Tsunami', 'Sismo', 'Volcán', 'Viento', 'Incendios forestales', 'Calor', 'Frío', 'Falta de agua']);

/** Lo que pide el nivel de un aviso; '' si es verde o de un tipo sin niveles. */
export function quePide(rank, motivo) {
  if (rank === POR_SABER) return QUE_HACER_POR_SABER;
  return QUE_HACER[SIN_AGUA.has(motivo) ? 'otro' : 'agua'][rank] || '';
}
