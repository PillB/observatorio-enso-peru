// «Cómo amaneció»: los cinco temas, las capas del mapa y qué se dice cuando algo no llega.
// Sin navegador: node --test python/tests/js/tablero-cinco-temas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deDocs } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { CAPAS, deCoinciden, enDistrito, leeCapas, provinciasDe, ranking, TEMAS_CON_LUGAR } = await import(new URL('capas.js', JS));
const { sinSubir, todaviaSube } = await import(new URL('cifras.js', JS));
const { dondeDe, noSuma } = await import(new URL('donde.js', JS));
const { turnoDe } = await import(new URL('tiempo.js', JS));
const { afuera, DIMENSIONES, sinRojos } = await import(new URL('modelo1.js', JS));
const { cincoTemas, contexto, deLejos, temaDeFila, TEMAS } = await import(new URL('temas.js', JS));
const { detalleLugar, detalleTema, tablaLugares, tarjeta, tiraMapa } = await import(new URL('temas-vista.js', JS));
const { leyendaMapa } = await import(new URL('mapa.js', JS));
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

test('cada fila de «Frente externo» va en un solo tema o al pie: nada se cuenta dos veces ni se pierde', () => {
  const de = TEMAS.flatMap((t) => t.filas);
  assert.equal(new Set(de).size, de.length, 'una fila en dos temas');
  assert.deepEqual(DIMENSIONES.map(([id]) => id).filter((id) => !temaDeFila(id)), ['enfen']);
  const todas = afuera(DOCS, AHORA);
  assert.deepEqual([...cincoTemas(todas).flatMap((t) => t.filas), ...contexto(todas)].map((f) => f.id).sort(), todas.map((f) => f.id).sort());
});

test('el dengue va en enfermedades y no en el sistema sanitario', () => {
  assert.deepEqual([temaDeFila('salud'), temaDeFila('enfermedades')], ['enfermedades', 'enfermedades']);
  const con = filas(dengue('PE', 20849), dengue('24', 200));
  assert.deepEqual(cincoTemas(con).filter((t) => /dengue/.test(JSON.stringify(t.numeros.filter((x) => x.hay)))).map((t) => t.id), ['enfermedades']);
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
  const t = tema('enfermedades', ind('diarreas-se', 'PE', 'salud', { valor: 31205, ...viejo }));
  assert.deepEqual([t.numeros[3].grande, t.numeros[3].viejo, t.palabra], ['31.205', true, 'Atrasado']);
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).numeros[1].grande, 's/d', 'un aviso de hace días no dice nada de hoy');
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).palabra, 'Atrasado', 'llegó y es de antes: no es lo mismo que no haber llegado nunca');
});

