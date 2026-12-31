// Revisa el documento de «Cómo se conecta» (tablero-cadenas/1) antes de dibujar nada. La página, las pruebas y quien lo publica llaman a esta
// misma revisión: dos copias de una regla se separan. La forma, campo por campo, está en docs/tablero/cadenas/contrato.md.
//
// Lo que cuida, por orden de daño: que una coincidencia no se lea como causa; que un pronóstico sin probar no se lea como probado;
// que lo que no se explica se vea; y que un hueco no sea un cero.

export const ESQUEMA = 'tablero-cadenas/1';
export const EVIDENCIAS = ['efecto', 'asociacion', 'estudio', 'sin-dato'];
export const GRUPOS = ['clima', 'vias', 'combustible', 'campo', 'abasto', 'precio'];
/** Los cortes de la validación, fijados antes de probar ningún modelo (docs/tablero/cadenas/contrato.md). De todo el examen junto, la banda del
 *  80 % contiene de 75 a 85 de cada 100 valores reales; de un alimento solo, de 70 a 90; en las semanas de crisis, 65 o más. */
export const JUNTO = [75, 85], SOLO = [70, 90], CRISIS = 65, MEJORA = 5, ORIGENES = 100, NIVELES = 5;
/** Un efecto se cuenta en episodios separados y no en semanas: doce semanas de un mismo bloqueo son un caso. */
export const EPISODIOS = { efecto: 8, asociacion: 4 };
const FECHA = /^\d{4}-\d{2}-\d{2}$/;
/** Lo que una frase no puede decir si solo sabemos que dos cosas van juntas. */
const CAUSA = /(?<!\p{L})(sub(e|en|ió|ieron)|baj(a|an|ó|aron)|empuj\p{L}+|caus\p{L}+|provoc\p{L}+|hacen? (subir|bajar)|por culpa|gener(a|an|ó)|encarec\p{L}+|abarat\p{L}+)(?!\p{L})/iu;

class Falla extends Error {}
const exige = (bien, regla, que) => { if (!bien) throw new Falla(`${regla}: ${que}`); };
const num = Number.isFinite;
/** El 31 de febrero no pasa: Date lo corre a marzo y el texto deja de coincidir. */
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f)) && new Date(f).toISOString().startsWith(f);
const ordenados = (l) => l.every((v, i) => num(v) && (i === 0 || l[i - 1] <= v));
const unicos = (l) => new Set(l).size === l.length;
const enlaceWeb = (u) => typeof u === 'string' && u.startsWith('https://');

function portada(doc) {
  exige(doc?.schema === ESQUEMA, 'K1', `se esperaba ${ESQUEMA} y llegó «${doc?.schema}»`);
  exige(typeof doc.demo === 'boolean', 'K1', 'no dice si sus cifras son de ejemplo (demo)');
  exige(esFecha(doc.datosHasta) && !Number.isNaN(Date.parse(doc.generado)), 'K1', 'no dice cuándo se hizo o hasta qué día llegan sus datos');
  exige(doc.examen === null || num(doc.examen?.mejora), 'K1', 'no trae el examen de los modelos, ni dice con null que no hubo');
  for (const l of ['nodos', 'enlaces', 'juntos', 'aportes', 'pronosticos', 'respuestas']) exige(Array.isArray(doc[l]), 'K1', `falta la lista «${l}»`);
}

/** Una lectura sin valor se dice con null y su motivo; nunca con 0. */
function lectura(n) {
  exige(n.hoy && (n.hoy.valor === null ? Boolean(n.hoy.motivo) : num(n.hoy.valor) && esFecha(n.hoy.fecha)), 'K2', `«${n.id}» no trae su valor con fecha, ni dice por qué falta`);
  exige(!n.normal || (num(n.normal.valor) && n.normal.como), 'K2', `lo usual de «${n.id}» no dice cómo se calculó`);
}

function serie(n, hasta) {
  exige(Array.isArray(n.serie) && n.serie.every(([f, v]) => esFecha(f) && (v === null || num(v))), 'K2', `la serie de «${n.id}» trae una fecha o un valor que no se lee`);
  exige(n.serie.every(([f], i) => i === 0 || n.serie[i - 1][0] < f), 'K2', `la serie de «${n.id}» repite o desordena fechas`);
  exige(n.serie.every(([f]) => f <= hasta), 'K2', `la serie de «${n.id}» trae días posteriores a ${hasta}`);
}

/** Sin ningún dato no hay fuente que nombrar; con uno solo, sí. */
const sinNada = (n) => n.fuente === null && n.hoy?.valor === null && n.serie?.length === 0;
const conFuente = (n) => Boolean(n.fuente?.institucion) && enlaceWeb(n.fuente.url) && num(n.maxDias);
function nodo(n, hasta) {
  exige(n.id && n.nombre && n.unidad && n.lugar && GRUPOS.includes(n.grupo), 'K2', `«${n.id}» vino sin nombre, unidad, lugar o grupo`);
  exige(sinNada(n) || conFuente(n), 'K2', `«${n.id}» no dice su fuente, su enlace o cuándo vence`);
  lectura(n);
  serie(n, hasta);
}

