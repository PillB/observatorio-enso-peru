// Qué es un reporte y qué puede llevar. Sin pantalla ni almacén: lo mismo vale para el formulario, el archivo que se importa y,
// en la etapa 3, el envío. Todo sale de listas cerradas: un campo que no está aquí no entra. Ver docs/qa-reportes.md.

export const ESQUEMA = 'observatorio-reportes/1';

export const CATEGORIAS = [
  ['dato', 'Dato equivocado', 'Una cifra, un nivel o una fecha no es la de la fuente.'],
  ['viejo', 'Dato viejo', 'La fuente ya publicó otro y aquí no está.'],
  ['fuente', 'Fuente caída', 'Una parte dice que no llegaron los datos.'],
  ['mapa', 'Mapa', 'Un lugar, un color o una zona están mal.'],
  ['texto', 'Texto', 'No se entiende, tiene un error o dice algo que no es.'],
  ['diseno', 'Diseño', 'Algo se corta, se tapa o no se ve bien.'],
  ['acceso', 'Accesibilidad', 'No se puede con teclado, lector de pantalla, letra grande o poco contraste.'],
  ['falla', 'No funciona', 'Un botón, un filtro o una página no responde.'],
  ['otro', 'Otro', ''],
];
export const GRAVEDADES = [
  ['dano', 'Puede hacer daño', 'Alguien podría decidir mal con esto, por ejemplo un aviso oficial con otro nivel.'],
  ['bloquea', 'No se puede usar', 'No hay otra forma de llegar a lo que se busca.'],
  ['molesta', 'Molesta', 'Se puede seguir, con más trabajo.'],
  ['detalle', 'Detalle', 'Conviene arreglarlo y no estorba.'],
];
/** Las pestañas del sitio, como las nombra el menú. */
export const NOMBRE_VISTA = { '': 'Resumen', costero: 'El Niño Costero', pacifico: 'Pacífico', oceano: 'Océano y atmósfera', mapa: 'Mapa', historia: 'Historia', memoria: 'Memoria de desastres', noticias: 'Noticias', datos: 'Datos', metodologia: 'Metodología', asistente: 'Asistente', boletin: 'Boletín', zona: 'Mi zona' };
export const VISTAS = Object.keys(NOMBRE_VISTA);
/** Los textos que escribe la persona y su largo máximo. */
export const TEXTOS = { titulo: 120, paso: 4000, esperado: 2000, pasos: 2000 };
export const MAX_IMAGENES = 2;
export const MAX_IMAGEN = 300 * 1024;
export const MAX_REPORTES = 200;
export const MAX_ARCHIVO = 30 * 1024 * 1024;

const valores = (lista) => new Set(lista.map(([v]) => v));
const CAT = valores(CATEGORIAS), GRAV = valores(GRAVEDADES);

// --- El contexto --------------------------------------------------------------------------------------------------------

/** Una palabra corta y sin cifras: el código de baja de un correo no pasa aunque venga en un parámetro conocido. */
const palabra = (v) => /^[a-z-]{1,20}$/.test(v);
const anio = (v) => /^(1[5-9]|20)\d\d$/.test(v);
const serie = (v) => /^[a-z][a-z0-9_]{1,30}$/.test(v);
const ubigeo = (v) => /^\d{2}(\d{2}){0,2}$/.test(v);

/** Los filtros de la dirección que ayudan a repetir el problema. Lo que se escribió en un buscador («q») no está. */
const FILTROS = { tab: palabra, tipo: palabra, peligro: palabra, fase: palabra, nivel: palabra, edad: palabra, vista: palabra, metrica: palabra, fuentes: palabra, desde: anio, hasta: anio, serie };
const LUGAR = ['area', 'dep'];

const objeto = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
const elige = (reglas, pares) => Object.fromEntries(pares.filter(([k, v]) => Object.hasOwn(reglas, k) && typeof v === 'string' && reglas[k](v)));

