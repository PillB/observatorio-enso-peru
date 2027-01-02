// Dos vistas del mismo dato no pueden dar a entender dos cosas. Cada caso salió de comparar, el 30 de diciembre de 2026, lo que se dibujaba con
// los datos de los que salía. Lo esperado se escribe a mano aquí: ninguna prueba lo pide a la función que mira.
// Sin navegador: node --test python/tests/js/tablero-numeros-iguales.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const trae = (f) => import(new URL(f, JS));
const { leeCapas } = await trae('capas.js');
const { dicho, leyendaMapa, mapaDetalle } = await trae('mapa.js');
const { corridaDe, senales, zonas } = await trae('modelo2.js');
const { cambio, giro, mismoDia } = await trae('cifras.js');
const { desdeAntes } = await trae('temas.js');
const { leeLoQueViene, temasPrevistos } = await trae('porvenir.js');
const { detalleTabla, detalleVerificacion, detalleZona } = await trae('pantalla2.js');
const { tablaLugares } = await trae('temas-vista.js');
const { detalleDimension } = await trae('pantalla1.js');
const { reune } = await trae('indicadores.js');
const { DEP_NAMES } = await import(new URL('../lib/departamentos.js', JS));

const AHORA = Date.parse('2026-12-30T21:30:00Z'); // miércoles 30, 16:30 en Lima
const limpio = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const lugar = (codigo) => (codigo === 'PE' ? { nivel: 'nacional', codigo, nombre: 'Perú' } : { nivel: codigo.length === 2 ? 'departamento' : 'distrito', codigo, nombre: DEP_NAMES[codigo] || codigo });
const ind = (familia, codigo, dimension, mas = {}) => ({ id: `${familia}:${codigo}`, familia, dimension, nombre: familia, unidad: 'distritos', fuente: 'x', institucion: 'SENAMHI', clase: 'aviso', ambito: lugar(codigo),
  valor: null, denominador: null, rango: null, nivel: null, estado: 'vigente', motivo: null, anterior: null, datosHasta: '2026-12-30T21:00:00Z', ...mas });
const fila = (id, lista) => ({ id, titulo: id, lista, antiguos: [] });

// --- Lo que viene ------------------------------------------------------------------------------------------------------

const rio = (codigo, dia, rango) => ({ fuente: 'senamhi-sonics', clase: 'modelo_oficial', peligro: 'inundacion_fluvial', dia, ambito: lugar(codigo), nivel: { rango }, probabilidades: [] });
const expuesto = (que, dia, cantidad, total) => ({ ambito: lugar('20'), dia, que, cantidad, total, nivelMinimo: 3, fuente: 'senamhi-sonics' });
const CORRIDA = { fuente: 'senamhi-sonics', corrida: '2026-12-29T05:00:00Z', estado: 'ok' };
const DIAS = ['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02', '2027-01-03', '2027-01-04'];
/** Los km de Piura, día por día, como los dio el SENAMHI ese día. */
const KM = [701, 700, 698, 705, 1190, 1196], SALUD = [310, 320, 330, 340, 709, 640];
const doc = (mas = {}) => ({ generadoEn: '2026-12-30T21:00:00Z', corridas: [CORRIDA], verificacion: [],
  pronosticos: DIAS.flatMap((d) => Object.keys(DEP_NAMES).map((c) => rio(c, d, c === '20' ? 3 : 0))),
  expuestos: DIAS.flatMap((d, k) => [expuesto('km_vias', d, KM[k], 1783), expuesto('establecimientos_salud', d, SALUD[k], 709)]), ...mas });
const docs = (p) => ({ externo: { indicadores: [], fuentes: [] }, interno: null, prospectiva: p });

test('la corrida que el SENAMHI empieza ayer, como siempre, no es vieja a la tarde; la de anteayer sí', () => {
  const vieja = (iso) => corridaDe(doc({ generadoEn: iso }), 'senamhi-sonics', Date.parse(iso)).vieja;
  assert.deepEqual([vieja('2026-12-30T12:00:00Z'), vieja('2026-12-30T21:30:00Z'), vieja('2026-12-31T04:59:00Z'), vieja('2026-12-31T05:01:00Z')], [false, false, false, true]);
  const lluvia = { ...CORRIDA, fuente: 'ecmwf-ens' };
  assert.equal(corridaDe(doc({ corridas: [lluvia] }), 'ecmwf-ens', AHORA).vieja, true, 'el ECMWF sale cada doce horas: 40 horas ya son muchas');
  assert.equal(corridaDe(doc({ corridas: [{ ...CORRIDA, fuente: 'senamhi-silvia' }] }), 'senamhi-silvia', AHORA).vieja, true, 'el de deslizamientos empieza hoy, no ayer');
  assert.equal(corridaDe(doc({ corridas: [{ ...CORRIDA, estado: 'atrasado' }] }), 'senamhi-sonics', AHORA).vieja, true, 'si el robot la da por atrasada, lo es');
});

