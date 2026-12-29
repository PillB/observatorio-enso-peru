// Pruebas de las URL de siempre de los archivos en partes (functions/_lib/partes.js), con un ASSETS de mentira que
// sirve las partes que escribe el pipeline (python/enso/partes.py). Se corren con `node --test` (las lanza
// tests/test_partes.py).
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { describe, it } from 'node:test';

import { serve } from '../../../functions/_lib/partes.js';

const ORIGIN = 'https://enso-peru.pages.dev';
const enc = new TextEncoder();

function site(files, { chunk = 7 } = {}) {
  const asked = [];
  return {
    asked,
    ASSETS: {
      async fetch(req) {
        const path = new URL(req.url).pathname;
        asked.push(path);
        if (!(path in files)) return new Response('no', { status: 404 });
        const body = enc.encode(files[path]);
        // Un cuerpo en trozos chicos: el encabezado de un CSV puede quedar partido entre dos trozos.
        const stream = new ReadableStream({
          start(c) {
            for (let i = 0; i < body.length; i += chunk) c.enqueue(body.subarray(i, i + chunk));
            c.close();
          },
        });
        return new Response(stream, { status: 200 });
      },
    },
  };
}

function published(name, parts, extra = {}) {
  const files = {};
  const entries = parts.map((text, i) => {
    const path = `news/partes/${name.replace(/\.(jsonl|csv)$/, '')}-${String(i + 1).padStart(3, '0')}.${name.split('.').pop()}`;
    files[`/data/${path}`] = text;
    const b = enc.encode(text);
    return { path, bytes: b.length, lines: text.split('\n').length - 1, sha256: createHash('sha256').update(b).digest('hex') };
  });
  files['/data/news/partes.json'] = JSON.stringify({ publicationId: 'P1', files: { [`news/${name}`]: { parts: entries } }, ...extra });
  return files;
}

const get = (name, env) => serve(new Request(`${ORIGIN}/data/news/${name}`), env, name);

describe('archivos en partes servidos en su URL de siempre', () => {
  it('une las partes de un JSON Lines en orden, sin cambiar un byte', async () => {
    const parts = ['{"id":"a"}\n{"id":"b"}\n', '{"id":"c","t":"ñandú"}\n', '{"id":"d"}\n'];
    const env = site(published('items.jsonl', parts));
    const r = await get('items.jsonl', env);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('Content-Type'), 'application/x-ndjson; charset=utf-8');
    assert.equal(r.headers.get('X-Partes'), '3');
    assert.equal(r.headers.get('X-Robots-Tag'), 'noindex'); // _headers no alcanza a lo que arma una función
    assert.equal(await r.text(), parts.join(''));
  });

  it('un CSV lleva el encabezado una sola vez, aunque llegue partido entre trozos', async () => {
    const head = 'Date,DangerType,Ubicacion\n';
    const parts = [`${head}2026-11-01,Lluvia,Piura\n`, `${head}2026-11-02,Huaico,"Lima\nChosica"\n`, `${head}2026-11-03,Viento,Ica\n`];
    const env = site(published('eventos-noticias.csv', parts), { chunk: 3 });
    const r = await get('eventos-noticias.csv', env);
    assert.equal(await r.text(), `${head}2026-11-01,Lluvia,Piura\n2026-11-02,Huaico,"Lima\nChosica"\n2026-11-03,Viento,Ica\n`);
  });

  it('una parte que falta o no coincide con el índice corta la respuesta con error, no con un archivo más corto', async () => {
    const files = published('items.jsonl', ['{"id":"a"}\n', '{"id":"b"}\n']);
    delete files['/data/news/partes/items-002.jsonl'];
    const r = await get('items.jsonl', site(files));
    assert.equal(r.status, 200); // los encabezados ya salieron: el error llega como cuerpo cortado
    await assert.rejects(r.text());
    const stale = published('items.jsonl', ['{"id":"a"}\n', '{"id":"b"}\n']);
    stale['/data/news/partes/items-002.jsonl'] = '{"id":"b"}\n{"id":"viejo"}\n';
    await assert.rejects((await get('items.jsonl', site(stale))).text());
  });

  it('sin índice responde 404; con un índice roto, 503', async () => {
    assert.equal((await get('items.jsonl', site({}))).status, 404);
    assert.equal((await get('items.jsonl', site({ '/data/news/partes.json': '{roto' }))).status, 503);
    const other = published('items.csv', ['h\n1\n']);
    assert.equal((await get('items.jsonl', site(other))).status, 404); // el índice no lo lista
  });

  it('HEAD no baja las partes y otro método no se acepta', async () => {
    const env = site(published('items.jsonl', ['{"id":"a"}\n']));
    const r = await serve(new Request(`${ORIGIN}/data/news/items.jsonl`, { method: 'HEAD' }), env, 'items.jsonl');
    assert.equal(r.status, 200);
    assert.deepEqual(env.asked, ['/data/news/partes.json']);
    const post = await serve(new Request(`${ORIGIN}/data/news/items.jsonl`, { method: 'POST' }), env, 'items.jsonl');
    assert.equal(post.status, 405);
  });
});
