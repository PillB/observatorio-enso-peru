// La ventana de reportes y su consola en un navegador de mentira, contra la API de verdad, con una respuesta que llega tarde:
// lo que decide la persona al tocar el botón, y lo que se ve cuando sale una cuenta y entra otra.
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { handle as deReportes } from '../../../functions/_lib/qa.js';
import { COOKIE, handle as delTablero } from '../../../functions/_lib/tablero.js';
import { dichoFallo, envia, porEnviar } from '../../../public/assets/js/reportar/envio.js';
import { EnMemoria } from '../../../public/assets/js/reportar/guarda.js';
import { boton, campo, enPagina, escribe, hasta, hastaVer, hayBoton, pagina } from './dom-falso.mjs';
import { FakeD1 } from './fake-d1.mjs';
import { entorno, entrar, ORIGEN } from './tablero_ayuda.mjs';

globalThis.ENSO_BACKEND = true;
const PAGINA = (archivo) => new URL(`../../../public/${archivo}`, import.meta.url);
const CUENTAS = { prueba: ['probador'], supervisa: ['supervisor'], jefa: ['admin'] };
const nuevo = async () => entorno(CUENTAS, { QA_DB: new FakeD1(), QA_SECRETO: 'z'.repeat(40), QA_PUBLICO: 'si' });
const turnos = async (n = 5) => { for (let i = 0; i < n; i++) await new Promise((r) => { setTimeout(r); }); };

/** Un navegador con sus cookies. `frena(cuando, falla)`: la respuesta de ese pedido espera a que se la suelte; con `falla`, en su lugar llega esa. */
function navegador(env) {
  const jarra = { cookie: '' }, frenos = [];
  async function atiende(ruta, init) {
    const camino = ruta.pathname.slice(ruta.pathname.indexOf('/api/')) + ruta.search;
    if (!camino.startsWith('/api/')) return new Response('{}', { status: 404 });
    const freno = frenos.find((f) => !f.llego && f.cuando(camino, init));
    if (freno) freno.llego = true;
    const headers = { ...(init.headers || {}), Origin: ORIGEN, 'CF-Connecting-IP': '203.0.113.9', ...(jarra.cookie && { Cookie: jarra.cookie }) };
    const r = await (camino.startsWith('/api/qa/') ? deReportes : delTablero)(new Request(ORIGEN + camino, { method: init.method, headers, body: init.body }), env);
    const puesta = r.headers.get('Set-Cookie');
    if (puesta) jarra.cookie = puesta.split(';')[0];
    if (freno) await freno.espera;
    return freno?.falla ? freno.falla() : r;
  }
  const frena = (cuando, falla) => {
    const f = { cuando, falla, llego: false };
    f.espera = new Promise((ok) => { f.suelta = async () => { ok(); await turnos(); }; });
    frenos.push(f);
    return f;
  };
  const entra = (usuario) => atiende(new URL(`${ORIGEN}/api/tablero/login`), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: usuario, password: 'clave-1' }) });
  return { atiende, frena, entra };
}

const REPORTE = { creado: '2026-12-30T04:00:00.000Z', categoria: 'dato', gravedad: 'molesta', paso: 'No coincide', esperado: '', pasos: '', contexto: { vista: 'noticias', filtros: {} } };
let serie = 0;
/** Un reporte ya en la base. */
async function hay(env, titulo) {
  const cookie = `${COOKIE}=${await entrar(env, 'prueba')}`;
  const r = await deReportes(new Request(`${ORIGEN}/api/qa/reportes`, { method: 'POST', headers: { Origin: ORIGEN, 'Content-Type': 'application/json', 'X-Tablero-Usuario': 'prueba', Cookie: cookie }, body: JSON.stringify({ ...REPORTE, titulo, id: `${String(++serie).padStart(8, '0')}-0000-4000-8000-000000000000` }) }), env);
  assert.equal(r.status, 201, await r.text());
}

