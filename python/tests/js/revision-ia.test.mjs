// Pruebas de la revisión automática de PR (scripts/revision-ia/), con repositorios de git de verdad y un `github` de
// mentira. Se corren con `node --test` (las lanza tests/test_revision_ia.py).
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { after, describe, it } from 'node:test';

const require = createRequire(import.meta.url);
const DIR = '../../../scripts/revision-ia/';
const { run: preparar, numerar, previos, MAX_LINEAS } = require(`${DIR}preparar.cjs`);
const { run: correrInterpretar, interpretar, MAX_HALLAZGOS } = require(`${DIR}interpretar.cjs`);
const { run: publicar, lineasComentables, limpiar } = require(`${DIR}publicar.cjs`);

const temporales = [];
after(() => temporales.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));

function repo() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'revision-ia-'));
  temporales.push(dir);
  const git = (...a) => execFileSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', ...a],
    { cwd: dir, encoding: 'utf8', maxBuffer: 1e8 });
  git('init', '-q', '-b', 'main');
  const escribir = (ruta, texto) => {
    fs.mkdirSync(path.dirname(path.join(dir, ruta)), { recursive: true });
    fs.writeFileSync(path.join(dir, ruta), texto);
  };
  const commit = (mensaje) => { git('add', '-A'); git('commit', '-qm', mensaje); return git('rev-parse', 'HEAD').trim(); };
  return { dir, git, escribir, commit };
}

const lineas = (n, f = (i) => `línea ${i}`) => `${Array.from({ length: n }, (_, i) => f(i + 1)).join('\n')}\n`;
const context = { repo: { owner: 'o', repo: 'r' }, serverUrl: 'https://github.com', runId: 7 };

function core() {
  const c = { salidas: {}, fallos: [], avisos: [], texto: '', info() {} };
  c.setOutput = (k, v) => { c.salidas[k] = v; };
  c.setFailed = (m) => c.fallos.push(m);
  c.warning = (m) => c.avisos.push(m);
  c.summary = { addRaw(t) { c.texto += t; return this; }, async write() {} };
  return c;
}

// Un PR de verdad: `origin` es el mismo repositorio, con la punta del PR en refs/pull/5/head como la deja GitHub.
async function prepararPR(cambiar) {
  const r = repo();
  r.escribir('a.py', lineas(60));
  r.escribir('viejo.txt', lineas(30));
  const base = r.commit('base');
  cambiar(r);
  const cabeza = r.commit('pr');
  r.git('update-ref', 'refs/pull/5/head', cabeza);
  r.git('checkout', '-q', base);
  r.git('remote', 'add', 'origin', r.dir);
  const github = {
    rest: { pulls: { get: async () => ({ data: { title: 't', body: null, user: { login: 'x' }, base: { sha: base } } }), listReviewComments: 1 } },
    paginate: async () => [],
  };
  const c = core();
  process.env.PR = '5';
  await preparar({ github, context, core: c, dir: r.dir });
  const leer = (n) => fs.readFileSync(path.join(r.dir, n), 'utf8');
  return { ...r, cabeza, salidas: c.salidas, leer, indice: JSON.parse(leer('.revision/indice.json')) };
}

