// Los indicadores que cada persona elige o arma con una fórmula, y los diseños: qué dicen cuando falta algo y qué no pueden hacer.
// Que las cuentas estén bien lo comprueba test_tablero_formulas.py con otra cuenta. Sin navegador: node --test python/tests/js/tablero-formulas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const trae = (m) => import(new URL(m, JS));
const { afuera } = await trae('modelo1.js');
const { cincoTemas, TEMAS } = await trae('temas.js');
const { calcula, CUANTAS, FORMULAS, formulasDe, listo, revisaFormula, tituloDe } = await trae('formulas.js');
const { medidaDe, MEDIDAS } = await trae('medidas.js');
const { conNumeros, enSuLugar, idsDe, opciones } = await trae('elegidos.js');
const { conCampo, deBorrador, explicaElegido, grupoNumeros, nuevoBorrador } = await trae('elegir.js');
const { conDiseno, conFormula, conNumerosDe, DE_SIEMPRE, EN_PARTE, esDeSiempre, lee, original, revisa, seVeDeSiempre, sinFormula } = await trae('preferencias.js');
const { DISENOS, disenoDe, renglonesDe, vecino } = await trae('disenos.js');
const { claveSemaforo, detalleSemaforo, explicaTema, tarjeta } = await trae('temas-vista.js');
const { nivelTema } = await trae('nivel-tema.js');
const { desglosa, dondeDe, loDelMapa, noSuma } = await trae('donde.js');
const { esCorte, gravedadDe } = await trae('gravedad.js');
const { CORTES } = await trae('cortes-gravedad.js');
const { conSemaforo, lineasDe, peorAdentro, ritmoDe, semaforoDe } = await trae('semaforo.js');
const { POBLACION } = await trae('lugares-peru.js');

const DOC = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
const AHORA = Date.parse('2027-01-04T12:10:00Z'), HOY = '2027-01-04T12:00:00Z';
const NIVEL = { 2: 'departamento', 4: 'provincia', 6: 'distrito' };
/** Un indicador con historia se publicó el día en que ella cierra; si no se entiende, hoy. */
const alCierre = ({ desde, dias, valores }) => { const t = Date.parse(desde) + dias * valores?.length * 864e5; return Number.isFinite(t) ? new Date(t).toISOString() : HOY; };
const ind = (familia, codigo, dimension, { rango = null, nivel, ...mas } = {}) => ({
  id: `${familia}:${codigo}`, dimension, nombre: familia, unidad: 'casos', fuente: 'f', ambito: { codigo, nombre: `L${codigo}`, nivel: nivel || (codigo === 'PE' ? 'nacional' : NIVEL[codigo.length]) },
  valor: null, denominador: null, anterior: null, enlace: null, motivo: null, nivel: rango === null ? null : { rango, texto: 'x', escala: 'x', original: rango }, datosHasta: mas.serie ? alCierre(mas.serie) : HOY, estado: 'vigente', ...mas });
/** La hora a la que se mira: la de la historia más nueva que trae la prueba, para que lo suyo sea de hoy. */
const cuando = (l) => { const con = l.filter((i) => i.serie); return con.length ? Math.max(...con.map((i) => Date.parse(i.datosHasta))) : AHORA; };
const filas = (...indicadores) => afuera({ externo: { ...DOC, fuentes: [{ ...DOC.fuentes[0], id: 'f', institucion: 'Una', clase: 'aviso', estado: 'ok' }], indicadores }, interno: null, prospectiva: null }, cuando(indicadores));
const F = (formula, medida, mas = {}) => { const f = revisaFormula({ id: 'f1', formula, medida, donde: [], op: 'min', limite: 1, semanas: 2, ...mas }); assert.ok(f, `${formula} de ${medida} no se admite`); return f; };
const dice = (f, ...l) => { const x = calcula(f, filas(...l)); return [x.grande, x.extra]; };
const DEPTOS = Object.keys(POBLACION).sort(), PE = (familia, dimension, mas) => ind(familia, 'PE', dimension, mas);

// --- Cada indicador en su tema --------------------------------------------------------------------------------------------

test('cada medida es de un solo tema de los cinco y toda fórmula suya usa solo esa medida', () => {
  assert.equal(new Set(MEDIDAS.map((m) => m.id)).size, MEDIDAS.length);
  const fuera = MEDIDAS.filter((m) => !TEMAS.find((t) => t.id === m.tema).filas.includes(m.fila)).map((m) => [m.id, m.tema]);
  // Dos filas del detalle juntan dos temas: Salud lleva las camas, e Impacto, los fallecidos por lluvias y por huaicos.
  assert.deepEqual(fuera.filter(([id]) => !id.startsWith('camas-')), ['fallecidos', 'desaparecidos', 'viviendas-destruidas', 'heridos', 'damnificados', 'afectados'].map((x) => [`${x}-huaicos`, 'huaicos']));
  assert.deepEqual([...new Set(fuera.filter(([id]) => id.startsWith('camas-')).map(([, tema]) => tema))], ['sanitario']);
});

test('los fallecidos de los reportes del COEN son un mínimo: se suman y se cuentan, pero no se dividen ni se comparan con ayer', () => {
  const dep = (codigo, valor) => ind('fallecidos-huaicos', codigo, 'impacto', { valor }), con = filas(PE('fallecidos-huaicos', 'impacto', { valor: 90, anterior: { valor: 60, datosHasta: '2027-01-03T12:00:00Z' } }), dep('21', 64), dep('09', 25), dep('20', 1));
  const de = medidaDe('fallecidos-huaicos'), f = (formula, mas) => revisaFormula({ id: 'f1', formula, medida: de.id, donde: [], op: 'min', limite: 5, ...mas });
  assert.deepEqual(formulasDe(de), ['contar', 'total', 'maximo']);
  assert.equal(f('contar', { op: 'max' }), null, '«5 o menos» no se sabe: puede haber más sin reportar');
  assert.deepEqual([calcula(f('contar'), con).grande, calcula(f('total', { donde: ['09', '21'] }), con).grande], ['2', '89']);
  const x = listo(de, con);
  assert.deepEqual([x.grande, x.cambio], ['90', null], 'sube también porque se leen más reportes');
  assert.match(x.que, /como mínimo/);
  assert.match(calcula(f('total', { donde: ['21'] }), con).que, /como mínimo/);
});

test('lo que se mide en un solo lugar se lee de ese lugar', () => {
  const con = filas(ind('mercado-total', '15', 'alimentos', { valor: 4494 }), ind('mercado-total', '20', 'alimentos', { valor: 7 }));
  assert.equal(listo(medidaDe('mercado-total'), con).grande, '4494');
});

test('un indicador guardado en otro tema se salta: el de ríos no sale en enfermedades', () => {
  const con = filas(PE('rio-umbral', 'rios', { valor: 4 }), PE('dengue-casos', 'salud', { valor: 9 })), temas = cincoTemas(con);
  const puesto = conNumeros(temas, con, { numeros: { enfermedades: ['rio-umbral', 'dengue-casos', 'f1'] }, formulas: [F('proporcion', 'rio-umbral')] });
  assert.deepEqual(puesto.find((t) => t.id === 'enfermedades').numeros.map((x) => x.id), ['dengue-casos']);
  assert.deepEqual(TEMAS.flatMap((t) => opciones(temas.find((x) => x.id === t.id), con, []).filter((x) => x.clase === 'listo' && medidaDe(x.id).tema !== t.id)), []);
});

test('si nada de lo guardado existe ya, se ven los de siempre y se dice cuántos se perdieron', () => {
  const [tema] = cincoTemas(filas()), son = opciones(tema, filas(), []);
  assert.deepEqual(idsDe(tema, son, ['viejo', 'f9']), { ids: tema.numeros.map((x) => x.id), perdidos: ['viejo', 'f9'] });
});

test('elegir otros números no esconde un rojo: el tema lo sigue diciendo y lo nombra debajo', () => {
  const con = filas(ind('aviso-lluvia', '2001', 'lluvia', { rango: 3 }), PE('umbral-lluvia', 'lluvia', { valor: 2, denominador: 9 }), ind('rio-estacion', '1', 'rios', { rango: 0, nivel: 'estacion' }));
  const antes = cincoTemas(con).find((t) => t.id === 'inundacion');
  assert.deepEqual([antes.nivel.palabra, antes.mas.length], ['Rojo', 0], 'con el número de siempre no hace falta nombrarlo');
  const [suyo] = conNumeros([antes], con, { numeros: { inundacion: ['umbral-lluvia'] }, formulas: [] });
  assert.deepEqual([suyo.nivel.palabra, suyo.mas.map((x) => [x.titulo, x.rango]), suyo.numeros[0].rango], ['Rojo', [['Lluvia', 3]], null]);
});

// --- Qué fórmulas tienen sentido --------------------------------------------------------------------------------------------

test('no se ofrece sumar ni promediar porcentajes, ni promediar colores, ni el porcentaje de una lista de solo los avisados', () => {
  for (const m of MEDIDAS.filter((x) => x.tipo !== 'conteo')) assert.deepEqual(formulasDe(m).filter((f) => ['total', 'promedio', 'tasa', 'cambio'].includes(f)), [], m.id);
  assert.deepEqual(formulasDe(medidaDe('quebradas-aviso')), ['contar']);
  assert.ok(!formulasDe(medidaDe('dengue-casos')).includes('cambio'), 'una cifra semanal no cambia de un día a otro');
});

test('lo guardado que no se entiende o que no pregunta nada no pasa', () => {
  const bien = { id: 'f1', formula: 'contar', medida: 'dengue-se', donde: [], op: 'min', limite: 50 };
  assert.ok(revisaFormula(bien));
  const mal = [{ id: ['f1'] }, { limite: 0.04 }, { limite: 5.25 }, { limite: 0 }, { limite: -3 }, { limite: '50' }, { limite: NaN }, { limite: 1e12 }, { op: 'igual' }, { medida: 'x' }, { formula: 'constructor' }, { formula: 'mediana' }, { donde: ['99'] }, { donde: ['20', '20'] }, { donde: '20' }, { donde: ['toString'] }, { id: 'f' }, { id: '<b>' }];
  for (const x of mal) assert.equal(revisaFormula({ ...bien, ...x }), null, JSON.stringify(x));
  assert.equal(revisaFormula(null), null);
  assert.equal(revisaFormula({ ...bien, medida: 'lluvia-provincias', limite: 4 }), null, 'no hay un nivel 4 en tres colores');
  assert.equal(revisaFormula({ ...bien, formula: 'total' }), null, 'sin departamentos sería el total del país, que ya está entre los listos');
  assert.ok(revisaFormula({ ...bien, formula: 'crecen', semanas: 1, limite: -10, op: 'max' }), 'un cambio sí puede ser negativo');
});

// --- Lo que falta se dice -----------------------------------------------------------------------------------------------------

test('con departamentos sin dato, una cuenta es «al menos» y un porcentaje dice de cuántos sale', () => {
  const hay = DEPTOS.slice(0, 23).map((c, k) => ind('conflictos', c, 'social', { valor: k }));
  assert.deepEqual(dice(F('contar', 'conflictos', { limite: 20 }), ...hay), ['3', 'al menos: faltan 2 departamentos']);
  assert.deepEqual(dice(F('parte', 'conflictos', { limite: 12 }), ...hay), ['47,8 %', '11 de 23; con dato en 23 de 25']);
  assert.deepEqual(dice(F('total', 'conflictos', { donde: ['01', '25'] }), ...hay.slice(1)), ['s/d', 'No llegó su fuente']);
});

test('sin fuente no hay cero: «s/d», su motivo y ninguna fecha', () => {
  const x = calcula(F('contar', 'agua-cortes'), filas(PE('agua-cortes', 'agua', { estado: 'sin_dato', motivo: 'no respondió (HTTP 503)' })));
  assert.deepEqual([x.grande, x.hay, x.extra, x.hora, x.valor], ['s/d', false, 'no respondió', null, undefined]);
  const largo = 'La fuente explica en un párrafo entero por qué no hay una tabla y dónde se anota.';
  const y = listo(medidaDe('impacto-heridos'), filas(PE('impacto-heridos', 'impacto', { estado: 'sin_dato', motivo: largo })));
  assert.deepEqual([y.extra, y.motivo], ['su fuente no tiene el dato', largo], 'en la tarjeta, corto; al tocarlo, entero');
});

test('el motivo se lee sin el código del robot, y lo demás que va entre paréntesis se queda', () => {
  const de = (motivo) => calcula(F('contar', 'agua-cortes'), filas(PE('agua-cortes', 'agua', { estado: 'sin_dato', motivo }))).motivo;
  assert.deepEqual(['no respondió (HTTP 503)', 'no respondió (omitido: se agotó el tiempo)', 'no se pudo leer la lista en esta corrida', 'se atrasó (último: 3 ene)'].map(de), ['no respondió', 'no respondió', 'no se pudo leer la lista', 'se atrasó (último: 3 ene)']);
});

test('un aviso viejo no cuenta; un boletín atrasado sí, y lo dice', () => {
  const viejo = { estado: 'atrasado', datosHasta: '2027-01-01T05:00:00Z' };
  assert.equal(calcula(F('contar', 'lluvia-provincias', { limite: 2 }), filas(ind('aviso-lluvia', '2001', 'lluvia', { rango: 3, ...viejo }))).hay, false);
  const x = calcula(F('maximo', 'diarreas-casos'), filas(ind('diarreas-casos', '16', 'salud', { valor: 70, ...viejo })));
  assert.deepEqual([x.grande, x.viejo, /dato atrasado$/.test(x.extra)], ['70', true, true]);
});

