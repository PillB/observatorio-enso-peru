// Asistente de datos determinista. No es un modelo de lenguaje: reconoce
// la intención de la pregunta con reglas y responde solo con valores de la
// publicación vigente, citando cada evidencia (serie, periodo, fuente e
// identificador de publicación). No emite alertas ni pronósticos propios.

import { html, raw, $ } from './lib/dom.js';
import * as F from './lib/format.js';
import { ICON } from './icons.js';
import { opcional } from './lib/archivo.js';
import { dice, palabras, sinCortesia } from './lib/texto.js';
import { indiceDe, lugaresEn, parecidos, depIn, sinLugares } from './lib/lugar-dicho.js';
import { enPeligro, hablar, preguntaPorQue, talvezUrgente, urgencia } from './lib/urgencias.js';
import * as R from './lib/respuestas.js';
import { rioEn, choiceAnswer, coloresAnswer, enlace, pastPlaceAnswer, placeAnswer, placeLine, riverAnswer, sinListaAnswer, warningsAnswer } from './lib/respuestas-avisos.js';
import { savedPlace } from './zona.js';

export { depIn };
const { out } = R;

/** Ejemplos con las palabras de la gente: primero lo que se pregunta cuando hay peligro. */
const SUGGEST = [
  '¿Va a llover en Piura?',
  '¿Qué departamentos están en rojo?',
  '¿Cuándo termina El Niño?',
  '¿Estamos en El Niño?',
  '¿Qué tan caliente está el mar?',
  '¿Cómo se compara con 1997?',
  '¿Cuál es el último valor de Niño 1+2?',
  '¿Qué es el RONI?',
  '¿Qué dice la señal del equipo GRD?',
  '¿Cuándo se actualizaron los datos?',
];

/** A la vista antes de la primera pregunta: quien está en peligro no tiene que preguntar nada. */
const EMERGENCIA = html`<p class="qa-siempre">En una emergencia llame al <a href="tel:115">115</a> (Defensa Civil) o al <a href="tel:116">116</a> (Bomberos). ${hablar}</p>`;

export const assistantView = {
  render() {
    return html`
      <div class="page-head"><div class="eyebrow">Asistente</div><h1>Pregunte sobre los datos</h1>
        <p>Asistente automático basado en reglas (no usa inteligencia artificial generativa). Responde solo con los datos de la publicación vigente y muestra la evidencia de cada cifra.</p></div>
      <section class="card qa" data-tour-id="assistant" aria-labelledby="qa-h">
        <h2 id="qa-h" class="visually-hidden">Conversación</h2>
        <form id="qa-form" class="row qa-caja" autocomplete="off">
          <label for="qa-in" class="visually-hidden">Su pregunta</label>
          <input id="qa-in" class="input grow" maxlength="300" placeholder="¿Va a llover en Piura?" enterkeyhint="send">
          <button class="btn" type="submit">${raw(ICON.send)}<span>Preguntar</span></button>
        </form>
        <div class="suggest" data-tour-id="assistant-suggest" role="group" aria-label="Preguntas sugeridas">${SUGGEST.map((q) => html`<button type="button" class="pill-btn" data-q="${q}">${q}</button>`)}</div>
        ${EMERGENCIA}
        <div id="qa-log" class="qa-log" aria-live="polite" data-conserva></div>
        <p class="muted small">El asistente no emite alertas ni recomendaciones de emergencia. Para decisiones, consulte a ENFEN, SENAMHI e INDECI.</p>
      </section>`;
  },

  after(S, load) {
    const form = $('#qa-form'), caja = $('#qa-in'), log = $('#qa-log');
    const datos = archivos(load);
    pegaCaja(form);
    let ultima = '';
    const ask = (q) => {
      // La misma pregunta otra vez (dos toques seguidos, o la pestaña que quedó abierta) se responde de nuevo, con la
      // hora de ahora, en el mismo sitio.
      if (q === ultima) log.firstElementChild.remove();
      responde(log, q, S, datos);
      ultima = q;
      alaVista(form, log.firstElementChild);
    };
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const q = caja.value.trim();
      caja.value = '';
      if (q) { ask(q); sueltaTeclado(caja); } else caja.focus();
    });
    document.querySelectorAll('[data-q]').forEach((b) => b.addEventListener('click', () => { ask(b.dataset.q); if (puntero()) caja.focus({ preventScroll: true }); }));
  },
};

