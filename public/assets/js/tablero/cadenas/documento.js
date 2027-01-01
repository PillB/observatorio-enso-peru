// Revisa el documento de «Cómo se conecta» (tablero-cadenas/1) antes de dibujar nada. La página, las pruebas y quien lo publica llaman a esta
// misma revisión: dos copias de una regla se separan. La forma, campo por campo, está en docs/tablero/cadenas/contrato.md.
//
// Lo que cuida, por orden de daño: que una coincidencia no se lea como causa; que un pronóstico sin probar no se lea como probado;
// que lo que no se explica se vea; y que un hueco no sea un cero.

export const ESQUEMA = 'tablero-cadenas/1';
export const EVIDENCIAS = ['efecto', 'asociacion', 'no-se-ve', 'estudio', 'cuenta', 'sin-dato'];
export const GRUPOS = ['clima', 'vias', 'combustible', 'campo', 'abasto', 'precio', 'consumo'];
/** Los cortes de la validación, fijados antes de probar ningún modelo (docs/tablero/cadenas/contrato.md). De todo el examen junto, la banda del
 *  80 % contiene de 75 a 85 de cada 100 valores reales; de un alimento solo, de 70 a 90; en las semanas de crisis, 65 o más. */
export const JUNTO = [75, 85], SOLO = [70, 90], CRISIS = 65, MEJORA = 5, ORIGENES = 104, NIVELES = 5;
/** En la emergencia de ahora un modelo no se aprueba, pero se frena si falla 25 % más que la referencia. Y la temperatura de hace más de dos semanas no es la de ahora. */
export const FRENO = -25, VIEJO = 14;
/** Del 29 de noviembre al 23 de enero la simple de toneladas contiene 64 de cada 100 valores todos los años: de una época que se conoce de antemano no hay
 *  disculpa. Y los rangos que se pueden dibujar: el que no pasó su prueba no se dibuja. */
export const FIN_DE_ANIO = 70, RANGOS = [50, 80, 90];
/** Hasta qué parte de una semana puede venir sin departamento, en %. Y el Perú continental, para que un punto mal escrito no caiga en otro país. */
const SIN_LUGAR = 10, PERU = { lat: [-18.4, 0], lon: [-81.4, -68.6] };
/** Un efecto se cuenta en episodios separados y no en semanas: doce semanas de un mismo bloqueo son un caso. */
export const EPISODIOS = { efecto: 8, asociacion: 4, 'no-se-ve': 4 };
/** Los pronósticos simples a los que un modelo tiene que ganarles, uno por uno. Si mira otros indicadores, también a sí mismo sin ellos: es lo que dice si
 *  las conexiones ayudan. */
export const RIVALES = ['ultimo', 'ultimo-dia', 'estacional', 'ets', 'arima', 'promedio-4'], SIN_OTROS = 'sin-otros';
/** Las pruebas de un efecto, con su número en la validación: episodios, antes de la causa, lo que no debe moverse, al azar, sin cada caso, dos caminos,
 *  causa escondida, 2026 y muchos vínculos. Cada una responde sí (true), no (false) o no dice nada (null); aquí va con qué respuestas sigue siendo un
 *  efecto. Lo que no sea un sí se muestra: la causa escondida solo informa, y 2026 lo desmiente si falla. */
const SI = [true];
export const PRUEBAS = { E1: SI, E2: SI, E3: SI, E4: SI, E5: SI, E6: SI, E7: [true, false, null], E8: [true, null], E9: SI };
const FECHA = /^\d{4}-\d{2}-\d{2}$/;
/** Lo que una frase no puede decir si solo sabemos que dos cosas van juntas, y lo que tiene que decir. */
const VERBO = '(a|an|ó|aron|ar\\p{L}*)', CAUSA = new RegExp(`(?:^|\\P{L})(${[
  `(baj|aument|elev|dispar|explic|gener)${VERBO}`, 'sub(e|en|ió|ieron|ir\\p{L}*)', 'redu(c|j)(e|en|o|ir\\p{L}*|eron)', 'influ[iy]\\p{L}+', 'respond\\p{L}+',
  '(empuj|caus|provoc|encarec|abarat|afect|impact)\\p{L}+', 'hacen? (que|subir|bajar)', 'por (culpa|eso|ello)', '(debid[oa]s?|gracias|llevan?) al?'].join('|')})(?!\\p{L})`, 'iu');
const JUNTAS = /(?:^|\P{L})(suelen?|van? juntos?|coinciden?|a la vez|al mismo tiempo)(?!\p{L})/iu;

class Falla extends Error {}
const exige = (bien, regla, que) => { if (!bien) throw new Falla(`${regla}: ${que}`); };
const num = Number.isFinite;
/** El 31 de febrero no pasa: Date lo corre a marzo y el texto deja de coincidir. */
const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f)) && new Date(f).toISOString().startsWith(f);
/** El día en Lima, cinco horas detrás. */
const enLima = (hora) => new Date(Date.parse(hora) - 5 * 36e5).toISOString().slice(0, 10);
const ordenados = (l) => l.every((v, i) => num(v) && (i === 0 || l[i - 1] <= v));
const unicos = (l) => new Set(l).size === l.length;
const dias = (desde, hasta) => (Date.parse(hasta) - Date.parse(desde)) / 864e5;
const sinCero = (r) => r.li95 > 0 || r.ls95 < 0;
const enlaceWeb = (u) => typeof u === 'string' && u.startsWith('https://');

/** Un examen por pregunta: aprobar en precios no dice nada de las toneladas. */
const EXAMINA = ['precio', 'abasto', 'consumo'];
const esExamen = (x) => Boolean(x?.modelo) && Array.isArray(x.usa) && ordenados([x.li95, x.mejora, x.ls95]);
const firmado = (x) => typeof x.firma === 'string' && x.firma.trim().length > 0;
function portada(doc) {
  exige(doc?.schema === ESQUEMA, 'K1', `se esperaba ${ESQUEMA} y llegó «${doc?.schema}»`);
  exige(typeof doc.demo === 'boolean', 'K1', 'no dice si sus cifras son de ejemplo (demo)');
  exige(esFecha(doc.datosHasta) && !Number.isNaN(Date.parse(doc.generado)), 'K1', 'no dice cuándo se hizo o hasta qué día llegan sus datos');
  exige(doc.examen === null || EXAMINA.every((g) => doc.examen?.[g] === null || esExamen(doc.examen?.[g])), 'K1', 'no trae el examen de los precios al por mayor, de las toneladas y de los precios al consumidor, ni dice con null que no hubo');
  for (const l of ['nodos', 'origenes', 'caminos', 'enlaces', 'juntos', 'aportes', 'pronosticos', 'respuestas']) exige(Array.isArray(doc[l]), 'K1', `falta la lista «${l}»`);
}

/** ``reciente`` es el último día suelto, que puede ir después de la última semana entera. Es de una variedad con nombre, y trae al lado el índice que se pronostica. */
const esDia = (x) => num(x?.valor) && esFecha(x.fecha);
const esPrecio = (x) => esDia(x) && x.valor > 0;
const conNormal = (r) => !r.normal || (r.normal.valor > 0 && Boolean(r.normal.como));
/** La semana termina en domingo y ese día no hay precio: el último puede ser de dentro de ella, y no de antes. */
const esReciente = (r, semana) => esPrecio(r) && esPrecio(r.antes) && r.antes.fecha < r.fecha && dias(r.fecha, semana) < 7 && r.indice > 0 && Boolean(r.variedad) && conNormal(r);
/** Del primero al último de los años con que se compara. */
const esAnos = (a) => a === undefined || (a.length === 2 && a.every(Number.isInteger) && a[0] < a[1]);
/** Sin valor, con su motivo; y de qué semana es, también el hueco. Solo lo que no tiene historia no tiene fecha. */
const conMotivo = ({ valor, motivo }) => (valor === null ? Boolean(motivo) : num(valor));
const esHoy = ({ hoy, serie: l }) => Boolean(hoy) && conMotivo(hoy) && (esFecha(hoy.fecha) || l?.length === 0);
/** Una lectura sin valor se dice con null y su motivo; nunca con 0. */
function lectura(n) {
  exige(!n.reciente || esReciente(n.reciente, n.hoy?.fecha), 'K2', `el último día de «${n.id}» es anterior a su semana, o no dice cuánto, cuándo, de qué variedad o cómo se calculó lo usual`);
  exige(esHoy(n), 'K2', `«${n.id}» no trae su valor con fecha, ni dice por qué falta`);
  exige(!n.normal || (num(n.normal.valor) && n.normal.como && esAnos(n.normal.anos)), 'K2', `lo usual de «${n.id}» no dice cómo se calculó`);
}

