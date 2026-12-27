// La página de dengue por distrito y su línea en «Lo que viene», sin navegador: node --test python/tests/js/tablero-dengue.test.mjs
// Los documentos son los ejemplos del contrato, que escribe el programa de verdad con casos inventados.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), CONTRATO = new URL('../../../docs/tablero/contrato/ejemplos/', import.meta.url);
const de = (m) => import(new URL(`publico/${m}.js`, JS));
const [textos, vistas, mapa, { Geografia, pide }, aciertos, { tarjeta }] = await Promise.all(['dengue-textos', 'dengue-vistas', 'dengue-mapa', 'dengue-geo', 'dengue-aciertos', 'dengue-tarjeta'].map(de));
const { TARJETAS } = await import(new URL('tarjetas.js', JS));
const lee = (n) => JSON.parse(readFileSync(new URL(n, CONTRATO), 'utf8'));
const DOC = lee('dengue.json'), RESUMEN = lee('dengue-resumen.json');
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const DIA = 864e5, lima = (dia, h = 12) => Date.parse(`${dia}T00:00:00Z`) + (h + 5) * 3600e3;

test('la lista deja de servir a los once días del corte, o al pasar su periodo, contados en Lima', () => {
  const doc = { corte: '2026-12-24', periodo: { desde: '2026-12-27', hasta: '2027-01-23' } };
  assert.equal(textos.caduca(doc, lima('2027-01-03', 23.9)), null); // 4 de enero en UTC, todavía 3 en Lima
  assert.match(textos.caduca(doc, lima('2027-01-04', 0)), /son del 24 dic, hace 11 días/);
  assert.equal(textos.caduca({ ...doc, corte: '2027-01-20' }, lima('2027-01-23', 23)), null);
  assert.match(textos.caduca({ ...doc, corte: '2027-01-20' }, lima('2027-01-24', 0)), /del 27 dic al 23 ene, que ya pasaron/);
});

test('los números se leen como en el resto del tablero, y lo que no se sabe no es cero', () => {
  assert.deepEqual([999, 1504, 1124772, 2.5].map((n) => textos.miles(n)), ['999', '1\u00a0504', '1\u00a0124\u00a0772', '3']);
  assert.deepEqual([{ casos: 12, oMas: false }, { casos: 12, oMas: true }, { casos: 0, oMas: true }, { casos: 0, oMas: false }].map(textos.conteo), ['12', '12 o más', '1 o más', '0']);
  assert.deepEqual([textos.parte(0.556), textos.parte(0), textos.parte(null)], ['56\u00a0%', '0\u00a0%', 'Sin dato']);
  assert.equal(textos.puntos([0.007, -0.0002, 0.011]), '0,7 puntos (entre 0,0 y 1,1)');
  assert.equal(textos.puntos([-0.012, -0.031, 0.004]), '\u22121,2 puntos (entre \u22123,1 y 0,4)');
  assert.deepEqual([[], ['2023'], ['2023', '2024'], ['2021', '2023', '2024']].map(textos.enumera), ['', '2023', '2023 y 2024', '2021, 2023 y 2024']);
});

test('cada orden baja por lo que dice; los empates quedan como vienen y el filtro deja solo el departamento', () => {
  const f = (codigo, esperado, poblacion, guarda) => ({ codigo, esperado, por100mil: poblacion / 1000, contexto: { poblacion, guarda } }); // lo notificado, al revés
  const doc = { alto: [f('150101', 900, 900000, 5), f('200101', 700, 10000, 5), f('200102', 700, 70000, 80)] };
  const codigos = (o) => vistas.filas(doc, '', o).map((x) => x.codigo);
  assert.deepEqual(codigos(), ['150101', '200101', '200102']);
  assert.deepEqual(codigos({ orden: 'tasa' }), ['200101', '200102', '150101']);
  assert.deepEqual(codigos({ orden: 'agua' }), ['200102', '150101', '200101']);
  assert.deepEqual(codigos({ depto: '20' }), ['200101', '200102']);
  assert.deepEqual(doc.alto.map(textos.tasa), [100, 7000, 1000]);
});