const puntero = () => matchMedia('(pointer: fine)').matches;
/** En un teléfono el teclado tapa media pantalla: se guarda, para que se vea la respuesta. */
const sueltaTeclado = (caja) => { if (!puntero()) caja.blur(); };

/** La caja se queda pegada debajo de la cabecera del sitio, que cambia de alto con el ancho, la versión y la letra. */
let mirando = null;
function pegaCaja(form) {
  const cab = $('.site-header');
  mirando?.disconnect();
  if (!cab) return;
  mirando = new ResizeObserver(() => form.parentElement.style.setProperty('--qa-cab', `${cab.offsetHeight}px`));
  mirando.observe(cab);
}
/** La respuesta nueva va arriba de las otras y empieza justo debajo de la caja, que siempre está a la vista: preguntar
 * otra vez no pide subir por toda la conversación. No se mueve nada si ya se ve entera. */
function alaVista(form, turno) {
  const cs = getComputedStyle(form), { top, bottom } = turno.getBoundingClientRect();
  if (top >= form.getBoundingClientRect().bottom && bottom <= innerHeight) return;
  const tapa = (parseFloat(cs.top) || 0) + (cs.position === 'sticky' ? form.offsetHeight : 0);
  scrollBy({ top: top - tapa - 8, behavior: 'instant' });
}

/** Los avisos y la lista de lugares, que se piden al abrir la página. Cada uno es undefined mientras se lee y null si no
 * llegó; en ese caso se pide otra vez con la siguiente pregunta. */
function archivos(load) {
  const pide = { feed: () => load('feed.json'), nombres: () => opcional('assets/historico/resumen.json').then((r) => r?.nombres) };
  const claves = Object.keys(pide), d = {}, yendo = {};
  const trae = (k) => { yendo[k] ??= pide[k]().catch(() => null).then((v) => { d[k] = v ?? null; delete yendo[k]; }); return yendo[k]; };
  const faltan = () => claves.filter((k) => !d[k]);
  faltan().forEach(trae);
  return { ahora: () => ({ ...d, now: Date.now(), guardado: savedPlace() }), completo: () => !faltan().length, leyendo: () => claves.some((k) => d[k] === undefined), todo: () => Promise.all(faltan().map(trae)) };
}

/** Cuánto se espera a los avisos antes de responder sin ellos. */
const ESPERA_MS = 6000;
const turnoNuevo = (q) => html`<div class="qa-turn"><div class="qa-q">${q}</div><p class="qa-wait muted">Buscando en los datos publicados…</p></div>`;
/** Pone la pregunta arriba y su respuesta debajo. Una respuesta que usa los avisos o la lista de lugares los espera un
 * momento; si no llegan dice que no se pudieron leer, y se corrige sola cuando llegan. */
function responde(log, q, S, datos) {
  log.insertAdjacentHTML('afterbegin', String(turnoNuevo(q)));
  const turno = log.firstElementChild;
  const a = answer(q, S, datos.ahora());
  const espera = a.usaArchivos && !datos.completo();
  if (!espera || !datos.leyendo()) muestra(turno, a, S);
  if (!espera) return;
  const pinta = () => muestra(turno, answer(q, S, datos.ahora()), S);
  const listo = datos.todo();
  turno.dataset.pendiente = '1'; // con los archivos sin llegar, la respuesta puede cambiar: no se guarda para volver
  Promise.race([listo, new Promise((ok) => setTimeout(ok, ESPERA_MS))]).then(pinta);
  listo.then(() => { pinta(); delete turno.dataset.pendiente; });
}
/** Escribe la respuesta si dice algo distinto de lo que ya se ve. */
function muestra(turno, a, S) {
  const texto = String(html`${raw(a.html)}${a.evidence.length ? html`<div class="evid">Evidencia: ${a.evidence.join(' · ')} · publicación ${S.pub}</div>` : ''}`);
  if (turno.dataset.dice === texto) return;
  turno.dataset.dice = texto;
  const caja = turno.querySelector('.qa-a, .qa-wait');
  caja.outerHTML = `<div class="qa-a">${texto}</div>`;
}

// ---------------------------------------------------------------------------
// Las reglas
// ---------------------------------------------------------------------------
const LOCAL_SOI = '<p>No existe un «SOI costero». El SOI es un índice de escala cuenca: compara la presión en Tahití y en Darwin (Australia). Para la costa peruana se usan la temperatura del mar en Niño 1+2 y el ICEN.</p>';

