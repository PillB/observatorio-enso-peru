// La franja de la portada: en cuántos departamentos hay ahora un aviso oficial en rojo, antes que cualquier otra cosa.
//
// Usa las mismas cuentas que el mapa de alertas (alertmap.js: ``prepare`` y ``depState``): las dos no pueden diferir.
// No asigna niveles ni vigencias: repite los que dio cada institución, cada una por separado. Nunca dice «no hay avisos
// en rojo»: el sitio solo sabe lo que leyó. Dice cuántos leyó y que ninguno está en rojo; y si la lectura es vieja,
// faltó una fuente o hay un aviso con el nivel sin leer, dice que no lo sabe (``dudas``).

import { html, raw } from './lib/dom.js';
import { ICON } from './icons.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { SIN_NIVEL } from './lib/aviso-lugar.js';
import { joinEs } from './lib/lista.js';
import { prepare, depState, rankNow, rankLater } from './alertmap.js';
import { PHONES } from './content.js';

const H = 36e5;
const ROJO = 3;
const AHORA = new Set(['vigente', 'en-curso']);
/** Pasadas estas horas la lectura es vieja: la misma cuenta con que el mapa la marca (``alertmap.scopeNote``). */
export const HORAS_VIEJA = 12;
/** Lo que llega por una copia del recolector del Perú, que corre una vez al día: el límite de ``observatory.py``
 * (``RELAY_STALE_HOURS``). El sitio acepta copias de hasta 7 días y la fuente sigue figurando como leída. Los avisos de
 * quebradas y de lluvias valen 24 horas, y la lista de avisos de ríos también (``rios.LECTURA_HORAS``): en una copia más
 * vieja que eso no puede haber ninguno vigente. */
const HORAS_COPIA = 36;
const HORAS_COPIA_DE = { 'senamhi-quebradas': 24, 'senamhi-lluvias': 24, 'senamhi-hidrologicos': 24 };
/** Cuánto importa el último boletín de la DHN sobre un sismo, contado desde el sismo: si todavía evalúa, 30 horas; si dio
 * una alerta o una alarma, dos (la de Kamchatka, en julio de 2025, duró más de uno). */
const HORAS_EVALUA = 30;
const HORAS_ALERTA_TSUNAMI = 48;
/** Fuentes del grupo que nunca dan un nivel (focos de calor y sismos medidos): si fallan, no hay un rojo por conocer. */
const SIN_AVISOS = new Set(['firms-focos', 'usgs-sismos']);
/** De qué avisan los rojos, en este orden: primero lo que deja menos tiempo. El 25-12-2026 había rojo por lluvias en
 * la costa norte y por incendios forestales en Lima, y «rojo en 8 departamentos» se leía como lluvias en los ocho. El
 * título se mira solo si la publicación no clasificó el aviso (los de «precipitaciones para 24 horas» llegan así), salvo
 * para un tsunami, que la publicación clasifica como sismo y pide hacer otra cosa. */
export const TSUNAMI = 'Tsunami';
const MOTIVOS = [
  [TSUNAMI, [], /tsunami/i], ['Sismo', ['sismo'], /sismo/i], ['Volcán', ['volcan'], /volc[aá]n/i], ['Huaicos', ['huaico'], /quebrada|hua[iy]co/i],
  ['Ríos e inundaciones', ['inundacion'], /\br[ií]o\b|caudal|desborde|hidrol[oó]gic/i], ['Lluvias', ['lluvias'], /lluvia|precipitaci/i], ['Oleaje', ['oleaje'], /oleaje/i],
  ['Viento', ['viento'], /viento/i], ['Incendios forestales', ['incendio'], /incendio/i], ['Calor', ['calor'], /calor/i], ['Frío', ['frio'], /fr[ií]o|friaje|helada/i],
  ['Falta de agua', ['sequia'], /sequ[ií]a/i],
];
const OTROS = 'Otros avisos';
export const ORDEN = [...MOTIVOS.map(([m]) => m), OTROS];

/** De qué avisa: el primero de sus peligros en ese orden o, si llegó sin clasificar, el que dice su título. */
export function motivoDe(a) {
  if (/tsunami/i.test(a.title)) return TSUNAMI;
  const hit = MOTIVOS.find(([, hz]) => a.hazards.some((h) => hz.includes(h))) || MOTIVOS.find(([, , re]) => re.test(a.title));
  return hit ? hit[0] : OTROS;
}