test('ordenada por habitante, cada fila muestra el número que la ordena y se dice que solo compara a los de la lista', () => {
  const con = (orden) => plano(vistas.lista('', DOC.alto.slice(0, 1), { completa: true, nombre: '', orden }));
  assert.match(con('tasa'), /Se ordenan solo los distritos de esta lista\. Fuera de ella puede haber otros con un número mayor\. Este orden no se probó aparte.*entre 3 500 y 16 000; 620 por cada 100 000 habitantes/);
  assert.doesNotMatch(con('casos'), /por cada|Se ordenan/);
});

test('la tabla sale con las quince primeras y dice cuántas faltan; vacía, no dice que no haya dengue', () => {
  const con = (n, completa = false) => String(vistas.lista('', DOC.alto.slice(0, n), { completa, nombre: '' }));
  const cuenta = (x) => (x.match(/<tr data-cod/g) || []).length;
  assert.deepEqual([15, 16, 50].map((n) => cuenta(con(n))), [15, 15, 15]);
  assert.doesNotMatch(con(15), /data-mas/);
  assert.match(con(16), /Ver el que falta/);
  assert.match(con(50), /Ver los otros 35/);
  assert.equal(cuenta(con(50, true)), 50);
  assert.match(plano(vistas.lista('', [], { completa: false, nombre: 'Tacna' })), /Ningún distrito de Tacna está en esta lista\. Eso no quiere decir que no haya dengue ahí/);
});

test('cada fila dice su rango, sus casos y por qué está, y el nombre raro de la fuente no se vuelve página', () => {
  const alto = plano(vistas.lista('', DOC.alto.slice(0, 1), { completa: true, nombre: '' }));
  assert.match(alto, /San Juan de Lurigancho Lima, Lima\. 1 124 772 habitantes 7 000 entre 3 500 y 16 000 1 504 en las 4 anteriores, 181 Unas 41 000 viviendas/);
  const entra = plano(vistas.lista('puede-empezar', DOC.entra.slice(0, 1), { completa: true, nombre: '' }));
  assert.match(entra, /29 de cada 100 A menos de 60 km se estiman 180 casos/);
  const raro = { ...DOC.alto[0], nombre: '<img src=x onerror=alert(1)>' };
  assert.doesNotMatch(String(vistas.lista('', [raro], { completa: true, nombre: '' })), /<img/);
});

test('«¿y el mío?»: sin departamento dice cuántos más hay; con uno, los nombra y cuenta los de la otra lista', () => {
  assert.match(plano(vistas.otros(DOC, '', '', '')), /Hay 405 distritos más con 10 casos o más, en gris en el mapa/);
  const depto = '20', suyos = DOC.otros.filter((f) => f.departamento === 'Piura'), entra = DOC.entra.filter((f) => f.departamento === 'Piura');
  const texto = String(vistas.otros(DOC, '', depto, 'Piura'));
  assert.ok(suyos.length > 3 && entra.length > 0);
  assert.equal((texto.match(/<tr data-cod/g) || []).length, suyos.length);
  assert.match(plano(texto), new RegExp(`En Piura, «Puede empezar un brote» tiene ${entra.length} distrito`));
  assert.match(texto, /href="#\/publico\/dengue\/puede-empezar\/20"/);
  assert.match(String(vistas.otros(DOC, 'puede-empezar', depto, 'Piura')), /href="#\/publico\/dengue\/20">«Más casos esperados»/);
});