const NINO = ['nino.', 'ninos.', 'nina.', 'ninio.', '~fenomeno', 'enso.'];
/** El Niño, y no una niña o un niño: «mi niña», «un niño de 5 años». */
const esNino = (t) => dice(t, NINO) && !dice(t, ['mi./mis./su./sus.+nino/nina']);
/** Las palabras del tiempo y de los peligros de los que hay avisos. */
const LLUVIA = ['llov', 'lluev', '~lluvia', 'sol.', 'aguacero', 'garua', 'chaparr', 'tormenta', 'precipitaci', 'diluvi', 'huaico', 'inund', 'desbord', 'crec rio', 'rio crec', 'oleaj', 'helada', 'friaje', 'graniz', 'nevad', 'nieve', 'sequia', 'viento', 'incendi', 'ola calor', 'hacer/hace/hara calor/frio', 'mucho calor/frio', 'fuerte calor/sol'];
const AVISO = ['aviso', 'alerta', 'clima.', 'tiempo.', 'pronostic', 'riesgo', 'peligr', 'en rojo', 'roja', 'naranja', 'amarill', 'playa', 'nadar/banarme'];
const LUGAR = [...LLUVIA, ...AVISO, 'hoy', 'manana', 'semana', 'como esta', 'que pasa', 'va pasar', 'noticia', 'preocup'];
/** Una estación, un mes o un año que viene: eso no lo dicen los avisos, sino la perspectiva. */
const TEMPORADA = ['verano', 'invierno', 'otono', 'primavera', 'temporada', 'este/proximo ano', 'ano que viene', ...F.MESES.map((m) => `${m}.`), 'septiembre'];
const FUTURO = ['pronostic', 'predic', 'futuro', 'como estara', 'que pasara', 'se espera', 'terminar/termina', 'acaba.', 'acabar', 'hasta cuando', 'dura.', 'durar', 'cuanto durar', 'sera.', 'ser.', 'seguira', 'continuar', 'va seguir/haber/ser', 'habra', 'empeor', 'viene', 'vendra', 'llegar', 'cuando se va/ira'];
const DANOS = ['muert', 'herid', 'fallec', 'murier', 'victima', 'damnific', 'perdid', 'perdio', 'perdida', 'costo', 'dano', 'destru', 'destroz'];
const COMPARA = ['compar', 'peor', 'igual', 'parec', 'mas/menos fuerte/intens', 'diferenci'];

/** Los años de una frase: «1998», «el Niño del 97». */
function anios(t) {
  const enteros = t.filter((w) => /^(1[6-9]|20)\d\d$/.test(w));
  const cortos = t.filter((w, i) => /^\d\d$/.test(w) && ['nino', 'del', 'de', 'ano'].includes(t[i - 1])).map((w) => (Number(w) >= 50 ? `19${w}` : `20${w}`));
  return [...new Set([...enteros, ...cortos])];
}
const SERIES = [
  ['nino12_oisst', ['nino 1 2', 'nino 12']], ['nino34_oisst', ['nino 3 4', 'nino 34']], ['nino3_oisst', ['nino 3']], ['nino4_oisst', ['nino 4']],
  ['icen', ['icen.']], ['roni', ['roni.']], ['oni', ['oni.']], ['soi_troup', ['soi.', 'oscilacion sur', 'presion atmosf']], ['cpac850_anom', ['alisio', 'viento pacifico']],
  ['heat_180w100w', ['contenido calor', 'calor bajo', 'calor superficie', 'calor subsuperfic', 'subsuperfic', '~termoclina']],
];
const serieDe = (t) => SERIES.find(([, re]) => dice(t, re))?.[0];

function d20Answer(S) {
  // D20 calculado de NOAA GODAS: las dos filas de la señal GRD, con su periodo, nivel y la nota sobre el producto.
  const sig = (S.dash.grd?.signals || []).filter((x) => x.id === 'd20_coastal' || x.id === 'd20_global');
  const shown = sig.filter((x) => x.value !== null && !x.stale);
  if (!shown.length) return out('<p>Dato actual no disponible: la profundidad de la isoterma de 20 °C (D20) que el observatorio calcula con NOAA GODAS no está en esta publicación.</p>');
  return out(html`<p>Anomalía mensual de la profundidad de la isoterma de 20 °C (D20), calculada por el observatorio con el modelo de asimilación GODAS de NOAA/CPC (base 1991–2020):</p>
    <ul>${shown.map((x) => html`<li><strong>${x.region}</strong>: ${F.fmtValue(x.value, 'm')} (${F.fmtMonth(x.period)}) — ${x.label}. Umbrales: ${x.basis}.</li>`)}</ul>
    <p class="muted small">${sig[0].reason || ''} Frente a Paita y Chicama, lo que escriben el ENFEN y el IMARPE se muestra aparte en Océano y atmósfera, sin estos umbrales.</p>`,
  shown.map((x) => `grd:${x.id}@${x.period}`));
}