const nombres = (codes) => joinEs(codes.map((c) => DEP_NAMES[c]));
const cuantos = (n, uno, varios) => (n === 1 ? uno : `${n} ${varios}`);

/** Un aviso que puede estar en rojo sin que el sitio lo sepa: sin nivel ni zonas, de un tipo al que sí se le asigna. */
const porSaber = (a) => AHORA.has(a.phase) && !a.sev && !a.zones.size && !SIN_NIVEL.has(a.status?.code);
/** Las etiquetas del SENAMHI para el rojo en ``levelConflict``: «Rojo», «Umbral rojo» y «Nivel 4» (``severity.SCALES``). */
export const ES_ROJO = /\brojo\b|\bnivel 4\b/i;
/** Aquí sale con un nivel menor y otra fuente oficial le da rojo (``levelConflict``: el PDF y el mapa no coinciden). */
const discrepa = (a) => AHORA.has(a.phase) && ES_ROJO.test(a.conflict?.label || '') && Math.max(rankNow(a, ''), rankLater(a, '')) < ROJO;

/** Un boletín de la DHN en su enlace: «#31-2025-4» es el cuarto del sismo 31 de 2025. */
const NUM_DHN = /#(\d+-\d{4})-(\d+)$/;
const evalua = (a) => a.status?.code === 'en-evaluacion';
/** Los boletines de la DHN de cada sismo, por número y no por fecha: todos llevan la hora del sismo y alguno la corrige
 * hacia atrás (el 28-2026-2). ``{ a, ultimo, sismo }``: ``a`` es el último con un nivel y ``ultimo``, el más nuevo. Una
 * alerta la termina solo otro boletín con nivel («no genera», «cancelación»): ni uno que todavía evalúa ni uno sin leer. */
function porSismo(alerts) {
  const de = new Map();
  for (const a of alerts) {
    const [, id, n] = NUM_DHN.exec(a.it.url || '') || [];
    if (id) de.set(id, [...(de.get(id) || []), { n: Number(n), a }]);
  }
  return [...de.values()].map((xs) => {
    const orden = xs.sort((x, y) => y.n - x.n).map((x) => x.a);
    return { a: orden.find((x) => x.sev), ultimo: orden[0], sismo: orden.map((x) => x.date).sort()[0] };
  });
}
/** Lo que vale hoy de la DHN: una evaluación sin respuesta, un boletín que no se pudo leer, y una alerta o una alarma. */
function ultimosDhn(alerts, now) {
  const hasta = (horas) => porSismo(alerts).filter((x) => (now - Date.parse(x.sismo)) / H <= horas);
  const dos = hasta(HORAS_ALERTA_TSUNAMI);
  return { evalua: hasta(HORAS_EVALUA).some((x) => evalua(x.ultimo)), sinLeer: dos.some((x) => !x.ultimo.sev && !evalua(x.ultimo)), alerta: dos.filter((x) => x.a?.sev?.rank > 1) };
}

/** Las zonas rojas del aviso en un departamento. */
const zonasRojas = (a, d) => a.detail.zones.filter((z) => (z?.levels?.[ROJO] || []).some((c) => c.startsWith(d)));
/** Las rachas en rojo de un aviso en un departamento, [desde, hasta]: los días rojos seguidos (o con menos de una hora entre
 * uno y otro) son una. Rojo el jueves, naranja el viernes y rojo el sábado son dos, y ninguna es «hasta el sábado». Si el
 * aviso no trae zonas, su vigencia. No es el fin del aviso: el N° 533 vence el sábado 26 y deja el rojo de Cajamarca el
 * jueves 24. */
function rachas(a, d) {
  if (!a.zones.size) return [[a.valid?.from || '', a.valid?.until || '']];
  return zonasRojas(a, d).sort((x, y) => Date.parse(x.from) - Date.parse(y.from)).reduce(unDiaMas, []);
}
function unDiaMas(out, { from = '', until = '' }) {
  const ultima = out.at(-1);
  if (!ultima || !(Date.parse(from) <= Date.parse(ultima[1]) + H)) return [...out, [from, until]];
  if (until > ultima[1]) ultima[1] = until;
  return out;
}
/** Hasta cuándo sigue en rojo el departamento con este aviso ('' si no lo dice). */
const finDelRojo = (a, d, now) => rachas(a, d).find(([, fin]) => !(Date.parse(fin) < now))?.[1] || '';
/** Cada racha en rojo que aún no empieza, como un aviso con su ``desde`` y su ``fin``. */
const porVenir = (a, d, now) => rachas(a, d).filter(([desde]) => !(Date.parse(desde) <= now)).map(([desde, fin]) => ({ ...a, desde, fin }));

