// «Cómo amaneció»: los cinco temas, las capas del mapa y qué se dice cuando algo no llega.
// Sin navegador: node --test python/tests/js/tablero-cinco-temas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deDocs } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { CAPAS, deCoinciden, enDistrito, leeCapas, provinciasDe, ranking, TEMAS_CON_LUGAR } = await import(new URL('capas.js', JS));
const { giro, mismoDia, ocupadas, sinSubir, todaviaSube } = await import(new URL('cifras.js', JS));
const { colorDe } = await import(new URL('color-tema.js', JS));
const { porQueSigue } = await import(new URL('disposicion.js', JS));
const { conNumeros } = await import(new URL('elegidos.js', JS));
const { gravedadDe } = await import(new URL('gravedad.js', JS));
const { nivelTema, rumboDelTema } = await import(new URL('nivel-tema.js', JS));
const { conSemaforo } = await import(new URL('semaforo.js', JS));
const { dondeDe, noSuma } = await import(new URL('donde.js', JS));
const { lugar: ubica } = await import(new URL('explica.js', JS));
const { turnoDe } = await import(new URL('tiempo.js', JS));
const { afuera, DIMENSIONES, sinRojos } = await import(new URL('modelo1.js', JS));
const { cincoTemas, contexto, deLejos, temaDeFila, TEMAS } = await import(new URL('temas.js', JS));
const { luz } = await import(new URL('piezas.js', JS));
const { detalleLugar, detalleTema, explicaTema, listaDe, panelMapa, tablaLugares, tarjeta, tiraMapa, todoLoDicho } = await import(new URL('temas-vista.js', JS));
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
/** Un número que solo sale al abrir su tema. */
const alAbrir = (t, id) => t.despues.find((x) => x.id === id);
const lluvia = (codigo, rango) => ind('aviso-lluvia', codigo, 'lluvia', { rango });
const huaico = (codigo, rango, valor = 1) => ind('quebradas-distritos', codigo, 'quebradas', { rango, valor });
const dengue = (codigo, porCien) => ind('dengue-se', codigo, 'salud', { valor: codigo === 'PE' ? porCien : Math.ceil(porCien * POBLACION[codigo] / 1e5) });

test('en la sala, un número atrasado no pasa por el de hoy: se dice hasta qué día llega', () => {
  const semana = (familia, mas = {}) => ind(familia, 'PE', 'salud', { valor: 9000, nombre: 'Casos de la SE 52, del 27/12 al 02/01', ...mas });
  const vieja = semana('dengue-se', { nombre: 'Casos de dengue de la SE 45, del 08/11 al 14/11', estado: 'atrasado', motivo: 'no respondió' });
  const deSala = (...l) => /<p class="tb-solo-sala tb-cuando">(.*?)<\/p>/.exec(String(tarjeta(tema('enfermedades', ...l), AHORA)))?.[1] ?? '';
  assert.equal(deSala(vieja), 'Dengue: dato atrasado, al 14 nov');
  assert.equal(deSala({ ...vieja, nombre: 'Casos de dengue' }), 'Dengue: dato atrasado, al 4 ene', 'sin la semana en el nombre, el día del dato');
  assert.equal(deSala(semana('dengue-se')), '', 'al día no hay nada que avisar');
  assert.match(texto(tarjeta(tema('enfermedades', vieja), AHORA)), /casos de dengue dengue Dato atrasado, al 14 nov/, 'también en la laptop');
});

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
  assert.deepEqual([prevista.grande, prevista.extra, prevista.certeza], ['2', '1 en rojo, 1 en naranja', 'aviso']);
});

test('sin dato no es cero: «s/d», su motivo y ninguna palabra que diga que ya ocurre', () => {
  const t = tema('inundacion', ind('aviso-lluvia', 'PE', 'lluvia', { estado: 'sin_dato', motivo: 'no respondió (HTTP 503)', datosHasta: null })), dice = texto(tarjeta(t, AHORA));
  assert.deepEqual(t.numeros.map((x) => [x.grande, x.hay]), [['s/d', false], ['s/d', false]]);
  assert.deepEqual([t.palabra, /no respondió/i.test(dice), /Proy/.test(dice)], ['Sin dato', true, false]);
});

test('una cifra semanal que se atrasó se sigue viendo con su fecha, y el tema dice «Atrasado»; un aviso viejo, no', () => {
  const viejo = { estado: 'atrasado', motivo: 'El último boletín llega hasta el 05/12' };
  const t = tema('enfermedades', ind('leptospirosis-se', 'PE', 'salud', { valor: 31205, ...viejo }));
  assert.deepEqual([alAbrir(t, 'leptospirosis').grande, alAbrir(t, 'leptospirosis').viejo, t.palabra], ['31.205', true, 'Atrasado']);
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).numeros[1].grande, 's/d', 'un aviso de hace días no dice nada de hoy');
  assert.equal(tema('inundacion', { ...lluvia('2001', 3), ...viejo }).palabra, 'Atrasado', 'llegó y es de antes: no es lo mismo que no haber llegado nunca');
});