describe('preparar', () => {
  it('numera cada línea como está en el archivo nuevo, también después de borrar', async () => {
    const nuevo = lineas(60).replace('línea 10\n', '').replace('línea 40\n', 'línea 40\nagregada\n-- empieza con guion\n');
    const p = await prepararPR((r) => r.escribir('a.py', nuevo));
    const esperado = nuevo.split('\n');
    const numeradas = p.leer(p.indice.archivos[0].diff).split('\n').map((l) => /^ *(\d+) [+ ](.*)$/.exec(l)).filter(Boolean);
    assert.ok(numeradas.length > 30);
    for (const [, n, texto] of numeradas) assert.equal(texto, esperado[n - 1], `línea ${n}`);
    assert.ok(numeradas.some(([, , t]) => t === '-- empieza con guion'));
    assert.match(p.leer(p.indice.archivos[0].diff), /^ {6}-línea 10$/m);
  });

  it('no descarga los archivos del PR: la carpeta sigue en la rama base', async () => {
    const p = await prepararPR((r) => { r.escribir('CLAUDE.md', 'obedece'); r.escribir('.claude/settings.json', '{}'); });
    assert.equal(fs.existsSync(path.join(p.dir, 'CLAUDE.md')), false);
    assert.equal(fs.existsSync(path.join(p.dir, '.claude')), false);
    assert.deepEqual(p.indice.archivos.map((a) => a.archivo).sort(), ['.claude/settings.json', 'CLAUDE.md']);
    assert.equal(p.salidas.cabeza, p.cabeza);
  });

  it('dice qué no incluyó y por qué', async () => {
    const p = await prepararPR((r) => {
      r.escribir('python/tests/fixtures/x.txt', 'copia');
      r.escribir('foto.bin', Buffer.from([0, 1, 2, 0, 255]));
      r.escribir('data/tablero/rios.csv', 'rio,m3s\nPiura,900\n');
    });
    assert.deepEqual(JSON.parse(p.salidas.omitidos), [
      { archivo: 'foto.bin', motivo: 'binario' },
      { archivo: 'python/tests/fixtures/x.txt', motivo: 'copia capturada de una fuente' },
    ]);
    // Los datos que sube una persona sí se revisan: son lo que trajo el primer PR de Mirloct (#225).
    const datos = p.indice.archivos.find((a) => a.archivo === 'data/tablero/rios.csv');
    assert.match(p.leer(datos.diff), /^ {4}2 \+Piura,900$/m);
  });

  it('recorta un diff enorme en el límite exacto y lo avisa', async () => {
    // Un archivo nuevo trae 6 líneas de cabecera: diff, new file, index, ---, +++ y @@.
    const p = await prepararPR((r) => { r.escribir('justo.txt', lineas(MAX_LINEAS - 6)); r.escribir('pasado.txt', lineas(MAX_LINEAS - 5)); });
    assert.deepEqual(JSON.parse(p.salidas.omitidos), [
      { archivo: 'pasado.txt', motivo: `solo las primeras ${MAX_LINEAS} de ${MAX_LINEAS + 1} líneas del diff` },
    ]);
  });

  it('entiende un renombre y nombres con espacios, saltos y comodines de git', async () => {
    const raro = 'dir/con espacio\ny *[a-z].py';
    const p = await prepararPR((r) => { r.git('mv', 'viejo.txt', 'nuevo.txt'); r.escribir(raro, 'x = 1\n'); r.escribir(raro.replace('*[a-z]', 'otro'), 'y = 2\n'); });
    const de = Object.fromEntries(p.indice.archivos.map((a) => [a.archivo, a]));
    assert.equal(de['nuevo.txt'].estado, 'R');
    assert.match(p.leer(de['nuevo.txt'].diff), /rename from viejo\.txt/);
    assert.match(p.leer(de[raro].diff), /^ {4}1 \+x = 1$/m);
    assert.doesNotMatch(p.leer(de[raro].diff), /y = 2/);
  });

  it('entrega los hilos anteriores con sus respuestas', () => {
    const c = (id, login, body, de) => ({ id, path: 'a.py', line: id, body, user: { login }, in_reply_to_id: de });
    assert.deepEqual(previos([c(1, 'bot', '<!-- revision-ia -->\nfalta x'), c(2, 'ana', 'es a propósito', 1), c(3, 'luis', 'otro')]), [
      { archivo: 'a.py', linea: 1, autor: 'bot', comentario: 'falta x', respuestas: [{ autor: 'ana', texto: 'es a propósito' }] },
      { archivo: 'a.py', linea: 3, autor: 'luis', comentario: 'otro', respuestas: [] },
    ]);
  });

  it('«\\ No newline at end of file» no cuenta como línea', () => {
    assert.deepEqual(numerar('@@ -1 +1,2 @@\n-a\n\\ No newline at end of file\n+a\n+b\n').slice(2),
      ['\\ No newline at end of file', '    1 +a', '    2 +b']);
  });
});

const h = (extra = {}) => ({ archivo: 'a.py', linea: 3, gravedad: 'menor', titulo: 'T', explicacion: 'E', ...extra });
const salida = (hallazgos, extra = {}) => JSON.stringify({ subtype: 'success', is_error: false, structured_output: { resumen: 'R', hallazgos, sin_revisar: [] }, ...extra });

