// La imagen de un reporte: capturar la pestaña o adjuntar un archivo. Siempre se vuelve a dibujar: así pesa poco y se van los
// datos ocultos de una foto (el lugar, el equipo). Se muestra con «data:»: la política del sitio no admite «blob:» en imágenes.
import { MAX_IMAGEN, pesoDe } from './reporte.js';

/** Chrome y Firefox en Android, y el iPhone hasta la 26, no lo ofrecen: ahí solo se adjunta. */
export const sePuedeCapturar = () => Boolean(navigator.mediaDevices?.getDisplayMedia);

/** De la mejor a la más chica: lado mayor y calidad. La primera que cabe. */
const INTENTOS = [[1600, 0.8], [1600, 0.6], [1280, 0.6], [960, 0.5], [640, 0.4]];

function dibuja(fuente, ancho, alto, [lado, calidad]) {
  const k = Math.min(1, lado / Math.max(ancho, alto));
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(ancho * k));
  c.height = Math.max(1, Math.round(alto * k));
  const g = c.getContext('2d');
  g.fillStyle = '#fff'; // una imagen con transparencia quedaría en negro al pasar a JPEG
  g.fillRect(0, 0, c.width, c.height);
  g.drawImage(fuente, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', calidad);
}

function achica(fuente, ancho, alto) {
  if (!ancho || !alto) throw new Error('La imagen llegó vacía.');
  for (const intento of INTENTOS) {
    const url = dibuja(fuente, ancho, alto, intento);
    if (url.startsWith('data:image/jpeg') && pesoDe(url) <= MAX_IMAGEN) return url;
  }
  throw new Error('La imagen pesa demasiado, aun reducida.');
}

export async function deArchivo(archivo) {
  if (!/^image\/(png|jpeg|webp)$/.test(archivo.type)) throw new Error('Solo se admiten imágenes PNG, JPEG o WebP.');
  if (archivo.size > 20 * 1024 * 1024) throw new Error('La imagen pesa más de 20 MB.');
  let mapa;
  try { mapa = await createImageBitmap(archivo); } catch { throw new Error('El archivo no es una imagen que se pueda abrir.'); }
  try { return achica(mapa, mapa.width, mapa.height); } finally { mapa.close(); }
}

const espera = (ms) => new Promise((ok) => { setTimeout(ok, ms); });

/** null si la persona canceló. Se deja de mirar la pantalla apenas se toma la imagen. */
export async function deLaPantalla() {
  let flujo;
  try { flujo = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false, preferCurrentTab: true }); } catch (e) {
    if (e.name === 'NotAllowedError' || e.name === 'AbortError') return null;
    throw new Error('Este navegador no pudo capturar. Puede adjuntar una imagen.');
  }
  try {
    const v = document.createElement('video');
    v.muted = true;
    v.srcObject = flujo;
    await v.play();
    await espera(350); // que se vaya el cuadro del navegador donde se eligió qué capturar
    return achica(v, v.videoWidth, v.videoHeight);
  } finally { flujo.getTracks().forEach((t) => t.stop()); }
}
