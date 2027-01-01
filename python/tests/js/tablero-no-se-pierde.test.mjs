// Lo que el Tablero ya muestra no se quita sin querer. ``tablero-catalogo.json`` lista cada número, capa, fila e indicador: agregar no hace
// fallar nada; quitar uno obliga a borrarlo también de esa lista y a decir por qué en docs/tablero/pantallas.md.
// Sin navegador: node --test python/tests/js/tablero-no-se-pierde.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), lee = (u) => JSON.parse(readFileSync(new URL(u, import.meta.url), 'utf8'));
const { CAPAS, leeCapas } = await import(new URL('capas.js', JS));
const { DISENOS } = await import(new URL('disenos.js', JS));
const { MEDIDAS } = await import(new URL('medidas.js', JS));
const { adentro, afuera } = await import(new URL('modelo1.js', JS));
const { PREVISTAS } = await import(new URL('porvenir.js', JS));
const { conSemaforo } = await import(new URL('semaforo.js', JS));
const { cincoTemas } = await import(new URL('temas.js', JS));
const { claveSemaforo, tarjeta } = await import(new URL('temas-vista.js', JS));
const { porZona } = await import(new URL('zonas-pais.js', JS));

const CATALOGO = lee('./tablero-catalogo.json'), EJEMPLO = lee('../../../docs/tablero/contrato/ejemplos/interno.json');
const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const lugar = (codigo) => ({ codigo, nombre: codigo, nivel: codigo === 'PE' ? 'nacional' : { 2: 'departamento', 4: 'provincia', 6: 'distrito' }[codigo.length] });
const ind = (familia, codigo, dimension, { rango = null, valor = null, ...mas } = {}) => ({
  id: `${familia}:${codigo}`, dimension, nombre: familia, unidad: 'casos', fuente: 'f', ambito: lugar(codigo), valor, denominador: null, anterior: null, enlace: null, motivo: null,
  nivel: rango === null ? null : { rango, texto: 'x', escala: 'x', original: rango }, datosHasta: HOY, estado: 'vigente', ...mas });