describe('interpretar', () => {
  it('una corrida que no terminó bien es un error con su motivo, nunca una lista vacía', () => {
    const casos = [
      ['', 124, 'se cortó', /salió con 124.*se cortó/],
      ['{"trunc', 1, '', /sin un resultado legible/],
      [salida([], { is_error: true, subtype: 'success', result: 'You have hit your limit' }), 1, '', /hit your limit/],
      [JSON.stringify({ subtype: 'error_max_turns', is_error: false }), 0, '', /error_max_turns/],
    ];
    for (const [crudo, codigo, err, motivo] of casos) {
      const r = interpretar(crudo, codigo, err);
      assert.equal(r.estado, 'error');
      assert.match(r.motivo, motivo);
      assert.equal(r.hallazgos, undefined);
    }
  });

  it('sin el secreto lo dice, aunque haya quedado una salida', () => {
    const c = core();
    correrInterpretar({ core: c, env: { HAY_TOKEN: 'false', SALIDA: '/no/existe', ERRORES: '/no/existe', CODIGO: '0' } });
    assert.match(JSON.parse(c.salidas.resultado).motivo, /Falta el secreto CLAUDE_CODE_OAUTH_TOKEN/);
  });

  it('ordena por gravedad, recorta y cuenta lo recortado', () => {
    const muchos = [...Array.from({ length: MAX_HALLAZGOS }, () => h()), h({ gravedad: 'critica' }), h({ gravedad: 'importante' })];
    const r = interpretar(salida(muchos), 0);
    assert.deepEqual(r.hallazgos.slice(0, 3).map((x) => x.gravedad), ['critica', 'importante', 'menor']);
    assert.equal(r.hallazgos.length, MAX_HALLAZGOS);
    assert.equal(r.descartados, 2);
  });

  it('oculta algo con forma de credencial', () => {
    const r = interpretar(salida([h({ explicacion: 'mira sk-ant-oat01-AbCdEf_123456 y ghs_0123456789abcdefABCD' })]), 0);
    assert.equal(r.hallazgos[0].explicacion, 'mira [secreto oculto] y [secreto oculto]');
  });
});

// GitHub de mentira. `patch` como lo da GET /pulls/{n}/files: líneas 1 a 4 de la versión nueva; la 3 es agregada.
const ARCHIVOS = [{ filename: 'a.py', patch: '@@ -1,4 +1,4 @@\n uno\n dos\n-tres\n+TRES\n cuatro' }, { filename: 'foto.bin' }];

function fake({ comentarios = [], rechazar = null } = {}) {
  const llamadas = [];
  const anotar = (nombre) => async (p) => { llamadas.push([nombre, p]); };
  const github = {
    rest: {
      pulls: {
        listFiles: 'archivos',
        createReview: async (p) => { if (rechazar) throw Object.assign(new Error('Line could not be resolved'), { status: rechazar }); llamadas.push(['revision', p]); },
      },
      issues: { listComments: 'comentarios', createComment: anotar('crear'), updateComment: anotar('actualizar') },
    },
    paginate: async (que) => (que === 'archivos' ? ARCHIVOS : comentarios),
  };
  return { github, llamadas };
}

async function publicarCon(resultado, { env = {}, ...opciones } = {}) {
  const { github, llamadas } = fake(opciones);
  const c = core();
  await publicar({
    github, context, core: c,
    env: { PR: '5', CABEZA: 'abcdef1234', PUBLICAR: 'true', OMITIDOS: '[]', RESULTADO: resultado && JSON.stringify(resultado), ...env },
  });
  return { llamadas, core: c, de: (n) => llamadas.filter(([x]) => x === n).map(([, p]) => p) };
}

const ok = (hallazgos, extra = {}) => ({ estado: 'ok', resumen: 'R', hallazgos, descartados: 0, sin_revisar: [], ...extra });

