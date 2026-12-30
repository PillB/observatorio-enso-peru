// Recibir un reporte y sus capturas (docs/qa-reportes.md). Lo que llega se reduce a listas cerradas, las mismas de la ventana
// (public/assets/js/reportar/reporte.js): un campo que no está ahí no se guarda.

import { limpia, MAX_IMAGEN, MAX_IMAGENES } from '../../public/assets/js/reportar/reporte.js';
import { pideAviso } from './qa-avisos.js';
import { hecho, sinLugar } from './qa-base.js';
import { fail, json, nowIso, sha256 } from './sesion.js';

/** La base admite 500 MB. Se deja de recibir antes, para que quede lugar para clasificar y cerrar lo que ya está. */
const MAX_BASE = 450e6;
const MAX_CAPTURAS = 200e6;

const ENLACE = /https?:\/\/|www\./gi;
/** Con dos enlaces o más, o igual a otro, va al final de la lista. No se rechaza: puede ser verdad. */
const conEnlaces = (r) => (`${r.titulo} ${r.paso} ${r.esperado} ${r.pasos}`.match(ENLACE) || []).length > 1;

const TEXTOS = ['titulo', 'paso', 'esperado', 'pasos'];
const cuerpoDe = (r) => JSON.stringify({ ...Object.fromEntries(TEXTOS.map((k) => [k, r[k]])), contexto: r.contexto });
/** El mismo contenido sin importar mayúsculas ni espacios. */
const huellaDe = (r) => sha256(JSON.stringify([r.categoria, r.gravedad, r.titulo, r.paso, r.esperado, r.pasos].map((t) => t.toLowerCase().replace(/\s+/g, ' '))));

const respuesta = (f, aviso, status) => json({ n: f.n, id: f.id, recibido: f.recibido, aviso }, status);

/** El que ya se guardó con ese número. Lo mismo otra vez recibe la misma respuesta; con otro contenido, se rechaza y no pisa nada. */
function yaEstaba(f, cuerpo) {
  return f.cuerpo === cuerpo ? respuesta(f, null, 200) : fail(409, 'Ese número de reporte ya se usó con otro contenido. Guarde el suyo como uno nuevo.');
}

const elDe = (db, cuenta, id) => db.prepare("SELECT * FROM reportes WHERE COALESCE(cuenta, '') = ? AND id = ?").bind(cuenta || '', id).first();

async function guarda({ db, session }, r, cuerpo) {
  const huella = await huellaDe(r), ahora = nowIso(), cuenta = session?.username ?? null;
  const repetido = await db.prepare('SELECT 1 AS si FROM reportes WHERE huella = ? LIMIT 1').bind(huella).first();
  const { meta } = await db.prepare(`INSERT INTO reportes (id, cuenta, rev, recibido, abierto_en, estado, dudoso, categoria, gravedad, cuerpo, huella)
    VALUES (?, ?, 1, ?, ?, 'nuevo', ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING`)
    .bind(r.id, cuenta, ahora, ahora, repetido || conEnlaces(r) ? 1 : 0, r.categoria, r.gravedad, cuerpo, huella).run();
  return meta.changes > 0;
}

/** POST reportes. Sin cuenta, solo si está abierto al público (lo comprueba la ruta). */
export async function recibir(c) {
  const { db, env, body, session, ip } = c;
  if (body.sitio_web) return json({ n: null, id: String(body.id || ''), recibido: nowIso(), aviso: null }, 201); // un programa llenó el campo que nadie ve
  const r = limpia({ ...body, imagenes: [] });
  if (!r) return fail(400, 'Al reporte le falta algo o trae algo que no se admite. Recargue la página y vuelva a intentar.');
  const cuerpo = cuerpoDe(r), cuenta = session?.username ?? null;
  const antes = await elDe(db, cuenta, r.id);
  if (antes) return yaEstaba(antes, cuerpo);
  const no = await noEntra(db, env, { cuenta, ip });
  if (no) return no;
  const entro = await guarda(c, r, cuerpo);
  const f = await elDe(db, cuenta, r.id);
  if (!entro) return yaEstaba(f, cuerpo); // dos envíos a la vez del mismo reporte
  return respuesta(f, f.gravedad === 'dano' ? await pideAviso(env, f) : null, 201);
}

