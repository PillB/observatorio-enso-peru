// Leer los reportes: la lista, uno, sus capturas, los conteos y las descargas. Todo pasa por `visibles` (qa-base.js).

import { elReporte, esSupervisor, hecho, visibles } from './qa-base.js';
import { laPrueba } from './qa-pruebas.js';
import { fail, json } from './sesion.js';
import { celda } from './tablero-registros.js';
import { IDS_ESTADOS } from '../../public/admin/reportes-estados.js';

/** Una respuesta que no es JSON, con las mismas cabeceras de seguridad. Se cambian con `set`: sumarlas a un objeto deja dos tipos. */
function archivo(cuerpo, tipo, como) {
  const { headers } = json({});
  headers.set('Content-Type', tipo);
  headers.set('Content-Disposition', como);
  return new Response(cuerpo, { headers });
}

export const noExiste = () => fail(404, 'No existe ese reporte.');
const POR_PARTE = 50;
const MAX_DESCARGA = 2000;

const BORRADO = { titulo: '(texto borrado)', paso: '', esperado: '', pasos: '', contexto: { filtros: {}, ventana: {} } };

/** Quién lo envió: el usuario, solo para quien clasifica. A quien prueba se le dice «yo» u «otra persona», también en la respuesta. */
function deQuien(f, s) {
  const mio = f.cuenta === s.username;
  return { mio, publico: f.cuenta === null, ...(esSupervisor(s) ? { cuenta: f.cuenta } : {}) };
}

export function aReporte(f, s) {
  return {
    n: f.n, rev: f.rev, recibido: f.recibido, estado: f.estado, motivo: f.motivo, cerradoEn: f.cerrado_en, categoria: f.categoria, gravedad: f.gravedad,
    arreglo: f.arreglo ? JSON.parse(f.arreglo) : null, dudoso: f.dudoso === 1, borrado: f.cuerpo === null, ...deQuien(f, s), ...(f.cuerpo === null ? BORRADO : JSON.parse(f.cuerpo)),
  };
}

/** Lo que espera que esta cuenta lo pruebe: en «por probar» y sin una prueba suya que valga en esta vuelta. */
const COLA = `r.estado = 'por_probar' AND NOT EXISTS (SELECT 1 FROM reporte_hechos p WHERE p.reporte = r.n AND p.que = 'prueba' AND p.quien = ?
  AND json_extract(p.detalle, '$.vale') = 1 AND json_extract(p.detalle, '$.vuelta') = json_extract(r.arreglo, '$.vuelta'))`;

/** La parte de la búsqueda que piden los filtros. Un estado que no existe no encuentra nada, en vez de mostrar todo. */
function filtros(p, s) {
  const sql = [], args = [];
  if (p.get('cola')) { sql.push(COLA); args.push(s.username); }
  const estado = p.get('estado'), q = (p.get('q') || '').trim().slice(0, 80);
  if (estado) { sql.push('r.estado = ?'); args.push(IDS_ESTADOS.includes(estado) ? estado : ''); }
  if (q) { sql.push("instr(lower(COALESCE(r.cuerpo, '')), lower(?)) > 0"); args.push(JSON.stringify(q).slice(1, -1)); }
  return { sql: sql.map((x) => ` AND ${x}`).join(''), args };
}

/** Primero lo que puede hacer daño y nadie miró; al final, lo que parece repetido o publicidad. */
const ORDEN = "(r.estado = 'nuevo' AND r.gravedad = 'dano') DESC, r.dudoso, r.n DESC";

async function busca(db, s, p, cuantos, salta = 0) {
  const v = visibles(s), f = filtros(p, s);
  return (await db.prepare(`SELECT r.* FROM reportes r WHERE ${v.sql}${f.sql} ORDER BY ${ORDEN} LIMIT ? OFFSET ?`).bind(...v.args, ...f.args, cuantos, salta).all()).results;
}

export async function listar({ db, url, session }) {
  const salta = Math.min(1e5, Math.max(0, Math.trunc(Number(url.searchParams.get('desde'))) || 0));
  const hay = await busca(db, session, url.searchParams, POR_PARTE + 1, salta);
  return json({ reportes: hay.slice(0, POR_PARTE).map((f) => aReporte(f, session)), sigue: hay.length > POR_PARTE ? salta + POR_PARTE : null });
}

const haceDias = (d) => new Date(Date.now() - d * 864e5).toISOString().replace(/\.\d{3}Z$/, 'Z');

