// Los bloques de «Inundación» (pluvial y fluvial) y de «Movimiento en masa» (proyección y daños): cada cosa sale en uno, y nada se pierde.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { leeCapas } = await import(new URL('capas.js', JS));
const { desglosa, dondeDe, loDelMapa } = await import(new URL('donde.js', JS));
const { conNumeros } = await import(new URL('elegidos.js', JS));
const { afuera } = await import(new URL('modelo1.js', JS));
const { capasEnPartes, enPartes, PARTES } = await import(new URL('partes.js', JS));
const { PREVISTAS } = await import(new URL('porvenir.js', JS));
const { cincoTemas, TEMAS } = await import(new URL('temas.js', JS));
const { detalleLugar, detalleTema, tablaLugares, tarjeta } = await import(new URL('temas-vista.js', JS));

const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const EXTERNO = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
const NIVEL = { 2: 'departamento', 4: 'provincia', 6: 'distrito' };
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const ind = (familia, codigo, dimension, { rango = null, valor = 1, nombre = familia, nivel = codigo === 'PE' ? 'nacional' : NIVEL[codigo.length] || 'estacion' } = {}) => ({
  id: `${familia}:${codigo}`, dimension, nombre, valor, unidad: 'x', nivel: rango === null ? null : { rango, codigo: 'x', etiqueta: 'x' }, ambito: { nivel, codigo, nombre: nivel === 'estacion' ? 'Puente (Piura)' : codigo },
  fuente: 'f', institucion: 'Una', clase: 'aviso', estado: 'vigente', datosHasta: HOY, leidoEn: HOY, url: 'https://x.pe/' });
const filas = (...indicadores) => afuera({ externo: { ...EXTERNO, indicadores, fuentes: [{ ...EXTERNO.fuentes[0], id: 'f', institucion: 'Una', clase: 'aviso', estado: 'ok' }] }, interno: null, prospectiva: null }, AHORA);
const lluvia = (codigo, rango) => ind('aviso-lluvia', codigo, 'lluvia', { rango });
const rio = (rango) => [ind('rio-estacion', 'estacion-1', 'rios', { rango }), ind('rio-umbral', '20', 'rios', { rango })];
const huaico = (codigo, rango) => ind('quebradas-distritos', codigo, 'quebradas', { rango });
const coen = (peligro, valor) => ind(`fallecidos-${peligro}`, 'PE', 'impacto', { valor, nombre: `Al menos: fallecidos por ${peligro}, en reportes del COEN desde el 24/12` });
const via = [ind('vias', 'PE', 'transporte', { valor: 1 }), ind('tramo', '200101', 'transporte', { valor: null, nombre: 'Vía cerrada por huaico' })];
const DIA = [lluvia('2001', 3), lluvia('20', 3), ...rio(2), huaico('PE', null), huaico('20', 2), ...via, coen('huaicos', 90), coen('lluvias', 12), ind('viviendas-destruidas-huaicos', 'PE', 'impacto', { valor: 110 })];
const tema = (id, ...l) => cincoTemas(filas(...l)).find((t) => t.id === id);
const ids = (l) => l.map((x) => x.id), reparto = (t) => { const { partes, resto } = enPartes(t); return [...partes.map((p) => [p.id, ids(p.numeros)]), ['resto', ids(resto.numeros)]]; };

test('en Pluvial solo sale la lluvia y en Fluvial solo los ríos', () => {
  assert.deepEqual(reparto(tema('inundacion', ...DIA)), [['pluvial', ['lluvia']], ['fluvial', ['rios']], ['resto', []]]);
});

test('en Movimiento en masa la proyección y los daños no comparten ningún número', () => {
  assert.deepEqual(reparto(tema('huaicos', ...DIA)), [['proyeccion', ['quebradas']], ['danos', ['huaicos-vias', 'danos-huaicos']], ['resto', []]]);
});

test('cada número de la tarjeta se dibuja una sola vez, con bloques o sin ellos', () => {
  for (const t of cincoTemas(filas(...DIA))) {
    const dibujados = [...String(tarjeta(t, AHORA)).matchAll(/data-kpi="([^"]+)"/g)].map((m) => m[1]).sort();
    assert.deepEqual(dibujados, ids(t.numeros.filter((x) => !x.linea)).sort(), t.id);
  }
});

test('cada bloque lleva su color, y no el peor del tema', () => {
  const colores = (id, ...l) => enPartes(tema(id, ...l)).partes.map((p) => p.color.rango);
  assert.deepEqual(colores('inundacion', ...DIA), [3, 2]);
  assert.deepEqual(colores('inundacion', lluvia('20', 1), ...rio(3)), [1, 3], 'un río en rojo no pinta la lluvia');
  assert.deepEqual(colores('huaicos', ...DIA), [2, null], 'los daños no toman el naranja del aviso');
});