describe('la ventana: se guarda o se envía según lo que decía el botón', () => {
  let veces = 0;
  async function abre(nav) {
    const p = pagina(PAGINA('admin/reportes.html'), { direccion: `${ORIGEN}/`, atiende: nav.atiende });
    Object.assign(globalThis, { innerWidth: 1366, innerHeight: 768 });
    const { abreVentana } = await import(`../../../public/assets/js/reportar/ventana.js?${++veces}`);
    await abreVentana({ lee: () => ({ sitio: 'A', publicada: '', codigo: '' }), boton: document.createElement('button'), apaga: null });
    return p;
  }
  function llena(titulo) {
    escribe(campo('Título'), titulo);
    escribe(campo('Qué pasó'), 'No coincide');
    escribe(campo('Tipo de problema'), 'dato');
    escribe(campo('Qué tan grave es'), 'molesta');
  }

  it('«Guardar el reporte» no lo envía aunque el servidor conteste mientras se guarda; después se puede enviar', async (t) => {
    const env = await nuevo(), nav = navegador(env);
    const estado = nav.frena((c) => c === '/api/qa/estado');
    const { red } = await abre(nav);
    const envios = () => red.pedidos.filter((p) => p.method === 'POST').length;
    llena('Solo aquí');
    let guardado;
    const { agrega } = EnMemoria.prototype;
    t.mock.method(EnMemoria.prototype, 'agrega', async function lento(...x) { await new Promise((ok) => { guardado = ok; }); return agrega.apply(this, x); });
    boton('Guardar el reporte').click();
    await hasta(() => guardado, 'que empiece a guardar');
    await estado.suelta();
    guardado();
    await hastaVer('Guardado en este navegador. Todavía no lo ve nadie más');
    assert.equal(envios(), 0);
    document.querySelector('.rep-lista details').open = true;
    boton('Enviar este reporte').click();
    await hastaVer('Recibimos su reporte, número 1.');
    assert.equal(envios(), 1);
  });
});

describe('la ventana: una imagen de un reporte ya borrado', () => {
  it('lo dice y no ofrece mandarla otra vez', async () => {
    const env = await nuevo(), nav = navegador(env);
    pagina(PAGINA('admin/reportes.html'), { direccion: `${ORIGEN}/`, atiende: nav.atiende });
    await hay(env, 'Con dos imágenes');
    await nav.entra('prueba');
    env.QA_DB.sqlite.prepare('UPDATE reportes SET cuerpo = NULL').run();
    const como = { publico: false, usuario: 'prueba' }, anotado = [], antes = { id: 'x', n: 1, usuario: 'prueba', recibido: '', aviso: null, faltan: [0, 1] };
    const e = await envia({ imagenes: ['data:image/jpeg;base64,/9j/', 'data:image/jpeg;base64,/9j/'] }, como, { antes, anota: async (x) => { anotado.push(structuredClone(x)); } }).then(() => null, (x) => x);
    assert.deepEqual(anotado.map((x) => x.faltan), [[]]);
    assert.equal(porEnviar(anotado[0], como), false);
    assert.equal(dichoFallo(e, anotado[0]), 'El texto llegó, con el número 1. Quien revisa los reportes borró lo que decía este. Ya no recibe imágenes.');
  });
});

