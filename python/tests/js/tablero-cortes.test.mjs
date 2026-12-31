// Los cortes de agua uno por uno: leer su texto, sumarlos por zona, y dibujar el mapa y el horario.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { ademas, corteDe, cortesDeAgua, momento } from '../../../public/assets/js/tablero/cortes.js';
import { caja, geografia, mapas, provincias, separa } from '../../../public/assets/js/tablero/cortes-geo.js';
import { afuera, alertasRojas } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';

const AHORA = Date.parse('2026-12-27T21:49:00Z'); // 16:49 en Lima
const CON_HORAS = { rojo: '42 horas seguidas', naranja: '7,5 horas seguidas', amarillo: '7 horas seguidas', verde: '3 horas seguidas' };
const nivel = (color, texto = CON_HORAS[color]) => (color ? { rango: null, texto, escala: 'equipo', original: color } : null);
const distrito = (codigo, nombre) => ({ nivel: 'distrito', codigo, nombre });
const base = { dimension: 'agua', unidad: 'conexiones', fuente: 'f', denominador: null, estado: 'vigente', motivo: null, anterior: null, enlace: null };
const corte = (id, ambito, valor, color, { desde = '2026-12-27T14:00:00Z', vuelve = '27/12 22:00', tipo = 'imprevista', causa = 'fuga en conexión', calle = '' } = {}) => ({
  ...base, id: `corte-${tipo === 'imprevista' ? 'imprevisto' : 'programado'}:${id}`, ambito, valor, nivel: nivel(color), datosHasta: desde,
  nombre: `Tipo: ${tipo}. Servicio: agua potable. Motivo: ${causa}. SEDAPAL, Comas. Reposición prevista: ${vuelve}${calle ? `. Dirección: ${calle}` : ''}`,
});
const cuenta = (codigo, valor, nombre = 'Perú') => ({ ...base, id: `agua-cortes:${codigo}`, unidad: 'cortes', nombre: 'Cortes de agua en curso', ambito: { nivel: codigo === 'PE' ? 'nacional' : 'departamento', codigo, nombre }, valor, nivel: null, datosHasta: '2026-12-27T21:01:00Z' });
const imprevistos = (codigo, valor, nombre = 'Perú') => ({ ...cuenta(codigo, valor, nombre), id: `agua-imprevistos:${codigo}` });
const docs = (...indicadores) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-27T21:48:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'SUNASS', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } });
const agua = (...l) => afuera(docs(...l), AHORA).find((f) => f.id === 'agua');

const ATE = corte('1', distrito('150103', 'Ate (Lima)'), 31823, 'rojo');
const MALA1 = corte('2', distrito('150509', 'Mala (Cañete, Lima)'), 671, 'rojo', { vuelve: '30/12 18:00', causa: 'falla de bomba o pozo' });
const MALA2 = corte('3', distrito('150509', 'Mala (Cañete, Lima)'), 546, 'rojo', { vuelve: '27/12 19:00', causa: 'falla de bomba o pozo' });
const MOLINA = corte('4', distrito('150114', 'La Molina (Lima)'), 3865, 'naranja');
const CRUZ = corte('5', distrito('240103', 'La Cruz (Tumbes)'), null, 'rojo');
/** Lo que está dentro del pliegue de los lugares en calma. */
const plegado = (dice) => /<details class="tb-resto tb-calma">.*?<\/details>/s.exec(dice)?.[0] ?? '';
const TODOS = [cuenta('PE', 5), cuenta('15', 4, 'Lima'), cuenta('20', 0, 'Piura'), imprevistos('PE', 5), imprevistos('15', 4, 'Lima'), ATE, MALA1, MALA2, MOLINA, CRUZ];

test('de un corte se leen causa, empresa, dirección y horas; el año se deduce, también al pasar a enero', () => {
  const c = corteDe({ ...corte('9', distrito('150504', 'Cerro Azul (Cañete, Lima)'), 301, 'rojo', { desde: '2026-12-11T17:00:00Z', vuelve: '11/01 18:00', causa: 'trabajos de mejoramiento/rehabilitación', calle: 'AV. X. 3. MZ B' }), familia: 'corte-imprevisto' });
  assert.deepEqual([c.distrito, c.dentro, c.causa, c.empresa, c.direccion, c.rango, c.seguidas], ['Cerro Azul', 'Cañete, Lima', 'trabajos de mejoramiento/rehabilitación', 'SEDAPAL, Comas', 'AV. X. 3. MZ B', 3, 42]);
  assert.equal(new Date(c.fin).toISOString(), '2027-01-11T23:00:00.000Z');
  assert.equal(corteDe({ ...ATE, familia: 'corte-imprevisto', nombre: 'Corte en Ate' }), null);
});

