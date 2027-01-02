// El canal: una segunda capa cifrada entre el navegador y el servidor del Tablero, por dentro de HTTPS. Un proxy de empresa que abre HTTPS y guarda lo que pasa
// no lee las cifras del frente interno, las contraseñas ni lo que se carga. Aquí está lo que comparten los dos lados.
//
// La llave sale de dos acuerdos a la vez, y hay que romper los dos: ML-KEM-768 (FIPS 203), que resiste a las computadoras cuánticas, y ECDH P-256. Se juntan con
// HKDF-SHA-256, atadas a todo lo que se dijo en el saludo (NIST SP 800-227, 4.6). Las del navegador son de un solo uso: se hacen en cada ingreso.
//
// Cada mensaje es número de un solo uso | AES-256-GCM, atado a su sentido y a su ruta: una respuesta no se hace pasar por otra. Lleva su largo adentro y se rellena
// de a 1024 bytes, para que el tamaño no diga la cifra.

const NOMBRE = 'tablero-canal/1', BLOQUE = 1024, NUMERO = 12, ETIQUETA = 16;
export const CABECERA = 'X-Tablero-Canal';
export const SELLADO = 'application/octet-stream';
/** Largos del saludo, en bytes: lo que manda el navegador y lo que contesta el servidor. */
export const LARGOS = { llaveKem: 1184, cifradoKem: 1088, punto: 65 };
const enc = new TextEncoder(), dec = new TextDecoder();

export class FallaDeCanal extends Error {
  constructor(dice, clase) {
    super(dice);
    this.name = 'FallaDeCanal';
    this.clase = clase;
  }
}

export const une = (...partes) => {
  const entero = new Uint8Array(partes.reduce((n, p) => n + p.length, 0));
  let van = 0;
  for (const p of partes) { entero.set(p, van); van += p.length; }
  return entero;
};

const TROZO = 0x8000; // fromCharCode recibe los bytes como argumentos, y hay un tope
export function aB64(bytes) {
  let s = '';
  for (let i = 0; i < bytes.length; i += TROZO) s += String.fromCharCode(...bytes.subarray(i, i + TROZO));
  return btoa(s);
}
/** Los bytes, o null si no es base64. */
export function deB64(texto) {
  try { return Uint8Array.from(atob(String(texto)), (c) => c.charCodeAt(0)); } catch { return null; }
}

export const CURVA = { name: 'ECDH', namedCurve: 'P-256' };
/** Los 32 bytes de la llave. `dicho`: todo el saludo, en orden, igual en los dos lados. */
export async function acuerda({ kem, suya, ajena, dicho }) {
  const punto = await crypto.subtle.importKey('raw', ajena, CURVA, false, []);
  const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: punto }, suya, 256));
  const junto = await crypto.subtle.importKey('raw', une(kem, ecdh), 'HKDF', false, ['deriveBits']);
  const salt = await crypto.subtle.digest('SHA-256', une(...dicho));
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info: enc.encode(NOMBRE) }, junto, 256));
}
/** Sin forma de sacarla: lo que se guarda en el navegador sirve ahí, y no se puede copiar como texto. */
export const aClave = (bytes) => crypto.subtle.importKey('raw', bytes, 'AES-GCM', false, ['encrypt', 'decrypt']);

/** A qué va atado un mensaje. `sentido`: «ida» o «vuelta». `parte`: cuando solo una parte de la respuesta va cifrada. */
export const atadura = (sentido, metodo, url, parte = '') => JSON.stringify([NOMBRE, sentido, metodo, url.pathname + url.search, parte]);

function empaca(datos) {
  const entero = new Uint8Array(Math.ceil((datos.length + 4) / BLOQUE) * BLOQUE);
  new DataView(entero.buffer).setUint32(0, datos.length);
  entero.set(datos, 4);
  return entero;
}

export async function sella(clave, atado, texto) {
  const iv = crypto.getRandomValues(new Uint8Array(NUMERO));
  return une(iv, new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: enc.encode(atado) }, clave, empaca(enc.encode(texto)))));
}

/** El texto. Si alguien cambió algo, o es de otra ruta o de otra llave, lanza FallaDeCanal. */
export async function abre(clave, atado, bytes) {
  if (!bytes || bytes.length < NUMERO + ETIQUETA + BLOQUE) throw new FallaDeCanal('El mensaje cifrado llegó cortado.', 'cortado');
  let b;
  try {
    b = new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes.subarray(0, NUMERO), additionalData: enc.encode(atado) }, clave, bytes.subarray(NUMERO)));
  } catch {
    throw new FallaDeCanal('El mensaje cifrado no abre: llegó cambiado, o es de otra sesión.', 'no-abre');
  }
  return dec.decode(b.subarray(4, 4 + new DataView(b.buffer).getUint32(0)));
}
