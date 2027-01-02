// Lo que compara la página de umbrales de los expertos con el Tablero: docs/tablero/auditoria/umbrales/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { compara, iguales } from '../../../docs/tablero/auditoria/umbrales/valida.mjs';
import { visorDe } from '../../../docs/tablero/auditoria/umbrales/visor.mjs';
import { ARREGLOS, arregla, conDice, textos } from '../../../docs/tablero/auditoria/umbrales/arreglos.mjs';
import { conFuentes, fuentes } from '../../../docs/tablero/auditoria/umbrales/pon-fuentes.mjs';
import { capturasDeAlimentos, delBanco, fichasDeAlimentos, yaEnTablero } from '../../../docs/tablero/auditoria/umbrales/alimentos.mjs';
import { conAlza, cuenta, domingo, loQueDice, porSemana } from '../../../docs/tablero/auditoria/umbrales/historia-alimentos.mjs';
import { conChira } from '../../../docs/tablero/auditoria/umbrales/chira.mjs';
import { conAlimentos, conFichas, soloFichas } from '../../../docs/tablero/auditoria/umbrales/pon-alimentos.mjs';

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
  assert.deepEqual(pide.filter((c) => !w.CAPS64[c]?.startsWith?.('data:image/')), []);
});

// --- Las fichas de la página de alimentos
const dep = (codigo, costo, cambio) => ({ codigo, conjunto: { costo, cambio, kilos: {} } }), entra = (mes) => ({ mes: 0, lima: { mes, toneladas: 1 } });
test('una semana de alimentos: el del medio, los críticos desde 10 % justo, y el ingreso sumado y no promediado', () => {
  const doc = { departamentos: [dep('01', 100, 10), dep('02', 120, 9.99), dep('03', 130, 4), dep('04', 90, -2), { codigo: '05' }], alimentos: [{ ...entra(-10), mes: 10 }, { ...entra(-9.9), mes: 9.9 }, { mes: null, mayor: { cambio: 31 } }, { mes: 12, mayor: { cambio: 7 } }] };
  const { deps, ...v } = cuenta(doc, [80, 100]);
  assert.deepEqual(v, { 'alimentos-dep-criticos': 1, 'alimentos-costo-basico': 110, 'alimentos-costo-alza': 7, 'alimentos-suben-10': 2, 'alimentos-lima-menos': 1, 'alimentos-lima-cambio': -20, 'alimentos-mayor-alza': 31 });
  assert.deepEqual(deps[0], ['01', 100, 10]);
  assert.throws(() => cuenta({ ...doc, departamentos: [] }, [1, 1]), /no se escribió nada/);
  assert.throws(() => cuenta(doc, [1, 0]), /no se escribió nada/, 'sin ingreso antes no hay porcentaje');
  assert.equal(domingo('2026-12-26'), '2026-12-20');
  assert.deepEqual(porSemana({}, {}).puntos, {});
});

test('lo que dice la página de alimentos pasa tal cual, y lo que no tiene número en un periodo no sale', () => {
  const x = (id, grande, mas = []) => ({ id, grande, que: 'q', lineas: [['Fuente', 'SIEA, MIDAGRI, al 30 dic; INEI'], ...mas] });
  const lista = (hoy) => [x('n-criticos', '0', [['Cuáles', 'Ninguno.']]), x('n-costo', 'S/\u00a01.132', [['Cambio', '+19,4\u00a0% desde el 1 nov, en la mitad de 13.']]), x('n-suben', '2', [['Cuáles', 'papa y ajo.']]), x('n-llegan-menos', '1'), x('n-ingreso', hoy), x('n-mayor', '+83\u00a0%')];
  const v = conAlza(loQueDice({ temporada: lista('−1\u00a0%'), mes: lista('−2\u00a0%'), semana: lista('−3\u00a0%'), hoy: lista('s/d') }));
  assert.deepEqual(Object.keys(v['alimentos-lima-cambio']), ['temporada', 'mes', 'semana']);
  assert.deepEqual([v['alimentos-costo-basico'].hoy.v, v['alimentos-costo-basico'].hoy.f, v['alimentos-costo-basico'].temporada.f], ['S/\u00a01\u00a0132', 'Al 30 dic', 'Del 1 nov al 30 dic']);
  assert.deepEqual([v['alimentos-costo-alza'].mes.v, v['alimentos-costo-alza'].mes.q], ['+19,4\u00a0%', 'de cambio en lo que cuesta comer lo básico, desde el 1 nov, en la mitad de 13']);
  assert.deepEqual([v['alimentos-suben-10'].mes.e, 'e' in v['alimentos-dep-criticos'].mes], ['Cuáles: papa y ajo', false]);
});