test('en «puede empezar» los distritos con más casos también están: en gris, en la cuenta y en la tabla de su departamento', () => {
  const primero = DOC.alto[0].codigo, codigos = (v) => vistas.grises(DOC, v).map((f) => f.codigo);
  assert.deepEqual([codigos('').length, codigos('puede-empezar').length], [405, 455]);
  assert.ok(codigos('puede-empezar').includes(primero) && !codigos('').includes(primero));
  assert.match(plano(vistas.otros(DOC, 'puede-empezar', '', '')), /Hay 455 distritos más con 10 casos o más/);
  const lima = String(vistas.otros(DOC, 'puede-empezar', '15', 'Lima')), filas = [...lima.matchAll(/<tr data-cod="(\d+)"/g)].map((m) => m[1]);
  assert.equal(filas[0], primero);
  const esperados = filas.map((c) => [...DOC.alto, ...DOC.otros].find((f) => f.codigo === c).esperado);
  assert.deepEqual(esperados, [...esperados].sort((a, b) => b - a));
});

test('la dirección guarda la lista y el departamento, y lo que no existe abre la primera', () => {
  const casos = { '': ['', ''], 20: ['', '20'], 'puede-empezar': ['puede-empezar', ''], 'puede-empezar/08': ['puede-empezar', '08'], 'aciertos/15': ['aciertos', '15'], constructor: ['', ''], '__proto__/20': ['', '20'], 'puede-empezar/99': ['puede-empezar', ''], '26': ['', ''], '00': ['', ''] };
  for (const [resto, [vista, depto]] of Object.entries(casos)) assert.deepEqual(vistas.pedido(resto), { vista, depto }, resto);
  for (const resto of ['', '20', 'puede-empezar', 'puede-empezar/08', 'aciertos/15']) { const p = vistas.pedido(resto); assert.equal(vistas.direccion(p.vista, p.depto), resto); }
  assert.deepEqual([...String(vistas.menu('puede-empezar', '08')).matchAll(/href="([^"]+)" (aria-current)?/g)].map((m) => [m[1], !!m[2]]),
    [['#/publico/dengue/08', false], ['#/publico/dengue/puede-empezar/08', true], ['#/publico/dengue/aciertos/08', false]]);
});

test('quien no ve la pantalla oye cuántos distritos quedaron, cuántos más tienen casos y en qué orden', () => {
  const entra = DOC.entra.filter((f) => f.codigo.startsWith('20')).length, mas = [...DOC.alto, ...DOC.otros].filter((f) => f.codigo.startsWith('20')).length;
  assert.equal(vistas.dicho(DOC, 'puede-empezar', { depto: '20', orden: 'agua', nombre: 'Piura' }), `Piura: ${entra} distritos en esta lista y ${mas} más con casos. Orden: viviendas que guardan agua.`);
  assert.equal(vistas.dicho(DOC, '', { depto: '', orden: 'casos', nombre: '' }), 'Todo el país: 50 distritos en esta lista y 405 más con casos. Orden: casos esperados.');
});

test('la nota de cada lista dice lo notificado y lo estimado, y cuántas marcas resultan', () => {
  assert.match(plano(vistas.VISTAS[''].nota(DOC)), /se notificaron 78 029 casos del 22 nov al 19 dic; .* serían unos 87 000\. En las cuatro semanas anteriores fueron 44 577/);
  assert.match(plano(vistas.VISTAS['puede-empezar'].nota(DOC)), /menos de 10 casos del 22 nov al 19 dic .* 10 % o más de llegar a 30 del 27 dic al 23 ene, .* empezó en 14 de cada 100 marcados/);
  const con = (...x) => vistas.VISTAS['puede-empezar'].tamanos({ entra: x.map((de100) => ({ de100 })) }).map(([n]) => n);
  assert.deepEqual([con(23, 10, 29, 10), con(10), con()], [[10, 29], [10], []]);
});

test('en enero, si a la fuente le falta una semana, no hay total notificado: ni un cero ni un «null»', () => {
  const nota = (cambios) => plano(vistas.VISTAS[''].nota({ ...DOC, pais: { ...DOC.pais, ...cambios } }));
  const sin = nota({ ultimas4: null, anteriores4: null });
  assert.match(sin, /No hay un total de casos notificados del 22 nov al 19 dic: a la fuente le falta alguna de esas semanas\. Se estiman unos 87 000 en todo el país, contra unos 45 000/);
  assert.match(nota({ anteriores4: null }), /se notificaron 78 029 .* En las cuatro semanas anteriores se estiman unos 45 000, porque a la fuente le falta alguna semana/);
  for (const t of [sin, nota({ anteriores4: null })]) assert.doesNotMatch(t, /null|\b0 casos|fueron 0/);
});

