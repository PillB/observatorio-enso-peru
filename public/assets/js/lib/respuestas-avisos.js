// Las respuestas del Asistente sobre los avisos oficiales: los de un lugar y los de todo el país.
//
// Usan las mismas cuentas que la portada (avisos-hoy.js) y que Mi zona (zona.js), así las tres dicen lo mismo. Nunca
// dicen «no hay avisos» a secas: dicen cuántos leyó el sitio, qué puede faltar y, si no se pudieron leer, que no se sabe.

import { html, raw } from './dom.js';
import { faltaPorLectura, franjaHoy, motivoDe } from '../avisos-hoy.js';
import { shortTitle } from '../alertmap.js';
import { ademas, byLevelHere, cuentaDelLugar, currentAlerts, joinEs, levelHere, placeName, placeSummary, SIN_NIVEL, touches } from '../zona.js';
import { DEP_NAMES } from './departamentos.js';
import { apodoEn, homonimos, indiceDe } from './lugar-dicho.js';
import { dice, palabras } from './texto.js';
import { enPeligro, nombraPeligro } from './urgencias.js';

/** Una respuesta que usa los avisos o la lista de lugares: quien la pinta la escribe de nuevo cuando llegan. */
const out = (h, evidence = []) => ({ html: String(h), evidence, usaArchivos: true });

const depNombre = (c) => DEP_NAMES[c] || DEP_NAMES[Number(c)] || '';
const NIVEL = { 2: 'departamento', 4: 'provincia', 6: 'distrito' };
const SENAMHI = html`<a href="https://www.senamhi.gob.pe/?p=pronostico-meteorologico" rel="noopener" target="_blank">SENAMHI</a>`;
const PRONOSTICO = html`<p>El observatorio no pronostica el tiempo: el pronóstico por ciudad lo publica el ${SENAMHI}.</p>`;
const FUENTES = html`el <a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">SENAMHI</a> y el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a>`;

/** Los avisos y reportes leídos, o undefined si no llegaron. */
const alertasDe = (d) => d.feed?.groups?.find((g) => g.id === 'alertas')?.items;
const nombreDe = (d, code) => (d.nombres ? placeName(d.nombres, code) : depNombre(code));
const corto = (d, code) => nombreDe(d, code).split(', ')[0];
/** El enlace a Mi zona de un lugar. */
export const enlace = (d, code) => html`<a href="#/zona?area=${code}">Mi zona: ${corto(d, code)}</a>`;
const enlaceMemoria = (d, code) => html`<a href="#/memoria?area=${code}">Memoria de desastres: ${corto(d, code)}</a>`;
/** «Miraflores (distrito de Arequipa, Arequipa)»; «Piura (departamento)». */
const entero = (d, code) => { const [n, ...dentro] = nombreDe(d, code).split(', '); return `${n} (${dentro.length ? `${NIVEL[code.length]} de ${dentro.join(', ')}` : NIVEL[code.length]})`; };
/** El nombre oficial y, si la persona usó otro, cuál: «Lurigancho (distrito de Lima, Lima), donde está Chosica». */
function titulo(t, d, code) {
  const otro = d.nombres ? apodoEn(t, indiceDe(d.nombres)) : '';
  return html`<p><strong>${entero(d, code)}</strong>${otro ? `, donde está ${otro}` : ''}</p>`;
}

// ---------------------------------------------------------------------------
// Los avisos de un lugar, por peligro
// ---------------------------------------------------------------------------
const DIA = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', weekday: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const dia = (iso) => DIA.format(new Date(iso));
const COLOR = { 1: 'Amarillo', 2: 'Naranja', 3: 'Rojo' };
/** Entre naranja y rojo: un nivel que no se pudo leer puede ser rojo (la misma cuenta que Mi zona). */
const POR_SABER = 2.5;
const NARANJA = 2;
/** El nivel que alcanza aquí, hoy o en sus próximos días. */
function alcanza(a, l) {
  if (l) return Math.max(l.rank, l.later || 0);
  return SIN_NIVEL.has(a.levelStatus?.code) ? -1 : POR_SABER;
}
/** «Rojo aquí»; «Rojo (Nivel 4)» si la institución lo llama de otro modo; o por qué no tiene nivel. */
function etiqueta({ a, l, r }) {
  if (!l) return html`<strong>${a.levelStatus?.label || 'Sin nivel'}</strong>`;
  const color = COLOR[r] || '';
  return html`<span class="lvl lvl-r${r}" title="${l.title}">${!color || l.label.toLowerCase().includes(color.toLowerCase()) ? l.label : `${color} (${l.label})`}</span>`;
}

