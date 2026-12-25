// Los lugares que una persona vigila en el mapa de tormentas. Se guardan solo en su navegador: este módulo no conoce
// ninguna dirección a la que mandarlos. Buscar tampoco pregunta a nadie: baja la lista del departamento y filtra aquí.

const CLAVE = 'tormentas-lugares/1';
export const MAXIMO = 500;
/** Cada uno tiene su fila en la tabla de aciertos (``UMBRALES`` en tools/tormentas_ajuste.py): no se ofrece uno sin decir cuánto acierta. */
export const UMBRALES = [10, 15, 20, 30, 40, 50];
export const MINUTOS = [60, 120, 180, 240];
const VACIO = { umbral: 20, minutos: 180, lugares: [] };

const numero = (v) => (typeof v === 'string' ? Number(v.trim().replace(',', '.') || NaN) : v);
const enPeru = (lat, lon) => lat >= -19 && lat <= 1 && lon >= -83 && lon <= -67.8;

/** Un lugar limpio, o null si no tiene nombre o su punto no cae en el mapa. Se quitan los signos con que una hoja de cálculo
 * empieza una fórmula: el nombre puede venir de OpenStreetMap, donde escribe cualquiera, y termina en un CSV. */
export function lugar({ nombre, lat, lon }) {
  const n = String(nombre ?? '').replace(/[\p{Cc}\p{Cf}]+/gu, ' ').replace(/^[=+\-@\s]+/, '').trim().slice(0, 80), a = numero(lat), o = numero(lon);
  return n && enPeru(a, o) ? { nombre: n, lat: Math.round(a * 1e4) / 1e4, lon: Math.round(o * 1e4) / 1e4 } : null;
}

/** Dos números en un solo texto, como los copia un mapa: «-5.19, -80.63» o «-5,19; -80,63». */
export function coordenadas(texto) {
  const t = texto.trim(), partes_ = /[;\s]/.test(t) ? t.split(/\s*;\s*|,?\s+/) : t.split(',');
  return partes_.length === 2 ? { lat: partes_[0], lon: partes_[1] } : { lat: NaN, lon: NaN };
}

const id = (l) => `${l.nombre}|${l.lat}|${l.lon}`;

/** Agrega sin repetir. Devuelve la lista nueva y cuántos entraron. */
export function agrega(lista, nuevos) {
  const hay = new Map(lista.map((l) => [id(l), l]));
  for (const l of nuevos) if (hay.size < MAXIMO && !hay.has(id(l))) hay.set(id(l), l);
  return { lugares: [...hay.values()], entraron: hay.size - lista.length };
}

const elegido = (v, lista, sino) => (lista.includes(v) ? v : sino);

/** El almacenamiento del navegador, o null: donde está prohibido, hasta nombrarlo lanza un error, y ver el mapa no lo necesita. */
function almacen() {
  try { return globalThis.localStorage; } catch { return null; }
}

/** Lo guardado, saneado: un valor que otra versión o una persona dejó mal no rompe la página. */
export function lee(caja = almacen()) {
  try {
    const d = JSON.parse(caja.getItem(CLAVE)) || {};
    return { umbral: elegido(d.umbral, UMBRALES, VACIO.umbral), minutos: elegido(d.minutos, MINUTOS, VACIO.minutos), lugares: (Array.isArray(d.lugares) ? d.lugares : []).map(lugar).filter(Boolean) };
  } catch {
    return structuredClone(VACIO);
  }
}

/** Devuelve si se pudo guardar: en modo privado o con el almacenamiento lleno, no. */
export function guarda(estado, caja = almacen()) {
  try {
    caja.setItem(CLAVE, JSON.stringify(estado));
    return true;
  } catch {
    return false;
  }
}

export function borraTodo(caja = almacen()) {
  try { caja.removeItem(CLAVE); } catch { /* sin almacenamiento no hay nada que borrar */ }
}

// --- Archivo CSV --------------------------------------------------------------------------------------------------

const campoCsv = (v) => (/[",;\r\n]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v);
export const aCsv = (lugares) => `nombre,latitud,longitud\n${lugares.map((l) => [campoCsv(l.nombre), l.lat, l.lon].join(',')).join('\n')}\n`;

function partes(linea, separador) {
  const salen = [];
  for (const [, comillas, simple] of linea.matchAll(new RegExp(`(?:^|${separador})(?:"((?:[^"]|"")*)"|([^${separador}]*))`, 'g'))) {
    salen.push(comillas === undefined ? simple : comillas.replaceAll('""', '"'));
  }
  return salen;
}

/** Lee «nombre, latitud, longitud» separados por coma, punto y coma o tabulador. Dice qué filas no sirvieron. */
export function deCsv(texto) {
  const lineas = texto.replace(/^\uFEFF/, '').split(/\r?\n/).map((l, i) => [i + 1, l]).filter(([, l]) => l.trim());
  const separador = ['\t', ';', ','].find((s) => lineas[0]?.[1].includes(s)) || ',';
  const buenos = [], malas = [];
  for (const [n, linea] of lineas) {
    const [nombre, lat, lon] = partes(linea, separador), l = lugar({ nombre, lat, lon });
    if (l) buenos.push(l);
    else if (n > 1 || Number.isFinite(numero(lat))) malas.push(n); // la primera sin números es el encabezado
  }
  return { buenos, malas };
}

// --- Buscar -------------------------------------------------------------------------------------------------------

export const llano = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

/** El archivo de un departamento (tools/lugares_osm.py), listo para buscar. */
export function prepara(doc) {
  if (doc?.schema !== 'lugares-osm/1') throw new Error(`lista de lugares desconocida: ${doc?.schema}`);
  return doc.lugares.split('\n').map((fila) => {
    const [nombre, tipo, distrito, lat, lon] = fila.split('\t');
    const d = doc.distritos[distrito], t = doc.tipos[tipo];
    return { nombre, tipo: t, distrito: d, lat: lat / 1e4, lon: lon / 1e4, busca: llano(`${nombre} ${t} ${d}`), empieza: llano(nombre) };
  });
}

/** Los lugares que contienen todas las palabras; primero los que empiezan como lo escrito. */
export function busca(lista, texto, tope = 20) {
  const palabras = llano(texto).split(/\s+/).filter(Boolean);
  if (palabras.join('').length < 3) return { total: 0, lugares: [] };
  const hay = lista.filter((l) => palabras.every((p) => l.busca.includes(p)));
  const puesto = (l) => (l.empieza.startsWith(palabras.join(' ')) ? 0 : palabras.every((p) => l.empieza.includes(p)) ? 1 : 2);
  return { total: hay.length, lugares: hay.sort((a, b) => puesto(a) - puesto(b) || a.nombre.length - b.nombre.length || a.nombre.localeCompare(b.nombre, 'es')).slice(0, tope) };
}