const cifra = (e, donde) => exige(ordenados([e?.li95, e?.li80, e?.valor, e?.ls80, e?.ls95]) && e.por && e.unidad, 'K4', `la cifra de ${donde} no trae sus rangos en orden, o no dice por cuánto de qué`);

const visto = (e, donde) => exige(e.episodios >= EPISODIOS[e.evidencia], 'K3', `${donde} se vio en ${e.episodios} episodios y pide ${EPISODIOS[e.evidencia]}`);
/** Qué necesita cada clase de vínculo para poder decirse. */
const PIDE = {
  efecto(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    exige(e.pruebas?.length && e.pruebas.every((p) => p.que && p.pasa === true), 'K3', `${donde} se llama efecto y le falta pasar alguna prueba`);
    exige(e.firma, 'K3', `${donde} se llama efecto sin la firma de quien lo revisó aparte`);
    const claro = e.efecto.li95 > 0 || e.efecto.ls95 < 0;
    exige(!claro || Math.sign(e.efecto.valor) === e.signo, 'K4', `${donde} dice un signo y su cifra dice otro`);
  },
  asociacion(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    exige(!CAUSA.test(e.frase), 'K5', `${donde} solo va junto y su frase lo cuenta como causa: «${e.frase}»`);
  },
  estudio(e, donde) {
    exige(e.estudio?.cita && enlaceWeb(e.estudio.url), 'K3', `${donde} viene de un estudio y no dice cuál`);
    exige(/según/iu.test(e.frase), 'K5', `${donde} viene de un estudio y su frase no lo dice`);
  },
  'sin-dato'(e, donde) {
    exige(!e.efecto, 'K3', `${donde} no tiene dato y trae una cifra`);
  },
};

function enlace(e, nodos) {
  const donde = `el vínculo «${e.id}»`;
  exige(nodos.has(e.de) && nodos.has(e.a) && e.de !== e.a, 'K3', `${donde} une algo que no está`);
  exige(Object.hasOwn(PIDE, e.evidencia) && [1, -1].includes(e.signo) && e.frase, 'K3', `${donde} no dice qué se sabe de él, su signo o su frase`);
  PIDE[e.evidencia](e, donde);
  exige(e.evidencia === 'sin-dato' || (num(e.rezago?.dias) && e.rezago.dias >= 0), 'K3', `${donde} no dice cuánto tarda`);
}

/** El extra de dos causas que se potencian es una parte más (``de`` y ``con``), y solo si se probó que juntas pesan más. El orden no importa. */
const clave = (a, b) => (b === undefined ? a : [a, b].sort().join('+'));
/** Lo que empujó más lo que no se explica da el cambio que hubo. Solo entra lo que se probó como efecto. */
function aporte(a, probados, nodos) {
  const donde = `los aportes a «${a.nodo}»`;
  exige(nodos.has(a.nodo) && num(a.total) && num(a.sinExplicar) && esFecha(a.desde) && esFecha(a.hasta), 'K6', `${donde} vinieron incompletos`);
  for (const p of a.partes) {
    exige(ordenados([p.li80, p.valor, p.ls80]), 'K6', `${donde}: el rango de «${p.de}» no está en orden`);
    exige(probados.has(`${clave(p.de, p.con)}>${a.nodo}`), 'K6', `${donde} cuentan «${clave(p.de, p.con)}», y eso no está probado como efecto`);
  }
  const suma = a.partes.reduce((s, p) => s + p.valor, a.sinExplicar);
  exige(Math.abs(suma - a.total) <= 0.05 + 0.05 * a.partes.length, 'K6', `${donde} suman ${suma.toFixed(2)} y el cambio fue ${a.total}`);
}