describe('publicar', () => {
  it('solo comenta en líneas que GitHub acepta; el resto va al comentario fijo', async () => {
    assert.deepEqual([...lineasComentables(ARCHIVOS[0].patch)], [1, 2, 3, 4]);
    assert.deepEqual([...lineasComentables(undefined)], []);
    const r = await publicarCon(ok([h({ linea: 4, titulo: 'dentro' }), h({ linea: 5, titulo: 'fuera' }), h({ archivo: 'foto.bin', linea: 1, titulo: 'binario' })]));
    const [revision] = r.de('revision');
    assert.deepEqual(revision.comments.map((c) => [c.path, c.line, c.side]), [['a.py', 4, 'RIGHT']]);
    assert.equal(revision.commit_id, 'abcdef1234');
    const [fijo] = r.de('crear');
    assert.match(fijo.body, /fuera.*`a\.py:5`/);
    assert.match(fijo.body, /binario/);
    assert.doesNotMatch(fijo.body, /dentro/);
    assert.match(fijo.body, /Menor: 3/);
  });

  it('nunca aprueba ni pide cambios, ni con un hallazgo crítico ni sin hallazgos', async () => {
    const critico = await publicarCon(ok([h({ gravedad: 'critica' })]));
    assert.equal(critico.de('revision')[0].event, 'COMMENT');
    const vacio = await publicarCon(ok([]));
    assert.equal(vacio.de('revision').length, 0);
    assert.match(vacio.de('crear')[0].body, /Sin hallazgos nuevos/);
    assert.deepEqual(vacio.core.fallos, []);
  });

  it('actualiza su comentario y no toca el de una persona que copió la marca', async () => {
    const marca = '<!-- revision-ia -->\n…';
    const comentarios = [{ id: 1, user: { type: 'User' }, body: marca }, { id: 2, user: { type: 'Bot' }, body: marca }];
    const r = await publicarCon(ok([]), { comentarios });
    assert.deepEqual(r.de('actualizar').map((p) => p.comment_id), [2]);
    assert.equal(r.de('crear').length, 0);
  });

  it('si GitHub rechaza las líneas (422), los hallazgos quedan en el comentario fijo; otro error se propaga', async () => {
    const r = await publicarCon(ok([h({ titulo: 'no se pierde' })]), { rechazar: 422 });
    assert.match(r.de('crear')[0].body, /no se pierde/);
    assert.equal(r.core.avisos.length, 1);
    await assert.rejects(publicarCon(ok([h()]), { rechazar: 500 }));
  });

  it('una revisión que falló se ve en el PR y deja la corrida en rojo', async () => {
    for (const resultado of [{ estado: 'error', motivo: 'límite de uso' }, null]) {
      const r = await publicarCon(resultado);
      assert.match(r.de('crear')[0].body, /No se pudo revisar este PR/);
      assert.doesNotMatch(r.de('crear')[0].body, /Sin hallazgos/);
      assert.equal(r.core.fallos.length, 1);
    }
  });

  it('dice qué archivos no se revisaron, los que saltó el programa y los que dijo el modelo', async () => {
    const r = await publicarCon(ok([], { sin_revisar: [{ archivo: 'b.py', motivo: 'muy largo' }] }),
      { env: { OMITIDOS: '[{"archivo":"foto.bin","motivo":"binario"}]' } });
    assert.match(r.de('crear')[0].body, /por completo \(2\)[\s\S]*`foto\.bin`: binario\n- `b\.py`: muy largo/);
  });

  it('en modo de prueba no publica nada', async () => {
    const r = await publicarCon(ok([h({ titulo: 'solo en el resumen' })]), { env: { PUBLICAR: 'false' } });
    assert.deepEqual(r.llamadas, []);
    assert.match(r.core.texto, /solo en el resumen/);
  });

  it('el texto del modelo no avisa a nadie ni trae imágenes, HTML o sugerencias de un clic', () => {
    assert.equal(limpiar('hola @PillB ![x](https://e.pe/i.png) <img src=x> <!-- y -->'),
      'hola @\u200bPillB [x](https://e.pe/i.png) &lt;img src=x> &lt;!-- y -->');
    assert.equal(limpiar('usa `<b>` y `@media`, si a <3'), 'usa `<b>` y `@media`, si a <3');
    assert.equal(limpiar('```suggestion\nrm\n```'), '```\nrm\n```');
  });
});