test('el texto que escribe el robot es el que se lee aquí', () => {
  const py = ['ext_sunass.py', 'ext_sunass_detalle.py'].map((f) => readFileSync(new URL(`../../enso/tablero/${f}`, import.meta.url), 'utf8')).join('');
  for (const trozo of ['Tipo: {', '. Servicio: ', '. Motivo: {', 'Empieza: {empieza:%d/%m %H:%M}. Reposición prevista: {vuelve:%d/%m %H:%M}', 'Reposición prevista: {fin:%d/%m %H:%M}', '. Dirección: {']) assert.ok(py.includes(trozo), trozo);
});

test('las cifras suman por zona, y dos cortes de un distrito van en una línea con la última hora de retorno', () => {
  const v = cortesDeAgua(agua(...TODOS).lista, AHORA);
  assert.deepEqual([v.curso.length, v.rojos, v.conexiones, v.sinCifra], [5, 4, 31823 + 671 + 546 + 3865, 1]);
  assert.equal(v.parcial, true);
  assert.deepEqual(v.zonas.map((z) => [z.nombre, z.cortes, z.conexiones]), [['Lima Metropolitana', 2, 35688], ['Cañete, Lima', 2, 1217], ['Tumbes', 1, null]]);
  const [mala] = v.zonas[1].lineas;
  assert.deepEqual([mala.cuantos, mala.conexiones, mala.causas, momento(mala.fin, AHORA)], [2, 1217, ['falla de bomba o pozo'], 'mié 30 18:00']);
});

test('un corte que pasó su hora prevista ya no se muestra en curso', () => {
  assert.deepEqual(cortesDeAgua(agua(...TODOS).lista, Date.parse('2026-12-28T00:30:00Z')).curso.map((c) => c.id).includes('corte-imprevisto:3'), false);
});

test('un corte sin distrito se cuenta y se dice', () => {
  const sin = corte('6', { nivel: 'departamento', codigo: '08', nombre: 'Cusco' }, null, null);
  const dice = detalleDimension(agua(...TODOS, sin), AHORA).toString();
  assert.match(dice, /1 todavía no tiene su distrito/);
  assert.match(dice, /Distrito por confirmar/);
});

test('la vista no repite «Perú» y pliega los departamentos en cero', () => {
  for (const pestana of ['resumen', 'mapa']) {
    const dice = detalleDimension(agua(...TODOS), AHORA, { pestana, geo: {} }).toString();
    assert.doesNotMatch(dice.replace(plegado(dice), ''), /Perú|Piura/);
    assert.match(dice, /5 cortes en curso dejan 36[.\s\u00a0\u202f]?905 conexiones o más/);
  }
});

test('sin el detalle de los cortes queda la tabla, también sin ceros ni «Perú»', () => {
  const dice = detalleDimension(agua(cuenta('PE', 4), cuenta('15', 4, 'Lima'), cuenta('20', 0, 'Piura')), AHORA).toString();
  assert.match(dice, /tb-tabla/);
  assert.match(dice, /Todo el país/);
  assert.doesNotMatch(dice, /Perú/);
  assert.match(plegado(dice), /<summary>1 lugar sin cortes ni alertas<.*Piura/s);
});

test('con la vista por zonas, los departamentos sin cortes van plegados debajo', () => {
  const dice = detalleDimension(agua(...TODOS, cuenta('01', 0, 'Amazonas')), AHORA).toString();
  assert.match(plegado(dice), /<summary>2 lugares sin cortes ni alertas<.*Amazonas.*Piura/s);
  assert.doesNotMatch(dice.replace(plegado(dice), ''), /Amazonas|Piura|<h3>Además/);
});