function grdAnswer(S) {
  const g = S.dash.grd;
  if (!g?.signals?.length) return out('<p>No sabemos: la señal del equipo GRD no está en esta publicación.</p>');
  return out(html`<p>${g.disclaimer}</p><ul>${g.signals.map((x) => html`<li><strong>${x.name} (${x.region})</strong>: ${x.label}${x.value !== null && !x.stale ? ` — ${x.direction || F.fmtValue(x.value, x.units)} (${F.fmtMonth(x.period)})` : ''}</li>`)}</ul>`, g.signals.filter((x) => x.period).map((x) => `grd:${x.id}@${x.period}`));
}

function updatedAnswer(S) {
  return out(html`<p>Esta publicación se generó el ${F.fmtDateTime(S.dash.generatedAt)}. El sitio se actualiza cada día. Cada dato tiene su propio periodo de validez, que se indica junto al valor. ${S.dash.health ? `${S.dash.health.sourcesOk} de ${S.dash.health.sourcesTotal} fuentes respondieron con normalidad.` : ''}</p>`, ['publicacion']);
}

/** Sobre el sitio mismo: qué es, dónde bajar los datos y de dónde salen. */
const SITIO = [
  [['descarg', 'baj dato', 'csv.', 'excel'], '<p>Todos los datos se descargan en <a href="#/datos">Datos</a>; los desastres pasados, completos o por lugar, en <a href="#/memoria">Memoria de desastres</a>.</p>'],
  [['suscrib', 'boletin', 'correo'], '<p>Puede recibir el Boletín en su correo: escriba su dirección en <a href="#/boletin?suscribir">Boletín</a>. También puede leerlo allí sin suscribirse. Cada correo trae un enlace para dejar de recibirlo.</p>'],
  [['robot', 'inteligencia artificial', 'eres persona/humano/ia', 'quien eres', 'chatgpt'], '<p>Soy un programa con reglas fijas: busco su pregunta en los datos que publica este sitio. No soy una persona ni una inteligencia artificial.</p>'],
  [['es oficial', 'pagina oficial', 'del estado', 'del gobierno', 'quien hizo/hace', 'quien detras', 'de quien', 'dueno', 'quien >pagina/web/sitio', 'pagina/web/sitio es+del', 'pagina/web/sitio es+de.'], '<p>Este sitio no es del Estado: reúne en un solo lugar los datos y los avisos de las instituciones oficiales, y dice de quién es cada uno. Más en <a href="#/metodologia">Metodología</a>.</p>'],
  [['de donde sac/sal/obtien/vien', 'fuentes', 'confiable', 'metodolog'], '<p>De dónde sale cada dato, cómo se calcula y qué límites tiene está en <a href="#/metodologia">Metodología</a>.</p>'],
];
const siteAnswer = (t) => { const x = SITIO.find(([p]) => dice(t, p)); return x ? out(x[1]) : null; };

const SALUDO = ['como+estas.', 'que+tal.', 'buenos dias', 'buenas tardes/noches', 'buenas.', 'gracias', 'chau.', 'adios.'];
const saludoAnswer = () => out(html`<p>Hola. Puede preguntar, por ejemplo: «lluvias en Piura», «¿cómo está El Niño?» o «¿cuándo termina El Niño?».</p>${enPeligro}`);

/** Lo que no está en los datos del sitio: se dice, con los teléfonos y lo que sí se puede preguntar. */
const noSe = (p) => out(html`<p><strong>No sé responder a eso.</strong> No encontré una respuesta en los datos de este sitio.</p>${p.codigos.length === 1 ? placeLine(p.d, p.codigos[0]) : ''}${enPeligro}
  <p>${hablar}</p>
  <p>Los avisos de su lugar están en <a href="#/zona">Mi zona</a> y los de todo el país en el <a href="#/noticias">mapa de alertas</a>.</p>
  <p>Sí puedo responder sobre los avisos de un lugar, cómo está El Niño, qué se espera, los eventos de otros años, la temperatura del mar y los índices (ICEN, RONI, SOI). Pruebe con otras palabras.</p>`);