/** Por qué peligro se pregunta: su nombre en ``motivoDe``, cómo se dice, y con cuáles de los avisos de aquí ya queda
 * contestado (una lluvia fuerte trae huaicos: con un aviso de huaicos no se dice «ninguno es por lluvias»). */
export const PIDE = [
  ['Huaicos', ['huaico', 'quebrada'], ['Huaicos']],
  ['Ríos e inundaciones', ['inund', 'desbord', 'rio.', 'rios.', 'crec', 'caudal'], ['Ríos e inundaciones', 'Lluvias', 'Huaicos']],
  ['Lluvias', ['llov', 'lluev', '~lluvia', 'aguacero', 'garua', 'chaparr', 'tormenta', 'precipitaci', 'diluvi'], ['Lluvias', 'Huaicos', 'Ríos e inundaciones']],
  ['Oleaje', ['oleaj', 'olas.', 'playa', 'nadar', 'marejad'], ['Oleaje']],
  ['Viento', ['viento'], ['Viento']],
  ['Incendios forestales', ['incendi', 'fuego'], ['Incendios forestales']],
  ['Calor', ['calor'], ['Calor']],
  ['Frío', ['frio.', 'helada', 'friaje', 'nevad', 'nieve', 'graniz'], ['Frío']],
  ['Falta de agua', ['sequia'], ['Falta de agua']],
];
/** Los avisos de aquí juntos por peligro, primero el peligro por el que se preguntó y después el nivel más alto. */
function porPeligro(t, code, now, hoy, soon) {
  const grupos = new Map();
  for (const a of byLevelHere([...hoy, ...soon], code, now)) {
    const m = motivoDe({ title: a.title, hazards: a.hazards || [] }), l = levelHere(a, code, now);
    grupos.set(m, [...(grupos.get(m) || []), { a, l, r: alcanza(a, l), viene: soon.includes(a) }]);
  }
  const pedidos = PIDE.filter(([, como]) => dice(t, como)).map(([m]) => m);
  return [...grupos].sort(([x], [y]) => pedidos.includes(y) - pedidos.includes(x));
}
/** Hasta cuándo vale un aviso: lo leído por el sitio o, si falta, lo que el INDECI escribe en el título («vigencia: del
 * 27-12-2026 (11:00 h) al 28-12-2026 (11:00 h)»). */
function hasta(a) {
  const m = /vigencia:.* al (\d\d)-(\d\d)-(\d{4}) \((\d\d:\d\d) h\)/i.exec(a.title);
  return a.valid?.until || (m ? new Date(`${m[3]}-${m[2]}-${m[1]}T${m[4]}:00-05:00`).toISOString() : '');
}
/** Hasta cuándo valen los avisos de un peligro. No es hasta cuándo dura ese nivel aquí, y se dice así. */
function plazo(xs, now = 0) {
  const fines = xs.map((x) => hasta(x.a)).filter(Boolean).sort();
  const sin = xs.length - fines.length;
  if (!fines.length) return xs.length === 1 ? 'No dice hasta cuándo vale.' : 'No dicen hasta cuándo valen.';
  if (xs.length === 1) return `${Date.parse(fines[0]) < now ? 'Valía' : 'Vale'} hasta el ${dia(fines[0])}.`;
  return `El último en vencer vale hasta el ${dia(fines.at(-1))}${sin ? '; no todos dicen hasta cuándo valen' : ''}.`;
}
const desde = (xs) => (xs.every((x) => x.viene) && xs[0].a.valid?.from ? ` Empieza el ${dia(xs.map((x) => x.a.valid?.from).filter(Boolean).sort()[0])}.` : '');
const quienes = (xs) => joinEs([...new Set(xs.map((x) => x.a.institution))]);
const fila = ([m, xs]) => html`<li>${etiqueta(xs[0])} <strong>${m}</strong>: ${xs.length === 1 ? '1 aviso' : `${xs.length} avisos`} (${quienes(xs)}).${desde(xs)} ${plazo(xs)}</li>`;
const minus = (m) => m.toLowerCase();