/** Quién lo dio, con su propia palabra para el nivel si no es «Rojo»: «SENAMHI (Peligro extremo)», «PTWC (Amenaza de
 * tsunami)». La copia de un aviso del SENAMHI que difunde el INDECI es del SENAMHI. */
function quien(a) {
  const inst = a.inst !== 'SENAMHI' && /\bdel SENAMHI\b/.test(a.title) ? `SENAMHI, difundido por ${a.inst}` : a.inst;
  return a.sev && a.sev.label !== 'Rojo' && a.sev.rank === ROJO ? `${inst} (${a.sev.label})` : inst;
}

/** El SENAMHI da dos niveles rojos a los incendios, «muy alto» y «extremo» (``severity.SCALES``). El 30-12-2026 Lima tenía los dos a la
 * vez, y la portada decía el menor. */
const masAlto = (a) => (/\bextremo\b/i.test(a.sev?.label || '') ? 1 : 0);
/** El nivel menor sobra donde el mayor cubre lo mismo. Si empieza antes o termina después, van los dos, cada uno con su plazo: decir solo
 * «extremo desde el miércoles» callaría que el rojo empieza el lunes. */
const sobra = (y, filas, mejor) => filas.some((z) => z.d === y.d && z.inst === y.inst && z.alto > y.alto && !mejor(y, z));

/** Apunta los avisos rojos de un departamento (o de ninguno: ``d`` = '') en cada peligro: quién lo dio, cuándo, y desde
 * o hasta cuándo (``cuando``). Dos instituciones no se juntan: cada una dio su plazo. Si una dio dos del mismo peligro
 * para el mismo lugar y nivel, queda la primera, salvo que otra cubra más (``mejor``); de otro nivel, lo dice ``sobra``. */
function apunta(motivos, d, rojos, cuando, mejor) {
  for (const a of rojos) {
    const m = motivoDe(a);
    if (!motivos.has(m)) motivos.set(m, { deps: [], sinLugar: false, filas: [] });
    const x = motivos.get(m), f = { d, inst: a.inst, alto: masAlto(a), quien: quien(a), date: a.date, plazo: cuando(a), sigue: '' };
    if (!d) x.sinLugar = true;
    else if (!x.deps.includes(d)) x.deps.push(d);
    const i = x.filas.findIndex((y) => y.d === d && y.inst === f.inst && y.alto === f.alto);
    if (i < 0) x.filas.push(f);
    else if (mejor(f, x.filas[i])) x.filas[i] = f;
    x.filas = x.filas.filter((y) => !sobra(y, x.filas, mejor));
  }
}
const masTarde = (a, b) => b.plazo && (!a.plazo || a.plazo > b.plazo);
const masPronto = (a, b) => a.plazo < b.plazo;

/** Un rojo que viene frente a los que ya hay de ese peligro en el lugar. ``true``: no agrega nada, porque termina antes
 * que uno de ellos de su nivel o más. Si es de la misma institución y empieza antes de que el de ahora termine (o en la hora siguiente), es
 * el mismo peligro que sigue: se anota en su fila (``sigue``). «Hasta el jueves 24, 12:00» se lee como «después ya
 * pasó», y el SENAMHI ya había dado otro para Piura hasta el sábado. */
function yaDicho(filas, { inst, desde, fin, sev }, d) {
  const aqui = filas.filter((f) => f.d === d && f.alto >= masAlto({ sev }));
  if (fin && aqui.some((f) => (f.sigue || f.plazo) >= fin)) return true;
  const antes = aqui.find((f) => f.inst === inst && Date.parse(desde) <= Date.parse(f.sigue || f.plazo) + H);
  if (!antes || !fin) return false;
  antes.sigue = fin;
  return true;
}

/** Suma un lugar a la cuenta: su nivel de hoy, de qué es cada rojo de ahora y cada rojo que viene. */
function suma(out, d, list, now) {
  const st = depState(list, d);
  if (d && !st.soon && st.rank > 0) out[st.rank].push(d);
  apunta(out.motivos, d, list.filter((a) => AHORA.has(a.phase) && rankNow(a, d) === ROJO), (a) => finDelRojo(a, d, now), masTarde);
  const vienen = list.filter((a) => rankLater(a, d) === ROJO).flatMap((a) => porVenir(a, d, now)).sort((a, b) => (a.desde < b.desde ? -1 : 1));
  apunta(out.viene, d, vienen.filter((a) => !yaDicho(out.motivos.get(motivoDe(a))?.filas || [], a, d)), (a) => a.desde, masPronto);
}

