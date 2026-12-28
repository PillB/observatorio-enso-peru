// «Cómo amaneció»: los cinco temas, las capas del mapa y qué se dice cuando algo no llega.
// Sin navegador: node --test python/tests/js/tablero-temas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deDocs } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { CAPAS, enDistrito, leeCapas, provinciasDe, ranking } = await import(new URL('capas.js', JS));
const { afuera, DIMENSIONES, sinRojos } = await import(new URL('modelo1.js', JS));
const { cincoTemas, contexto, deLejos, temaDeFila, TEMAS } = await import(new URL('temas.js', JS));
const { detalleLugar, tablaLugares, tarjeta } = await import(new URL('temas-vista.js', JS));
const { mapaVivo } = await import(new URL('mapa-vivo.js', JS));
const { POBLACION } = await import(new URL('lugares-peru.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const DOCS = { externo: JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8')), interno: null, prospectiva: null };
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

const lugar = (codigo, nombre = codigo) => ({ codigo, nombre, nivel: codigo === 'PE' ? 'nacional' : { 2: 'departamento', 4: 'provincia', 6: 'distrito' }[codigo.length] });
/** Un indicador como los manda el recolector. ``rango``: de 0 a 3, o null si no lleva nivel. */
const ind = (familia, codigo, dimension, { rango = null, valor = null, ...mas } = {}) => ({
  id: `${familia}:${codigo}`, dimension, nombre: familia, unidad: 'casos', fuente: 'f', ambito: lugar(codigo), valor, denominador: null, anterior: null, enlace: null, motivo: null,
  nivel: rango === null ? null : { rango, texto: 'x', escala: 'x', original: rango }, datosHasta: HOY, estado: 'vigente', ...mas });
const docs = (...indicadores) => ({ externo: { ...DOCS.externo, indicadores, fuentes: [{ ...DOCS.externo.fuentes[0], id: 'f', institucion: 'Una', clase: 'aviso', estado: 'ok' }] }, interno: null, prospectiva: null });
const filas = (...l) => afuera(docs(...l), AHORA);
const tema = (id, ...l) => cincoTemas(filas(...l)).find((t) => t.id === id);
const lluvia = (codigo, rango) => ind('aviso-lluvia', codigo, 'lluvia', { rango });
const huaico = (codigo, rango, valor = 1) => ind('quebradas-distritos', codigo, 'quebradas', { rango, valor });
const dengue = (codigo, porCien) => ind('dengue-se', codigo, 'salud', { valor: codigo === 'PE' ? porCien : Math.ceil(porCien * POBLACION[codigo] / 1e5) });

// --- Los cinco temas ------------------------------------------------------------------------------------------------

test('cada fila de «Afuera» va en un solo tema o al pie: nada se cuenta dos veces ni se pierde', () => {
  const de = TEMAS.flatMap((t) => t.filas);
  assert.equal(new Set(de).size, de.length, 'una fila en dos temas');
  assert.deepEqual(DIMENSIONES.map(([id]) => id).filter((id) => !temaDeFila(id)), ['enfen']);
  const todas = afuera(DOCS, AHORA);
  assert.deepEqual([...cincoTemas(todas).flatMap((t) => t.filas), ...contexto(todas)].map((f) => f.id).sort(), todas.map((f) => f.id).sort());
});

test('el dengue va en el sistema sanitario y no en enfermedades', () => {
  assert.deepEqual([temaDeFila('salud'), temaDeFila('enfermedades')], ['sanitario', 'enfermedades']);
  const con = filas(dengue('PE', 20849), dengue('24', 200));
  assert.deepEqual(cincoTemas(con).filter((t) => /dengue/.test(JSON.stringify(t.numeros.filter((x) => x.hay)))).map((t) => t.id), ['sanitario']);
});

test('una fila que esta página no conoce se ve al pie: un tema nuevo del recolector no desaparece', () => {
  assert.deepEqual(contexto([{ id: 'volcanes' }, { id: 'lluvia' }]).map((f) => f.id), ['volcanes']);
});

test('el número cuenta naranja y rojo juntos, y dice cuántos son rojos', () => {
  const [, prevista] = tema('inundacion', lluvia('2001', 3), lluvia('2002', 2), lluvia('2003', 1), lluvia('20', 3)).numeros;
  assert.deepEqual([prevista.grande, prevista.extra, prevista.certeza], ['2', '1 en rojo', 'aviso']);
});

