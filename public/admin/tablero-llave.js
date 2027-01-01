// La llave con que se cifran los indicadores del frente interno: crearla, leerla y su huella. La usan la consola, para crear una y comprobar la copia
// guardada sin enviarla, y el servidor (functions/_lib/tablero-cifrado.js).
//
// Texto: «tablero1_» y 32 bytes al azar en base64url. La huella sale de la llave y va en cada valor cifrado: así, si falta una, se puede decir cuál.
// De una huella no se vuelve a la llave: son 256 bits al azar.
const PREFIJO = 'tablero1_', BYTES = 32;
const FORMA = /^tablero1_([A-Za-z0-9_-]{43})$/;

const aB64url = (b) => btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const deB64url = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));

export const nuevaLlave = () => PREFIJO + aB64url(crypto.getRandomValues(new Uint8Array(BYTES)));

/** Los 32 bytes, o null si el texto no es una llave entera: cortada, con algo de más o de otra cosa. */
export function bytesDeLlave(texto) {
  const m = FORMA.exec(String(texto ?? '').trim());
  if (!m) return null;
  const b = deB64url(m[1]);
  return aB64url(b) === m[1] ? b : null; // los 2 bits que sobran en la última letra van en cero: dos textos distintos no son la misma llave
}

/** 12 cifras hexadecimales que nombran una llave sin decirla. */
export async function huellaDe(bytes) {
  const nombre = new TextEncoder().encode('tablero-cifrado/1:');
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', new Uint8Array([...nombre, ...bytes])));
  return [...d.slice(0, 6)].map((x) => x.toString(16).padStart(2, '0')).join('');
}
