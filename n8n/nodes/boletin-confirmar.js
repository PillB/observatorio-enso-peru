// Correo de confirmación de la suscripción (o «ya está suscrito», o la prueba del diagnóstico), que pide el sitio
// (functions/_lib/boletin-subs.js) con el secreto compartido en X-Enso-Secret (lo comprueba el disparador).
//
// Del pedido se usan solo tres datos: a quién (``to``), qué correo (``tipo``) y la clave del enlace (``clave``). El asunto,
// el texto y la dirección del enlace están escritos aquí (functions/_lib/correo-corto.js), así este flujo no sirve para
// mandar otra cosa. Un asunto o un HTML que vengan en el pedido no se miran.
const cfg = $('Configuración').first().json;
// El pedido viene del disparador, no de la entrada: la entrada de este nodo es la salida de «Configuración».
const raw = $('Pedido del sitio').first().json.body || {};
const [to] = parseRecipients(raw.to);
const mail = siteMail(raw.tipo, raw.clave, String(cfg.site || '').replace(/\/?$/, '/'));
// El motivo (sin datos del pedido) queda en la ejecución de n8n, para saber qué arreglar.
const why = !to || String(raw.to).trim().toLowerCase() !== to ? 'destinatario («to») ausente, inválido o con más de una dirección'
  : !mail ? `tipo o clave ausentes o inválidos (campos: ${Object.keys(raw).slice(0, 8).join(', ').slice(0, 120)}). Si no trae «tipo», el sitio es anterior a este flujo` : '';
if (why) throw new Error(`Pedido de confirmación inválido: ${why}`);
// Tope propio, además del que lleva el sitio: Gmail deja mandar unos 500 correos al día, y con ellos salen los avisos.
const st = $getWorkflowStaticData('global');
const day = new Date().toISOString().slice(0, 10);
st.count = st.day === day ? (Number(st.count) || 0) + 1 : 1;
st.day = day;
if (st.count > (Number(cfg.max_dia) || 250)) throw new Error('Tope de correos de confirmación del día: no se manda. El boletín sigue saliendo.');
// Para el nodo Gmail: destinatario, asunto y HTML (el nombre del remitente sale de «Configuración»).
return [{ json: { to, bcc: '', subject: mail.subject, html: mail.html, senderName: cfg.sender_name || 'Observatorio ENSO Perú' } }];
