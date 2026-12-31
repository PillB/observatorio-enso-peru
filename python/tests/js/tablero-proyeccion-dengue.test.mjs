// La proyección del dengue en la ventana de su número: qué dice, qué dice cuando no la hay y que apagarla se recuerda.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { cuerpoProyeccion, detalleProyeccion, repintaProyeccion } from '../../../public/assets/js/tablero/proyeccion-dengue.js';
import { deshace } from '../../../public/assets/js/tablero/deshacer.js';
import { conProyeccion, DE_SIEMPRE, original, revisa, seVeDeSiempre } from '../../../public/assets/js/tablero/preferencias.js';
import { personal } from '../../../public/assets/js/tablero/personalizar.js';

const AHORA = Date.parse('2026-12-26T12:00:00Z');
const DOC = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/dengue-resumen.json', import.meta.url)));
const con = (pais, mas = {}) => ({ ...DOC, ...mas, pais: { ...DOC.pais, ...pais } }), otra = (mas) => con({ proyeccion: { ...DOC.pais.proyeccion, ...mas } });
const texto = (html) => html.toString().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const dice = (doc, prendida = true, ahora = AHORA) => texto(cuerpoProyeccion(doc, prendida, ahora));

test('primero el rango y sus días, después el valor central, y de quién es', () => {
  const t = dice(DOC);
  assert.match(t, /Entre 76[.,\s]000 y 270[.,\s]000 casos del 27 dic al 23 ene\. El valor central es 140[.,\s]000\./);
  assert.ok(t.indexOf('Entre 76') < t.indexOf('valor central'));
  assert.match(t, /estimación de este sitio, no un pronóstico oficial del MINSA/);
  assert.match(t, /En 10 temporadas anteriores, los casos cayeron dentro del rango 79 de cada 100 veces/);
  assert.match(t, /No se da un segundo mes: su máximo sería 10 veces su mínimo/);
});

test('avisa que puede fallar más solo cuando el país nunca tuvo tantos casos', () => {
  assert.match(dice(DOC), /nunca tuvo tantos casos/);
  assert.doesNotMatch(dice(otra({ sinPrecedente: false })), /nunca tuvo tantos casos/);
});

test('si la proyección viene fallando, su aviso va antes de cualquier explicación; los de otra cosa no van aquí', () => {
  const aviso = (codigo, t) => ({ codigo, texto: t });
  const t = dice(con({}, { avisos: [aviso('den-corte-viejo', 'Otro asunto.'), aviso('den-proyeccion-fuera', 'Acertó 5 de 12 veces. No la use.')] }));
  assert.ok(t.indexOf('Acertó 5 de 12 veces') > 0 && t.indexOf('Acertó 5 de 12 veces') < t.indexOf('En las últimas cuatro semanas'));
  assert.doesNotMatch(t, /Otro asunto/);
});

test('cuando no la hay dice por qué, y nunca muestra una cifra', () => {
  const casos = [
    [undefined, /Cargando…/], [null, /No llegó el documento/], [{ ...DOC, pais: undefined }, /todavía no la trae/],
    [con({ proyeccion: undefined, sinProyeccion: undefined }), /todavía no la trae/], [con({ proyeccion: null, sinProyeccion: 'falta una semana' }), /Hoy no se puede dar: falta una semana\./],
  ];
  for (const [doc, espera] of casos) {
    assert.match(dice(doc), espera);
    assert.doesNotMatch(dice(doc), /valor central|NaN|undefined|null/);
  }
});

test('con las semanas ya pasadas, o sin un corte nuevo en más de diez días, no se muestra', () => {
  for (const dia of ['2027-01-05', '2027-01-24']) assert.match(dice(DOC, true, Date.parse(`${dia}T17:00:00Z`)), /sus semanas ya no sirven|no se ha actualizado/);
  assert.match(dice(DOC, true, Date.parse('2027-01-03T17:00:00Z')), /valor central/);
});