test('lo expuesto de un departamento lleva el día de cada cifra: las más altas no eran de hoy', () => {
  const [z] = zonas(docs(doc()), AHORA).filter((x) => x.codigo === '20');
  assert.equal(z.expuesto, 'Junto a ríos en rojo: 709 de 709 centros de salud el dom 3 y 1196 de 1783 km de vía el lun 4');
  const [hoy] = zonas(docs(doc({ expuestos: [expuesto('km_vias', DIAS[0], 701, 1783), expuesto('establecimientos_salud', DIAS[0], 310, 709)] })), AHORA).filter((x) => x.codigo === '20');
  assert.equal(hoy.expuesto, 'Junto a ríos en rojo, hoy: 310 de 709 centros de salud y 701 de 1783 km de vía');
});

test('«el peor día» es el peor de todos los que trae el modelo; si es más lejos, se dice cuál y cuánto', () => {
  const dice = (expuestos) => temasPrevistos(leeLoQueViene(docs(doc({ expuestos })), null, AHORA)).flatMap((t) => t.numeros).find((x) => x.id === 'km-vias');
  const lejos = dice(doc().expuestos);
  assert.deepEqual([lejos.grande, /el sáb 2; el lun 4 sube a 1196/.test(lejos.extra), /peor día/.test(lejos.extra)], ['705', true, false]);
  const cerca = dice(doc().expuestos.filter((x) => x.dia <= '2027-01-02'));
  assert.match(cerca.extra, /el sáb 2, el peor día/);
});

test('los días 8 a 14 del pronóstico van con su fecha, que no es del 8 al 14 de enero', () => {
  const dias = [{ dia: '2026-12-30', en: 0 }], z = { nombre: 'Piura', dias: [], semana: { rango: '5 a 20 %', palabra: 'Poco probable' } };
  for (const t of [detalleTabla([], dias), detalleZona(z, dias)].map(limpio)) assert.ok(/7–13 ene/.test(t) && !/8 al 14|Días 8 a 14/.test(t), t);
  const deAyer = { ...z, lejos: [{ dia: '2027-01-12' }, { dia: '2027-01-07' }] };
  assert.match(limpio(detalleZona(deAyer, dias)), /7–12 ene/, 'con la corrida de ayer el último día no está, y no se nombra');
});

test('la explicación del color separa los ríos de los deslizamientos: solo en estos cuenta una de cada diez cuencas', () => {
  const t = limpio(detalleVerificacion([]));
  assert.match(t, /En deslizamientos, .*una de cada diez de sus cuencas\. En ríos, .*con uno solo en rojo, todo el departamento va en rojo/);
});

test('el total de distritos en aviso de quebradas dice cuántos están en rojo: el total también cuenta los amarillos', () => {
  const uno = (codigo, rango) => ({ ...ind('aviso-quebradas', codigo, 'quebradas', { nivel: { rango } }) });
  const total = ind('quebradas-distritos', 'PE', 'quebradas', { valor: 3, nivel: { rango: 3 }, nombre: 'Distritos en aviso de activación de quebradas' });
  const d = { externo: { generadoEn: '2026-12-30T21:00:00Z', fuentes: [{ id: 'x', institucion: 'SENAMHI', clase: 'aviso', estado: 'ok', url: 'https://www.senamhi.gob.pe/', maxAtrasoHoras: 24, datosHasta: '2026-12-30T21:00:00Z' }], indicadores: [total, uno('200101', 3), uno('200104', 3), uno('200105', 1)] }, interno: null, prospectiva: null };
  assert.ok(senales(d, AHORA).some((s) => /3 distritos, 2 en rojo/.test(s.texto)), JSON.stringify(senales(d, AHORA).map((s) => s.texto)));
});

// --- Cómo amaneció --------------------------------------------------------------------------------------------------------

test('ninguna cifra de «Respiratorias» pasa del tramo en que se pinta su departamento', () => {
  const suya = (codigo, valor) => ind('respiratorias-razon', codigo, 'salud', { clase: 'reporte', valor });
  const { deptos } = leeCapas([fila('salud', [suya('10', 9960), suya('16', 10000)])]).respiratorias;
  assert.deepEqual([deptos.get('10').tramo, deptos.get('16').tramo], [2, 3], 'de 80 a 100, y de 100 a 120');
  assert.match(deptos.get('10').dice, /^99 episodios/);
  assert.match(deptos.get('16').dice, /^100 episodios/);
});