test('sin cortes se dice, no se deja vacío; y lo anotado a mano no se pierde', () => {
  assert.match(detalleDimension(agua(cuenta('PE', 0)), AHORA).toString(), /Ningún corte de agua en curso/);
  const mano = { ...cuenta('20', 3, 'Piura'), id: 'otro:20', familia: 'otro' };
  assert.deepEqual(ademas([...TODOS.map((i) => ({ ...i, familia: i.id.split(':')[0] })), mano]).filter((i) => i.valor).map((i) => i.id), ['otro:20']);
});

test('la fila de «Frente externo» lleva el color del corte imprevisto más grave, y la cinta solo los rojos', () => {
  const suave = corte('7', distrito('150114', 'La Molina (Lima)'), 10, 'naranja', { calle: 'CALLE 5' });
  assert.equal(agua(cuenta('PE', 1), imprevistos('PE', 1), suave).chip, 'r2');
  assert.equal(agua(cuenta('PE', 1), imprevistos('PE', 1), { ...suave, nivel: null }).chip, 'r3', 'sin sus horas, rojo');
  assert.deepEqual(alertasRojas(afuera(docs(cuenta('PE', 1), imprevistos('PE', 1), suave), AHORA)), []);
  const rojo = alertasRojas(afuera(docs(...TODOS, { ...ATE, nombre: `${ATE.nombre}. Dirección: CALLE 5` }), AHORA));
  assert.ok(rojo.some((a) => a.texto.startsWith('Ate (Lima): Servicio: agua potable')) && rojo.every((a) => !a.texto.includes('CALLE') && !a.texto.includes('La Molina')));
});

test('sin cifra de conexiones se dice que falta: ni cero ni una suma que parezca completa', () => {
  const dice = (...l) => detalleDimension(agua(cuenta('PE', l.length), ...l), AHORA).toString();
  assert.match(dice(CRUZ), /1 corte · conexiones sin dato/);
  assert.doesNotMatch(dice(CRUZ), /\b0 conexiones/);
  assert.match(dice(CRUZ, corte('8', distrito('240101', 'Tumbes'), 40, 'rojo')), /2 cortes · 40 conexiones o más/);
  assert.doesNotMatch(dice(ATE), /o más/);
});

const LARGO = corte('10', distrito('080101', 'Cusco'), 16000, 'rojo', { tipo: 'programada' });

test('un imprevisto con menos de 8 horas y sin densidad no va en rojo, ni en la cinta', () => {
  // Los cortes 079669 y 079670 del 28 de diciembre, de 3,5 y 5,2 horas: la tabla con su distrito aún no los traía.
  const lima = { nivel: 'departamento', codigo: '15', nombre: 'Lima' };
  const sin = corte('079669', lima, null, null, { vuelve: '27/12 18:00' }), nuevo = { ...sin, nivel: { rango: null, texto: '3,5 horas seguidas', escala: 'equipo', original: 'sin densidad' } };
  assert.equal(cortesDeAgua(agua(cuenta('PE', 1), nuevo).lista, AHORA).rojos, 0);
  assert.deepEqual(alertasRojas(afuera(docs(cuenta('PE', 1), imprevistos('PE', 1), nuevo), AHORA)), []);
  assert.match(detalleDimension(agua(cuenta('PE', 1), nuevo), AHORA, { pestana: 'mapa', geo: {} }).toString().split('<table')[1], /Sin nivel/);
});

test('la cinta cuenta solo los cortes imprevistos en rojo, no los naranjas ni los amarillos', () => {
  const moquegua = corte('12', distrito('180303', 'Pacocha (Ilo, Moquegua)'), 500, 'amarillo');
  const l = [cuenta('PE', 6), imprevistos('PE', 6), imprevistos('15', 4, 'Lima'), imprevistos('24', 1, 'Tumbes'), imprevistos('18', 1, 'Moquegua'), ATE, MALA1, MALA2, MOLINA, CRUZ, moquegua];
  assert.equal(alertasRojas(afuera(docs(...l), AHORA))[0].texto, '4 cortes imprevistos en rojo: Lima 3, Tumbes 1');
  assert.equal(agua(...l).texto, 'Cortes imprevistos en Lima y Tumbes', 'la fila en rojo no nombra Moquegua, que está en amarillo');
});