test('la leyenda muestra tamaños redondos que caben en el mapa de hoy, no unos fijos', () => {
  assert.deepEqual([7000, 5000, 4999, 2800, 1000, 560, 200].map(vistas.redonda), [5000, 5000, 2000, 2000, 1000, 500, 200]);
  const con = (esperado) => vistas.VISTAS[''].tamanos({ alto: [{ esperado }] }).map(([n]) => n);
  assert.deepEqual([con(7000), con(2800), con(40)], [[1000, 5000], [500, 2000], [200, 1000]]);
});

// --- El mapa ------------------------------------------------------------------------------------------------------------

test('el área del círculo dice cuánto, y ninguno es tan chico que no se vea', () => {
  assert.equal(mapa.radio(4000, 4000) / mapa.radio(1000, 4000), 2);
  assert.ok(mapa.radio(0, 4000) >= 3);
});

test('los círculos salen del mayor al menor, sin los distritos que no tienen punto, y se toca el más cercano', () => {
  const c = mapa.circulos([{ codigo: 'a', v: 1 }, { codigo: 'b', v: 9 }, { codigo: 'sin-punto', v: 5 }], { a: [0, 0], b: [100, 0] }, { valor: (f) => f.v, max: 9, unidad: 1 });
  assert.deepEqual(c.map((x) => x.codigo), ['b', 'a']);
  assert.equal(mapa.cercano(c, 10, 0, 14).codigo, 'a');
  assert.equal(mapa.cercano(c, 40, 0, 14), null);
  const encima = [{ codigo: 'grande', x: 0, y: 0, r: 17 }, { codigo: 'chico', x: 5, y: 0, r: 4 }];
  assert.equal(mapa.cercano(encima, 5, 0, 14).codigo, 'chico');
});

test('el encuadre encierra todos los puntos con la proporción pedida, también si hay uno solo', () => {
  for (const puntos of [[[10, 10], [30, 90]], [[5, 5]], [[0, 0], [200, 10]]]) {
    const k = mapa.encuadre(puntos, 0.62);
    assert.ok(Math.abs(k.w / k.h - 0.62) < 1e-9);
    for (const [x, y] of puntos) assert.ok(x > k.x && x < k.x + k.w && y > k.y && y < k.y + k.h);
  }
});

test('los nombres no se pisan entre ellos, no tapan un círculo ni se salen del mapa', () => {
  const peru = JSON.parse(readFileSync(new URL('../../peru-map.json', JS), 'utf8')), caja = { x: 0, y: 0, w: peru.width, h: peru.height }, unidad = caja.w / 330;
  const lista = mapa.circulos(DOC.entra, peru.points, { valor: (f) => f.de100, max: 100, unidad }), n = mapa.nombres(lista, caja, unidad);
  const cajas = n.map((x) => { const w = x.nombre.length * 11.5 * 0.55 * unidad, x0 = { start: x.x, middle: x.x - w / 2, end: x.x - w }[x.ancla], y1 = x.y + 0.15 * 11.5 * unidad; return { x0, x1: x0 + w, y0: y1 - 11.5 * unidad, y1 }; });
  const chocan = (a, b) => a.x0 < b.x1 - 1e-6 && b.x0 < a.x1 - 1e-6 && a.y0 < b.y1 - 1e-6 && b.y0 < a.y1 - 1e-6;
  assert.ok(n.length >= 8, `${n.length} nombres`);
  for (const [i, a] of cajas.entries()) {
    assert.ok(a.x0 >= -1e-6 && a.x1 <= caja.w + 1e-6);
    assert.ok(!cajas.some((b, j) => j !== i && chocan(a, b)), n[i].nombre);
    assert.ok(!lista.some((c) => chocan(a, { x0: c.x - c.r, x1: c.x + c.r, y0: c.y - c.r, y1: c.y + c.r })), n[i].nombre);
  }
});