/** Cuántos hay en cada estado, cuántos esperan una prueba de esta cuenta, desde cuándo espera el más antiguo del público y cuántos se borrarán sin cerrar. */
export async function conteos({ db, session }) {
  const v = visibles(session);
  const [porEstado, espera, cola, vencen] = await db.batch([
    db.prepare(`SELECT r.estado, COUNT(*) AS n FROM reportes r WHERE ${v.sql} GROUP BY r.estado`).bind(...v.args),
    db.prepare(`SELECT COUNT(*) AS n, MIN(r.recibido) AS desde FROM reportes r WHERE ${v.sql} AND r.estado = 'nuevo' AND r.cuenta IS NULL`).bind(...v.args),
    db.prepare(`SELECT COUNT(*) AS n FROM reportes r WHERE ${v.sql} AND ${COLA}`).bind(...v.args, session.username),
    db.prepare(`SELECT COUNT(*) AS n FROM reportes r WHERE ${v.sql} AND r.cerrado_en IS NULL AND r.abierto_en <= ?`).bind(...v.args, haceDias(150)),
  ]);
  const soloSupervisa = esSupervisor(session) ? { delPublico: espera.results[0], porVencer: vencen.results[0].n } : { delPublico: null, porVencer: null };
  return json({ estados: Object.fromEntries(IDS_ESTADOS.map((e) => [e, porEstado.results.find((x) => x.estado === e)?.n ?? 0])), cola: cola.results[0].n, ...soloSupervisa });
}

/** «Duplicado de»: el número solo si la cuenta puede ver ese otro. Si no, se dice que lo es y nada más. */
async function duplicado(db, s, n) {
  if (n === null) return null;
  const otro = await elReporte(db, s, n);
  return otro ? { n: otro.n, titulo: aReporte(otro, s).titulo } : { oculto: true };
}

const puedeVerCapturas = (f, s) => esSupervisor(s) || f.cuenta === s.username;

/** Los hechos: enteros para quien clasifica. A quien prueba, los cambios de estado y las pruebas, sin nombres ni notas de otros. */
const SIN_NOMBRES = { estado: (x) => ({ en: x.en, que: x.que, detalle: { a: x.detalle.a } }), prueba: laPrueba };
async function historia(db, s, n) {
  const { results } = await db.prepare('SELECT en, quien, que, detalle FROM reporte_hechos WHERE reporte = ? ORDER BY h').bind(n).all();
  const todo = results.map((x) => ({ ...x, detalle: JSON.parse(x.detalle ?? 'null') }));
  return esSupervisor(s) ? todo : todo.filter((x) => Object.hasOwn(SIN_NOMBRES, x.que)).map((x) => SIN_NOMBRES[x.que](x, s));
}

export async function ver({ db, session }, n) {
  const f = await elReporte(db, session, n);
  if (!f) return noExiste();
  const [imagenes, hechos, de] = await Promise.all([
    puedeVerCapturas(f, session) ? db.prepare('SELECT i FROM reporte_imagenes WHERE reporte = ? ORDER BY i').bind(n).all() : { results: [] },
    historia(db, session, n), duplicado(db, session, f.duplicado_de),
  ]);
  return json({ ...aReporte(f, session), imagenes: imagenes.results.map((x) => x.i), hechos, duplicadoDe: de });
}

/** Una captura. `json()` pone nosniff y una política que no deja ejecutar nada; el tipo es el que se comprobó al recibirla. */
export async function verImagen({ db, session }, n, i) {
  const f = await elReporte(db, session, n);
  const img = f && puedeVerCapturas(f, session) ? await db.prepare('SELECT tipo, bytes FROM reporte_imagenes WHERE reporte = ? AND i = ?').bind(n, i).first() : null;
  if (!img) return noExiste();
  return archivo(new Uint8Array(img.bytes), img.tipo, 'inline; filename="captura"');
}

const COLUMNAS = [
  ['numero', (r) => r.n], ['recibido (UTC)', (r) => r.recibido], ['estado', (r) => r.estado], ['motivo', (r) => r.motivo], ['categoria', (r) => r.categoria], ['gravedad', (r) => r.gravedad],
  ['de', (r) => (r.publico ? 'publico' : r.cuenta)], ['titulo', (r) => r.titulo], ['que paso', (r) => r.paso], ['esperaba', (r) => r.esperado], ['como repetirlo', (r) => r.pasos],
  ['pestana', (r) => r.contexto.vista || 'resumen'], ['elemento', (r) => r.contexto.elemento], ['equipo', (r) => r.contexto.equipo], ['datos publicados', (r) => r.contexto.publicada], ['version', (r) => r.contexto.codigo],
];
const aCsv = (l) => `\ufeff${[COLUMNAS.map(([t]) => t).join(','), ...l.map((r) => COLUMNAS.map(([, v]) => celda(v(r))).join(','))].join('\r\n')}\r\n`;

const FORMAS = { csv: ['text/csv; charset=utf-8', aCsv], json: ['application/json; charset=utf-8', (l) => JSON.stringify({ reportes: l }, null, 1)] };

/** Lo que se ve con esos filtros, en un archivo y sin capturas. Queda anotado quién lo bajó. */
export async function descargar({ db, url, session }) {
  const forma = url.searchParams.get('forma');
  if (!Object.hasOwn(FORMAS, forma)) return fail(400, 'Elija CSV o JSON.');
  const l = (await busca(db, session, url.searchParams, MAX_DESCARGA)).map((f) => aReporte(f, session));
  await hecho(db, { quien: session.username, que: 'descarga', detalle: { forma, cuantos: l.length } }).run();
  const [tipo, haz] = FORMAS[forma];
  return archivo(haz(l), tipo, `attachment; filename="reportes.${forma}"`);
}