test('los departamentos del aviso de huaico reparten el mismo número: solo los rojos', () => {
  const l = filas(huaico('PE', 3), ...[['200101', 3], ['200102', 2], ['200103', 2], ['110101', 2]].map(([c, rango]) => ind('aviso-quebradas', c, 'quebradas', { rango }))), pais = l.flatMap((f) => f.lista).find((i) => i.ambito.codigo === 'PE');
  pais.valor = 4;
  const x = cincoTemas(l).find((t) => t.id === 'huaicos').numeros.find((y) => y.id === 'quebradas');
  assert.equal(x.grande, '1');
  assert.deepEqual(desglosa(x, l).lugares.map((d) => [d.codigo, d.dice]), [['20', '1']]);
  assert.equal(dondeDe(x, l).lugares.length, 4, 'los naranjas siguen en la ventana y en el mapa');
  assert.equal(loDelMapa(x), 'distritos con aviso de huaico naranja o rojo');
});

test('si el COEN da damnificados y no viviendas, al abrir el número salen sus lugares', () => {
  const l = filas(ind('damnificados-huaicos', 'PE', 'impacto', { valor: 672 }), ind('damnificados-huaicos', '200101', 'impacto', { valor: 600 }), ind('damnificados-huaicos', '20', 'impacto', { valor: 672 }));
  assert.equal(cincoTemas(l).find((t) => t.id === 'huaicos').numeros.find((y) => y.id === 'danos-huaicos').grande, '672');
  assert.deepEqual(dondeDe({ id: 'danos-huaicos' }, l).lugares.map((d) => [d.codigo, d.valor]), [['200101', 600], ['20', 72]]);
});

test('un río alto que ningún número explica se nombra en Fluvial, y no en Pluvial', () => {
  const [pluvial, fluvial] = enPartes(tema('inundacion', lluvia('20', 0), ind('rio-umbral', '20', 'rios', { rango: 3 }))).partes;
  assert.deepEqual([pluvial.mas.map((x) => x.de), fluvial.mas.map((x) => x.de)], [[], ['rios']]);
});

test('si del COEN o del INAIGEM no llegó nada, el bloque lo dice en vez de nombrarlos como si hubieran informado', () => {
  const quienes = (...l) => enPartes(tema('huaicos', ...l)).partes.map((p) => p.quien);
  assert.deepEqual(quienes(huaico('20', 2), ...via), ['SENAMHI; INAIGEM, sin dato', 'MTC; COEN-INDECI, sin dato']);
  assert.equal(quienes(...DIA)[1], 'COEN-INDECI, MTC');
});

test('un número que eligió la persona va en el bloque de su medida, y una fórmula suya no se pierde', () => {
  const con = filas(...DIA, ind('umbral-lluvia', 'PE', 'lluvia', { valor: 6 })), t = cincoTemas(con).find((x) => x.id === 'inundacion');
  const [suyo] = conNumeros([t], con, { numeros: { inundacion: ['umbral-lluvia', 'rios'] }, formulas: [] });
  assert.deepEqual(reparto(suyo), [['pluvial', ['umbral-lluvia']], ['fluvial', ['rios']], ['resto', []]]);
  assert.deepEqual(reparto({ ...t, numeros: [{ id: 'f1', elegido: true }] }).at(-1), ['resto', ['f1']]);
});

test('cada capa de los dos mapas está en un solo bloque', () => {
  for (const [id, partes] of Object.entries(PARTES)) {
    assert.deepEqual(partes.flatMap((p) => p.capas).sort(), [...TEMAS.find((t) => t.id === id).capas].sort(), id);
    assert.deepEqual(partes.flatMap((p) => p.previstas).sort(), Object.keys(PREVISTAS).filter((c) => PREVISTAS[c].tema === id).sort(), id);
  }
  assert.deepEqual(capasEnPartes('servicios', ['agua', 'luz']), [{ titulo: '', son: ['agua', 'luz'] }]);
});

test('la ventana del tema, la del departamento y la tabla dicen de cuál de las dos es', () => {
  const con = filas(...DIA), capas = leeCapas(con), t = cincoTemas(con).find((x) => x.id === 'inundacion');
  assert.match(texto(detalleTema(t, capas, AHORA, con)), /Pluvial lluvia.*provincia.* con aviso naranja o rojo.*Fluvial ríos y desbordes.*estación de río.*De los dos.*12 fallecidos/);
  assert.match(texto(detalleLugar('20', capas)), /Inundación Pluvial .*Aviso de lluvia.*Fluvial .*Ríos/);
  assert.match(texto(tablaLugares(capas)), /Rojo , pluvial/);
  assert.doesNotMatch(texto(tablaLugares(capas)), /Rojo , pluvial y fluvial/, 'el río está en naranja');
});