test('un rojo del que no se saben las horas no se cuenta como de más de 8', () => {
  const dice = (...l) => detalleDimension(agua(cuenta('PE', l.length), ...l), AHORA).toString();
  assert.match(dice(ATE, { ...CRUZ, nivel: null }), /más de 8 horas seguidas, o sin horas conocidas \(1\)/);
  assert.doesNotMatch(dice(ATE, CRUZ), /horas conocidas/);
});

test('un programado sin ficha no sale en verde: «Sin nivel»', () => {
  const sin = corte('11', { nivel: 'departamento', codigo: '08', nombre: 'Cusco' }, null, null, { tipo: 'programada' });
  const dice = detalleDimension(agua(cuenta('PE', 1), sin), AHORA, { pestana: 'mapa', geo: {} }).toString().split('<table')[1];
  assert.match(dice, /Sin nivel/);
  assert.doesNotMatch(dice, /Verde/);
});

test('un programado de más de 8 horas va en rojo también en «Frente externo» y en la cinta', () => {
  const solo = agua(cuenta('PE', 1), imprevistos('PE', 0), LARGO);
  assert.deepEqual([solo.chip, solo.texto, solo.grupo], ['r3', 'Cortes programados de más de 8 horas en Cusco', 'crisis']);
  const suave = corte('7', distrito('150114', 'La Molina (Lima)'), 10, 'naranja');
  const juntos = [cuenta('PE', 2), imprevistos('PE', 1), imprevistos('15', 1, 'Lima'), suave, LARGO];
  assert.deepEqual([agua(...juntos).chip, agua(...juntos).texto], ['r3', 'Cortes programados de más de 8 horas en Cusco; cortes imprevistos en Lima']);
  const cinta = alertasRojas(afuera(docs(...juntos), AHORA)).map((a) => a.texto);
  assert.ok(cinta.some((t) => t.startsWith('Cusco: Tipo: programada')) && !cinta.some((t) => t.startsWith('La Molina')));
  assert.ok(cinta.every((t) => !t.includes('Lima')), 'Lima no tiene ningún corte en rojo');
  assert.equal(agua(cuenta('PE', 1), imprevistos('PE', 0), { ...LARGO, nivel: nivel('naranja') }).chip === 'r3', false);
});

test('un corte que ya ocurre va en «Crisis activa» aunque no sea rojo', () => {
  for (const [color, chip] of [['naranja', 'r2'], ['amarillo', 'r1']]) {
    const f = agua(cuenta('PE', 1), imprevistos('PE', 1), corte('7', distrito('150114', 'La Molina (Lima)'), 10, color));
    assert.deepEqual([f.chip, f.grupo], [chip, 'crisis']);
  }
});

test('con muchos imprevistos en rojo, la cinta no pierde el programado de más de 8 horas', () => {
  const lima = Array.from({ length: 6 }, (_, k) => ({ ...ATE, id: `corte-imprevisto:9${k}`, datosHasta: '2026-12-27T20:00:00Z' }));
  const ayer = { ...LARGO, datosHasta: '2026-12-26T14:00:00Z' };
  const cinta = alertasRojas(afuera(docs(cuenta('PE', 7), imprevistos('PE', 6), imprevistos('15', 6, 'Lima'), ...lima, ayer), AHORA));
  assert.equal(cinta[0].texto, '6 cortes imprevistos en rojo: Lima 6; cortes programados de más de 8 horas en Cusco');
});

test('un imprevisto en verde o sin densidad sigue en «Crisis activa», sin ponerle un color que no tiene', () => {
  const sinDensidad = { rango: null, texto: '5 horas seguidas', escala: 'equipo', original: 'sin densidad' };
  for (const n of [nivel('verde'), sinDensidad]) {
    const f = agua(cuenta('PE', 1), imprevistos('PE', 1), { ...MOLINA, nivel: n });
    assert.deepEqual([f.chip, f.palabra, f.texto, f.grupo], ['conteo', 'Conteo', 'Cortes imprevistos en Lima', 'crisis']);
  }
});

test('cero cortes no es un riesgo: va con lo que está en calma', () => {
  assert.deepEqual([agua(cuenta('PE', 0)).chip, agua(cuenta('PE', 0)).grupo, agua(cuenta('PE', 2)).grupo], ['conteo', 'calma', 'riesgo']);
});