/** Las fuentes de avisos: cuántas respondieron, cuáles no y las que llegaron en una copia demasiado vieja. */
function fuentesDe(feed, now) {
  const src = ((feed.groups || []).find((g) => g.id === 'alertas')?.sources || []).filter((s) => !SIN_AVISOS.has(s.id));
  const horas = (s) => (now - Date.parse(s.copyAt)) / H;
  const tope = (s) => HORAS_COPIA_DE[s.id] || HORAS_COPIA;
  return { total: src.length, ok: src.filter((s) => s.ok).length, faltan: src.filter((s) => !s.ok),
    viejas: src.filter((s) => s.ok && s.copyAt && !(horas(s) <= tope(s))), copia: src.filter((s) => s.ok && s.copyAt).map((s) => s.copyAt).sort()[0] || '' };
}

/** Los departamentos con cada nivel ahora (``3`` rojo, ``2`` naranja, ``1`` amarillo), por código; de qué es cada rojo
 * de ahora (``motivos``) y cada uno que viene (``viene``), también los que la fuente publicó sin departamento, como una
 * amenaza de tsunami para todo el litoral; y lo que impide saber si hay otro. */
export function nivelesHoy(feed, now = Date.now()) {
  const { alerts, generatedAt } = prepare(feed, now);
  const out = { 3: [], 2: [], 1: [], motivos: new Map(), viene: new Map(), fuentes: fuentesDe(feed, now), generatedAt,
    vigentes: alerts.filter((a) => AHORA.has(a.phase)).length, porSaber: alerts.filter(porSaber).length,
    discrepan: alerts.filter(discrepa).length, dhn: ultimosDhn(alerts, now) };
  for (const d of Object.keys(DEP_NAMES).sort()) suma(out, d, alerts.filter((a) => a.deps.includes(d)), now);
  suma(out, '', alerts.filter((a) => !a.deps.length), now);
  return out;
}

/** El nombre corto de una fuente: sin lo que va entre paréntesis (su servidor). */
const corto = (s) => String(s.name || s.id || '').replace(/\s*\(.*$/, '');
const cuales = (list) => (list.length <= 2 && list.every(corto) ? ` (${joinEs(list.map(corto))})` : '');

const formato = (o) => new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, ...o });
const DIA = formato({ weekday: 'long' }), FECHA = formato({ month: 'long', year: 'numeric' });
/** «jueves 24, 22:29». Una hora fija: «hace 3 h» envejece en una página abierta y haría repintar la franja cada hora. */
const dia = (iso) => DIA.format(new Date(iso));
/** Lo ya pasado; con más de seis días, con su mes: «jueves 24» puede ser el de hace tres meses. */
function del(iso, now) {
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return 'de una hora que no se conoce';
  return `del ${(now - t > 6 * 24 * H ? FECHA : DIA).format(t)}`;
}

/** Lo que falta por la lectura: es vieja, una fuente no respondió o lo suyo llegó en una copia vieja. */
function dudasDeLectura(n, now) {
  const { total, faltan, viejas, copia } = n.fuentes;
  return [
    total ? '' : 'no se sabe qué fuentes de avisos respondieron',
    (now - Date.parse(n.generatedAt)) / H <= HORAS_VIEJA ? '' : `la última lectura es ${del(n.generatedAt, now)}`,
    faltan.length ? `${faltan.length} de ${total} fuentes de avisos no ${faltan.length === 1 ? 'respondió' : 'respondieron'}${cuales(faltan)}` : '',
    viejas.length ? `lo último de ${cuantos(viejas.length, 'una fuente', 'fuentes')}${cuales(viejas)} es ${del(copia, now)}` : '',
  ];
}

/** Lo mismo para una página que solo tiene la publicación (Mi zona): por qué puede faltarle un aviso. */
export const faltaPorLectura = (feed, now) => dudasDeLectura({ fuentes: fuentesDe(feed, now), generatedAt: feed.generatedAt }, now).filter(Boolean);