/** Si se preguntó por un peligro y ninguno de los avisos de aquí es de eso, se dice, sin decir que no va a pasar. */
function sinElPedido(t, grupos) {
  const hay = new Set(grupos.map(([m]) => m));
  const no = PIDE.filter(([, como, vale]) => dice(t, como) && !vale.some((m) => hay.has(m))).map(([m]) => minus(m));
  return no.length && grupos.length ? html`<p>Ninguno de los avisos de aquí que leyó este sitio es por ${joinEs(no)}. Eso no quiere decir que no haya peligro.</p>` : '';
}
/** Los peligros en naranja, en rojo o sin nivel leído, uno por línea; los demás, juntos. El que se preguntó, siempre. */
function lista(t, grupos) {
  const pedido = (m) => PIDE.some(([n, como]) => n === m && dice(t, como));
  const altos = grupos.filter(([m, xs]) => pedido(m) || xs[0].r >= NARANJA);
  const resto = grupos.filter((g) => !altos.includes(g));
  const n = resto.reduce((k, [, xs]) => k + xs.length, 0);
  return html`${altos.length ? html`<ul>${altos.map(fila)}</ul>` : ''}
    ${n ? html`<p>${altos.length ? 'Además, ' : ''}${n === 1 ? '1 aviso' : `${n} avisos`} de nivel más bajo o sin nivel: ${joinEs(resto.map(([m]) => minus(m)))}.</p>` : ''}`;
}
const puedeFaltar = (falta) => (falta.length ? html`<p><strong>Puede faltar alguno:</strong> ${joinEs(falta)}.</p>` : '');
/** La cuenta de un lugar, como en Mi zona: con lo que no dice dónde y sin negar nada si la lectura tiene dudas. */
function lineaDe(items, code, d) {
  const s = placeSummary(items, code, d.now);
  return `${cuentaDelLugar(s, faltaPorLectura(d.feed, d.now))}${ademas(s)}`;
}
/** Lo que se sabe hoy de los avisos de un lugar. */
function avisosAqui(t, d, code) {
  const items = alertasDe(d);
  if (!items) return html`<p><strong>No sabemos si hay avisos para este lugar ahora:</strong> no se pudieron leer los avisos oficiales. Véalos en ${FUENTES}.</p>`;
  const { now: hoy, soon } = currentAlerts(items.filter((a) => touches(a, code, d.now)), d.now);
  const grupos = porPeligro(t, code, d.now, hoy, soon), falta = faltaPorLectura(d.feed, d.now);
  return html`<p>${lineaDe(items, code, d)}</p>${sinElPedido(t, grupos)}${lista(t, grupos)}${puedeFaltar(falta)}`;
}

/** Lo de un lugar en una línea, para una pregunta que no se entendió pero que lo nombra: «¿puedo viajar a Piura?». */
export function placeLine(d, code) {
  const items = alertasDe(d);
  if (!items) return html`<p>Tampoco sabemos si hay avisos oficiales para ${corto(d, code)} ahora: no se pudieron leer. Véalos en ${FUENTES}.</p>`;
  const { hoy } = placeSummary(items, code, d.now), l = hoy && levelHere(hoy, code, d.now), falta = faltaPorLectura(d.feed, d.now);
  return html`<p>Lo que sí sabe este sitio de <strong>${entero(d, code)}</strong>: ${lineaDe(items, code, d)}${l ? html` El más alto hoy: ${etiqueta({ a: hoy, l, r: alcanza(hoy, l) })}.` : ''} Véalos en ${enlace(d, code)}.</p>${puedeFaltar(falta)}`;
}

/** Los avisos de un lugar. Si se preguntó por un huaico o una inundación, los teléfonos van primero. */
export function placeAnswer(t, d, code) {
  const otros = d.nombres ? homonimos(code, indiceDe(d.nombres)) : [];
  const peligro = nombraPeligro(t);
  return out(html`${peligro ? enPeligro : ''}${titulo(t, d, code)}${avisosAqui(t, d, code)}
    <p>Cada aviso, el riesgo esperado por lluvias y los desastres pasados: ${enlace(d, code)}.</p>
    ${otros.length ? html`<p>Hay otro lugar con ese nombre: ${raw(otros.map((c) => String(html`<a href="#/zona?area=${c}">${entero(d, c)}</a>`)).join(', '))}.</p>` : ''}
    ${PRONOSTICO}${peligro ? '' : enPeligro}`, [`lugar:${code}`]);
}