test('sin ningún aviso de lluvia, cero provincias; con la lista de distritos cortada, no se cuenta', () => {
  assert.deepEqual(dice(F('contar', 'lluvia-provincias', { limite: 2 }), ...DEPTOS.map((c) => ind('aviso-lluvia', c, 'lluvia', { rango: 0 }))), ['0', '']);
  const total = (valor) => PE('quebradas-distritos', 'quebradas', { valor, rango: 0 }), uno = ind('aviso-quebradas', '200101', 'quebradas', { rango: 3 });
  assert.deepEqual(dice(F('contar', 'quebradas-aviso', { limite: 2 }), total(0)), ['0', ''], 'el total dice que no hay ninguno');
  assert.deepEqual(dice(F('contar', 'quebradas-aviso', { limite: 2 }), total(40), uno), ['s/d', 'No llegó la lista entera: 1 de 40']);
  assert.equal(calcula(F('contar', 'quebradas-aviso', { limite: 2 }), filas(uno)).hay, false, 'sin el total no se sabe si la lista está entera');
});

test('la fecha es la del dato más viejo que entró, y un empate no nombra a uno solo', () => {
  const l = [ind('vias', '20', 'transporte', { valor: 3, datosHasta: '2027-01-04T05:00:00Z' }), ind('vias', '24', 'transporte', { valor: 3 })], x = calcula(F('maximo', 'vias', { donde: ['20', '24'] }), filas(...l));
  assert.deepEqual([x.hora, x.que], ['2027-01-04T05:00:00Z', 'tramos de vía nacional cerrados: empatan 2 departamentos, lo más alto']);
});

test('por habitante, sin la población que usa la fuente no se inventa otra', () => {
  assert.deepEqual(dice(F('tasa', 'dengue-se'), PE('dengue-se', 'salud', { valor: 50 })), ['s/d', 'La fuente no dio la población']);
  assert.equal(dice(F('tasa', 'dengue-se'), PE('dengue-se', 'salud', { valor: 50 }), PE('dengue-casos', 'salud', { valor: 900, denominador: 1e6 }))[0], '5');
});

test('el cambio desde ayer necesita la lectura de ayer, y que la fuente haya publicado algo nuevo', () => {
  const x = (anterior) => dice(F('cambio', 'agua-cortes'), PE('agua-cortes', 'agua', { valor: 28, anterior }));
  assert.deepEqual(x({ valor: 31, datosHasta: '2027-01-03T12:00:00Z' }), ['−3', 'ayer, 31']);
  assert.deepEqual(x({ valor: 28, datosHasta: '2027-01-03T12:00:00Z' }), ['0', 'ayer, 28']);
  assert.deepEqual(x({ valor: 28, datosHasta: HOY }), ['s/d', 'La fuente no publicó nada nuevo desde ayer']);
  assert.deepEqual(x(null), ['s/d', 'No hay lectura de ayer para comparar']);
});

// --- Lo que la persona ve y guarda --------------------------------------------------------------------------------------------

test('un número propio no lleva color, y al tocarlo dice su fórmula, su fuente, su fecha y que no es un aviso oficial', () => {
  const f = F('contar', 'lluvia-provincias', { limite: 2 }), x = calcula(f, filas(ind('aviso-lluvia', '2001', 'lluvia', { rango: 3 }))), { lineas } = explicaElegido(x, AHORA), de = Object.fromEntries(lineas);
  assert.equal(x.rango, null);
  assert.deepEqual([de['Fórmula'], de['Salió de'], de.Fuente, de['¿Ya pasa?']], ['cuántos de las provincias están con aviso de lluvia naranja o rojo', 'al menos: faltan 195 provincias', 'Una, datos hasta 07:00', 'No: es la proyección de un aviso']);
  assert.match(de.Ojo, /No es un aviso oficial/);
  assert.equal(tituloDe(f), 'provincias con aviso de lluvia naranja o rojo');
});

test('toda fórmula que se ofrece se puede armar, tiene nombre y explica su cuenta', () => {
  const vacias = filas(), hechas = new Set();
  for (const m of MEDIDAS) for (const formula of formulasDe(m)) {
    const f = F(formula, m.id, { limite: m.tipo === 'nivel' ? 2 : 10, donde: FORMULAS[formula].elige ? ['20'] : [] }), { lineas } = explicaElegido(calcula(f, vacias), AHORA);
    hechas.add(formula);
    assert.ok(tituloDe(f) && !/undefined|null|NaN/.test(tituloDe(f) + JSON.stringify(lineas)), `${formula} de ${m.id}: ${tituloDe(f)} ${JSON.stringify(lineas)}`);
  }
  assert.deepEqual([...hechas].sort(), Object.keys(FORMULAS).sort(), 'una fórmula que ninguna medida usa sobra');
});

test('al cambiar de dato en el armador, la fórmula y el límite quedan con sentido', () => {
  for (const t of TEMAS.filter((x) => MEDIDAS.some((m) => m.tema === x.id && formulasDe(m).length))) {
    let b = nuevoBorrador(t.id);
    for (const m of MEDIDAS.filter((x) => x.tema === t.id && formulasDe(x).length)) {
      b = conCampo(b, 'medida', m.id);
      assert.ok(formulasDe(m).includes(b.formula), m.id);
      if (!FORMULAS[b.formula].elige) assert.ok(deBorrador(b), `${m.id} empieza sin resultado`);
    }
    assert.equal(deBorrador({ ...b, formula: 'contar', limite: null }), null);
  }
});

test('se guarda solo lo que no es de siempre, y lo de una visita vieja se sigue leyendo', () => {
  const de = ['dengue', 'respiratorias', 'diarreas'], { pref, id } = conFormula(DE_SIEMPRE, { formula: 'contar', medida: 'dengue-se', donde: ['24', '20'], op: 'min', limite: 50 });
  assert.deepEqual([id, pref.formulas[0].donde], [pref.formulas[0].id, ['20', '24']]);
  assert.deepEqual(revisa(JSON.parse(JSON.stringify(conDiseno(conNumerosDe(pref, 'enfermedades', ['dengue', id], de), 'tira')))), { ...DE_SIEMPRE, diseno: 'tira', numeros: { enfermedades: ['dengue', id] }, formulas: pref.formulas });
  assert.deepEqual(conNumerosDe(conNumerosDe(pref, 'enfermedades', [id], de), 'enfermedades', de, de).numeros, {}, 'volver a mano a los de siempre es tenerlos');
  assert.deepEqual(revisa({ v: 1, orden: {}, plegadas: ['mapa'], ocultos: {} }), { ...DE_SIEMPRE, plegadas: ['mapa'] });
});

test('una fórmula rota o un diseño que ya no existe no se llevan la vista entera', () => {
  const buena = { id: 'f2', formula: 'maximo', medida: 'vias', donde: [] };
  const leida = lee(() => ({ getItem: () => JSON.stringify({ v: 1, orden: {}, plegadas: ['mapa'], ocultos: {}, diseno: 'foco', numeros: { servicios: ['f1', 'f2'] }, formulas: [{ id: 'f1', formula: 'borrada' }, buena, buena] }) }));
  assert.deepEqual([leida.aviso, leida.valor.diseno, leida.valor.plegadas, leida.valor.formulas, leida.valor.numeros], [EN_PARTE, 'temas', ['mapa'], [buena], { servicios: ['f2'] }]);
  assert.equal(conFormula(leida.valor, { formula: 'maximo', medida: 'vias', donde: [] }).pref.numeros.servicios.includes('f1'), false, 'la próxima «f1» no aparece donde estaba la rota');
  assert.equal(revisa({ ...DE_SIEMPRE, numeros: { x: 'f1' } }), null);
});

test('volver a la vista original no borra las fórmulas; borrar una la quita también de su tema', () => {
  const { pref, id } = conFormula(DE_SIEMPRE, { formula: 'maximo', medida: 'vias', donde: [] }), puesta = conNumerosDe(pref, 'servicios', [id], ['agua', 'transporte']);
  assert.deepEqual([seVeDeSiempre(original(puesta)), esDeSiempre(original(puesta)), original(puesta).formulas.length], [true, false, 1]);
  assert.deepEqual(sinFormula(puesta, id), DE_SIEMPRE);
  const llena = Array.from({ length: CUANTAS + 1 }).reduce((p) => conFormula(p, { formula: 'maximo', medida: 'vias', donde: [] }).pref, DE_SIEMPRE);
  assert.equal(llena.formulas.length, CUANTAS);
  assert.equal(new Set(llena.formulas.map((f) => f.id)).size, CUANTAS);
});

test('los diseños dan la vuelta, el primero es el de siempre y con los temas arriba van solos en su renglón', () => {
  assert.equal(DISENOS.reduce((id) => vecino(id, 1), DE_SIEMPRE.diseno), 'temas');
  assert.equal(vecino('temas', -1), DISENOS.at(-1).id);
  assert.deepEqual([renglonesDe(disenoDe('tira'), [['mapa', 'afuera', 'adentro']]), renglonesDe(disenoDe('temas'), [['mapa', 'afuera', 'adentro']])], [[['afuera'], ['mapa', 'adentro']], [['mapa', 'afuera', 'adentro']]]);
});

test('en la versión con departamentos, un total elegido trae los suyos y una fórmula no repite un «sin dato»', () => {
  const con = filas(PE('expuestos-salud', 'quebradas', { valor: 9, denominador: 20 }), ind('expuestos-salud', '20', 'quebradas', { valor: 5, denominador: 8 }), ind('expuestos-salud', '24', 'quebradas', { valor: 0, denominador: 1 }));
  assert.deepEqual(desglosa(listo(medidaDe('expuestos-salud'), con), con).lugares, [{ codigo: '20', nombre: 'Piura', valor: 5, dice: '5' }]);
  assert.equal(desglosa(calcula(F('maximo', 'expuestos-salud'), con), con).callado, true);
});

// --- Menos de 5 personas: la fuente no da el número ----------------------------------------------------------------------------

const POCOS = { valor: null, estado: 'sin_dato', motivo: 'Menos de 5 personas: no se da el número' };
const muertes = (codigo, mas) => ind('dengue-muertes', codigo, 'salud', mas), deGente = (codigo, denominador) => ind('dengue-casos', codigo, 'salud', { valor: 900, denominador });

test('si un lugar tiene menos de 5, lo más alto se sabe cuando otro pasa de 4, y si no, no se adivina', () => {
  assert.deepEqual(dice(F('maximo', 'dengue-muertes', { donde: ['20', '24'] }), muertes('20', { valor: 9 }), muertes('24', POCOS)), ['9', 'en Piura y Tumbes']);
  assert.deepEqual(dice(F('maximo', 'dengue-muertes', { donde: ['20', '24'] }), muertes('20', { valor: 0 }), muertes('24', POCOS)), ['s/d', 'hay lugares con menos de 5, sin número']);
});

test('un lugar chico con menos de 5 puede tener la tasa más alta: no se nombra a otro', () => {
  const mira = (gente) => dice(F('tasaMaxima', 'dengue-muertes', { donde: ['17', '20'] }), muertes('20', { valor: 20 }), muertes('17', POCOS), deGente('20', 2e6), deGente('17', gente));
  assert.equal(mira(2e5)[0], 's/d', '4 entre 200 000 son 2; en Piura es 1');
  assert.equal(mira(8e5)[0], '1', '4 entre 800 000 son 0,5: no alcanza a Piura');
});

test('un porcentaje del total no deja fuera, sin decirlo, el lugar con menos de 5', () => {
  const uno = (codigo, mas) => ind('expuestos-salud', codigo, 'quebradas', { denominador: 20, ...mas });
  assert.equal(dice(F('proporcion', 'expuestos-salud', { donde: ['20', '24'] }), uno('20', { valor: 10 }), uno('24', POCOS))[0], 's/d');
});

test('en la lista, un lugar con menos de 5 dice «<5» y no un cero', () => {
  const x = calcula(F('total', 'dengue-muertes', { donde: ['20', '24'] }), filas(muertes('20', { valor: 9 }), muertes('24', POCOS)));
  assert.deepEqual(x.donde.lugares.map((l) => [l.depto, l.dice]), [['20', '9'], ['24', '<5']]);
});

// --- Las camas -----------------------------------------------------------------------------------------------------------------

test('la fuente da camas libres: las ocupadas son el resto, y donde no hay camas no hay porcentaje', () => {
  const camas = (codigo, valor, denominador) => ind('camas-disponibles', codigo, 'salud', { valor, denominador }), con = [camas('20', 10, 100), camas('24', 30, 100), camas('17', 0, 0)];
  const x = calcula(F('maximo', 'camas-ocupacion'), filas(...con)), menos = calcula(F('minimo', 'camas-ocupacion'), filas(...con));
  assert.deepEqual([x.grande, menos.grande], ['90 %', '70 %']);
  assert.match(x.extra, /con dato en 2 de 25/);
  assert.deepEqual([x, menos].map((y) => y.donde.lugares.map((l) => l.depto)), [['20', '24'], ['24', '20']], 'primero el que nombra la fórmula');
});

// --- Lo que se puede poner, y lo que se quita -------------------------------------------------------------------------------------

test('caben seis; los que ya están de siempre no se repiten entre los listos, y los que se quitan se ven al abrir el tema', () => {
  const con = filas(PE('vias', 'transporte', { valor: 3 })), temas = cincoTemas(con), tema = temas.find((t) => t.id === 'servicios'), son = opciones(tema, con, []);
  assert.deepEqual(son.filter((x) => x.clase === 'listo' && ['vias', 'agua-cortes'].includes(x.id)), []);
  const listos = son.filter((x) => x.clase === 'listo').map((x) => x.id);
  assert.equal(idsDe(tema, son, listos.slice(0, 7)).ids.length, 6);
  const suyo = conNumeros(temas, con, { numeros: { servicios: [listos[0]] }, formulas: [] }).find((t) => t.id === 'servicios');
  assert.deepEqual([suyo.numeros.map((x) => x.id), suyo.numeros[0].elegido], [[listos[0]], true]);
  assert.deepEqual(suyo.despues.slice(0, tema.numeros.length).map((x) => x.id), tema.numeros.map((x) => x.id));
});