/** Por qué el sitio no puede decir que no hay otro rojo: por la lectura, o por un aviso cuyo nivel no se conoce. */
export function dudas(n, now) {
  return [
    ...dudasDeLectura(n, now),
    n.porSaber ? `el nivel de ${cuantos(n.porSaber, 'un aviso vigente', 'avisos vigentes')} no se pudo leer` : '',
    n.discrepan ? `otra fuente oficial da rojo a ${cuantos(n.discrepan, 'un aviso que aquí sale', 'avisos que aquí salen')} con un nivel menor` : '',
    n.dhn.evalua ? 'el último boletín de la DHN sobre un sismo reciente no dice todavía si genera un tsunami' : '',
    n.dhn.sinLeer ? 'no se pudo leer el último boletín de la DHN sobre un sismo reciente' : '',
  ].filter(Boolean);
}

const mapa = html`<a href="#/noticias?ver=mapa">Ver el mapa de alertas</a>`;
const fuentes = html`el <a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">SENAMHI</a> y el <a href="https://www.gob.pe/indeci" rel="noopener" target="_blank">INDECI</a>`;
const telefonos = html`En una emergencia llame al ${PHONES.slice(0, 2).map(([n, quien], i) => html`${i ? ' o al ' : ''}<a href="tel:${n}">${n}</a> (${quien})`)}.`;
const dhn = (texto) => html`<a href="https://www.dhn.mil.pe/portal/boletin-sismo-tsunami" rel="noopener" target="_blank">${texto}</a>`;
const DHN = html`<p>El nivel de un tsunami para el Perú lo da la ${dhn('Dirección de Hidrografía y Navegación (DHN)')}. Otros centros solo informan a los países.</p>`;
/** Dónde ver lo que aquí falta. Si la duda es de un tsunami, en la DHN: el SENAMHI y el INDECI no dan ese nivel. */
const deLaDhn = (n) => n.dhn.evalua || n.dhn.sinLeer;
const veaEn = (n, no) => (deLaDhn(n) ? html`Vea el boletín en la ${dhn('DHN')}${no.length > 1 ? html`, y los demás avisos en ${fuentes}` : ''}.` : html`Véalos en ${fuentes}.`);
const SIN_DEP = 'su fuente no indica el departamento';

/** ``corto`` se ve siempre; ``mas`` = [título, cuerpo] se abre al tocarlo. En un teléfono empieza cerrado: la franja no
 * debe sacar el estado del ENFEN de la primera pantalla. */
const caja = (cls, icon, corta, mas, abierta) => html`<div class="notice hoy ${cls}" role="status">${raw(icon)}<div><p>${corta}</p>${mas ? html`<details class="more"${raw(abierta ? ' open' : '')}><summary>${mas[0]}</summary>${mas[1]}</details>` : ''}</div></div>`;
/** Cuándo se leyó y, si algo llegó en una copia bastante más vieja, de cuándo es esa. */
const leido = (n, now) => html`<p>${mapa}. <span class="muted small">Lectura ${del(n.generatedAt, now)}${n.fuentes.copia && Date.parse(n.generatedAt) - Date.parse(n.fuentes.copia) > 6 * H ? `; una parte, en una copia ${del(n.fuentes.copia, now)}` : ''}.</span></p>`;

const grupos = (motivos) => ORDEN.filter((m) => motivos.has(m)).map((m) => [m, motivos.get(m)]);
const conDep = (x, deps) => [deps, x.sinLugar ? SIN_DEP : ''].filter(Boolean).join('; ');
/** «Lluvias: Piura y Tumbes.» Con muchos departamentos, cuántos: los nombres están en el detalle. */
const corta = (m, x, muchos) => html` <strong>${m}:</strong> ${conDep(x, muchos && x.deps.length > 3 ? `${x.deps.length} departamentos` : nombres(x.deps))}.`;
/** Un rojo sin clasificar se nombra arriba solo donde no hay otro: la copia del INDECI del aviso N° 533 llega sin decir
 * de qué es, y «Otros avisos» en los mismos cinco departamentos parecía otro peligro. En el detalle está siempre.
 * ``dichos``: los departamentos que ya se nombraron por otro lado. */