test('un departamento con un corte sin nivel no dice «sin aviso», y la leyenda no lo llama «sin reporte»', () => {
  assert.equal(dicho('Cusco', { rango: 0, dice: '1 corte' }), 'Cusco: 1 corte');
  assert.equal(dicho('Tacna', { rango: 0, dice: '' }), 'Tacna: sin aviso');
  const leyenda = (niveles) => limpio(leyendaMapa({ id: 'agua', titulo: 'Agua', niveles }));
  assert.ok(/Sin alerta/.test(leyenda('propio')) && !/Sin reporte/.test(leyenda('propio')));
  assert.match(leyenda('oficial'), /Sin aviso/);
});

test('en la tabla de lugares, las camas de un departamento no quedan tapadas por una nota sobre medicinas', () => {
  const camas = ind('camas-disponibles', '15', 'salud', { clase: 'reporte', valor: 20, denominador: 100 }), nota = ind('medicina-falta', '15', 'medicinas', { clase: 'evento', id: 'medicina-falta:15' });
  const calma = fila('lluvia', Object.keys(DEP_NAMES).map((c) => ind('aviso-lluvia', c, 'lluvia', { rango: 0 })));
  const capas = leeCapas([calma, fila('salud', [camas]), fila('medicinas', [nota])]);
  const lima = String(tablaLugares(capas)).split('<tr>').find((x) => x.includes('data-lugar="15"'));
  assert.match(limpio(lima), /Camas ocupadas 80/);
  const sola = String(tablaLugares(leeCapas([calma, fila('medicinas', [nota])]))).split('<tr>').find((x) => x.includes('data-lugar="15"'));
  assert.match(limpio(sola), /1 nota/, 'si es lo único que hay, sigue ahí');
});

test('si el total de quebradas pasa de los distritos que llegaron con nombre, los demás van como «sin dato» y no en calma', () => {
  const total = (valor) => ind('quebradas-distritos', '10', 'quebradas', { valor, rango: 3, denominador: 84 }), uno = ind('aviso-quebradas', '100101', 'quebradas', { rango: 3 });
  const origen = ind('aviso-quebradas-origen', '100199', 'quebradas', { rango: 3 }); // no está en el total: con él, a Huánuco no parecía faltarle ninguno
  const lluvia = Object.keys(DEP_NAMES).map((c) => ind('aviso-lluvia', c, 'lluvia', { rango: 0 })), rios = Object.keys(DEP_NAMES).map((c) => ind('rio-umbral', c, 'rios', { rango: 0, valor: 0 }));
  const capas = (valor) => leeCapas([fila('quebradas', [total(valor), uno, origen]), fila('lluvia', lluvia), fila('rios', rios)]), pais = { width: 1, height: 1, departments: [] };
  const clase = (capa) => /<path d="OTRO" class="([\w-]+)/.exec(String(mapaDetalle(capa, pais, { 10: { 100101: 'ROJO', 100108: 'OTRO' } })))[1];
  assert.deepEqual([clase(capas(1).quebradas), clase(capas(2).quebradas), clase(capas(2).grave)], ['tb-z0', 'tb-zsd', 'tb-zsd']);
  const gente = (k) => capas(k)['quebradas-gente'].deptos.get('10').dice;
  assert.deepEqual([/^al menos \d+ % de su gente/.test(gente(2)), /^\d+ % de su gente/.test(gente(1))], [true, true], 'la gente que alcanza es un mínimo');
});

test('lo plegado cuenta datos y no lugares: un lugar puede traer varios', () => {
  const lista = Array.from({ length: 60 }, (_, k) => ind(`medida-${k}`, '20', 'salud', { clase: 'reporte', rango: 3, nivel: { rango: 3 }, valor: k }));
  const t = limpio(detalleDimension({ id: 'salud', lista, texto: '' }, AHORA));
  assert.match(t, /Ver los otros \d+ datos:/);
  assert.doesNotMatch(t, /otros \d+ lugares/);
});