test('sin el mapa del país se sabe por qué; sin los límites de un departamento, se vuelven a pedir', async () => {
  const pedidos = [];
  let falla = /peru-map|20\.json/;
  const trae = async (ruta) => { pedidos.push(ruta); if (falla.test(ruta)) throw new Error(`${ruta}: HTTP 503`); return ruta.includes('distritos') ? { districts: { [`${ruta.slice(-7, -5)}0101`]: 'M0 0l1 1z' } } : { departments: [], points: { 1501: [9, 9], 150101: [1, 2], 200101: [3, 4] } }; };
  const g = await new Geografia(trae).abre('20');
  assert.match(g.falla, /peru-map\.json: HTTP 503/);
  assert.deepEqual([Object.keys(g.bordes).sort(), [...g.sinBordes]], [['07', '15'], ['20']]);
  falla = /nada/;
  await g.acerca('20');
  await g.acerca('20');
  assert.deepEqual([[...g.sinBordes], pedidos.filter((x) => x.includes('20.json')).length], [[], 2]);
  assert.deepEqual(g.distritos((c) => c.startsWith('20')).map((x) => x.depto), ['20']);
  for (const nada of [{}, null]) {
    const roto = await new Geografia(async () => nada).abre('20');
    assert.deepEqual([roto.pais, roto.falla], [null, 'assets/peru-map.json: llegó incompleto'], 'un archivo sin mapa es una falla que se dice, no una espera sin fin');
    assert.deepEqual([roto.bordes, [...roto.sinBordes].sort(), roto.distritos(() => true)], [{}, ['07', '15', '20'], []]);
  }
  const h = await new Geografia(trae).abre('');
  assert.deepEqual([h.falla, h.puntos((c) => c.startsWith('15'))], ['', [[1, 2]]]); // la provincia, de cuatro cifras, no es un distrito
});

test('un mapa que no llega dice por qué en español: el código, la espera agotada o la conexión', async (t) => {
  const con = (f) => t.mock.method(globalThis, 'fetch', f);
  t.mock.method(AbortSignal, 'timeout', () => { throw new TypeError('no existe en un teléfono de 2021'); });
  con(async () => ({ ok: true, json: async () => ({ a: 1 }) }));
  assert.deepEqual(await pide('x.json'), { a: 1 });
  t.mock.timers.enable({ apis: ['setTimeout'] });
  con((_, { signal }) => new Promise((_ok, no) => { signal.addEventListener('abort', () => no(signal.reason)); }));
  let dicho = null;
  const colgado = pide('x.json').catch((e) => { dicho = e.message; });
  t.mock.timers.tick(19999);
  await new Promise(setImmediate);
  assert.equal(dicho, null);
  t.mock.timers.tick(1);
  await colgado;
  assert.equal(dicho, 'x.json: no respondió en 20 segundos');
  for (const [falla, dice] of [[async () => ({ ok: false, status: 503 }), 'x.json: HTTP 503'], [async () => { throw new TypeError('Failed to fetch'); }, 'x.json: sin conexión']]) {
    con(falla);
    await assert.rejects(pide('x.json'), { message: dice });
  }
});

// --- ¿Cuánto acierta? --------------------------------------------------------------------------------------------------

