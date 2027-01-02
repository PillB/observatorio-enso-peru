/* La puerta al Google Drive de la persona. Este archivo se pega en script.google.com y corre ahí, en su propia cuenta: el programa de la
 * computadora le manda cada paquete y ella lo guarda en la carpeta «Observatorio ENSO». Cómo se pone: docs/drive.md.
 *
 * Solo ve lo que ella misma creó (permiso drive.file): el resto del Drive no lo puede leer ni tocar. No borra ni pisa nada, nunca.
 * Aquí no hay ninguna clave, solo su huella: con este texto nadie puede entrar. La que escribe está en la computadora; la que solo lee es
 * para GitHub. Las pruebas corren este mismo archivo (python/tests/drive_google.mjs). */

var VERSION = 1;
var CARPETA = 'Observatorio ENSO';
var HUELLAS = { escribe: '__HUELLA_ESCRIBE__', lee: '__HUELLA_LEE__' };
var API = 'https://www.googleapis.com/drive/v3/files';
var SUBE = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=';
var CAMPOS = 'id,size,sha256Checksum,appProperties';
var ES_CARPETA = 'application/vnd.google-apps.folder';
var RUTA = /^[a-z]+(\/[A-Za-z0-9_.-]+)+$/;
var MAXIMO_RUTAS = 50;
var RECUERDA_S = 600;

var HACE = {
  prepara: { clave: 'escribe', hace: prepara_ },
  sube: { clave: 'escribe', hace: sube_ },
  estado: { clave: 'lee', hace: estado_ },
  mira: { clave: 'lee', hace: mira_ },
  lista: { clave: 'lee', hace: lista_ },
  baja: { clave: 'lee', hace: baja_ }
};

function doPost(e) {
  return dice_(atiende_(e));
}

/** Para quien abre la dirección en el navegador: que está puesta, y nada más. */
function doGet() {
  return dice_({ bien: true, puerta: 'Observatorio ENSO', version: VERSION });
}

function dice_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function atiende_(e) {
  try {
    var p = JSON.parse(e.postData.contents);
    var que = Object.prototype.hasOwnProperty.call(HACE, p.hace) ? HACE[p.hace] : falla_('pedido', 'no se conoce: ' + p.hace);
    entra_(p.clave, que.clave);
    var r = que.hace(p);
    r.bien = true;
    r.version = VERSION;
    return r;
  } catch (x) {
    return { bien: false, version: VERSION, codigo: x.codigo || 'error', dice: String(x.message || x).slice(0, 300) };
  }
}

function falla_(codigo, dice) {
  var x = new Error(dice);
  x.codigo = codigo;
  throw x;
}

/** La que escribe también puede leer. */
function entra_(clave, para) {
  var huella = typeof clave === 'string' ? sha256_(Utilities.newBlob(clave).getBytes()) : '';
  if (huella !== HUELLAS.escribe && !(para === 'lee' && huella === HUELLAS.lee)) falla_('clave', 'la clave no es la de esta puerta');
}

function sha256_(bytes) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, bytes).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
}

// --- Google Drive

function pide_(url, con) {
  con = con || {};
  con.headers = { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() };
  con.muteHttpExceptions = true;
  var r = UrlFetchApp.fetch(url, con);
  if (r.getResponseCode() !== 200) rechazo_(r);
  return r;
}

/** Lo que contestó Drive, con su propio motivo: el programa decide con él si espera o si avisa a la persona. */
function rechazo_(r) {
  var e = {};
  try { e = JSON.parse(r.getContentText()).error || {}; } catch (x) { /* una página en vez de JSON */ }
  var motivo = e.errors && e.errors[0] && e.errors[0].reason;
  falla_('drive-' + (motivo || r.getResponseCode()), 'Drive respondió ' + r.getResponseCode() + ': ' + (e.message || 'sin explicación'));
}

function json_(r) {
  return JSON.parse(r.getContentText());
}

function busca_(que, campos, pagina) {
  return json_(pide_(API + '?spaces=drive&pageSize=1000&orderBy=createdTime&fields=' + encodeURIComponent('nextPageToken,files(' + campos + ')') +
    (pagina ? '&pageToken=' + encodeURIComponent(pagina) : '') + '&q=' + encodeURIComponent(que + ' and trashed = false')));
}

/** Todas las páginas: Drive puede dar una vacía y decir que sigue, y quedarse en ella haría creer que no hay nada. */
function todos_(que, campos) {
  var salen = [];
  var r = {};
  do {
    r = busca_(que, campos, r.nextPageToken);
    salen = salen.concat(r.files);
  } while (r.nextPageToken);
  return salen;
}

function marca_(clave, valor) {
  return "appProperties has { key='" + clave + "' and value='" + valor + "' }";
}

function crea_(nombre, madre, marcas) {
  var de = { name: nombre, mimeType: ES_CARPETA, appProperties: marcas };
  if (madre) de.parents = [madre];
  return json_(pide_(API + '?fields=id', { method: 'post', contentType: 'application/json', payload: JSON.stringify(de) })).id;
}

/** La más vieja: si dos pedidos a la vez crearon dos, siempre gana la misma. */
function primera_(que) {
  var hay = todos_(que, 'id');
  return hay.length ? hay[0].id : null;
}