test('la comida mínima es 4 × 307 por el índice, y un mes sin ingreso publicado usa el último', () => {
  const s = delBanco({ promedio2025: { PN39445PM: 100 }, series: { PN39445PM: { 'Oct.2026': 100, 'Nov.2026': 110 }, PN01273PM: { 'Nov.2026': 6.271 }, PN02124PM: { 'Oct.2026': 1228 }, PN37696PM: { 'Nov.2026': 2701.6 } } });
  assert.deepEqual(s, { precios: [['2026-11-01', 6.27]], canasta: [['2026-10-01', 1228], ['2026-11-01', 1350.8]], sueldo: [['2026-10-01', 100], ['2026-11-01', 110]], formal: [['2026-11-01', 50]] });
});

/** Una página con lo que se cambia, en el mismo orden que la de verdad: tras las fuentes sigue código en el mismo <script>. */
const MINIMA = `<script>window.CAPS64={"v":"data:image/webp;base64,A"};</script><script>window.DATOS=${JSON.stringify({ caps: { v: {} }, kpis: [{ id: 'a', tema: 'alimentario', evid: { c: ['v'] } }, { id: 'z', tema: 'otro', nota: '}; </p>' }] }).replaceAll('<', '\\u003c')}</script>
<script>window.UMBRALES={"a":1,"z":2}</script><script>window.FUENTES={"fichas":{},"logos":{"l":"x"}};\n/* sigue */ const z = {};\n</script>`;
test('las fichas nuevas entran al final de su tema, otra vez no cambia nada, y lo que falta se nombra', () => {
  const con = { nuevas: [{ id: 'n', tema: 'alimentario', evid: { c: ['c'] } }], caps: { c: { w: 1 } }, imgs: { c: 'data:image/webp;base64,B' }, f: { enlaces: { e: {} }, fichas: { a: ['e'], n: ['e'], z: ['e'] } }, umbrales: { a: 1, n: 3, z: 2 } };
  const una = conAlimentos(MINIMA, con), w = {};
  for (const [, js] of una.matchAll(/<script>(.*?)<\/script>/gs)) runInNewContext(js, { window: w });
  assert.deepEqual([...w.DATOS.kpis].map((k) => k.id), ['a', 'n', 'z']);
  assert.deepEqual([w.DATOS.kpis[2].nota, w.FUENTES.logos.l, Object.keys(w.CAPS64).join(), Object.keys(w.UMBRALES).join()], ['}; </p>', 'x', 'v,c', 'a,n,z']);
  assert.match(una, /\};\n\/\* sigue \*\//);
  assert.equal(conAlimentos(una, con), una);
  assert.match(soloFichas(MINIMA, con.nuevas), /"id":"n"/);
  for (const [mal, dice] of [[{ umbrales: { a: 1, z: 2 } }, /sin umbral.*: n\./], [{ f: { ...con.f, fichas: { a: ['e'], z: ['e'] } } }, /sin fuente.*: n\./], [{ f: { ...con.f, enlaces: {} } }, /sin enlace/], [{ imgs: {} }, /Capturas.*: c\./]]) assert.throws(() => conAlimentos(MINIMA, { ...con, ...mal }), dice);
  assert.throws(() => conFichas([{ id: 'n', tema: 'otro' }], con.nuevas), /«n» ya es una ficha de otro tema/);
  assert.throws(() => conAlimentos('<script></script>', con), /no trae window\.DATOS/);
});