test('un rojo que ninguno de los dos números cuenta se nombra en la tarjeta', () => {
  const gas = ind('emergencia-suministro', '04', 'transporte', { nombre: 'Suministro de gas natural en emergencia, 040' });
  const t = tema('servicios', ind('combustible', 'PE', 'transporte', { valor: 1 }), gas);
  assert.match(texto(tarjeta(t, AHORA)), /Rojo: Energía : Suministro de gas natural en emergencia: 04/);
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

test('el máximo de «Lo más crítico» es el de los temas que se cuentan, y no siempre 15', () => {
  const capas = capasDe(...tranquilo(lluvia('20', 3), huaico('20', 3)));
  const dice = (capa) => texto(panelMapa({ capa, capas, activos: capa.activos, depto: '', numero: null, porDepto: true, falta: '' }, '', AHORA));
  assert.match(dice(capas.coinciden), /Lo más crítico de 15/);
  const dos = leeCapas(filas(...tranquilo(lluvia('20', 3), huaico('20', 3))), ['inundacion', 'huaicos']);
  assert.match(dice(dos.coinciden), /Lo más crítico de 6/);
  assert.doesNotMatch(dice(deCoinciden(dos, ['huaicos'])), /Lo más crítico de/, 'un solo tema va con sus niveles, sin suma');
});

const cortesLuz = (codigo, valor, mas) => ind('luz-cortes', codigo, 'transporte', { valor, unidad: 'cortes', ...mas }), sinRetorno = (valor) => ind('luz-abiertos', 'PE', 'transporte', { valor });
test('la electricidad entra como un número más de «Servicios esenciales», con su lista y su capa', () => {
  const l = [cortesLuz('PE', 8), sinRetorno(2), cortesLuz('14', 5), cortesLuz('20', 3)], x = tema('servicios', ...l).numeros.find((n) => n.id === 'luz');
  assert.deepEqual([x.grande, x.que, x.extra, x.linea], ['8', 'cortes de luz en 24 horas', 'en total, 2 aún sin retorno', undefined]);
  const [t] = cincoTemas(filas(...l)).filter((y) => y.id === 'servicios');
  assert.match(texto(tarjeta(t, AHORA)), /8 cortes de luz en 24 h, al menos.*En total, 2 aún sin retorno/, 'es una cifra grande, como la de agua, y no dice que esté completa');
  const cero = tema('servicios', cortesLuz('PE', 0), sinRetorno(2)).numeros.find((n) => n.id === 'luz');
  assert.deepEqual([cero.grande, cero.corto, cero.extra], ['0', 'cortes de luz registrados en 24 h', 'en total, 2 aún sin retorno'], 'sin cortes nuevos, los de antes que no vuelven se siguen diciendo');
  assert.match(x.largo, /las empresas registran tarde/, 'el porqué del «al menos» va en su ventana');
  assert.deepEqual(dondeDe({ id: 'luz' }, filas(...l)).lugares.map((d) => [d.codigo, d.valor]), [['14', 5], ['20', 3]]);
  assert.equal(dondeDe({ id: 'luz' }, filas(cortesLuz('PE', 1), cortesLuz('14', 1))).lugares[0].que, '1 corte registrado en 24 horas');
  const doble = [cortesLuz('PE', 1), cortesLuz('12', 1), cortesLuz('19', 1)], uno = tema('servicios', ...doble).numeros.find((n) => n.id === 'luz');
  assert.equal(noSuma(uno, dondeDe({ id: 'luz' }, filas(...doble))), '', 'un corte que toca dos departamentos no es una diferencia con la fuente');
  const { deptos } = leeCapas(filas(...l)).luz;
  assert.deepEqual([deptos.size, deptos.get('01').dice, deptos.get('14').dice], [25, 'ningún corte registrado en 24 horas', '5 cortes registrados en 24 horas']);
});

test('la media fila que deja una cifra sola lleva los datos de un renglón; sin media fila, van debajo', () => {
  const de = (...l) => String(tarjeta(cincoTemas(filas(...l)).find((y) => y.id === 'servicios'), AHORA));
  const agua = ind('agua-cortes', 'PE', 'agua', { valor: 20 }), vias = ind('vias-cerradas', 'PE', 'transporte', { valor: 15 });
  const papa = ind('precio-papa', '15', 'alimentos', { valor: 4.25, unidad: 'S/' });
  const cifras = (h) => (h.match(/data-kpi="/g) || []).length;
  const con = de(agua, vias, cortesLuz('PE', 8), papa), sin = de(agua, vias, papa);
  assert.deepEqual([cifras(con), cifras(sin)], [3, 2]);
  assert.ok(con.includes('tb-al-lado') && con.indexOf('tb-al-lado') < con.indexOf('tb-renglones'));
  assert.ok(!sin.includes('tb-al-lado') && sin.indexOf('tb-en-linea') > sin.indexOf('tb-renglones'));
  assert.deepEqual([con, sin].map((h) => h.match(/data-lista="papa"/g)?.length), [1, 1], 'no se pierde ni se repite');
});

test('si los fallecidos cierran la tarjeta, los datos de un renglón van debajo y no se pierden', () => {
  const l = filas(ind('precio-papa', '15', 'alimentos', { valor: 4.25, unidad: 'S/' }), cortesLuz('PE', 8), ind('fallecidos-huaicos', 'PE', 'impacto', { valor: 90, nombre: 'Al menos: fallecidos por huaicos, en reportes del COEN desde el 24/12' }));
  const [servicios, huaicos] = ['servicios', 'huaicos'].map((id) => cincoTemas(l).find((y) => y.id === id)), muertes = huaicos.numeros.find((x) => x.renglon);
  const luz = servicios.numeros.find((x) => x.id === 'luz'), papa = servicios.numeros.find((x) => x.id === 'papa');
  for (const numeros of [[luz, muertes, papa], [luz, muertes, { ...luz, id: 'agua' }, papa]]) {
    const h = String(tarjeta({ ...servicios, numeros }, AHORA));
    assert.equal(h.match(/data-lista="papa"/g)?.length, 1, `${numeros.length} números: ni se pierde ni se repite`);
    assert.ok(!h.includes('tb-al-lado') && h.indexOf('data-lista="papa"') > h.indexOf('tb-renglones'), 'la fila de los fallecidos no es media fila');
  }
});

test('un precio atrasado lleva el día de Lima, también si se leyó de noche', () => {
  const papa = ind('precio-papa', '15', 'alimentos', { valor: 4.25, unidad: 'S/', estado: 'atrasado', motivo: 'No llegó un dato más nuevo', datosHasta: '2026-12-25T03:00:00Z' });
  assert.equal(tema('servicios', papa).numeros.find((n) => n.id === 'papa').breve, '(atrasado, 24 dic)'); // en Lima, las 22:00 del 24
});

test('si toda la lectura de luz falla, la emergencia de gas conserva sus lugares', () => {
  const gas = { rango: 3, clase: 'evento', nombre: 'Suministro de gas natural en emergencia, 040-2026-MINEM-VMH' };
  const caida = { estado: 'sin_dato', motivo: 'OSINERGMIN: no respondió', datosHasta: null };
  const t = cincoTemas(filas(cortesLuz('PE', null, caida), ind('emergencia-suministro', '04', 'transporte', gas), ind('emergencia-suministro', '18', 'transporte', gas))).find((y) => y.id === 'servicios');
  assert.deepEqual(t.mas.map((x) => x.titulo), ['Energía'], '«Electricidad» no se repite: ya lo dice su «s/d»');
  const h = String(tarjeta(t, AHORA)), sin = (clase) => texto(h.replace(new RegExp(`<span class="${clase}">[^<]*</span>`, 'g'), ''));
  assert.match(sin('tb-mas-breve'), /Energía : Suministro de gas natural en emergencia: 04 y 18$/);
  assert.match(sin('tb-mas-largo'), /Gas en emergencia : 04 y 18$/, 'corta también dice que es una emergencia');
});

test('si OSINERGMIN no respondió se dice «s/d»; con una copia, su cifra va con el motivo, y los demás departamentos no quedan en cero', () => {
  const de = (...l) => tema('servicios', ...l).numeros.find((n) => n.id === 'luz');
  const caida = de(cortesLuz('PE', null, { estado: 'sin_dato', motivo: 'OSINERGMIN: no respondió', datosHasta: null }));
  assert.deepEqual([caida.grande, caida.extra, caida.hay], ['s/d', 'OSINERGMIN: no respondió', false]);
  const vieja = { estado: 'atrasado', motivo: 'Copia con datos hasta el 28/12 a las 05:52: OSINERGMIN no se pudo leer' }, x = de(cortesLuz('PE', 8, vieja));
  assert.deepEqual([x.grande, x.viejo, x.extra, x.largo], ['8', true, 'es una copia', vieja.motivo], 'en la tarjeta va corto; el motivo entero, en su ventana');
  assert.equal(de(cortesLuz('PE', 8, { estado: 'atrasado', motivo: 'No llegó un dato más nuevo' })).extra, 'No llegó un dato más nuevo', 'lo que solo venció no es una copia');
  assert.ok(![caida, x, de(cortesLuz('PE', 0))].some((n) => /al menos/.test(n.corto)), '«0, al menos» o «s/d, al menos» no dicen nada');
  assert.deepEqual([de(cortesLuz('PE', 0)).corto, de(cortesLuz('PE', 0)).extra], ['cortes de luz registrados en 24 h', 'las empresas registran tarde']);
  assert.equal(leeCapas(filas(cortesLuz('PE', 8, vieja), cortesLuz('14', 5, vieja))).luz.deptos.has('01'), false);
});

test('más de un millón se dice en millones, con su palabra', () => {
  const x = alAbrir(tema('enfermedades', ind('diarreas-casos', 'PE', 'salud', { valor: 1435435, nombre: 'Episodios de diarrea de 2026, hasta la SE 52' })), 'diarreas');
  assert.deepEqual([x.grande, x.que], ['1,4', 'millones de episodios de diarrea en 2026']);
});

test('el año es el del boletín: la semana 52 de 2026 termina en enero de 2027 y no pasa a sus fallecidos a 2027', () => {
  const con = (nombre) => alAbrir(tema('enfermedades', ind('diarreas-muertes', 'PE', 'enfermedades', { valor: 10, nombre, datosHasta: '2027-01-03T04:59:59Z' })), 'diarreas').fallecidos.anio;
  assert.equal(con('Muertes por diarrea de 2026, hasta la SE 52'), 'en 2026');
  assert.equal(con('Muertes por diarrea de 2027, hasta el 02/01, con las que se investigan'), 'en 2027');
  assert.equal(con('Muertes por diarrea'), 'hasta el 2 ene', 'sin año publicado va el corte, y no un año supuesto');
});

test('sin el nivel de cada distrito, los huaicos no dicen «0» ni «ninguna»: s/d, con el rojo que sí se conoce', () => {
  const pais = huaico('PE', 3, 20), uno = ind('aviso-quebradas', '200101', 'quebradas', { rango: 3 }), num = (...l) => tema('huaicos', ...l).numeros.find((x) => x.id === 'quebradas');
  assert.deepEqual([num(pais, uno).grande, num(pais, uno).rango], ['s/d', 3]);
  assert.deepEqual([num(huaico('PE', 0, 0)).grande, num(huaico('PE', 0, 0)).extra], ['0', 'ninguna zona'], 'con cero distritos en el país, cero sí es cero');
});

test('la lista de los huaicos cuenta lo mismo que su tarjeta, en la misma unidad', () => {
  const l = [huaico('PE', 3, 20), huaico('20', 3, 20), ind('aviso-quebradas', '200101', 'quebradas', { rango: 3 })], x = tema('huaicos', ...l).numeros.find((y) => y.id === 'quebradas');
  assert.deepEqual([x.grande, x.que.split(' ')[0]], ['1', 'departamentos']);
  assert.deepEqual(dondeDe({ id: 'quebradas' }, filas(...l)).lugares.map((d) => d.codigo), ['20']);
  assert.deepEqual(dondeDe({ id: 'quebradas' }, filas(l[0], l[2])).lugares.map((d) => d.codigo), ['200101'], 'si a la tarjeta le falta el resto, la lista trae el que se conoce');
});

test('una capa que falta dice su motivo, y no el de otro dato de su misma fila', () => {
  const { camas } = capasDe(ind('dengue-se', 'PE', 'salud', { estado: 'atrasado', motivo: 'boletín viejo' }), ind('camas-disponibles', 'PE', 'salud', { estado: 'sin_dato', motivo: 'el panel no respondió' }));
  assert.equal(camas.motivo, 'el panel no respondió');
});

test('un número se nombra aunque no haya llegado nada de su tema, y ninguno sale dos veces', () => {
  const vacios = cincoTemas(filas(lluvia('20', 1))).flatMap((t) => [...t.numeros, ...t.despues]);
  assert.equal(new Set(vacios.map((x) => x.id)).size, vacios.length);
  assert.deepEqual(vacios.filter((x) => x.id === 'neumonias').map((x) => [x.que, x.grande]), [['casos de neumonía', 's/d']]);
});

test('dengue y leptospirosis llevan casos de la semana y fallecidos del año, y dicen cuántos faltan confirmar', () => {
  const t = tema('enfermedades', dengue('PE', 21620), ind('dengue-muertes', 'PE', 'salud', { valor: 470 }), ind('dengue-muertes-confirmadas', 'PE', 'salud', { valor: 331 }));
  const { fallecidos: f } = t.numeros[1];
  assert.deepEqual([t.numeros.map((x) => x.id), f.grande, f.resto, alAbrir(t, 'leptospirosis').fallecidos.grande], [['dengue-anio', 'dengue'], '470', '139 por confirmar', 's/d']);
});

test('el porcentaje de camas ocupadas se redondea normal, pero no dice 100 si queda una libre ni 0 si hay una ocupada', () => {
  assert.deepEqual([77.4, 77.5, 77.6, 99.6, 100, 0.2, 0].map(ocupadas), ['77 %', '78 %', '78 %', '99 %', '100 %', '1 %', '0 %']);
});

test('camas: qué parte está ocupada, dónde más y en qué región; sin el panel, sin dato y no cero', () => {
  const depto = (codigo, nombre, valor, denominador) => ({ ...ind('camas-disponibles', codigo, 'salud', { valor, denominador }), ambito: { nivel: 'departamento', codigo, nombre } });
  const pais = ind('camas-disponibles', 'PE', 'salud', { valor: 4260, denominador: 15897 }), camas = (...l) => tema('sanitario', ...l).numeros[1], enTodo = (...l) => tema('sanitario', ...l).numeros[0];
  // Tacna, 9 de 189 libres: 95,2 %. Costa, con Lima: 180 + 4836 de 189 + 6171 = 5016 de 6360, 78,8 %. El promedio de los dos porcentajes daría 86.
  const x = camas(pais, depto('23', 'Tacna', 9, 189), depto('15', 'Lima', 1335, 6171), depto('21', 'Puno', 400, 1000));
  assert.deepEqual([x.grande, x.corto, x.otro.grande, x.otro.corto], ['95 %', 'camas ocupadas en Tacna', '79 %', 'camas ocupadas en la costa']);
  assert.match(x.largo, /costa 79 % \(5016 de 6360\), sierra 60 % \(600 de 1000\)[^]*Todo el país: 73 %[^]*Sin dato: Amazonas/);
  assert.deepEqual([enTodo(pais).grande, enTodo(pais).que, camas(pais).grande], ['73 %', 'camas ocupadas en todo el país', 's/d'], 'sin departamentos, el del país sigue y el otro dice que falta');
  assert.match(x.largo, new RegExp(`Todo el país: ${enTodo(pais).grande} `), 'el país dice lo mismo en los dos');
  assert.deepEqual([enTodo(lluvia('20', 1)).grande, camas(lluvia('20', 1)).grande], ['s/d', 's/d']);
  assert.equal(enTodo(ind('camas-disponibles', 'PE', 'salud', { valor: 90, denominador: 40 })).grande, 's/d', 'más libres que camas no es un porcentaje');
  const uviclin = tema('sanitario', ind('camas-uviclin-libres', 'PE', 'salud', { valor: 177, denominador: 840 })).despues[0];
  assert.deepEqual([uviclin.grande, uviclin.extra, uviclin.largo], ['177', '21 % de 840', '21 % libre, de 840']);
});

test('el color de las camas es el del departamento que se muestra, y no el del país', () => {
  const depto = (codigo, nombre, valor, denominador) => ({ ...ind('camas-disponibles', codigo, 'salud', { valor, denominador }), ambito: { nivel: 'departamento', codigo, nombre } });
  const f = filas(ind('camas-disponibles', 'PE', 'salud', { valor: 4260, denominador: 15897 }), depto('23', 'Tacna', 9, 189), depto('15', 'Lima', 1335, 6171));
  const [pais, x] = conSemaforo(cincoTemas(f), f, [soloValor('camas-ocupacion', 80, 90)]).find((t) => t.id === 'sanitario').numeros;
  assert.deepEqual([x.semaforo.color, x.semaforo.lugar], ['rojo', 'Tacna'], 'con el 73 % del país saldría en verde junto a un 95 %');
});

// --- Subió o bajó --------------------------------------------------------------------------------------------------------

const AYER = '2027-01-03T12:00:00Z', antes = (valor, datosHasta = AYER) => ({ anterior: { valor, datosHasta } });
/** La marca de un número: su signo y lo que dice, o ``null``. */
const marcaDe = (t, id) => { const [, trozo] = String(tarjeta({ ...t, numeros: [...t.numeros, ...t.despues].filter((x) => x.id === id) }, AHORA)).match(/(<span class="tb-giro.*?<\/span>)/) || []; return trozo ? [trozo.match(/tb-giro-(\w+)/)[1], texto(trozo), trozo.match(/title="([^"]*)"/)[1]] : null; };

test('más cortes de agua es ▲ y peor; menos, ▼ y mejor; igual, una raya', () => {
  const con = (antesDe) => marcaDe(tema('servicios', ind('agua-cortes', 'PE', 'agua', { valor: 24, ...antes(antesDe) })), 'agua');
  assert.deepEqual([con(20), con(30), con(24)], [['peor', '▲', 'Subió 4 frente a ayer: empeoró; cambio bajo (medio desde 25 %, alto desde 75 %); magnitud para el umbral: 20 %'], ['mejor', '▼', 'Bajó 6 frente a ayer: mejoró'], ['igual', '–', 'Sin cambio frente a ayer']]);
});

test('la flecha real de agua que mejora es verde; una peor pequeña y sin cambio son grises', () => {
  const pinta = (v) => String(tarjeta(tema('servicios', ind('agua-cortes', 'PE', 'agua', { valor: 24, ...antes(v) })), AHORA));
  assert.match(pinta(30), /tb-giro-mejor tb-giro-verde[^>]*>▼/);
  assert.match(pinta(20), /tb-giro-peor tb-giro-gris[^>]*>▲/);
  assert.match(pinta(24), /tb-giro-igual tb-giro-gris[^>]*>–/);
});

test('las camas se comparan con el mismo día de la semana anterior, y no con ayer; sin ese día, no se comparan', () => {
  const diaria = (valores, desde = '2026-12-28') => ({ serie: { desde, dias: 1, valores } }); // hoy es lunes 4 de enero
  const de = (familia, id, valor, mas) => marcaDe(tema('sanitario', ind(familia, 'PE', 'salud', { valor, ...antes(50), ...mas })), id);
  assert.deepEqual(de('camas-uviclin-libres', 'uviclin', 90, diaria([95, 1, 1, 1, 1, 1, 60, 90])), ['peor', '▼', 'Bajó 5 frente al mismo día de la semana anterior: empeoró; cambio medio (medio desde 5 %, alto desde 10 %); magnitud para el umbral: 5,26 %'], 'contra el domingo habría subido 30');
  assert.deepEqual(de('camas-dengue-ocupadas', 'camas-dengue', 12, diaria([10, 1, 1, 1, 1, 1, 60, 12])).slice(0, 2), ['peor', '▲']);
  assert.deepEqual(de('camas-uviclin-libres', 'uviclin', 90, diaria([95, 1, 1, 1, 1, 1, 60])).slice(0, 2), ['peor', '▼'], 'la historia llega solo hasta ayer, y las camas ya son de hoy');
  assert.equal(de('camas-uviclin-libres', 'uviclin', 90, diaria([7, 95, 1, 1, 1, 1, 1, 60], '2026-12-27'))[2], 'Bajó 5 frente al mismo día de la semana anterior: empeoró; cambio medio (medio desde 5 %, alto desde 10 %); magnitud para el umbral: 5,26 %', 'el día se busca por su fecha, no por su lugar');
  for (const [caso, mas] of Object.entries({ 'falta ese día': diaria([null, 1, 1, 1, 1, 1, 60, 90]), 'historia corta': diaria([95, 60, 90], '2027-01-02'), 'por semanas': { serie: { desde: '2026-11-16', dias: 7, valores: [95, 1, 1, 1, 1, 1, 60, 90] } }, 'sin historia': {} })) {
    assert.equal(de('camas-uviclin-libres', 'uviclin', 90, mas), null, caso);
  }
});

test('si uno de los dos días fue feriado, la comparación de camas lo dice', () => {
  const de = (dia, desde) => giro(mismoDia({ valor: 90, datosHasta: `${dia}T12:00:00Z`, serie: { desde, dias: 1, valores: [95, 1, 1, 1, 1, 1, 60, 90] } }, false), Date.parse(`${dia}T13:00:00Z`)).dice;
  assert.match(de('2027-01-01', '2026-12-25'), /al mismo día de la semana anterior \(hubo feriado\): empeoró$/);
  assert.match(de('2027-01-08', '2027-01-01'), /hubo feriado/, 'también si el feriado fue el de la semana anterior');
  assert.doesNotMatch(de('2027-01-04', '2026-12-28'), /feriado/);
});

test('los departamentos sin una cama de UCI libre se nombran, aunque el país vaya en verde', () => {
  const uci = (codigo, nombre, valor, denominador) => ({ ...ind('camas-uci-disponibles', codigo, 'salud', { valor, denominador }), ambito: { nivel: 'departamento', codigo, nombre } });
  const piura = { ...ind('camas-disponibles', '20', 'salud', { valor: 90, denominador: 100 }), ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' } };
  const x = (...l) => numeroDe('sanitario', 'camas', ind('camas-disponibles', 'PE', 'salud', { valor: 90, denominador: 100 }), piura, ...l).largo;
  assert.match(x(uci('20', 'Piura', 0, 54), uci('15', 'Lima', 45, 515), uci('09', 'Huancavelica', 0, 0)), /sin UCI libre en esos hospitales: Piura$/);
  assert.match(x(uci('24', 'Tumbes', 0, 11), uci('20', 'Piura', 0, 54), uci('23', 'Tacna', 0, 6)), /sin UCI libre en esos hospitales: Piura, Tacna y Tumbes$/);
  assert.doesNotMatch(x(uci('20', 'Piura', 1, 54)), /UCI/);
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
  assert.deepEqual([alAbrir(t, 'diarreas').cambio, marcaDe(t, 'dengue')?.[1]], [null, '▲']);
  assert.doesNotMatch(alAbrir(t, 'diarreas').extra, /14/);
});

test('los fallecidos por confirmar solo se restan si los dos totales son del mismo corte', () => {
  const con = (datosHasta) => tema('enfermedades', ind('dengue-se', 'PE', 'salud', { valor: 9 }), ind('dengue-muertes', 'PE', 'salud', { valor: 470 }), ind('dengue-muertes-confirmadas', 'PE', 'salud', { valor: 331, datosHasta })).numeros[1].fallecidos.resto;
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
/** Con las banderas del equipo dadas: {medida: {departamento: color}}. */
const conBanderas = (son, ...l) => leeCapas(filas(...l), undefined, (medida, c) => son[medida]?.[c] ?? null);
/** Todo Perú leído y tranquilo en lluvia y huaicos, menos lo que se pida. */
const tranquilo = (...l) => { const suyos = new Set(l.map((i) => i.id)); return [...Object.keys(POBLACION).flatMap((c) => [lluvia(c, 0), huaico(c, 0, 0)]).filter((i) => !suyos.has(i.id)), ...l]; };

test('cada capa es de un tema, y cada capa de un tema existe', () => {
  assert.deepEqual(TEMAS.flatMap((t) => t.capas).sort(), Object.keys(CAPAS).sort());
  for (const t of TEMAS) for (const c of t.capas) assert.equal(CAPAS[c].tema, t.id, c);
});

test('coinciden: suma la intensidad de cada tema, de 0 a 3; dos capas del mismo tema no suman dos veces', () => {
  const { coinciden } = conBanderas({ 'dengue-se': { 24: 'ambar' } }, ...tranquilo(lluvia('20', 3), huaico('20', 2), ind('rio-umbral', '20', 'rios', { rango: 3, valor: 2 }), lluvia('24', 1), dengue('24', 60)));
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

test('coinciden: lo que no tiene nivel oficial suma lo que dice su bandera: 3 en rojo, 2 en ámbar y 0 en verde', () => {
  const suma = (color) => { const v = conBanderas({ 'dengue-se': { 24: color } }, ...tranquilo(dengue('24', 60))).coinciden.deptos.get('24'); return [v.valor, v.faltan.includes('enfermedades')]; };
  assert.deepEqual(['rojo', 'ambar', 'verde'].map(suma), [[3, false], [2, false], [0, false]]);
  const v = conBanderas({ 'diarreas-se': { 24: 'rojo' }, 'dengue-se': { 24: 'verde' } }, ...tranquilo()).coinciden.deptos.get('24');
  assert.equal(v.valor, 0, 'las diarreas no cuentan, como en la tarjeta de su tema');
  assert.deepEqual([null, 'nada'].map(suma), [[0, true], [0, true]], 'sin color no es verde: se dice que falta');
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
  const { coinciden } = conBanderas({ 'dengue-se': { 20: 'rojo' } }, ...tranquilo(dengue('20', 200), ind('rio-umbral', '20', 'rios', { rango: 3, valor: 2 }), lluvia('2001', 3)));
  assert.deepEqual([coinciden.deptos.get('20').temas, coinciden.finos.get('2001').temas, coinciden.finos.get('2002').temas], [['enfermedades', 'inundacion'], ['inundacion'], []]);
});

test('la leyenda dice qué sumas lleva cada tono, sin huecos ni repetidos, con cinco temas o con dos', () => {
  const dice = (activos) => texto(leyendaMapa(leeCapas(filas(...tranquilo()), activos).coinciden));
  assert.match(dice(TEMAS_CON_LUGAR), /Intensidad, de 15: 13 a 15 10 a 12 7 a 9 4 a 6 1 a 3 0 Sin dato/);
  assert.match(dice(['inundacion', 'huaicos']), /Intensidad, de 6: 5 a 6 4 3 2 1 0 Sin dato/);
});

test('sanitario usa en el mapa el mismo corte de camas que la bandera de su número; sin informe, es sin dato', () => {
  const libres = (familia, c, valor, denominador) => ind(familia, c, 'salud', { valor, denominador });
  const suyas = filas(...tranquilo(libres('camas-disponibles', '23', 5, 100), libres('camas-disponibles', '15', 16, 100), libres('camas-uviclin-libres', '13', 24, 80), libres('camas-disponibles', '17', null, null)));
  const { capas: { coinciden, camas } } = mapaVivo({ raiz: () => null, limites: { trae() {}, datos: {} }, avisa() {} }).sigue(suyas);
  const de = (c) => [coinciden.deptos.get(c).valor, coinciden.deptos.get(c).faltan.includes('sanitario')];
  assert.deepEqual([de('23'), de('15'), de('13'), de('17')], [[3, false], [0, false], [2, false], [0, true]], '95 %, 84 %, 70 % de las de dengue y sin informe');
  for (const c of ['23', '15']) assert.equal(['verde', '', 'ambar', 'rojo'].indexOf(gravedadDe('camas-ocupacion', c, suyas).color), de(c)[0]);
  assert.match(camas.deptos.get('23').dice, /95 % ocupadas: quedan 5 de 100/);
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
  const t = cincoTemas(f).find((x) => x.id === 'enfermedades'), con = texto(tarjeta(t, AHORA, { filas: f }));
  assert.match(con, /Lima 5836 La Libertad 3469 Piura 3021 y 1 más/);
  assert.match(texto(tarjeta({ ...t, numeros: t.despues }, AHORA, { filas: f })), /Por departamento: sin dato/);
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
  const { m, caja } = mapa({ pais: PAIS, distritos: {}, falla: false }, con(150));
  m.acciones.capa('dengue');
  const antes = m.sigue(con(150));
  m.pinta();
  const dibujo = caja.innerHTML; caja.childElementCount = 1;
  const luego = m.sigue(con(160));
  assert.equal(luego.capa.deptos.get('24').tramo, antes.capa.deptos.get('24').tramo, 'el color es el mismo');
  assert.notEqual(luego.capa.deptos.get('24').valor, antes.capa.deptos.get('24').valor);
  m.pinta();
  assert.notEqual(caja.innerHTML, dibujo);
});

test('el mapa plegado nombra los temas que no llegaron, y un cero dice sobre cuántos departamentos', () => {
  const tira = tiraMapa({ capas: conBanderas({ 'dengue-se': { 24: 'verde' } }, ind('dengue-se', '24', 'salud', { valor: 1, nombre: 'Casos de dengue de la SE 48, del 29/11 al 05/12' })) });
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
  const de = (id, cambio, dias) => tema('enfermedades', ind(`${id}-se`, 'PE', 'salud', { valor: 21620, nombre: `Casos, ${dias}` }), ind(cambio, 'PE', 'salud', { valor: 0, unidad: '%' })); const suyo = (t, id) => [...t.numeros, ...t.despues].find((x) => x.id === id);
  for (const [id, cambio] of [['dengue', 'dengue-cambio'], ['leptospirosis', 'leptospirosis-se-cambio']]) {
    const abierta = suyo(de(id, cambio, 'del 20/12 al 26/12'), id), cerrada = suyo(de(id, cambio, 'del 13/12 al 19/12'), id);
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
  const capas = conBanderas({ 'dengue-se': { 24: 'rojo' }, 'camas-ocupacion': { 24: 'verde' }, 'camas-uci-ocupacion': { 24: 'rojo' } }, dengue('24', 150), camas('camas-disponibles', 50), camas('camas-uci-disponibles', 0));
  assert.deepEqual([capas.coinciden.deptos.get('24').rojos, capas.coinciden.deptos.get('24').valor], [1, 3]);
  assert.doesNotMatch(texto(tablaLugares(capas)), /Cuidados intensivos/);
});

test('huaicos: el número no se lee como que no pasa nada, y el aviso de lluvia dice que su hora es la de lectura', () => {
  assert.doesNotMatch(readFileSync(new URL('temas.js', JS), 'utf8'), /no hay lista oficial/);
  const t = tema('inundacion', lluvia('2001', 3), lluvia('20', 3));
  assert.match(texto(todoLoDicho(t.numeros[1], AHORA)), /leído/);
  assert.doesNotMatch(texto(tarjeta(t, AHORA)), /leído/, 'en la tarjeta va solo su línea corta');
});

const reporte = (familia, codigo, valor) => ind(familia, codigo, 'impacto', { valor, nombre: 'Al menos: fallecidos por huaicos, en reportes del COEN desde el 24/12' });
test('las víctimas salen con «al menos», desde cuándo y dónde; el distrito no se suma otra vez en su departamento', () => {
  const con = filas(reporte('fallecidos-huaicos', 'PE', 90), reporte('desaparecidos-huaicos', 'PE', 44), reporte('fallecidos-huaicos', '21', 64), reporte('fallecidos-huaicos', '210309', 64), reporte('desaparecidos-huaicos', '210309', 44), reporte('fallecidos-huaicos', '09', 26), reporte('fallecidos-lluvias', 'PE', 3));
  const de = (t) => cincoTemas(con).find((x) => x.id === t).numeros.filter((x) => x.id.startsWith('victimas')).map((x) => [x.grande, x.que, x.extra]);
  assert.deepEqual([de('huaicos'), de('inundacion'), de('servicios')], [[['90', 'fallecidos, al menos', '44 desaparecidos, al menos; COEN, desde el 24/12']], [['3', 'fallecidos, al menos', 'COEN, desde el 24/12']], []]);
  assert.deepEqual(dondeDe({ id: 'victimas-huaicos' }, con).lugares.map((x) => [x.codigo, x.valor, x.que]), [['210309', 64, '64 fallecidos; 44 desaparecidos'], ['09', 26, '26 fallecidos']]);
});

const casas = (peligro, codigo, valor, dia) => ind(`viviendas-destruidas-${peligro}`, codigo, 'impacto', { valor, nombre: `Al menos: viviendas destruidas por x, en reportes del COEN ${dia}` });
test('las viviendas destruidas van después de los desaparecidos, en su lugar y con el día de su reporte', () => {
  const con = filas(reporte('fallecidos-huaicos', 'PE', 90), reporte('desaparecidos-huaicos', 'PE', 44), reporte('damnificados-huaicos', 'PE', 494), casas('huaicos', 'PE', 110, 'desde el 24/12'),
    reporte('fallecidos-huaicos', '210309', 64), casas('huaicos', '21', 19, 'del 28/12'), casas('huaicos', '210309', 19, 'del 28/12'), reporte('fallecidos-lluvias', 'PE', 2), casas('lluvias', 'PE', 1, 'desde el 24/12'));
  const extra = (t) => cincoTemas(con).find((x) => x.id === t).numeros.find((x) => x.victimas).extra;
  assert.deepEqual([extra('huaicos'), extra('inundacion')], ['44 desaparecidos, 110 viviendas destruidas, 494 damnificados, al menos; COEN, desde el 24/12', '1 vivienda destruida, al menos; COEN, desde el 24/12']);
  assert.deepEqual(dondeDe({ id: 'victimas-huaicos' }, con).lugares.map((x) => [x.codigo, x.valor, x.que]), [['210309', 64, '64 fallecidos; 19 viviendas destruidas (28/12)']]);
  assert.doesNotMatch(dondeDe({ id: 'victimas-huaicos' }, con).nota, /También hay viviendas/);
});

const notaDe = (peligro, ...l) => /También hay.*?\.(?= Debajo|$)/.exec(dondeDe({ id: `victimas-${peligro}` }, filas(reporte(`fallecidos-${peligro}`, 'PE', 90), ...l)).nota)?.[0] || '';
test('las casas de un lugar que no está en la lista van en la nota, con su departamento y una sola vez, y el lugar no sale con fallecidos', () => {
  const son = [reporte('fallecidos-lluvias', '200110', 2), casas('lluvias', 'PE', 9, 'desde el 24/12'), casas('lluvias', '24', 3, 'del 26/12'), casas('lluvias', '240301', 2, 'del 26/12'),
    casas('lluvias', '240101', 1, 'del 26/12'), casas('lluvias', '14', 5, 'del 25/12, 27/12'), casas('huaicos', '090118', 50, 'del 24/12')];
  assert.deepEqual(dondeDe({ id: 'victimas-lluvias' }, filas(...son)).lugares.map((x) => x.codigo), ['200110']);
  assert.equal(notaDe('lluvias', ...son), 'También hay viviendas destruidas en: 14, sin precisar el distrito, 5 (25/12, 27/12); 240301 (Tumbes), 2 (26/12); 240101 (Tumbes), 1 (26/12).');
  assert.equal(notaDe('huaicos', ...son), 'También hay viviendas destruidas en: 090118 (Huancavelica), 50 (24/12).');
});

test('si los fallecidos y las casas llegan a distinto nivel, no se dice que ahí no murió nadie, y lo que ningún distrito cuenta no se pierde', () => {
  assert.equal(notaDe('huaicos', reporte('fallecidos-huaicos', '09', 26), casas('huaicos', '090118', 50, 'del 24/12')), 'También hay viviendas destruidas en: 090118 (Huancavelica), 50 (24/12).');
  const puno = notaDe('huaicos', reporte('fallecidos-huaicos', '210309', 64), casas('huaicos', '21', 22, 'del 28/12'), casas('huaicos', '210309', 19, 'del 28/12'));
  assert.equal(puno, 'También hay viviendas destruidas en: 21, sin precisar el distrito, 3 (28/12).');
});

test('sin fallecidos ni desaparecidos en ningún lugar, al abrir el número y su tema siguen las casas con su distrito y su día', () => {
  for (const [peligro, t] of [['lluvias', 'inundacion'], ['huaicos', 'huaicos']]) {
    const con = filas(reporte(`fallecidos-${peligro}`, 'PE', 0), casas(peligro, 'PE', 5, 'desde el 24/12'), casas(peligro, '240301', 5, 'del 26/12')), suTema = cincoTemas(con).find((x) => x.id === t);
    const abierto = texto(listaDe(suTema.numeros.find((x) => x.victimas), con, AHORA));
    for (const dice of [abierto, texto(detalleTema(suTema, leeCapas(con), AHORA, con))]) assert.match(dice, /No hay ninguno en lo que se leyó\. También hay viviendas destruidas en: 240301 \(Tumbes\), 5 \(26\/12\)\./);
  }
});

test('unas casas atrasadas no salen ni en la lista ni en la nota', () => {
  assert.equal(notaDe('huaicos', { ...casas('huaicos', '090118', 50, 'del 24/12'), estado: 'atrasado' }), '');
});

test('si el reporte se atrasa, siguen todas sus cifras; una de otro reporte no se mezcla', () => {
  const viejas = [reporte('fallecidos-huaicos', 'PE', 90), reporte('desaparecidos-huaicos', 'PE', 44), reporte('afectados-huaicos', 'PE', 900)].map((i) => ({ ...i, estado: 'atrasado' }));
  const extra = (...l) => tema('huaicos', ...l).numeros.find((x) => x.id === 'victimas-huaicos').extra;
  assert.equal(extra(...viejas), '44 desaparecidos, 900 afectados, al menos; COEN, desde el 24/12');
  assert.equal(extra(...viejas.slice(0, 2), { ...viejas[2], datosHasta: '2027-01-02T12:00:00Z' }), '44 desaparecidos, al menos; COEN, desde el 24/12');
});

test('si no llegó la lista de tramos, los dañados por huaico no son cero: s/d, o «al menos» si llegó una parte', () => {
  const pais = ind('vias', 'PE', 'transporte', { valor: 2, denominador: 9 }), tramo = (codigo) => ind('tramo', codigo, 'transporte', { rango: 3, valor: 1, nombre: 'PE-3N, km 1+000, cerrada por huaico' });
  const x = (...l) => tema('huaicos', ...l).numeros.find((y) => y.id === 'huaicos-vias');
  assert.deepEqual([x(pais).grande, x(pais).extra], ['s/d', 'No llegó la lista de tramos']);
  assert.deepEqual([x(pais, tramo('200101')).grande, x(pais, tramo('200101')).que], ['1', 'tramos dañados por huaico, al menos']);
  assert.deepEqual([x(pais, tramo('200101'), tramo('200102')).grande, x(pais, tramo('200101'), tramo('200102')).que], ['2', 'tramos dañados por huaico']);
  assert.equal(x(ind('vias', 'PE', 'transporte', { valor: 0, denominador: 0 })).grande, '0', 'sin ningún cierre ni restricción, cero sí es cero');
});

test('una sola persona fallecida va en singular', () => {
  const [x] = tema('huaicos', reporte('fallecidos-huaicos', 'PE', 1)).numeros.filter((y) => y.victimas);
  assert.deepEqual([x.grande, x.que, x.lejos], ['1', 'fallecido, al menos', 'fallecido, al menos']);
});

test('sin reporte de víctimas no hay renglón, ni un cero', () => {
  for (const t of cincoTemas(filas(lluvia('20', 3), huaico('PE', 2)))) assert.ok(!t.numeros.some((x) => x.id.startsWith('victimas')), t.id);
});

test('el reporte de vías se fecha por su turno, porque el MTC no da la hora', () => {
  assert.deepEqual([turnoDe('2026-12-28T17:00:00Z'), turnoDe('2026-12-28T05:00:00Z')], ['noche del 28 dic', 'mañana del 28 dic']);
  const t = tema('servicios', ind('vias', 'PE', 'transporte', { valor: 15, denominador: 139, datosHasta: '2027-01-03T17:00:00Z' })), dice = texto(todoLoDicho(t.numeros[1], AHORA));
  assert.match(dice, /noche del 3 ene/);
  assert.match(tema('servicios', ind('vias', 'PE', 'transporte', { valor: 15, denominador: 139 })).numeros[1].largo, /de la red nacional; 124 restringidos/, 'los restringidos siguen en su ventana');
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
  assert.match(dondeDe({ id: 'transporte' }, [{ lista: siete }]).nota, /^Son 7 registros del MTC en 3 lugares/);
  assert.match(dondeDe({ id: 'transporte' }, [{ lista: siete.slice(5) }]).nota, /^Son los tramos/, 'si ninguno se superpone no se dice nada');
});

test('una vía principal cerrada en tres lugares va antes que cuatro cierres en rutas locales de otro departamento', () => {
  const sur = km('04', 'Panamericana Sur', '1+000', '5+000', '9+000'), locales = ['PE-3N', 'PE-02C', 'PE-02A', 'PE-1NL'].flatMap((via) => km('20', via, '3+000'));
  assert.equal(abre(hecho('vias:20', 4), hecho('vias:04', 3), ...locales, ...sur).texto, 'Panamericana Sur cerrada en 3 lugares de Arequipa');
  assert.equal(abre(hecho('vias:04', 4), ...sur, ...km('04', 'PE-34A', '2+000')).texto, 'Panamericana Sur cerrada en 3 lugares de Arequipa', 'otra ruta cerrada en el mismo departamento no la tapa');
  assert.equal(abre(hecho('vias:20', 4), hecho('vias:04', 2), ...locales, ...sur.slice(0, 2)).texto, 'Vías nacionales cerradas en 4 lugares de Piura', 'dos no llegan al corte');
});

test('no nombra una sola vía si son varias o si es solo un código, y sin la lista entera dice registros', () => {
  const vias = hecho('vias:04', 3), dice = (...t) => abre(vias, ...t).texto, sur = km('04', 'Panamericana Sur', '1+000', '5+000'), otra = km('04', 'PE-34A', '1+000', '5+000', '9+000');
  assert.equal(dice(...sur, otra[0]), 'Vías nacionales cerradas en 3 lugares de Arequipa', 'el mismo kilómetro de otra vía es otro lugar');
  assert.equal(dice(...otra), 'Vías nacionales cerradas en 3 lugares de Arequipa');
  assert.equal(dice(...sur), '3 cierres de vía nacional registrados en Arequipa');
});

test('los cierres sin kilómetro no suman lugares al titular, y la cuenta pasa a ser «al menos»', () => {
  const sin = (k) => tramoEn('20', 'PE-1N', k), sinKm = [1, 2, 3].map((k) => ({ ...sin(k), nombre: 'PE-1N, sin kilómetro en el reporte, cerrada por derrumbe. Tramo: A - B' }));
  assert.equal(abre(hecho('vias:20', 3), ...sinKm), null, 'tres registros sin ubicar pueden ser un solo cierre');
  assert.equal(abre(hecho('vias:20', 4), ...km('20', 'PE-1N', '1+000', '5+000', '9+000'), sinKm[0]).texto, 'Vías nacionales cerradas en al menos 3 lugares de Piura');
  assert.match(dondeDe({ id: 'transporte' }, [{ lista: sinKm }]).nota, /^Son 3 registros del MTC en al menos 1 lugar: algunos no dicen el kilómetro/);
});

test('el titular dice desde cuándo se cuentan los fallecidos', () => {
  assert.deepEqual(abre(hecho('fallecidos-huaicos:PE', 90, { nombre: 'Al menos: fallecidos por huaicos, en reportes del COEN desde el 24/12' })).fuentes, ['COEN, desde el 24/12; 18:21']);
});

test('lo atrasado, lo que no trae cifra y lo que no llega al corte dejan abrir al aviso', () => {
  const viejo = { estado: 'atrasado' };
  assert.equal(abre(hecho('fallecidos-huaicos:PE', 90, viejo), hecho('vias:04', 7, viejo), hecho('fallecidos-lluvias:PE', null), hecho('fallecidos-lluvias:PE', 9), hecho('vias:20', 2), hecho('vias:PE', 40), hecho('fallecidos-huaicos:04', 50)), null);
  assert.equal(hechosGraves([], T_HECHO), null);
});

// --- El color de un tema -----------------------------------------------------------------------------------------------

/** Cortes de prueba que solo miran el valor: la prueba es de cómo se juntan, y no de cuánto es un rojo. */
const soloValor = (medida, ambar, rojo) => ({ medida, estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', desde: rojo }]], ambar: [[{ mira: 'valor', desde: ambar }]] });
const CORTES = [soloValor('vias', 3, 10), soloValor('agua-cortes', 57, 79), soloValor('rio-umbral', 5, 20)];
const temaCon = (id, ...l) => { const f = filas(...l); return conSemaforo(cincoTemas(f), f, CORTES).find((t) => t.id === id); };
const vias = (valor) => ind('vias', 'PE', 'transporte', { valor }), cortes = (valor) => ind('agua-cortes', 'PE', 'agua', { valor });
const dice = (t) => explicaTema(t, AHORA).lineas.map((l) => l.join(': ')).join('\n');
const boton = (t) => /<div class="tb-tema-cab">.*?<\/div>/s.exec(String(tarjeta(t, AHORA)))[0];
/** Un corte programado de 9 horas en Tacna: rojo por la regla del Tablero, aunque el país tenga pocos cortes. */
const largo = ind('corte-programado', '2301', 'agua', { rango: 3, valor: 1, nivel: { rango: 3, texto: '9 horas', escala: 'x', original: 'rojo' }, clase: 'reporte' });

test('el color del tema es el peor de sus indicadores, y el botón dice cuál manda', () => {
  const t = temaCon('servicios', vias(15), cortes(60));
  assert.deepEqual([t.color.palabra, t.color.equipo, t.color.mandan.map((x) => x.id), t.color.cuentan.map((x) => x.rango)], ['Rojo', true, ['transporte'], [3, 2]]);
  assert.match(texto(boton(t)), /^Servicios esenciales vías cerradas 1 de 2 Rojo , según el equipo/);
  assert.match(String(tarjeta(t, AHORA)), /data-nivel="3"/);
  assert.match(dice(t), /Manda: tramos de vía cerrados: Rojo\. 15\. Corte: desde 10\. Dato: .*Lo informa Una\./);
  assert.equal(dice(t).match(/no un aviso oficial/g).length, 1, 'de quién es el color se dice una vez, y no en cada indicador');
  assert.match(dice(t), /De quién es el color: Es propuesta del equipo, no un aviso oficial\./);
  assert.match(dice(t), /Cortes de agua: Ámbar\./);
  assert.equal(temaCon('servicios', vias(4), cortes(60)).color.palabra, 'Ámbar', 'con dos en ámbar no hay rojo');
});

test('lo que pone una institución manda si es igual o peor, va relleno; lo del equipo, en contorno, y cada nivel con su forma', () => {
  const oficial = temaCon('inundacion', lluvia('2001', 3), ind('rio-umbral', 'PE', 'rios', { valor: 25 }));
  assert.deepEqual([oficial.color.equipo, oficial.color.mandan[0].oficial], [false, true]);
  assert.match(boton(oficial), /class="tb-luz tb-luz-3"/);
  assert.match(boton(temaCon('servicios', vias(15))), /class="tb-luz tb-luz-3 tb-luz-equipo"/);
  const forma = (rango) => String(luz(rango, 'x')).match(/ d="([^"]+)"/)?.[1];
  assert.equal(new Set([0, 1, 2, 3].map(forma)).size, 4, 'quien no distingue el rojo del verde los separa por la forma');
  assert.equal(temaCon('inundacion', lluvia('2001', 2)).color.palabra, 'Naranja', 'el naranja oficial no se llama ámbar');
});

test('la bandera reemplaza la regla propia de su fila, y el lugar en rojo se dice; sin bandera, vuelve la regla', () => {
  const con = temaCon('servicios', cortes(60), largo), sin = temaCon('servicios', cortes(null), largo);
  assert.deepEqual([con.color.palabra, sin.color.palabra], ['Ámbar', 'Rojo']);
  assert.match(dice(con), /En rojo en algún lugar: Cortes programados de más de 8 horas/);
  assert.match(dice(sin), /criterio del Tablero[^:]*, no un aviso oficial/);
  const debajo = { id: 'agua', titulo: 'Agua', chip: 'r2', palabra: 'Naranja', texto: 'Piura', lista: [], de: { institucion: 'Una entidad' } };
  const t = colorDe({ nivel: { rango: 3 }, despues: [], filas: [{ ...debajo, chip: 'r3', propio: true, oficial: debajo }], numeros: [{ id: 'agua', de: 'agua', que: 'cortes', hay: true, semaforo: { color: 'verde', dice: '1', corte: 'x' } }] });
  assert.deepEqual([t.palabra, t.equipo], ['Naranja', false], 'el nivel de la institución sigue contando debajo');
});

test('quitar un número de la vista no baja el color, y el que se quitó se nombra', () => {
  const f = filas(vias(15), cortes(3)), antes = conSemaforo(cincoTemas(f), f), pref = { numeros: { servicios: ['agua'] }, formulas: [] };
  const [a, b] = [antes, conNumeros(antes, f, pref)].map((l) => l.find((t) => t.id === 'servicios'));
  assert.deepEqual([a.color.palabra, b.color.palabra, b.numeros.map((x) => x.id)], ['Rojo', 'Rojo', ['agua']]);
  assert.match(texto(tarjeta(b, AHORA)), /esenciales vías cerradas 1 de 1 Rojo/);
  assert.match(dice(b), /Manda: tramos de vía cerrados/, 'su nombre, al tocar el color');
  assert.doesNotMatch(texto(tarjeta(b, AHORA)), /En rojo:/);
});

test('la leptospirosis, la neumonía y la diarrea van solo en el detalle: ni en la tarjeta ni en la cuenta del color', () => {
  const casos = (id, valor, codigo = 'PE') => ind(`${id}-se`, codigo, ['dengue', 'leptospirosis'].includes(id) ? 'salud' : 'enfermedades', { valor }), cortesDe = ['dengue', 'leptospirosis', 'neumonias', 'diarreas', 'respiratorias'].map((id) => soloValor(`${id}-se`, 50, 100));
  const con = (numeros, ...l) => { const f = filas(...l), t = conSemaforo(cincoTemas(f), f, cortesDe); return (numeros ? conNumeros(t, f, { numeros: { enfermedades: numeros }, formulas: [] }) : t).find((x) => x.id === 'enfermedades'); };
  const altas = [casos('dengue', 10), casos('leptospirosis', 500), casos('neumonias', 500), casos('diarreas', 500)], t = con(null, ...altas), sale = texto(tarjeta(t, AHORA));
  assert.deepEqual([t.numeros.map((x) => x.id), t.color.palabra, t.color.cuentan.map((x) => x.id)], [['dengue-anio', 'dengue'], 'Incompleto', ['dengue']]);
  assert.doesNotMatch(sale, /leptosp|neumon|diarrea/i);
  assert.match(dice(t), /No cuentan en este color: van solo en el detalle: casos de leptospirosis \(rojo\); casos de neumonía \(rojo\); episodios de diarrea \(rojo\)\. En el mapa «Dónde coinciden» sí suman: casos de leptospirosis\./, 'quien pregunta por el color se entera');
  const abierto = texto(detalleTema(t, leeCapas(filas(...altas)), AHORA, filas(...altas)));
  assert.match(abierto, /500 casos de neumonía/); assert.match(abierto, /500 episodios de diarrea/);
  const otra = con(null, casos('dengue', 10), casos('respiratorias', 500));
  assert.deepEqual([otra.color.palabra, /Manda: infecciones respiratorias/.test(dice(otra))], ['Rojo', true], 'las demás siguen contando');
  const elegida = con(['dengue', 'neumonias-se'], ...altas);
  assert.deepEqual([elegida.numeros.map((x) => x.id), elegida.color.cuentan.some((x) => /neumon/.test(x.id))], [['dengue', 'neumonias-se'], false], 'se puede elegir, y elegirla no cambia el color');
  assert.deepEqual(con(['neumonias', 'diarreas'], ...altas).numeros.map((x) => x.id), ['dengue-anio', 'dengue'], 'quien las tenía guardadas vuelve a los de siempre');
});

test('un rojo que no es un número grande cuenta y siempre se ve en su tema', () => {
  const t = temaCon('servicios', vias(1), cortes(1), ind('emergencia-suministro', 'PE', 'combustible', { rango: 3, valor: 1 }));
  assert.equal(t.color.palabra, 'Rojo');
  assert.match(texto(tarjeta(t, AHORA)), /energía 1 de 3 Rojo[^]*Rojo: Energía/);
});

test('un color que lo que falta podría subir lo dice en la tarjeta y en su cálculo; el rojo no, porque ya no sube', () => {
  const base = { rango: null, chip: 'conteo', palabra: 'Sin color' }, c = (rango, mas) => ({ id: 'x', titulo: 'x', corto: 'x', rango, oficial: false, motivo: '', dice: '', corte: '', quien: '', ...mas }), f = filas(vias(15), cortes(60)), t = cincoTemas(f).find((x) => x.id === 'servicios');
  const ve = (...l) => { const con = { ...t, color: nivelTema(l, base) }; return [/falta otro dato/.test(String(tarjeta(con, AHORA))), /podría ser más alto/.test(explicaTema(con, AHORA).lineas[0][1])]; };
  const sinLlegar = c(null, { motivo: 'dato' });
  assert.deepEqual([ve(c(2), sinLlegar), ve(c(1), sinLlegar), ve(c(3), sinLlegar), ve(c(2), c(null, { motivo: 'corte' })), ve(c(2), c(0)), ve(c(2, { parcial: true }), c(0)), ve(c(3), c(2, { parcial: true }))], [[true, true], [true, true], [false, false], [false, false], [false, false], [true, true], [false, false]]);
  assert.doesNotMatch(explicaTema({ ...t, color: nivelTema([c(0), sinLlegar], base) }, AHORA).lineas[0][1], /más alto/, '«Incompleto» ya lo dice');
});

test('lo que falta no cuenta como verde: sin nada en alerta queda «Incompleto» y dice qué falta', () => {
  const t = temaCon('servicios', vias(1));
  assert.equal(t.color.palabra, 'Incompleto');
  assert.match(dice(t), /no se puede dar por verde[^]*Falta el dato, y no cuenta como verde: .*ortes de agua/);
  const c = (rango, mas) => ({ id: 'a', titulo: 'uno', corto: 'uno', rango, oficial: false, motivo: rango === null ? 'corte' : '', dice: '', ...mas }), base = { rango: null, palabra: 'Sin escala', chip: 'conteo' };
  assert.deepEqual([nivelTema([c(0), c(null)], base), nivelTema([c(null)], base), nivelTema([c(3), c(null, { motivo: 'dato' })], base)].map((x) => x.palabra), ['Verde', 'Sin color', 'Rojo']);
});

test('ningún botón dice «Sin escala», y todos explican su cálculo, también sin datos', () => {
  for (const f of [filas(), afuera({ externo: null, interno: null, prospectiva: null }, AHORA), afuera(DOCS, AHORA)]) {
    for (const t of conSemaforo(cincoTemas(f), f)) {
      assert.doesNotMatch(texto(tarjeta(t, AHORA)), /Sin escala/);
      assert.match(boton(t), new RegExp(`data-explica="tema:${t.id}"`));
      assert.match(dice(t), /Cómo se calcula: .*peor color/);
      assert.doesNotMatch(dice(t), /undefined|null|NaN|\.\.(?!\.)/);
    }
  }
});

test('un tema en rojo por el equipo tampoco se puede quitar de la vista', () => {
  const t = temaCon('servicios', vias(15), cortes(1)), calmo = temaCon('servicios', vias(1), cortes(1));
  assert.equal(porQueSigue({ ...t, chip: 'conteo', grupo: 'riesgo', lista: [] }, new Map()), 'en alerta');
  assert.equal(porQueSigue({ ...calmo, chip: 'conteo', grupo: 'riesgo', lista: [], falta: '' }, new Map()), '');
});

test('la explicación nunca tapa lo que explica mientras haya otro sitio: debajo, encima o al lado', () => {
  const ventana = { ancho: 1366, alto: 768 }, boton = { left: 770, right: 860, top: 630, bottom: 650 };
  const tapa = ({ x, y }, caja) => x < boton.right && x + caja.width > boton.left && y < boton.bottom && y + caja.height > boton.top;
  for (const height of [80, 300, 730]) assert.equal(tapa(ubica(boton, { width: 380, height }, ventana), { width: 380, height }), false, `${height} px de alto`);
  const { x, y } = ubica({ left: 1300, right: 1360, top: 300, bottom: 320 }, { width: 380, height: 700 }, ventana);
  assert.ok(x + 380 <= 1300 && y >= 0 && y + 700 <= 768, 'sin sitio a la derecha, va a la izquierda');
});

test('con varios temas en rojo se ve cuántos indicadores están así y si lo que manda empeora o mejora', () => {
  const c = (id, rango, rumbo, mas) => ({ id, titulo: id, corto: id, rango, oficial: false, motivo: '', dice: '', rumbo, cambio: null, ...mas }), base = { rango: null, palabra: 'Sin escala', chip: 'conteo' };
  const de = (...l) => rumboDelTema(nivelTema(l, base), AHORA), i = { datosHasta: HOY, anterior: { valor: 1, datosHasta: '2027-01-03T12:00:00Z' } };
  assert.deepEqual([de(c('a', 3, 'peor'), c('b', 3, 'mejor')), de(c('a', 3, 'mejor'), c('b', 2, 'peor')), de(c('a', 3, 'mejor'), c('b', 3, null)), de(c('a', 3, 'igual')), de(c('a', 0, 'peor'))], ['peor', 'mejor', null, null, null]);
  assert.equal(de(c('a', 3, null, { cambio: { delta: 2, i, subirEsPeor: true } })), 'peor', 'sin serie, cuenta la lectura anterior');
  const f = filas(vias(15), cortes(60)), t = cincoTemas(f).find((x) => x.id === 'servicios'), con = { ...t, color: nivelTema([c('dengue', 3, 'peor'), c('lepto', 3, 'igual'), c('diarrea', 2, 'mejor')], base) };
  assert.match(texto(boton(con)), /dengue ▲ empeora 2 de 3 Rojo/);
  assert.match(dice(con), /Manda: dengue: Rojo\. Empeora\.[^]*Manda: lepto: Rojo\. Casi igual que antes\./);
});

test('un tema leído a medias dice qué capa falta: un «0» de ríos no es calma si no llegó la lluvia', () => {
  const quieto = ind('rio-umbral', '20', 'rios', { rango: 0, valor: 0 });
  const solo = leeCapas(filas(quieto)), con = leeCapas(filas(quieto, lluvia('20', 0)));
  assert.match(solo.coinciden.nota, /Falta: aviso de lluvia\./);
  assert.doesNotMatch(con.coinciden.nota, /lluvia/);
});

test('el kilo de papa sale en soles, con lo que cambió en 4 semanas y su color; si se atrasa, con su fecha; si no llegó, lo dice', () => {
  const serie = (antes, ahora) => ({ desde: '2026-11-08', dias: 7, incompletos: 0, valores: [...Array(4).fill(antes), ...Array(4).fill(ahora)], haceUnAno: Array(8).fill(1) });
  const papa = (mas) => ind('precio-papa', '15', 'alimentos', { valor: 4.25, unidad: 'S/', serie: serie(2, 4.1), ...mas }), cambio = ind('precio-papa-cambio', '15', 'alimentos', { valor: 104.3, unidad: '%' });
  const de = (...l) => { const f = filas(...l), t = conSemaforo(cincoTemas(f), f).find((x) => x.id === 'servicios'); return { x: t.numeros.find((n) => n.id === 'papa'), html: texto(tarjeta(t, AHORA)) }; };
  const cara = de(papa(), cambio);
  assert.equal(cara.x.semaforo.color, 'rojo');
  assert.match(cara.html, /Papa\s*: S\/ 4,25 el kilo al por mayor en Lima, 104 % más que hace 4 semanas/);
  assert.equal(de(papa({ serie: serie(4, 4.1) }), cambio).x.semaforo.color, 'ambar', 'cara, pero ya no sube: sigue cuatro veces sobre el año pasado');
  assert.equal(de(papa({ serie: { ...serie(4, 4.1), haceUnAno: Array(8).fill(4) } })).x.semaforo.color, 'verde');
  const vieja = de(papa({ estado: 'atrasado', motivo: 'El último boletín es el del 28/12' }), cambio);
  assert.deepEqual([vieja.x.viejo, vieja.x.semaforo], [true, null]);
  assert.match(vieja.html, /S\/ 4,25[^]*El último boletín es el del 28\/12/);
  assert.match(de(cambio).html, /Papa\s*: s\/d No llegó su fuente/);
});

// --- Lo que halló la auditoría de los indicadores del 29 de diciembre ---------------------------------------------------------

const numeroDe = (id, x, ...l) => { const t = tema(id, ...l); return [...t.numeros, ...t.despues].find((y) => y.id === x); };

test('una semana que todavía recibe casos no dice que mejoró; completa, lo dice de la semana y no de la suma', () => {
  const de = (id, incompletos) => numeroDe('enfermedades', id, ind(`${id}-se`, 'PE', 'enfermedades', { valor: 31205, nombre: 'Episodios de la SE 49, del 06/12 al 12/12', serie: { desde: '2026-10-18', dias: 7, valores: [1, 1, 1, 1, 1, 1, 33525, 31205], incompletos } }), ind(`${id}-se-cambio`, 'PE', 'enfermedades', { valor: -7, unidad: '%' }));
  for (const id of ['diarreas', 'neumonias']) {
    assert.deepEqual([de(id, 1).cambio, /bajó/.test(de(id, 1).extra), /puede subir/.test(de(id, 1).largo)], [null, false, true], id);
    assert.deepEqual([de(id, 0).cambio, /bajó/.test(de(id, 0).extra), /31\.205 del 6 al 12 dic; 7 % menos que la semana anterior/.test(de(id, 0).largo)], [null, false, true], id);
  }
});

test('un tramo cerrado por un huaico está en los dos números, y se dice cuántos', () => {
  const via = (familia, codigo) => ind(familia, codigo, 'transporte', { rango: familia === 'tramo' ? 3 : 2, valor: 1, nombre: 'PE-3N, km 1+000, huaico' });
  const x = (...l) => numeroDe('huaicos', 'huaicos-vias', ind('vias', 'PE', 'transporte', { valor: l.filter((i) => i.familia === 'tramo').length, denominador: 9 }), ...l);
  const dos = x(via('tramo', '200101'), via('via-limitada', '200102'));
  assert.deepEqual([dos.grande, dos.extra], ['2', '1 cerrado']);
  assert.match(dos.largo, /1 también cuenta en «tramos de vía cerrados»/);
  assert.equal(x(via('via-limitada', '200102')).extra, '');
});

test('el agua nombra a quien dejó de anotar, y no a una fuente que falló por otra cosa', () => {
  const mudo = (codigo, nombre, motivo = 'EPS UNA no anota cortes desde el 11/12: no se sabe si hay') => ({ ...ind('agua-cortes', codigo, 'agua', { estado: 'sin_dato', motivo }), ambito: { nivel: 'departamento', codigo, nombre } });
  const x = (...l) => numeroDe('servicios', 'agua', ind('agua-cortes', 'PE', 'agua', { valor: 12 }), ...l);
  assert.match(x(mudo('20', 'Piura')).aparte?.corto ?? '', /sin dato de Piura$/);
  assert.match(x(mudo('20', 'Piura')).largo, /Piura: EPS UNA no anota cortes desde el 11\/12$/);
  assert.match(x(mudo('20', 'Piura'), mudo('11', 'Ica')).aparte?.corto ?? '', /sin dato de Piura e Ica$/);
  assert.match(x(mudo('20', 'Piura'), mudo('11', 'Ica'), mudo('24', 'Tumbes')).aparte?.corto ?? '', /sin dato de 3 dep\.$/);
  assert.doesNotMatch(x(mudo('20', 'Piura', 'No respondió')).aparte?.corto ?? '', /sin dato/);
});

test('si una nota oficial habla de una falta de agua donde la empresa calla, la tarjeta lo dice sin sumarla a los cortes', () => {
  const ambito = { nivel: 'departamento', codigo: '20', nombre: 'Piura' };
  const mudo = { ...ind('agua-cortes', '20', 'agua', { estado: 'sin_dato', motivo: 'EPS UNA no anota cortes desde el 11/12: no se sabe si hay' }), ambito };
  const nota = (n, mas = {}) => ({ ...ind('agua-nota', `20-${n}`, 'agua', { valor: null, unidad: 'nota', nombre: '«Falta agua»', ...mas }), ambito });
  const x = (...l) => numeroDe('servicios', 'agua', ind('agua-cortes', 'PE', 'agua', { valor: 12 }), mudo, ...l);
  const con = x(nota(1), nota(2));
  assert.deepEqual([con.grande, con.aparte.corto], ['12', 'sin dato de Piura (hay notas oficiales)']);
  assert.match(con.largo, /Piura: EPS UNA no anota cortes desde el 11\/12; notas oficiales sobre el agua en Piura$/);
  assert.equal(x().aparte.corto, 'sin dato de Piura');
  const enIca = (i) => ({ ...i, ambito: { nivel: 'departamento', codigo: '11', nombre: 'Ica' } });
  const dos = x(enIca({ ...mudo, id: 'agua-cortes:11' }), nota(1), enIca(nota(3)));
  assert.match(dos.aparte.corto, /^sin dato de (?:Piura e Ica|Ica y Piura) \(hay notas oficiales\)$/, 'con notas de dos departamentos la tarjeta no se alarga');
  const soloIca = numeroDe('servicios', 'agua', ind('agua-cortes', 'PE', 'agua', { valor: 12 }), enIca({ ...mudo, id: 'agua-cortes:11' }), nota(1));
  assert.equal(soloIca.aparte.corto, 'sin dato de Ica', 'la nota es de Piura');
  assert.match(dos.largo, /notas oficiales sobre el agua en (?:Piura e Ica|Ica y Piura)$/);
  assert.equal(x(nota(1, { estado: 'sin_dato' })).aparte.corto, 'sin dato de Piura');
});

test('una nota de agua atrasada no oculta que lo último que se supo de los cortes era un rojo', () => {
  const viejo = { valor: 3, estado: 'atrasado', motivo: 'viejo' }, cuenta = ind('agua-imprevistos', 'PE', 'agua', viejo), nota = ind('agua-nota', '20', 'agua', { ...viejo, valor: null });
  const rotulo = (...l) => sinRojos(filas(...l), docs(...l).externo, AHORA).rotulo;
  assert.deepEqual([rotulo(cuenta), rotulo(cuenta, nota)], Array(2).fill('Sin dato nuevo de lo que estaba en rojo'));
});

test('la hora de una nota de agua se lee «Publicada»; la de un corte, «Desde»', async () => {
  const { detalleDimension } = await import(new URL('pantalla1.js', JS));
  const antes = (familia) => String(detalleDimension(filas(ind(familia, '20', 'agua', { nombre: 'x' })).find((f) => f.id === 'agua'), AHORA)).match(/visually-hidden">(Desde|Publicada) </)?.[1];
  assert.deepEqual([antes('agua-nota'), antes('corte-programado')], ['Publicada', 'Desde']);
});

test('camas con dengue: cuántas están fuera de sus unidades, solo si las dos cifras son del mismo corte', () => {
  const x = (mas) => numeroDe('sanitario', 'camas-dengue', ind('camas-dengue-ocupadas', 'PE', 'salud', { valor: 1919 }), ind('camas-uviclin-libres', 'PE', 'salud', { valor: 198, denominador: 820, ...mas })).largo;
  assert.equal(x({}), '622 en las unidades solo para dengue y 1297 en otros servicios');
  assert.doesNotMatch(x({ datosHasta: '2027-01-01T12:00:00Z' }), /otros servicios/);
  assert.doesNotMatch(x({ valor: null, estado: 'sin_dato', motivo: 'x' }), /otros servicios/);
});

test('con reportes del COEN sin leer, el número y el titular lo dicen: 64 después de 90 no puede leerse como que bajó', () => {
  const con = (cuales) => filas(ind('fallecidos-huaicos', 'PE', 'impacto', { valor: 64, nombre: `Al menos${cuales}: fallecidos por huaicos, en reportes del COEN desde el 24/12` }));
  const extra = (cuales) => cincoTemas(con(cuales)).find((t) => t.id === 'huaicos').numeros.find((x) => x.victimas).extra, titular = (cuales) => JSON.stringify(hechosGraves(con(cuales), AHORA));
  for (const [cuales, dice] of [[' (faltan 31 reportes por leer)', 'faltan 31 reportes'], [' (falta 1 reporte que no llegó)', 'falta 1 reporte']]) {
    assert.equal(extra(cuales), `${dice}; COEN, desde el 24/12`);
    assert.ok(titular(cuales).includes(`COEN, ${dice}; desde el 24/12`), titular(cuales));
  }
  assert.equal(extra(''), 'COEN, desde el 24/12');
  assert.doesNotMatch(titular(''), /falta/);
});

test('la frase que busca la pantalla es la que escribe el robot', () => {
  const robot = readFileSync(new URL('../../enso/tablero/ext_coen.py', import.meta.url), 'utf8');
  assert.match(robot, /f"faltan \{n\} reportes"/);
  assert.match(robot, /"falta 1 reporte"/);
});