test('un rojo que ninguno de los dos números cuenta se nombra en la tarjeta', () => {
  const gas = ind('emergencia-suministro', '04', 'transporte', { nombre: 'Suministro de gas natural en emergencia, 040' });
  const t = tema('servicios', ind('combustible', 'PE', 'transporte', { valor: 1 }), gas);
  assert.match(texto(tarjeta(t, AHORA)), /Rojo Energía : Suministro de gas natural en emergencia: 04/);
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

test('electricidad y fallecidos por lluvias, sin dato: no se nombran ni en la tarjeta ni al abrir el tema, como lo pidió el dueño', () => {
  const f = filas(lluvia('20', 1));
  for (const t of cincoTemas(f)) assert.doesNotMatch(texto(tarjeta(t, AHORA)) + texto(detalleTema(t, leeCapas(f), AHORA, f)), /Electricidad|Fallecidos por lluvias|lector/);
});

const luz = (codigo, valor, mas) => ind('luz-cortes', codigo, 'transporte', { valor, unidad: 'cortes', ...mas }), sinRetorno = (valor) => ind('luz-abiertos', 'PE', 'transporte', { valor });
test('la electricidad entra como un número más de «Servicios esenciales», con su lista y su capa', () => {
  const l = [luz('PE', 8), sinRetorno(2), luz('14', 5), luz('20', 3)], x = tema('servicios', ...l).numeros.find((n) => n.id === 'luz');
  assert.deepEqual([x.grande, x.que, x.extra], ['8', 'cortes de luz en 24 horas', 'en total, 2 aún sin retorno']);
  assert.deepEqual(dondeDe('luz', filas(...l)).lugares.map((d) => [d.codigo, d.valor]), [['14', 5], ['20', 3]]);
  const doble = [luz('PE', 1), luz('12', 1), luz('19', 1)], uno = tema('servicios', ...doble).numeros.find((n) => n.id === 'luz');
  assert.equal(noSuma(uno, dondeDe('luz', filas(...doble))), '', 'un corte que toca dos departamentos no es una diferencia con la fuente');
  const { deptos } = leeCapas(filas(...l)).luz;
  assert.deepEqual([deptos.size, deptos.get('01').dice, deptos.get('14').dice], [25, 'ningún corte registrado en 24 horas', '5 cortes registrados en 24 horas']);
});

test('si OSINERGMIN no respondió se dice «s/d»; con una copia, su cifra va con el motivo, y los demás departamentos no quedan en cero', () => {
  const de = (...l) => tema('servicios', ...l).numeros.find((n) => n.id === 'luz');
  const caida = de(luz('PE', null, { estado: 'sin_dato', motivo: 'OSINERGMIN: no respondió', datosHasta: null }));
  assert.deepEqual([caida.grande, caida.extra, caida.hay], ['s/d', 'OSINERGMIN: no respondió', false]);
  const vieja = { estado: 'atrasado', motivo: 'Copia con datos hasta el 28/12 a las 05:52: OSINERGMIN no se pudo leer' }, x = de(luz('PE', 8, vieja));
  assert.deepEqual([x.grande, x.viejo, x.extra], ['8', true, vieja.motivo]);
  assert.equal(leeCapas(filas(luz('PE', 8, vieja), luz('14', 5, vieja))).luz.deptos.has('01'), false);
});

test('más de un millón se dice en millones, con su palabra', () => {
  const [, , , x] = tema('enfermedades', ind('diarreas-casos', 'PE', 'salud', { valor: 1435435 })).numeros;
  assert.deepEqual([x.grande, x.que], ['1,4', `millones de episodios de diarrea en ${HOY.slice(0, 4)}`]);
});

test('una capa que falta dice su motivo, y no el de otro dato de su misma fila', () => {
  const { camas } = capasDe(ind('dengue-se', 'PE', 'salud', { estado: 'atrasado', motivo: 'boletín viejo' }), ind('camas-disponibles', 'PE', 'salud', { estado: 'sin_dato', motivo: 'el panel no respondió' }));
  assert.equal(camas.motivo, 'el panel no respondió');
});

test('un número se nombra aunque no haya llegado nada de su tema, y ninguno sale dos veces', () => {
  const vacios = cincoTemas(filas(lluvia('20', 1))).flatMap((t) => t.numeros);
  assert.equal(new Set(vacios.map((x) => x.id)).size, vacios.length);
  assert.deepEqual(vacios.filter((x) => x.id === 'neumonias').map((x) => [x.que, x.grande]), [['neumonías en toda la población', 's/d']]);
});

test('las cuatro enfermedades llevan casos de la semana y fallecidos del año, y dicen cuántos faltan confirmar', () => {
  const t = tema('enfermedades', dengue('PE', 21620), ind('dengue-muertes', 'PE', 'salud', { valor: 470 }), ind('dengue-muertes-confirmadas', 'PE', 'salud', { valor: 331 }));
  const { fallecidos: f } = t.numeros[0];
  assert.deepEqual([t.numeros.map((x) => x.id), f.grande, f.resto, t.numeros[3].fallecidos.grande], [['dengue', 'leptospirosis', 'neumonias', 'diarreas'], '470', '139 por confirmar', 's/d']);
});

test('camas: cuántas quedan y de cuántas; sin el panel, sin dato y no cero', () => {
  const camas = (...l) => { const x = tema('sanitario', ...l).numeros[0]; return [x.grande, x.extra]; };
  assert.deepEqual([camas(lluvia('20', 1))[0], camas(ind('camas-disponibles', 'PE', 'salud', { valor: 40, denominador: 90 }))], ['s/d', ['40', 'de 90; MINSA y regiones']]);
});

// --- Subió o bajó --------------------------------------------------------------------------------------------------------

const AYER = '2027-01-03T12:00:00Z', antes = (valor, datosHasta = AYER) => ({ anterior: { valor, datosHasta } });
/** La marca de un número: su signo y lo que dice, o ``null``. */
const marcaDe = (t, id) => { const [, trozo] = String(tarjeta({ ...t, numeros: t.numeros.filter((x) => x.id === id) }, AHORA)).match(/(<span class="tb-giro.*?<\/span>)/) || []; return trozo ? [trozo.match(/tb-giro-(\w+)/)[1], texto(trozo), trozo.match(/title="([^"]*)"/)[1]] : null; };

test('más cortes de agua es ▲ y peor; menos, ▼ y mejor; igual, una raya', () => {
  const con = (antesDe) => marcaDe(tema('servicios', ind('agua-cortes', 'PE', 'agua', { valor: 24, ...antes(antesDe) })), 'agua');
  assert.deepEqual([con(20), con(30), con(24)], [['peor', '▲', 'Subió 4 frente a ayer: empeoró'], ['mejor', '▼', 'Bajó 6 frente a ayer: mejoró'], ['igual', '–', 'Sin cambio frente a ayer']]);
});

test('menos camas libres es ▼ y peor; más camas ocupadas por dengue, ▲ y peor', () => {
  const t = tema('sanitario', ind('camas-disponibles', 'PE', 'salud', { valor: 90, denominador: 100, ...antes(95) }), ind('camas-dengue-ocupadas', 'PE', 'salud', { valor: 12, ...antes(10) }));
  assert.deepEqual([marcaDe(t, 'camas').slice(0, 2), marcaDe(t, 'camas-dengue').slice(0, 2)], [['peor', '▼'], ['peor', '▲']]);
});

test('sin una lectura anterior, o si es la misma, no hay marca: una raya diría que se comparó', () => {
  const con = (mas) => marcaDe(tema('servicios', ind('agua-cortes', 'PE', 'agua', { valor: 24, ...mas })), 'agua');
  assert.deepEqual([con({}), con(antes(24, HOY))], [null, null]);
});

test('una enfermedad lleva la marca de su semana, la misma que dice su texto', () => {
  const t = tema('enfermedades', ind('dengue-se', 'PE', 'salud', { valor: 100 }), ind('dengue-cambio', 'PE', 'salud', { valor: -23, unidad: '%' }));
  assert.deepEqual(marcaDe(t, 'dengue'), ['mejor', '▼', 'Bajó 23 % frente a la semana anterior: mejoró']);
});

test('sin el cambio de la semana no se usa el del año pasado; en el dengue, «dengue-cambio» es el de la semana', () => {
  const t = tema('enfermedades', ind('diarreas-se', 'PE', 'salud', { valor: 100 }), ind('diarreas-cambio', 'PE', 'salud', { valor: 14, unidad: '%' }), ind('dengue-se', 'PE', 'salud', { valor: 100 }), ind('dengue-cambio', 'PE', 'salud', { valor: 5, unidad: '%' }));
  assert.deepEqual([marcaDe(t, 'diarreas'), marcaDe(t, 'dengue')?.[1]], [null, '▲']);
  assert.doesNotMatch(t.numeros.find((x) => x.id === 'diarreas').extra, /14/);
});

test('los fallecidos por confirmar solo se restan si los dos totales son del mismo corte', () => {
  const con = (datosHasta) => tema('enfermedades', ind('dengue-se', 'PE', 'salud', { valor: 9 }), ind('dengue-muertes', 'PE', 'salud', { valor: 470 }), ind('dengue-muertes-confirmadas', 'PE', 'salud', { valor: 331, datosHasta })).numeros[0].fallecidos.resto;
  assert.deepEqual([con(HOY), con(AYER)], ['139 por confirmar', '']);
});

test('las provincias en aviso se comparan solo si se sabe cómo estaban casi todas', () => {
  const aviso = (codigo, rango, eran) => ({ ...lluvia(codigo, rango), unidad: 'nivel', clase: 'aviso', valor: rango + 1, ...(eran === undefined ? {} : antes(eran + 1)) });
  assert.deepEqual(marcaDe(tema('inundacion', aviso('2001', 3, 1), aviso('2002', 2, 2)), 'lluvia').slice(0, 2), ['peor', '▲']);
  assert.equal(marcaDe(tema('inundacion', aviso('2001', 3, 1), aviso('2002', 2)), 'lluvia'), null);
});

test('un distrito que dejó de tener aviso no se sabe en qué color estaba: los huaicos no llevan marca ese día', () => {
  const con = (eran) => marcaDe(tema('huaicos', { ...huaico('PE', 3, 2), ...antes(eran) }, ...['200101', '200104'].map((c) => ({ ...ind('aviso-quebradas', c, 'quebradas', { rango: 3, valor: 4, ...antes(2) }), unidad: 'nivel', clase: 'aviso' }))), 'quebradas');
  assert.deepEqual([con(2)?.slice(0, 2), con(3)], [['peor', '▲'], null]);
});

// --- Las capas --------------------------------------------------------------------------------------------------------

const capasDe = (...l) => leeCapas(filas(...l));
/** Todo Perú leído y tranquilo en lluvia y huaicos, menos lo que se pida. */
const tranquilo = (...l) => { const suyos = new Set(l.map((i) => i.id)); return [...Object.keys(POBLACION).flatMap((c) => [lluvia(c, 0), huaico(c, 0, 0)]).filter((i) => !suyos.has(i.id)), ...l]; };

test('cada capa es de un tema, y cada capa de un tema existe', () => {
  assert.deepEqual(TEMAS.flatMap((t) => t.capas).sort(), Object.keys(CAPAS).sort());
  for (const t of TEMAS) for (const c of t.capas) assert.equal(CAPAS[c].tema, t.id, c);
});

test('coinciden: suma la intensidad de cada tema, de 0 a 3; dos capas del mismo tema no suman dos veces', () => {
  const { coinciden } = capasDe(...tranquilo(lluvia('20', 3), huaico('20', 2), ind('rio-umbral', '20', 'rios', { rango: 3, valor: 2 }), lluvia('24', 1), dengue('24', 60)));
  const de = (c) => { const { valor, temas, rojos } = coinciden.deptos.get(c); return [valor, temas, rojos]; };
  assert.deepEqual([de('20'), de('24'), de('15')], [[5, ['inundacion', 'huaicos'], 1], [3, ['enfermedades'], 0], [0, [], 0]]);
});

test('coinciden: con los mismos temas en alerta, el de más intensidad va primero y con un tono más oscuro', () => {
  const { coinciden } = capasDe(...tranquilo(lluvia('14', 2), huaico('14', 2), lluvia('24', 3), huaico('24', 3))), de = (c) => coinciden.deptos.get(c);
  assert.deepEqual([de('14').temas, de('14').valor, de('24').valor], [de('24').temas, 4, 6]);
  assert.deepEqual(ranking(coinciden).map((x) => x.codigo), ['24', '14']);
  const claro = capasDe(...tranquilo(lluvia('14', 2), lluvia('24', 3), huaico('24', 3))).coinciden;
  assert.ok(claro.deptos.get('24').tramo > claro.deptos.get('14').tramo);
});

test('coinciden: una tasa o una ocupación suma según su tramo, y la leptospirosis no pasa de 2', () => {
  const suma = (...l) => capasDe(...tranquilo(...l)).coinciden.deptos.get('24').valor, lepto = (v) => ind('leptospirosis-se', '24', 'salud', { valor: v }), camas = (v) => ind('camas-disponibles', '24', 'salud', { valor: v, denominador: 100 });
  assert.deepEqual([5, 10, 50, 100].map((v) => suma(dengue('24', v))), [0, 1, 2, 3]);
  assert.equal(suma(lepto(9e4)), 2);
  assert.deepEqual([40, 30, 15, 5].map((v) => suma(camas(v))), [0, 1, 2, 3]);
});

test('con un solo tema elegido, el mapa, la leyenda y la lista usan los rangos de ese tema', () => {
  const capas = leeCapas(filas(...tranquilo(dengue('24', 60))), ['enfermedades']), capa = deCoinciden(capas, ['enfermedades']);
  assert.deepEqual([capa.solo, capa.deptos.get('24').tramo], ['dengue', 3]);
  assert.match(texto(leyendaMapa(capa)), /Casos de la semana por 100 000 habitantes 100 o más 50 a 100/);
  assert.doesNotMatch(texto(leyendaMapa(capa)), /Intensidad|tema/);
  for (const t of TEMAS) assert.equal(deCoinciden(capas, [t.id]).solo, t.capas[0]);
  assert.equal(deCoinciden(capas, ['enfermedades', 'huaicos']), capas.coinciden);
});

test('coinciden: las diarreas no cuentan, por altas que sean: nadie fija desde cuántas es una alerta', () => {
  const { coinciden, diarreas } = capasDe(...tranquilo(ind('diarreas-se', '18', 'salud', { valor: 9e4 })));
  assert.deepEqual([diarreas.deptos.get('18').tramo, coinciden.deptos.get('18').tramo], [4, 0]);
});

test('coinciden: lo que solo se sabe por departamento no se reparte a sus provincias', () => {
  const { coinciden } = capasDe(...tranquilo(dengue('20', 200), ind('rio-umbral', '20', 'rios', { rango: 3, valor: 2 }), lluvia('2001', 3)));
  assert.deepEqual([coinciden.deptos.get('20').temas, coinciden.finos.get('2001').temas, coinciden.finos.get('2002').temas], [['enfermedades', 'inundacion'], ['inundacion'], []]);
});

test('la leyenda dice qué sumas lleva cada tono, sin huecos ni repetidos, con cinco temas o con dos', () => {
  const dice = (activos) => texto(leyendaMapa(leeCapas(filas(...tranquilo()), activos).coinciden));
  assert.match(dice(TEMAS_CON_LUGAR), /Intensidad, de 15: 13 a 15 10 a 12 7 a 9 4 a 6 1 a 3 0 Sin dato/);
  assert.match(dice(['inundacion', 'huaicos']), /Intensidad, de 6: 5 a 6 4 3 2 1 0 Sin dato/);
});

test('sanitario cuenta desde 85 % de camas ocupadas, en general o en las unidades de dengue; sin informe, es sin dato', () => {
  const libres = (familia, c, valor, denominador) => ind(familia, c, 'salud', { valor, denominador });
  const { coinciden, camas } = capasDe(...tranquilo(libres('camas-disponibles', '23', 15, 100), libres('camas-disponibles', '15', 16, 100), libres('camas-uviclin-libres', '13', 4, 80), libres('camas-disponibles', '17', null, null)));
  const de = (c) => [coinciden.deptos.get(c).temas.includes('sanitario'), coinciden.deptos.get(c).faltan.includes('sanitario')];
  assert.deepEqual([de('23'), de('15'), de('13'), de('17')], [[true, false], [false, false], [true, false], [false, true]]);
  assert.match(camas.deptos.get('23').dice, /85 % ocupadas: quedan 15 de 100/);
});

test('los cinco temas tienen con qué contarse por lugar', () => {
  assert.deepEqual(TEMAS_CON_LUGAR, TEMAS.map((t) => t.id));
});

/** Los que llegan por departamento y ninguna capa pinta, a propósito. Uno que no esté aquí ni en el mapa se vería como «sin dato». */
const SIN_CAPA = {};
test('todo lo que el recolector trae por departamento lo usa alguna capa, o se dice por qué no', () => {
  const todos = DOCS.externo.indicadores, familia = (i) => i.id.split(':')[0], pinta = (l) => JSON.stringify(Object.values(leeCapas(afuera({ ...DOCS, externo: { ...DOCS.externo, indicadores: l } }, AHORA))).map((c) => [...c.deptos]));
  const con = pinta(todos), familias = new Set(todos.filter((i) => i.ambito.nivel === 'departamento' && i.valor !== null).map(familia));
  const sobran = [...familias].filter((f) => !(f in SIN_CAPA) && pinta(todos.filter((i) => familia(i) !== f)) === con);
  assert.deepEqual(sobran, []);
});

test('la lista dice por qué un tema está sin dato', () => {
  const capa = capasDe(...tranquilo(ind('camas-disponibles', 'PE', 'salud', { estado: 'sin_dato', motivo: 'el panel no respondió' }))).coinciden;
  assert.equal(capa.porQue.sanitario, 'el panel no respondió');
});

test('coinciden: un tema que no llegó se nombra como falta, y no como tranquilo', () => {
  const { coinciden } = capasDe(lluvia('20', 3));
  assert.deepEqual(coinciden.deptos.get('20').faltan, ['enfermedades', 'huaicos', 'servicios', 'sanitario']);
  assert.equal(coinciden.deptos.has('15'), false, 'de Lima no llegó nada: sin color, y no «ninguno»');
});

test('coinciden: quitar un tema de la cuenta lo saca del mapa', () => {
  const f = filas(...tranquilo(lluvia('20', 3), huaico('20', 3)));
  assert.deepEqual([leeCapas(f).coinciden.deptos.get('20').valor, leeCapas(f, ['huaicos', 'servicios']).coinciden.deptos.get('20').valor], [6, 3]);
});

test('lo más crítico: más intensidad primero; si empatan, donde vive más gente', () => {
  const { coinciden } = capasDe(...tranquilo(lluvia('24', 3), huaico('24', 3), lluvia('15', 2), huaico('15', 2), lluvia('14', 2), huaico('14', 2), lluvia('06', 3)));
  assert.deepEqual(ranking(coinciden).map((x) => x.codigo), ['24', '15', '14', '06']);
  assert.match(texto(tablaLugares(leeCapas(filas(...tranquilo(lluvia('06', 3), lluvia('24', 3), huaico('24', 3)))))), /Sistema sanitario Tumbes 6 2 .* Cajamarca 3 1 /, 'la tabla, en el mismo orden');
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

test('la tasa de dengue usa la población con que la calcula el CDC; la del censo, solo si no llega', () => {
  const cdc = (gente) => capasDe(ind('dengue-se', '24', 'salud', { valor: 588 }), ind('dengue-casos', '24', 'salud', { valor: 4682, denominador: gente })).dengue.deptos.get('24').valor;
  assert.equal(cdc(335364).toFixed(1), '175.3');
  assert.equal(cdc(null).toFixed(1), (588 / POBLACION['24'] * 1e5).toFixed(1));
});

test('un distrito nuevo se pinta con el aviso del distrito del que se separó, sin contarse dos veces', () => {
  const f = filas(ind('quebradas-distritos', 'PE', 'quebradas', { rango: 3, valor: 1 }), ind('quebradas-distritos', '10', 'quebradas', { rango: 3, valor: 1 }), ind('aviso-quebradas', '100702', 'quebradas', { rango: 3 }), ind('aviso-quebradas-origen', '100704', 'quebradas', { rango: 3 }));
  assert.deepEqual([...leeCapas(f).quebradas.finos.keys()].sort(), ['100702', '100704']);
  assert.equal(cincoTemas(f).find((t) => t.id === 'huaicos').numeros[1].grande, '1');
});

test('la lluvia de un distrito manda sobre la de su provincia, que lleva la del peor', () => {
  const capa = capasDe(...tranquilo(lluvia('20', 3), lluvia('2001', 3), lluvia('200104', 1))).lluvia;
  assert.deepEqual([enDistrito(capa, '200104').rango, enDistrito(capa, '200101').rango], [1, 3]);
});

test('los tres departamentos más altos van debajo de su indicador; sin reparto, lo dice', () => {
  const f = filas(...[['15', 5836], ['13', 3469], ['20', 3021], ['24', 588]].map(([c, valor]) => ind('dengue-se', c, 'salud', { valor })), ind('dengue-se', 'PE', 'salud', { valor: 20849 }));
  const t = cincoTemas(f).find((x) => x.id === 'enfermedades'), con = texto(tarjeta(t, AHORA, f));
  assert.match(con, /Lima 5836 La Libertad 3469 Piura 3021 y 1 más/);
  assert.match(con, /Por departamento: sin dato/);
  assert.doesNotMatch(texto(tarjeta(t, AHORA)), /3469/, 'el diseño 1 queda como estaba');
});

test('un corte de agua de un distrito pinta su lugar, y no toda su región', () => {
  const capas = capasDe(ind('agua-cortes', '20', 'agua', { valor: 1 }), ind('corte-imprevisto', '200101', 'agua'));
  assert.deepEqual([...capas.agua.finos.keys()], ['200101']);
  assert.equal(capas.coinciden.finos.get('2002').tramo, 0, 'otra provincia de Piura');
});

test('la ventana de un departamento dice los cinco temas, también los que no llegaron', () => {
  const dice = texto(detalleLugar('20', capasDe(...tranquilo(lluvia('20', 3)))));
  for (const t of TEMAS) assert.ok(dice.includes(t.titulo), t.titulo);
  assert.match(dice, /^Intensidad 3 de 15: 1 tema en alerta, 1 en rojo, 3 sin dato : Inundación/);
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

test('una cifra que cambia dentro de su tramo también cambia en el mapa', () => {
  const con = (casos) => filas(ind('dengue-se', '24', 'salud', { valor: casos, nombre: 'Casos de dengue de la SE 48, del 29/11 al 05/12' }));
  const { m, caja } = mapa({ pais: PAIS, distritos: {}, falla: false }, con(150)), antes = m.sigue(con(150));
  m.pinta();
  const dibujo = caja.innerHTML; caja.childElementCount = 1;
  const luego = m.sigue(con(300));
  assert.equal(luego.capa.deptos.get('24').tramo, antes.capa.deptos.get('24').tramo, 'el color es el mismo');
  assert.notEqual(luego.capa.deptos.get('24').valor, antes.capa.deptos.get('24').valor);
  m.pinta();
  assert.notEqual(caja.innerHTML, dibujo);
});

test('el mapa plegado nombra los temas que no llegaron, y un cero dice sobre cuántos departamentos', () => {
  const tira = tiraMapa({ capas: capasDe(ind('dengue-se', '24', 'salud', { valor: 1, nombre: 'Casos de dengue de la SE 48, del 29/11 al 05/12' })) });
  assert.deepEqual(tira[0], ['0', 'departamentos con un tema en alerta, de 1 con dato']);
  assert.equal(tira[1][0], 's/d');
  assert.equal(tira[1][1].split(', ').length, 4, tira[1][1]);
});

test('sin los distritos se pinta por departamento, y se dice', () => {
  const f = filas(...tranquilo(lluvia('20', 3), lluvia('2001', 3))), { m, caja } = mapa({ pais: PAIS, distritos: {}, falla: true }, f);
  m.acciones.capa('lluvia');
  const estado = m.sigue(f);
  assert.equal(caja.innerHTML.match(/data-depto="\d\d"/g).length, 25);
  assert.match(estado.falta, /departamento/);
});

test('el mapa solo pide los distritos que va a usar', () => {
  const { m, pedidos } = mapa({ pais: PAIS, distritos: {}, falla: false });
  m.pide();
  assert.deepEqual(pedidos.filter((l) => l.length), [], '«Dónde coinciden» abre por departamento, como su lista');
  pedidos.length = 0;
  m.acciones.capa('lluvia');
  m.acciones.depto('20');
  m.acciones.pais();
  m.acciones.corte();
  assert.deepEqual([pedidos[0].length, pedidos[1], pedidos[2].length, pedidos.at(-1)], [25, ['20'], 25, []]);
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

// --- Lo que halló la revisión de datos del 28 de diciembre de 2026 ---------------------------------------------------------------

const SE50 = 'Casos de dengue de la SE 50, del 13/12 al 19/12', CORTE = '2026-12-28T13:00:00Z';
test('una semana que terminó hace menos de 14 días todavía sube, también en el cambio de año', () => {
  assert.deepEqual([todaviaSube(SE50, CORTE), todaviaSube(SE50, '2027-01-01T13:00:00Z'), todaviaSube(SE50, '2027-01-02T00:00:00Z')], [true, true, false]);
  assert.deepEqual([todaviaSube('Casos en la semana', CORTE), todaviaSube(SE50, null)], [false, false]);
});

test('dengue y leptospirosis: con la semana sin completar no hay marca ni «sin cambio», y se dice que puede subir', () => {
  const de = (id, cambio, dias) => tema('enfermedades', ind(`${id}-se`, 'PE', 'salud', { valor: 21620, nombre: `Casos, ${dias}` }), ind(cambio, 'PE', 'salud', { valor: 0, unidad: '%' })).numeros.find((x) => x.id === id);
  for (const [id, cambio] of [['dengue', 'dengue-cambio'], ['leptospirosis', 'leptospirosis-se-cambio']]) {
    const abierta = de(id, cambio, 'del 20/12 al 26/12'), cerrada = de(id, cambio, 'del 13/12 al 19/12');
    assert.deepEqual([abierta.cambio, abierta.extra], [null, 'del 20 al 26 dic; puede subir'], id);
    assert.deepEqual([cerrada.cambio.delta, cerrada.extra], [0, 'del 13 al 19 dic; sin cambio'], id);
  }
  const f = filas(ind('dengue-se', 'PE', 'salud', { valor: 620, nombre: 'Casos, del 20/12 al 26/12' }), ind('dengue-cambio', 'PE', 'salud', { valor: 0, unidad: '%' })).find((x) => x.id === 'salud');
  assert.equal(f.texto, 'Dengue: 620 casos del 20 al 26 dic, puede subir');
});

test('menos de 5 personas no es «sin dato»: se pinta en el tramo más bajo posible y se dice', () => {
  const pocos = (familia, codigo) => ind(familia, codigo, 'salud', { valor: null, estado: 'sin_dato', motivo: 'Menos de 5 personas: no se da el número', datosHasta: null });
  const capas = leeCapas(filas(dengue('20', 60), pocos('dengue-se', '05'), pocos('dengue-muertes', '07'), ind('dengue-muertes', '20', 'salud', { valor: 40 }), ind('dengue-se', '09', 'salud', { valor: null, estado: 'sin_dato', motivo: 'no respondió', datosHasta: null })));
  assert.deepEqual([capas.dengue.deptos.get('05').dice, capas.dengue.deptos.get('05').tramo, capas.dengue.deptos.has('09')], ['menos de 5 casos', 0, false]);
  assert.deepEqual([capas.muertes.deptos.get('07').dice, capas.muertes.deptos.get('07').tramo], ['menos de 5 fallecidos', 1]);
});

test('la leyenda dice los cortes con sus decimales, y ninguna cifra se redondea al tramo de arriba', () => {
  const dice = texto(leyendaMapa({ ...CAPAS.leptospirosis, id: 'leptospirosis' }));
  assert.match(dice, /0,1 a 1/);
  assert.match(dice, /menos de 0,1/);
  assert.deepEqual([sinSubir(49.55), sinSubir(0.27, 0), sinSubir(0), sinSubir(9.99), sinSubir(100)], ['49', 'menos de 1', '0', '9,9', '100']);
});

test('coinciden: «en rojo» es cualquier tema en 3, también dengue y camas; cuidados intensivos no pasa por el nivel del tema', () => {
  const camas = (familia, valor) => ind(familia, '24', 'salud', { valor, denominador: 100 });
  const capas = leeCapas(filas(dengue('24', 150), camas('camas-disponibles', 50), camas('camas-uci-disponibles', 0)));
  assert.deepEqual([capas.coinciden.deptos.get('24').rojos, capas.coinciden.deptos.get('24').valor], [1, 3]);
  assert.doesNotMatch(texto(tablaLugares(capas)), /Cuidados intensivos/);
});

test('huaicos: el número no se lee como que no pasa nada, y el aviso de lluvia dice que su hora es la de lectura', () => {
  assert.doesNotMatch(readFileSync(new URL('temas.js', JS), 'utf8'), /no hay lista oficial/);
  assert.match(texto(tarjeta(tema('inundacion', lluvia('2001', 3), lluvia('20', 3)), AHORA)), /leído/);
});

const reporte = (familia, codigo, valor) => ind(familia, codigo, 'impacto', { valor, nombre: 'Al menos: fallecidos por huaicos, en reportes del COEN desde el 24/12' });
test('las víctimas salen con «al menos», desde cuándo y dónde; el distrito no se suma otra vez en su departamento', () => {
  const con = filas(reporte('fallecidos-huaicos', 'PE', 90), reporte('desaparecidos-huaicos', 'PE', 44), reporte('fallecidos-huaicos', '21', 64), reporte('fallecidos-huaicos', '210309', 64), reporte('desaparecidos-huaicos', '210309', 44), reporte('fallecidos-huaicos', '09', 26), reporte('fallecidos-lluvias', 'PE', 3));
  const de = (t) => cincoTemas(con).find((x) => x.id === t).numeros.filter((x) => x.id.startsWith('victimas')).map((x) => [x.grande, x.que, x.extra]);
  assert.deepEqual([de('huaicos'), de('inundacion'), de('servicios')], [[['90', 'fallecidos, al menos', '44 desaparecidos; COEN, desde el 24/12']], [['3', 'fallecidos, al menos', 'COEN, desde el 24/12']], []]);
  assert.deepEqual(dondeDe('victimas-huaicos', con).lugares.map((x) => [x.codigo, x.valor, x.que]), [['210309', 64, '64 fallecidos; 44 desaparecidos'], ['09', 26, '26 fallecidos']]);
});

test('sin reporte de víctimas no hay renglón, ni un cero', () => {
  for (const t of cincoTemas(filas(lluvia('20', 3), huaico('PE', 2)))) assert.ok(!t.numeros.some((x) => x.id.startsWith('victimas')), t.id);
});

test('el reporte de vías se fecha por su turno, porque el MTC no da la hora', () => {
  assert.deepEqual([turnoDe('2026-12-28T17:00:00Z'), turnoDe('2026-12-28T05:00:00Z')], ['noche del 28 dic', 'mañana del 28 dic']);
  const dice = texto(tarjeta(tema('servicios', ind('vias', 'PE', 'transporte', { valor: 15, denominador: 139, datosHasta: '2027-01-03T17:00:00Z' })), AHORA));
  assert.match(dice, /15 .*124 más restringidos · noche del 3 ene/);
  assert.doesNotMatch(dice, /12:00/);
});

// --- El titular cuando ya pasó algo grande ---------------------------------------------------------------------------

const { hechosGraves } = await import('../../../public/assets/js/tablero/hechos.js');
const T_HECHO = Date.parse('2026-12-29T01:00:00Z');
const hecho = (id, valor, mas = {}) => ({ id, familia: id.split(':')[0], valor, estado: 'vigente', datosHasta: '2026-12-28T23:21:00Z', nombre: 'x', ambito: { codigo: id.split(':')[1], nivel: id.endsWith(':PE') ? 'nacional' : 'departamento', nombre: { '04': 'Arequipa', 20: 'Piura' }[id.split(':')[1]] || 'Perú' }, ...mas });
const tramoEn = (codigo, via, k, porque = 'derrumbe') => hecho(`tramo:${k}`, null, { nombre: `${via}, km ${k}, cerrada por ${porque}`, ambito: { codigo, nivel: 'distrito', nombre: 'x' } });
const abre = (...lista) => hechosGraves([{ lista: lista.slice(0, 1) }, { lista: lista.slice(1) }], T_HECHO);

const km = (codigo, via, ...tramos) => tramos.map((t, k) => ({ ...tramoEn(codigo, via, k), nombre: `${via}, km ${t}, cerrada por derrumbe. Tramo: A - B` }));

test('abre con lo que ya pasó, con quién lo dice y a qué hora', () => {
  const vias = hecho('vias:04', 3, { datosHasta: '2026-12-28T17:00:00Z' }), sur = km('040307', 'Panamericana Sur', '1+000 a 2+000', '5+000 a 6+000', '9+000');
  assert.deepEqual(abre(hecho('fallecidos-lluvias:PE', 12), hecho('fallecidos-huaicos:PE', 90), hecho('vias:PE', 15), hecho('vias:20', 1), vias, ...sur),
    { texto: 'Al menos 90 fallecidos por huaicos. Panamericana Sur cerrada en 3 lugares de Arequipa', fuentes: ['COEN, 18:21', 'MTC, noche del 28 dic'] });
});

test('siete registros del MTC del 28 de diciembre, cuatro dentro de otro, son tres lugares', () => {
  const siete = km('040206', 'Panamericana Sur', '764+900 a 764+940', '764+000 a 764+100', '765+900 a 765+925', '762+900 a 762+950', '780+050 a 780+100', '722+800 a 735+000', '762+000 a 771+000');
  assert.equal(abre(hecho('vias:04', 7), ...siete).texto, 'Panamericana Sur cerrada en 3 lugares de Arequipa');
  assert.equal(abre(hecho('vias:04', 5), ...siete.slice(0, 4), siete[6]), null, 'cinco registros de un solo lugar no llegan al corte');
  assert.match(dondeDe('transporte', [{ lista: siete }]).nota, /^Son 7 registros del MTC en 3 lugares/);
  assert.match(dondeDe('transporte', [{ lista: siete.slice(5) }]).nota, /^Son los tramos/, 'si ninguno se superpone no se dice nada');
});

test('no nombra una sola vía si son varias o si es solo un código, y sin la lista entera dice registros', () => {
  const vias = hecho('vias:04', 3), dice = (...t) => abre(vias, ...t).texto, sur = km('04', 'Panamericana Sur', '1+000', '5+000'), otra = km('04', 'PE-34A', '1+000', '5+000', '9+000');
  assert.equal(dice(...sur, otra[0]), 'Vías nacionales cerradas en 3 lugares de Arequipa', 'el mismo kilómetro de otra vía es otro lugar');
  assert.equal(dice(...otra), 'Vías nacionales cerradas en 3 lugares de Arequipa');
  assert.equal(dice(...sur), '3 cierres de vía nacional registrados en Arequipa');
});

test('lo atrasado, lo que no trae cifra y lo que no llega al corte dejan abrir al aviso', () => {
  const viejo = { estado: 'atrasado' };
  assert.equal(abre(hecho('fallecidos-huaicos:PE', 90, viejo), hecho('vias:04', 7, viejo), hecho('fallecidos-lluvias:PE', null), hecho('fallecidos-lluvias:PE', 9), hecho('vias:20', 2), hecho('vias:PE', 40), hecho('fallecidos-huaicos:04', 50)), null);
  assert.equal(hechosGraves([], T_HECHO), null);
});

test('un tema leído a medias dice qué capa falta: un «0» de ríos no es calma si no llegó la lluvia', () => {
  const quieto = ind('rio-umbral', '20', 'rios', { rango: 0, valor: 0 });
  const solo = leeCapas(filas(quieto)), con = leeCapas(filas(quieto, lluvia('20', 0)));
  assert.match(solo.coinciden.nota, /Falta: aviso de lluvia\./);
  assert.doesNotMatch(con.coinciden.nota, /lluvia/);
});