/** D1 dice cuánto pesa la base al escribir; esta escritura no toca ninguna fila. */
const llena = async (db) => (await db.prepare('DELETE FROM topes WHERE periodo < ?').bind('2').run()).meta.size_after > MAX_BASE;

async function noEntra(db, env, quien) {
  if (await llena(db)) return fail(507, 'No hay lugar para más reportes. El suyo sigue en este navegador.');
  const no = await sinLugar(db, env, quien);
  return no ? fail(429, no) : null;
}

// --- Capturas -----------------------------------------------------------------------------------------------------------

const FIRMAS = [['image/jpeg', (b) => b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff], ['image/webp', (b) => letras(b, 0) === 'RIFF' && letras(b, 8) === 'WEBP']];
const letras = (b, i) => String.fromCharCode(...b.subarray(i, i + 4));
/** El tipo se decide por los primeros bytes, no por lo que dice quien envía. */
const tipoDe = (b) => FIRMAS.find(([, es]) => es(b))?.[0] ?? null;

async function losBytes(request) {
  if (Number(request.headers.get('Content-Length') || 0) > MAX_IMAGEN) return null;
  const b = new Uint8Array(await request.arrayBuffer());
  return b.length > MAX_IMAGEN ? null : b;
}

const igual = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

const ABIERTO = "cuenta = ? AND pantalla IS NULL AND estado <> 'cerrado'";

/** Por qué ese reporte no recibe capturas, o null. Sin `cuerpo`, alguien borró lo que decía y sus capturas: no vuelven. */
async function noRecibe(db, n, cuenta) {
  const f = await db.prepare(`SELECT cuerpo IS NULL AS borrado FROM reportes WHERE n = ? AND ${ABIERTO}`).bind(n, cuenta).first();
  if (!f) return fail(404, 'No existe.');
  return f.borrado ? fail(410, 'Quien revisa los reportes borró lo que decía este. Ya no recibe imágenes.') : null;
}

/** POST reportes/<n>/imagenes/<i>: una captura en crudo, de quien envió el reporte y mientras nadie lo haya cerrado ni borrado. */
export async function recibirImagen({ db, request, session }, n, i) {
  const no = i < MAX_IMAGENES ? await noRecibe(db, n, session.username) : fail(404, 'No existe.');
  if (no) return no;
  const b = await losBytes(request);
  if (!b) return fail(413, 'La imagen pesa más de 300 KB.');
  const tipo = tipoDe(b);
  if (!tipo) return fail(415, 'Eso no es una imagen JPEG o WebP.');
  // Se mira otra vez al guardar: pudieron borrarlo o cerrarlo mientras la imagen subía.
  const { meta } = await db.prepare(`INSERT INTO reporte_imagenes (reporte, i, tipo, peso, bytes) SELECT n, ?, ?, ?, ? FROM reportes
    WHERE n = ? AND ${ABIERTO} AND cuerpo IS NOT NULL AND (SELECT COALESCE(SUM(peso), 0) FROM reporte_imagenes) + ? <= ? ON CONFLICT DO NOTHING`)
    .bind(i, tipo, b.length, b, n, session.username, b.length, MAX_CAPTURAS).run();
  if (meta.changes) {
    await hecho(db, { reporte: n, quien: session.username, que: 'captura', detalle: { i } }).run();
    return json({ ok: true }, 201);
  }
  const ya = await db.prepare('SELECT bytes FROM reporte_imagenes WHERE reporte = ? AND i = ?').bind(n, i).first();
  if (!ya) return await noRecibe(db, n, session.username) || fail(507, 'No hay lugar para más capturas. El texto del reporte sí se guardó.');
  return igual(new Uint8Array(ya.bytes), b) ? json({ ok: true }) : fail(409, 'Ya hay otra captura en ese lugar.');
}