const COMPLETA = ['fuente', 'url', 'que', 'unidad', 'escala'], numero = (c) => c.desde ?? c.hasta;
const leFalta = (k) => [...COMPLETA.filter((c) => !k[c]), ...Object.entries({ pasos: k.evid.p[1], captura: k.evid.c[0] || k.evid.f, discutir: k.dano.discutir, exactitud: k.exactitud.porque, porque: k.corte.porque }).filter(([, v]) => !v).map(([n]) => n)];
const cortesDe = (k) => { const [[r]] = k.corte.rojo, [[a]] = k.corte.ambar; return [numero(a), numero(r), 'desde' in r, r.mira]; };
test('cada ficha de alimentos dice de dónde sale y qué discutir, y su color usa los mismos cortes que su nivel propuesto', () => {
  const fs = fichasDeAlimentos(), u = JSON.parse(readFileSync(new URL('../../../docs/tablero/umbrales/umbrales.json', import.meta.url), 'utf8'));
  assert.equal(new Set(fs.map((k) => k.id)).size, 25);
  for (const k of fs) { assert.deepEqual(leFalta(k), [], k.id); assert.doesNotMatch(JSON.stringify(k), /undefined|NaN|null,null/, k.id); }
  assert.deepEqual([...new Set(fs.filter((k) => k.cada === 'semana').map((k) => u[k.id].periodo))].sort(), ['en cuatro semanas', 'por persona al mes'], 'comparan cuatro semanas, no una');
  const con = fs.filter((k) => k.corte.rojo.length), sin = fs.filter((k) => !k.corte.rojo.length);
  for (const k of con) assert.deepEqual(cortesDe(k), [...u[k.id].nivel, k.peor === 'sube', u[k.id].mira], k.id);
  assert.deepEqual(sin.map((k) => [k.id, /^Sin color a propósito/.test(k.corte.porque)]), [['alimentos-costo-basico', true]]);
});
test('las marcas de cada captura caen dentro de la hoja y de su detalle', () => {
  const fuera = ([x, y, w, h]) => Math.min(x, y) < 0 || Math.max(x + w, y + h) > 1;
  assert.deepEqual(Object.values(capturasDeAlimentos('x')).flatMap((c) => [...c.m, ...c.z.m]).filter(fuera), []);
});