test('la prueba con los años pasados dice la ventaja con su intervalo y contra los dos mapas', () => {
  const t = plano(aciertos.aciertos(DOC.acierto));
  for (const dice of ['76 fechas, 789 698 casos y 505 brotes', '2,1 puntos (entre 0,6 y 3,1) sobre el mapa de 4 semanas y de 0,8 puntos (entre 0,1 y 1,2) sobre el de 2', 'como tuvo la lista ese día: entre 19 y 50', 'Menos de 10 663 87 de cada 100 (entre 82 y 91)', 'De 10 a 29 2 632 79 de cada 100',
    '13,3 puntos (entre 4,2 y 19,4) sobre el mapa de 4 semanas y de 8,1 puntos (entre 0,6 y 12,7) sobre el de 2', 'pasó de 10 puntos en 2023 y 2024; no hubo ventaja en 2021 y 2025',
    'Un brote empezó en 14 de cada 100 (entre 8 y 21) marcados', 'su error es 23 % menor (entre 14 y 32) que', 'Marcas en 76 fechas', 'Aquí, «brote» es llegar a 30 casos o más en cuatro semanas', '30 % o más 171 29 de cada 100 (entre 11 y 43)', '300 o más 342 76 de cada 100 (entre 64 y 83)']) assert.ok(t.includes(dice), dice);
  assert.doesNotMatch(t, /De 5 a 10 %/); // esa banda no está en la lista
  assert.match(t, /Aún sin comprobar\. Hay 1 lista guardada.*desde el 6 feb/);
});

test('los puntos que se restan a la ventaja del registro son los que mide el documento del método', () => {
  const guia = readFileSync(new URL('../../../docs/tablero/dengue.md', import.meta.url), 'utf8').replace(/\s+/g, ' ');
  const [, cuatro, dos] = /encuentran ([\d,]+) puntos más de los inicios \(el de cuatro semanas\) y ([\d,]+) más \(el de dos\)/.exec(guia);
  const vivo = { ...DOC.acierto.vivo, comprobadas: 1, conRango: 1, dentroDelRango: 1 };
  assert.ok(plano(aciertos.aciertos({ ...DOC.acierto, vivo })).includes(`${cuatro} puntos más de los brotes (el de 4 semanas) y ${dos} (el de 2)`));
});

test('en qué años ganó se cuenta contra el mejor de los dos mapas', () => {
  const anio = (modelo, m, d) => ({ publicada: { modelo, mapa: m, mapaDos: d } });
  assert.deepEqual(aciertos.porAnioGana({ 2021: anio(0.6, 0.4, 0.55), 2022: anio(0.7, 0.4, 0.5), 2023: anio(0.5, 0.5, 0.4), 2024: anio(0.4, 0.2, 0.45) }), { claro: ['2022'], no: ['2023', '2024'] });
});

test('lo comprobado sale con lo que falló: lo que no se sabe no se dibuja y las listas perdidas se dicen', () => {
  const partes = (modelo, m, d) => ({ modelo, mapa: m, mapaDos: d });
  const vivo = { emitidas: 9, comprobadas: 2, perdidas: 1, proximaComprobacion: '2027-02-20', alto50: { ...partes(0.61, 0.63, 0.64), tope: 0.7 }, marcados: 41, inicios: 0, entra: partes(null, null, null), conRango: 312, dentroDelRango: 0.58,
    ultimas: [{ semana: [2026, 50], casos: 1200, alto50: { ...partes(0.61, 0.63, 0.64), tope: 0.7 }, marcados: 41, inicios: 0, encontrados: partes(0, 0, 0) }] };
  const t = plano(aciertos.aciertos({ ...DOC.acierto, vivo })).split('En los años pasados')[0];
  for (const dice of ['2 listas comprobadas de 9', 'se marcaron 41 distritos y empezaron 0 brotes', 'En 312 pronósticos con rango, lo ocurrido cayó dentro 58 de cada 100 veces; se esperaban casi 80', 'un mismo brote se cuenta, en promedio, dos o tres veces', '1,2 puntos más de los brotes (el de 4 semanas) y 2,4 (el de 2)', '1 lista no se pudo comprobar', 'Este modelo 61 %', 'Semana 50 de 2026 1 200 61 % 63 % y 64 % 41 0 0 0 y 0']) assert.ok(t.includes(dice), `${dice} // ${t}`);
  assert.ok(!t.includes('en esa lista'), 'sin brotes no hay nada que comparar');
});

// --- La línea de «Lo que viene» ------------------------------------------------------------------------------------------

