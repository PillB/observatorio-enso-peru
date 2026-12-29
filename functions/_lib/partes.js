// Las URL de siempre de los archivos que se publican en partes (python/enso/partes.py): /data/news/items.jsonl,
// /data/news/items.csv y /data/news/eventos-noticias.csv.
//
// Cloudflare Pages no sirve un archivo estático de más de 25 MiB, y el histórico de noticias crecía ~0,5 MiB por día
// (20,6 MiB el 30 de noviembre de 2026). El pipeline los publica en partes de hasta 10 MiB con un índice,
// /data/news/partes.json; esta función une las partes en orden y las sirve en la URL de antes, como un solo archivo,
// para que los enlaces, las planillas y los scripts que la usan sigan funcionando. Un CSV lleva su encabezado en cada
// parte (así cada una se abre sola): aquí se omite el de la segunda en adelante.
//
// Se transmite parte por parte (no se arma en memoria): el límite de 25 MiB es de los archivos estáticos, no de la
// respuesta de una función, y la CPU que usa es la de copiar bytes. Cada parte se compara con el tamaño del índice;
// si una falta o no coincide (un despliegue a medias), la respuesta se corta con error en vez de terminar «bien» con
// un histórico más corto.

export const FILES = {
  'items.jsonl': { header: false, type: 'application/x-ndjson; charset=utf-8' },
  'items.csv': { header: true, type: 'text/csv; charset=utf-8' },
  'eventos-noticias.csv': { header: true, type: 'text/csv; charset=utf-8' },
};
export const INDEX = '/data/news/partes.json';

async function readIndex(assets, origin) {
  const r = await assets.fetch(new Request(new URL(INDEX, origin)));
  if (!r.ok) return { status: r.status === 404 ? 404 : 503 };
  try {
    return { index: await r.json() };
  } catch {
    return { status: 503 };
  }
}

// Copia el cuerpo de una parte; con ``skipHeader`` omite todo hasta el primer salto de línea. Devuelve los bytes
// leídos del cuerpo (con el encabezado), para compararlos con el índice.
async function pump(body, writer, skipHeader) {
  const reader = body.getReader();
  let total = 0;
  let skipping = skipHeader;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return total;
    total += value.byteLength;
    let chunk = value;
    if (skipping) {
      const nl = chunk.indexOf(10);
      if (nl < 0) continue;
      skipping = false;
      chunk = chunk.subarray(nl + 1);
    }
    if (chunk.byteLength) await writer.write(chunk);
  }
}

async function stream(parts, header, assets, origin, writer) {
  for (const [i, p] of parts.entries()) {
    const r = await assets.fetch(new Request(new URL(`/data/${p.path}`, origin)));
    if (!r.ok || !r.body) throw new Error(`parte ${p.path}: HTTP ${r.status}`);
    const n = await pump(r.body, writer, header && i > 0);
    if (n !== p.bytes) throw new Error(`parte ${p.path}: ${n} bytes, el índice dice ${p.bytes}`);
  }
}

function refuse(request, file) {
  if (!file) return new Response('No existe', { status: 404 });
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Método no permitido', { status: 405, headers: { Allow: 'GET, HEAD' } });
  }
  return null;
}

function missing(status, name) {
  const why = status === 503 ? 'no se pudo leer el índice de partes' : `la publicación no trae news/${name}`;
  return new Response(why, { status: status === 503 ? 503 : 404, headers: { 'Cache-Control': 'no-store' } });
}

function headersFor(file, parts, index) {
  const h = { 'Content-Type': file.type, 'Cache-Control': 'public, max-age=300', 'X-Robots-Tag': 'noindex', 'X-Partes': String(parts.length) };
  if (index.publicationId) h['X-Publicacion'] = index.publicationId;
  return h;
}

export async function serve(request, env, name, waitUntil = (p) => p) {
  const file = FILES[name];
  const refused = refuse(request, file);
  if (refused) return refused;
  const origin = new URL(request.url).origin;
  const { index, status } = await readIndex(env.ASSETS, origin);
  const parts = index?.files?.[`news/${name}`]?.parts;
  if (!Array.isArray(parts) || !parts.length) return missing(status, name);
  const headers = headersFor(file, parts, index);
  if (request.method === 'HEAD') return new Response(null, { status: 200, headers });
  const { readable, writable } = new TransformStream();
  const writer = writable.getWriter();
  waitUntil(stream(parts, file.header, env.ASSETS, origin, writer).then(
    () => writer.close(),
    (err) => writer.abort(err),
  ));
  return new Response(readable, { status: 200, headers });
}