/** Los ríos por su nombre: las cuencas de la ANA (cuencas-mapa.json) y los ríos grandes que cruzan varias. */
const RIOS = new Map(`Acarí Aguaytía Amazonas Apurímac Atico Azángaro Bigote Bocapán Camaná Cañete Caplina Caravelí Cascajal Casma Chala Chamán Chamaya Chancay Cháparra Chicama Chilca Chili Chillón Chinchipe
  Chira Coata Crisnejas Culebras Fortaleza Huallaga Huancané Huarmey Huatanay Huaura Huayabamba Ica Ilave Inambari Itaya Jequetepeque Lacramarca Lambayeque Leche Locumba Lurín Majes Mantaro Mapacho Marañón Moche
  Moquegua Motupe Nanay Napo Nepeña Ocoña Olmos Omas Pachitea Pampas Pastaza Pativilca Perené Pisco Piura Putumayo Quilca Ramis Reque Rímac Sama Santa Supe Tambo Tambopata Tapiche Tumbes Ucayali Urubamba Utcubamba
  Vilcanota Virú Vítor Yauca Yavarí Zaña Zarumilla`.split(/\s+/).map((n) => [palabras(n)[0], n]));
const ARTICULOS = new Set(['la', 'el', 'de', 'del']);
/** La palabra que sigue a «río»: «el río La Leche» → «leche»; puede no ser un nombre («el río ya creció»). */
const trasRio = (t) => (t.includes('rio') ? t.slice(t.indexOf('rio') + 1).find((w) => !ARTICULOS.has(w)) || '' : '');
const delRio = (a) => (/hidrol/i.test(a.title) ? trasRio(palabras(a.title)) : '');
/** El río que nombra la frase, si es uno conocido o uno que nombra un aviso; o ''. ``codigos``: los lugares que nombra; «en
 * Río Tambo» es un distrito. */
