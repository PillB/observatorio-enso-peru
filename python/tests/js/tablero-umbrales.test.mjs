// Lo que compara la página de umbrales de los expertos con el Tablero: docs/tablero/auditoria/umbrales/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { compara, iguales } from '../../../docs/tablero/auditoria/umbrales/valida.mjs';
import { visorDe } from '../../../docs/tablero/auditoria/umbrales/visor.mjs';
import { ARREGLOS, arregla, conDice, textos } from '../../../docs/tablero/auditoria/umbrales/arreglos.mjs';
import { conFuentes, fuentes } from '../../../docs/tablero/auditoria/umbrales/pon-fuentes.mjs';

const DIA = 864e5, dia = (s, mas = 0) => new Date(Date.parse(`${s}T00:00:00Z`) + mas * DIA).toISOString().slice(0, 10);
/** El documento de ejemplo con el dengue de una temporada inventada: siete semanas cerradas de 1000, 2000… 7000 casos y la que va, con 500. */
function documento() {
  const doc = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
  const de = doc.indicadores[0], generadoEn = '2026-12-30T16:00:00Z', datosHasta = '2026-12-29T17:00:00Z';
  const valores = [...Array(61).fill(100), 1000, 2000, 3000, 4000, 5000, 6000, 7000];
  const fila = (familia, nombre, valor, mas = {}) => ({ ...de, id: `${familia}:PE`, familia, dimension: 'enfermedades', nombre, unidad: 'casos', fuente: 'cdc-dengue', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, datosHasta, estado: 'vigente', ...mas });
  return { ...doc, generadoEn, indicadores: [
    fila('dengue-se', 'Casos de dengue, del 13/12 al 19/12', 7000, { serie: { desde: dia('2026-11-01', -7 * 61), dias: 7, valores, incompletos: 1 } }),
    fila('dengue-a-hoy', 'Casos de dengue desde el 01/11, al 29/12', 28500),
  ] };
}

test('la ficha del dengue lleva el total desde noviembre hasta hoy, y la última semana cerrada aparte', () => {
  const { 'dengue-se': f } = visorDe(documento(), ['dengue-se']).fichas;
  assert.equal(f.temporada.dicho, '28\u00a0500');
  assert.deepEqual([f.temporada.desde, f.temporada.hasta], ['2026-11-01', '2026-12-29']);
  assert.deepEqual([f.semana.dicho, f.semana.desde], ['6000', '2026-12-06']);
  assert.equal(f.mes.dicho, '18\u00a0000');
  assert.equal(f.hoy, undefined, 'una fuente semanal no tiene cifra de un día');
});

test('la página que abre con una semana no coincide con el Tablero; con el total, sí', () => {
  const visor = visorDe(documento(), ['dengue-se']);
  assert.deepEqual(compara({ 'dengue-se': '6000' }, visor).map((f) => f.igual), [false]);
  assert.deepEqual(compara({ 'dengue-se': '28 500' }, visor).map((f) => f.igual), [true]);
  assert.deepEqual(compara({}, visor).map((f) => f.igual), [false], 'una ficha sin número no pasa');
});

test('dos cifras son iguales con los decimales de la que muestra menos, sin mirar moneda ni separador', () => {
  assert.ok(iguales('125.296', '125 296') && iguales('S/ 2,54', '2,54') && iguales('60 %', '60,04') && iguales('+8 %', '8'));
  assert.ok(!iguales('125 296', '21 586') && !iguales('73,9 %', '71,8') && !iguales('−8 %', '8') && !iguales('', '0') && !iguales('s/d', '5'));
});

const FICHAS = (ids) => `<style></style><script>window.DATOS={"kpis":${JSON.stringify(ids.map((id) => ({ id })))}}</script><script>x=\`<div class="cab"><div><h2>\${esc(nom(k))}</h2>\`</script>`;
test('cada ficha queda con su institución y su enlace al lado del nombre, y sin ellos no se escribe la página', () => {
  const sale = conFuentes(FICHAS(['dengue-se']));
  assert.match(sale, /<div class="tit"><h2>\$\{esc\(nom\(k\)\)\}<\/h2>\$\{window\.fuentesV\(k\.id\)\}<\/div>/);
  assert.throws(() => conFuentes(FICHAS(['dengue-se', 'una-nueva'])), /una-nueva/);
  assert.throws(() => conFuentes(FICHAS(['dengue-se']).replace('class="cab"', 'class="otra"')), /La página cambió/);
  assert.throws(() => conFuentes(sale), /La página cambió/, 'no se pone dos veces');
});

