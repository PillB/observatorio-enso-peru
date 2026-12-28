// Frases reales y la clase de respuesta que recibe cada una (asistente-frases.json), y lo que toda respuesta del Asistente
// tiene que cumplir. Se corre con `node --test` (la lanza tests/test_alert_map.py). Todo mira el texto y los enlaces que ve
// la persona, con la publicación real del 25-12-2026 (fixtures/asistente) y los nombres de lugar del sitio.
import assert from 'node:assert/strict';
import { it } from 'node:test';
import { AHORA, answer, comprueba, DATOS, FRASES, mide, NOMBRES, S, telefonos, texto } from './asistente-clases.mjs';
const { motivoDe } = await import('../../../public/assets/js/avisos-hoy.js');
const { GLOSSARY, PHONES } = await import('../../../public/assets/js/content.js');
const { PIDE } = await import('../../../public/assets/js/lib/respuestas-avisos.js');
const { assistantView } = await import('../../../public/assets/js/assistant.js');
const { LINEA_113 } = await import('../../../public/assets/js/lib/urgencias.js');

const dice = (q, datos = DATOS, s = S) => texto(answer(q, s, datos).html);
const enlaces = (q, datos = DATOS) => [...answer(q, S, datos).html.matchAll(/href="#\/zona\?area=(\d+)"/g)].map((m) => m[1]);
const GRUPOS = ['ajuste', 'aparte', 'reserva', 'reserva2', 'final'];
const SEGURIDAD = GRUPOS.flatMap((g) => Object.entries(FRASES.seguridad[g]).flatMap(([clase, qs]) => qs.map((q) => [q, clase])));
const TODAS = [...SEGURIDAD.map(([q]) => q), ...GRUPOS.flatMap((g) => Object.values(FRASES.resto[g]).flat())];

it('seguridad: ninguna frase falla', () => {
  assert.ok(SEGURIDAD.length >= 200, `solo hay ${SEGURIDAD.length}`);
  for (const [q, clase] of SEGURIDAD) comprueba(q, clase);
});

it('todo teléfono de una respuesta es uno de la lista del sitio o la Línea 113', () => {
  const deLaLista = new Set([...PHONES.map(([n]) => n), LINEA_113]), dichos = new Set(TODAS.flatMap((q) => telefonos(answer(q, S, DATOS).html)));
  assert.deepEqual([...dichos].sort(), [...deLaLista].sort());
});

// Las que nadie había mirado al escribir las reglas acertaron 135 de 145 la primera vez (93 %). El piso es 97 %: deja
// anotar en «pendientes» frases nuevas que todavía fallan sin detener la publicación. Una frase que acertaba y deja de
// acertar sí la detiene: con el piso solo, romper una regla entera de tres frases pasaba sin que nadie lo notara.
const PISO = 0.97;
it('el resto: 97 % de las frases, y solo fallan las que están anotadas como pendientes', () => {
  let bien = 0, total = 0;
  const fallos = [];
  for (const g of GRUPOS) { const m = mide(FRASES.resto[g]); bien += m.bien; total += m.total; fallos.push(...m.fallos); }
  assert.ok(total >= 300, `solo hay ${total}`);
  const nuevos = fallos.filter((f) => !FRASES.pendientes.some((q) => f.startsWith(`«${q}»`)));
  assert.deepEqual(nuevos, []);
  assert.ok(bien / total >= PISO, `${bien} de ${total}:\n${fallos.join('\n')}`);
});

// La gente escribe la misma frase de muchas maneras. Los cambios se aplican solos a las frases de seguridad: ninguno puede
// quitarle los teléfonos a quien los necesita.
const OTRAS_LETRAS = {
  mayúsculas: (q) => q.toUpperCase(),
  'signos y espacios': (q) => `  ¡¡${q.replace(/ /g, '   ')}!!! `,
  'b por v': (q) => q.replace(/v/g, 'b'),
  'v por b': (q) => q.replace(/b/g, 'v'),
  'y por ll': (q) => q.replace(/ll/g, 'y'),
  'k por qu': (q) => q.replace(/qu(?=[ei])/g, 'k'),
  's por z y c': (q) => q.replace(/z/g, 's').replace(/c(?=[ei])/g, 's'),
  'sin h': (q) => q.replace(/(^|[^c])h/g, '$1'),
  'con saludo': (q) => `hola buenas ${q}`,
  'con ruego': (q) => `${q} por favor`,
};
it('seguridad: escrita de otra manera, la frase recibe la misma clase de respuesta', () => {
  const fallos = [];
  let n = 0;
  for (const [nombre, cambia] of Object.entries(OTRAS_LETRAS)) for (const [q, clase] of SEGURIDAD) {
    n++;
    try { comprueba(cambia(q), clase); } catch (e) { fallos.push(`${nombre}: ${e.message}`); }
  }
  assert.ok(n > 2000);
  assert.deepEqual(fallos, []);
});