function aLaVista(motivos, dichos = []) {
  const ya = new Set([...dichos, ...grupos(motivos).filter(([m]) => m !== OTROS).flatMap(([, x]) => x.deps)]);
  return grupos(motivos).map(([m, x]) => (m === OTROS ? [m, { ...x, deps: x.deps.filter((d) => !ya.has(d)) }] : [m, x])).filter(([, x]) => x.deps.length || x.sinLugar);
}
const total = (de) => de.reduce((k, [, x]) => k + x.deps.length, 0);
const cortas = (de, muchos) => de.map(([m, x]) => corta(m, x, muchos));
const hasta = (f) => (f.plazo ? `hasta el ${dia(f.plazo)}${f.sigue ? `, y sigue con otro aviso hasta el ${dia(f.sigue)}` : ''}` : `emitido el ${dia(f.date)}, sin hora de término`);
const desde = (f) => (f.plazo ? `desde el ${dia(f.plazo)}` : 'sin hora de inicio');
/** Las filas de una institución, juntas las que tienen el mismo plazo: «Piura y Tumbes, hasta el sábado 26, 23:59; …». */
function porPlazo(filas, frase) {
  const por = new Map();
  for (const f of [...filas].sort((a, b) => (a.plazo < b.plazo ? -1 : a.plazo > b.plazo ? 1 : 0))) por.set(frase(f), [...(por.get(frase(f)) || []), f.d]);
  return [...por].map(([t, deps]) => `${conDep({ sinLugar: deps.includes('') }, nombres(deps.filter(Boolean)))}, ${t}`).join('; ');
}
/** «Lluvias, SENAMHI: …», una línea por institución. */
const largas = (motivos, frase) => grupos(motivos).flatMap(([m, x]) => [...new Set(x.filas.map((f) => f.quien))]
  .map((q) => html`<li><strong>${m}</strong>, ${q}: ${porPlazo(x.filas.filter((f) => f.quien === q), frase)}.</li>`));
/** Los rojos que vienen, con quién los dio y desde cuándo. */
const loQueViene = (n) => (n.viene.size ? html`<p>Llegan a rojo en los próximos días:</p><ul>${largas(n.viene, desde)}</ul>` : '');
/** Los que vienen, a la vista: donde ese peligro no está en rojo (``nuevos``) y donde ya lo está y vuelve a estarlo
 * después, por el mismo aviso o por otro (``otros``). «En rojo ahora: Lima. Llega a rojo: Lima» se leía como un error. */
function losQueVienen(n) {
  const sigue = [...n.motivos.values()].flatMap((x) => x.filas.filter((f) => f.sigue).map((f) => f.d));
  const de = aLaVista(n.viene, sigue);
  const parte = (ya) => de.map(([m, x]) => { const hay = n.motivos.get(m); return [m, { deps: x.deps.filter((d) => Boolean(hay?.deps.includes(d)) === ya), sinLugar: x.sinLugar && Boolean(hay?.sinLugar) === ya }]; })
    .filter(([, x]) => x.deps.length || x.sinLugar);
  return { nuevos: parte(false), otros: parte(true) };
}
/** «lluvias (6 departamentos), calor (14) y ríos e inundaciones (1)»: qué peligros y en cuántos lugares, cuando los nombres
 * ya no caben. Van cuatro, en el orden de ``ORDEN``. */
function resumen(de) {
  const partes = de.slice(0, 4).map(([m, x], i) => `${m.toLowerCase()}${x.deps.length ? ` (${i ? x.deps.length : cuantos(x.deps.length, '1 departamento', 'departamentos')})` : ''}`);
  return `${joinEs(de.length > 4 ? [...partes, 'otros peligros'] : partes)}.`;
}
/** Los rojos que se ven sin abrir nada, de lo más completo a lo más corto (``modo``): 0, todos los nombres; 1, cuántos
 * departamentos en los que vienen; 2, también en los de ahora; 3, solo los peligros y su cuenta. Los que vienen ceden
 * primero. ``cuenta``: si algún nombre quedó solo en el detalle, su título lo dice. */
function aPrimeraVista(n, modo) {
  const ahora = aLaVista(n.motivos), { nuevos, otros } = losQueVienen(n), hay = nuevos.length + otros.length > 0;
  if (modo === 3) return { ahora: ` ${resumen(ahora)}`, viene: hay ? html` <strong>${ahora.length ? 'Vendrán más' : 'Habrá rojos'} en los próximos días.</strong>` : '', hay, cuenta: true };
  const linea = (t, de) => (de.length ? html` <strong>${t} en los próximos días:</strong>${cortas(de, modo > 0)}` : '');
  const sinNombres = (de) => de.some(([, x]) => x.deps.length > 3);
  return { ahora: cortas(ahora, modo > 1), viene: html`${linea('Llega a rojo', nuevos)}${linea('Otro periodo en rojo', otros)}`, hay,
    cuenta: (modo > 1 && sinNombres(ahora)) || (modo > 0 && sinNombres([...nuevos, ...otros])) };
}
const titulo = (v, resto) => (v.cuenta ? `Dónde, quién y ${resto}` : `Quién los dio y ${resto}`);
/** Lo que entra sin sacar el estado del ENFEN de la primera pantalla de un teléfono de 390 × 664: siete líneas, también con
 * la letra ancha de un Android (``test_la_franja_cabe_en_un_telefono``). Contar departamentos no alcanzaba: el 25-12-2026,
 * con cinco peligros en rojo, la prueba de la portada detuvo la publicación. */
