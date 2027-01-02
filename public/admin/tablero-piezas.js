// Piezas de la consola del tablero: crear elementos, hablar con la API y las horas de Lima.
// Todo texto se inserta con textContent: una nota con código adentro se ve como texto.
import { pide } from '../assets/js/tablero/canal.js';

export function h(tag, attrs = {}, ...hijos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  return pon(el, ...hijos);
}

/** Reemplaza lo que hay dentro de `el`. Los vacíos (null, false) no se dibujan. */
export function pon(el, ...hijos) {
  el.replaceChildren(...hijos.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false).map((x) => (x instanceof Node ? x : String(x))));
  return el;
}

const API = new URL('../api/tablero/', import.meta.url);

let cuenta = null;
/** La cuenta que muestra la página. Va en cada pedido: si la sesión del navegador ya es de otra, el servidor no guarda. */
export const muestraCuenta = (usuario) => { cuenta = usuario; };

function cabeceras(ruta, body) {
  return { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(cuenta && ruta !== 'login' && ruta !== 'me' ? { 'X-Tablero-Usuario': cuenta } : {}) };
}

const SIN_RED = 'Sin conexión. Revise la red y vuelva a intentar.';
const SIN_RED_AL_GUARDAR = 'Sin conexión. Lo que escribió sigue aquí: vuelva a intentar.';
const guarda = (ruta, body) => body !== undefined && /^(registros|config|cuentas)/.test(ruta);