const BANDAS = ['p05', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95'];
function semanas(p, donde) {
  exige(p.semanas?.length && p.semanas.every((s) => esFecha(s.fecha) && s.fecha > p.corte && ordenados(BANDAS.map((k) => s[k])) && num(s.base)), 'K7', `${donde} trae una semana ya pasada, sin referencia o con sus rangos en desorden`);
  exige(p.semanas.every((s, i) => i === 0 || p.semanas[i - 1].fecha < s.fecha), 'K7', `${donde} repite o desordena semanas`);
  exige(p.semanas.every((s) => Object.values(s.pasa ?? {}).every((v) => num(v) && v >= 0 && v <= 1)), 'K7', `${donde} trae una probabilidad que no está entre 0 y 1`);
}
const dentro = (v, [de, a]) => v >= de && v <= a;
/** El examen de todos los alimentos juntos, que corre una sola vez quien valida: sin él, ningún modelo se publica. */
const aprobo = (x) => Boolean(x) && x.origenes >= ORIGENES && x.mejora >= MEJORA && x.li95 > 0 && dentro(x.cobertura80, JUNTO);
/** Con qué gana cada pronóstico su lugar. El simple (repetir el último precio) no presume de mejora: solo de que su margen es cierto. */
const margen = (a) => a.origenes >= ORIGENES && dentro(a.cobertura80, SOLO) && a.crisis?.cobertura80 >= CRISIS && a.crisis.episodios > 0;
const GANA = { simple: (a) => margen(a), modelo: (a, examen) => margen(a) && a.mejora > 0 && aprobo(examen) };
function pronostico(p, nodos, examen) {
  const donde = `el pronóstico de «${p.nodo}»`;
  exige(nodos.has(p.nodo) && esFecha(p.corte) && p.modelo && Object.hasOwn(GANA, p.clase), 'K7', `${donde} no dice de qué, desde cuándo o con qué modelo`);
  exige(p.acierto && ['origenes', 'mejora', 'li95', 'ls95', 'cobertura80'].every((k) => num(p.acierto[k])), 'K7', `${donde} no dice cuánto acertó`);
  semanas(p, donde);
  exige(p.publicable === false ? Boolean(p.motivo) : p.publicable === true, 'K7', `${donde} no dice si se puede publicar, o por qué no`);
  exige(!p.publicable || (GANA[p.clase](p.acierto, examen) && p.firma), 'K7', `${donde} se da por publicable sin haber ganado su prueba o sin firma`);
}

const curva = (c, n) => ['li95', 'valor', 'ls95'].every((k) => Array.isArray(c[k]) && c[k].length === n) && c.valor.every((v, i) => ordenados([c.li95[i], v, c.ls95[i]]));
/** Un «qué pasaría» solo sale de un vínculo probado o publicado, y dentro de lo que ya se vio. */
function respuesta(r, conCurva) {
  const donde = `la respuesta de «${r.a}» a «${r.de}»`;
  exige(conCurva.has(`${r.de}>${r.a}`), 'K8', `${donde} sale de un vínculo que no está probado ni publicado`);
  exige(ordenados(r.visto ?? [NaN]) && r.visto.length === 2, 'K8', `${donde} no dice entre qué valores se vio`);
  exige(r.niveles?.length >= NIVELES && r.niveles.every((n) => n.nivel >= r.visto[0] && n.nivel <= r.visto[1]), 'K8', `${donde} trae menos de ${NIVELES} niveles o uno fuera de lo visto`);
  exige(r.semanas?.[0] === 0 && ordenados(r.semanas) && unicos(r.semanas), 'K8', `${donde} no empieza en la semana 0`);
  exige(r.niveles.every((n) => curva(n, r.semanas.length)), 'K8', `${donde} trae una curva incompleta o con sus rangos en desorden`);
}

/** «Se potencian» solo si el extra se distingue de cero. */
function junto(j, nodos) {
  exige([j.a, j.b, j.sobre].every((x) => nodos.has(x)) && ordenados([j.extra?.li95, j.extra?.valor, j.extra?.ls95]), 'K9', `«${j.a}» con «${j.b}» vino incompleto`);
  exige(!j.claro || j.episodios >= EPISODIOS.efecto, 'K9', `«${j.a}» con «${j.b}» se da por claro con ${j.episodios} episodios`);
  exige(j.claro === (j.extra.li95 > 0 || j.extra.ls95 < 0), 'K9', `«${j.a}» con «${j.b}» dice claro=${j.claro} y su rango dice lo contrario`);
}

/** Devuelve el mismo documento si se puede usar; si no, falla con la regla y el lugar. */
export function revisa(doc) {
  portada(doc);
  const nodos = new Set(doc.nodos.map((n) => n.id));
  exige(nodos.size > 0 && nodos.size === doc.nodos.length && unicos(doc.enlaces.map((e) => e.id)), 'K2', 'no trae nodos, o repite un nodo o un vínculo');
  doc.nodos.forEach((n) => nodo(n, doc.datosHasta));
  doc.enlaces.forEach((e) => enlace(e, nodos));
  const de = (...clases) => doc.enlaces.filter((e) => clases.includes(e.evidencia));
  const pares = (l) => new Set(l.map((e) => `${e.de}>${e.a}`)), conCurva = pares(de('efecto', 'estudio')), probados = pares(de('efecto'));
  doc.juntos.filter((j) => j.claro).forEach((j) => probados.add(`${clave(j.a, j.b)}>${j.sobre}`));
  doc.aportes.forEach((a) => aporte(a, probados, nodos));
  doc.pronosticos.forEach((p) => pronostico(p, nodos, doc.examen));
  doc.respuestas.forEach((r) => respuesta(r, conCurva));
  doc.juntos.forEach((j) => junto(j, nodos));
  return doc;
}
