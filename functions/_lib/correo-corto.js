// Los correos que el sitio pide de a uno: confirmar la suscripción, «ya está suscrito» y la prueba del diagnóstico. El
// texto vive aquí y no en cada pedido: quien los manda (n8n con Gmail, o el sitio con Resend) recibe solo el tipo y la
// clave del enlace. n8n/build.mjs copia este archivo en el nodo «Armar correo», sin las palabras «export»: no puede
// importar nada ni usar lo que n8n no tiene (URL, TextEncoder, Buffer).

const escapeHtml = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const MAIL_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";

/** Correo corto de una sola columna (confirmación o «ya está suscrito»), con versión de texto. */
export function shortMail({ title, lead, button, href, note, head = 'Boletín de eventos El Niño · Perú' }) {
  const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><title>${escapeHtml(title)}</title></head>
<body style="margin:0;padding:0;background-color:#f2f4f6"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#f2f4f6"><tr><td align="center" style="padding:16px 8px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#ffffff" style="max-width:520px;background-color:#ffffff;border-radius:8px">
<tr><td bgcolor="#0b4f71" style="background-color:#0b4f71;padding:14px 20px;border-radius:8px 8px 0 0;font:700 18px/1.3 ${MAIL_FONT};color:#ffffff">${escapeHtml(head)}</td></tr>
<tr><td style="padding:18px 20px;font:15px/1.5 ${MAIL_FONT};color:#1f1f1f"><h1 style="font:700 19px/1.3 ${MAIL_FONT};margin:0 0 10px;color:#1f1f1f">${escapeHtml(title)}</h1><p style="margin:0 0 16px">${escapeHtml(lead)}</p>
<table role="presentation" cellspacing="0" cellpadding="0"><tr><td bgcolor="#0b4f71" style="border-radius:6px;background-color:#0b4f71"><a href="${escapeHtml(href)}" style="display:inline-block;padding:12px 18px;font:700 15px ${MAIL_FONT};color:#ffffff;text-decoration:none">${escapeHtml(button)}</a></td></tr></table>
<p style="margin:16px 0 0;font:13px/1.5 ${MAIL_FONT};color:#4a5560">Si el botón no funciona, copie este enlace en el navegador:<br><a href="${escapeHtml(href)}" style="color:#0b4f71;word-break:break-all">${escapeHtml(href)}</a></p>
<p style="margin:12px 0 0;font:13px/1.5 ${MAIL_FONT};color:#4a5560">${escapeHtml(note)}</p></td></tr></table></td></tr></table></body></html>`;
  const text = `${title}\n\n${lead}\n\n${button}: ${href}\n\n${note}\n\nObservatorio ENSO Perú`;
  return { html, text };
}

const LINK_KEY = /^[0-9a-f]{32}[A-Za-z0-9_-]{43}$/;

/** tipo → asunto, textos y a qué parte del boletín lleva el botón (``link``: con la clave; sin él, al boletín; ``path``: a otra página). */
const SITE_MAILS = {
  confirmar: {
    subject: 'Confirme su suscripción al Boletín El Niño · Perú', link: 'confirmar',
    title: 'Confirme su suscripción', button: 'Confirmar mi suscripción',
    lead: 'Recibimos un pedido para mandar el Boletín de eventos El Niño a esta dirección. Para empezar a recibirlo, confírmelo.',
    note: 'Si no lo pidió, ignore este correo: no recibirá nada y la dirección se borra en 7 días.',
  },
  activa: {
    subject: 'Ya está suscrito al Boletín El Niño · Perú', link: 'preferencias',
    title: 'Ya está suscrito', button: 'Ver mis preferencias',
    lead: 'Alguien (quizá usted) pidió suscribir esta dirección al boletín, y ya lo estaba. No cambió nada. Si quiere cambiar la frecuencia o los departamentos, use este enlace.',
    note: 'Si no fue usted, ignore este correo.',
  },
  prueba: {
    subject: 'Prueba del Boletín El Niño · Perú', link: '',
    title: 'Prueba del boletín', button: 'Ir al boletín',
    lead: 'Este es un correo de prueba del diagnóstico de la suscripción. Si le llegó, la vía de correo funciona.',
    note: 'Lo pidió quien administra el sitio desde el diagnóstico.',
  },
  // Los reportes de problemas (qa-avisos.js). Nunca llevan lo que escribió la persona: para leerlo hay que entrar a la consola.
  'reporte-dano': {
    subject: 'Un reporte del Observatorio puede hacer daño', path: 'admin/reportes.html', head: 'Observatorio ENSO Perú · reportes',
    title: 'Hay un reporte que puede hacer daño', button: 'Ver los reportes',
    lead: 'Alguien reportó un problema que marcó como «puede hacer daño», por ejemplo un aviso oficial con otro nivel. Nadie lo ha revisado todavía.',
    note: 'Está arriba de todo en la consola. Se avisa otra vez si nadie lo mueve de «Nuevo».',
  },
  'reporte-espera': {
    subject: 'Reportes del Observatorio esperan desde ayer', path: 'admin/reportes.html', head: 'Observatorio ENSO Perú · reportes',
    title: 'Hay reportes sin revisar', button: 'Ver los reportes',
    lead: 'Al menos un reporte del público lleva más de 24 horas en «Nuevo».',
    note: 'Este aviso sale una vez al día, mientras haya reportes sin revisar.',
  },
};

/** {subject, html, text} de un correo del sitio, o null si el tipo no existe o la clave no tiene la forma de una. */
export function siteMail(kind, key, site) {
  const m = Object.prototype.hasOwnProperty.call(SITE_MAILS, kind) ? SITE_MAILS[kind] : null;
  if (!m || (m.link && !LINK_KEY.test(String(key || '')))) return null;
  return { subject: m.subject, ...shortMail({ ...m, href: `${site}${m.path || `#/boletin${m.link ? `?${m.link}=${key}` : ''}`}` }) };
}
