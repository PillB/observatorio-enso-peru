// Lo que usan todas las reglas del documento: cómo se falla, qué es una fecha y qué palabras cuentan una causa. Cada regla va en su archivo («reglas-…»): aquí solo lo común.

export const ESQUEMA = 'tablero-cadenas/1';
export const EVIDENCIAS = ['efecto', 'asociacion', 'no-se-ve', 'estudio', 'cuenta', 'sin-dato'];
export const GRUPOS = ['clima', 'vias', 'combustible', 'campo', 'abasto', 'precio', 'consumo'];
/** En la emergencia de ahora un modelo no se aprueba, pero se frena si falla 25 % más que la referencia. Y la temperatura de hace más de dos semanas no es la de ahora. */
export const FRENO = -25, VIEJO = 14;
/** Un efecto se cuenta en episodios separados y no en semanas: doce semanas de un mismo bloqueo son un caso. */
export const EPISODIOS = { efecto: 8, asociacion: 4, 'no-se-ve': 4 };

/** Las pruebas de un efecto, con su número en la validación: episodios, antes de la causa, lo que no debe moverse, al azar, sin cada caso, dos caminos,
 *  causa escondida, 2026 y muchos vínculos. Cada una responde sí (true), no (false) o no dice nada (null); aquí va con qué respuestas sigue siendo un
 *  efecto. Lo que no sea un sí se muestra: la causa escondida solo informa, y 2026 lo desmiente si falla. */
const SI = [true];
export const PRUEBAS = { E1: SI, E2: SI, E3: SI, E4: SI, E5: SI, E6: SI, E7: [true, false, null], E8: [true, null], E9: SI };
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

/** Lo que una frase no puede decir si solo sabemos que dos cosas van juntas, y lo que tiene que decir. */
export const VERBO = '(a|an|ó|aron|ar\\p{L}*)', CAUSA = new RegExp(`(?:^|\\P{L})(${[
  `(baj|aument|elev|dispar|explic|gener)${VERBO}`, 'sub(e|en|ió|ieron|ir\\p{L}*)', 'redu(c|j)(e|en|o|ir\\p{L}*|eron)', 'influ[iy]\\p{L}+', 'respond\\p{L}+',
  '(empuj|caus|provoc|encarec|abarat|afect|impact)\\p{L}+', 'hacen? (que|subir|bajar)', 'por (culpa|eso|ello)', '(debid[oa]s?|gracias|llevan?) al?'].join('|')})(?!\\p{L})`, 'iu');
export const JUNTAS = /(?:^|\P{L})(suelen?|van? juntos?|coinciden?|a la vez|al mismo tiempo)(?!\p{L})/iu;
class Falla extends Error {}
export const exige = (bien, regla, que) => { if (!bien) throw new Falla(`${regla}: ${que}`); };
export const num = Number.isFinite;
/** El 31 de febrero no pasa: Date lo corre a marzo y el texto deja de coincidir. */
export const esFecha = (f) => typeof f === 'string' && FECHA.test(f) && !Number.isNaN(Date.parse(f)) && new Date(f).toISOString().startsWith(f);
/** El día en Lima, cinco horas detrás. */
export const enLima = (hora) => new Date(Date.parse(hora) - 5 * 36e5).toISOString().slice(0, 10);
export const ordenados = (l) => l.every((v, i) => num(v) && (i === 0 || l[i - 1] <= v));
export const unicos = (l) => new Set(l).size === l.length;
export const dias = (desde, hasta) => (Date.parse(hasta) - Date.parse(desde)) / 864e5;
export const sinCero = (r) => r.li95 > 0 || r.ls95 < 0;
export const enlaceWeb = (u) => typeof u === 'string' && u.startsWith('https://');
export const firmado = (x) => typeof x.firma === 'string' && x.firma.trim().length > 0;
export const dentro = (v, [de, a]) => v >= de && v <= a;

/** Cuándo se publicó algo: el año, el mes o el día. */
export const CUANDO = /^\d{4}(-\d{2}(-\d{2})?)?$/;
export const escrito = (...l) => l.every((t) => typeof t === 'string' && t.trim().length > 0);
export const conFuente = (f) => escrito(f.quien, f.cita) && CUANDO.test(f.fecha) && enlaceWeb(f.url);

/** Los números que una frase dice, sin los años: «249 952», «21,2». */
const ANO = /^(19|20)\d{2}$/, enOrden = (l) => l.toSorted((a, b) => a - b).join();
const dichos = (t) => (t.match(/\d{1,3}(?: \d{3})+|\d+(?:,\d+)?/gu) ?? []).filter((n) => !ANO.test(n)).map((n) => Number(n.replaceAll(' ', '').replace(',', '.')));
export const mismosNumeros = ({ dice, cifras }) => cifras.every((c) => num(c.valor) && escrito(c.unidad)) && enOrden(dichos(dice)) === enOrden(cifras.map((c) => Math.abs(c.valor)));
export const losAnosDe = (t) => (t.match(/\b(?:19|20)\d{2}\b/gu) ?? []).map(Number);
/** Una frase de lo que ya pasó no dice «volverá» ni nombra un año que no llega. */
const VENDRA = /(?:^|\P{L})(van? a|(?:volver|tardar|durar|recuperar|subir|bajar|seguir|ser|habr|podr|tendr)(?:á|án|ía|ían))(?!\p{L})/iu;
export const yaPaso = (t, hoy) => !VENDRA.test(t) && losAnosDe(t).every((a) => a <= Number(hoy.slice(0, 4)));
/** Hasta cuándo vale algo, con su porqué: no vencido, ni a más de `lejos` días. */
export const valeHoy = (vence, hoy, lejos) => escrito(vence?.que) && esFecha(vence.fecha) && dentro(dias(hoy, vence.fecha), [0, lejos]);