// Los dos registros de Cerro Azul de diciembre de 2026: el 078580, del 01/12 09:00 al 15/12 18:00, y el 079178, del 15/12 14:15 al 05/01 18:00.
const HOY = Date.parse('2026-12-30T19:00:00Z'); // 14:00 en Lima
const AZUL = '849 horas seguidas, del 01/12 09:00 al 05/01 18:00 en 2 registros';
const dichoDe = (texto, { ahora = HOY, pestana = 'resumen', ...cuando } = {}) => {
  const c = { ...corte('079178', distrito('150504', 'Cerro Azul (Cañete, Lima)'), 215, 'rojo', { desde: '2026-12-15T19:15:00Z', vuelve: '05/01 18:00', ...cuando }), nivel: nivel('rojo', texto) };
  const externo = docs({ ...cuenta('PE', 1), datosHasta: new Date(ahora - 36e5).toISOString() }, c);
  externo.externo.generadoEn = new Date(ahora - 6e4).toISOString();
  return detalleDimension(afuera(externo, ahora).find((f) => f.id === 'agua'), ahora, { pestana }).toString().replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
};
const SE_JUNTAN = /Los registros seguidos de una misma zona se cuentan como un solo corte: no se sabe si el agua volvió entre uno y otro\./;

test('«35 días» dice de cuándo a cuándo, cuánto va, cuánto falta y que junta dos registros', () => {
  // Del 1 dic 9:00 al 5 ene 18:00: 35 días y 9 horas. Al 30 dic a las 14:00 van 29 días y 5 horas; faltan 6 días y 4 horas.
  const dice = dichoDe(AZUL);
  assert.match(dice, /35 días en Cerro Azul, del 1 dic al 5 ene el más largo: van 29 días y faltan 6 días, según lo anunciado; junta 2 registros seguidos de la misma zona/);
  assert.match(dice, SE_JUNTAN);
  assert.match(dichoDe(AZUL, { pestana: 'mapa' }), /849 horas seguidas, del 1 dic 09:00 al 5 ene 18:00, en 2 registros seguidos de la misma zona/);
});

test('un corte de un solo registro también separa lo que va de lo que falta, y no habla de otros', () => {
  // Del 15 dic 14:15 al 5 ene 18:00: 507 horas y tres cuartos, 21 días. Van 15.
  const dice = dichoDe('507,8 horas seguidas');
  assert.match(dice, /21 días en Cerro Azul, del 15 dic al 5 ene el más largo: van 15 días y faltan 6 días, según lo anunciado/);
  for (const pestana of ['resumen', 'mapa']) assert.doesNotMatch(dichoDe('507,8 horas seguidas', { pestana }), /registros seguidos/);
});

test('si a este corte lo sigue otro, las fechas son las de los dos y no las de su retorno menos las horas', () => {
  // Vuelve el 31 a las 18:00 y lo sigue uno anunciado hasta el 5: contar 849 horas hacia atrás desde el 31 daría el 26 de noviembre.
  assert.match(dichoDe(AZUL, { vuelve: '31/12 18:00' }), /35 días en Cerro Azul, del 1 dic al 5 ene el más largo: van 29 días y faltan 6 días/);
});

test('un corte de horas se dice en horas, con la hora en que empieza y vuelve', () => {
  // Del 30 dic 9:30 al 31 dic 4:00: 18,5 horas; a las 14:00 van 4,5.
  assert.match(dichoDe('18,5 horas seguidas', { desde: '2026-12-30T14:30:00Z', vuelve: '31/12 04:00' }), /18,5 h en Cerro Azul, del 30 dic 09:30 al 31 dic 04:00 el más largo: van 4,5 h y faltan 14 h, según/);
});

test('un corte de varios días que recién empieza o ya termina da en horas la parte que no llega a un día', () => {
  const cinco = { desde: '2026-12-30T18:00:00Z', vuelve: '04/01 13:00' }; // del 30 dic 13:00 al 4 ene 13:00
  assert.match(dichoDe('120 horas seguidas', cinco), /5 días en .*: va 1 h y faltan 5 días, según/);
  assert.match(dichoDe('120 horas seguidas', { ...cinco, ahora: Date.parse('2027-01-03T19:00:00Z') }), /van 4 días y faltan 23 h, según/);
  assert.match(dichoDe('120 horas seguidas', { ...cinco, ahora: Date.parse('2027-01-03T17:00:00Z') }), /van 4 días y falta 1 día, según/);
});

