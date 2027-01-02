// Los indicadores del frente interno se guardan cifrados: quien abra la base o un respaldo no los lee.
//
// AES-256-GCM, con la llave en el secreto TABLERO_CIFRADO y nunca en la base. AES-256 resiste lo que se sabe de las computadoras cuánticas (NIST IR 8547,
// categoría 5): no hace falta otro algoritmo para lo guardado. Cada valor lleva su número de un solo uso, al azar; con una llave se puede cifrar
// 2^32 veces (NIST SP 800-38D, 8.3).
//
// `cuerpo` sigue siendo JSON: {"cif":1,"k":huella de la llave,"n":número de un solo uso,"c":cifrado}. La fila (parte, tipo, id, revisión, hora y autor) va
// atada al cifrado: un valor copiado a otra fila no abre. Se rellena de a 256 bytes para que el largo no diga la cifra.
//
// El secreto admite varias llaves separadas por espacios o comas. La primera cifra; las demás solo leen lo de antes.
// Nunca se adivina: sin la llave que toca, o con un valor cambiado, se dice cuál falta y no sale ningún número.

import { bytesDeLlave, huellaDe } from '../../public/admin/tablero-llave.js';

const CIFRADOS = new Set(['indicador']);
const INICIO = '{"cif":';
const BLOQUE = 256;
const MEMORIA = 600; // valores ya abiertos que se recuerdan: abrir 240 cuesta unos 4 ms, y el plan gratuito da 10 por solicitud
const enc = new TextEncoder(), dec = new TextDecoder();

export class FallaDeCifrado extends Error {
  /** `clase`: «llave-mal-escrita», «falta-llave» o «alterado». `cual`: la huella que falta o la fila que no abre; nunca un valor. */
  constructor(clase, cual = '') {
    super(clase);
    this.name = 'FallaDeCifrado';
    this.clase = clase;
    this.cual = cual;
  }
}

const aB64 = (b) => btoa(Array.from(new Uint8Array(b), (x) => String.fromCharCode(x)).join(''));
const deB64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
export const estaCifrado = (cuerpo) => cuerpo.startsWith(INICIO);

// --- Las llaves ------------------------------------------------------------------------------------------------------

async function unaLlave(texto, i) {
  const bytes = bytesDeLlave(texto);
  if (!bytes) throw new FallaDeCifrado('llave-mal-escrita', `número ${i + 1}`);
  return { huella: await huellaDe(bytes), clave: await crypto.subtle.importKey('raw', bytes, 'AES-GCM', false, ['encrypt', 'decrypt']), canal: await paraCanal(bytes) };
}

/** Otra llave que sale de la misma, para los boletos del canal (tablero-canal.js): ninguna de las dos sirve para lo de la otra. */
async function paraCanal(bytes) {
  const base = await crypto.subtle.importKey('raw', bytes, 'HKDF', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'HKDF', hash: 'SHA-256', salt: new Uint8Array(0), info: enc.encode('tablero-canal/1:boleto') }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

let puesto = { texto: null, llavero: null };
/** {activa, porHuella, canales, leidas}. Se recuerda ya resuelto y no como promesa: en Workers, esperar una promesa de otra solicitud puede no terminar nunca. */
export async function llavero(env) {
  const texto = String(env.TABLERO_CIFRADO ?? '').trim();
  if (puesto.texto === texto) return puesto.llavero;
  const llaves = await Promise.all(texto.split(/[\s,]+/).filter(Boolean).map(unaLlave));
  puesto = { texto, llavero: { activa: llaves[0] ?? null, porHuella: new Map(llaves.map((l) => [l.huella, l.clave])), canales: new Map(llaves.map((l) => [l.huella, l.canal])), leidas: new Map() } };
  return puesto.llavero;
}

// --- Un valor --------------------------------------------------------------------------------------------------------

const atadura = (demo, tipo, f) => JSON.stringify(['tablero-cifrado/1', Number(demo), tipo, f.id, f.rev, f.corte, f.autor]);

function relleno(texto) {
  const b = enc.encode(texto), entero = new Uint8Array(Math.ceil(b.length / BLOQUE) * BLOQUE).fill(32);
  entero.set(b);
  return entero;
}

async function sella({ huella, clave }, atado, texto) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const c = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: enc.encode(atado) }, clave, relleno(texto));
  return JSON.stringify({ cif: 1, k: huella, n: aB64(iv), c: aB64(c) });
}