function raiz_() {
  return primera_(marca_('enso', 'raiz'));
}

/** Se busca por su marca y no por su nombre: la persona la puede mover o llamar de otra forma. Se recuerda un rato, porque a una
 * carpeta recién creada la búsqueda de Drive puede tardar en encontrarla, y se crearía otra. */
function carpeta_(raiz, ruta) {
  var memoria = CacheService.getScriptCache();
  return ruta.split('/').slice(0, -1).reduce(function (madre, nombre, i, partes) {
    var cual = partes.slice(0, i + 1).join('/');
    var id = memoria.get(raiz + cual) || primera_(marca_('ensoCarpeta', cual)) || crea_(nombre, madre, { ensoCarpeta: cual });
    memoria.put(raiz + cual, id, RECUERDA_S);
    return id;
  }, raiz);
}

/** La carpeta elegida, por su número: buscarla puede no encontrar una recién creada. */
function esta_(p) {
  var de = {};
  try {
    de = json_(pide_(API + '/' + id_(p.carpeta) + '?fields=trashed,appProperties'));
  } catch (x) {
    if (x.codigo !== 'drive-notFound') throw x;
  }
  if (de.trashed !== false || !de.appProperties || de.appProperties.enso !== 'raiz') falla_('carpeta', 'la carpeta elegida ya no está en Drive, o está en la papelera');
  return p.carpeta;
}

function id_(id) {
  return /^[\w-]{10,100}$/.test(id) ? id : falla_('pedido', 'el número no es válido');
}

function ruta_(ruta) {
  return RUTA.test(ruta) && ruta.length <= 100 && ruta.indexOf('..') < 0 ? ruta : falla_('pedido', 'la ruta no es válida');
}

function ficha_(f) {
  return { id: f.id, ruta: f.appProperties.ensoRuta, bytes: Number(f.size), sha256: f.sha256Checksum || null };
}

function los_de_(ruta) {
  return todos_(marca_('ensoRuta', ruta_(ruta)), CAMPOS).map(ficha_);
}

// --- lo que se le puede pedir

function con_turno_(hace) {
  var turno = LockService.getScriptLock();
  if (!turno.tryLock(30000)) falla_('ocupada', 'otro pedido no terminó en 30 segundos');
  try { return hace(); } finally { turno.releaseLock(); }
}

function prepara_() {
  return estado_({ carpeta: con_turno_(function () { return raiz_() || crea_(CARPETA, null, { enso: 'raiz' }); }) });
}

function estado_(p) {
  var carpeta = esta_({ carpeta: p.carpeta || raiz_() || falla_('carpeta', 'todavía no hay carpeta') });
  var q = json_(pide_('https://www.googleapis.com/drive/v3/about?fields=storageQuota')).storageQuota;
  return { carpeta: carpeta, limite: q.limit ? Number(q.limit) : null, usado: Number(q.usage) };
}

function sube_(p) {
  var bytes = Utilities.base64Decode(p.datos);
  if (sha256_(bytes) !== p.sha256) falla_('llego-mal', 'lo que llegó no es lo que se mandó');
  return con_turno_(function () {
    var raiz = esta_(p);
    var hay = los_de_(p.ruta);
    var igual = hay.filter(function (f) { return f.sha256 === p.sha256; })[0];
    if (igual) return { archivo: igual };
    if (hay.length) falla_('otro', 'con ese nombre ya hay otro archivo distinto');
    return { archivo: guarda_(p, bytes, carpeta_(raiz, p.ruta)) };
  });
}

function guarda_(p, bytes, madre) {
  var borde = 'enso-' + Utilities.getUuid();
  var que = { name: p.ruta.split('/').pop(), parents: [madre], mimeType: 'application/octet-stream', appProperties: { ensoRuta: p.ruta } };
  var antes = '--' + borde + '\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n' + JSON.stringify(que) + '\r\n--' + borde +
    '\r\nContent-Type: application/octet-stream\r\n\r\n';
  var cuerpo = Utilities.newBlob(antes).getBytes().concat(bytes, Utilities.newBlob('\r\n--' + borde + '--').getBytes());
  return ficha_(json_(pide_(SUBE + CAMPOS, { method: 'post', contentType: 'multipart/related; boundary=' + borde, payload: cuerpo })));
}

/** Lo que Drive dice ahora de esos archivos, con la huella que calcula él. */
function mira_(p) {
  esta_(p);
  if (!Array.isArray(p.rutas) || p.rutas.length > MAXIMO_RUTAS) falla_('pedido', 'hasta ' + MAXIMO_RUTAS + ' rutas');
  return { archivos: p.rutas.reduce(function (van, ruta) { return van.concat(los_de_(ruta)); }, []) };
}

function lista_(p) {
  esta_(p);
  var r = busca_("mimeType != '" + ES_CARPETA + "'", CAMPOS, p.sigue);
  return { archivos: r.files.filter(function (f) { return f.appProperties && f.appProperties.ensoRuta; }).map(ficha_), sigue: r.nextPageToken || null };
}

function baja_(p) {
  esta_(p);
  return { datos: Utilities.base64Encode(pide_(API + '/' + id_(p.id) + '?alt=media').getContent()) };
}