test('un corte cuyo retorno ya pasó no queda como el más largo', () => {
  assert.doesNotMatch(dichoDe(AZUL, { ahora: Date.parse('2027-01-05T23:00:01Z') }), /el más largo|Cerro Azul, del/);
});

test('un documento que todavía no trae el tramo no inventa fechas', () => {
  assert.match(dichoDe('849 horas seguidas'), /35 días en Cerro Azul el más largo, con lo anunciado, contando otro corte seguido en la misma zona; vuelve/);
  assert.match(dichoDe('849 horas seguidas', { pestana: 'mapa' }), /849 horas seguidas, contando otro corte seguido en la misma zona/);
});

test('las horas seguidas que escribe el robot son las que se leen aquí', () => {
  const py = readFileSync(new URL('../../enso/tablero/ext_sunass_detalle.py', import.meta.url), 'utf8');
  for (const trozo of ['{texto} horas seguidas{', ', del {desde:%d/%m %H:%M} al {hasta:%d/%m %H:%M} en {tramo[2]} registros']) assert.ok(py.includes(trozo), trozo);
});

test('la nota del Callao dice que aquí se cuenta aparte', () => {
  assert.match(detalleDimension(agua(...TODOS), AHORA).toString(), /junta al Callao con Lima; aquí se cuentan aparte/);
});

test('la leyenda del mapa explica el gris de un corte sin nivel', () => {
  assert.match(detalleDimension(agua(...TODOS), AHORA, { pestana: 'mapa', geo: {} }).toString().match(/<ul class="tb-leyenda">.*?<\/ul>/s)[0], /Sin nivel.*falta un dato para el color/s);
});

test('un corte solo de desagüe no suma, no da color y se lista aparte con su nombre', () => {
  const desague = { ...corte('13', distrito('150103', 'Ate (Lima)'), 900, null), id: 'corte-desague:13', nombre: 'Tipo: imprevista. Servicio: alcantarillado. Motivo: atoro. SEDAPAL, Comas. Reposición prevista: 27/12 22:00' };
  const l = [cuenta('PE', 1), imprevistos('PE', 0), MOLINA, desague], v = cortesDeAgua(agua(...l).lista, AHORA);
  assert.deepEqual([v.curso.length, v.conexiones, v.rojos], [1, 3865, 0]);
  assert.deepEqual(alertasRojas(afuera(docs(...l), AHORA)), []);
  assert.match(detalleDimension(agua(...l), AHORA).toString(), /Desagüe<[\s\S]*Servicio: alcantarillado/);
});

test('los anunciados van aparte, del mayor al menor, y no cuentan como en curso', () => {
  const an = (id, valor) => ({ ...corte(id, distrito('080101', 'Cusco (Cusco)'), valor, 'rojo'), id: `corte-anunciado:${id}`, datosHasta: '2026-12-27T21:01:00Z', nombre: 'Tipo: programada. Servicio: agua potable. Motivo: ejecución de empalme. SEDACUSCO. Empieza: 28/12 09:00. Reposición prevista: 28/12 20:00' });
  const v = cortesDeAgua(agua(...TODOS, an('8', 100), an('9', 16000), { ...cuenta('PE', 41), id: 'cortes-anunciados:PE' }).lista, AHORA);
  assert.deepEqual([v.curso.length, v.cuantosAnunciados, v.anunciados.map((c) => c.conexiones), momento(v.anunciados[0].inicio, AHORA)], [5, 41, [16000, 100], 'mañana 09:00']);
});

// --- El mapa ------------------------------------------------------------------------------------------------------

const lee = (ruta) => JSON.parse(readFileSync(new URL(`../../../public/${ruta}`, import.meta.url), 'utf8'));

test('la caja de un trazo relativo suma sus pasos', () => {
  assert.deepEqual(caja(['M10 20l5 0 0 5 -10 0zM100 100l1 1z']), { x: 5, y: 20, ancho: 96, alto: 81 });
});