test('va en los dos números del dengue y en ningún otro', () => {
  const ids = ['dengue', 'dengue-anio', 'leptospirosis', 'camas-dengue'].filter((id) => texto(detalleProyeccion({ id }, DOC, true, AHORA)));
  assert.deepEqual(ids, ['dengue', 'dengue-anio']);
});

test('apagada queda su botón, que dice que está apagada, y nada de la cifra', () => {
  const html = cuerpoProyeccion(DOC, false, AHORA).toString();
  assert.match(html, /role="switch" aria-checked="false"/);
  assert.match(cuerpoProyeccion(DOC, true, AHORA).toString(), /role="switch" aria-checked="true"/);
  assert.doesNotMatch(texto(html), /valor central|76/);
});

test('al llegar el documento se completa sola, y no le quita el foco a nadie', () => {
  const ventana = (adentro) => {
    const boton = { focos: 0, focus() { this.focos += 1; } }, caja = { innerHTML: '', ownerDocument: { activeElement: {} }, contains: () => adentro, querySelector: () => boton };
    return { boton, caja, querySelector: () => caja };
  };
  const [lejos, encima] = [ventana(false), ventana(true)];
  for (const v of [lejos, encima]) { repintaProyeccion(v, undefined, true, AHORA); repintaProyeccion(v, DOC, true, AHORA); }
  assert.match(texto(lejos.caja.innerHTML), /valor central/);
  assert.deepEqual([lejos.boton.focos, encima.boton.focos], [0, 2]);
  repintaProyeccion({ querySelector: () => null }, DOC, true, AHORA); // otra ventana abierta, o ninguna
});

const GUARDADA = { v: 1, orden: {}, plegadas: [], ocultos: {} };
test('una vista guardada antes la muestra; apagarla no la vuelve una vista personal ni la prende «Volver a la vista original»', () => {
  assert.deepEqual([undefined, false, true, 'no', 0].map((proyeccion) => revisa({ ...GUARDADA, proyeccion }).proyeccion), [true, false, true, true, true]);
  const sin = conProyeccion(DE_SIEMPRE, false);
  assert.deepEqual([seVeDeSiempre(sin), original({ ...sin, marcas: true }).proyeccion], [true, false]);
});

test('deshacer lo que cambió otra pestaña no la vuelve a prender', () => {
  const sin = conProyeccion(DE_SIEMPRE, false);
  assert.equal(deshace(sin, [[DE_SIEMPRE, { ...DE_SIEMPRE, marcas: true }]]).proyeccion, false);
  assert.equal(deshace({ ...sin, marcas: true }, [[DE_SIEMPRE, sin]]).proyeccion, true, 'y deshacer lo de esta ventana, sí');
});

globalThis.document ??= {};
/** Un navegador de mentira que solo guarda: abrirlo otra vez es crear otra vista con el mismo depósito. */
function abre(guardado) {
  const pieza = () => ({ textContent: '', replaceChildren() {}, focus() {} });
  const dialogo = { open: false, querySelector: pieza, querySelectorAll: () => [], addEventListener() {}, close() {} };
  const deposito = { getItem: (k) => guardado.get(k) ?? null, setItem: (k, x) => guardado.set(k, x), removeItem: (k) => guardado.delete(k) };
  return personal({ dialogo, redibuja() {}, pantalla: () => 1, apilada: () => false, ids: ['salud'], almacen: () => deposito, reloj: { setTimeout() {}, clearTimeout() {} }, ventanaDe: { addEventListener() {} } });
}
test('apagada una vez, sigue apagada al volver a entrar; prendida, no deja nada guardado', () => {
  const guardado = new Map(), una = abre(guardado);
  assert.equal(una.proyeccion(), true);
  una.acciones.proyeccion();
  assert.deepEqual([una.proyeccion(), abre(guardado).proyeccion()], [false, false]);
  una.acciones.proyeccion();
  assert.deepEqual([una.proyeccion(), guardado.size], [true, 0]);
});
