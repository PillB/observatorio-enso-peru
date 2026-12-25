// Común a las consolas de lugares, documentos y analítica: pedir datos, decir qué falló en español y escribir fechas.

export const SIN_RED = 'Sin conexión. Revise la red y vuelva a intentar.';

/** Una respuesta en JSON. Si no es 2xx, un error con `status` y `data`; si no hubo respuesta, uno con `network`. */
export async function pide(url, init = {}) {
  let r;
  try {
    r = await fetch(url, { credentials: 'same-origin', cache: 'no-store', ...init });
  } catch {
    throw Object.assign(new Error(SIN_RED), { network: true, data: {} });
  }
  const data = await r.json().catch(() => ({})); // sin JSON: GitHub Pages u otro servidor sin la API
  if (!r.ok) throw Object.assign(new Error(data.error || `El servidor respondió ${r.status}. Vuelva a intentar.`), { status: r.status, data });
  return data;
}

/** Un texto y un botón para repetir lo que no salió: sin él, la página quedaba vacía. */
export function otraVez(el, texto, f) {
  const b = document.createElement('button');
  Object.assign(b, { type: 'button', className: 'btn btn-small', textContent: 'Vuelva a intentar' });
  b.addEventListener('click', f);
  el.replaceChildren(`${texto} `, b);
}

/** Por qué no abrió la consola. Solo sin API es otro sitio: un corte de red o de la base se intenta de nuevo. */
export function noAbrio(el, e, f) {
  if (e.network || e.status >= 500) otraVez(el, e.message, f);
  else el.textContent = 'La consola solo funciona en el sitio publicado en Cloudflare (no se encontró su API).';
}

/** «25 dic. 2026, 00:26», en hora de Lima y en 24 horas, como el tablero. */
export function fecha(iso) {
  const d = new Date(iso ?? '');
  return Number.isNaN(d.getTime()) ? (iso || '') : d.toLocaleString('es-PE', { dateStyle: 'medium', timeStyle: 'short', hourCycle: 'h23', timeZone: 'America/Lima' });
}

/** «20 dic. 2026» de un día «2026-12-20»; lo que no es un día queda como vino. */
export const dia = (d) => (/^\d{4}-\d\d-\d\d$/.test(d ?? '') ? new Date(`${d}T12:00:00Z`).toLocaleDateString('es-PE', { dateStyle: 'medium', timeZone: 'UTC' }) : (d || '—'));