export function rioEn(t, d, codigos = []) {
  const nombre = codigos.some((c) => /^Río /.test(nombreDe(d, c))) ? '' : trasRio(t);
  return nombre && (RIOS.has(nombre) || (alertasDe(d) || []).some((a) => delRio(a) === nombre)) ? nombre : '';
}
/** Un aviso del SENAMHI y la copia que difunde el INDECI llevan el mismo número: va uno, con el plazo que diga alguno. */
function sinCopias(xs) {
  const uno = new Map();
  for (const a of xs) {
    const n = /N° ?(\d+)/.exec(a.title)?.[1] || a.id, ya = uno.get(n);
    uno.set(n, ya ? { ...ya, valid: { until: hasta(ya) || hasta(a) } } : a);
  }
  return [...uno.values()];
}
/** El título sin lo que el INDECI le añade al final: el plazo va aparte y el nombre de su módulo no dice nada. */
const limpio = (titulo) => shortTitle(titulo.replace(/\s*(\(vigencia:|boletín informativo de aviso).*$/i, ''), 160).replace(/\.$/, '');
/** Cuántos avisos de un río se nombran: los de nivel más alto. */
const CABEN = 4;
/** Los avisos vigentes que nombran un río. No dice cómo está el río: solo los avisos que se leyeron. */
export function riverAnswer(d, rio) {
  const items = alertasDe(d);
  if (!items) return out(html`${enPeligro}<p><strong>No sabemos si ese río tiene un aviso ahora:</strong> no se pudieron leer los avisos oficiales. Véalos en ${FUENTES}.</p>`);
  const { now: hoy, soon } = currentAlerts(items, d.now), falta = faltaPorLectura(d.feed, d.now);
  const nombre = RIOS.has(rio) ? `el río ${RIOS.get(rio)}` : 'ese río';
  const suyos = sinCopias(byLevelHere([...hoy, ...soon].filter((a) => delRio(a) === rio), '', d.now)).map((a) => ({ a, l: levelHere(a, '', d.now) }));
  const una = ({ a, l }) => html`<li>${etiqueta({ a, l, r: alcanza(a, l) })} ${limpio(a.title)}. Emitido el ${dia(a.date)}. ${plazo([{ a }], d.now)}</li>`;
  return out(html`${enPeligro}${suyos.length ? html`<p>Avisos oficiales que nombran ${nombre}${suyos.length > CABEN ? `: ${suyos.length}. Los de nivel más alto` : ''}:</p><ul>${suyos.slice(0, CABEN).map(una)}</ul>`
    : html`<p><strong>Ninguno de los avisos vigentes que leyó este sitio nombra ${nombre}.</strong> Eso no quiere decir que no haya peligro.</p>`}
    ${falta.length ? html`<p><strong>Puede faltar alguno:</strong> ${joinEs(falta)}.</p>` : ''}
    <p>Este sitio no mide los ríos: el nivel de cada uno lo publica el <a href="https://www.senamhi.gob.pe/" rel="noopener" target="_blank">SENAMHI</a>. Los avisos de su distrito están en <a href="#/zona">Mi zona</a>.</p>`, RIOS.has(rio) ? [`río:${RIOS.get(rio)}`] : []);
}

/** Lo que ya pasó en un lugar: «¿hubo huaicos en Chosica?». Sin decir cuántos: eso, con sus límites, lo dice la Memoria. */
export function pastPlaceAnswer(t, d, code) {
  return out(html`${titulo(t, d, code)}<p>Los desastres pasados de aquí que registró el INDECI, por año y por peligro: ${enlaceMemoria(d, code)}.</p>
    <p>Los avisos oficiales de hoy: ${enlace(d, code)}.</p>${enPeligro}`, [`lugar:${code}`]);
}

const preguntaCual = (n, casi) => (!casi ? '¿De cuál de estos lugares pregunta?' : n > 1 ? '¿Se refiere a alguno de estos lugares?' : '¿Se refiere a este lugar?');
/** Un nombre de varios lugares, o uno escrito casi así: se pregunta cuál. */
export function choiceAnswer(d, codes, casi) {
  return out(html`<p><strong>${preguntaCual(codes.length, casi)}</strong> Toque ${codes.length > 1 ? 'uno' : 'su nombre'} para ver sus avisos oficiales:</p>
    <ul>${codes.map((c) => html`<li><a href="#/zona?area=${c}">${entero(d, c)}</a></li>`)}</ul>
    <p>Si es otro, búsquelo en <a href="#/zona">Mi zona</a>.</p>${enPeligro}`);
}

/** Sin la lista de distritos no se afirma un lugar: «San Martín» puede ser parte de otro nombre. */
export function sinListaAnswer(d, code) {
  return out(html`<p>No se pudo leer la lista de distritos y provincias. ${code ? html`Si pregunta por el departamento, véalo en ${enlace(d, code)}. ` : ''}Si es otro lugar, elíjalo en <a href="#/zona">Mi zona</a>.</p>${PRONOSTICO}${enPeligro}`, code ? [`lugar:${code}`] : []);
}

// ---------------------------------------------------------------------------
// Los avisos de todo el país
// ---------------------------------------------------------------------------
/** Qué quiere decir el color de un aviso, y los que hay. */
export function coloresAnswer(t, d) {
  const w = warningsAnswer(t, d);
  return { ...w, html: String(html`<p>Un aviso oficial tiene un color según cuánto peligro espera la institución que lo da: <strong>amarillo</strong>, luego <strong>naranja</strong> y luego <strong>rojo</strong>, el más alto. En los avisos del SENAMHI que van de 1 a 4, el 2 es amarillo, el 3 naranja y el 4 rojo. Cada institución explica los suyos en su página.</p>${raw(w.html)}`) };
}

/** Si se pregunta dónde: los nombres de los departamentos van a la vista, sin tener que abrir nada. */
const DONDE = ['donde', 'que/cual/cuales/cuant departament/rejion/zona./zonas./ciudad/lugar/parte/provinci/distrit', 'lista'];
/** El último lugar que la persona abrió en Mi zona, con su cuenta de hoy. */
function suLugar(d) {
  const g = d.guardado, items = alertasDe(d);
  if (!g) return '';
  return html`<p>El último lugar que abrió en Mi zona, <a href="#/zona?area=${g.code}">${g.name || 'verlo'}</a>${items ? html`: ${lineaDe(items, g.code, d)}` : '.'}</p>${items ? puedeFaltar(faltaPorLectura(d.feed, d.now)) : ''}`;
}
/** Los avisos de todo el país, como en la portada, y dónde ver los de un lugar. */
export function warningsAnswer(t, d) {
  const peligro = nombraPeligro(t);
  return out(html`${peligro ? enPeligro : ''}${franjaHoy(d.feed ?? null, d.now, dice(t, DONDE))}
    ${suLugar(d)}
    <p>Para saber los de su distrito, escriba su nombre aquí (por ejemplo, «lluvias en Chosica») o elíjalo en <a href="#/zona">Mi zona</a>. Todos están en el <a href="#/noticias">mapa de alertas</a> y en el <a href="#/boletin">Boletín</a>.</p>
    ${PRONOSTICO}${peligro ? '' : enPeligro}`);
}