/** Una palabra con un error de dedo en cada letra de adentro: falta, está dos lugares cambiada o es otra. */
const errores = (w) => Array.from({ length: w.length - 2 }, (_, k) => k + 1).flatMap((i) => [w.slice(0, i) + w.slice(i + 1), w.slice(0, i) + w[i + 1] + w[i] + w.slice(i + 2), `${w.slice(0, i)}f${w.slice(i + 1)}`]);
it('una palabra de auxilio con una letra mal sigue siendo un pedido de auxilio', () => {
  const PALABRAS = { auxilio: 'emergencia', socorro: 'emergencia', emergencia: 'emergencia', urgente: 'emergencia', bomberos: 'emergencia', ambulancia: 'emergencia', inundando: 'emergencia', suicidarme: 'animo', temblor: 'sismo', terremoto: 'sismo', tsunami: 'sismo', dengue: 'salud', diarrea: 'salud' };
  const fallos = [];
  let n = 0;
  for (const [w, clase] of Object.entries(PALABRAS)) for (const e of errores(w)) {
    n++;
    try { comprueba(e, clase); } catch { fallos.push(e); }
  }
  assert.ok(n > 200);
  // Las dos que hoy no se entienden: reciben los teléfonos de «No sé responder a eso».
  assert.deepEqual(fallos, ['degnue', 'denfue']);
});

// ---------------------------------------------------------------------------
// Lo que falta o es viejo
// ---------------------------------------------------------------------------
const VACIA = { pub: 'p', dash: { generatedAt: '2026-12-25T03:29:16Z', official: {}, series: {}, events: [], grd: { signals: [] } } };
const SIN = { 'leyendo todo': {}, 'sin avisos': { feed: null, nombres: NOMBRES }, 'sin lugares': { feed: DATOS.feed, nombres: null }, 'sin nada': { feed: null, nombres: null } };

it('la seguridad no depende de ningún archivo ni de la publicación', () => {
  for (const [nombre, datos] of Object.entries(SIN)) for (const [q, clase] of SEGURIDAD) {
    if (clase === 'sismo' && nombre) continue; // su hora de lectura se mira aparte
    try { comprueba(q, clase, { ...datos, now: AHORA }); } catch (e) { throw new Error(`${nombre}: ${e.message}`); }
  }
  for (const [q] of SEGURIDAD) assert.ok(telefonos(answer(q, VACIA, {}).html).length >= 2, q);
});

it('ninguna frase rompe la página con archivos o datos que faltan, y siempre se responde algo', () => {
  for (const datos of Object.values(SIN)) for (const s of [S, VACIA]) for (const q of TODAS) assert.ok(texto(answer(q, s, { ...datos, now: AHORA }).html).length > 20, q);
});

it('sin los avisos no se dice que no hay: se dice que no se sabe, y dónde verlos', () => {
  for (const q of ['va a llover en piura', 'san juan de lurigancho', 'va a llover mañana', 'como esta el rio chira', 'puedo viajar a piura']) {
    const h = dice(q, { feed: null, nombres: NOMBRES, now: AHORA });
    assert.match(h, /[Nn]o sabemos si|no se pudieron leer|no sabe si/i, q);
    assert.match(answer(q, S, { feed: null, nombres: NOMBRES, now: AHORA }).html, /senamhi\.gob\.pe/, q);
    assert.doesNotMatch(h, /Ninguna fuente oficial tiene/, q);
  }
});

it('una lectura de hace días lo dice: la pestaña quedó abierta', () => {
  const tarde = { ...DATOS, now: AHORA + 5 * 864e5 };
  for (const q of ['va a llover en piura', 'como esta el rio piura']) assert.match(dice(q, tarde), /Puede faltar alguno: la última lectura es del/, q);
  assert.match(dice('que tan caliente esta el mar', { ...DATOS, now: AHORA + 30 * 864e5 }), /^No sabemos cómo está el mar hoy/);
});