function serie(n, hasta) {
  exige(Array.isArray(n.serie) && n.serie.every(([f, v]) => esFecha(f) && (v === null || num(v))), 'K2', `la serie de «${n.id}» trae una fecha o un valor que no se lee`);
  exige(n.serie.every(([f], i) => i === 0 || n.serie[i - 1][0] < f), 'K2', `la serie de «${n.id}» repite o desordena fechas`);
  exige(n.serie.every(([f]) => f <= hasta), 'K2', `la serie de «${n.id}» trae días posteriores al ${hasta}, cuando se hizo el documento`);
}
/** ``usuales``: lo usual de cada semana, al lado de la serie; ``usualesQueVienen``: lo de las cuatro que siguen, al lado del pronóstico. ``sueltos``: los días después de la última semana entera, cada uno con lo menos y lo más que trajo
 *  ese mismo día en las cinco semanas anteriores. */
function alLado(n) {
  const fechas = new Set(n.serie.map(([f]) => f)), ultima = n.serie.at(-1)?.[0] ?? '';
  exige((n.usuales ?? []).every(([f, v]) => fechas.has(f) && (v === null || num(v))), 'K2', `lo usual de «${n.id}» trae una semana que su serie no tiene`);
  exige([n, n.reciente].every((x) => (x?.usualesQueVienen ?? []).every(([f, v], k) => esFecha(f) && dias(ultima, f) === 7 * (k + 1) && (v === null || num(v)))), 'K2', `lo usual de las semanas que vienen de «${n.id}» no sigue a la última, una por una`);
  exige((n.sueltos ?? []).every((d) => esDia(d) && d.fecha > ultima && ordenados([0, d.desde, d.hasta])), 'K2', `los días sueltos de «${n.id}» no siguen a su última semana, o no dicen con qué se comparan`);
}

/** ``visitas``: los precios de una misma variedad al por mayor y en el puesto, día por día. */
const diaADia = (l, hasta) => Array.isArray(l) && l.every(([f, v], i) => esFecha(f) && f <= hasta && v > 0 && (i === 0 || l[i - 1][0] < f));
const esVisitas = (n, hasta) => n.visitas === undefined || (n.grupo === 'consumo' && Boolean(n.visitas.variedad) && diaADia(n.visitas.mayor, hasta) && diaADia(n.visitas.puesto, hasta));

/** Sin ningún dato no hay fuente que nombrar; con uno solo, sí. */
const sinNada = (n) => n.fuente === null && n.hoy?.valor === null && n.serie?.length === 0;
const conFuente = (n) => Boolean(n.fuente?.institucion) && enlaceWeb(n.fuente.url) && num(n.maxDias);
function nodo(n, hasta) {
  exige(n.id && n.nombre && n.unidad && n.lugar && GRUPOS.includes(n.grupo), 'K2', `«${n.id}» vino sin nombre, unidad, lugar o grupo`);
  exige(sinNada(n) || conFuente(n), 'K2', `«${n.id}» no dice su fuente, su enlace o cuándo vence`);
  lectura(n);
  serie(n, hasta);
  alLado(n);
  exige(esVisitas(n, hasta), 'K2', `los precios día por día de «${n.id}» no dicen de qué variedad son, vienen en desorden o no son de un puesto`);
}

const cifra = (e, donde) => exige(ordenados([e?.li95, e?.li80, e?.valor, e?.ls80, e?.ls95]) && e.por && e.unidad, 'K4', `la cifra de ${donde} no trae sus rangos en orden, o no dice por cuánto de qué`);

const visto = (e, donde) => exige(e.episodios >= EPISODIOS[e.evidencia], 'K3', `${donde} se vio en ${e.episodios} episodios y pide ${EPISODIOS[e.evidencia]}`);
function distinto(e, donde) {
  exige(sinCero(e.efecto), 'K4', `${donde} se llama ${e.evidencia} y su rango de 95 % incluye el cero`);
  exige(Math.sign(e.efecto.valor) === e.signo, 'K4', `${donde} dice un signo y su cifra dice otro`);
}
/** Las pruebas que faltan o no pasaron, por su nombre: el error dice cuáles. */
const pendientes = (l = []) => Object.entries(PRUEBAS).filter(([id, sirve]) => {
  const suyas = l.filter((p) => p.id === id);
  return suyas.length !== 1 || !suyas[0].que || !sirve.includes(suyas[0].pasa);
}).map(([id]) => id);
/** Lo que se dice como probado pasó sus pruebas y lo firmó quien no lo hizo. */
function probado(x, regla, donde) {
  exige(pendientes(x.pruebas).length === 0, regla, `${donde} se da por probado y no pasó, o no trae: ${pendientes(x.pruebas).join(', ')}`);
  exige(firmado(x), regla, `${donde} se da por probado sin la firma de quien lo revisó aparte`);
}
/** Qué necesita cada clase de vínculo para poder decirse. */
const PIDE = {
  efecto(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    probado(e, 'K3', donde);
    distinto(e, donde);
  },
  asociacion(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    distinto(e, donde);
    exige(!CAUSA.test(e.frase), 'K5', `${donde} solo va junto y su frase lo cuenta como causa: «${e.frase}»`);
    exige(JUNTAS.test(e.frase), 'K5', `${donde} solo va junto y su frase no lo dice («suele ir con»): «${e.frase}»`);
  },
  'no-se-ve'(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    exige(!sinCero(e.efecto), 'K4', `${donde} dice que no se ve y su rango de 95 % deja fuera el cero`);
    exige(/no se ve/iu.test(e.frase) && !CAUSA.test(e.frase), 'K5', `${donde} se midió, no se ve, y su frase no lo dice así: «${e.frase}»`);
  },
  estudio(e, donde) {
    exige(e.estudio?.cita && enlaceWeb(e.estudio.url), 'K3', `${donde} viene de un estudio y no dice cuál`);
    exige(/según/iu.test(e.frase), 'K5', `${donde} viene de un estudio y su frase no lo dice`);
  },
  /** Una cuenta con datos publicados: dice un costo y no cuánto se mueve un precio. Por eso no reparte un cambio ni da una curva, aunque lleve firma. */
  cuenta(e, donde) {
    exige(!e.efecto && e.centimos?.por10?.length === 2 && ordenados([0, ...e.centimos.por10]), 'K3', `${donde} es una cuenta y no trae sus céntimos en orden, o trae un efecto`);
    exige(e.fuente?.cita && enlaceWeb(e.fuente.url) && firmado(e), 'K3', `${donde} es una cuenta y no dice con qué datos, o no la firmó quien la repitió`);
    exige(/costo/iu.test(e.frase) && !CAUSA.test(e.frase), 'K5', `${donde} es una cuenta del costo y su frase no lo dice, o promete un cambio: «${e.frase}»`);
  },
  'sin-dato'(e, donde) {
    exige(!e.efecto, 'K3', `${donde} no tiene dato y trae una cifra`);
  },
};