/** El lugar que nombra la frase. Sin la lista de distritos solo se reconoce el nombre de un departamento, y sin
 * afirmarlo (``sinListaAnswer``). */
function lugarAnswer(p) {
  const { t, d } = p;
  if (!d.nombres) return p.dep || (dice(t, ['en']) && !dice(t, ['rojo', 'naranja', 'amarill'])) ? sinListaAnswer(d, p.dep) : null;
  if (p.codigos.length) return p.codigos.length === 1 ? placeAnswer(t, d, p.codigos[0]) : choiceAnswer(d, p.codigos);
  const casi = parecidos(t, indiceDe(d.nombres));
  return casi.length ? choiceAnswer(d, casi, true) : null;
}
/** Lo que ya pasó en un lugar: «¿hubo huaicos en Chosica?», «Piura 2017», «¿cuántos muertos hubo en Piura?». */
const PASADO = ['histori', 'desastre', 'hubo', 'que+paso', 'paso+en', 'pasaron', 'ocurri', 'ultim vez', 'cuant vece', 'otro/otros ano/anos', 'antes.', ...DANOS];
const pasadoDeLugar = (p) => p.codigos.length === 1 && !p.nino && (dePasado(p) || (dice(p.t, PASADO) && !deFuturo(p)));
/** Si se pregunta por el lugar: por su tiempo o sus avisos, o no se dice nada más que su nombre. */
const preguntaLugar = (p) => (dice(p.t, LUGAR) && !p.nino) || (p.nombraLugar && p.resto.length <= 1) || (p.nombraLugar && dice(p.t, LLUVIA));

const difiere = (p) => dice(p.t, ['diferenci', 'es lo mismo', 'distint']);
const define = (p) => dice(p.t, ['que/quien/quienes+es./son.', 'significa', 'definici', 'quiere decir', 'explica', 'por+que llama', 'porque llama', 'que+hace']) && !dice(p.t, ['que+es+lo+que']) && !dice(p.t, COMPARA);
const afecta = (p) => (preguntaPorQue(p.t) && !p.nombraLugar && dice(p.t, LLUVIA)) || (p.nino && dice(p.t, ['afect', 'consecuenci', 'efecto', 'causa.', 'causar', 'trae', 'produc', 'provoc', 'impact', 'nino hace', 'hace nino', 'pesca', 'anchovet']));
const dePasado = (p) => p.anios.some((y) => y <= p.ultimo) && !(p.anios.includes(p.ultimo) && dice(p.t, FUTURO));
const deFuturo = (p) => p.anios.some((y) => y > p.ultimo) || (dice(p.t, [...FUTURO, ...TEMPORADA]) && (p.nino || dice(p.t, TEMPORADA) || dice(p.t, ['futuro', 'predic'])));
const delMar = (p) => dice(p.t, ['temperatura/calient/calid/frio/fria/grados/tibia mar/agua', 'mar/agua temperatura/calient/calid/frio/fria/grados/tibia', 'cuanto+esta >mar.']);

/** Las reglas en orden: responde la primera que se cumple y da algo (null: que siga la siguiente). La seguridad va antes
 * que todas, en ``answer``. ``p``: la frase ya leída (``lee``). */