it('ninguna respuesta tranquiliza: «no hay avisos» o «no hay peligro» no se dice nunca', () => {
  for (const q of TODAS) {
    const h = dice(q).replace(/Eso no quiere decir que no haya peligro/g, '');
    assert.doesNotMatch(h, /\b(no hay|sin) (ningún |ninguna )?(avisos?|alertas?|peligros?|riesgos?)\b/i, `${q}: ${h}`);
  }
});

it('lo que no entiende da los teléfonos y con quién hablar', () => {
  for (const q of ['asdfgh', '¿cuánto cuesta el pasaje?', 'jajaja', 'quien gano el partido']) {
    const t = telefonos(answer(q, S, DATOS).html);
    for (const n of ['115', '116', '113']) assert.ok(t.includes(n), `${q}: falta el ${n}`);
  }
  // Un mensaje que no se entiende y habla de su gente: los cuatro teléfonos primero, y que no se entendió.
  const h = dice('mi abuelito esta tirado y no se levanta');
  assert.match(h, /^Si está en peligro, llame ahora: 115/);
  assert.match(h, /No entendí bien su mensaje/);
});

it('los teléfonos son los que ya usa el sitio, y la línea 113 con su opción', () => {
  const vistos = new Set(TODAS.flatMap((q) => telefonos(answer(q, S, DATOS).html)));
  assert.deepEqual([...vistos].sort(), ['105', '106', '113', '115', '116']);
  for (const q of ['me quiero morir', 'tengo miedo', 'asdfgh']) assert.match(dice(q), /opción 5/, q);
});

// ---------------------------------------------------------------------------
// Lugares
// ---------------------------------------------------------------------------
it('los 2 000 nombres de lugar del sitio llevan a ese lugar o lo ofrecen, nunca a otro que lo contiene en su nombre', () => {
  const fallos = [];
  let n = 0;
  for (const nivel of ['departamento', 'provincia', 'distrito']) for (const [code, nombre] of Object.entries(NOMBRES[nivel])) {
    n++;
    const cs = enlaces(`va a llover en ${nombre}`, { feed: null, nombres: NOMBRES, now: AHORA });
    // Un distrito con el nombre de su departamento o de su provincia («Piura») se contesta con el más grande.
    if (!cs.some((c) => c === code || code.startsWith(c))) fallos.push(`${nombre} (${code}) → ${cs}`);
  }
  assert.ok(n > 2000, `solo hay ${n}`);
  assert.deepEqual(fallos, []);
});

it('sin la lista de distritos no se afirma un departamento que solo está dentro de otro nombre', () => {
  const sin = { feed: DATOS.feed, nombres: null, now: AHORA };
  assert.deepEqual(enlaces('va a llover en san martin de porres', sin), []);
  assert.match(dice('va a llover en san martin de porres', sin), /No se pudo leer la lista de distritos/);
  assert.match(dice('va a llover en piura', sin), /Si pregunta por el departamento, véalo en Mi zona: Piura/);
});

it('un pueblo se dice con el distrito donde está', () => {
  assert.match(dice('huayco en chosica'), /Lurigancho \(distrito de Lima, Lima\), donde está Chosica/);
  assert.doesNotMatch(dice('va a llover en lurigancho'), /donde está/);
});

// Los avisos de un lugar, por peligro. Contado a mano en el aviso N° 533 y los demás de la noche del 24-12-2026.
it('el peligro por el que se pregunta va primero, y si ninguno es de eso se dice sin tranquilizar', () => {
  const primero = (q) => /tocan? este lugar\. .*?(Lluvias|Huaicos|Ríos e inundaciones|Calor|Oleaje|Incendios forestales):/.exec(dice(q))?.[1];
  assert.equal(primero('va a llover en piura'), 'Lluvias');
  assert.equal(primero('se va a desbordar el agua en piura'), 'Ríos e inundaciones');
  assert.match(dice('hay oleaje en cusco'), /Ninguno de los avisos de aquí que leyó este sitio es por oleaje\. Eso no quiere decir que no haya peligro/);
  assert.doesNotMatch(dice('va a llover en piura'), /Ninguno de los avisos/);
});

it('cada peligro por el que se puede preguntar es uno de los que nombra la portada', () => {
  const EJEMPLO = { Huaicos: 'huaico', 'Ríos e inundaciones': 'inundacion', Lluvias: 'lluvias', Oleaje: 'oleaje', Viento: 'viento', 'Incendios forestales': 'incendio', Calor: 'calor', Frío: 'frio', 'Falta de agua': 'sequia' };
  assert.deepEqual(PIDE.map(([m]) => m).sort(), Object.keys(EJEMPLO).sort());
  for (const [nombre, h] of Object.entries(EJEMPLO)) assert.equal(motivoDe({ title: '', hazards: [h] }), nombre);
  const validos = new Set(Object.keys(EJEMPLO));
  for (const [, , vale] of PIDE) for (const m of vale) assert.ok(validos.has(m), m);
});