function partes(cuerpo, f) {
  try {
    const { cif, k, n, c } = JSON.parse(cuerpo);
    if (cif === 1 && typeof k === 'string') return { k, iv: deB64(n), cifrado: deB64(c) };
  } catch { /* se dice abajo: lo guardado no tiene la forma que escribe este código */ }
  throw new FallaDeCifrado('alterado', `${f.id}, revisión ${f.rev}`);
}

async function abre(l, demo, tipo, f) {
  const atado = atadura(demo, tipo, f), nombre = `${atado}\n${f.cuerpo}`; // con la fila: el mismo cifrado en otra fila no sale de la memoria
  if (l.leidas.has(nombre)) return l.leidas.get(nombre);
  const { k, iv, cifrado } = partes(f.cuerpo, f), clave = l.porHuella.get(k);
  if (!clave) throw new FallaDeCifrado('falta-llave', k);
  let texto;
  try {
    texto = dec.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv, additionalData: enc.encode(atado) }, clave, cifrado)).trimEnd();
  } catch {
    throw new FallaDeCifrado('alterado', `${f.id}, revisión ${f.rev}`);
  }
  if (l.leidas.size >= MEMORIA) l.leidas.clear();
  l.leidas.set(nombre, texto);
  return texto;
}

// --- Las filas -------------------------------------------------------------------------------------------------------

/** Las filas con su `cuerpo` cifrado, listas para guardar. Sin llave puesta quedan como están: todavía no se cifra nada. */
export async function sellar(env, demo, tipo, filas) {
  const { activa } = CIFRADOS.has(tipo) ? await llavero(env) : { activa: null };
  if (!activa) return filas;
  return Promise.all(filas.map(async (f) => ({ ...f, cuerpo: await sella(activa, atadura(demo, tipo, f), f.cuerpo) })));
}

/** Las filas con su `cuerpo` a la vista. Lo que nunca se cifró pasa igual. Si una no abre, lanza FallaDeCifrado. */
export async function abrir(env, demo, tipo, filas) {
  if (!filas.some((f) => estaCifrado(f.cuerpo))) return filas;
  const l = await llavero(env);
  return Promise.all(filas.map(async (f) => (estaCifrado(f.cuerpo) ? { ...f, cuerpo: await abre(l, demo, tipo, f) } : f)));
}

/** Como `abrir`, pero una fila que no abre no se lleva a las demás: {filas, cerradas: [{id, rev, clase, cual}]}. */
export async function abrirLasQueSe(env, demo, tipo, filas) {
  const cerradas = [];
  const una = (f) => abrir(env, demo, tipo, [f]).catch((e) => {
    if (!(e instanceof FallaDeCifrado)) throw e;
    cerradas.push({ id: f.id, rev: f.rev, clase: e.clase, cual: e.cual });
    return [];
  });
  return { filas: (await Promise.all(filas.map(una))).flat(), cerradas };
}

/** La huella que dice un valor cifrado; null si está tan dañado que ni eso se lee. */
function huellaEn(cuerpo) {
  try { return JSON.parse(cuerpo).k ?? null; } catch { return null; }
}

/** Antes de escribir: con algo cifrado por una llave que no está, no se guarda nada. Si no, un secreto borrado o cambiado haría guardar sin cifrar, o
 * con una llave de la que nadie tiene copia. Uno dañado no impide guardar los demás. */
export async function exigeLlaves(env, filas) {
  const cifradas = filas.filter((f) => estaCifrado(f.cuerpo));
  if (!cifradas.length) return;
  const { activa, porHuella } = await llavero(env), huellas = cifradas.map((f) => huellaEn(f.cuerpo)).filter(Boolean);
  const falta = huellas.find((k) => !porHuella.has(k));
  if (falta || !activa) throw new FallaDeCifrado('falta-llave', falta ?? 'que cifró lo guardado');
}

const DICE = {
  'llave-mal-escrita': (x) => `La llave de los indicadores está mal escrita en Cloudflare (TABLERO_CIFRADO, ${x}). No se cambió nada.`,
  'falta-llave': (x) => `Falta la llave ${x} de los indicadores guardados. Hay que volver a ponerla en Cloudflare (TABLERO_CIFRADO). No se cambió nada.`,
  alterado: (x) => `Un valor guardado está dañado o alguien lo cambió en la base: ${x}. No se cambió nada.`,
};
export const diceFalla = ({ clase, cual }) => DICE[clase](cual);