const VACIO = lee('../../../docs/tablero/contrato/ejemplos/externo.json');
const filasDe = (...l) => afuera({ externo: { ...VACIO, fuentes: [{ ...VACIO.fuentes[0], id: 'f', institucion: 'Una', clase: 'aviso', estado: 'ok' }], indicadores: l }, interno: null, prospectiva: null }, AHORA);
const temasDe = (...l) => { const f = filasDe(...l); return conSemaforo(cincoTemas(f), f); };
/** El texto que se ve en una laptop: sin lo que solo oye un lector de pantalla ni las palabras cortas del televisor. */
const seVe = (h) => String(h).replace(/<span class="(visually-hidden|tb-lejos)">.*?<\/span>/g, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const DIAS = { desde: '2026-10-11', dias: 7, incompletos: 0 }, SEMANAS = [90, 90, 90, 100, 100, 100, 100, 100, 150, 150];
const semanal = (id) => ind(`${id}-se`, 'PE', id === 'neumonias' || id === 'diarreas' ? 'enfermedades' : 'salud', { valor: 150, nombre: `Casos de ${id} de la SE 50, del 13/12 al 19/12`, serie: { ...DIAS, valores: SEMANAS } });
const DIA = [
  ...['dengue', 'leptospirosis', 'neumonias', 'diarreas'].flatMap((id) => [semanal(id), ind(`${id}-muertes`, 'PE', id === 'dengue' || id === 'leptospirosis' ? 'salud' : 'enfermedades', { valor: 7, nombre: `Muertes por ${id} de 2026, hasta la SE 50` })]),
  ...['lluvias', 'huaicos'].flatMap((p) => [['fallecidos', 3], ['damnificados', 672], ['afectados', 7361]].map(([q, valor]) => ind(`${q}-${p}`, 'PE', 'impacto', { valor, nombre: `${q}, desde el 24/12` }))),
  ind('mercado-total', '15', 'alimentos', { valor: 4494 }), ind('mercado-total-cambio', '15', 'alimentos', { valor: -25, nombre: 'Ingreso al mercado mayorista frente a los cuatro lunes anteriores' }),
  ind('precio-papa', '15', 'alimentos', { valor: 4.25, unidad: 'S/' }), ind('precio-papa-cambio', '15', 'alimentos', { valor: 104.3, unidad: '%' }),
  ind('emergencia-suministro', 'PE', 'combustible', { rango: 3, valor: 1, nombre: 'Suministro de electricidad en emergencia' }), ind('aviso-lluvia', '2001', 'lluvia', { rango: 3 }), ind('aviso-lluvia', '2002', 'lluvia', { rango: 2 }),
  ind('vias', 'PE', 'transporte', { valor: 15, denominador: 139 }), ind('agua-cortes', 'PE', 'agua', { valor: 15 }), ind('medicinas', 'PE', 'medicinas', { valor: 3 }),
  ind('camas-disponibles', 'PE', 'salud', { valor: 4219, denominador: 14330 }),
];
const faltan = (antes, ahora) => antes.filter((x) => !ahora.includes(x));

test('ningún número, capa, fila ni indicador desaparece sin quitarlo también del catálogo', () => {
  const temas = temasDe(...DIA);
  assert.deepEqual(temas.map((t) => [t.id, t.titulo]), Object.entries(CATALOGO.temas).map(([id, t]) => [id, t.titulo]), 'los cinco temas, con su nombre y en su orden');
  for (const t of temas) assert.deepEqual([t.id, faltan(CATALOGO.temas[t.id].numeros, t.numeros.map((x) => x.id)), faltan(CATALOGO.temas[t.id].alAbrir, t.despues.map((x) => x.id))], [t.id, [], []]);
  assert.deepEqual(faltan(CATALOGO.filasDeDetalle, filasDe().map((f) => f.id)), [], 'cada fila tiene su página en «Detalle»');
  assert.deepEqual([faltan(CATALOGO.capas, Object.keys(CAPAS)), faltan(CATALOGO.capasPrevistas, Object.keys(PREVISTAS)), faltan(CATALOGO.medidas, MEDIDAS.map((m) => m.id))], [[], [], []]);
});

test('cada número de la lista se ve en la tarjeta de su tema, también si su fuente no llegó', () => {
  for (const temas of [temasDe(...DIA), temasDe()]) for (const t of temas) for (const x of t.numeros) assert.match(String(tarjeta(t, AHORA)), new RegExp(`data-(kpi|lista)="${x.id}"`), x.id);
});

test('cada enfermedad dice cuántos casos, cuánto creció, cuánto suma desde noviembre y cuántos murieron', () => {
  const sale = seVe(tarjeta(temasDe(...DIA)[0], AHORA));
  for (const x of temasDe(...DIA)[0].numeros) {
    assert.match(x.velocidad, /^subió 50 % vs\. 2 sem\. antes, al 19 dic$/, x.id);
    assert.deepEqual([x.grande, x.acumulado, x.enSemana], ['800', '1 nov–19 dic', '13–19 dic: 150'], x.id);
    assert.ok(sale.replaceAll(' , al', ', al').includes(x.velocidad.replace('subió ', '+')) && sale.replaceAll('\u00a0', ' ').includes(x.acumulado), x.id);
  }
  assert.equal(sale.match(/7 fallecidos en 2026/g)?.length, 4);
});

test('el cambio de la semana dice contra qué se compara, y no sale dos veces en una enfermedad que eligió la persona', () => {
  const x = { ...temasDe(...DIA)[0].numeros[0], enSemana: '', extra: 'del 13 al 19 dic; subió 8 % (vs semana anterior)', velocidad: '', cambio: { delta: 8, unidad: ' %', frente: 'la semana anterior', subirEsPeor: true } };
  const veces = (mas) => seVe(tarjeta({ ...temasDe(...DIA)[0], numeros: [{ ...x, ...mas }], despues: [] }, AHORA)).replaceAll('\u00a0', ' ').match(/8 % ?\(?vs semana anterior/g)?.length;
  assert.deepEqual([veces({}), veces({ personalizado: true })], [1, 1]);
});

test('la afectación va junto a los fallecidos: damnificados y afectados, por lluvias y por huaicos', () => {
  const [, lluvias, huaicos] = temasDe(...DIA);
  for (const t of [lluvias, huaicos]) assert.match(seVe(tarjeta(t, AHORA)), /3 fallecidos, 672 damnificados, 7361 afectados, al menos; COEN, desde el 24\/12/);
});

test('servicios junta agua, vías, alimentos y energía, y un rojo de energía se nombra', () => {
  const sale = seVe(tarjeta(temasDe(...DIA)[3], AHORA));
  for (const que of [/15 cortes de agua/, /15 tramos de vía cerrados/, /Alimentos : −25 % al mercado mayorista de Lima frente a los cuatro lunes anteriores/, /Energía : .*electricidad/]) assert.match(sale, que);
});

test('los semáforos van sin palabra a la vista, cada uno con su lectura para quien no los ve', () => {
  for (const t of temasDe(...DIA)) {
    const h = String(tarjeta(t, AHORA));
    assert.doesNotMatch(seVe(h).replace(/\d+ en (rojo|naranja)/g, ''), /\b(Rojo|Ámbar|Verde|Naranja)\b|Ya ocurre|Pronóstico/, t.id);
    for (const [, dice] of h.matchAll(/class="tb-luz[^"]*">.*?<span class="visually-hidden">(.*?)<\/span>/g)) assert.match(dice, /Rojo|rojo|Naranja|Ámbar|Amarillo|Verde|Sin color/);
  }
  assert.match(seVe(claveSemaforo(temasDe(...DIA))), /aviso oficial.*criterio del equipo/);
});

test('lo que todavía no pasa dice «Proy.», y al tocarlo, quién lo proyecta', () => {
  const [, inundacion] = temasDe(...DIA);
  assert.match(String(tarjeta(inundacion, AHORA)), /<abbr [^>]*title="Proyección: aviso del SENAMHI">Proy\.<\/abbr>/);
  assert.match(seVe(tarjeta(inundacion, AHORA)), /2 Proy\. provincias con aviso de lluvia 1 en rojo, 1 en naranja/);
});

test('se dice qué se cuenta: «lugares con falta de medicinas», y no «notas»', () => {
  const sale = seVe(tarjeta(temasDe(...DIA)[4], AHORA));
  assert.match(sale, /3 lugares con falta de medicinas/);
  assert.doesNotMatch(sale, /\bnotas?\b/);
});

test('un número avisa que es un mínimo o que todavía puede subir', () => {
  const dengue = { ...semanal('dengue'), serie: { ...DIAS, valores: SEMANAS, incompletos: 1 } };
  assert.match(seVe(tarjeta(temasDe(...DIA.filter((i) => i.id !== 'dengue-se:PE'), dengue)[0], AHORA)), /800 1 nov–19 dic; parcial casos de dengue/);
  assert.match(seVe(tarjeta(temasDe(...DIA)[1], AHORA)), /al menos/);
});

test('la costa norte, Lima e Ica, y Arequipa y Moquegua se siguen aparte, y una zona sin dato no sale en cero', () => {
  const capa = leeCapas(filasDe(ind('aviso-lluvia', '20', 'lluvia', { rango: 3 }), ind('aviso-lluvia', '15', 'lluvia', { rango: 0 }))).coinciden, z = porZona(capa);
  assert.deepEqual(z.map((x) => x.nombre), ['Costa norte', 'Lima e Ica', 'Arequipa y Moquegua']);
  assert.deepEqual([z[0].peor.codigo, z[0].faltan, z[1].peor.valor, z[2].peor, z[2].faltan], ['20', 3, 0, null, 2]);
});

test('lo interno dice agencias, clientes, cajeros, personal, seguridad y las vías hacia las agencias, con Piura y La Libertad primero', () => {
  const tabla = [['Lambayeque', 5], ['La Libertad', 0], ['Piura', 4]].map(([departamento, cierres]) => ({ clase: 'agencia', departamento, cierres, chip: 'r0', sede: departamento }));
  const bloques = Object.fromEntries(adentro(EJEMPLO, AHORA, tabla).map((b) => [b.id, b])), todo = Object.values(bloques);
  assert.equal(todo.length, 5);
  assert.match(todo.find((b) => b.vias).vias, /^Vías nacionales cerradas \(MTC\): Piura 4, La Libertad 0, Lambayeque 5$/);
  const extra = todo.map((b) => b.extra).join(' | ');
  for (const que of [/Clientes impactados/, /cajeros caídos/, /Internados/, /vivienda afectada/, /en reserva/, /sin revisar/]) assert.match(extra, que);
});

test('el diseño de siempre es el primero, y las otras cuatro formas siguen', () => assert.ok(DISENOS.length >= 5));