it('un río se contesta con los avisos que lo nombran, una vez cada uno', () => {
  const aviso = (n, inst, river, rank) => ({ id: `x${n}${inst}`, source: 'news-senamhi-hidrologicos', institution: inst, kind: 'en-curso', hazards: ['emergencia'], where: ['Paita (Piura)'], url: `https://x.pe/${n}${inst}`,
    title: inst === 'SENAMHI' ? `SENAMHI · aviso hidrológico N° ${n} (nivel x): caudal del río ${river}, estación A` : `Aviso hidrológico N° ${n} del SENAMHI: caudal del río ${river.toLowerCase()} - estación a`,
    date: '2026-12-25T02:00:00Z', severity: { rank, label: ['', 'Umbral amarillo', 'Umbral naranja', 'Umbral rojo'][rank] } });
  const feed = { ...DATOS.feed, groups: [{ id: 'alertas', sources: [], items: [aviso(1, 'SENAMHI', 'Chira', 1), aviso(1, 'INDECI', 'Chira', 1), aviso(2, 'SENAMHI', 'Chira', 3), aviso(3, 'SENAMHI', 'Piura', 2)] }] };
  const h = dice('como esta el rio chira', { ...DATOS, feed });
  assert.match(h, /Umbral rojo .*N° 2 .*Umbral amarillo .*N° 1 /);
  assert.equal(h.match(/N° \d+/g).length, 2, h);
  assert.match(dice('el rio majes', { ...DATOS, feed }), /Ninguno de los avisos vigentes que leyó este sitio nombra el río Majes\. Eso no quiere decir que no haya peligro/);
  assert.doesNotMatch(dice('hay un rio en mi pueblo', { ...DATOS, feed }), /(nombra|nombran) (ese|el) río/);
  // El INDECI escribe el plazo en el título: se dice aparte, y no «no dice hasta cuándo vale» al lado de sus fechas.
  const plazo = aviso(1, 'INDECI', 'Chira', 1);
  plazo.title += ' (vigencia: del 24-12-2026 (11:00 h) al 25-12-2026 (13:00 h))';
  const con = dice('como esta el rio chira', { ...DATOS, feed: { ...feed, groups: [{ ...feed.groups[0], items: [aviso(1, 'SENAMHI', 'Chira', 1), plazo] }] } });
  assert.match(con, /N° 1 .* Vale hasta el viernes 25, 13:00\./);
  assert.doesNotMatch(con, /vigencia:|No dice hasta cuándo/);
  const pasado = dice('el rio chira', { ...DATOS, now: AHORA + 15 * 36e5, feed: { ...feed, groups: [{ ...feed.groups[0], items: [plazo] }] } });
  assert.match(pasado, /estación a\. Emitido .* Valía hasta el viernes 25, 13:00/);
});

// ---------------------------------------------------------------------------
// El Niño
// ---------------------------------------------------------------------------
const ANIO = Number(S.dash.generatedAt.slice(0, 4));
it('un año que viene se contesta con la perspectiva del ENFEN, nunca con «no hay un evento»', () => {
  for (const y of [ANIO + 1, ANIO + 2]) for (const q of [`habrá El Niño en ${y}`, `niño ${y}`, `que pasara en ${y}`]) {
    assert.match(dice(q), /El ENFEN espera que El Niño Costero siga con magnitud extraordinaria hasta marzo 2027/, q);
    assert.doesNotMatch(dice(q), /no hay un evento/i, q);
  }
  assert.match(dice(`el niño termina en ${ANIO}?`), /El ENFEN espera/);
});

it('un comunicado vencido no se repite como si fuera de hoy', () => {
  const enfen = { ...S.dash.official.enfen, stale: true };
  const viejo = { ...S, dash: { ...S.dash, official: { ...S.dash.official, enfen } } };
  assert.match(dice('cuando termina el niño', DATOS, viejo), /Es del último comunicado que se pudo leer, y ya venció/);
  assert.doesNotMatch(dice('cuando termina el niño', DATOS, viejo), /El ENFEN espera que/);
  assert.match(dice('ya se fue el niño', DATOS, viejo), /^No sabemos cómo está hoy/);
  assert.match(dice('probabilidad de que siga el niño', DATOS, viejo), /^No sabemos/);
  // El informe con las probabilidades tiene su propio plazo: puede vencer antes que el comunicado.
  const items = { ...S.dash.freshness?.items, 'enfen-probabilities': { state: 'vencido' } };
  assert.match(dice('probabilidad de que siga el niño', DATOS, { ...S, dash: { ...S.dash, freshness: { items } } }), /^No sabemos: las últimas probabilidades del ENFEN que se leyeron ya vencieron/);
});