test('sin dato no es cero: «s/d», su motivo y ninguna palabra que diga que ya ocurre', () => {
  const t = tema('inundacion', ind('aviso-lluvia', 'PE', 'lluvia', { estado: 'sin_dato', motivo: 'no respondió (HTTP 503)', datosHasta: null })), dice = texto(tarjeta(t, AHORA));
  assert.deepEqual(t.numeros.map((x) => [x.grande, x.hay]), [['s/d', false], ['s/d', false]]);
  assert.deepEqual([t.palabra, /no respondió/.test(dice), /Ya ocurre|Pronóstico/.test(dice)], ['Sin dato', true, false]);
});

test('una cifra semanal que se atrasó se sigue viendo con su fecha, y el tema dice «Atrasado»; un aviso viejo, no', () => {
  const viejo = { estado: 'atrasado', motivo: 'El último boletín llega hasta el 05/12' };
  const t = tema('enfermedades', ind('diarreas-cambio', 'PE', 'salud', { valor: 13.8, ...viejo }));
  assert.deepEqual([t.numeros[0].grande, t.numeros[0].viejo, t.palabra], ['+13,8 %', true, 'Atrasado']);
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).numeros[1].grande, 's/d', 'un aviso de hace días no dice nada de hoy');
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).palabra, 'Atrasado', 'llegó y es de antes: no es lo mismo que no haber llegado nunca');
});

test('un rojo que ninguno de los dos números cuenta se nombra en la tarjeta', () => {
  const gas = ind('emergencia-suministro', '04', 'transporte', { nombre: 'Suministro de gas natural en emergencia, 040' });
  const t = tema('servicios', ind('combustible', 'PE', 'transporte', { valor: 1 }), gas);
  assert.match(texto(tarjeta(t, AHORA)), /Rojo Combustible y gas : Suministro de gas natural en emergencia: 04/);
});

test('un rojo se nombra también cuando su número falta, se atrasó o cuenta otra cosa; si el número ya lo explica, no se repite', () => {
  const otros = (...l) => cincoTemas(filas(...l)).flatMap((t) => t.mas.filter((x) => !x.falta).map((x) => x.titulo));
  assert.deepEqual(otros(ind('embalse', '20', 'rios', { rango: 3 })), ['Ríos y embalses'], 'ninguna estación llegó: el número es «s/d»');
  assert.deepEqual(otros({ ...dengue('PE', 20849), estado: 'atrasado' }, ind('alerta-salud', '24', 'salud', { rango: 3 })), ['Salud'], 'la cifra es de antes y el rojo, de hoy');
  assert.deepEqual(otros(dengue('PE', 20849), ind('alerta-salud', '24', 'salud', { rango: 3 })), ['Salud'], 'los casos de dengue no llevan nivel');
  assert.deepEqual(otros(ind('tramo', '2001', 'transporte'), ind('vias', '20', 'transporte', { valor: 1 })), ['Transporte'], 'llegó la vía cerrada y no la cuenta del país: el número es «s/d»');
  assert.deepEqual(otros(lluvia('2001', 3)), [], '«1 en rojo» ya lo dice');
});

test('de lejos, un aviso se cuenta con la palabra de hoy: provincias, o departamentos si es lo único que llegó', () => {
  const dice = (codigo) => deLejos(tema('inundacion', lluvia(codigo, 3)).numeros[1]);
  assert.deepEqual([dice('2001'), dice('20')], ['provincias con aviso', 'departamentos con aviso']);
});

test('lo que hoy nadie publica se dice en su tema: electricidad, camas y fallecidos', () => {
  const dice = (id) => cincoTemas(filas(lluvia('20', 1))).find((t) => t.id === id).mas.map((x) => x.titulo);
  assert.deepEqual([dice('servicios'), dice('sanitario')], [['Electricidad'], ['Camas libres', 'Fallecidos por las lluvias']]);
  const con = tema('sanitario', ind('camas-disponibles', 'PE', 'salud', { valor: 40, unidad: 'camas' }));
  assert.ok(!con.mas.some((x) => x.titulo === 'Camas libres' && /sin dato/.test(x.texto || x.falta || '')), 'si llega el dato, deja de decir que falta');
});

// --- Las capas --------------------------------------------------------------------------------------------------------

const capasDe = (...l) => leeCapas(filas(...l));
/** Todo Perú leído y tranquilo en lluvia y huaicos, menos lo que se pida. */
const tranquilo = (...l) => { const suyos = new Set(l.map((i) => i.id)); return [...Object.keys(POBLACION).flatMap((c) => [lluvia(c, 0), huaico(c, 0, 0)]).filter((i) => !suyos.has(i.id)), ...l]; };