const HOY = lima('2026-12-25'), sede = (ubigeo) => ({ ubigeo });

test('sin sedes nombra el primer distrito si cabe, y si no, dice cuántos son', () => {
  assert.deepEqual(tarjeta(RESUMEN, [], HOY), { texto: 'Más casos en San Juan de Lurigancho (Lima) y 49 más; puede empezar un brote en 102 (modelo)', hay: true, enlace: '#/publico/dengue' });
  const largo = { ...RESUMEN, alto: { ...RESUMEN.alto, primeros: ['Coronel Gregorio Albarracín Lanchipa (Tacna)'] } };
  assert.equal(tarjeta(largo, [], HOY).texto, 'Más casos en 50 distritos; puede empezar un brote en 102 (modelo)');
  assert.deepEqual([tarjeta({ ...RESUMEN, alto: { total: 0, primeros: [], codigos: [] }, entra: { total: 0, primeros: [], codigos: [] } }, [], HOY)].map((x) => [x.texto, x.hay]), [['Ningún distrito en las dos listas (modelo)', false]]);
});

test('con sedes cuenta las que están en cada lista', () => {
  const [a] = RESUMEN.alto.codigos, [b, c] = RESUMEN.entra.codigos;
  assert.equal(tarjeta(RESUMEN, [sede(a), sede(b), sede(c), sede('999999')], HOY).texto, '1 sede donde se esperan más casos y 2 donde puede empezar un brote (modelo)');
  assert.deepEqual([tarjeta(RESUMEN, [sede('999999')], HOY).hay, tarjeta(RESUMEN, [sede('999999')], HOY).texto], [false, 'Ninguna sede en las dos listas; puede haber dengue igual (modelo)']);
});

test('con una advertencia sobre los datos la línea la anuncia y no nombra a ningún distrito', () => {
  const con = (codigo) => ({ ...RESUMEN, alto: { ...RESUMEN.alto, primeros: ['Ica (Ica)'] }, avisos: [{ codigo, texto: 'x' }] }), lejos = sede('999999');
  for (const codigo of ['den-salto', 'den-borrado']) {
    assert.equal(tarjeta(con(codigo), [], HOY).texto, 'Más casos en 50 distritos; puede empezar un brote en 102 (modelo; ver aviso)');
    assert.equal(tarjeta(con(codigo), [lejos], HOY).texto, 'Ninguna sede en las dos listas; puede haber dengue igual (modelo; ver aviso)');
    assert.match(tarjeta(con(codigo), [sede(RESUMEN.alto.codigos[0])], HOY).texto, /^1 sede .* \(modelo; ver aviso\)$/);
  }
});

test('sin documento o con uno viejo no dice que no hay nada: dice que no se sabe', () => {
  assert.deepEqual([tarjeta(null, [], HOY), tarjeta(RESUMEN, [sede(RESUMEN.alto.codigos[0])], HOY + 10 * DIA)].map((x) => [x.hay, x.texto]),
    [[false, 'Sin dato: no llegó la lista de distritos'], [false, 'Sin dato al día: la lista de distritos no se ha actualizado']]);
});

test('ninguna línea pasa de 95 letras, ni su título de 24', () => {
  const muchas = Array.from({ length: 400 }, (_, i) => sede([...RESUMEN.alto.codigos, ...RESUMEN.entra.codigos][i % 152]));
  const avisado = { ...RESUMEN, avisos: [{ codigo: 'den-salto', texto: 'x' }] };
  for (const [doc, sedes, t] of [[RESUMEN, [], HOY], [RESUMEN, muchas, HOY], [avisado, muchas, HOY], [avisado, [sede('999999')], HOY], [null, [], HOY], [RESUMEN, [], HOY + 99 * DIA]]) assert.ok(tarjeta(doc, sedes, t).texto.length <= 95, tarjeta(doc, sedes, t).texto);
  assert.ok(TARJETAS.find((t) => t.id === 'dengue').titulo.length <= 24);
});