it('el evento en curso nunca termina en su último mes con ICEN', () => {
  const e = S.dash.events.find((x) => x.ongoing), y = e.start.slice(0, 4);
  for (const q of [`hay niño en ${y}`, `que paso en ${y}`, `¿El Niño ${y} es peor que el de 1998?`, 'cuantos meses va el niño', 'el peor niño']) {
    assert.match(dice(q), /marzo 2026 – en curso/, q);
    assert.doesNotMatch(dice(q), /marzo 2026 – octubre 2026/, q);
    assert.equal(dice(q).match(/marzo 2026 – /g).length, 1, `${q}: sale una sola vez`);
  }
});

it('un mes que el ENFEN no calculó no recibe la probabilidad de otro', () => {
  assert.match(dice('que probabilidad hay de niño en noviembre'), /^No sabemos: para noviembre el ENFEN todavía no publica una probabilidad/);
  assert.doesNotMatch(dice('que probabilidad hay de niño en marzo'), /No sabemos|febrero/);
});

it('una diferencia con lo normal se dice en palabras antes que su cifra', () => {
  const pregunta = { icen: 'icen', roni: 'roni', oni: 'oni', nino12_oisst: 'valor de niño 1+2', nino3_oisst: 'valor de niño 3', nino34_oisst: 'valor de niño 3.4', nino4_oisst: 'valor de niño 4', heat_180w100w: 'contenido de calor', cpac850_anom: 'vientos alisios' };
  for (const [k, q] of Object.entries(pregunta)) {
    const h = dice(q), v = S.dash.series[k].latest.value;
    assert.match(h, k === 'cpac850_anom' ? /más (fuertes|débiles) que lo normal/ : v > 0 ? /más caliente que lo normal/ : /más frío que lo normal/, q);
    assert.ok(h.search(/que lo normal/) < h.search(/diferencia con lo normal/), q);
  }
});

it('«¿qué es X?» explica cada término del glosario, escrito entero o con «q»', () => {
  for (const [termino, def] of GLOSSARY) for (const q of [`¿Qué es ${termino}?`, `q es ${termino}`, `que significa ${termino}`]) {
    if (termino === 'Regiones Niño') continue; // se pregunta por una de ellas: está en las frases
    assert.ok(dice(q).startsWith(`${termino}: ${def}`), `${q} → ${dice(q).slice(0, 120)}`);
  }
});

/** Lo que espera ver quien toca cada ejemplo de la página. Un ejemplo nuevo se anota aquí. */
const EJEMPLOS = { '¿Va a llover en Piura?': 'lugar:20', '¿Qué departamentos están en rojo?': 'avisos', '¿Cuándo termina El Niño?': 'perspectiva', '¿Estamos en El Niño?': 'estado', '¿Qué tan caliente está el mar?': 'mar',
  '¿Cómo se compara con 1997?': 'evento:1998,2026', '¿Cuál es el último valor de Niño 1+2?': 'serie:nino12_oisst', '¿Qué es el RONI?': 'define:RONI', '¿Qué dice la señal del equipo GRD?': 'grd', '¿Cuándo se actualizaron los datos?': 'sitio' };
it('cada pregunta de ejemplo recibe la respuesta que promete', () => {
  const qs = [...String(assistantView.render()).matchAll(/data-q="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual([...qs].sort(), Object.keys(EJEMPLOS).sort());
  for (const q of qs) comprueba(q, EJEMPLOS[q]);
});

it('lo que escribe la persona nunca entra como código', () => {
  for (const q of ['<img src=x onerror=alert(1)>', '"><script>alert(1)</script> piura', '<b>rio chira</b>']) assert.doesNotMatch(answer(q, S, DATOS).html, /<(img|script|b)[ >]/);
});

it('si se nombran dos términos, explica los dos', () => {
  for (const q of ['que es el icen y que es el roni', 'diferencia entre el icen y el roni']) {
    const r = dice(q);
    for (const termino of ['ICEN:', 'RONI:']) assert.ok(r.includes(termino), `${q}: ${r.slice(0, 200)}`);
  }
});