test('cada capa es de un tema, y cada capa de un tema existe', () => {
  assert.deepEqual(TEMAS.flatMap((t) => t.capas).sort(), Object.keys(CAPAS).sort());
  for (const t of TEMAS) for (const c of t.capas) assert.equal(CAPAS[c].tema, t.id, c);
});

test('coinciden: cuenta temas y no niveles ni capas del mismo tema, desde naranja', () => {
  const { coinciden } = capasDe(...tranquilo(lluvia('20', 3), huaico('20', 2), ind('rio-umbral', '20', 'rios', { rango: 3, valor: 2 }), lluvia('24', 1), dengue('24', 60)));
  const de = (c) => { const { tramo, temas, rojos } = coinciden.deptos.get(c); return [tramo, temas, rojos]; };
  assert.deepEqual([de('20'), de('24'), de('15')], [[2, ['inundacion', 'huaicos'], 1], [1, ['sanitario'], 0], [0, [], 0]]);
});

test('coinciden: un tema que no llegó se nombra como falta, y no como tranquilo', () => {
  const { coinciden } = capasDe(lluvia('20', 3));
  assert.deepEqual(coinciden.deptos.get('20').faltan, ['enfermedades', 'huaicos', 'servicios', 'sanitario']);
  assert.equal(coinciden.deptos.has('15'), false, 'de Lima no llegó nada: sin color, y no «ninguno»');
});

test('coinciden: quitar un tema de la cuenta lo saca del mapa', () => {
  const f = filas(...tranquilo(lluvia('20', 3), huaico('20', 3)));
  assert.deepEqual([leeCapas(f).coinciden.deptos.get('20').tramo, leeCapas(f, ['huaicos']).coinciden.deptos.get('20').tramo], [2, 1]);
});

test('lo más crítico: más temas primero; si empatan, más en rojo; luego, donde vive más gente', () => {
  const { coinciden } = capasDe(...tranquilo(lluvia('24', 3), huaico('24', 3), lluvia('15', 2), huaico('15', 2), lluvia('14', 2), huaico('14', 2), lluvia('06', 3)));
  assert.deepEqual(ranking(coinciden).map((x) => x.codigo), ['24', '15', '14', '06']);
  assert.match(texto(tablaLugares(leeCapas(filas(...tranquilo(lluvia('06', 3), lluvia('24', 3), huaico('24', 3)))))), /Sistema sanitario Tumbes 2 .* Cajamarca 1 /, 'la tabla, en el mismo orden');
});

test('un distrito lleva lo peor entre lo suyo y lo de su provincia; la provincia, lo peor de sus distritos', () => {
  const capas = capasDe(...tranquilo(lluvia('20', 2), lluvia('2001', 2), huaico('20', 3), ind('aviso-quebradas', '200101', 'quebradas', { rango: 3 }), ind('aviso-quebradas', '200104', 'quebradas', { rango: 1 })));
  assert.deepEqual([enDistrito(capas.grave, '200101').rango, enDistrito(capas.grave, '200104').rango], [3, 2]);
  assert.deepEqual(provinciasDe(capas.quebradas, '20').map((p) => [p.codigo, p.rango]), [['2001', 3]]);
});

test('«Lo más grave» no afirma calma si falta uno de sus tres avisos', () => {
  const { grave } = capasDe(lluvia('20', 0), lluvia('24', 3));
  assert.deepEqual([grave.deptos.has('20'), grave.deptos.get('24').rango], [false, 3]);
  assert.match(grave.nota, /Falta: posible huaico y ríos/);
});

test('el dengue se compara por habitantes: Lima, con más casos, no sale peor que Tumbes', () => {
  const capa = capasDe(dengue('15', 55), dengue('24', 230)).dengue;
  assert.deepEqual(ranking(capa).map((x) => [x.codigo, x.tramo]), [['24', 4], ['15', 3]]);
});

test('un corte de agua de un distrito pinta su lugar, y no toda su región', () => {
  const capas = capasDe(ind('agua-cortes', '20', 'agua', { valor: 1 }), ind('corte-imprevisto', '200101', 'agua'));
  assert.deepEqual([...capas.agua.finos.keys()], ['200101']);
  assert.equal(capas.coinciden.finos.get('2002').tramo, 0, 'otra provincia de Piura');
});

