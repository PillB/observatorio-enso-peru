// Las frases que resumen una comparación dicen lo que permite su intervalo (historico-lectura.js). Se corre con
// `node --test` (la lanza tests/test_historico.py).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { it } from 'node:test';

import * as L from '../../../public/assets/js/historico-lectura.js';

const ROOT = new URL('../../../', import.meta.url);
const v = JSON.parse(readFileSync(new URL('public/assets/historico/resumen.json', ROOT))).validacion;
const nino = (rr, ic) => ({ prueba: [2016, 2025], aniosNinoPrueba: [2016, 2018, 2022, 2023], nino: { departamento: { grupos: [{ clase: 'sin diferencia clara', rrPrueba: 9, rrPruebaIC: [8, 10] }, { clase: 'mayor', rrPrueba: rr, rrPruebaIC: ic }] } } });

it('de qué lado queda un intervalo: tocar el valor neutro no es quedar a un lado', () => {
  assert.deepEqual([[1.01, 2], [1, 2], [0.5, 1], [0.5, 0.99], [null, 2], undefined].map((x) => L.side(x)), [1, 0, 0, -1, 0, 0]);
  assert.deepEqual([[0.01, 0.1], [-0.1, 0.1], [-0.2, -0.1]].map((x) => L.side(x, 0)), [1, 0, -1]);
});

it('solo dice que el efecto de El Niño se repitió si el intervalo queda sobre 1', () => {
  assert.match(L.ninoReplica(nino(1.21, [0.92, 1.61])), /no alcanzan para confirmar que el efecto se repitió .*1,21 veces.*0,92–1,61.*incluye 1/);
  assert.match(L.ninoReplica(nino(1.5, [1.1, 2])), /^el efecto se repitió en 2016-2025 \(1,50 veces/);
  assert.match(L.ninoReplica(nino(0.6, [0.4, 0.9])), /ocurrió lo contrario/);
  assert.equal(L.ninoReplica(nino(null, [null, null])), '');
  assert.equal(L.ninoReplica(null), '');
});

it('con los datos publicados, el sitio no afirma que el efecto de El Niño se repitió', () => {
  const g = v.nino.departamento.grupos.find((x) => x.clase === 'mayor');
  assert.ok(g.rrPruebaIC[0] < 1 && g.rrPruebaIC[1] > 1, 'si esto cambia, la frase cambia sola: revise la documentación');
  assert.match(L.ninoReplica(v), /no alcanzan para confirmar/);
});

it('las tres formas de medir El Niño: nombra en cuáles departamentos coincide cada una', () => {
  const s = L.ninoMetodos(v.sensibilidadNino);
  assert.match(s, /en 8 departamentos \(/);
  assert.match(s, /por grado de ICEN, también en todos/);
  assert.match(s, /con la regla anterior, solo en Piura y Tumbes\.$/);
  const row = (nombre, a, b) => ({ codigo: nombre, nombre, razonIC: [1.2, 3], porGradoICENIC: a, razonReglaAnteriorIC: b });
  assert.match(L.ninoMetodos([row('A', [0.9, 2], [0.9, 2]), { ...row('Perú', [2, 3], [2, 3]), codigo: 'PE' }]), /en 1 departamentos \(A\).*ICEN, en ninguno.*anterior, en ninguno/);
  assert.equal(L.ninoMetodos([]), '');
});

it('el inventario del INGEMMET no se anuncia como mejor para las emergencias graves', () => {
  const s = L.inventario(v);
  assert.match(s, /hasta 2015 ordenan los distritos mejor que la frecuencia histórica para todas las emergencias \(AUC 0,62 frente a 0,55\)/);
  const tie = s.split('sin diferencia clara')[1];
  assert.match(tie, /con fallecidos o desaparecidos \(AUC 0,61 frente a 0,61\)/);
  assert.match(tie, /con fallecidos o 10 o más viviendas destruidas/);
  const one = (ic) => ({ inventario: { hasta: 2015, pruebas: [{ emergencias: 'todas', aucInventario: 0.6, aucFrecuencia: 0.5, diferencia: 0.1, diferenciaIC: ic }] } });
  assert.match(L.inventario(one([-0.2, -0.1])), /distritos peor que ella para todas/);
  assert.doesNotMatch(L.inventario(one([-0.01, 0.2])), /mejor/);
  assert.equal(L.inventario({}), '');
});

it('la tarjeta de Mi zona solo dice «más» o «menos» si el intervalo lo permite', () => {
  // Providencia (Amazonas), con 2 años con daños, salía como «Unas 7 veces más».
  assert.equal(L.ninoTarjeta(6.5, [0.4, 103.9])[0], 'Sin diferencia clara');
  assert.deepEqual(L.ninoTarjeta(3.555, [2.332, 5.418]), ['Más lugares con daños', 'que en las demás temporadas: 3,6 veces (IC 95 %: 2,3–5,4)']);
  assert.equal(L.ninoTarjeta(0.4, [0.2, 0.8])[0], 'Menos lugares con daños');
  assert.deepEqual(L.ninoTarjeta(null, null), ['—', 'sin datos suficientes']);
});

it('une listas como se habla', () => {
  assert.equal(L.list(['Lima', 'Ica']), 'Lima e Ica');
  assert.equal(L.list(['Piura', 'Tumbes']), 'Piura y Tumbes');
  assert.equal(L.list(['agua', 'hielo']), 'agua y hielo');
  assert.equal(L.list(['x']), 'x');
});
