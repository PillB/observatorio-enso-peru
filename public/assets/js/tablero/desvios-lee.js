// ¿Se puede confiar en la lista de desvíos? La lee la página al recibirla y la prueba antes de publicarla: la misma regla en los dos lados.
// Si la lista entera está rota no se usa; si falla una ruta, se aparta esa y se dice cuál. Los campos que no se conocen no molestan.
import { DEP_NAMES } from '../lib/departamentos.js';

const texto = (v) => typeof v === 'string' && v.trim() !== '';
const objeto = (v) => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const textos = (v) => Array.isArray(v) && v.length > 0 && v.every(texto);
const falta = (v) => v === undefined || v === null;
const quizas = (v) => falta(v) || typeof v === 'string';
/** Un día del calendario: 2026-02-30 no lo es, aunque lo parezca. */
const dia = (v) => typeof v === 'string' && /^\d{4}-\d\d-\d\d$/.test(v) && Number.isFinite(Date.parse(v)) && new Date(v).toISOString().startsWith(v);
const depto = (v) => typeof v === 'string' && Object.hasOwn(DEP_NAMES, v);
const lugar = (v) => typeof v === 'string' && /^\d\d(\d\d){0,2}$/.test(v) && depto(v.slice(0, 2));
const sentido = (s) => objeto(s) && texto(s.hacia) && textos(s.por);
const fuente = (f) => objeto(f) && texto(f.medio) && dia(f.fecha) && /^https:\/\//.test(f.url);

/** [campo, qué tiene que ser, cómo se comprueba]. ``c``: lo que hace falta saber del resto de la lista. */
const COMUNES = [
  ['nota', 'un texto', quizas],
  ['codigo', 'un código de departamento, provincia o distrito', lugar],
  ['pasa', 'una lista de departamentos', (v) => falta(v) || (Array.isArray(v) && v.every(depto))],
  ['lugar', 'un texto', texto],
  ['fecha', 'un día que existe y no pasa de la última revisión', (v, x, c) => dia(v) && v <= c.revisado],
  ['confirmada', 'un día entre su fecha y la última revisión', (v, x, c) => falta(v) || (dia(v) && v >= x.fecha && v <= c.revisado)],
  ['fuentes', 'una lista de fuentes con medio, día y dirección https', (v, x, c) => textos(v) && v.every((f) => fuente(c.fuentes[f]))],
];
const RUTA = [
  ['id', 'un texto que ninguna otra ruta use', (v, x, c) => texto(v) && c.rutas.find((r) => r?.id === v) === x],
  ['tipo', 'un tipo conocido', (v, x, c) => c.tipos.includes(v)],
  ['estado', 'un estado conocido', (v, x, c) => c.deRuta.includes(v)],
  ['porque', 'un texto', texto],
  ['emisor', 'un texto', texto],
  ['oficial', 'verdadero o falso', (v) => falta(v) || typeof v === 'boolean'],
  ['sentidos', 'una lista con hacia dónde y por dónde', (v) => Array.isArray(v) && v.length > 0 && v.every(sentido)],
  ['rodea', 'una lista de códigos de provincia o distrito', (v) => falta(v) || (Array.isArray(v) && v.length > 0 && v.every((d) => lugar(d) && d.length > 2))],
  ['vehiculos', 'un texto', quizas],
  ['aviso', 'un texto, siempre junto con «ojo»', (v, x) => quizas(v) && (falta(v) ? falta(x.ojo) : texto(v) && texto(x.ojo))],
  ...COMUNES,
];
const CIERRE = [['via', 'un texto', quizas], ['estado', 'un estado conocido', (v, x, c) => c.deCierre.includes(v)], ['dice', 'un texto', texto], ...COMUNES];

const muestra = (v) => (JSON.stringify(v) ?? 'nada').slice(0, 60);
const fallas = (x, reglas, c) => (objeto(x) ? reglas.filter(([campo, , vale]) => !vale(x[campo], x, c)).map(([campo, que]) => `${campo}: tiene que ser ${que} y trae ${muestra(x[campo])}`) : [`no es un registro: ${muestra(x)}`]);
const deDonde = (x) => (lugar(x?.codigo) ? x.codigo : '');
const nombre = (x, i, que) => [x?.lugar, x?.id].find(texto) || `${que} número ${i + 1}`;
/** Separa lo que se puede leer de lo que no, con todos sus motivos. */
function parte(lista, reglas, c, que) {
  const malas = lista.map((x, i) => ({ que, x, nombre: nombre(x, i, que), codigo: deDonde(x), motivos: fallas(x, reglas, c) })).filter((m) => m.motivos.length), aparte = new Set(malas.map((m) => m.x));
  return { buenas: lista.filter((x) => !aparte.has(x)), malas: malas.map(({ x, ...m }) => m) };
}

const PARTES = [['rutas', 'una lista con al menos una ruta', (v) => Array.isArray(v) && v.length > 0], ['cierres', 'una lista', Array.isArray], ['cobertura', 'un registro por departamento', objeto], ['fuentes', 'un registro de fuentes', objeto], ['revisado', 'el día de la última revisión', dia]];
/** La lista sin lo que no se pudo leer, y eso aparte en ``malas``. Lanza un error que nombra todas las partes rotas si no se puede usar nada. */
export function lee(doc, conoce) {
  const rotas = objeto(doc) ? fallas(doc, PARTES, {}) : [`no es un documento: ${muestra(doc)}`];
  if (rotas.length) throw new Error(`La lista de desvíos no se puede usar. ${rotas.join('. ')}`);
  const c = { ...doc, ...conoce }, rutas = parte(doc.rutas, RUTA, c, 'ruta'), cierres = parte(doc.cierres, CIERRE, c, 'cierre');
  if (!rutas.buenas.length) throw new Error(`La lista de desvíos no se puede usar. Ninguna de sus ${doc.rutas.length} rutas se pudo leer: ${rutas.malas[0].motivos.join('. ')}`);
  return { ...doc, rutas: rutas.buenas, cierres: cierres.buenas, malas: [...rutas.malas, ...cierres.malas] };
}
