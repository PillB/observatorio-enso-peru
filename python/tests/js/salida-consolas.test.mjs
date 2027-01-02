// «Salir» de las consolas, con un navegador de mentira: node --test python/tests/js/salida-consolas.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const { salida } = await import(new URL('../../../public/admin/salida.js', import.meta.url));

/** Una página con un campo de usuario, uno de contraseña y el lugar del aviso. ``tapa`` lleva el foco al usuario, como las consolas. */
function pagina({ sesion = 'tablero', pide }) {
  const el = (etiqueta) => ({ etiqueta, atributos: {}, hijos: [], matches: (s) => s === etiqueta, focus() { document.activeElement = this; }, setAttribute(k, v) { this.atributos[k] = v; }, append(x) { this.hijos.push(x); }, addEventListener() {} });
  const usuario = Object.assign(el('input'), { value: '' }), clave = Object.assign(el('input'), { value: '', type: 'password' }), aviso = Object.assign(el('p'), { id: 'aviso' }), guardado = new Map(), dichos = [];
  globalThis.document = { activeElement: el('button'), createElement: el };
  globalThis.localStorage = { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v), removeItem: (k) => guardado.delete(k) };
  const s = salida({ sesion, pide, tapa: (texto) => { dichos.push(texto); aviso.hijos = []; usuario.focus(); return aviso; } });
  return { s, usuario, clave, aviso, guardado, dichos };
}
const falla = async () => { throw new Error('red'); };

test('un fallo deja la marca y un botón con el foco que remite al aviso', async () => {
  const p = pagina({ pide: falla });
  await p.s.sale();
  const [boton] = p.aviso.hijos;
  assert.equal(p.guardado.get('salida-pendiente-tablero'), '1');
  assert.deepEqual([boton.textContent, boton.atributos['aria-describedby']], ['Cerrar la sesión otra vez', 'aviso']);
  assert.equal(document.activeElement, boton, 'el campo vacío del usuario tenía el foco solo porque la página se lo dio');
});

test('la respuesta que llega tarde no le quita el foco a quien ya escribe su contraseña', async () => {
  for (const [caso, termina] of [['cerrada', (ok) => ok()], ['fallida', (_, no) => no(new Error('red'))]]) {
    let suelta;
    const p = pagina({ pide: () => new Promise((ok, no) => { suelta = () => termina(ok, no); }) });
    const fin = p.s.sale();
    const campo = caso === 'cerrada' ? p.clave : Object.assign(p.usuario, { value: 'ana' });
    campo.focus();
    suelta();
    await fin;
    assert.equal(document.activeElement, campo, caso);
  }
});

test('«nada queda en este equipo» lo dice solo la consola que vacía la página', async () => {
  for (const [sesion, dice] of [['tablero', /^Sesión cerrada\. Nada de lo que cargó/], ['lugares', /^Sesión cerrada\.$/]]) {
    const p = pagina({ sesion, pide: async () => {} });
    await p.s.sale();
    assert.match(p.dichos.at(-1), dice);
    assert.equal(p.guardado.size, 0);
  }
});

test('si en el navegador ya entró otra cuenta, no se dice «cerrada» a secas: esa sigue abierta', async () => {
  for (const [data, dice] of [[{ otraCuenta: true }, /sigue abierta la de otra cuenta/], [{}, /^Sesión cerrada\./]]) {
    const p = pagina({ pide: async () => { throw Object.assign(new Error('x'), { status: 401, data }); } });
    await p.s.sale();
    assert.match(p.dichos.at(-1), dice);
    assert.equal(p.guardado.size, 0, 'la suya ya no está: no hay nada que volver a intentar');
  }
});