export const CABEN = 205;
const largo = (h) => String(h).replace(/<[^>]+>/g, '').length;
/** De varias maneras de decir lo mismo, la primera que cabe; si ninguna, la última. */
const laQueCabe = (maneras) => maneras.map((f) => f()).find((x) => largo(x.corta) <= CABEN) || maneras.at(-1)();
const deTsunami = (n) => (n.motivos.has(TSUNAMI) || deLaDhn(n) || n.dhn.alerta.length ? DHN : '');
/** Lo que la DHN tiene dicho de un tsunami, con su palabra, aunque su nivel no sea el rojo: va primero. */
const alertaDhn = (n, now) => n.dhn.alerta.map(({ a, sismo }) => html`<strong>${a.sev.label} de la DHN</strong> por el sismo ${del(sismo, now)}: vea el <a href="${a.it.url}" rel="noopener" target="_blank">boletín de la DHN</a>. `);

/** Cuántos leyó, cuando ninguno está en rojo. ``otros``: ya se dijo antes una alerta de la DHN. */
function leidos(n, otros) {
  if (!n.vigentes) return `Este sitio no leyó ningún ${otros ? 'otro ' : ''}aviso oficial vigente.`;
  return `Ninguno de los ${otros ? 'otros ' : ''}avisos oficiales vigentes que leyó este sitio (${n.vigentes}) está en rojo.`;
}

/** «Puede haber más» con sus razones o, si no caben, en una frase: las razones van al detalle (``porQue``). Lo de la DHN no se
 * acorta nunca: mientras evalúa un tsunami, o si no se pudo leer su boletín, eso es lo que hay que saber. */
function puedeHaberMas(n, no, breve) {
  if (!no.length) return '';
  const veaDhn = deLaDhn(n) ? html` Vea el boletín en la ${dhn('DHN')}.` : '';
  if (!breve) return html` <strong>Puede haber más${n.fuentes.ok ? '' : ' y esto puede haber cambiado, porque no se pudieron leer los avisos oficiales'}:</strong> ${joinEs(no)}.${veaDhn}`;
  // Con una alerta de la DHN delante, su enlace ya está a la vista.
  if (veaDhn) return html` <strong>${n.dhn.evalua ? 'La DHN evalúa si un sismo genera un tsunami.' : 'No se pudo leer lo último de la DHN sobre un sismo.'}</strong>${n.dhn.alerta.length ? '' : veaDhn}`;
  return n.fuentes.ok ? html` <strong>Puede haber más</strong> que este sitio no leyó.` : html` <strong>Puede haber cambiado:</strong> no se pudieron leer los avisos oficiales.`;
}
const porQue = (n, no) => (no.length ? html`<p>Puede haber más avisos en rojo: ${joinEs(no)}. ${veaEn(n, no)}</p>` : '');

const razonCorta = (n) => (n.dhn.evalua ? 'la DHN todavía evalúa un tsunami' : n.dhn.sinLeer ? 'no se pudo leer lo último de la DHN' : 'no se pudo leer todo');
function noSabemos(n, no, antes, breve) {
  const pregunta = html`<strong>No sabemos si hay ${antes ? 'otros ' : ''}avisos oficiales en rojo ahora:</strong>`;
  // Con una alerta de la DHN delante, su enlace ya está a la vista y los otros van al detalle.
  return breve ? html`${pregunta} ${razonCorta(n)}.${antes ? '' : html` ${veaEn(n, no)}`}` : html`${pregunta} ${joinEs(no)}. ${veaEn(n, no)}`;
}

/** Cada manera de decirlo: ``[modo de aPrimeraVista, dudas en breve]``. Los nombres de ahora son lo último que se pierde. */
const MANERAS = [[0, false], [1, false], [1, true], [2, true], [3, true]];