test('las fuentes apuntan a una institución que existe y a una página, no a la dirección de un servicio de datos', () => {
  const { enlaces, instituciones, fichas } = fuentes();
  for (const [id, son] of Object.entries(fichas)) for (const e of son) assert.ok(instituciones[enlaces[e]?.institucion], `${id}: ${e}`);
  for (const { url } of Object.values(enlaces)) assert.ok(/^https:\/\//.test(url) || url === 'http://met.igp.gob.pe/datos/ICEN.txt', url);
  for (const { url } of Object.values(enlaces)) assert.ok(!/\/ows$|senamhi\.gob\.pe\/$/.test(url), `${url} no muestra el dato`);
  assert.match(enlaces[fichas['rio-umbral'][0]].url, /estaciones_monitoreo/);
});

/** Una lista, una colección, un buscador o una portada: ahí el experto todavía tendría que encontrar el reporte. */
const NO_ES_EL_REPORTE = [/^https?:\/\/[^/?#]+\/?$/, /\/colecciones\//, /\/informes-publicaciones\//, /\/(noticias|normas-legales|emergencias|reportes)\/?$/, /\/(dataset|datasets)\//, /avisos-meteorologicos$/, /\/datosh$/, /portalidesep/];
const noEsElReporte = (url) => NO_ES_EL_REPORTE.some((r) => r.test(url));
test('cada enlace abre el archivo, la nota o el visor del dato, no la lista donde buscarlo', () => {
  assert.ok(noEsElReporte('https://www.gob.pe/institucion/pae/noticias') && noEsElReporte('https://portal.indeci.gob.pe/emergencias/') && noEsElReporte('https://global-flood.emergency.copernicus.eu/'));
  assert.deepEqual(Object.values(fuentes().enlaces).map((e) => e.url).filter(noEsElReporte), []);
});

test('desde la tercera fuente van en una lista que se abre, y ninguna se pierde', () => {
  const ventana = { DATOS: { kpis: [{ id: 'afectados-lluvias', url: 'x' }] }, FUENTES: { ...fuentes(), logos: {} } };
  runInNewContext(readFileSync(new URL('../../../docs/tablero/auditoria/umbrales/fuentes.js', import.meta.url), 'utf8'), { window: ventana });
  const html = ventana.fuentesV('afectados-lluvias'), [vista, lista] = html.split('<details'), cuantos = (t) => t.match(/<a /g).length;
  assert.equal(cuantos(vista), 2);
  assert.equal(cuantos(vista) + cuantos(lista), ventana.FUENTES.fichas['afectados-lluvias'].length);
  assert.match(html, /suma varios reportes/);
  assert.match(ventana.DATOS.kpis[0].url, /REPORTE-COMPLEMENTARIO/);
});

const enDisco = (n) => readFileSync(new URL(`../../../docs/tablero/auditoria/umbrales/${n}`, import.meta.url), 'utf8');
function union() { const w = {}; runInNewContext(enDisco('memoria.js'), { window: w }); return (...a) => JSON.parse(JSON.stringify(w.UnionTresVias(...a), (_, v) => (v?.constructor?.name === 'Set' ? [...v] : v))); }
const caja = (borr = {}, guard = {}, base = {}) => ({ borr, guard, base });
const corte = (minimo, guardado) => ({ minimo, guardado });

test('dos pestañas: guardar en una no borra lo que se guardó en la otra', () => {
  const sale = union()(caja(), caja({}, { lepto: corte(72, 'T2') }), caja({}, { dengue: corte(71, 'T1') }));
  assert.deepEqual(sale.guard, { dengue: corte(71, 'T1'), lepto: corte(72, 'T2') });
});
test('el mismo corte guardado en las dos: queda el último, venga de donde venga', () => {
  const u = union(), viejo = corte(1, 'T1'), nuevo = corte(2, 'T2');
  assert.deepEqual(u(caja(), caja({}, { a: viejo }), caja({}, { a: nuevo })).guard.a, nuevo);
  assert.deepEqual(u(caja(), caja({}, { a: nuevo }), caja({}, { a: viejo })).guard.a, nuevo);
});
test('un borrador que se está escribiendo no lo cambia ni lo quita otra pestaña; uno que se quitó aquí no vuelve', () => {
  const u = union(), mio = caja({ a: corte(80) });
  const uno = u(caja(), mio, caja());
  assert.deepEqual(uno.mios, ['a']);
  assert.equal(u(mio, mio, caja({ a: corte(90) }), new Set(['a'])).borr.a.minimo, 80);
  assert.equal(u(mio, mio, caja(), new Set(['a'])).borr.a.minimo, 80);
  assert.equal(u(mio, caja(), mio, new Set(['a'])).borr.a, undefined);
});
test('unir dos veces lo mismo no cambia nada: dos pestañas no se contestan sin fin', () => {
  const u = union(), a = caja({ z: corte(3) }, { b: corte(1, 'T1'), a: corte(2, 'T2') }, { z: 'T0' }), b = caja({}, { a: corte(2, 'T2'), b: corte(1, 'T1') });
  const { mios, ...una } = u(caja(), a, b), { mios: _, ...dos } = u(una, una, una, new Set(mios));
  assert.equal(JSON.stringify(una), JSON.stringify(dos));
  const { mios: m2, ...otra } = u(caja(), caja({}, b.guard), caja(a.borr, a.guard, a.base));
  assert.equal(JSON.stringify(una.guard), JSON.stringify(otra.guard), 'las dos pestañas escriben lo mismo, letra por letra');
});

/** Una página mínima con cada sitio que los arreglos buscan, escrito a mano y no sacado de ellos salvo el texto exacto que reemplazan. */
const PAGINA = `<style></style><script>window.DATOS={"kpis":[{"id":"precio-papa"}]}</script>\n<script>window.FUENTES={}</script><script>{\nconst M = window.Motor;\n${ARREGLOS.map((a) => a[2]).filter((x) => !/^</.test(x)).join('\n')}\n}</script><button id="cargar">`;
test('los arreglos se ponen una vez, y si la página cambió dicen cuál no halló su sitio', () => {
  const d = { fichas: { 'precio-papa': { dice: 'S/ 4,33 <b>' } }, comunes: {} }, una = conDice(ARREGLOS.reduce((h, a) => (h.includes(a[1]) ? h : h.replace(a[2], () => a[3](a[2]))), PAGINA), d);
  assert.equal(conDice(una, d), una);
  assert.match(una, /4,33 &lt;b&gt;|4,33 \\u0026lt;b/);
  assert.throws(() => arregla(PAGINA.replace('tramoT(r)', 'tramoT(k, r)')), /fecha que no ha llegado.*0 veces.*no se escribió nada/s);
  assert.throws(() => arregla(PAGINA), /que la página no tiene/, 'una ficha que se quitó de la página se nota');
});

test('lo que dice cada reporte tiene su texto, y un visor lo avisa', () => {
  const d = JSON.parse(enDisco('que-dice.json')), t = textos(d);
  for (const [id, x] of Object.entries(t)) assert.ok(x && x !== 'undefined', id);
  assert.match(t['precio-papa'], /4,33.*30 de diciembre.*varios días/);
  for (const [id, x] of Object.entries(d.fichas)) assert.ok(fuentes().fichas[id], id) || assert.ok(!x.enlace || fuentes().fichas[id].includes(x.enlace), id);
});

test('la página de verdad tiene todos los arreglos, una fuente por ficha y sus capturas adentro', () => {
  const html = readFileSync(new URL('../../../docs/tablero/auditoria/umbrales-del-semaforo.html', import.meta.url), 'utf8');
  assert.ok(arregla(html) === html, 'faltan arreglos o que-dice.json cambió: correr arreglos.mjs y prueba-pagina.mjs');
  const w = {}, f = fuentes().fichas;
  for (const [, js] of html.matchAll(/<script>(window\.(?:DATOS|CAPS64)=.*?)<\/script>/gs)) runInNewContext(js, { window: w });
  const kpis = Object.values(w.DATOS.kpis), pide = [...new Set(kpis.flatMap((k) => k.evid?.c || []))];
  assert.deepEqual(kpis.map((k) => k.id).filter((id) => !f[id]?.length), []);
  assert.ok(pide.length > 40, `${pide.length} capturas citadas`);
  assert.deepEqual(pide.filter((c) => !(w.CAPS64[c] || w.CAPS64[`${c}-z`])?.startsWith?.('data:image/')), []);
});