test('la página publicada trae las fichas de alimentos tal como salen de sus archivos', () => {
  const html = readFileSync(new URL('../../../docs/tablero/auditoria/umbrales-del-semaforo.html', import.meta.url), 'utf8');
  assert.ok(conAlimentos(html) === html, 'faltan fichas o cambió un archivo: correr pon-alimentos.mjs, arreglos.mjs y prueba-pagina.mjs');
});
test('dos fichas de antes que la página de alimentos muestra ya no dicen que el Tablero no las tiene, y nada más de ellas cambia', () => {
  const vieja = { id: 'precio-alimentos-anual', tema: 'alimentario', puntos: [['2026-10-01', 5], ['2026-11-01', 7.37]], corte: { rojo: [1] } };
  const { hoy, mes } = yaEnTablero(vieja);
  assert.deepEqual([hoy.v, hoy.f, 'solo' in hoy, mes.solo], ['+7,4\u00a0%', 'nov 2026', false, 1]);
  assert.equal(yaEnTablero({ ...vieja, id: 'precio-papa' }), null);
});
test('el Chira en Sullana lleva el corte provisional de su umbral propuesto, y la represa sigue sin color', () => {
  const umbrales = JSON.parse(readFileSync(new URL('../../../docs/tablero/umbrales/umbrales.json', import.meta.url), 'utf8'));
  const vieja = { id: 'caudal-sullana', puntos: [['2026-12-30', 3060]], corte: { rojo: [], ambar: [], mejora: [], estado: 'propuesta', porque: 'Sin color' } };
  const { corte, puntos, dano, enlaces } = conChira(vieja, umbrales);
  assert.match(dano.enlace.join(), /1850.*regionpiura\.gob\.pe\/datosh\/pdf\/2026-03-12$/, 'el caudal se cita del operador, no de la noticia, que no lo dice');
  assert.doesNotMatch(enlaces.join(), /1850/);
  assert.deepEqual([corte.ambar, corte.rojo], [[[{ mira: 'valor', desde: 1800 }]], [[{ mira: 'valor', desde: 2500 }]]]);
  assert.match(corte.porque, /^Provisional/);
  assert.deepEqual([corte.estado, puntos], ['propuesta', vieja.puntos], 'no es una decisión guardada ni cambia el dato');
  for (const id of ['poechos-descarga', 'poechos-entrada']) assert.deepEqual(conChira({ ...vieja, id }, umbrales), { ...vieja, id });
  assert.doesNotMatch(JSON.stringify(umbrales), /claude\.ai/, 'un enlace que solo abre su dueño no es un sustento');
});
test('el Chira en Sullana dice en cada periodo lo mismo que el Tablero, con el mismo color', () => {
  const html = readFileSync(new URL('../../../docs/tablero/auditoria/umbrales-del-semaforo.html', import.meta.url), 'utf8'), i = html.indexOf('window.DATOS=') + 13;
  const { puntos, visor } = JSON.parse(html.slice(i, html.indexOf('</script>', i)).replace(/;?\s*$/, '')).kpis.find((k) => k.id === 'caudal-sullana');
  const BASE = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8')), datosHasta = `${puntos.at(-1)[0]}T12:00:00Z`;
  const tramo = (n) => { const l = puntos.slice(-n); return { valor: Math.max(...l.map((p) => p[1])), desde: l[0][0], hasta: l.at(-1)[0] }; };
  const fila = { id: 'caudal-maximo:PECHP-SULLANA', nombre: 'Caudal, máximo en 24 horas', dimension: 'rios', clase: 'observado', institucion: 'PECHP', fuente: 'pechp-chira-piura', unidad: 'm3/s', denominador: null, anterior: null, enlace: null, motivo: null, nivel: null, datosHasta, estado: 'vigente', ambito: { nivel: 'estacion', codigo: 'PECHP-SULLANA', nombre: 'Río Chira, Sullana (Piura)' }, valor: puntos.at(-1)[1], periodos: { temporada: tramo(Infinity), mes: tramo(28), semana: tramo(7) } };
  const doc = { ...BASE, generadoEn: `${puntos.at(-1)[0]}T16:00:00Z`, indicadores: [fila], fuentes: [{ ...BASE.fuentes[0], id: 'pechp-chira-piura', estado: 'ok', datosHasta, maxAtrasoHoras: 36 }] };
  const tablero = visorDe(doc, ['caudal-sullana']).fichas['caudal-sullana'];
  assert.deepEqual(Object.keys(visor), ['temporada', 'mes', 'semana', 'hoy']);
  const junto = (t, de) => Object.fromEntries(Object.entries(t).map(([p, x]) => [p, de(x)]));
  assert.deepEqual(junto(visor, (x) => [x.v, x.q, x.c, x.d.toLowerCase(), x.k.toLowerCase()]), junto(tablero, (x) => [x.dicho, x.que, x.semaforo.color, x.semaforo.dice, x.semaforo.corte]));
  const conUno = (v) => conChira({ id: 'caudal-sullana', puntos: [['2026-12-30', v]], corte: {} }, { 'caudal-sullana': { nivel: [1800, 2500] } }).visor.hoy;
  assert.deepEqual([1799, 1800, 2499, 2500].map((v) => conUno(v).c), ['verde', 'ambar', 'ambar', 'rojo']);
  assert.equal('k' in conUno(1799), false);
});