async function pedido(ruta, body, signal) {
  try {
    return await pide(new URL(ruta, API), {
      method: body === undefined ? 'GET' : 'POST', signal, credentials: 'same-origin', cache: 'no-store',
      headers: cabeceras(ruta, body), body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (x) {
    throw Object.assign(new Error(x.name === 'FallaDeCanal' ? x.message : guarda(ruta, body) ? SIN_RED_AL_GUARDAR : SIN_RED), { status: 0, data: {} });
  }
}

// Con otra cuenta también hay que volver a entrar.
const falla = (r, data) => Object.assign(new Error(data.error || `El servidor respondió ${r.status}. Vuelva a intentar.`), { status: data.otraCuenta ? 401 : r.status, data });

/** La respuesta en JSON; si no es 2xx, un error con `status` y `data`. Sin red, `status` queda en 0. */
export async function api(ruta, body, signal) {
  const r = await pedido(ruta, body, signal);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw falla(r, data);
  return data;
}

const sinRed = () => { throw Object.assign(new Error(SIN_RED), { status: 0, data: {} }); };

/** Un CSV que el servidor entrega por partes, entero en un solo texto. Si una parte falla, falla todo: nunca queda uno a medias. */
export async function csvEntero(ruta, avance) {
  const partes = [];
  let filas = 0;
  for (let sigue = ''; sigue !== null;) {
    const r = await pedido(`${ruta}&partes=1${sigue && `&antes=${sigue}`}`);
    if (!r.ok) throw falla(r, await r.json().catch(() => ({})));
    const texto = await r.text().catch(sinRed); // text() ya le quita la marca de UTF-8
    partes.push(partes.length ? texto.slice(texto.indexOf('\r\n') + 2) : texto); // los títulos, una sola vez
    filas += Number(r.headers.get('X-Tablero-Filas'));
    sigue = r.headers.get('X-Tablero-Sigue');
    if (sigue) avance(filas);
  }
  return { csv: `\ufeff${partes.join('')}`, filas };
}

/** Guarda un texto como archivo, igual que un enlace de descarga. */
export function guardaArchivo(nombre, texto, type) {
  const href = URL.createObjectURL(new Blob([texto], { type }));
  h('a', { href, download: nombre }).click();
  setTimeout(() => URL.revokeObjectURL(href), 30e3);
}

/** Descarga un CSV que llega de una vez. Con un enlace no se puede: su pedido no lleva el canal, y llegaría cifrado. */
export async function bajaCsv(ruta, nombre) {
  const r = await pedido(ruta);
  if (!r.ok) throw falla(r, await r.json().catch(() => ({})));
  guardaArchivo(nombre, `\ufeff${await r.text().catch(sinRed)}`, 'text/csv;charset=utf-8'); // text() ya le quita la marca de UTF-8
}

export const urlDe = (ruta) => new URL(ruta, API).href;

// --- Horas: se guardan en UTC y se muestran en hora de Lima (UTC-5, sin horario de verano) --------------------------

const LIMA = 5 * 3600e3;
export const ahoraZ = () => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
export const aLima = (utc) => new Date(Date.parse(utc) - LIMA).toISOString().slice(0, 16);
export const aUtc = (local) => new Date(Date.parse(`${local}:00Z`) + LIMA).toISOString().replace(/\.\d{3}Z$/, 'Z');
export const diaLima = (utc) => aLima(utc).slice(0, 10);
export const hoyLima = () => diaLima(ahoraZ());

const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic'];
/** «22 dic», y con el año si no es el de `hoy`: un año mal elegido se tiene que notar. */
export const diaTexto = (dia, hoy = hoyLima()) => `${Number(dia.slice(8, 10))} ${MES[Number(dia.slice(5, 7)) - 1]}${dia.slice(0, 4) === hoy.slice(0, 4) ? '' : ` ${dia.slice(0, 4)}`}`;

/** «hoy 06:12», «ayer 18:40», «22 dic 07:05» o «22 dic 2025 07:05». */
export function cuando(utc, ahora = ahoraZ()) {
  const l = aLima(utc), hoy = diaLima(ahora);
  const ayer = diaLima(new Date(Date.parse(ahora) - 24 * 3600e3).toISOString());
  const dia = l.slice(0, 10) === hoy ? 'hoy' : l.slice(0, 10) === ayer ? 'ayer' : diaTexto(l, hoy);
  return `${dia} ${l.slice(11)}`;
}

/** Cuánto vale un dato: «12 horas», «48 horas», «30 días». */
export const plazo = (horas) => (horas > 48 && horas % 24 === 0 ? `${horas / 24} días` : `${horas} horas`);

// --- Números como los escribe la gente -------------------------------------------------------------------------------

const enRango = (n, c) => n >= (c.min ?? -Infinity) && n <= (c.max ?? Infinity);

/** Un solo separador seguido de tres cifras se puede leer de dos maneras: «3,800» es 3800 o 3,8. */
function ambiguo(s, c) {
  const comoMiles = Number(s.replace(/[.,]/, '')), comoDecimal = Number(s.replace(',', '.'));
  if (c.tipo === 'entero') return comoMiles;
  if (enRango(comoMiles, c) !== enRango(comoDecimal, c)) return enRango(comoMiles, c) ? comoMiles : comoDecimal;
  return null; // no se sabe: se pide de nuevo. El CSV propio escribe «3.1250», que tiene una sola lectura.
}

/** «1 200,5», «1.200,5», «1,200.5» o «1200.5» → 1200.5. Lo que no se entiende queda como texto, para que se vea la falla. */
export function numeroDe(texto, c = {}) {
  const s = String(texto).replace(/[\s\u00a0]/g, '');
  if (/^-?[1-9]\d{0,2}[.,]\d{3}$/.test(s)) return ambiguo(s, c) ?? texto;
  const miles = /^-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/.test(s) ? '.' : /^-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(s) ? ',' : null;
  const n = (miles ? s.replaceAll(miles, '') : s).replace(',', '.');
  return /^-?\d+(\.\d+)?$/.test(n) ? Number(n) : texto;
}

// --- Mostrar un valor -----------------------------------------------------------------------------------------------

const conComa = (n) => String(n).replace('.', ',');
const etiquetaDe = (c, v) => c.opciones.find((o) => o.id === v)?.etiqueta ?? String(v);

let lugares = {};
/** El nomenclátor (departments, provinces, districts), para decir el nombre de un distrito y no solo su código. */
export const conoceLugares = (geo) => { lugares = geo; };
/** Distrito, provincia y departamento de un UBIGEO; los que no se conocen no salen. */
export const nombresDeUbigeo = (u) => [lugares.districts?.[u], lugares.provinces?.[u?.slice(0, 4)], lugares.departments?.[u?.slice(0, 2)]].filter(Boolean);

const enOrden = (a, b) => a.etiqueta.localeCompare(b.etiqueta, 'es');
const DE_NIVEL = { departamento: 'departments', provincia: 'provinces', distrito: 'districts' };
/** Los lugares de un alcance: {codigo, nombre, etiqueta}. El nombre lleva su departamento, porque hay cinco distritos «Santa Rosa». */
export const lugaresDeNivel = (nivel) => Object.keys(lugares[DE_NIVEL[nivel]] || {}).map((codigo) => {
  const suyos = [codigo.length > 4 && lugares.districts[codigo], codigo.length > 2 && lugares.provinces?.[codigo.slice(0, 4)], lugares.departments?.[codigo.slice(0, 2)]].filter(Boolean);
  return { codigo, nombre: suyos.length > 1 ? `${suyos[0]} (${suyos.at(-1)})` : suyos[0], etiqueta: suyos.join(', ') };
}).sort(enOrden);

function distrito(c, v) {
  const n = nombresDeUbigeo(v);
  return lugares.districts?.[v] ? `${v} ${n[0]}, ${n.at(-1)}` : v;
}

const MUESTRA = {
  ubigeo: distrito,
  utc: (c, v) => cuando(v),
  dia: (c, v) => diaTexto(v),
  booleano: (c, v) => (v ? 'Sí' : 'No'),
  opcion: etiquetaDe,
  rango: etiquetaDe,
  varias: (c, v) => v.map((x) => etiquetaDe(c, x)).join(', ') || 'Ninguna',
  sedes: (c, v) => v.join(', ') || 'General',
  objeto: (c, v) => c.campos.filter((x) => !c.soloDados || v[x.id] !== null).map((x) => `${x.etiqueta}: ${mostrar(x, v[x.id])}`).join('; '),
  numero: (c, v) => conComa(v),
};

/** El valor como lo leería la persona. Un total suprimido dice «menos de 5», nunca vacío ni cero. */
export function mostrar(c, v, registro = {}) {
  if (v === null || v === undefined) return c.suprime && registro.suprimidos?.includes(c.id) ? 'menos de 5' : 'No se sabe';
  if (v === '') return '—';
  return MUESTRA[c.tipo] ? MUESTRA[c.tipo](c, v) : String(v);
}

// --- Tablas que en el teléfono se leen como bloques -------------------------------------------------------------------

const PAPEL = { td: 'cell', th: 'rowheader' };

/**
 * Una tabla con `cabezas` y `filas` (cada una, sus celdas `td` o `th`). En una pantalla angosta tablero.css pone cada
 * celda en su renglón, con el título de su columna delante. Los `role` van escritos porque, al dejar de dibujarse como
 * tabla, algunos navegadores se los quitan.
 */
export function tabla(cabezas, filas) {
  for (const f of filas) f.forEach((celda, i) => { celda.setAttribute('data-de', cabezas[i]); celda.setAttribute('role', PAPEL[celda.localName]); });
  return h('table', { class: 'tc-tabla', role: 'table' },
    h('thead', {}, h('tr', { role: 'row' }, cabezas.map((t) => (t ? h('th', { scope: 'col', role: 'columnheader' }, t) : h('td'))))),
    h('tbody', {}, filas.map((f) => h('tr', { role: 'row' }, f))));
}