describe('la consola: lo de una cuenta no se ve en la que entra después', () => {
  let veces = 0;
  const NOTA = 'NOTA INTERNA de supervisa';
  const ve = (id) => !document.getElementById(id).hidden;

  async function abre(nav) {
    const p = pagina(PAGINA('admin/reportes.html'), { direccion: `${ORIGEN}/admin/reportes.html`, atiende: nav.atiende });
    await import(`../../../public/admin/reportes.js?${++veces}`);
    return p;
  }
  async function ingresa(usuario) {
    await hasta(() => ve('t-ingreso'), 'el ingreso');
    document.getElementById('t-usuario').value = usuario;
    document.getElementById('t-clave').value = 'clave-1';
    document.getElementById('t-ingreso-form').requestSubmit();
    await hasta(() => ve('t-app') && document.getElementById('t-quien').textContent === usuario && document.querySelector('#r-vista .gc-list, #r-vista p'), `entrar como ${usuario}`);
  }
  async function sale() {
    boton('Salir').click();
    await hastaVer('Sesión cerrada.');
  }
  /** supervisa abre el reporte y escribe una nota, todavía sin guardar. */
  async function conNota() {
    const env = await nuevo(), nav = navegador(env);
    await hay(env, 'El río dice otra cifra');
    const p = await abre(nav);
    await ingresa('supervisa');
    boton('El río dice otra cifra').click();
    escribe(await hasta(() => document.querySelector('[name="nota"]'), 'el reporte abierto'), NOTA);
    return { env, nav, p };
  }
  const POST = (c, init) => c.endsWith('/nota') && init.method === 'POST';
  const RELEE = (c, init) => /\/reportes\/1$/.test(c) && init.method !== 'POST';
  const CONTEOS = (c) => c.endsWith('/conteos');

  for (const [que, cuando] of [['guardarla', POST], ['volver a leer el reporte', RELEE]]) {
    it(`una nota interna: si la respuesta de ${que} llega cuando ya entró otra persona, no se ve`, async () => {
      const { nav } = await conNota();
      const tarde = nav.frena(cuando);
      boton('Guardar la nota').click();
      await hasta(() => tarde.llego, 'el pedido');
      await turnos();
      await sale();
      assert.ok(!document.raiz.textContent.includes('El río'), 'al salir se vacía');
      await ingresa('prueba');
      await tarde.suelta();
      assert.ok(!document.raiz.textContent.includes(NOTA));
      assert.ok(!hayBoton('Guardar la nota'));
      assert.ok(document.querySelector('#r-vista .gc-list'), 'sigue en su lista');
    });
  }

  it('si la respuesta llega cuando todavía no entró nadie, tampoco pinta nada', async () => {
    const { nav } = await conNota();
    const tarde = nav.frena(RELEE);
    boton('Guardar la nota').click();
    await hasta(() => tarde.llego, 'el pedido');
    await sale();
    await tarde.suelta();
    assert.equal(document.getElementById('r-vista').textContent, '');
    assert.ok(ve('t-ingreso') && !ve('t-app'));
    assert.equal(document.getElementById('t-estado').textContent, '', 'ni dice que algo falló');
  });

  it('los números de la cuenta anterior no reemplazan los de la nueva', async () => {
    const { nav } = await conNota();
    const tarde = nav.frena(CONTEOS);
    boton('Guardar la nota').click();
    await hasta(() => tarde.llego, 'los números');
    await sale();
    await ingresa('prueba');
    const antes = document.getElementById('r-estados').textContent;
    document.getElementById('r-estados').firstElementChild.textContent = 'de prueba';
    await tarde.suelta();
    assert.ok(antes.includes('Todos'));
    assert.ok(document.getElementById('r-estados').textContent.includes('de prueba'), 'nadie los volvió a pintar');
  });

  it('un «su sesión venció» de la cuenta anterior no saca a la nueva', async () => {
    const { nav } = await conNota();
    const tarde = nav.frena(POST, () => new Response('{"error":"Inicie sesión."}', { status: 401 }));
    boton('Guardar la nota').click();
    await hasta(() => tarde.llego, 'el pedido');
    await sale();
    await ingresa('prueba');
    await tarde.suelta();
    assert.ok(ve('t-app') && !ve('t-ingreso'));
  });

  it('una descarga que termina después de salir no se guarda en el equipo', async (t) => {
    const { nav } = await conNota();
    const bajados = t.mock.method(URL, 'createObjectURL', () => 'blob:x');
    const tarde = nav.frena((c) => c.includes('/descargar'));
    boton('Descargar CSV').click();
    await hasta(() => tarde.llego, 'el pedido');
    await sale();
    await tarde.suelta();
    assert.equal(bajados.mock.callCount(), 0);
  });

  it('lo que buscó y filtró la cuenta anterior se borra al salir', async () => {
    const { p } = await conNota();
    document.getElementById('r-q').value = 'Juan Pérez';
    document.getElementById('r-buscar').requestSubmit();
    await hastaVer('Ningún reporte coincide.');
    await sale();
    assert.equal(document.getElementById('r-q').value, '');
    p.red.pedidos.length = 0;
    await ingresa('jefa');
    assert.ok(document.querySelector('#r-vista .gc-list'), 've todos');
    assert.equal(document.querySelector('#r-estados [aria-current="true"]').textContent, 'Todos (1)');
  });

  it('sin cambiar de cuenta, la nota se guarda y se ve', async () => {
    await conNota();
    boton('Guardar la nota').click();
    await hastaVer('Guardado.');
    assert.ok(enPagina().includes(`Nota: ${NOTA}`));
  });
});