test('cada distrito con corte se pinta con su color, y solo se acerca donde hay más de uno', () => {
  const { curso } = cortesDeAgua(agua(...TODOS).lista, AHORA);
  assert.deepEqual(provincias(curso).map(([c]) => c), ['1501']);
  const [pais, lima] = mapas({ pais: lee('assets/peru-map.json'), distritos: { 15: lee('assets/distritos/15.json').districts } }, curso);
  assert.deepEqual(pais.nombres.map((x) => x.texto).sort(), ['Lima: 4', 'Tumbes: 1']);
  assert.deepEqual(lima.zonas.filter((z) => z.rango !== undefined).map((z) => z.rango).sort(), [2, 3]);
  for (const x of lima.nombres) assert.ok(x.x > lima.marco.x && x.x < lima.marco.x + lima.marco.ancho && x.y > lima.marco.y && x.y < lima.marco.y + lima.marco.alto, x.texto);
});

test('dos nombres en el mismo punto se separan una línea', () => {
  const [a, b] = separa([{ texto: 'Ate', x: 5, y: 5 }, { texto: 'Lima', x: 5, y: 5 }], 10, { x: 0, ancho: 100 });
  assert.ok(b.y - a.y >= 10);
});

test('los límites se piden una vez; si no llegan se dice y se vuelven a pedir', async () => {
  const { curso } = cortesDeAgua(agua(...TODOS).lista, AHORA), pedidos = [];
  let falla = true;
  const g = geografia({ avisa: () => {}, pide: async (r) => { pedidos.push(r); if (falla) throw new Error('x'); return r.includes('peru') ? { a: 1 } : { districts: {} }; } });
  await g.para(curso);
  assert.equal(g.datos.falla, true);
  falla = false;
  await g.para(curso);
  await g.para(curso);
  assert.deepEqual([g.datos.falla, pedidos.length], [false, 4]);
});

test('un corte anotado dos veces cuenta sus conexiones una vez; otro de la misma calle, aparte', () => {
  const ilo = distrito('180303', 'Pacocha (Ilo, Moquegua)'), uno = (id, calle, valor = 500) => corte(id, ilo, valor, 'amarillo', { calle });
  const suma = (...l) => cortesDeAgua(agua(cuenta('PE', l.length), ...l).lista, AHORA).conexiones;
  assert.equal(suma(uno('1', 'CIUDAD NUEVA MZ.H'), uno('2', 'CIUDAD NUEVA MZ. H')), 500);
  assert.equal(suma(uno('1', 'CIUDAD NUEVA MZ.H'), uno('2', 'CIUDAD NUEVA MZ. H', 120)), 620);
  assert.equal(suma(uno('1', ''), uno('2', '')), 1000, 'sin dirección no se sabe si es el mismo');
});

test('un tema sin vista propia no dice «Además», y si todo está en calma lo dice; la pantalla siempre pasa su pestaña', () => {
  const lugar = (valor) => ({ ...cuenta('20', valor, 'Piura'), id: 'lluvia:20', dimension: 'lluvia' });
  const dice = (valor) => detalleDimension(afuera(docs(lugar(valor)), AHORA).find((f) => f.id === 'lluvia'), AHORA, { pestana: undefined, geo: {} }).toString();
  assert.match(dice(3), /Piura/);
  assert.doesNotMatch(dice(3), /<h3>Además/);
  assert.match(dice(0), /Ningún lugar con alertas ni casos/);
});

test('las horas de un corte no pasan por un estado oficial, y el estado del ENFEN sí', async () => {
  const { sinColor } = await import('../../../public/assets/js/tablero/modelo1.js');
  const amarillo = [1, 2].map((k) => corte(`${k}`, distrito('150103', 'Ate (Lima)'), 10, 'amarillo'));
  const f = agua(cuenta('PE', 2), imprevistos('PE', 2), ...amarillo), enfen = { ...f.lista[0], familia: 'enfen-alerta', id: 'enfen-alerta:PE', rango: null, nivel: { texto: 'Alerta de El Niño Costero' } };
  assert.deepEqual(sinColor([...f.lista, enfen]).map((i) => i.id), ['enfen-alerta:PE']);
});

