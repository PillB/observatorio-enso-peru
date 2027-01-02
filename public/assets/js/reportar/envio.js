// Mandar un reporte al servidor (functions/_lib/qa.js). El reporte ya está guardado en este navegador cuando se llama a esto: si
// algo falla no se pierde nada, y repetir el envío no lo duplica (el servidor reconoce su número).
import { hasBackend } from '../ab.js';

const API = new URL('../../../api/qa/', import.meta.url);
const ESPERA_MS = 20000;
const SIN_RED = 'No hubo conexión con el servidor.';

async function pide(ruta, op = {}) {
  let r;
  try { r = await fetch(new URL(ruta, API), { credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(ESPERA_MS), ...op }); } catch { throw Object.assign(new Error(SIN_RED), { status: 0 }); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || 'El servidor no respondió bien.'), { status: r.status });
  return data;
}

/**
 * Cómo se puede enviar ahora. `como`: { publico, usuario }, o null si no se puede (sin servidor, apagado o sin cuenta y cerrado al público).
 * `entrar`: no se puede solo porque falta entrar con una cuenta.
 */
export async function comoEnviar() {
  const no = { como: null, entrar: false };
  if (!hasBackend()) return no;
  try {
    const e = await pide('estado');
    if (!e.activo) return no;
    return e.cuenta || e.publico ? { como: { publico: !e.cuenta, usuario: e.cuenta?.usuario || '' }, entrar: false } : { como: null, entrar: true };
  } catch { return no; }
}

/** Ahí se entra con la cuenta, y si no tiene permiso para reportar lo dice. */
export const DONDE_ENTRAR = new URL('../../../admin/reportes.html', import.meta.url).href;

/** ¿Se le ofrece a cualquiera que visita el sitio? Si no se sabe, no. */
export const recibeDelPublico = async () => hasBackend() && pide('estado').then((e) => e.activo && e.publico, () => false);

const quien = (como) => (como.usuario ? { 'X-Tablero-Usuario': como.usuario } : {});

/** El texto y el contexto. → lo que se anota en este navegador: { id, n, usuario, recibido, aviso, faltan }, `faltan` son las imágenes. */
async function mandaTexto(r, como, trampa) {
  const { imagenes, ...cuerpo } = r;
  const d = await pide('reportes', { method: 'POST', headers: { 'Content-Type': 'application/json', ...quien(como) }, body: JSON.stringify(trampa ? { ...cuerpo, sitio_web: trampa } : cuerpo) });
  // Sin número no se guardó: el navegador llenó solo el campo escondido. Decir «enviado» sería falso.
  if (!d.n) throw Object.assign(new Error('El servidor no lo recibió. Recargue la página y vuelva a intentar.'), { status: 0 });
  return { id: r.id, n: d.n, usuario: como.usuario, recibido: d.recibido, aviso: d.aviso, faltan: como.publico ? [] : imagenes.map((_, i) => i) };
}

const bytes = (url) => Uint8Array.from(atob(url.slice(url.indexOf(',') + 1)), (c) => c.charCodeAt(0));

/** Las imágenes que faltan, de una en una y en crudo. Cada una que llega se anota. */
async function mandaImagenes(r, e, como, anota) {
  for (const i of [...e.faltan]) {
    const url = r.imagenes[i];
    await pide(`reportes/${e.n}/imagenes/${i}`, { method: 'POST', headers: { 'Content-Type': url.slice(5, url.indexOf(';')), ...quien(como) }, body: bytes(url) })
      .catch((x) => { if (x.status !== 410) throw x; e.borrada = true; }); // se borró del reporte: no va a entrar nunca, y no se ofrece otra vez
    e.faltan = e.faltan.filter((x) => x !== i);
    await anota(e);
  }
}

/** Manda lo que falte de un reporte. `antes`: lo anotado de un envío a medias. `anota(e)` guarda cada avance. Lanza con el motivo. */
export async function envia(r, como, { antes = null, trampa = '', anota }) {
  const e = antes || await mandaTexto(r, como, trampa);
  if (!antes) await anota(e);
  await mandaImagenes(r, e, como, anota);
  return e;
}

/** ¿Queda algo por mandar que se pueda mandar así? Las imágenes, solo con la misma cuenta que mandó el texto. */
export const porEnviar = (e, como) => Boolean(como) && (!e || (e.faltan.length > 0 && e.usuario === como.usuario));

// --- Lo que se le dice a la persona -------------------------------------------------------------------------------------

const DEL_CORREO = {
  true: ' Salió un correo a quienes revisan los reportes.',
  false: ' El correo de alerta no salió: avise también por otra vía a quien administra el sitio.',
};
const DEL_CORREO_PUBLICO = { true: DEL_CORREO.true, false: ' El correo de alerta no salió: lo verán cuando abran la lista de reportes.',
  despues: ' Todavía no salió un correo por el suyo: hace poco salió uno por otro reporte. Sale en una hora, más o menos.', manana: ' No salió un correo por el suyo: ya salieron los de hoy. Sale mañana.' };

export function dichoEnviado(e, como) {
  const correo = (como.publico ? DEL_CORREO_PUBLICO : DEL_CORREO)[e.aviso] || '';
  return como.publico ? `Gracias. Recibimos su reporte, número ${e.n}.${correo} No podemos responderle, porque no pedimos sus datos.` : `Enviado. Es el reporte número ${e.n}.${correo}${e.borrada ? ' Una imagen no se recibió, porque ya se borró de ese reporte.' : ''}`;
}

export const dichoFallo = (error, e) => (e
  ? `El texto llegó, con el número ${e.n}. Falta enviar ${e.faltan.length === 1 ? 'una imagen' : `${e.faltan.length} imágenes`}: ${error.message} Puede reintentar en «Mis reportes».`
  : `Sin enviar: ${error.message} Quedó guardado en este navegador. Puede reintentar en «Mis reportes».`);

const IMAGENES = ' Las imágenes se borran antes: 7 días después de cerrarlo, o a los 30 días.';
/** Los plazos son los de functions/_lib/qa-base.js. */
export const privacidad = (como) => [
  'Se envía lo que escribe y lo que está marcado arriba. No escriba nombres, correos, teléfonos ni documentos, suyos o de otra persona.',
  `Lo leen quienes revisan los reportes, para corregir el sitio. No se publica. El texto se borra 90 días después de cerrar el reporte, o a los 180 días si nadie lo cierra.${como.publico ? '' : IMAGENES}`,
  como.publico ? 'Para frenar abusos se cuenta cuántos reportes llegan de cada conexión. Se guarda un código que cambia cada día, no la dirección IP.' : `Se guarda con su usuario, ${como.usuario}.`,
];