test('las camas libres se comparan por su parte del total: con menos hospitales informando, la cuenta baja sola', () => {
  // Miércoles 30: 3781 de 13873. Miércoles 23: 4469 de 15884. A mano: 27,25 % y 28,14 %.
  const camas = (valor, totales) => ({ familia: 'camas-disponibles', ambito: lugar('PE'), unidad: 'camas', valor, denominador: 13873, datosHasta: '2026-12-30T14:05:38Z', serie: { desde: '2026-12-22', dias: 1, valores: [4419, 4469], ...totales } });
  const g = giro(mismoDia(camas(3781, { totales: [16183, 15884] }), false), AHORA);
  assert.deepEqual([g.signo, g.dice], ['▼', 'Bajó 0,8 puntos, de 28,1 % a 27,3 %, frente al mismo día de la semana anterior: empeoró']);
  const sube = giro(mismoDia(camas(3955, { totales: [16183, 15884] }), false), AHORA);
  assert.deepEqual([sube.signo, sube.tono], ['▲', 'mejor'], '514 camas menos, y una parte mayor de las que hay');
  assert.equal(cambio(camas(3781, { totales: [16183, 15884] }), AHORA), '▼ 0,8 puntos desde hace una semana', 'en corto también dice puntos, y no 0,8 camas');
  assert.match(giro(mismoDia(camas(3781, {}), false), AHORA).dice, /^Bajó 688 frente/, 'sin el total de ese día no hay parte que comparar');
});

/** Los cortes de agua de una hora contra los de otra; las horas son las de la lectura, en UTC. */
const cortes = (hasta, antes, familia = 'agua-cortes') => ({ familia, ambito: lugar('PE'), unidad: 'cortes', valor: 25, datosHasta: hasta, anterior: { valor: 13, datosHasta: antes } });
const gira = (i, ahora = AHORA) => { const x = giro(desdeAntes(i), ahora); return [x.tono, x.dice]; };

test('los cortes de agua de la tarde no «empeoran» frente a los de la madrugada de ayer: dice a qué hora era lo otro', () => {
  assert.deepEqual(gira(cortes('2026-12-30T21:08:00Z', '2026-12-29T11:18:00Z')), ['igual', 'Subió 12 frente a ayer a las 06:18, a otra hora del día']);
  assert.deepEqual(gira(cortes('2026-12-30T12:00:00Z', '2026-12-29T11:18:00Z')), ['peor', 'Subió 12 frente a ayer: empeoró'], 'a la misma hora sí se compara');
});

test('pasada la medianoche, o con dos días de por medio, los cortes de agua a otra hora siguen sin «empeorar»', () => {
  const tarde = '2026-12-30T21:00:00Z', deAyer = '2026-12-29T11:18:00Z', deAntier = '2026-12-28T11:18:00Z', PASADA_MEDIANOCHE = Date.parse('2026-12-31T05:10:00Z');
  assert.deepEqual(gira(cortes(tarde, deAyer), PASADA_MEDIANOCHE), ['igual', 'Subió 12 frente al día anterior a las 06:18, a otra hora del día']);
  assert.deepEqual(gira(cortes(tarde, deAntier)), ['igual', 'Subió 12 frente a hace 2 días a las 06:18, a otra hora del día']);
  assert.deepEqual(gira(cortes(tarde, deAntier), PASADA_MEDIANOCHE), ['igual', 'Subió 12 frente a 2 días antes a las 06:18, a otra hora del día']);
  assert.deepEqual(gira(cortes('2026-12-30T12:00:00Z', deAyer), PASADA_MEDIANOCHE), ['peor', 'Subió 12 frente al día anterior: empeoró'], 'a la misma hora sí se compara, también después');
});

test('la regla de la otra hora vale para los imprevistos, y las 05:30 de hoy son la hora de las 06:18 de ayer', () => {
  assert.equal(gira(cortes('2026-12-30T21:08:00Z', '2026-12-29T11:18:00Z', 'agua-imprevistos'))[0], 'igual');
  assert.equal(gira(cortes('2026-12-30T10:30:00Z', '2026-12-29T11:18:00Z'))[0], 'peor', 'son 23 horas y 12 minutos: la misma hora del día');
  assert.equal(gira(cortes('2026-12-30T21:08:00Z', '2026-12-29T11:18:00Z', 'dengue-casos'))[0], 'peor', 'lo que no sube y baja cada día se compara siempre');
});

test('un cero leído de agua o de combustible dice qué no hay, y la capa de lluvia dice cuál de los dos productos lee', () => {
  const conteo = (familia, id, dimension) => leeCapas([fila(dimension, ['PE', '08'].map((c) => ind(familia, c, dimension, { clase: 'reporte', valor: 0, rango: 0 })))])[id].deptos.get('08');
  assert.equal(dicho('Cusco', conteo('agua-cortes', 'agua', 'agua')), 'Cusco: ningún corte en el registro de la SUNASS');
  assert.equal(dicho('Cusco', conteo('combustible', 'combustible', 'combustible')), 'Cusco: ninguna emergencia de suministro');
  const { explica } = leeCapas([fila('lluvia', Object.keys(DEP_NAMES).map((c) => ind('aviso-lluvia', c, 'lluvia', { rango: 0 })))]).lluvia;
  assert.match(explica, /pronóstico de lluvia de 24 horas va aparte, en el Boletín/);
});