test('un tema ofrece un puesto vacío más, sin repetir los que ya se ven', () => {
  const con = filas(), temas = cincoTemas(con).filter((t) => t.id === 'servicios'), dibuja = (numeros) => String(grupoNumeros(temas, { filas: con, pref: { formulas: [], numeros }, ahora: AHORA }));
  const puestos = (h) => h.split('<select').slice(1).map((x) => [...x.split('</select>')[0].matchAll(/<option value="([^"]*)"/g)].map(([, id]) => id));
  const dos = puestos(dibuja({ servicios: ['conflictos', 'vias-crecida'] }));
  assert.equal(dos.length, 3);
  assert.deepEqual([dos[0].includes('vias-crecida'), dos[1].includes('conflictos'), dos[0].includes('conflictos')], [false, false, true]);
  assert.match(dibuja({ servicios: ['conflictos', 'vias-crecida'] }), /data-numero="servicios:2">\s*<option value="" selected>Agregar un número…</, 'el puesto vacío dice para qué es: «Ninguno» no lo decía');
  const seis = opciones(temas[0], con, []).map((x) => x.id).slice(0, 6);
  assert.deepEqual([4, 5, 6].map((n) => puestos(dibuja({ servicios: seis.slice(0, n) })).length), [5, 6, 6], 'con cuatro se puede agregar; con seis ya no hay otro puesto');
});

test('un total diario atrasado no se muestra como el de hoy', () => {
  const viejo = { estado: 'atrasado', motivo: 'su última lectura es de hace 3 días', datosHasta: '2027-01-01T05:00:00Z' };
  assert.deepEqual([listo(medidaDe('agua-imprevistos'), filas(PE('agua-imprevistos', 'agua', { valor: 8, ...viejo }))).hay, listo(medidaDe('dengue-casos'), filas(PE('dengue-casos', 'salud', { valor: 8, ...viejo }))).viejo], [false, true]);
});

test('si la lluvia llega por departamento y uno está en aviso, no se dice que todas las provincias están en calma', () => {
  assert.equal(calcula(F('contar', 'lluvia-provincias', { limite: 2 }), filas(...DEPTOS.map((c, k) => ind('aviso-lluvia', c, 'lluvia', { rango: k ? 0 : 3 })))).hay, false);
});

test('al tocar un número se lee qué incluye; el de los distritos se cuenta si falta uno de veinte, no si falta la mitad', () => {
  const { lineas } = explicaElegido(listo(medidaDe('fallecidos-huaicos'), filas(PE('fallecidos-huaicos', 'impacto', { valor: 90 }))), AHORA);
  assert.match(Object.fromEntries(lineas)['Qué incluye'], /Es un mínimo/);
  const total = PE('quebradas-distritos', 'quebradas', { valor: 20, rango: 0 }), l = (n) => Array.from({ length: n }, (_, k) => ind('aviso-quebradas', `2001${String(k + 1).padStart(2, '0')}`, 'quebradas', { rango: 3 }));
  assert.deepEqual([19, 11].map((n) => calcula(F('contar', 'quebradas-aviso', { limite: 2 }), filas(total, ...l(n))).hay), [true, false]);
});

test('una fórmula que no cuenta ni suma no dice que su lista está incompleta', () => {
  const con = filas(ind('expuestos-salud', '20', 'quebradas', { valor: 5, denominador: 8 }), ind('expuestos-salud', '24', 'quebradas', { valor: 2, denominador: 9 })), x = calcula(F('parte', 'expuestos-salud', { limite: 1, donde: ['20', '24'] }), con);
  assert.equal(noSuma(x, dondeDe(x, con)), '');
});

// --- Cuánto crece -------------------------------------------------------------------------------------------------------------------

const SEMANAL = (codigo, valores, mas = {}, incompletos = 0) => ind('dengue-se', codigo, 'salud', { valor: valores.at(-1), nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12', serie: { desde: '2026-10-11', dias: 7, valores, incompletos }, ...mas });
const ONCE = [100, 100, 100, 200, 200, 300, 300, 500, 700, 900];
const crece = (formula, mas, ...l) => dice(F(formula, 'dengue-se', mas), ...l);

test('el crecimiento compara dos tramos iguales de semanas, y dice de cuánto a cuánto', () => {
  assert.deepEqual([1, 2, 4].map((semanas) => crece('crece', { semanas }, SEMANAL('PE', ONCE))), [
    ['+28,6 %', 'de 700 a 900, hasta el 19 dic'], ['+100 %', 'de 800 a 1600, hasta el 19 dic'], ['+200 %', 'de 800 a 2400, hasta el 19 dic']]);
  assert.deepEqual(crece('crece', { semanas: 1 }, SEMANAL('PE', [20, 5])), ['−75 %', 'de 20 a 5, hasta el 24 oct']);
});

// Lo publicado el 28 de diciembre de 2026 por la sala del CDC: la semana del 13 al 19 había recibido 39 % más casos en cinco días.
const DENGUE = [5585, 6679, 7653, 9784, 11491, 13415, 16062, 19378, 21590, 21620];
test('la semana que todavía recibe casos no entra al crecimiento: contarla escondía casi la mitad del alza', () => {
  const da = (semanas, incompletos) => crece('crece', { semanas }, SEMANAL('PE', DENGUE, {}, incompletos));
  assert.deepEqual(da(2, 1), ['+39 %', 'de 29.477 a 40.968, hasta el 12 dic']);
  assert.deepEqual(da(1, 1), ['+11,4 %', 'de 19.378 a 21.590, hasta el 12 dic']);
  assert.deepEqual(da(2, null), ['s/d', 'Su fuente no dice qué semanas todavía pueden subir']);
  assert.deepEqual(da(2, -1)[0], 's/d');
  assert.equal(crece('temporada', {}, SEMANAL('PE', DENGUE, {}, null))[0], 's/d');
});

test('lo que incluye esa semana dice que todavía puede subir, y con semanas completas no', () => {
  const con = (incompletos) => [crece('temporada', {}, SEMANAL('PE', DENGUE, {}, incompletos))[1], listo(medidaDe('dengue-se'), filas(SEMANAL('PE', DENGUE, {}, incompletos))).extra];
  assert.deepEqual(con(1), ['7 semanas, hasta el 19 dic; todavía puede subir', 'del 13 al 19 dic; todavía puede subir']);
  assert.ok(con(0).every((x) => !x.includes('subir')));
});

test('sin la historia, con una semana que falta o desde cero, no se inventa un porcentaje', () => {
  const da = (valores, semanas = 1) => crece('crece', { semanas }, SEMANAL('PE', valores));
  assert.deepEqual(crece('crece', {}, PE('dengue-se', 'salud', { valor: 5 })), ['s/d', 'Su fuente no trae la historia por semana']);
  assert.deepEqual(da([10, null, 30], 1), ['s/d', 'Falta una semana: no llegó o son menos de 5 personas']);
  assert.equal(da([9, 9, 9, 9, 9, null, 9, 9], 4)[0], 's/d', 'a una suma no se le perdona ni una');
  assert.deepEqual([da([0, 30]), da([0, 0])], [['s/d', 'Antes no había ninguno y ahora hay 30'], ['s/d', 'No hubo ninguno en los dos períodos']]);
  assert.deepEqual(da([1, 2, 3], 2), ['s/d', 'Hacen falta 4 semanas completas, y su historia trae 3']);
});

test('con departamentos elegidos se suman sus semanas, y si falta uno o no son las mismas, no se suma', () => {
  const con = { semanas: 1, donde: ['20', '24'] };
  assert.deepEqual(crece('crece', con, SEMANAL('20', [100, 150]), SEMANAL('24', [100, 50])), ['0 %', 'en Piura y Tumbes; de 200 a 200, hasta el 24 oct']);
  assert.equal(crece('crece', con, SEMANAL('20', [100, 150]))[0], 's/d');
  assert.equal(crece('crece', con, SEMANAL('20', [100, 150]), SEMANAL('24', [100, 50], { serie: { desde: '2026-10-18', dias: 7, valores: [100, 50], incompletos: 0 } }))[0], 's/d');
  assert.equal(crece('crece', con, SEMANAL('20', [100, 150]), SEMANAL('24', [null, 50]))[0], 's/d');
});

test('de 2 a 8 casos no es donde más crece: se miran los que tuvieron 100 o más antes', () => {
  const l = [SEMANAL('20', [200, 260]), SEMANAL('17', [2, 8]), SEMANAL('24', [400, 380]), SEMANAL('01', [99, 300])], donde = ['01', '17', '20', '24'];
  assert.deepEqual(crece('creceMas', { semanas: 1, donde }, ...l), ['+30 %', 'en 4 departamentos; en 2 con 100 o más antes, hasta el 24 oct'].map((x, k) => (k ? x.replace('en 4 departamentos', 'en Amazonas, Madre de Dios y 2 más') : x)));
  assert.match(calcula(F('creceMas', 'dengue-se', { semanas: 1 }), filas(...l)).que, /L20, donde más crece en 1 semana/);
  assert.match(calcula(F('creceMas', 'dengue-se', { semanas: 1 }), filas(SEMANAL('PE', [9, 9]), l[2])).que, /L24, donde menos baja/);
  assert.equal(crece('crecen', { semanas: 1, limite: 20 }, ...l)[0], '1');
  assert.equal(crece('crecen', { semanas: 1, limite: 0, op: 'max' }, ...l)[0], '1');
  assert.equal(crece('creceMas', { semanas: 1 }, SEMANAL('PE', [9, 9]), SEMANAL('20', [100, 150]))[0], '+50 %', '100 justos entran');
  assert.deepEqual(crece('creceMas', { semanas: 1 }, SEMANAL('PE', [9, 9]), l[1]), ['s/d', 'Ningún departamento tuvo 100 o más antes']);
});

test('uno con menos de 5 personas no falta: se sabe que no llegó a 100', () => {
  const con = (valores) => crece('crecen', { semanas: 1, limite: 20, donde: ['17', '20'] }, SEMANAL('20', [200, 260]), SEMANAL('17', valores, POCOS));
  assert.deepEqual(con([3, null]), ['1', 'en Madre de Dios y Piura; en 1 con 100 o más antes, hasta el 24 oct']);
  assert.deepEqual(con([260, null]), ['1', 'en Madre de Dios y Piura; en 1 con 100 o más antes, hasta el 24 oct; al menos: falta 1 departamento'], 'con 260 antes, la que falta sí cambia la cuenta');
});

test('una semana que falta en un departamento grande no se cuenta como que tuvo pocos casos', () => {
  const l = [SEMANAL('20', [2907, null, 3000], {}, 1), SEMANAL('24', [200, 260, 270], {}, 1)], donde = ['20', '24'];
  assert.deepEqual(crece('crecen', { semanas: 1, limite: 20, donde }, ...l), ['1', 'en Piura y Tumbes; en 1 con 100 o más antes, hasta el 24 oct; al menos: falta 1 departamento']);
  assert.match(crece('creceMas', { semanas: 1, donde }, ...l)[1], /con dato en 1 de 2$/);
});

test('menos de 5 son hasta 4: si con ellos llegaría a 100, no se sabe', () => {
  const con = (valor) => crece('crecen', { semanas: 1, limite: 20, donde: ['17', '20'] }, SEMANAL('20', [200, 210, 260, 260]), SEMANAL('17', [valor, null, 9, 9], POCOS));
  const dos = (valor) => crece('crecen', { semanas: 2, limite: 20, donde: ['17', '20'] }, SEMANAL('20', [200, 210, 260, 260]), SEMANAL('17', [valor, null, 9, 9], POCOS));
  assert.match(dos(96)[1], /al menos: falta 1 departamento/);
  assert.doesNotMatch(dos(95)[1], /al menos/);
  assert.doesNotMatch(con(96)[1], /al menos/, 'esa semana ya no entra en la cuenta');
});

test('un departamento con más semanas por completar que el país deja fuera las suyas', () => {
  assert.deepEqual(crece('crece', { semanas: 1, donde: ['20'] }, SEMANAL('PE', [900, 1000, 1200, 1300], {}, 1), SEMANAL('20', [100, 150, 160, 10], {}, 2)), ['+50 %', 'en Piura; de 100 a 150, hasta el 24 oct']);
});

test('una historia de 28 días no alcanza para comparar 4 semanas con 4, y dice cuántas trae', () => {
  const x = calcula(F('crece', 'camas-disponibles', { semanas: 4 }), filas(PE('camas-disponibles', 'salud', { valor: 1, serie: { desde: '2026-11-30', dias: 1, valores: Array(28).fill(5), incompletos: 0 } })));
  assert.deepEqual([x.grande, x.motivo], ['s/d', 'Hacen falta 8 semanas completas, y su historia trae 4']);
});

// El 28 de diciembre, la fuente daba una semana más de 13 series por departamento, casi todas en cero, que las del país.
test('un departamento con una semana más que el país se corta donde el país, y su última completa es la misma', () => {
  const pais = SEMANAL('PE', [900, 1000, 1200, 1300], {}, 1), con = (valores, incompletos = 1) => [pais, SEMANAL('18', valores, {}, incompletos)], uno = { semanas: 1, donde: ['18'] };
  assert.deepEqual(crece('crece', uno, ...con([100, 200, 300, 310, 0])), ['+50 %', 'en Moquegua; de 200 a 300, hasta el 31 oct']);
  assert.deepEqual(crece('crece', uno, ...con([100, 200, 300, 310])), ['+50 %', 'en Moquegua; de 200 a 300, hasta el 31 oct'], 'sin la de más da lo mismo');
  assert.deepEqual(crece('crece', uno, ...con([100, 200, 300, 310], 0)), ['+50 %', 'en Moquegua; de 200 a 300, hasta el 31 oct'], 'si al país le falta completar una, al departamento también');
  assert.deepEqual(crece('crece', { semanas: 1, donde: ['18', '20'] }, ...con([100, 200, 300, 310, 0]), SEMANAL('20', [50, 100, 300, 20], { datosHasta: '2026-11-15T00:00:00Z' }, 1)), ['+100 %', 'en Moquegua y Piura; de 300 a 600, hasta el 31 oct']);
  assert.equal(crece('crece', uno, ...con([100, 200, 300, 310, 0], null))[0], 's/d', 'si no dice cuáles faltan completar, no se supone');
});

test('a un departamento le falta la última semana del país, o dos no cierran igual: no se comparan semanas distintas', () => {
  const hoy = { datosHasta: '2026-11-15T00:00:00Z' }, pais = SEMANAL('PE', [900, 1000, 1200, 1300, 1400], {}), dos = { semanas: 1, donde: ['18', '20'] };
  assert.deepEqual(crece('crece', { semanas: 1, donde: ['18'] }, pais, SEMANAL('18', [100, 200, 300, 310], hoy)), ['s/d', 'No llegó su última semana, y la del país sí']);
  const distintas = 'No llegaron las mismas semanas de todos los que eligió', sinPais = 'Sin la historia del país no se sabe qué semanas contar', de = (mas, ...otros) => crece('crece', dos, ...otros, SEMANAL('18', [100, 200, 300, 310, 5]), SEMANAL('20', [100, 200, 300, 310, 5], { ...hoy, ...mas }))[1];
  const con = (serie) => ({ serie: { desde: '2026-10-11', dias: 7, valores: [100, 200, 300, 310, 5], incompletos: 0, ...serie } });
  assert.deepEqual([de({}), de(con({ incompletos: 1 })), de(con({ valores: [100, 200, 300, 310] })), de(con({ desde: '2026-10-04' }))], ['en Moquegua y Piura; de 620 a 10, hasta el 14 nov', sinPais, sinPais, sinPais]);
  assert.equal(de(con({ incompletos: 1 }), pais), distintas);
  assert.equal(crece('crece', dos, SEMANAL('18', [1, 2, 3, 4]), SEMANAL('20', [1, 2, 3, 4], { datosHasta: '2026-11-08T00:00:00Z', serie: { desde: '2026-10-11', dias: 1, valores: [1, 2, 3, 4], incompletos: 0 } }))[1], sinPais, 'días contra semanas');
  assert.equal(crece('crece', dos, SEMANAL('18', [100, 200]))[1], 'No llegó el dato de Piura');
});

test('un día sin dato sale de los dos lados: perder cuatro días no cambia una comparación pareja', () => {
  const crudo = [40, 20, 20, 20, 20, 20, 5, 40, 20, 20, 20, 20, 20, 5], doble = crudo.map((v) => 2 * v), sin = (l, ...faltan) => l.map((v, k) => (faltan.includes(k) ? null : v));
  const serie = (valores, haceUnAno) => ({ desde: '2026-12-01', dias: 1, valores, incompletos: 0, haceUnAno }), corte = (mira) => [{ medida: 'agua-cortes', estado: 'propuesta', porque: 'x', minimo: 0, rojo: [[{ mira, desde: 100.1 }]], ambar: [[{ mira, desde: 99.9 }]] }];
  const de = (mira, valores, antes) => gravedadDe('agua-cortes', null, filas(PE('agua-cortes', 'agua', { valor: 9, serie: serie(valores, antes) })), corte(mira));
  assert.equal(de('anual', doble, crudo).dice, 'subió 100 % contra las mismas 2 semanas del año pasado; semanas completas, hasta el 14 dic');
  for (const faltan of [[0, 7], [6, 13], [0, 1, 7, 8]]) {
    const x = de('anual', sin(doble, ...faltan), crudo), y = de('anual', doble, sin(crudo, ...faltan));
    assert.deepEqual([x.color, x.dice, y.color], ['ambar', `subió 100 % contra las mismas 2 semanas del año pasado, con dato en ${14 - faltan.length} de 14 días; semanas completas, hasta el 14 dic`, 'ambar']);
  }
  assert.equal(de('anual', sin(doble, 0, 1, 2), sin(crudo, 3, 4)), null, 'entre los dos faltan 5 de 14');
  assert.equal(de('crece-1', [...sin(crudo.slice(0, 7), 0), ...doble.slice(7)], undefined).color, 'ambar', 'también contra la semana de antes');
});

test('de uno con menos de 5 personas y sin historia no se culpa a la fuente, y semanas que empiezan otro día no se comparan', () => {
  const con = (de20) => crece('crece', { semanas: 1, donde: ['20'] }, SEMANAL('PE', [100, 200, 300, 400]), de20)[1];
  assert.equal(crece('crece', { semanas: 1, donde: ['20', '21'] }, SEMANAL('PE', [100, 200, 300, 400]), SEMANAL('20', [100, 200, 300, 400]), ind('dengue-se', '21', 'salud', { ...POCOS }))[1], 'Uno tiene menos de 5 personas: no se da su historia');
  assert.equal(con(SEMANAL('20', [100, 200, 300, 400], { serie: { desde: '2026-10-08', dias: 7, valores: [100, 200, 300, 400], incompletos: 0 } })), 'Sus semanas no empiezan el mismo día que las del país');
});

test('en los cortes publicados el rojo es siempre más exigente que el ámbar', () => {
  const mas = (r, a) => (r.desde !== undefined ? r.desde - a.desde : a.hasta - r.hasta), sola = (l) => l.filter((r) => r.length === 1).flat(), mal = CORTES.flatMap((c) => sola(c.rojo).flatMap((r) => sola(c.ambar).filter((a) => a.mira === r.mira && !(mas(r, a) > 0)).map((a) => [c.medida, r, a])));
  assert.deepEqual(mal, []);
});

test('una historia mal escrita no tumba la página ni da un número o un color: se dice que llegó mal', () => {
  const bien = { desde: '2026-10-11', dias: 7, valores: [100, 100, 900, 900], incompletos: 0 }, mal = ['x', [1], {}, { incompletos: 0 }, { ...bien, desde: '2026-10-11T05:00:00Z' }, { ...bien, desde: '2026-13-41' }, { ...bien, desde: '2026-09-31' }, { ...bien, desde: '2026-10-25' }, { ...bien, desde: undefined }, { ...bien, dias: undefined }, { ...bien, dias: 14 }, { ...bien, dias: 0 }, { ...bien, valores: undefined }, { ...bien, valores: {} }, { ...bien, valores: [] }, { ...bien, valores: ['100', '900', '900', '900'] }, { ...bien, valores: [1, NaN, 3, 4] }, { ...bien, valores: [1, -2, 3, 4] }];
  const ver = (serie) => { const con = afuera({ externo: { ...DOC, fuentes: [{ ...DOC.fuentes[0], id: 'f', institucion: 'Una', clase: 'aviso', estado: 'ok' }], indicadores: [ind('dengue-se', 'PE', 'salud', { valor: 900, datosHasta: '2026-11-08T00:00:00Z', serie }), deGente('PE', 5e5)] }, interno: null, prospectiva: null }, Date.parse('2026-11-08T00:00:00Z'));
    const x = calcula(F('crece', 'dengue-se', { semanas: 2 }), con); conSemaforo(cincoTemas(con), con, SEM); return [x.grande, x.motivo, gravedadDe('dengue-se', null, con, [CORTE])?.color ?? null]; };
  assert.deepEqual(ver(bien), ['+800 %', undefined, 'rojo']);
  for (const serie of mal) assert.deepEqual(ver(serie), ['s/d', 'Su historia por semana llegó mal escrita y no se usa', null], JSON.stringify(serie));
  for (const incompletos of [10, 1.5, '1', -1, NaN]) assert.deepEqual(ver({ ...bien, incompletos }), ['s/d', 'Su fuente no dice qué semanas todavía pueden subir', null], `incompletos ${incompletos}`);
  assert.equal(ver({ ...bien, haceUnAno: 'x' })[0], '+800 %', 'el año pasado mal escrito no se lleva lo demás');
});

test('una historia que se quedó atrás no da color ni crecimiento, aunque la cifra sea de hoy', () => {
  const con = (dia) => [SEMANAL('PE', [200, 400], { datosHasta: `2026-11-${dia}T00:00:00Z` }), deGente('PE', 1e6)], de = (dia) => [crece('crece', { semanas: 1 }, ...con(dia))[1], gravedadDe('dengue-se', null, filas(...con(dia)), [CORTE])?.color ?? null];
  assert.deepEqual([de('22'), de('23')], [['de 200 a 400, hasta el 24 oct', 'rojo'], ['Su historia por semana se quedó en el 24 oct', null]]);
});

test('el año pasado también se corta donde el país', () => {
  assert.deepEqual(contra({ semanas: 1, donde: ['20'] }, ANUAL('PE', [1, 1, 1], [1, 1, 1]), ANUAL('20', [30, 40, 60, 0], [5, 10, 20, 900])), ['+200 %', 'en Piura; de 20 a 60, hasta el 5 dic']);
});

test('lo que se promedia no se ofrece por departamento: ninguno llega al mínimo', () => {
  assert.deepEqual(formulasDe(medidaDe('camas-disponibles')).filter((x) => ['crece', 'crecen', 'creceMas'].includes(x)), ['crece']);
  assert.ok(formulasDe(medidaDe('dengue-se')).includes('crecen'));
});

test('la explicación dice qué semanas entraron, según lo que su fuente completa', () => {
  const de = (f, ...l) => explicaElegido(calcula(f, filas(...l)), AHORA).lineas.find(([que]) => que === 'Semanas')?.[1];
  const dengue = (formula, incompletos) => de(F(formula, 'dengue-se', { semanas: 1 }), SEMANAL('PE', DENGUE, {}, incompletos));
  assert.match(dengue('crece', 1), /todavía recibe casos, y contarla haría parecer que baja/);
  assert.match(dengue('crece', 2), /Las 2 últimas publicadas todavía reciben casos, y contarlas haría parecer que baja/);
  assert.match(dengue('temporada', 1), /lo acumulado puede subir/);
  for (const f of ['crece', 'temporada']) assert.doesNotMatch(dengue(f, 0), /recibe casos/);
  assert.match(de(F('crece', 'camas-disponibles', { semanas: 1 }), PE('camas-disponibles', 'salud', { valor: 1, serie: { desde: '2026-12-01', dias: 1, valores: Array(14).fill(5), incompletos: 0 } })), /promedio de los días/);
});

test('el acumulado cuenta las semanas que empezaron desde el 1 de noviembre, y la del 25 de octubre no', () => {
  assert.deepEqual(crece('temporada', {}, SEMANAL('PE', ONCE)), ['3100', '7 semanas, hasta el 19 dic']);
  assert.equal(crece('temporada', {}, SEMANAL('PE', [1, 1], { serie: { desde: '2026-11-08', dias: 7, valores: [1, 1], incompletos: 0 } }))[1], 'Su historia empieza después del 1 de noviembre');
  assert.equal(crece('temporada', {}, SEMANAL('PE', [1, 1]))[0], 's/d', 'ninguna semana de noviembre todavía');
  assert.equal(crece('temporada', {}, SEMANAL('PE', [...ONCE.slice(0, 9), null], { valor: 4 }))[0], 's/d');
});

test('al pasar de contar lugares a contar cuántos crecieron, el límite cambia de unidad', () => {
  let b = conCampo(nuevoBorrador('enfermedades'), 'formula', 'contar');
  b = conCampo(b, 'limite', '7');
  assert.deepEqual([conCampo(b, 'formula', 'crecen').limite, conCampo(conCampo(b, 'formula', 'crecen'), 'formula', 'contar').limite], [50, 10]);
  assert.equal(revisaFormula({ id: 'f1', formula: 'crece', medida: 'dengue-se', donde: [], semanas: 3 }), null);
  assert.equal(revisaFormula({ id: 'f1', formula: 'crece', medida: 'vias', donde: [], semanas: 2 }), null);
});

const ANUAL = (codigo, valores, haceUnAno, incompletos = 0) => ind('diarreas-se', codigo, 'enfermedades', { valor: valores.at(-1), nombre: 'Episodios de diarrea de la SE 49, del 06/12 al 12/12', serie: { desde: '2026-11-15', dias: 7, valores, incompletos, haceUnAno } });
const contra = (mas, ...l) => dice(F('anual', 'diarreas-se', { semanas: 2, ...mas }), ...l);
test('contra el año pasado se comparan las mismas semanas, y la incompleta sale de los dos lados', () => {
  assert.deepEqual(contra({}, ANUAL('PE', [10, 20, 30, 40], [5, 10, 20, 15])), ['+100 %', 'de 35 a 70, hasta el 12 dic']);
  assert.deepEqual(contra({}, ANUAL('PE', [10, 20, 30, 1], [5, 10, 15, 900], 1)), ['+100 %', 'de 25 a 50, hasta el 5 dic']);
  assert.deepEqual(contra({ donde: ['20', '24'] }, ANUAL('20', [30, 40], [20, 15]), ANUAL('24', [10, 20], [30, 5])), ['+42,9 %', 'en Piura y Tumbes; de 70 a 100, hasta el 28 nov']);
  assert.deepEqual([contra({}, ANUAL('PE', [1, 2], undefined))[1], contra({}, ANUAL('PE', [1, 2], [1]))[1], contra({}, ANUAL('PE', [1, 2], [1, null]))[1]],
    ['Su fuente no trae las mismas semanas del año pasado', 'Su fuente no trae las mismas semanas del año pasado', 'Falta una de esas semanas del año pasado']);
  assert.equal(contra({ donde: ['20', '24'] }, ANUAL('20', [30, 40], [20, 15]), ANUAL('24', [10, 20], undefined))[0], 's/d', 'a uno le falta el año pasado: la suma sería de otro lugar');
  assert.equal(revisaFormula({ id: 'f1', formula: 'anual', medida: 'leptospirosis-se', donde: [], semanas: 2 }), null, 'de la leptospirosis no hay las semanas de 2025');
});

// --- El semáforo ----------------------------------------------------------------------------------------------------------------------

const CORTE = { medida: 'dengue-se', estado: 'propuesta', porque: 'prueba', minimo: 100, rojo: [[{ mira: 'crece-1', desde: 100 }, { mira: 'tasa', desde: 50 }], [{ mira: 'tasa', desde: 200 }]], ambar: [[{ mira: 'crece-1', desde: 25 }]] };
/** La del país, con las mismas semanas: sin ella no se sabe cuáles están completas. */
const PAIS = (valores) => SEMANAL('PE', valores.map(() => 9000)), PAISES = (valores) => SEMANAL('PE', valores, { serie: { desde: '2026-10-11', dias: 7, valores, incompletos: 1 } });
const color = (valores, gente = 1e6, mas = {}, corte = CORTE) => gravedadDe('dengue-se', '20', filas(PAIS(valores), SEMANAL('20', valores, mas), deGente('20', gente)), [corte])?.color ?? null;

test('una regla pide todas sus condiciones, y basta con una regla', () => {
  assert.deepEqual([color([200, 400]), color([100, 210]), color([2000, 1900]), color([200, 260]), color([200, 210])], ['rojo', 'ambar', 'rojo', 'ambar', 'verde']);
});

test('si falta algo que podría dar rojo, un ámbar seguro se dice y lo demás no tiene color', () => {
  assert.equal(color([200, 400], null), 'ambar', 'creció el doble y no se sabe la tasa: por lo menos es ámbar');
  assert.equal(color([200, 210], null), null, 'la tasa sola también puede dar rojo');
  assert.equal(color([null, 400]), null);
  assert.equal(color([200, 210], null, {}, { ...CORTE, rojo: [CORTE.rojo[0]] }), 'verde', 'no llegó a crecer: la tasa que falta ya no cambia nada');
  assert.equal(color([200, 400], 1e6, { estado: 'atrasado' }), null, 'lo de otra semana no dice cómo está hoy');
  assert.equal(gravedadDe('dengue-se', '20', filas(), [CORTE]), null);
  assert.equal(gravedadDe('vias', null, filas(PE('vias', 'transporte', { valor: 3 })), [CORTE]), null, 'sin corte no hay color');
});

test('con pocos casos antes, crecer pinta solo si pasa el corte contado desde el mínimo', () => {
  const corte = { ...CORTE, rojo: [[{ mira: 'crece-1', desde: 100 }]] }, de = (valores) => gravedadDe('dengue-se', '20', filas(PAIS(valores), SEMANAL('20', valores)), [corte]);
  assert.deepEqual([[20, 60], [50, 100], [90, 110], [90, 125], [90, 199], [90, 200], [0, 1800]].map((v) => de(v).color), ['verde', 'verde', 'verde', 'ambar', 'ambar', 'rojo', 'rojo']);
  assert.match(de([90, 1800]).dice, /^pasó de 90 a 1800 en la última semana contra la anterior; semanas completas/);
  assert.equal(de([90, 1800]).rumbo, 'peor');
  const anual = { medida: 'diarreas-se', estado: 'propuesta', porque: 'x', minimo: 100, rojo: [[{ mira: 'anual', desde: 50 }]], ambar: [] }, contra = (antes) => gravedadDe('diarreas-se', null, filas(ANUAL('PE', [900, 900], [antes, antes])), [anual])?.color ?? null;
  assert.deepEqual([contra(40), contra(0)], ['rojo', null], 'cero en las mismas semanas del año pasado es que falta la historia');
});

test('sin la historia del país, una semana de más de un departamento no cuenta como completa', () => {
  const corte = { ...CORTE, rojo: [[{ mira: 'crece-1', desde: 100 }]], ambar: [] }, van = (valores, incompletos = 1, mas = {}) => ({ serie: { desde: '2026-10-11', dias: 7, valores, incompletos }, datosHasta: alCierre({ desde: '2026-10-11', dias: 7, valores: [1, 1, 1, 1] }), ...mas }); // el mismo boletín, aunque a unos les traiga una semana menos
  const demas = (n, s) => Array.from({ length: n }, (_, k) => SEMANAL(String(k + 1).padStart(2, '0'), [500, 500, 500], s ? van([500, 500, 500, 90]) : van([500, 500, 500])));
  const piura = SEMANAL('20', [100, 300, 200, 10], van([100, 300, 200, 10])), de = (...l) => { const x = gravedadDe('dengue-se', '20', filas(piura, ...l), [corte]); return x && [x.color, x.dice.match(/hasta el .*/)[0]]; };
  assert.deepEqual(de(PAISES([500, 500, 500])), ['rojo', 'hasta el 24 oct']);
  assert.deepEqual(de(...demas(12)), ['rojo', 'hasta el 24 oct'], 'como cierran los demás');
  assert.deepEqual(de(...demas(8), ...demas(16, true).slice(8)), ['rojo', 'hasta el 24 oct'], 'aunque la mayoría traiga la semana de más');
  assert.equal(de(), null, 'con uno solo no se sabe');
  assert.equal(de(SEMANAL('13', [500, 500, 500, 90], van([500, 500, 500, 90], 1, { estado: 'atrasado' }))), null, 'uno vencido no cierra ninguna semana: Piura sigue sola');
});

test('de una cifra que todavía puede subir se sabe que ya pasó el corte, y no que no llegará', () => {
  const uno = (mira, lado) => ({ ...CORTE, rojo: [[{ mira, [lado]: 500 }]], ambar: [] }), con = (valores, incompletos, corte) => gravedadDe('dengue-se', null, filas(SEMANAL('PE', valores, { serie: { desde: '2026-11-01', dias: 7, valores, incompletos } })), [corte])?.color ?? null;
  for (const mira of ['valor', 'acumulado']) {
    assert.deepEqual([con([0, 600], 1, uno(mira, 'desde')), con([0, 400], 1, uno(mira, 'desde')), con([0, 400], 0, uno(mira, 'desde'))], ['rojo', null, 'verde'], mira);
    assert.deepEqual([con([0, 600], 1, uno(mira, 'hasta')), con([0, 400], 1, uno(mira, 'hasta')), con([0, 400], 0, uno(mira, 'hasta'))], ['verde', null, 'rojo'], mira);
  }
  const coen = (valor) => gravedadDe('fallecidos-lluvias', null, filas(PE('fallecidos-lluvias', 'impacto', { valor })), [{ ...CORTE, medida: 'fallecidos-lluvias', rojo: [[{ mira: 'valor', desde: 10 }]], ambar: [] }]);
  assert.deepEqual([coen(12)?.dice, coen(3)], ['al menos 12', null], 'los del COEN son un mínimo');
});

test('si lo malo es bajar, el corte es «hasta»', () => {
  const camas = (valor) => gravedadDe('camas-disponibles', null, filas(PE('camas-disponibles', 'salud', { valor })), [{ medida: 'camas-disponibles', estado: 'acordado', porque: 'x', rojo: [[{ mira: 'valor', hasta: 100 }]], ambar: [[{ mira: 'valor', hasta: 500 }]] }]);
  assert.deepEqual([50, 100, 400, 900].map((v) => camas(v).color), ['rojo', 'rojo', 'ambar', 'verde']);
  assert.deepEqual(camas(50), { color: 'rojo', parcial: false, dice: '50', corte: 'hasta 100', mejora: null, rumbo: null, quien: 'un criterio del equipo', porque: 'x', ojo: null });
});

test('el color dice cuánto creció, la tasa, qué corte pasó y que es del equipo', () => {
  assert.deepEqual(gravedadDe('dengue-se', '20', filas(PAIS([1, 2]), SEMANAL('20', [200, 400]), deGente('20', 1e6)), [CORTE]), { color: 'rojo', parcial: false, dice: 'subió 100 % en la última semana contra la anterior; 60 por 100 000 hab. en 2 semanas; semanas completas, hasta el 24 oct', corte: 'desde +100 % en la última semana contra la anterior y desde 50 por 100 000 hab. en 2 semanas', mejora: null, rumbo: 'peor', quien: 'un criterio del equipo', porque: 'prueba', ojo: null });
});

test('se compara la cifra que se ve: 84,96 % se lee 85 % y ya es ámbar; 84,94 % no', () => {
  const corte = [{ medida: 'camas-ocupacion', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', desde: 90 }]], ambar: [[{ mira: 'valor', desde: 85 }]] }];
  const de = (libres) => gravedadDe('camas-ocupacion', null, filas(PE('camas-disponibles', 'salud', { valor: libres, denominador: 10000 })), corte);
  assert.deepEqual([1504, 1506].map((x) => [de(x).color, de(x).dice]), [['ambar', '85 %'], ['verde', '84,9 %']]);
});

test('con menos de 5 esta semana, las completas igual dicen su color', () => {
  assert.equal(gravedadDe('dengue-se', '20', filas(SEMANAL('PE', [500, 900, 900], {}, 1), SEMANAL('20', [200, 400, null], POCOS, 1), deGente('20', 1e6)), [CORTE])?.color, 'rojo');
});

test('una baja que ya es buena noticia se marca, y el color sigue siendo el suyo', () => {
  const corte = { ...CORTE, rojo: [[{ mira: 'tasa', desde: 50 }]], ambar: [], mejora: [[{ mira: 'crece-1', hasta: -20 }]] }, de = (valores) => gravedadDe('dengue-se', '20', filas(PAIS(valores), SEMANAL('20', valores), deGente('20', 1e6)), [corte]);
  assert.deepEqual([[2000, 1000], [2000, 1900], [200, 150], [50, 10]].map((v) => [de(v).color, de(v).mejora]), [['rojo', null], ['rojo', null], ['verde', 'hasta −20 % en la última semana contra la anterior'], ['verde', null]]);
});

test('si el ámbar salió de un alza, «mejora» se calla: sube contra la quincena y baja contra el año pasado', () => {
  const corte = (ambar) => [{ medida: 'diarreas-se', estado: 'propuesta', porque: 'x', minimo: 10, rojo: [[{ mira: 'valor', desde: 1e6 }]], ambar: [[ambar]], mejora: [[{ mira: 'anual', hasta: -15 }]] }];
  const de = (ambar) => gravedadDe('diarreas-se', null, filas(ANUAL('PE', [100, 100, 115, 115], [300, 300, 300, 300])), corte(ambar));
  assert.deepEqual([de({ mira: 'crece-2', desde: 10 }), de({ mira: 'valor', desde: 100 })].map((x) => [x.color, x.mejora]), [['ambar', null], ['ambar', 'hasta −15 % contra las mismas 2 semanas del año pasado']]);
});

test('lo que cambia con la estación se compara con las mismas semanas del año pasado', () => {
  const corte = { medida: 'diarreas-se', estado: 'propuesta', porque: 'x', minimo: 100, rojo: [[{ mira: 'anual', desde: 50 }]], ambar: [] }, de = (...x) => gravedadDe('diarreas-se', null, filas(ANUAL('PE', ...x)), [corte]);
  assert.equal(de([900, 900, 100, 200], [1, 1, 100, 100]).dice, 'subió 50 % contra las mismas 2 semanas del año pasado; semanas completas, hasta el 12 dic');
  assert.deepEqual([de([900, 900, 100, 200], [1, 1, 100, 100]).color, de([1, 1, 100, 190], [1, 1, 100, 100]).color, de([1, 1, 100, 190], undefined)], ['rojo', 'verde', null]);
});

test('un corte en casos o en camas es del país: en un departamento no pinta, y un porcentaje sí', () => {
  const corte = (medida, mira, desde) => [{ medida, estado: 'propuesta', porque: 'x', rojo: [[{ mira, desde }]], ambar: [] }];
  const vias = filas(PE('vias', 'transporte', { valor: 30 }), ind('vias', '20', 'transporte', { valor: 30 })), camas = filas(ind('camas-disponibles', '20', 'salud', { valor: 5, denominador: 100 }));
  assert.deepEqual([gravedadDe('vias', null, vias, corte('vias', 'valor', 10))?.color, gravedadDe('vias', '20', vias, corte('vias', 'valor', 10))], ['rojo', null]);
  assert.equal(gravedadDe('camas-ocupacion', '20', camas, corte('camas-ocupacion', 'valor', 90))?.color, 'rojo');
});

test('lo que se mide en un solo lugar toma su color de ese lugar', () => {
  const corte = [{ medida: 'mercado-total-cambio', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', hasta: -25 }]], ambar: [] }];
  assert.equal(gravedadDe('mercado-total-cambio', null, filas(ind('mercado-total-cambio', '15', 'alimentos', { valor: -25 })), corte)?.color, 'rojo');
});

test('las camas y los cortes en curso se promedian, y se les perdonan hasta 3 días de cada 10; a los casos, ninguno', () => {
  const dia = (valores, haceUnAno) => filas(PE('camas-disponibles', 'salud', { valor: 1, serie: { desde: '2026-12-01', dias: 1, valores, incompletos: 0, haceUnAno } })), da = (...x) => { const y = calcula(F('crece', 'camas-disponibles', { semanas: 1 }), dia(...x)); return [y.grande, y.extra]; };
  const antes = Array(7).fill(100);
  assert.deepEqual(da([...antes, 80, 80, null, 80, null, 80, 80]), ['−20 %', 'promedio de 100 a 80, hasta el 14 dic, con dato en 5 de 7 días']);
  assert.equal(da([...antes, 80, null, null, 80, null, 80, 80])[0], 's/d');
  const contraEl = calcula(F('anual', 'camas-disponibles', { semanas: 1 }), dia([...antes, ...Array(7).fill(50)], [...antes, ...Array(7).fill(200)]));
  assert.equal(contraEl.grande, '−75 %');
  assert.equal(revisaFormula({ id: 'f1', formula: 'temporada', medida: 'camas-disponibles', donde: [] }), null, 'sumar las camas de cada día no es nada');
});

// A mano, y no leído de medidas.js: si una medida apunta a otra familia, aquí se nota.
const QUE_MIDE = {
  'dengue-se': ['dengue-se', 'conteo', true], 'dengue-hospital-se': ['dengue-hospital-se', 'conteo', true], 'leptospirosis-se': ['leptospirosis-se', 'conteo', true], 'leptospirosis-hospital-se': ['leptospirosis-hospital-se', 'conteo', true],
  'diarreas-se': ['diarreas-se', 'conteo', true], 'neumonias-se': ['neumonias-se', 'conteo', true], 'respiratorias-se': ['respiratorias-se', 'conteo', true],
  'agua-cortes': ['agua-cortes', 'conteo', 'promedio'], 'agua-imprevistos': ['agua-imprevistos', 'conteo', 'promedio'], 'mercado-total-cambio': ['mercado-total-cambio', 'porcentaje', null], vias: ['vias', 'conteo', null],
  'camas-ocupacion': ['camas-disponibles', 'porcentaje', null], 'camas-uci-ocupacion': ['camas-uci-disponibles', 'porcentaje', null], 'camas-uviclin-ocupacion': ['camas-uviclin-libres', 'porcentaje', null],
  'camas-disponibles': ['camas-disponibles', 'conteo', 'promedio'], 'camas-uci-disponibles': ['camas-uci-disponibles', 'conteo', 'promedio'], 'camas-dengue-ocupadas': ['camas-dengue-ocupadas', 'conteo', 'promedio'], ...Object.fromEntries(['papa', 'cebolla', 'limon', 'tomate', 'zanahoria', 'pollo'].map((x) => [`precio-${x}`, [`precio-${x}`, 'precio', 'promedio']])),
  'rio-umbral': ['rio-umbral', 'conteo', null],
  'caudal-sullana': ['caudal-maximo', 'conteo', null],
};
test('cada medida con corte lee la familia, la unidad y la historia que le tocan', () => {
  for (const c of CORTES) { const m = medidaDe(c.medida); assert.deepEqual([c.medida, m.familia, m.tipo, m.serie ?? null], [c.medida, ...(QUE_MIDE[c.medida] || ['falta en la lista de esta prueba'])]); }
  assert.deepEqual([medidaDe('camas-ocupacion').saca, medidaDe('camas-uci-ocupacion').saca, medidaDe('camas-uviclin-ocupacion').saca], ['ocupadas', 'ocupadas', 'ocupadas']);
});

test('con los cortes publicados, estar peor nunca da un color más suave, y los dos extremos no son iguales', () => {
  const PESA = { verde: 0, ambar: 1, rojo: 2 };
  // De lo mejor a lo peor. La ocupación se lee de las camas libres de cada 100.
  const casos = { 'mercado-total-cambio': ['alimentos', '15', [20, 0, -5, -14, -20, -30, -60]], vias: ['transporte', 'PE', [0, 2, 5, 9, 15, 60]], 'rio-umbral': ['rios', 'PE', [0, 3, 8, 15, 30, 90]], 'caudal-sullana': ['rios', 'PECHP-SULLANA', [0, 1300, 1799, 1800, 2499, 2500, 3386]], 'camas-ocupacion': ['salud', 'PE', [60, 30, 14, 12, 8, 2, 0]], 'camas-uci-ocupacion': ['salud', 'PE', [60, 30, 14, 12, 8, 2, 0]], 'camas-uviclin-ocupacion': ['salud', 'PE', [90, 60, 30, 10, 0]] };
  for (const [medida, [dimension, sitio, valores]] of Object.entries(casos)) {
    const pesos = valores.map((valor) => PESA[gravedadDe(medida, null, filas(ind(QUE_MIDE[medida][0], sitio, dimension, { valor, denominador: Math.max(100, valor) })), CORTES)?.color]);
    assert.deepEqual(pesos, [...pesos].sort(), `${medida}: ${pesos}`);
    assert.deepEqual([pesos[0], pesos.at(-1)], [0, 2], medida);
  }
});

test('con una regla roja cumplida basta: que otra no se sepa no quita el rojo', () => {
  const corte = { ...CORTE, rojo: [[{ mira: 'tasa', desde: 50 }], [{ mira: 'crece-1', desde: 100 }]] };
  assert.equal(gravedadDe('dengue-se', null, filas(SEMANAL('PE', [200, 500])), [corte])?.color, 'rojo', 'no llegó la población');
});

test('cada plazo mira sus semanas: 1, 2 y 4', () => {
  const de = (mira) => gravedadDe('dengue-se', null, filas(SEMANAL('PE', ONCE)), [{ ...CORTE, minimo: 0, rojo: [[{ mira, desde: 1000 }]], ambar: [] }]).dice.split(';')[0];
  assert.deepEqual(['crece-1', 'crece-2', 'crece-4'].map(de), ['subió 28,6 % en la última semana contra la anterior', 'subió 100 % en las últimas 2 semanas contra las 2 anteriores', 'subió 200 % en las últimas 4 semanas contra las 4 anteriores']);
});

test('las infecciones respiratorias, que solo salen al abrir el tema, también llevan su color', () => {
  const corte = [{ medida: 'respiratorias-se', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', desde: 10 }]], ambar: [] }];
  assert.equal(semaforoDe({ id: 'respiratorias', hay: true }, filas(PE('respiratorias-se', 'enfermedades', { valor: 50 })), corte)?.color, 'rojo');
});

test('la bandera que se ve lleva el color, la palabra y los departamentos de lo que se calculó', () => {
  const t = cincoTemas(filas()).find((x) => x.id === 'enfermedades'), sale = (semaforo) => String(tarjeta({ ...t, numeros: [{ id: 'dengue', que: 'q', hay: true, grande: '1', extra: '', certeza: 'ocurre', semaforo }], despues: [], mas: [] }, AHORA));
  const en = (n) => ({ rojo: DEPTOS.slice(0, n), ambar: [], nada: [] });
  for (const [color, palabra, rango] of [['rojo', 'Rojo', '3'], ['ambar', 'Ámbar', '2'], ['verde', 'Verde', '0'], ['nada', 'Sin color', 'nada']]) {
    const [, clase, dice] = sale({ color, en: en(0) }).match(/<span class="tb-sem"[^>]*><span class="tb-luz tb-luz-(\w+) tb-luz-equipo">(.*?)<\/span><\/span>/);
    assert.deepEqual([clase, dice.replace(/<[^>]+>/g, '')], [rango, `${palabra}, semáforo del equipo.`]);
  }
  assert.match(sale({ color: 'verde', en: en(0), mejora: 'x' }), /Verde, mejora, semáforo del equipo/);
  assert.match(sale({ color: 'ambar', en: en(8) }), /En rojo:<\/span><\/span> 8 dep\.<span class=\"tb-dice\" aria-hidden=\"true\"> en rojo<\/span><\/strong>/);
  assert.doesNotMatch(sale({ color: 'rojo', en: en(8) }), / dep\./);
  assert.match(sale({ color: 'rojo', en: en(0) }), /aria-label="Semáforo y lista: q, y dónde"/);
  assert.doesNotMatch(sale(null), /tb-sem|Semáforo/);
});

test('un corte mal escrito no pinta, y los que se publican están bien escritos, una vez cada medida', () => {
  const roto = (mas) => esCorte({ ...CORTE, ...mas });
  assert.ok(roto({}));
  assert.deepEqual([{ medida: 'x' }, { porque: '' }, { rojo: [] , ambar: [] }, { rojo: [[]] }, { rojo: [[{ mira: 'crece-3', desde: 1 }]] }, { rojo: [[{ mira: 'tasa' }]] }, { rojo: [[{ mira: 'tasa', desde: 1, hasta: 2 }]] }, { medida: 'neumonias-se' }].map(roto), Array(8).fill(false));
  assert.deepEqual([{ minimo: undefined }, { minimo: 'cien' }, { minimo: -5 }, { minimo: NaN }, { estado: 'aprobado' }, { estado: 'constructor' }, { rojo: [[{ mira: 'tasa', desde: 1, hasta: null }]] }, { rojo: [null] }, { rojo: [[null]] }, { rojo: ['abc'] }, { rojo: 'abc' }, { ambar: undefined }].map(roto), Array(12).fill(false));
  assert.ok(roto({ minimo: undefined, rojo: [[{ mira: 'tasa', desde: 1 }]], ambar: [] }), 'sin mirar un alza no hace falta el mínimo');
  assert.deepEqual(CORTES.filter((c) => !esCorte(c)).map((c) => c.medida), []);
  assert.equal(new Set(CORTES.map((c) => c.medida)).size, CORTES.length);
});

const SEM = [CORTE, { medida: 'vias', estado: 'acordado', porque: 'x', rojo: [[{ mira: 'valor', desde: 10 }]], ambar: [[{ mira: 'valor', desde: 5 }]] }];
test('cada número de siempre toma el color de su medida; una fórmula propia, uno atrasado y los demás no llevan', () => {
  const con = filas(PE('vias', 'transporte', { valor: 6 }), PE('agua-cortes', 'agua', { valor: 9 }), PE('protestas', 'social', { valor: 3 })), servicios = conSemaforo(cincoTemas(con), con, SEM).find((t) => t.id === 'servicios');
  assert.deepEqual(servicios.numeros.map((x) => [x.id, x.semaforo?.color ?? null]), [['agua', null], ['transporte', 'ambar'], ['alimentos', null], ['papa', null]]);
  assert.equal(semaforoDe(calcula(F('proporcion', 'vias'), con), con, SEM), null);
  assert.equal(semaforoDe({ id: 'transporte', hay: true, viejo: true }, con, SEM), null);
  assert.deepEqual([servicios.nivel, servicios.chip], [cincoTemas(con).find((t) => t.id === 'servicios').nivel, cincoTemas(con).find((t) => t.id === 'servicios').chip], 'no mueve el nivel oficial del tema');
});

test('uno elegido de la lista lleva el color de su medida, como los de siempre', () => {
  const con = filas(PE('camas-disponibles', 'salud', { valor: 5, denominador: 100 })), { numeros: [x] } = conNumeros(cincoTemas(con), con, { numeros: { sanitario: ['camas-ocupacion'] }, formulas: [] }).find((t) => t.id === 'sanitario');
  assert.deepEqual([x.id, x.semaforo], ['camas-ocupacion', semaforoDe(x, con)]);
  assert.ok(x.semaforo, 'con 95 % ocupadas y un corte publicado, sin color no probaría nada');
});

test('el ámbar del país dice cuántos departamentos están en rojo, y la explicación los nombra', () => {
  const con = filas(SEMANAL('PE', [1000, 1300]), deGente('PE', 1e8), SEMANAL('20', [200, 500]), deGente('20', 1e6), SEMANAL('24', [200, 260]), deGente('24', 1e6)), s = semaforoDe({ id: 'dengue', hay: true }, con, SEM);
  assert.deepEqual([s.color, peorAdentro(s), s.en.rojo, s.en.ambar, s.en.nada.length], ['ambar', 1, ['Piura'], ['Tumbes'], 23]);
  assert.deepEqual(lineasDe(s).map(([que]) => que), ['Ámbar en el país', 'Corte para el ámbar', 'En rojo', 'En ámbar', 'Sin color, porque falta un dato']);
  assert.match(lineasDe(s)[1][1], /Es un criterio del equipo, no un aviso oficial\.$/);
  assert.equal(peorAdentro({ ...s, color: 'rojo' }), 0, 'con el país en rojo ya no esconde nada');
});

test('si al país le falta el dato, los departamentos en rojo no se esconden; y sin ninguno, no hay bandera', () => {
  const con = (valores) => semaforoDe({ id: 'dengue', hay: true }, filas(SEMANAL('PE', [null, 1300]), deGente('PE', 1e8), SEMANAL('20', valores), deGente('20', 1e6)), SEM);
  assert.deepEqual([con([200, 500]).color, peorAdentro(con([200, 500])), lineasDe(con([200, 500]))[0]], ['nada', 1, ['Sin color en el país', 'le falta un dato']]);
  assert.equal(con([200, 210]), null);
  assert.deepEqual([con([200, 260]).color, con([200, 260]).en.ambar], ['nada', ['Piura']], 'uno en ámbar también se dice');
});

test('un porcentaje de pocas camas dice de cuántas sale', () => {
  const uci = (codigo, denominador) => ind('camas-uci-disponibles', codigo, 'salud', { valor: 0, denominador }), corte = [{ medida: 'camas-uci-ocupacion', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', desde: 90 }]], ambar: [] }];
  assert.deepEqual(semaforoDe({ id: 'camas-uci-ocupacion', hay: true }, filas(uci('PE', 200), uci('23', 6), uci('20', 40)), corte).en.rojo, ['Piura', 'Tacna (son 6)']);
});

test('un rojo del equipo en un número que no se ve se nombra igual, y la clave no falta', () => {
  const rojo = [{ medida: 'camas-ocupacion', estado: 'propuesta', porque: 'el porqué', ojo: 'cuidado', rojo: [[{ mira: 'valor', desde: 50 }]], ambar: [] }];
  const con = filas(PE('camas-disponibles', 'salud', { valor: 5, denominador: 100 }), PE('camas-uci-disponibles', 'salud', { valor: 5, denominador: 100 })), x = (id, color) => ({ id, que: id, hay: true, grande: '1', extra: '', certeza: 'ocurre', semaforo: color && { ...semaforoDe({ id: 'camas-ocupacion', hay: true }, con, rojo), color } });
  const t = cincoTemas(con).find((y) => y.id === 'sanitario'), sale = (numeros, despues) => String(tarjeta({ ...t, numeros, despues, mas: [] }, AHORA)).replace(/<span class="tb-dice".*?<\/span>/g, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  assert.match(sale([x('uno')], [x('camas ocupadas', 'rojo'), x('otro', 'ambar')]), /En rojo: camas ocupadas $/);
  assert.doesNotMatch(sale([x('uno', 'rojo')], [x('otro', 'ambar')]), /En rojo:/);
  const dep = { ...x('Dengue', 'verde'), semaforo: { ...x('Dengue', 'verde').semaforo, en: { rojo: ['Piura', 'Tumbes'], ambar: [], nada: [] } } };
  assert.match(sale([x('uno')], [dep]), /En rojo: Dengue, 2 dep\. En rojo: 1 más, solo en algunos dep\. $/, 'quitar un número no puede esconder sus departamentos en rojo');
  const clave = (son) => String(claveSemaforo([{ numeros: son, despues: [] }])).replace(/<[^>]+>/g, '');
  assert.deepEqual([clave([x('a', 'rojo')]), clave([x('a')])], [' aviso oficial  criterio del equipo', '']);
  const ventana = String(detalleSemaforo(x('a', 'rojo')));
  assert.match(ventana, /cuidado/, 'lo que puede engañar al leer el color se queda');
  assert.doesNotMatch(ventana, /el porqué/, 'de dónde sale el corte va en docs/tablero/umbrales/semaforo.md');
});

test('si a todos los departamentos les falta el dato se dice en tres palabras, y de un corte del país no se dice nada de ellos', () => {
  const cama = (dias) => ({ valor: 90, denominador: 100, serie: { desde: '2026-12-01', dias: 1, valores: Array(14).fill(dias), incompletos: 0, haceUnAno: Array(14).fill(100) } });
  const con = filas(PE('camas-disponibles', 'salud', cama(80)), ind('camas-disponibles', '20', 'salud', { valor: 9, denominador: 10 })), corte = (mira, hasta) => [{ medida: 'camas-disponibles', estado: 'propuesta', porque: 'x', minimo: 0, rojo: [[{ mira, hasta }]], ambar: [] }];
  const de = (...x) => { const s = semaforoDe({ id: 'camas-disponibles', hay: true }, con, corte(...x)); return [s.color, s.en.nada]; };
  assert.deepEqual([de('anual', -5), de('valor', 100)], [['rojo', ['todos los departamentos']], ['rojo', []]]);
});

test('el corte se compara con la cifra como se lee, también hacia abajo', () => {
  const de = (valor) => gravedadDe('mercado-total-cambio', null, filas(ind('mercado-total-cambio', '15', 'alimentos', { valor })), [{ medida: 'mercado-total-cambio', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', hasta: -25 }]], ambar: [] }]).color;
  assert.deepEqual([de(-24.96), de(-24.94)], ['rojo', 'verde'], '−24,96 se lee −25');
});

test('los números que solo salen al abrir el tema también llevan color, y uno propio no dice que le falta un corte', () => {
  const con = filas(PE('respiratorias-se', 'enfermedades', { valor: 50 }), PE('vias', 'transporte', { valor: 6 })), corte = [{ medida: 'respiratorias-se', estado: 'propuesta', porque: 'x', rojo: [[{ mira: 'valor', desde: 10 }]], ambar: [] }];
  const propio = calcula(F('proporcion', 'vias'), con), [t] = conSemaforo([{ filas: [], nivel: { rango: null }, numeros: [{ ...propio, hay: true }], despues: [{ id: 'respiratorias', hay: true }] }], con, corte);
  assert.deepEqual([t.numeros[0].semaforo, t.numeros[0].sinColor, t.despues[0].semaforo?.color], [null, null, 'rojo']);
});

test('un número sin color dice por qué: le falta un dato o el equipo no tiene corte', () => {
  const con = filas(PE('dengue-se', 'salud', { valor: 9 }), PE('protestas', 'social', { valor: 3 }), PE('agua-cortes', 'agua', { valor: 9 })), temas = conSemaforo(cincoTemas(con), con, SEM), de = (tema, id) => temas.find((t) => t.id === tema).numeros.find((x) => x.id === id);
  assert.deepEqual([de('enfermedades', 'dengue').sinColor, de('servicios', 'agua').sinColor, de('enfermedades', 'leptospirosis').sinColor], ['dato', 'corte', null], 'sin su número no hay nada que explicar');
  assert.match(String(detalleSemaforo(de('enfermedades', 'dengue'))), /falta un dato[^]*No quiere decir que esté bien/);
});

test('el mapa de una fórmula se llama como lo que muestran sus lugares, y no como la cuenta', () => {
  const con = filas(SEMANAL('PE', ONCE), SEMANAL('20', ONCE)), de = (formula, mas) => loDelMapa(calcula(F(formula, 'dengue-se', { limite: 50, ...mas }), con));
  assert.deepEqual([de('crece'), de('contar'), loDelMapa({ que: 'de siempre' })], ['casos de dengue en una semana', 'departamento con 50 o más casos de dengue en una semana', 'de siempre']);
});

test('``ya`` nombra un número de siempre de su mismo tema, y con todos los cortes puestos nada se cae', () => {
  const con = filas(ind('luz-cortes', 'PE', 'transporte', { valor: 8 })), temas = cincoTemas(con), mal = MEDIDAS.filter((m) => m.ya && !temas.find((t) => t.id === m.tema).numeros.some((x) => x.id === m.ya)).map((m) => [m.id, m.ya]);
  assert.deepEqual(mal, []);
  assert.ok(conSemaforo(temas, con, CORTES).every((t) => t.numeros.every((x) => x.semaforo === null)), 'sin datos no hay color');
});

test('una fórmula nueva toma un nombre que nadie usa ni usó, y una guardada que ya no se entiende no se lleva a las buenas', () => {
  const buena = (id) => ({ id, formula: 'contar', medida: 'dengue-se', donde: [], op: 'min', limite: 50 }), con = (formulas, numeros = {}) => revisa({ v: 1, orden: {}, plegadas: [], ocultos: {}, diseno: 'temas', numeros, formulas });
  const salen = ['f7', 'f7', 'f8'], nueva = conFormula(con([buena('f7')]), buena('f0'), () => salen.shift());
  assert.deepEqual([nueva.id, nueva.pref.formulas.map((f) => f.id)], ['f8', ['f7', 'f8']], 'si el nombre ya está, busca otro');
  const solas = Array.from({ length: 200 }, () => conFormula(con([]), buena('f0')).id);
  assert.deepEqual([new Set(solas).size, solas.every((id) => con([buena(id)]).formulas.length === 1)], [200, true], 'y todos se pueden volver a leer');
  assert.equal(conFormula(con(Array.from({ length: CUANTAS }, (_, k) => buena(`f${k + 1}`))), buena('f0')).id, '');
  assert.deepEqual(con([...Array(CUANTAS).fill({ id: 'f1' }), buena('f13')]).formulas.map((f) => f.id), ['f13']);
  assert.ok(seVeDeSiempre({ ...DE_SIEMPRE, numeros: con([], { foo: ['agua'] }).numeros }), 'un tema que no existe no hace personal la vista');
});

// --- Lo que halló la primera ronda de revisión externa --------------------------------------------------------------------------

const camasDe = (familia, codigo, valor, denominador, mas) => ind(familia, codigo, 'salud', { valor, denominador, unidad: 'camas', ...mas });
const temaCon = (con, id, numeros) => conNumeros(conSemaforo(cincoTemas(con), con), con, { numeros: numeros ? { [id]: numeros } : {}, formulas: [] }).find((t) => t.id === id);

test('el color de un tema no depende de qué números eligió cada quien, y un rojo que nadie eligió se nombra en la tarjeta', () => {
  const con = filas(camasDe('camas-disponibles', 'PE', 5000, 50000), camasDe('camas-uci-disponibles', 'PE', 20, 1000), camasDe('camas-uviclin-libres', 'PE', 1, 100));
  const vistas = [null, ['medicinas'], ['camas-uci-ocupacion'], ['camas-ocupacion', 'camas-uci-ocupacion', 'camas-uviclin-ocupacion']].map((n) => temaCon(con, 'sanitario', n));
  assert.deepEqual(vistas.map((t) => [t.color.palabra, t.color.mandan.length, t.color.cuentan.length]), Array(4).fill(['Rojo', vistas[0].color.mandan.length, vistas[0].color.cuentan.length]));
  for (const t of vistas) {
    const ids = [...t.numeros, ...t.despues].map((x) => x.id);
    assert.equal(new Set(ids).size, ids.length, 'ninguno sale dos veces');
    for (const id of ['camas-ocupacion', 'camas-uci-ocupacion', 'camas-uviclin-ocupacion']) assert.ok(ids.includes(id), id);
  }
  assert.match(String(tarjeta(vistas[1], AHORA)), /UCI ocupada/);
});

test('lo que tiene corte y no llegó falta, haya venido sin dato o no haya venido', () => {
  const falta = (...l) => temaCon(filas(camasDe('camas-disponibles', 'PE', 20000, 50000), ...l), 'sanitario').color.falta.filter((x) => /intensivos ocupadas/.test(x)).length;
  assert.deepEqual([falta(), falta(camasDe('camas-uci-disponibles', 'PE', null, null, { estado: 'sin_dato' }))], [1, 1]);
  const con = filas(camasDe('camas-disponibles', 'PE', 20000, 50000), camasDe('camas-uviclin-libres', 'PE', 60, 100), camasDe('camas-dengue-ocupadas', 'PE', 5, null), PE('medicinas', 'medicinas', { valor: 1 }));
  assert.equal(temaCon(con, 'sanitario').color.palabra, 'Incompleto', 'todo en calma y sin la fila de cuidados intensivos no es verde');
});

test('si no llegó el total del país, o está vencido, un departamento en rojo se sigue viendo en su tarjeta', () => {
  const uci = (codigo, libres, camas, mas) => camasDe('camas-uci-disponibles', codigo, libres, camas, mas), sube = (codigo) => SEMANAL(codigo, [100, 100, 100, 100, 100, 100, 100, 300, 300]);
  const tarjetaDe = (id, ...l) => { const t = temaCon(filas(...l), id); return [String(tarjeta(t, AHORA)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '), t.color.palabra]; };
  const [dengue, color] = tarjetaDe('enfermedades', sube('20'), deGente('20', 1e5), SEMANAL('24', Array(9).fill(100))), [uciSola] = tarjetaDe('sanitario', uci('20', 1, 100)), [vencida] = tarjetaDe('sanitario', uci('PE', 500, 1000, { estado: 'atrasado' }), uci('20', 1, 100));
  assert.match(dengue, /s\/d casos de dengue [^i]*?No llegó su fuente En rojo: 1 dep\./);
  assert.equal(color, 'Incompleto', 'un departamento no le pone color al país');
  for (const dice of [uciSola, vencida]) assert.match(dice, /En rojo: UCI ocupada, 1 dep\./);
  assert.doesNotMatch(tarjetaDe('sanitario', uci('20', 60, 100))[0], /En rojo|UCI/, 'sin ninguno en rojo no se nombra');
  assert.doesNotMatch(tarjetaDe('sanitario', uci('20', 1, 100, { estado: 'atrasado' }))[0], /En rojo/, 'el dato vencido de un departamento tampoco pinta');
});

test('elegir números no quita del tema lo que ya se veía al abrirlo', () => {
  const con = filas(SEMANAL('PE', ONCE)), ids = (t) => [...t.numeros, ...t.despues].map((x) => x.id), antes = ids(temaCon(con, 'enfermedades')), ahora = ids(temaCon(con, 'enfermedades', ['dengue-casos']));
  assert.ok(antes.includes('respiratorias'));
  assert.deepEqual(antes.filter((id) => !ahora.includes(id)), []);
  const RESP = { serie: { desde: '2026-11-01', dias: 7, valores: [140, 170, 260, 260], incompletos: 0 }, valor: 260 }, dos = filas(PE('respiratorias-se', 'enfermedades', RESP)), mandan = (n) => { const { color } = temaCon(dos, 'enfermedades', n); return [color.mandan.length, color.cuentan.length]; };
  assert.deepEqual(mandan(), [1, 1]);
  assert.deepEqual(mandan(['respiratorias-se']), mandan(), 'elegir el mismo dato con otro nombre no lo cuenta dos veces');
});

test('más camas libres que camas es un dato mal escrito: no da un porcentaje ni un verde', () => {
  const x = (valor, denominador) => { const con = filas(camasDe('camas-disponibles', 'PE', valor, denominador)), y = listo(medidaDe('camas-ocupacion'), con); return [y.grande, semaforoDe(y, con)?.color ?? null]; };
  assert.deepEqual([x(2, 1), x(5, 0), x(-1, 10)], [['s/d', null], ['s/d', null], ['s/d', null]]);
  assert.deepEqual([x(0, 10)[0], x(10, 10)[0]], ['100 %', '0 %']);
  const libres = (valor, denominador) => { const con = filas(camasDe('camas-disponibles', 'PE', valor, denominador), camasDe('camas-disponibles', '13', valor, denominador)); return [cincoTemas(con).find((t) => t.id === 'sanitario').numeros.find((n) => n.id === 'camas').grande, calcula(F('total', 'camas-disponibles', { donde: ['13'] }), con).grande]; };
  assert.deepEqual([libres(112, 98), libres(-2, 98), libres(90, 98), libres(90, null)], [['s/d', 's/d'], ['s/d', 's/d'], ['90', '90'], ['90', '90']], 'tampoco se ve como camas libres ni se suma');
});

test('una fórmula cuenta con la misma cifra que se ve y que mira el semáforo', () => {
  const cuantos = (libres, op = 'min', limite = 90) => calcula(F('contar', 'camas-ocupacion', { op, limite }), filas(camasDe('camas-disponibles', '20', libres, 10000))).valor;
  assert.deepEqual([1006, 1005, 1000].map((l) => cuantos(l)), [0, 1, 1], '89,94 no llega; 89,95 se lee 90');
  assert.deepEqual([cuantos(1005, 'max', 89.9), cuantos(1006, 'max', 89.9)], [0, 1], '89,94 se lee 89,9');
  const crecen = (v) => calcula(F('crecen', 'dengue-se', { limite: 50 }), filas(SEMANAL('PE', [1e4, 1e4, 1e4, 1e4]), SEMANAL('20', [5000, 5000, ...v]))).valor;
  assert.deepEqual([crecen([7000, 7996]), crecen([7000, 7990])], [1, 0], '49,96 % se lee 50 %; 49,9 % no');
});

test('una suma con lugares de menos de 5 personas dice entre qué cifras puede estar', () => {
  const POCOS = { valor: null, motivo: 'Menos de 5 personas: la fuente no da el número' }, suma2 = (...l) => dice(F('total', 'dengue-se', { donde: ['20', '24', '25'].slice(0, l.length) }), ...l);
  assert.match(suma2(SEMANAL('20', [100]), SEMANAL('24', [3], POCOS))[1], /más 0 a 4 en L24: menos de 5/);
  assert.match(suma2(SEMANAL('20', [100]), SEMANAL('24', [3], POCOS), SEMANAL('25', [3], POCOS))[1], /más 0 a 8 en 2 lugares/);
});

test('que la última semana tenga menos de 5 no impide comparar las semanas completas', () => {
  const POCOS = { valor: null, motivo: 'Menos de 5 personas: la fuente no da el número' }, v = [100, 100, 100, 100, 100, 150, 150, null, null];
  const con = [SEMANAL('PE', v.map((x) => x ?? 1), {}, 2), SEMANAL('20', v, POCOS, 2)];
  assert.equal(dice(F('crece', 'dengue-se', { donde: ['20'] }), ...con)[0], '+50 %');
  assert.equal(dice(F('total', 'dengue-se', { donde: ['20'] }), ...con)[0], 's/d', 'lo de esta semana sigue sin saberse');
  const pais = SEMANAL('PE', [87, 91, 108, 109, null], POCOS, 1);
  assert.deepEqual([dice(F('crece', 'dengue-se', {}), pais)[0], dice(F('tasa', 'dengue-se', {}), pais)[0]], ['+21,9 %', 's/d'], 'en el país vale lo mismo');
});

test('cuánto creció dice hasta qué día, que no es el de la semana del renglón, y no se afirma un cambio con pocos casos', () => {
  const de = (valores) => { const con = filas(SEMANAL('PE', valores, { serie: { desde: '2026-11-01', dias: 7, valores, incompletos: 1 } })), x = cincoTemas(con)[0].numeros.find((y) => y.id === 'dengue'); return ritmoDe({ ...x, cambio: null }, con, [{ ...CORTE, minimo: 30 }]); };
  assert.deepEqual(de([100, 100, 100, 100, 200, 200, 50]), { velocidad: 'subió 100 % vs. 2 sem. antes, al 12 dic', acumulado: '1 nov–19 dic; parcial' });
  assert.equal(de([100, 100, 100, 100, 100, 100, 50]).velocidad, 'sin cambio vs. 2 sem. antes, al 12 dic');
  assert.equal(de([10, 10, 10, 10, 20, 20, 50]).velocidad, '', 'antes hubo 20: el semáforo tampoco dice que creció');
});

test('un cambio que se redondea no parece cruzar un corte que no cruza', () => {
  const corte = [{ medida: 'dengue-se', estado: 'propuesta', porque: 'x', minimo: 100, rojo: [[{ mira: 'crece-2', desde: 25 }]], ambar: [[{ mira: 'crece-2', desde: 10 }]] }];
  const de = (ahora) => { const t = conSemaforo(cincoTemas(filas(SEMANAL('PE', [500, 500, ahora, ahora]))), filas(SEMANAL('PE', [500, 500, ahora, ahora])), corte).find((x) => x.id === 'enfermedades').numeros.find((x) => x.id === 'dengue'); return [t.semaforo.color, t.velocidad]; };
  assert.deepEqual([623, 625, 650].map(de), [['ambar', 'subió 24,6 % vs. 2 sem. antes, al 7 nov'], ['rojo', 'subió 25 % vs. 2 sem. antes, al 7 nov'], ['rojo', 'subió 30 % vs. 2 sem. antes, al 7 nov']]);
  const con = (v, mas) => { const f = filas(SEMANAL('PE', v)), c = [{ ...corte[0], ...mas }], x = conSemaforo(cincoTemas(f), f, c)[0].numeros.find((y) => y.id === 'dengue'); return [x.semaforo.color, Boolean(x.semaforo.mejora), x.velocidad.split(' vs')[0]]; };
  assert.deepEqual(con([5000, 5000, 6248, 6248], {}), ['rojo', false, 'subió 25 %'], '24,96 se lee 25,0: es rojo, y así se escribe');
  const baja = { mejora: [[{ mira: 'crece-2', hasta: -20 }]] };
  assert.deepEqual([con([220, 280, 198, 204], baja), con([250, 250, 200, 200], baja)], [['verde', false, 'bajó 19,6 %'], ['verde', true, 'bajó 20 %']], 'una baja tampoco parece llegar a un corte que no llegó');
});

test('un ámbar que ya se cumple se dice aunque falte saber si es rojo, y su tema también lo dice', () => {
  const serie = { desde: '2026-12-01', dias: 1, valores: Array(27).fill(60), incompletos: 0 }, t = temaCon(filas(PE('agua-cortes', 'agua', { valor: 60, serie })), 'servicios'), agua = t.numeros.find((x) => x.id === 'agua').semaforo;
  assert.deepEqual([agua.color, agua.parcial], ['ambar', true]);
  assert.match(lineasDe(agua)[0][1], /podría ser rojo$/);
  assert.deepEqual([t.color.parcial, t.color.cuentan.find((x) => x.id === 'agua').parcial], [true, true]);
  assert.equal(nivelTema([{ id: 'a', titulo: 'a', corto: 'a', rango: 2, oficial: false, motivo: '', dice: '', corte: '', hora: null, quien: '', parcial: true }], { rango: null, chip: 'conteo', palabra: 'Conteo' }).parcial, true, 'por sí solo, sin que falte ningún otro');
});

test('pasado un año, lo que suma la temporada se calla en vez de juntar dos', async () => {
  const { desdeInicio } = await trae('serie.js');
  const de = (n) => desdeInicio({ desde: '2026-11-01', dias: 7, valores: Array(n).fill(10), incompletos: 0 });
  assert.deepEqual([de(52).valor, de(53).falta], [520, 'Ya empezó otra temporada y no se actualizó desde cuándo sumar']);
});

test('un 1 va con su nombre en singular, en cada número de siempre', () => {
  const con = filas(PE('agua-cortes', 'agua', { valor: 1 }), PE('vias', 'transporte', { valor: 1 })), dice = (id) => String(tarjeta(cincoTemas(con).find((t) => t.id === id), AHORA)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  assert.match(dice('servicios'), / 1 corte de agua /);
  assert.match(dice('servicios'), / 1 tramo de vía cerrado /);
  assert.doesNotMatch(dice('servicios'), / 1 (cortes|tramos|vías)/);
});

test('los botones de color se distinguen por su tema, y seis precios que faltan se dicen de una vez', () => {
  const temas = conSemaforo(cincoTemas(filas()), filas()), nombre = (t) => /data-explica="tema:.*?<\/button>/.exec(String(tarjeta(t, AHORA)))[0].replace(/^[^>]*>|<[^>]+>/g, '');
  assert.equal(new Set(temas.map(nombre)).size, 5);
  const falta = Object.fromEntries(explicaTema(temas.find((t) => t.id === 'servicios'), AHORA).lineas)['Falta el dato, y no cuenta como verde'];
  assert.match(falta, /precios al por mayor de 6 alimentos en Lima/);
  assert.doesNotMatch(falta, /cebolla|limón/);
});

test('con departamentos: lo que ya los cuenta no se reparte, y lo que no se publica por lugar no dice «ninguno»', () => {
  const con = filas(PE('agua-cortes', 'agua', { valor: 14 }), ind('agua-cortes', '20', 'agua', { valor: 9 }), ind('agua-cortes', '24', 'agua', { valor: 5 }), PE('leptospirosis-casos', 'salud', { valor: 21214 }));
  const cuenta = (limite) => calcula(F('contar', 'agua-cortes', { op: 'min', limite }), con);
  assert.match(cuenta(1).que, /^departamentos /);
  assert.equal(desglosa(cuenta(1), con).callado, true);
  assert.match(cuenta(9).que, /^departamento /);
  assert.equal(desglosa(cuenta(9), con).callado, true);
  const lepto = cincoTemas(con).find((t) => t.id === 'enfermedades'), ve = String(tarjeta(lepto, AHORA, { filas: con }));
  assert.match(ve, /No se publica por departamento/);
  assert.doesNotMatch(ve, /Ningún departamento/);
});

test('los precios en rojo que nadie eligió se nombran todos, en un solo renglón', () => {
  const serie = (n) => ({ desde: '2026-11-09', dias: 1, valores: [...Array(28).fill(1), ...Array(28).fill(n)], incompletos: 0, haceUnAno: Array(56).fill(1) });
  const con = filas(...['papa', 'cebolla', 'limon', 'tomate', 'zanahoria', 'pollo'].map((id) => ind(`precio-${id}`, '15', 'alimentos', { valor: 2, serie: serie(2) }))), t = temaCon(con, 'servicios', ['transporte']);
  assert.equal(t.color.mandan.length, 6);
  const ve = (x) => String(tarjeta(x, AHORA)).replace(/<[^>]+>/g, ' ');
  assert.match(ve(t), /En rojo:\s+precios de papa, cebolla, limón, tomate, zanahoria y pollo\s/);
  const otros = ['a', 'b', 'c'].map((que) => ({ ...t.despues.find((x) => x.semaforo?.color === 'rojo'), que }));
  assert.match(ve({ ...t, despues: [...otros, ...t.despues] }), /En rojo:\s+precios de papa, .* y pollo; a; b y 1 más/, 'con otros tres en rojo, el grupo no se esconde');
});

test('sin dato no se responde si ya pasa', () => {
  const lineas = (x) => explicaElegido(x, AHORA).lineas.map(([que]) => que);
  assert.equal(lineas(calcula(F('contar', 'agua-cortes', { op: 'min', limite: 1 }), filas())).includes('¿Ya pasa?'), false);
  assert.equal(lineas(calcula(F('contar', 'agua-cortes', { op: 'min', limite: 1 }), filas(PE('agua-cortes', 'agua', { valor: 7 }), ind('agua-cortes', '20', 'agua', { valor: 7 })))).includes('¿Ya pasa?'), true);
});

test('la explicación del semáforo dice quién dio el dato y hasta qué día llega, en hora de Lima', () => {
  const con = filas(camasDe('camas-uci-disponibles', 'PE', 20, 1000, { datosHasta: '2027-01-04T04:59:59Z' }));
  assert.deepEqual(lineasDe(semaforoDe(listo(medidaDe('camas-uci-ocupacion'), con), con)).find(([t]) => t === 'Dato'), ['Dato', 'Una, hasta el 3 ene.']);
});

test('cada número puesto tiene su botón «Quitar» con su nombre, el lugar vacío no, y el único que queda no se ofrece', () => {
  const con = filas(PE('dengue-casos', 'salud', { valor: 9 })), [tema] = cincoTemas(con).filter((t) => t.id === 'enfermedades');
  const botones = (ids) => [...grupoNumeros([tema], { filas: con, pref: { ...DE_SIEMPRE, numeros: { enfermedades: ids } }, borrador: null, ahora: AHORA }).toString().matchAll(/<button[^>]*data-saca="([^"]+)"[^>]*>/g)].map(([b, id]) => [id, /aria-label="Quitar: [^"]{5,}"/.test(b), b.includes('aria-disabled="true"')]);
  const [a, b] = tema.numeros.map((x) => x.id);
  assert.deepEqual(botones([a, b]), [[`enfermedades:${a}`, true, false], [`enfermedades:${b}`, true, false]]);
  assert.deepEqual(botones([b]), [[`enfermedades:${b}`, true, true]]);
});

test('un cambio se hace sobre el número que la persona vio, aunque otra pestaña haya corrido los demás', () => {
  assert.deepEqual(enSuLugar(['b', 'c', 'd'], 'b', 'x'), ['x', 'c', 'd']);
  assert.deepEqual(enSuLugar(['b', 'c', 'd'], 'c', ''), ['b', 'd']);
  assert.deepEqual(enSuLugar(['b', 'c'], undefined, 'x'), ['b', 'c', 'x']);
  assert.deepEqual(enSuLugar(['a', 'b', 'c', 'd', 'e'], 'e', 'x', 5), ['a', 'b', 'c', 'd', 'x'], 'Servicios trae cinco: cambiar el último no lo borra');
  assert.deepEqual([enSuLugar(['b'], 'a', 'x'), enSuLugar(['b', 'c'], 'b', 'c'), enSuLugar(['a', 'b', 'c', 'd', 'e', 'f'], undefined, 'x')], [null, null, null]);
  assert.deepEqual(enSuLugar(['a', 'b', 'c', 'd'], undefined, 'x'), ['a', 'b', 'c', 'd', 'x'], 'un quinto cabe');
});

test('sumar departamentos avisa que puede no dar el total del país, y las demás fórmulas no lo dicen', () => {
  const avisa = (f) => explicaElegido(calcula(f, filas(ind('conflictos', '20', 'conflictos', { valor: 7 }))), AHORA).lineas.find(([que]) => que === 'Tenga en cuenta')?.[1];
  assert.match(avisa(F('total', 'conflictos', { donde: ['20'] })) || '', /puede no coincidir con el total del país.*dos departamentos/);
  assert.equal(avisa(F('maximo', 'conflictos')), undefined);
});

test('sin departamentos con desaparecidos, dice qué pasó en el país y no el motivo de otra fila', () => {
  const otra = ind('otra-cifra', 'PE', 'impacto', { valor: null, estado: 'sin_dato', motivo: 'Sin cifra al día' });
  const de = (valor, f = {}) => calcula(F('contar', 'desaparecidos-lluvias', { op: 'min', limite: 1, ...f }), filas(ind('desaparecidos-lluvias', 'PE', 'impacto', { valor }), otra)).motivo;
  assert.equal(de(0), 'Ningún reporte leído los nombra');
  assert.match(de(3), /solo da el total del país/);
  assert.equal(de(null), 'Sin cifra al día', 'sin el total del país, se dice el motivo que haya');
});