/** De «#/noticias?tab=peru&dep=20&q=algo» → la pestaña, sus filtros conocidos y, aparte, el lugar. Nunca la dirección entera. */
export function deDireccion(hash) {
  const [camino, consulta = ''] = String(hash || '').split('?');
  const vista = camino.replace(/^#\/?/, '');
  const pares = [...new URLSearchParams(consulta)];
  const lugar = pares.find(([k, v]) => LUGAR.includes(k) && ubigeo(v))?.[1] || '';
  return { vista: VISTAS.includes(vista) ? vista : '', filtros: elige(FILTROS, pares), lugar };
}

const primero = (tabla, ua) => tabla.find(([re]) => re.test(ua))?.[1];
// El orden importa: Edge, Opera y Samsung también dicen «Chrome», y Chrome dice «Safari» (igual que tablero-ingresos.js).
const NAVEGADORES = [[/Edg(e|A|iOS)?\//, 'Edge'], [/OPR\/|Opera/, 'Opera'], [/SamsungBrowser\//, 'Samsung Internet'], [/Firefox\/|FxiOS\//, 'Firefox'], [/Chrome\/|CriOS\//, 'Chrome'], [/Version\/.*Safari\//, 'Safari']];
const SISTEMAS = [[/iPhone|iPad|iPod/, 'iOS'], [/Android/, 'Android'], [/Windows/, 'Windows'], [/Mac OS X/, 'Mac'], [/CrOS/, 'ChromeOS'], [/Linux/, 'Linux']];
const EQUIPO = new RegExp(`^(${NAVEGADORES.map(([, n]) => n).join('|')}) en (${SISTEMAS.map(([, n]) => n).join('|')})$`);
/** «Chrome en Windows», y no el texto completo del navegador. */
export function equipoDe(ua) {
  const n = primero(NAVEGADORES, ua), s = primero(SISTEMAS, ua);
  return n && s ? `${n} en ${s}` : 'Otro';
}

const PASO = '[a-zA-Z][a-zA-Z0-9]*(:nth-of-type\\(\\d{1,3}\\))?';
const SELECTOR = new RegExp(`^(#[a-zA-Z][a-zA-Z_-]*|${PASO})( > ${PASO})*$`);
export const esSelector = (s) => typeof s === 'string' && s.length <= 400 && SELECTOR.test(s);

const si = (vale, v, si_no = '') => (vale ? v : si_no);
const casa = (re, v) => si(typeof v === 'string' && re.test(v), v);
const hora = (v) => si(typeof v === 'string' && v.length <= 32 && /^\d{4}-\d\d-\d\dT/.test(v) && !Number.isNaN(Date.parse(v)), v);
const lado = (v) => si(Number.isInteger(v) && v > 0 && v < 20000, v, 0);

/** Un contexto de cualquier origen, reducido a lo que se admite. */
export function limpiaContexto(c) {
  const x = objeto(c), ventana = objeto(x.ventana);
  return {
    vista: si(VISTAS.includes(x.vista), x.vista), filtros: elige(FILTROS, Object.entries(objeto(x.filtros))), lugar: si(typeof x.lugar === 'string' && ubigeo(x.lugar), x.lugar),
    sitio: casa(/^[AB]$/, x.sitio), publicada: hora(x.publicada), codigo: casa(/^[0-9a-f]{7,40}$/, x.codigo), equipo: si(x.equipo === 'Otro', 'Otro', casa(EQUIPO, x.equipo)),
    ventana: { ancho: lado(ventana.ancho), alto: lado(ventana.alto) }, elemento: si(esSelector(x.elemento), x.elemento),
  };
}

// --- Las imágenes -------------------------------------------------------------------------------------------------------

const DATA_URL = /^data:image\/(jpeg|webp);base64,([A-Za-z0-9+/]+={0,2})$/;
export const pesoDe = (dataUrl) => Math.floor(((dataUrl.length - dataUrl.indexOf(',') - 1) * 3) / 4);

/** ¿Es una imagen de las que hace nuestra ventana? El tipo que declara no basta: se miran sus primeros bytes. */
export function esImagen(url) {
  const m = typeof url === 'string' && url.length < MAX_IMAGEN * 1.4 + 64 && DATA_URL.exec(url);
  return Boolean(m) && pesoDe(url) <= MAX_IMAGEN && firmaDe(m[1], m[2]);
}
const FIRMA = { jpeg: /^\xff\xd8\xff/, webp: /^RIFF[\s\S]{4}WEBP/ };
function firmaDe(tipo, b64) {
  try { return FIRMA[tipo].test(atob(b64.slice(0, 16))); } catch { return false; }
}

// --- Un reporte ---------------------------------------------------------------------------------------------------------

const texto = (v, max) => (typeof v === 'string' ? v.replace(/\r\n?/g, '\n').trim().slice(0, max) : '');
const textos = (x) => Object.fromEntries(Object.entries(TEXTOS).map(([k, max]) => [k, texto(x[k], max)]));

/** Lo que falta para guardar: [[campo, qué decir]]. */
export function faltas(r) {
  const x = objeto(r), t = textos(x);
  return [
    [!t.titulo, 'titulo', 'Escriba un título corto.'], [!t.paso, 'paso', 'Cuente qué pasó.'],
    [!CAT.has(x.categoria), 'categoria', 'Elija qué tipo de problema es.'], [!GRAV.has(x.gravedad), 'gravedad', 'Elija qué tan grave es.'],
  ].filter(([falta]) => falta).map(([, campo, que]) => [campo, que]);
}

const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

/** Un reporte de cualquier origen con solo lo que se admite, o null si le falta algo o su imagen no lo es. */
export function limpia(r) {
  const x = objeto(r), imagenes = Array.isArray(x.imagenes) ? x.imagenes : [];
  if (faltas(x).length || !ID.test(x.id) || !hora(x.creado)) return null;
  if (imagenes.length > MAX_IMAGENES || !imagenes.every(esImagen)) return null;
  return { id: x.id, creado: x.creado, categoria: x.categoria, gravedad: x.gravedad, ...textos(x), contexto: limpiaContexto(x.contexto), imagenes: [...imagenes] };
}

// --- El archivo ---------------------------------------------------------------------------------------------------------

export const paquete = (reportes, ahora) => JSON.stringify({ schema: ESQUEMA, exportado: ahora, reportes });

const pesa = (r) => new TextEncoder().encode(JSON.stringify(r)).length + 1; // y su coma
const SOBRE = 200; // lo que rodea a los reportes en el archivo

/** Los reportes repartidos en archivos que `importa` sí acepta: ninguno pasa los dos topes. */
export function partes(reportes, tope = MAX_ARCHIVO, cuantos = MAX_REPORTES) {
  const out = [];
  let peso = Infinity;
  for (const r of reportes) {
    const p = pesa(r);
    if (peso + p > tope || out.at(-1).length >= cuantos) { out.push([]); peso = SOBRE; }
    out.at(-1).push(r);
    peso += p;
  }
  return out;
}

/** El contenido sin su número: dos copias del mismo reporte son el mismo aunque el número haya cambiado al importar. */
const huella = ({ id, ...resto }) => JSON.stringify(resto);

function deTexto(json) {
  let doc;
  try { doc = JSON.parse(json); } catch { throw new Error('El archivo no se puede leer: no es un archivo de reportes o está incompleto.'); }
  if (objeto(doc).schema !== ESQUEMA || !Array.isArray(doc.reportes)) throw new Error('El archivo no es de reportes del Observatorio.');
  if (doc.reportes.length > MAX_REPORTES) throw new Error(`El archivo trae más de ${MAX_REPORTES} reportes.`);
  return doc.reportes;
}

/**
 * Qué se agrega de un archivo. Nunca pisa un reporte de este navegador: si trae otro con el mismo número y distinto contenido,
 * entra con un número nuevo. → { nuevos, repetidos, malos }
 */
export function importa(json, propios, nuevoId = () => crypto.randomUUID()) {
  const ids = new Set(propios.map((r) => r.id)), vistos = new Set(propios.map(huella));
  const out = { nuevos: [], repetidos: 0, malos: 0 };
  for (const crudo of deTexto(json)) {
    const r = limpia(crudo);
    if (!r) { out.malos += 1; continue; }
    if (vistos.has(huella(r))) { out.repetidos += 1; continue; }
    if (ids.has(r.id)) r.id = nuevoId();
    ids.add(r.id);
    vistos.add(huella(r));
    out.nuevos.push(r);
  }
  return out;
}
