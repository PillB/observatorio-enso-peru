// Qué pide una dirección y dónde estaba la persona en cada paso del historial (lib/ruta.js). El historial es uno de
// mentira que hace lo que hace el del navegador: una lista de pasos y uno actual.
import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

const { corrige, empieza, enlaceInterno, leeDireccion, llega, mismaPagina, parte, paso, pestanaDe, siguiente } = await import('../../../public/assets/js/lib/ruta.js');

let pasos, i, guardado, alSalir;
const donde = (y) => () => ({ y, alto: 1000, ancla: null, campos: [{ v: 'lo que escribió' }] });

beforeEach(() => {
  [pasos, i, guardado, alSalir] = [[{ state: null, url: '#/' }], 0, new Map(), []];
  globalThis.history = {
    get state() { return pasos[i].state; },
    replaceState(state, _, url) { pasos[i] = { state, url: url || pasos[i].url }; },
    pushState(state, _, url) { pasos = [...pasos.slice(0, i + 1), { state, url: url || pasos[i].url }]; i += 1; },
  };
  globalThis.sessionStorage = { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v) };
  globalThis.addEventListener = (tipo, f) => { if (tipo === 'pagehide') alSalir.push(f); };
});

/** La persona toca un enlace a otra dirección: el navegador agrega un paso sin señas y avisa. */
const enlace = (url, y) => { history.pushState(null, '', url); return llega(donde(y)); };
const mueve = (n, y) => { i += n; return llega(donde(y)); };

test('una dirección pide una pestaña, una parte de la página o algo que no existe', () => {
  const hay = (v) => ['', 'zona', 'boletin'].includes(v);
  assert.deepEqual(leeDireccion('#/zona?area=20', hay), { vista: 'zona' });
  assert.deepEqual(leeDireccion('', hay), { vista: '' });
  assert.deepEqual(leeDireccion('#/zonas', hay), { vista: '', falta: 'zonas' });
  assert.deepEqual(leeDireccion('#/%C3%B1and%C3%BA', hay), { vista: '', falta: 'ñandú' });
  assert.deepEqual(leeDireccion('#/%', hay), { vista: '', falta: '%' }, 'una dirección mal escrita no rompe la página');
  assert.deepEqual(leeDireccion('#bol-sub', hay), { parte: 'bol-sub' });
  assert.deepEqual([pestanaDe('bol-sub'), pestanaDe('hz-tabla'), pestanaDe('main')], ['boletin', 'memoria', '']);
});

test('Atrás y Adelante devuelven el lugar de cada paso, y uno nuevo no tiene ninguno', () => {
  assert.equal(empieza(donde(0)), null);
  assert.equal(enlace('#/noticias', 700), null);
  assert.equal(enlace('#/boletin', 1500), null);
  assert.equal(mueve(-1, 300).y, 1500);
  assert.equal(mueve(-1, 1600).y, 700);
  assert.equal(mueve(2, 710).y, 300);
});

test('«popstate» y «hashchange» avisan del mismo cambio: el segundo no guarda encima', () => {
  empieza(donde(0));
  enlace('#/noticias', 700);
  mueve(-1, 40);
  assert.equal(llega(donde(9)).y, 700);
  assert.equal(mueve(1, 720).y, 40);
  assert.equal(mueve(-1, 40).y, 720);
});

test('saltar a una parte de la página agrega un paso de la misma página; otro estado de la vista, no', () => {
  empieza(donde(0));
  paso(donde(820));
  i -= 1;
  assert.equal(mismaPagina(), true);
  assert.equal(llega(donde(2000)).y, 820);
  history.pushState(siguiente(donde(830)), '', '#/zona?area=20');
  assert.equal(mismaPagina(), false, 'el paso actual no es «volver»');
  i -= 1;
  assert.equal(mismaPagina(), false, 'otra área se pinta de nuevo');
  assert.equal(llega(donde(10)).y, 830);
});

test('escribir «#una-parte» en la barra deja la dirección de la vista y Atrás vuelve de ella', () => {
  empieza(donde(0));
  history.pushState(null, '', '#bol-sub');
  parte(donde(410), '#/boletin');
  assert.equal(pasos[1].url, '#/boletin');
  assert.equal(mueve(-1, 900).y, 410);
  corrige('');
  assert.equal(pasos[0].url, '#/');
});

test('al recargar queda la altura y nunca lo que la persona escribió', () => {
  empieza(donde(0));
  alSalir.at(-1)(); // sale de la página
  const [, lugar] = JSON.parse(guardado.get('enso-lugares')).at(-1);
  assert.deepEqual(lugar, { y: 0, alto: 1000, ancla: null });
  history.replaceState({ lugar: 'x-1', pagina: 'x' });
  guardado.set('enso-lugares', '[["x-1",{"y":640,"alto":3000,"ancla":null}]]');
  assert.equal(empieza(donde(0)).y, 640);
  guardado.set('enso-lugares', '{"de otra versión":1}');
  history.replaceState(null);
  assert.equal(empieza(donde(0)), null, 'lo guardado por otra versión no impide abrir');
});

test('guarda los últimos 40 pasos', () => {
  empieza(donde(1));
  for (let k = 0; k < 45; k += 1) enlace(`#/n${k}`, 100 + k);
  assert.equal(mueve(-45, 5), null);
  assert.equal(mueve(44, 6).y, 144);
});

test('un clic con Ctrl, o a otra ventana, lo resuelve el navegador', () => {
  const a = { tocado: true }, target = { closest: () => a };
  assert.equal(enlaceInterno({ button: 0, target }), a);
  for (const k of ['ctrlKey', 'metaKey', 'shiftKey', 'altKey', 'defaultPrevented']) assert.equal(enlaceInterno({ button: 0, target, [k]: true }), null, k);
  assert.equal(enlaceInterno({ button: 1, target }), null);
  assert.equal(enlaceInterno({ button: 0, target: { closest: () => null } }), null);
});