/** Un precio puede subir de una manera y bajar de otra. ``sentido`` dice de cuál de las dos habla el vínculo; sin él, habla de las dos. */
const SENTIDOS = ['alza', 'baja'];
function sinChoque(enlaces) {
  const choca = (a, b) => a !== b && a.de === b.de && a.a === b.a && (!a.sentido || !b.sentido || a.sentido === b.sentido);
  exige(enlaces.every((e) => e.sentido === undefined || SENTIDOS.includes(e.sentido)), 'K3', 'un vínculo dice un sentido que no es «alza» ni «baja»');
  exige(!enlaces.some((a) => enlaces.some((b) => choca(a, b))), 'K3', 'dos vínculos unen los mismos nodos: no se sabe cuál vale');
}
function enlace(e, nodos) {
  const donde = `el vínculo «${e.id}»`;
  exige(nodos.has(e.de) && nodos.has(e.a) && e.de !== e.a, 'K3', `${donde} une algo que no está`);
  exige(Object.hasOwn(PIDE, e.evidencia) && [1, -1].includes(e.signo), 'K3', `${donde} no dice qué se sabe de él, o su signo`);
  exige(e.evidencia === 'sin-dato' ? e.motivo && !e.frase : e.frase, 'K3', `${donde} no trae su frase; o no tiene dato y no dice por qué, o trae una frase para mostrar`);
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
/** ``rivales``: cuánto menos falla que cada pronóstico simple, no solo que el elegido de antemano. */
const ganaATodos = ({ rivales = [], usa }) => [...RIVALES, ...(usa.length ? [SIN_OTROS] : [])].every((m) => rivales.some((r) => r.modelo === m)) && rivales.every((r) => r.mejora > 0);
/** ``emergencia``: lo mismo, solo en las semanas de ahora. Son pocas para aprobar y alcanzan para frenar. */
const frenado = (x) => !(x?.origenes > 0 && x.mejora >= FRENO && x.ls95 >= 0);
/** El examen de todos los alimentos juntos, que corre una sola vez quien valida: sin él, ningún modelo se publica. Vale para el modelo examinado. */
const aprobo = (x, modelo) => x?.modelo === modelo && x.origenes >= ORIGENES && x.mejora >= MEJORA && x.li95 > 0 && dentro(x.cobertura80, JUNTO) && ganaATodos(x) && !frenado(x.emergencia);
/** Con qué gana cada pronóstico su lugar. El simple (repetir el último precio) no presume de mejora: solo de que su margen es cierto. */
const enFinDeAnio = (corte) => { const lunes = new Date(Date.parse(corte) + 864e5).toISOString().slice(5, 10); return lunes >= '11-29' || lunes <= '01-23'; };
const malasSemanas = (a, corte) => a.crisis?.cobertura80 >= CRISIS && a.crisis.episodios > 0 && (!enFinDeAnio(corte) || a.finDeAnio?.cobertura80 >= FIN_DE_ANIO);
const margen = (a, corte) => a.origenes >= ORIGENES && dentro(a.cobertura80, SOLO) && malasSemanas(a, corte);
/** Un alimento que se mueve mucho tiene otro rango, más ancho, con su propio examen: solo de semanas agitadas, de muchos alimentos juntos. Por eso pide
 *  menos casos, y no pide aparte las semanas de crisis. ``movido``: cuántas veces la mitad de su rango de una semana cambió, en promedio, en las últimas cuatro. */
const MOVIDO = 1.6, DEMASIADO = 2.5, AGITADAS = 20;
const margenAncho = (a) => a.origenes >= AGITADAS && dentro(a.cobertura80, JUNTO);
const anchoQueToca = (p) => num(p.movido) && p.movido >= 0 && p.movido <= DEMASIADO && (p.movido > MOVIDO) === (p.rangoAncho === true);
const GANA = { simple: (p) => (p.rangoAncho ? margenAncho(p.acierto) : margen(p.acierto, p.corte)), modelo: (p, examen) => margen(p.acierto, p.corte) && p.acierto.mejora > 0 && aprobo(examen, p.modelo) };
/** Cómo le fue en las últimas semanas, de ese alimento: un margen cierto en dos años puede estar fallando justo ahora, y eso no se calla. */
const diceAhora = (a) => esFecha(a.ahora?.desde) && a.ahora.casos > 0 && num(a.ahora.cobertura80);
const conRangos = (l) => Array.isArray(l) && l.includes(80) && unicos(l) && l.every((n) => RANGOS.includes(n));
/** El examen que le toca: el de su pregunta, precio o abasto. */
const suExamen = (p, doc) => doc.examen?.[doc.nodos.find((n) => n.id === p.nodo)?.grupo];
function publicable(p, doc, donde) {
  exige(GANA[p.clase](p, suExamen(p, doc)) && firmado(p), 'K7', `${donde} se da por publicable sin haber ganado su prueba o sin firma`);
  exige(anchoQueToca(p), 'K7', `${donde} no lleva el rango que le toca a un alimento que se movió ${p.movido} veces la mitad de su rango`);
  exige(p.rangoAncho || diceAhora(p.acierto), 'K7', `${donde} no dice cómo le fue en las últimas semanas`);
  exige(conRangos(p.rangos), 'K7', `${donde} no dice cuáles de sus rangos (${RANGOS.join(', ')}) pasaron su prueba`);
}
function pronostico(p, nodos, doc) {
  const donde = `el pronóstico de «${p.nodo}»`;
  exige(nodos.has(p.nodo) && esFecha(p.corte) && p.modelo && Object.hasOwn(GANA, p.clase), 'K7', `${donde} no dice de qué, desde cuándo o con qué modelo`);
  exige(p.corte <= doc.datosHasta && p.semanas?.at(-1)?.fecha > doc.datosHasta, 'K7', `${donde} se hizo con datos hasta el ${p.corte}, y los de la página llegan al ${doc.datosHasta}`);
  exige(p.acierto && ['origenes', 'mejora', 'li95', 'ls95', 'cobertura80'].every((k) => num(p.acierto[k])), 'K7', `${donde} no dice cuánto acertó`);
  semanas(p, donde);
  exige(p.publicable === false ? Boolean(p.motivo) : p.publicable === true, 'K7', `${donde} no dice si se puede publicar, o por qué no`);
  if (p.publicable) publicable(p, doc, donde);
}

/** Lo último que se sabe de un nodo: su último día suelto si es un precio; si no, su última semana con dato. */
const loUltimo = (n) => (n.reciente ? [n.reciente.fecha, n.reciente.indice] : n.serie.findLast(([, v]) => v !== null) ?? ['', null]);
/** Lo que ya pasó después de hacerse un pronóstico va a su lado, también cuando lo desmiente; y el desmentido ya no se publica. */
function yaPaso(p, doc) {
  const donde = `el pronóstico de «${p.nodo}»`, n = doc.nodos.find((x) => x.id === p.nodo), [fecha, valor] = loUltimo(n);
  exige(!p.publicable || !['precio', 'consumo'].includes(n.grupo) || n.reciente, 'K7', `${donde} es de un precio que no trae su último día: no se sabe si ya lo desmintió`);
  if (fecha <= p.corte) return;
  const s = p.semanas.find((x) => x.fecha >= fecha) ?? p.semanas.at(-1);
  exige(p.paso?.fecha === fecha && p.paso.valor === valor, 'K7', `${donde} es del ${p.corte} y calla lo que pasó el ${fecha}`);
  // ``dentro`` habla del rango que se dibuja; salirse del de 90 es lo que lo desmiente.
  exige(p.paso.dentro === dentro(valor, [s.p10, s.p90]) && p.paso.dentro90 === dentro(valor, [s.p05, s.p95]), 'K7', `${donde} no dice bien si lo que pasó quedó dentro de su rango`);
  exige(p.paso.dentro90 || !p.publicable, 'K7', `${donde} ya se salió de su rango y se da por publicable`);
}

const curva = (c, n) => ['li95', 'valor', 'ls95'].every((k) => Array.isArray(c[k]) && c[k].length === n) && c.valor.every((v, i) => ordenados([c.li95[i], v, c.ls95[i]]));
/** Un «qué pasaría» solo sale de un vínculo probado o publicado, y dentro de lo que ya se vio. */
function respuesta(r, conCurva) {
  const donde = `la respuesta de «${r.a}» a «${r.de}»`;
  exige(conCurva.has(`${r.de}>${r.a} ${r.evidencia}`), 'K8', `${donde} no sale de un vínculo probado aquí (efecto) o publicado (estudio), o no dice de cuál de los dos`);
  exige(ordenados(r.visto ?? [NaN]) && r.visto.length === 2, 'K8', `${donde} no dice entre qué valores se vio`);
  exige(r.niveles?.length >= NIVELES && r.niveles.every((n) => n.nivel >= r.visto[0] && n.nivel <= r.visto[1]), 'K8', `${donde} trae menos de ${NIVELES} niveles o uno fuera de lo visto`);
  exige(r.semanas?.[0] === 0 && ordenados(r.semanas) && unicos(r.semanas), 'K8', `${donde} no empieza en la semana 0`);
  exige(r.niveles.every((n) => curva(n, r.semanas.length)), 'K8', `${donde} trae una curva incompleta o con sus rangos en desorden`);
}

/** «Se potencian» solo si el extra se distingue de cero en unidades y también en porcentaje: dos cosas que se suman en una escala parecen
 *  multiplicarse en la otra. Si el rango lo distingue y aun así no se da por claro (pocos casos, una prueba que no pasó), se dice por qué. */
function junto(j, nodos) {
  const donde = `«${j.a}» con «${j.b}»`, escalas = [j.extra, j.extraPct];
  exige([j.a, j.b, j.sobre].every((x) => nodos.has(x)) && escalas.every((x) => ordenados([x?.li95, x?.valor, x?.ls95])) && typeof j.claro === 'boolean', 'K9', `${donde} vino incompleto`);
  const seVe = escalas.every(sinCero) && Math.sign(j.extra.valor) === Math.sign(j.extraPct.valor);
  if (!j.claro) return exige(!seVe || j.motivo, 'K9', `${donde} se distingue de cero, no se da por claro y no dice por qué`);
  exige(seVe, 'K9', `${donde} se da por claro y su rango incluye el cero en unidades o en porcentaje`);
  exige(j.episodios >= EPISODIOS.efecto, 'K9', `${donde} se da por claro con ${j.episodios} episodios`);
  return probado(j, 'K9', donde);
}

const suma = (l, i) => l.reduce((s, x) => s + (x.serie[i] ?? 0), 0);
function lugar(l, digitos, largo, donde) {
  exige(new RegExp(`^\\d{${digitos}}$`).test(l.lugar) && l.nombre && dentro(l.lat, PERU.lat) && dentro(l.lon, PERU.lon), 'K10', `${donde}: «${l.lugar}» vino sin su nombre, su punto en el mapa o con otro código`);
  exige([l.serie, l.usual].every((s) => s?.length === largo && s.every((v) => v === null || v >= 0)), 'K10', `${donde}: «${l.nombre}» trae otra cantidad de semanas o toneladas negativas`);
}
/** ``atras``: las mismas semanas de un año antes, de dos… */
const esAtras = (x, largo) => x.atras === undefined || (Array.isArray(x.atras) && x.atras.every((l) => l?.length === largo && l.every((v) => v === null || v >= 0)));
/** De dónde salió lo que llegó. Es una cuenta y no un efecto: los departamentos y lo que vino sin lugar dan el total, y ninguna provincia pasa a su departamento.
 *  Cada cifra viene redondeada a la tonelada: se perdona media por sumando. */
/** ``suele``: de cada 10 veces, 8 el alimento se aparta de lo usual entre estos dos números, en %. Dentro de ahí no es noticia. */
const esSuele = (s) => s === undefined || Object.entries(s).every(([n, r]) => Number(n) > 0 && (r === null || (r.length === 2 && ordenados(r) && r[0] >= -100)));
function origen(o, nodos) {
  const donde = `el origen de «${o.nodo}»`, suNodo = nodos.find((n) => n.id === o.nodo), serie = new Map(suNodo?.serie), deps = o.departamentos, provs = o.provincias;
  exige(suNodo?.grupo === 'abasto' && o.sinLugar?.length === o.semanas?.length, 'K10', `${donde} no es de toneladas, o no dice cuántas vinieron sin lugar cada semana`);
  exige([o, ...(deps ?? [])].every((x) => esAtras(x, o.semanas.length)), 'K10', `${donde} trae otra cantidad de semanas en los años anteriores`);
  exige(esSuele(o.suele), 'K10', `${donde} no dice bien entre cuánto y cuánto suele moverse`);
  exige(serie.size > 0 && o.semanas?.length > 0 && o.semanas.every((f, i) => serie.has(f) && (i === 0 || o.semanas[i - 1] < f)), 'K10', `${donde} trae semanas que su total no tiene`);
  [[deps, 2], [provs, 4]].forEach(([l, digitos]) => { exige(Array.isArray(l) && unicos(l.map((x) => x.lugar)), 'K10', `${donde} repite un lugar`); l.forEach((x) => lugar(x, digitos, o.semanas.length, donde)); });
  exige(provs.every((p) => deps.some((d) => p.lugar.startsWith(d.lugar))), 'K10', `${donde} trae una provincia sin su departamento`);
  o.semanas.forEach((f, i) => {
    const llego = serie.get(f), sin = o.sinLugar[i] ?? 0, dan = suma(deps, i) + sin;
    exige(llego === null || (sin >= 0 && sin <= Math.max(1, llego * SIN_LUGAR / 100)), 'K10', `${donde}, ${f}: ${sin} toneladas sin lugar de ${llego}`);
    exige(llego === null || Math.abs(dan - llego) <= 1 + deps.length / 2, 'K10', `${donde}, ${f}: los departamentos suman ${dan} y llegaron ${llego}`);
    exige(deps.every((d) => suma(provs.filter((p) => p.lugar.startsWith(d.lugar)), i) <= (d.serie[i] ?? 0) + 1 + provs.length / 2), 'K10', `${donde}, ${f}: unas provincias suman más que su departamento`);
  });
}

const DESVIOS = ['abierto', 'cortado', 'no-hay'], OTROS = 'otros';
const esCorte = (c) => c.via && /^\d{4}$/.test(c.lugar) && c.que && esFecha(c.desde) && (c.hasta === undefined || Number(c.hasta) >= Number(c.km));
/** Puntos dañados uno tras otro son un solo cierre: contarlos como cortes lo hace ver tantas veces peor. */
const MISMO_CIERRE = 50;
const separados = (cortes) => cortes.every((a) => cortes.every((b) => a === b || a.via !== b.via || !a.km || !b.km || Number(a.km) > Number(b.km) || Number(b.km) - Number(a.hasta ?? a.km) > MISMO_CIERRE));
/** El combustible de un viaje dando la vuelta, contra el de antes por la vía de siempre: la vuelta sola, el diésel solo y lo que agregan por ir juntos suman el total, y el total
 *  sale de los kilómetros y de los dos precios. Solo con la vía cortada y otra abierta: una vuelta que nadie tiene que dar no es noticia. */
const suman = (p) => [p?.via, p?.diesel, p?.extra, p?.juntos].every(Number.isInteger) && p.via + p.diesel + p.extra === p.juntos;
/** Con los kilómetros redondeados, el total puede diferir en lo que pesa medio kilómetro de cada ruta: mucho en una corta, casi nada en una larga. */
const deMedioKm = (v) => (100 + v.pct.juntos) * (0.5 / v.km + 0.5 / v.kmLarga);
const salenDe = (v) => v.kmLarga > v.km && v.km > 0 && Math.abs(100 * ((v.kmLarga / v.km) * (v.hoy.valor / v.antes.valor) - 1) - v.pct.juntos) <= 0.6 + deMedioKm(v);
const COSAS = ['via', 'diesel', 'juntos'];
/** Los céntimos son esos mismos porcentajes de lo que costaba el viaje de antes, con el camión que gasta poco (0) y con el que gasta mucho (1). Lo que baja lleva primero al que
 *  gasta mucho. Ese costo sale de la cosa que más pesa: de una que casi no cambia, el redondeo lo haría cualquier número. */
const delCamion = (v, k, i) => v.centimos[k][v.pct[k] < 0 ? 1 - i : i];
function mismaCuenta(v) {
  const mayor = COSAS.reduce((a, b) => (Math.abs(v.pct[b]) > Math.abs(v.pct[a]) ? b : a));
  return [0, 1].every((i) => COSAS.every((k) => Math.abs(delCamion(v, k, i) - (delCamion(v, mayor, i) * v.pct[k]) / (v.pct[mayor] || 1)) <= 0.6));
}
const enCentimos = (v) => COSAS.every((k) => v.centimos?.[k]?.length === 2 && ordenados(v.centimos[k])) && mismaCuenta(v);
const conPrecios = (v, doc) => [v.antes, v.hoy].every((x) => esFecha(x?.fecha) && x.valor > 0) && v.antes.fecha < v.hoy.fecha && v.hoy.fecha <= enLima(doc.generado) && dias(v.hoy.fecha, doc.datosHasta) <= VIEJO;
function viaje(o, doc, donde) {
  exige(o.cortes?.length > 0 && o.desvio === 'abierto', 'K11', `${donde}: cuenta la vuelta desde «${o.nombre}», que no tiene la vía cortada u otra abierta`);
  exige(conPrecios(o.viaje, doc), 'K11', `${donde}: la vuelta desde «${o.nombre}» no dice de qué días son los dos precios del diésel, o el último es de hace más de dos semanas`);
  exige(suman(o.viaje.pct) && salenDe(o.viaje) && enCentimos(o.viaje), 'K11', `${donde}: las partes de la vuelta desde «${o.nombre}» no dan el total`);
}

/** Qué parte de lo usual tiene hoy una vía cortada en su camino a Lima. Es una cuenta: el camino y el corte coinciden. No dice que la carga dejó de llegar. */
function camino(x, doc) {
  const donde = `los caminos de «${x.nodo}»`, hoy = enLima(doc.generado), l = x.origenes;
  exige(doc.nodos.find((n) => n.id === x.nodo)?.grupo === 'abasto' && esFecha(x.fecha) && x.fecha <= hoy, 'K11', `${donde} no son de un alimento, o no dicen de qué día`);
  exige(l?.length > 0 && unicos(l.map((o) => o.lugar)) && l.every((o) => o.parte >= 0 && (o.lugar === OTROS || (o.nombre && DESVIOS.includes(o.desvio) && Array.isArray(o.cortes)))), 'K11', `${donde} repiten un origen, o no dicen cuánto pesa o si hay otro camino`);
  exige(Math.abs(l.reduce((s, o) => s + o.parte, 0) - 100) <= 0.05 * l.length + 0.051, 'K11', `${donde} no suman 100`);
  l.forEach((o) => exige([...(o.cortes ?? []), ...(o.restringida ?? [])].every((c) => esCorte(c) && c.desde <= x.fecha), 'K11', `${donde}: un corte en el de «${o.nombre}» vino sin vía, provincia, motivo o fecha`));
  exige(l.every((o) => o.desvioRestringido === undefined || (o.desvio === 'abierto' && Number.isInteger(o.desvioRestringido) && o.desvioRestringido > 0)), 'K11', `${donde}: dice cuántos pasos a medias tiene la otra ruta, y no hay otra ruta o no es una cuenta`);
  exige(l.every((o) => o.ahora === undefined || (o.lugar !== OTROS && num(o.ahora) && dentro(o.ahora, [0, 100]))), 'K11', `${donde}: dice cuánto pesa ahora un origen, y no es una parte de cien o no es de un lugar`);
  l.forEach((o) => exige(separados(o.cortes ?? []) && separados(o.restringida ?? []), 'K11', `${donde}: el de «${o.nombre}» cuenta varias veces un mismo cierre`));
  l.filter((o) => o.viaje).forEach((o) => viaje(o, doc, donde));
  exige(l.every((o) => o.lugar !== OTROS || !(o.cortes?.length || o.restringida?.length)), 'K11', `${donde}: «otros» junta caminos distintos y no puede traer un corte`);
}

/** Cuánto aguanta cada cultivo. El límite sale de un estudio y la temperatura es una estimación. Una regla que no se sostuvo en el Perú no trae cuánto se pierde
 *  (``pierde`` en null), y entonces tampoco trae cosechas: la cifra no entra por otro lado. */
const ESTADOS = ['pasa', 'en el límite', 'dentro'], MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const esPerdida = (p) => ordenados([p.mas, p.pct, p.menos, 0]);
const conSitio = (x) => /^\d{4}$/.test(x.lugar) && Boolean(x.nombre) && num(x.valor) && num(x.usual);
/** La temperatura falla unos 0,9 °C (``ERROR``) y con menos del 2 % de lo sembrado en esa etapa no hay qué dañar (``POCOS``): los de ``cultivos_limites.py``.
 *  Cada cifra llega redondeada a una décima: justo en un corte valen los dos lados. */
const ERROR = 0.9, POCOS = 2, MEDIA = 0.051, seaCual = (v, f) => [v - MEDIA, v, v + MEDIA].some(f);
const estadoDe = (sobre) => (sobre > ERROR ? 'pasa' : sobre < -ERROR ? 'dentro' : 'en el límite');
const cuadraSobre = (x, limite) => num(limite) && num(x.sobre) && Math.abs(x.valor - limite - x.sobre) < 0.11;
/** ``cuenta``: se pasa el límite y hay campos en esa etapa. Pasarlo fuera de etapa no daña nada. */
const esCuenta = (x) => typeof x.cuenta === 'boolean' && seaCual(x.enEtapa ?? 0, (v) => x.cuenta === (x.estado === 'pasa' && v >= POCOS));
const esSitio = (x, limite) => conSitio(x) && cuadraSobre(x, limite) && ESTADOS.includes(x.estado) && seaCual(x.sobre, (v) => estadoDe(v) === x.estado) && esCuenta(x);
const esCosecha = (c) => conSitio(c) && MES.test(c.siembra) && MES.test(c.cosecha) && c.siembra < c.cosecha && esPerdida(c) && typeof c.completa === 'boolean';
/** Ninguna se cosecha a más de un año de sembrada, ni se sembró hace más de un año. */
const meses = (a, b) => 12 * (b.slice(0, 4) - a.slice(0, 4)) + Number(b.slice(5, 7)) - a.slice(5, 7);
const deEsteAño = (c, l) => meses(c.siembra, c.cosecha) <= 12 && meses(c.siembra, l.hasta) <= 12 && l.lugares.some((x) => x.lugar === c.lugar);
/** Cuánto se pierde es una cuenta: lo que quita cada grado sobre el límite, hasta lo más caliente que se probó, contra un año normal. Con noches más frescas que lo usual es 0. Nadie la escribe a mano. */
const queda = (grados, cada, l) => Math.max(0, 100 + cada * Math.max(0, Math.min(grados, l.probadoHasta) - l.limite));
const pierdeDe = (c, cada, l, d) => Math.min(0, 100 * queda(c.valor + d, cada, l) / queda(c.usual - d, cada, l) - 100);
const saleDe = (c, l) => ['pct', 'menos', 'mas'].every((k) => c[k] >= pierdeDe(c, l.pierde[k], l, MEDIA) - MEDIA && c[k] <= pierdeDe(c, l.pierde[k], l, -MEDIA) + MEDIA);
const conMinimo = (c, l) => seaCual(c.valor, (v) => c.alMenos === v > l.probadoHasta);
const seProbo = (l) => num(l.limite) && num(l.probadoHasta) && l.probadoHasta > l.limite;
/** De qué días es la temperatura de una cosecha: semanas enteras, después de sembrar, antes de cosechar y ya pasadas. Un documento de antes no las trae. */
const conDias = (c, hasta) => [c.desde, c.hasta].every((f) => f === undefined) || (esFecha(c.desde) && esFecha(c.hasta) && dias(c.desde, c.hasta) % 7 === 6 && c.desde > c.siembra && c.hasta < c.cosecha && c.hasta <= hasta);
const conEstudio = (l) => l.alimento && l.unidad && l.etapa && l.quePasa && l.estudio?.cita && enlaceWeb(l.estudio.url);
const deEstosDias = (l, doc) => l.fuente?.institucion && esFecha(l.hasta) && l.hasta <= enLima(doc.generado) && dias(l.hasta, doc.datosHasta) <= VIEJO;
/** ``semanas26``: los domingos de atrás, seguidos, hasta ``hasta``. En cada uno, ``serie`` y ``usuales`` son lo que ``valor`` y ``usual`` decían ese día: el último es el de hoy.
 *  Una semana que no se pudo leer viene en blanco. Un documento de antes de que existieran no las trae. */
const SEMANAS = 26, sonDomingos = (d, hasta) => d.length === SEMANAS && d.at(-1) === hasta && new Date(hasta).getUTCDay() === 0 && d.every((f, i) => i === 0 || dias(d[i - 1], f) === 7);
const esHistoria = (x, n) => [x.serie, x.usuales].every((s) => s?.length === n) && x.usuales.every(num) && x.serie.every((v) => v === null || num(v)) && x.serie.at(-1) === x.valor && x.usuales.at(-1) === x.usual;
const conHistoria = ({ semanas26: d, lugares, hasta }) => d === undefined || (lugares.length === 0 ? d.length === 0 : sonDomingos(d, hasta) && lugares.every((x) => esHistoria(x, d.length)));
/** ``casos``: lo que puede pasar con lo que todavía no pasó, si el calor fuera el de un año usual o el que de verdad hubo en otros dos años. */
const unDeAntes = (a, doc) => /^(19|20)\d\d$/u.test(a) && a < doc.generado.slice(0, 4);
const nombrados = ([usual, ...anos], doc) => usual === 'usual' && anos.length === 2 && unicos(anos) && anos.every((a) => unDeAntes(a, doc));
const deAntes = (k, doc) => nombrados(k.nombres ?? [], doc) && k.fuente?.institucion && enlaceWeb(k.fuente.url) && k.evidencia === 'cuenta' && firmado(k);
const TRES = [0, 1, 2], sonTres = (da) => da?.length === TRES.length && da.every(num);
const esCasoDe = (c, l) => (x) => cuadraSobre(x, l.limite) && esPerdida(x) && saleDe({ ...x, usual: c.usual }, l) && conMinimo(x, l);
/** De aquí a un año, y un mes más: la última semana que se leyó puede ser del mes anterior. */
const MESES = 13, mesesDespues = (mes, dia) => 12 * (mes.slice(0, 4) - dia.slice(0, 4)) + (mes.slice(5, 7) - dia.slice(5, 7));
const enUnAno = (mes, l) => MES.test(mes) && mesesDespues(mes, l.hasta) <= MESES;
const porPasar = (c, l) => [c.desde, c.hasta].every(esFecha) && dias(c.desde, c.hasta) % 7 === 6 && c.hasta > l.hasta && MES.test(c.siembra) && c.siembra < c.cosecha && enUnAno(c.cosecha, l);
/** Si no pasó ni una de sus semanas, el primer caso es lo usual. */
const empiezaUsual = (c, l) => c.desde <= l.hasta || Math.abs(c.da[0].valor - c.usual) < 0.11;
const conSitioDe = (c, l) => Boolean(c.nombre) && l.lugares.some((x) => x.lugar === c.lugar);
const esCosechaDeCasos = (c, l) => conSitioDe(c, l) && num(c.usual) && sonTres(c.da?.map((x) => x?.valor)) && porPasar(c, l) && c.da.every(esCasoDe(c, l)) && empiezaUsual(c, l);
/** Los meses en que se pasa el límite salen de sus grados. Uno a una centésima del margen puede ir de los dos lados. */
const cuadraPasa = ({ valores, pasa }, l) => TRES.every((i) => valores.every(({ mes, da }) => seaCual(da[i] - l.limite, (v) => pasa[i].includes(mes) === v > ERROR)));
/** De abril a diciembre: el verano que ya empezó lo dice el calor de hoy, no el de otro año. */
const mesesPorVenir = ({ valores }, l) => valores.every(({ mes }, i) => enUnAno(mes, l) && mes.slice(5) >= '04' && `${mes}-01` > l.hasta && (i === 0 || valores[i - 1].mes < mes));
const sonMeses = (m, l) => conSitioDe(m, l) && Array.isArray(m.valores) && m.pasa?.length === TRES.length && mesesPorVenir(m, l) && m.valores.every(({ da }) => sonTres(da));
/** Lo que tiene una pérdida que se sostiene se cuenta por cosecha; lo demás, por mes. */
const unaLista = (k, l) => (l.pierde === null ? [k.meses, k.cosechas] : [k.cosechas, k.meses]);
const sonCosechas = (cs, l) => cs.every((c) => esCosechaDeCasos(c, l)) && unicos(cs.map((c) => `${c.lugar} ${c.siembra}`));
/** ``juntas``: todas las cosechas de un lugar como una sola. Cada una pesa su parte de la siembra. */
const pesada = (suyas, i, k) => suyas.reduce((s, c) => s + c.parte * c.da[i][k], 0) / suyas.reduce((s, c) => s + c.parte, 0);
const casiIgual = (a, b) => Math.abs(a - b) < 0.11;
const cuadraJunta = (x, suyas, i) => ['pct', 'menos', 'mas'].every((k) => casiIgual(x[k], pesada(suyas, i, k))) && x.alMenos === suyas.some((c) => c.da[i].alMenos);
const esJunta = (j, suyas) => suyas.length > 0 && Boolean(j.nombre) && casiIgual(j.parte, suyas.reduce((s, c) => s + c.parte, 0)) && j.da?.length === TRES.length && TRES.every((i) => cuadraJunta(j.da[i], suyas, i));
const sonJuntas = ({ juntas, cosechas }) => Array.isArray(juntas) && unicos(juntas.map((j) => j.lugar)) && juntas.length === new Set(cosechas.map((c) => c.lugar)).size
  && juntas.every((j) => esJunta(j, cosechas.filter((c) => c.lugar === j.lugar)));
const sonLugares = (ms, l) => ms.every((m) => sonMeses(m, l) && cuadraPasa(m, l)) && unicos(ms.map((m) => m.lugar));
/** ``ahora``: las últimas cuatro semanas contra las mismas de aquellos años, en °C sobre lo usual. Lo usual de ``lugares`` es del mes y el de aquí, de esos días: por eso medio grado de holgura. */
const CUATRO = 27, esTramo = (t) => [t?.desde, t?.hasta].every(esFecha) && dias(t.desde, t.hasta) === CUATRO;
const deAquelVerano = (t, hasta, ano) => esTramo(t) && t.hasta.slice(5) === hasta.slice(5) && ano - t.hasta.slice(0, 4) === (hasta.slice(5, 7) >= '08' ? 1 : 0);
const vaAsi = (x, l) => { const s = l.lugares.find((y) => y.lugar === x.lugar); return s !== undefined && Boolean(x.nombre) && sonTres(x.da) && Math.abs(x.da[0] - (s.valor - s.usual)) < 0.6; };
const sonAhora = (a, k, l) => esTramo(a) && a.hasta === l.hasta && a.entonces?.length === 2 && a.entonces.every((t, i) => deAquelVerano(t, a.hasta, k.nombres[i + 1]))
  && a.lugares.every((x) => vaAsi(x, l)) && unicos(a.lugares.map((x) => x.lugar));
function casos(l, doc) {
  const k = l.casos, donde = `los tres casos de «${l.regla}»`;
  exige(deAntes(k, doc), 'K13', `${donde} no dicen de qué años son, de quién es esa temperatura o quién los revisó aparte, o no son una cuenta`);
  exige(k.ahora === undefined || sonAhora(k.ahora, k, l), 'K13', `${donde}: las últimas semanas no son las de hoy, o no se comparan con las mismas de aquellos años`);
  const [una, otra] = unaLista(k, l);
  exige(Array.isArray(una) && otra === undefined, 'K13', `${donde}: solo lo que tiene una pérdida que se sostiene se cuenta por cosecha`);
  exige(l.pierde === null || sonCosechas(una, l), 'K13', `${donde}: una cosecha ya está decidida, está repetida, o cuánto pierde no sale de sus grados`);
  exige(l.pierde === null || sonJuntas(k), 'K13', `${donde}: las cosechas juntas de un lugar no salen de las suyas`);
  exige(l.pierde !== null || sonLugares(una, l), 'K13', `${donde}: un mes ya pasó, o los meses en que se pasa el límite no salen de sus grados`);
}
function limite(l, doc) {
  const donde = `el límite «${l.regla}»`;
  exige(conEstudio(l), 'K13', `${donde} no dice de qué alimento, en qué unidad, en qué etapa, qué pasa o de qué estudio sale`);
  exige(l.lugares.every((x) => esSitio(x, l.limite)) && unicos(l.lugares.map((x) => x.lugar)), 'K13', `${donde} trae un lugar repetido, sin nombre o que dice pasarlo y no lo pasa`);
  exige(l.lugares.length === 0 || deEstosDias(l, doc), 'K13', `${donde} no dice de quién es la temperatura, o es de hace más de dos semanas`);
  exige(conHistoria(l), 'K13', `${donde}: las semanas de atrás no son seguidas, o la última no es la de hoy`);
  exige(l.pierde === null ? l.cosechas.length === 0 : esPerdida(l.pierde) && l.pierde.por, 'K13', `${donde} trae cosechas sin una pérdida que se sostenga, o su rango en desorden`);
  cosechasDe(l, donde);
  if (l.casos !== undefined) casos(l, doc);
}
function cosechasDe(l, donde) {
  exige(l.pierde === null || seProbo(l), 'K13', `${donde} dice cuánto se pierde sin decir desde dónde, o hasta dónde se probó`);
  exige(l.cosechas.every(esCosecha), 'K13', `${donde} trae una cosecha sin su lugar, sus meses o su rango en orden`);
  exige(l.cosechas.every((c) => deEsteAño(c, l)) && unicos(l.cosechas.map((c) => `${c.lugar} ${c.siembra}`)), 'K13', `${donde} trae una cosecha repetida, de otro año o de un lugar que no está en la lista`);
  exige(l.cosechas.every((c) => cuadraSobre(c, l.limite) && conMinimo(c, l) && saleDe(c, l)), 'K13', `${donde}: cuánto se pierde en una cosecha no sale de su temperatura`);
  exige(l.cosechas.every((c) => conDias(c, l.hasta)), 'K13', `${donde}: los días de la temperatura de una cosecha no son semanas ya pasadas, entre la siembra y la cosecha`);
}

/** Un precio saltó. La frase cuenta qué pasó otras veces con otras verduras: no puede nombrar al que saltó, porque se leería como una promesa sobre él, y lleva al
 *  lado lo que pasa en una semana cualquiera, sin lo que nadie sabe si 5 de cada 10 es mucho. Vale una semana, que es lo que se contó. */
const UNA_SEMANA = 7, SALTA = 1.5;
const sinTildes = (t) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const deCadaDiez = (x) => x?.length === 3 && ordenados([0, x[1], x[0], x[2], 10]);
const conCasos = (c) => c?.casos > 0 && c.verduras > 0 && [c.desde, c.hasta, c.hecha].every(esFecha) && c.desde < c.hasta && c.hasta < c.hecha;
const conLoUsual = (x) => [x.despues?.baja, x.despues?.sube].every(deCadaDiez) && ordenados([0, x.cualquiera?.baja, 10]) && ordenados([0, x.cualquiera?.sube, 10]);
const esSalto = ({ salto, ahora }) => esFecha(salto?.fecha) && salto.veces >= SALTA && esFecha(ahora?.fecha) && ahora.veces > 0;
const enSuSemana = (x, hoy) => esFecha(x.hasta) && x.salto.fecha < x.desde && dias(x.desde, x.hasta) === UNA_SEMANA && x.desde <= x.ahora.fecha && x.ahora.fecha <= hoy && hoy <= x.hasta;
const deOtras = (x) => x.alimento && x.frase?.includes(`otras ${x.cuenta.verduras} verduras`) && !sinTildes(x.frase).includes(x.alimento) && !CAUSA.test(x.frase);
function aviso(x, doc) {
  const donde = `el aviso «${x.id}»`, n = doc.nodos.find((m) => m.id === x.nodo);
  exige(x.clase === 'alza' && x.evidencia === 'cuenta' && firmado(x), 'K14', `${donde} no es un alza, no dice que es una cuenta o no trae la firma de quien la revisó aparte`);
  exige(conCasos(x.cuenta) && conLoUsual(x), 'K14', `${donde} no dice cuántos casos, de cuándo a cuándo, o qué pasa en una semana cualquiera`);
  exige(deOtras(x), 'K14', `${donde} no dice que habla de otras verduras, nombra al que saltó o cuenta una causa: «${x.frase}»`);
  exige(esSalto(x) && enSuSemana(x, enLima(doc.generado)), 'K14', `${donde} no saltó, o ya pasó la semana que vale`);
  exige(n?.grupo === 'precio' && n.reciente?.fecha >= x.salto.fecha, 'K14', `${donde} habla de un alza que el precio de la página no muestra`);
}

/** Años en que pasó lo mismo, y cómo va este. Los elige la lluvia y no una persona: cada uno pasa la raya, y la frase los nombra a todos y a ninguno más.
 *  ``lluvia`` va de noviembre del año anterior a diciembre; ``semanas``, sumando desde enero. */
const CATORCE = 14, DOCE = 12, MAS_SEMANAS = 18;
const conHuecos = (l, n) => l?.length === n && l.every((v) => v === null || (num(v) && v >= 0));
const esAnio = (a) => Number.isInteger(a?.ano) && conHuecos(a.lluvia, CATORCE) && conHuecos(a.cosecha, DOCE) && conHuecos(a.usual, DOCE) && a.semanas?.length <= MAS_SEMANAS && conHuecos(a.semanas, a.semanas.length);
const loMasQueSumo = (a) => Math.max(0, ...a.semanas.filter(num));
/** Lo que suma por semanas es lo que suma por meses: dos cifras de la misma lluvia que no coinciden no se dibujan. Cada mes viene redondeado a una décima. */
const cuadra = (a, [de, hasta]) => { const meses = a.lluvia.slice(de + 1, hasta + 2); return meses.includes(null) || Math.abs(meses.reduce((s, v) => s + v, 0) - loMasQueSumo(a)) < 0.5; };
const losNombra = (r) => (r.frase.split(':').at(-1).match(/\b(19|20)\d\d\b/gu) ?? []).join() === r.anos.map((a) => a.ano).join();
/** Un mes que no ha empezado es un hueco: un cero diría que no llovió. */
const sinAdelantar = ({ ano, lluvia, hasta }) => lluvia.every((v, i) => v === null || new Date(Date.UTC(ano - 1, 10 + i, 1)).toISOString().slice(0, 10) <= hasta);
const esDeAhora = (a, r, hoy) => esAnio(a) && cuadra(a, r.mesesDeLluvia) && esFecha(a.hasta) && a.hasta <= hoy && sinAdelantar(a) && r.anos.every((x) => x.ano < a.ano);
const loQueSalio = (p) => p === null || (num(p?.pide) && num(p.sale) && p.cumple === (p.sale <= p.pide));
/** La apuesta corre solo si este año pasó la raya, y entonces va siempre: callarla sería esconder que falló. */
const conApuesta = (a, umbral) => (loMasQueSumo(a) >= umbral ? [a.apuesta?.primera, a.apuesta?.segunda].every(loQueSalio) : a.apuesta === null);
const conFirmaYFuentes = (r) => firmado(r) && r.alimento && r.nombre && [r.fuenteLluvia, r.fuenteCosecha].every((f) => f?.institucion && enlaceWeb(f.url));
const pasoLaRaya = (a, r) => esAnio(a) && cuadra(a, r.mesesDeLluvia) && loMasQueSumo(a) >= r.umbral;
const sonSusAnos = (r) => r.anos?.length >= EPISODIOS.asociacion && r.anos.every((a, i) => pasoLaRaya(a, r) && (i === 0 || r.anos[i - 1].ano < a.ano));
const sonSecos = ({ secos, umbral }) => secos?.anos > 0 && secos.semanas?.length === MAS_SEMANAS && ordenados(secos.semanas) && secos.semanas.at(-1) < umbral;
function repeticion(r, doc) {
  const donde = `lo que se repite en «${r.id}»`, hoy = enLima(doc.generado);
  exige(r.evidencia === 'asociacion' && conFirmaYFuentes(r), 'K15', `${donde} no dice que solo va junto, de quién son sus datos o quién lo revisó aparte`);
  exige(r.frase && JUNTAS.test(r.frase) && !CAUSA.test(r.frase), 'K5', `${donde} solo va junto y su frase no lo dice así: «${r.frase}»`);
  exige(sonSusAnos(r), 'K15', `${donde} trae menos de ${EPISODIOS.asociacion} años, uno que no pasó la raya, o uno sin sus meses`);
  exige(losNombra(r), 'K15', `${donde}: la frase no nombra los mismos años que se dibujan`);
  exige(sonSecos(r), 'K15', `${donde}: lo más que llovió en un año seco pasa la raya, o no va sumando`);
  exige(esDeAhora(r.ahora, r, hoy), 'K15', `${donde}: el año que corre no trae sus meses, o dice lluvia de un día que no ha llegado`);
  exige(conApuesta(r.ahora, r.umbral), 'K15', `${donde}: este año pasó la raya y no dice cómo salió lo que se escribió antes, o no la pasó y lo dice`);
}

/** Lo que la pantalla muestra habla de lo que pasa, no del trabajo: qué falta medir, qué se está probando o qué creemos va en ``motivo`` o en la
 *  documentación (lecturas.md), nunca en un texto que alguien lee al decidir. */
const TRABAJO = /todav[ií]a|aún(?!\p{L})|aprob|en prueba|sin (medir|validar|revisar|firmar)|creemos|pendiente|validaci|revisad|firmad|provisional/iu;
const deNodo = (n) => [n.nombre, n.unidad, n.normal?.como, n.reciente?.variedad, n.reciente?.normal?.como, n.visitas?.variedad, n.fuente?.institucion];
const deCamino = (o) => [o.nombre, ...[...(o.cortes ?? []), ...(o.restringida ?? [])].flatMap((c) => [c.que, c.entre])];
const deLimite = (l) => [l.etapa, l.quePasa, l.enElPeru, l.cuidado, l.pierde?.por];
const seMuestra = (doc) => [...doc.nodos.flatMap(deNodo), ...[...(doc.avisos ?? []), ...(doc.repeticiones ?? [])].map((x) => x.frase), ...(doc.limites ?? []).flatMap(deLimite), ...doc.enlaces.flatMap((e) => [e.frase, e.efecto?.por, e.efecto?.unidad]), ...doc.caminos.flatMap((c) => c.origenes.flatMap(deCamino))];
const sinTrabajo = (doc) => seMuestra(doc).forEach((t) => exige(!TRABAJO.test(t ?? ''), 'K12', `un texto para la pantalla habla del trabajo y no de lo que pasa: «${t}»`));

/** Devuelve el mismo documento si se puede usar; si no, falla con la regla y el lugar. */
export function revisa(doc) {
  portada(doc);
  const nodos = new Set(doc.nodos.map((n) => n.id));
  exige(nodos.size > 0 && nodos.size === doc.nodos.length && unicos(doc.enlaces.map((e) => e.id)), 'K2', 'no trae nodos, o repite un nodo o un vínculo');
  doc.nodos.forEach((n) => nodo(n, enLima(doc.generado)));
  exige(unicos(doc.origenes.map((o) => o.nodo)), 'K10', 'un nodo trae dos orígenes');
  doc.origenes.forEach((o) => origen(o, doc.nodos));
  exige(unicos(doc.caminos.map((c) => c.nodo)), 'K11', 'un nodo trae dos veces sus caminos');
  doc.caminos.forEach((c) => camino(c, doc));
  exige(unicos((doc.limites ?? []).map((l) => l.regla)), 'K13', 'un límite viene dos veces');
  (doc.limites ?? []).forEach((l) => limite(l, doc));
  [['avisos', aviso, 'K14'], ['repeticiones', repeticion, 'K15']].forEach(([lista, mira, regla]) => {
    const l = doc[lista] ?? [];
    exige(unicos(l.map((x) => x.id)), regla, `«${lista}» trae dos veces lo mismo`);
    l.forEach((x) => mira(x, doc));
  });
  doc.enlaces.forEach((e) => enlace(e, nodos));
  // El que vale en un solo sentido no reparte cambios ni dibuja curvas: se aplicaría también al otro.
  const de = (...clases) => doc.enlaces.filter((e) => clases.includes(e.evidencia) && !e.sentido);
  const par = (e) => `${e.de}>${e.a}`, conCurva = new Set(de('efecto', 'estudio').map((e) => `${par(e)} ${e.evidencia}`)), probados = new Set(de('efecto').map(par));
  doc.juntos.filter((j) => j.claro).forEach((j) => probados.add(`${clave(j.a, j.b)}>${j.sobre}`));
  sinChoque(doc.enlaces);
  exige(unicos(doc.pronosticos.map((p) => p.nodo)), 'K7', 'un nodo trae dos pronósticos');
  doc.aportes.forEach((a) => aporte(a, probados, nodos));
  doc.pronosticos.forEach((p) => { pronostico(p, nodos, doc); yaPaso(p, doc); });
  doc.respuestas.forEach((r) => respuesta(r, conCurva));
  doc.juntos.forEach((j) => junto(j, nodos));
  sinTrabajo(doc);
  return doc;
}
