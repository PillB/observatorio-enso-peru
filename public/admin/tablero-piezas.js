// Piezas de la consola del tablero: crear elementos, hablar con la API y las horas de Lima.
// Todo texto se inserta con textContent: una nota con código adentro se ve como texto.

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

/** La respuesta en JSON; si no es 2xx, un error con `status` y `data`. Sin red, `status` queda en 0. */
export async function api(ruta, body, signal) {
  let r;
  try {
    r = await fetch(new URL(ruta, API), {
      method: body === undefined ? 'GET' : 'POST', signal, credentials: 'same-origin', cache: 'no-store',
      headers: cabeceras(ruta, body), body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw Object.assign(new Error('Sin conexión. Lo que escribió sigue aquí: vuelva a intentar.'), { status: 0, data: {} });
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || `El servidor respondió ${r.status}. Vuelva a intentar.`), { status: data.otraCuenta ? 401 : r.status, data }); // con otra cuenta también hay que volver a entrar
  return data;
}

export const urlDe = (ruta) => new URL(ruta, API).href;

// --- Horas: se guardan en UTC y se muestran en hora de Lima (UTC-5, sin horario de verano) --------------------------

const LIMA = 5 * 3600e3;
export const ahoraZ = () => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
export const aLima = (utc) => new Date(Date.parse(utc) - LIMA).toISOString().slice(0, 16);
export const aUtc = (local) => new Date(Date.parse(`${local}:00Z`) + LIMA).toISOString().replace(/\.\d{3}Z$/, 'Z');
export const hoyLima = () => aLima(ahoraZ()).slice(0, 10);

const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic'];
export const diaTexto = (dia) => `${Number(dia.slice(8, 10))} ${MES[Number(dia.slice(5, 7)) - 1]}`;

/** «hoy 06:12», «ayer 18:40» o «22 dic 07:05». */
export function cuando(utc) {
  const l = aLima(utc), hoy = hoyLima();
  const ayer = aLima(new Date(Date.now() - 24 * 3600e3).toISOString()).slice(0, 10);
  const dia = l.slice(0, 10) === hoy ? 'hoy' : l.slice(0, 10) === ayer ? 'ayer' : diaTexto(l);
  return `${dia} ${l.slice(11)}`;
}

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

const MUESTRA = {
  utc: (c, v) => cuando(v),
  dia: (c, v) => diaTexto(v),
  booleano: (c, v) => (v ? 'Sí' : 'No'),
  opcion: etiquetaDe,
  rango: etiquetaDe,
  varias: (c, v) => v.map((x) => etiquetaDe(c, x)).join(', ') || 'Ninguna',
  sedes: (c, v) => v.join(', ') || 'General',
  objeto: (c, v) => c.campos.map((x) => `${x.etiqueta}: ${mostrar(x, v[x.id])}`).join('; '),
  numero: (c, v) => conComa(v),
};

/** El valor como lo leería la persona. Un total suprimido dice «menos de 5», nunca vacío ni cero. */
export function mostrar(c, v, registro = {}) {
  if (v === null || v === undefined) return c.suprime && registro.suprimidos?.includes(c.id) ? 'menos de 5' : 'No se sabe';
  if (v === '') return '—';
  return MUESTRA[c.tipo] ? MUESTRA[c.tipo](c, v) : String(v);
}