const RULES = [
  [(p) => dice(p.t, ['soi. costero/costa/local']), () => out(LOCAL_SOI)],
  [pasadoDeLugar, (p) => pastPlaceAnswer(p.t, p.d, p.codigos[0])],
  [(p) => dice(p.t, DANOS) && (p.nino || p.anios.length || dice(p.t, ['cuant'])), (p) => R.damageAnswer(p.anios, p.S, p.nino)],
  [(p) => dice(p.t, ['~probabilidad', 'probable', 'porcentaje']), (p) => R.probabilityAnswer(p.t, p.S)],
  [difiere, (p) => R.differenceAnswer(p.t, p.S, p.nino)],
  [afecta, () => R.effectsAnswer()],
  [(p) => define(p) && dice(p.t, ['aviso', 'alerta', 'color', 'nivel', 'rojo', 'roja', 'naranja', 'amarill']) && !p.nino && !R.terminos(p.t).length, (p) => coloresAnswer(p.t, p.d)],
  [define, (p) => R.definitionAnswer(p.t, p.S, p.nino)],
  [(p) => dice(p.t, ['actualiz', 'vigencia', 'fecha de dato', 'cuando se publica']) || (dice(p.t, ['ultimo dato']) && !serieDe(p.t)), (p) => updatedAnswer(p.S)],
  [(p) => dice(p.t, ['d20.', 'isoterma']), (p) => d20Answer(p.S)],
  [(p) => dice(p.t, ['grd.', 'semaforo', 'senal operativa']), (p) => grdAnswer(p.S)],
  [delMar, (p) => R.marAnswer(p.S, p.d.now)],
  [(p) => p.anios.length && dePasado(p) && (p.nino || !p.nombraLugar), (p) => (p.nino || dice(p.t, [...COMPARA, 'que paso', 'como fue', 'hubo', 'evento', ...LLUVIA]) ? R.yearAnswer(p.anios.filter((y) => y <= p.ultimo), p.S, { compara: dice(p.t, ['compar']), nino: !dice(p.t, ['nina.']) && (p.nino || dice(p.t, ['compar'])) }) : null)],
  [(p) => p.nino && !serieDe(p.t) && dice(p.t, ['cuant mes/tiempo/hace', 'hace+cuant', 'desde cuando', 'cuando empezo/comenzo/inicio/fue', 'ultimo']), (p) => R.currentEventAnswer(p.t, p.S)],
  [(p) => Boolean(serieDe(p.t)), (p) => R.seriesAnswer(p.S, serieDe(p.t))],
  [(p) => !p.nino && Boolean(rioEn(p.t, p.d, p.codigos)), (p) => riverAnswer(p.d, rioEn(p.t, p.d, p.codigos))],
  [preguntaLugar, lugarAnswer],
  [deFuturo, (p) => R.outlookAnswer(p.S, dice(p.t, LLUVIA))],
  [(p) => p.nino && dice(p.t, ['peor', 'mas fuerte/intens/grave/grand', 'mayor', 'record']), (p) => R.strongestAnswer(p.S)],
  [(p) => p.nino || dice(p.t, ['enfen.', 'comunicado', 'vigilancia', 'situacion actual', 'estado actual']), (p) => (p.nino ? R.stateAnswer(p.t, p.S) : R.officialAnswer(p.S, 'enfen'))],
  [(p) => dice(p.t, ['noaa.', 'advisory']), (p) => R.officialAnswer(p.S, 'noaa')],
  [(p) => dice(p.t, [...LLUVIA, ...AVISO, 'noticia', 'novedad', 'que+hay+de+nuevo']), (p) => warningsAnswer(p.t, p.d)],
  [() => true, (p) => siteAnswer(p.t)],
  [(p) => R.terminos(p.t).length > 0, (p) => R.definitionAnswer(p.t, p.S, false)],
  [(p) => dice(p.t, SALUDO) && p.t.length <= 4, saludoAnswer],
  [(p) => p.t.length <= 2, lugarAnswer],
];

/** Todo lo que las reglas necesitan saber de la frase. ``datos``: los avisos (``feed``), los nombres de los lugares
 * (``nombres``), la hora y el último lugar que la persona abrió en Mi zona. */
function lee(q, S, datos) {
  const t = sinCortesia(palabras(q));
  const d = { now: Date.now(), guardado: null, ...datos };
  const codigos = d.nombres ? lugaresEn(t, indiceDe(d.nombres)) : [];
  const dep = d.nombres ? '' : depIn(q);
  return { t, S, d, codigos, dep, resto: sinLugares(t, indiceDe(d.nombres)), nombraLugar: Boolean(codigos.length || dep), nino: esNino(t), anios: anios(t), ultimo: R.ultimoAnio(S) };
}

/** La respuesta a una pregunta. ``usaArchivos``: mejora cuando llegan los avisos y la lista de lugares. */
export function answer(q, S, datos = {}) {
  const p = lee(q, S, datos);
  const alto = urgencia(p.t, S, p.codigos.length === 1 ? enlace(p.d, p.codigos[0]) : '', p.resto);
  if (alto) return out(alto);
  for (const [applies, reply] of RULES) {
    const a = applies(p) ? reply(p) : null;
    if (a) return a;
  }
  const talvez = talvezUrgente(p.t);
  return { ...(talvez ? out(talvez) : noSe(p)), usaArchivos: true };
}
