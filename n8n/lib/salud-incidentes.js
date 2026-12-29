// Candidatos a interrupción de la atención, falta de medicinas o producto defectuoso, en los índices públicos de la Contraloría y la
// SUSALUD. La DIGEMID no: su sitio rechaza la lectura automática, y a ENSO solo entra lo que de ahí baje una persona. Que un título coincida no acredita un incidente ni que siga vigente: todos salen «por revisar».
const COLUMNAS_INCIDENTES = ['fuente', 'fecha_publicacion', 'categoria', 'titulo', 'enlace', 'estado', 'detectado'];
const INDICES = [
  { fuente: 'Contraloría', url: 'https://www.gob.pe/institucion/contraloria/noticias' },
  { fuente: 'SUSALUD', url: 'https://www.gob.pe/institucion/susalud/noticias' },
];
const DESDE = '2026-01-01';
const ES_SALUD = /\b(?:hospital(?:es|ari\w*)?|clinicas?|(?:centro|puesto|establecimiento)s? de salud|postas? (?:medica|de salud)s?|farmac\w*|medicament\w*|ipress|uci|prevencion sanitaria)\b/;
/** Lo que puede faltar, con las palabras de python/enso/tablero/ext_contraloria.py. «Sin falta de medicinas» no es una falta. */
const QUE = '(?:medicamentos?|medicinas?|farmacos?|vacunas?|pruebas rapidas|reactivos|insumos)';
const FALTA = new RegExp(`desabastec|escasez|sin stock|sin ${QUE}|(?<!\\b(?:sin|no hay|no hubo|no hallo) )\\b(?:falta|carecen?|stock insuficiente)\\b[^.;]{0,60}\\b${QUE}\\b|control de farmacos|almacenamiento`);
const INDICIOS = [
  ['abastecimiento_medicinas', FALTA],
  ['interrupcion_atencion', /cerrad|cierre|clausur|suspend|suspension|interrump|paraliz|inoperativ/],
  ['calidad_insumos_equipos', /retiro|defect|falsific|subestandar|control de calidad|equipos viejos|mal estado|vencid/],
  ['infraestructura_servicios', /infraestructura|terreno|colapso|agua potable|oxigeno|residuos|desinfeccion|falla electrica/],
];
const ENTIDADES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
const caracter = (n) => (n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : '');
const legible = (t) => String(t ?? '').replace(/<[^>]*>/g, ' ').replace(/&#(\d+);/g, (_, n) => caracter(Number(n))).replace(/&#x([\da-f]+);/gi, (_, n) => caracter(parseInt(n, 16)))
  .replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_, e) => ENTIDADES[e]).replace(/\s+/g, ' ').trim();
const normal = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

function clasificar(titulo, contexto) {
  const texto = normal(`${titulo} ${contexto}`);
  return ES_SALUD.test(texto) ? INDICIOS.filter(([, patron]) => patron.test(texto)).map(([tipo]) => tipo) : [];
}

/** Las tarjetas del índice: título, enlace, fecha y el texto de su foto. */
function tarjetas(html, { url }) {
  const salen = new Map();
  for (const trozo of html.split('<li').slice(1)) {
    const m = /<h3[^>]*>[\s\S]*?<a\b[^>]*?href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/.exec(trozo);
    if (!m || !m[1].includes('/noticias/')) continue;
    const direccion = m[1].startsWith('/') ? `https://${url.split('/')[2]}${m[1]}` : m[1];
    if (!direccion.startsWith(`https://${url.split('/')[2]}/`)) continue;
    salen.set(direccion, { titulo: legible(m[2]).replace(/^[=+@\-\s]+/, ''), enlace: direccion, fecha: /<time[^>]*datetime="(\d{4}-\d{2}-\d{2})/.exec(trozo)?.[1] ?? '', contexto: legible(/<img[^>]*\balt="([^"]*)"/.exec(trozo)?.[1]) });
  }
  return [...salen.values()];
}

function sinPagina(codigo) {
  if (codigo === 200) return null;
  return { estado: [401, 403, 418, 429].includes(codigo) ? 'bloqueada' : 'caida', motivo: codigo ? `HTTP ${codigo}` : 'no respondió' };
}

/** {filas, estado}. Un bloqueo se anota y no se rodea; un índice sin tarjetas es un cambio de la página, no «sin novedades». */
function leerIndice(indice, respuesta, hoy) {
  const falla = sinPagina(respuesta?.statusCode);
  if (falla) return { filas: [], ...falla };
  const todas = tarjetas(String(respuesta.data ?? respuesta.body ?? ''), indice);
  if (!todas.length || todas.some((t) => !t.fecha)) return { filas: [], estado: 'cambio_de_formato', motivo: todas.length ? 'tarjetas sin fecha' : 'índice sin tarjetas reconocibles' };
  const filas = todas.filter((t) => t.fecha >= DESDE).flatMap((t) => clasificar(t.titulo, t.contexto).map((categoria) => ({
    fuente: indice.fuente, fecha_publicacion: t.fecha, categoria, titulo: t.titulo, enlace: t.enlace, estado: 'por revisar', detectado: hoy })));
  return { filas, estado: 'leida', motivo: '' };
}

/** Suma los nuevos y conserva lo publicado, con lo que alguien haya anotado en «estado». */
function unirIncidentes(previas, nuevas) {
  const clave = (f) => `${f.enlace}|${f.categoria}`;
  const vistas = new Set(previas.map(clave));
  return [...previas, ...nuevas.filter((f) => !vistas.has(clave(f)))].sort((a, b) => b.fecha_publicacion.localeCompare(a.fecha_publicacion) || a.enlace.localeCompare(b.enlace) || a.categoria.localeCompare(b.categoria));
}

// @export
if (typeof module !== 'undefined') module.exports = { COLUMNAS_INCIDENTES, INDICES, clasificar, tarjetas, leerIndice, unirIncidentes };