function sinRojo(n, now, abierta) {
  const antes = alertaDhn(n, now), no = dudas(n, now);
  const { corta, v, breve } = laQueCabe(MANERAS.map(([modo, breve]) => () => {
    const v = aPrimeraVista(n, modo);
    return { v, breve, corta: html`${antes}${no.length ? noSabemos(n, no, antes.length, breve) : leidos(n, antes.length)}${v.viene}` };
  }));
  const niveles = [[2, 'naranja'], [1, 'amarillo']].filter(([k]) => n[k].length).map(([k, t]) => html`<li>En ${t}: ${nombres(n[k])}.</li>`);
  const mas = [v.hay ? titulo(v, 'desde cuándo') : niveles.length ? 'Qué otros niveles hay' : 'De cuándo es esta lectura',
    html`${loQueViene(n)}${breve ? porQue(n, no) : ''}${niveles.length ? html`<p>Hoy:</p><ul>${niveles}</ul>` : ''}${deTsunami(n)}${n.dhn.alerta.length ? html`<p>${telefonos}</p>` : ''}${leido(n, now)}`];
  // Una alarma de la DHN es su nivel más alto: la caja es la roja aunque no haya otro aviso en rojo.
  const alarma = n.dhn.alerta.some((x) => x.a.sev.rank === ROJO);
  if (no.length || v.hay || antes.length) return caja(...(alarma ? ['notice-alert', ICON.octagon] : ['notice-warn', ICON.triangle]), corta, mas, abierta);
  return caja('notice-info', ICON.info, html`${corta} Eso no quiere decir que no haya peligro.`, mas, abierta);
}

/** Lo más corto, para la noche de una alerta de tsunami o con muchos rojos más: la alerta entera, de qué son los otros y
 * la duda. Si no cabe, ceden los que vienen y después de qué son; lo que falta por saber (``duda``) no cede. */
const PARTES = [[true, true], [true, false], [false, false]];
function conAlerta(n, antes, duda, [cuales, vienen]) {
  const de = aLaVista(n.motivos).map(([m]) => m.toLowerCase());
  const lista = cuales ? html`:</strong> ${joinEs(de.length > 3 ? [...de.slice(0, 3), 'otros peligros'] : de)}.` : html`.</strong>`;
  return html`${antes}<strong>${antes.length ? 'También hay otros avisos' : 'Hay avisos'} en rojo ahora${lista}${vienen ? aPrimeraVista(n, 3).viene : ''}${duda}`;
}

function conRojo(n, now, abierta) {
  const no = dudas(n, now), antes = alertaDhn(n, now);
  const { corta, v, breve } = laQueCabe(MANERAS.map(([modo, breve]) => () => {
    const v = aPrimeraVista(n, modo), donde = modo < 3 && n[3].length ? ', en zonas de' : '';
    return { v, breve, corta: html`${antes}<strong>Avisos oficiales en rojo ahora${donde}:</strong>${v.ahora}${v.viene}${puedeHaberMas(n, no, breve)}` };
  }).concat(PARTES.map((partes) => () => ({ v: { cuenta: true }, breve: true, corta: conAlerta(n, antes, puedeHaberMas(n, no, true), partes) }))));
  return caja('notice-alert', ICON.octagon, corta,
    [titulo(v, 'hasta cuándo'), html`<ul>${largas(n.motivos, hasta)}</ul>${loQueViene(n)}${breve ? porQue(n, no) : ''}${deTsunami(n)}<p>${telefonos}</p>${leido(n, now)}`], abierta);
}

const algoSeSabe = (n) => Boolean(n.fuentes.ok || n.motivos.size || n.viene.size || n.dhn.alerta.length);

/** La franja. ``feed``: undefined mientras se lee, null si no se pudo leer. ``abierta``: con el detalle a la vista. */
export function franjaHoy(feed, now = Date.now(), abierta = false) {
  if (feed === undefined) return caja('notice-info hoy-lee', ICON.info, html`<span class="muted">Leyendo los avisos oficiales de hoy…</span>`);
  const n = feed ? nivelesHoy(feed, now) : null;
  // Sin ninguna fuente, lo rojo que ya se sabía se dice igual, con la duda al lado: el mapa lo sigue mostrando.
  if (!n || !algoSeSabe(n)) return caja('notice-warn', ICON.triangle, html`No se pudieron leer los avisos oficiales: esta página no sabe si su zona tiene uno. Véalos en ${fuentes}. ${telefonos}`);
  return (n.motivos.size ? conRojo : sinRojo)(n, now, abierta);
}