test('la ventana de «Indicadores» dice qué va en rojo según el tema, y nunca deja la frase a medias', () => {
  const { lista } = agua(...TODOS), dice = String(detalleDimension({ id: 'familia', titulo: 'x', lista: lista.filter((i) => i.familia === 'corte-imprevisto'), antiguos: [] }, AHORA));
  assert.match(dice, /En rojo, todo corte de más de 8 horas/);
});

test('en el horario, «conexiones» acompaña solo a una cifra', () => {
  const dice = String(detalleDimension(agua(...TODOS), AHORA, { pestana: 'mapa', geo: {} })), celdas = [...dice.matchAll(/<td class="([^"]*)"><b>([^<]*)<\/b><\/td>/g)].map(([, c, b]) => [c, b]);
  assert.equal(celdas.length, 5);
  for (const [clase, texto] of celdas) assert.equal(clase === 'tb-con', texto !== 'sin dato', texto);
  assert.ok(celdas.some(([, b]) => b === 'sin dato'));
});

// EPS GRAU dejó de anotar el 11 de diciembre de 2026 y EMAPICA, el 15. El 30, la página pública pintaba Piura e Ica como los que no tienen cortes.
const calla = (codigo, nombre, motivo) => ({ ...cuenta(codigo, null, nombre), estado: 'sin_dato', motivo, datosHasta: null });
const GRAU = calla('20', 'Piura', 'EPS GRAU no anota cortes desde el 11/12: no se sabe si hay'), EMAPICA = calla('11', 'Ica', 'EMAPICA no anota cortes desde el 15/12: no se sabe si hay');
const PAIS = { width: 100, height: 100, departments: [['11', 0], ['15', 20], ['20', 40], ['23', 60]].map(([code, x]) => ({ code, d: `M${x} 0l10 0 0 10 -10 0z`, label: [x, 5] })) };

test('donde la empresa dejó de anotar, las dos pestañas dicen que no se sabe', () => {
  const lista = agua(cuenta('PE', 1), cuenta('15', 1, 'Lima'), cuenta('23', 0, 'Tacna'), ATE, EMAPICA, GRAU);
  for (const pestana of ['resumen', 'mapa']) {
    const dice = detalleDimension(lista, AHORA, { pestana, geo: { pais: PAIS, distritos: {} } }).toString(), arriba = dice.slice(0, dice.indexOf('SUNASS'));
    assert.match(arriba, /Sin dato de Ica y Piura: puede haber cortes que aquí no salen/);
    for (const { motivo } of [GRAU, EMAPICA]) assert.ok(arriba.includes(motivo), motivo);
    assert.match(plegado(dice), /Tacna/);
    assert.doesNotMatch(plegado(dice), /Piura|Ica/);
  }
});

test('en el mapa de cortes, lo que no se sabe lleva la trama y su nombre, y no el fondo de los que no tienen', () => {
  const dice = detalleDimension(agua(cuenta('PE', 1), cuenta('15', 1, 'Lima'), cuenta('23', 0, 'Tacna'), ATE, EMAPICA, GRAU), AHORA, { pestana: 'mapa', geo: { pais: PAIS, distritos: {} } }).toString();
  const de = (x) => new RegExp(`<path d="M${x} 0l[^>]*>`).exec(dice)[0];
  assert.deepEqual([0, 20, 40, 60].map((x) => /class="([^"]+)"/.exec(de(x))[1]), ['tb-zsd', 'tb-z3', 'tb-zsd', 'tb-z']);
  assert.match(dice, />Piura: sin dato</);
  assert.match(dice, /<li><i class="tb-cuadro tb-m-sd"><\/i> Sin dato/);
  assert.doesNotMatch(detalleDimension(agua(...TODOS), AHORA, { pestana: 'mapa', geo: { pais: PAIS, distritos: {} } }).toString(), /tb-m-sd|Sin dato de/);
});

test('un departamento sin registro y con un corte leído lleva el color del corte', () => {
  const [pais] = mapas({ pais: PAIS, distritos: {} }, [{ codigo: '200101', rango: 2 }], [{ codigo: '20' }]);
  assert.deepEqual(pais.zonas.map((z) => [z.rango, z.calla]), [[undefined, false], [undefined, false], [2, false], [undefined, false]]);
});