test('la ventana de un departamento dice los cinco temas, también los que no llegaron', () => {
  const dice = texto(detalleLugar('20', capasDe(...tranquilo(lluvia('20', 3)))));
  for (const t of TEMAS) assert.ok(dice.includes(t.titulo), t.titulo);
  assert.match(dice, /^1 tema en alerta, 1 en rojo, 3 sin dato : Inundación/);
  assert.match(dice, /Sin dato Dengue/);
});

// --- Cuando algo falla ---------------------------------------------------------------------------------------------------

/** El mapa como lo usa la página, con los límites que se pidan y lo que se va dibujando. */
function mapa(datos, f = filas(...tranquilo(lluvia('20', 3), lluvia('2001', 3)))) {
  const caja = { innerHTML: '', childElementCount: 0 }, pedidos = [], m = mapaVivo({ raiz: () => caja, limites: { datos, trae: (d) => pedidos.push(d) }, avisa: () => { m.sigue(f); m.pinta(); } });
  const estado = m.sigue(f);
  m.pinta();
  return { m, caja, pedidos, estado };
}
const CUADRO = 'M0 0l10 0l0 10l-10 0z';
const PAIS = { width: 100, height: 100, departments: Object.keys(POBLACION).map((code) => ({ code, d: CUADRO, label: [5, 5] })) };

test('sin los límites del mapa quedan la lista y el motivo; al llegar, se dibuja sin recargar', () => {
  const sin = mapa({ pais: null, distritos: {}, falla: true });
  assert.ok(!sin.caja.innerHTML.includes('<svg'));
  assert.match(texto(sin.caja.innerHTML) + sin.estado.falta, /mapa/i);
  assert.ok(ranking(sin.estado.capa).length > 0, 'la lista no depende del dibujo');
  const datos = { pais: null, distritos: {}, falla: false }, luego = mapa(datos);
  datos.pais = PAIS;
  luego.m.sigue(filas(lluvia('20', 3)));
  luego.m.pinta();
  assert.ok(luego.caja.innerHTML.includes('<svg'));
});

test('sin los distritos se pinta por departamento, y se dice', () => {
  const { caja, estado } = mapa({ pais: PAIS, distritos: {}, falla: true });
  assert.equal(caja.innerHTML.match(/data-depto="\d\d"/g).length, 25);
  assert.match(estado.falta, /departamento/);
});

test('el mapa solo pide los distritos que va a usar', () => {
  const { m, pedidos } = mapa({ pais: PAIS, distritos: {}, falla: false });
  m.acciones.depto('20');
  m.acciones.pais();
  m.acciones.corte();
  assert.deepEqual([pedidos[0], pedidos.at(-1)], [['20'], []]);
  assert.equal(pedidos[1].length, 25);
});

const CAIDAS = {
  'todas las fuentes caídas': (e) => ({ ...e, fuentes: e.fuentes.map((f) => ({ ...f, estado: 'error' })), indicadores: e.indicadores.map((i) => ({ ...i, valor: null, nivel: null, estado: 'sin_dato', motivo: 'no respondió', datosHasta: null })) }),
  'el documento llega vacío': (e) => ({ ...e, indicadores: [] }), 'no hay documento': () => null,
  'todo atrasado': (e) => ({ ...e, indicadores: e.indicadores.map((i) => ({ ...i, estado: 'atrasado', motivo: 'viejo' })) }),
  'códigos que no existen': (e) => ({ ...e, indicadores: e.indicadores.map((i) => ({ ...i, ambito: { ...i.ambito, codigo: '99' } })) }),
};
for (const [caso, rompe] of Object.entries(CAIDAS)) {
  test(`${caso}: la pantalla se dibuja, no inventa un cero y no dice que está tranquilo`, async () => {
    const { pantalla1 } = await import(new URL('pantalla1.js', JS)), externo = rompe(structuredClone(DOCS.externo)), v = deDocs({ externo, interno: null, prospectiva: null }, AHORA);
    const dice = texto(pantalla1(v, AHORA));
    assert.doesNotMatch(dice, /undefined|NaN|\[object/);
    if (caso === 'códigos que no existen') return;
    assert.ok(v.temas.every((t) => t.nivel.rango === null), 'ningún tema con nivel');
    assert.ok(v.temas.flatMap((t) => t.numeros).every((x) => x.grande !== '0' || x.viejo), 'un cero solo si es una cifra atrasada, que se ve con su fecha');
    assert.doesNotMatch(sinRojos(v.filas, externo, AHORA).rotulo, /^Sin avisos/);
  });
}
