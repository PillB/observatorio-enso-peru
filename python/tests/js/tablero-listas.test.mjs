// Lo que se lista: agencias cerradas, medidas, fuentes atrasadas y reportes vencidos, con nombres y no con códigos. Sin
// navegador: node --test python/tests/js/tablero-listas.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { deDocs, deLoQueViene } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const CONTRATO = new URL('../../../docs/tablero/contrato/', import.meta.url);
const { contrastar } = await import(new URL('contraste.js', JS));
const { faltantes, noAtiende, nombreAmbito, registros, tablaMedidas, tablaPeligros } = await import(new URL('detalle.js', JS));
const { agrupa, detalleFuentes, detalleVencidos, estadoFuentes, franja, plazo } = await import(new URL('fuentes.js', JS));
const { adentro, afuera, fuentesAlDia, vencidos } = await import(new URL('modelo1.js', JS));
const { medidas, modelos, porDecidir, proximo, zonas } = await import(new URL('modelo2.js', JS));
const { agencias, peligros, reapertura } = await import(new URL('modelo3.js', JS));
const { detalleDimension, pantalla1 } = await import(new URL('pantalla1.js', JS));
const { CABEN, filaMedida, pantalla2, tablaZonas } = await import(new URL('pantalla2.js', JS));
const { abrirDetalle } = await import(new URL('piezas.js', JS));

const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, CONTRATO), 'utf8'));
const DOCS = { externo: lee('ejemplos/externo.json'), interno: lee('ejemplos/interno.json'), prospectiva: lee('ejemplos/prospectiva.json') };
const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const con = (cambia) => { const d = structuredClone(DOCS); cambia(d); return d; };
const de = (d, id) => d.interno.registros.find((r) => r.id === id);
const zona = (codigo) => ({ 20: 'Piura', 14: 'Lambayeque' })[codigo] || codigo;
const texto = (html) => String(html).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

// --- T10: agencias cerradas ----------------------------------------------------------------------------------------

test('una agencia cerrada se dice entera: dónde, cuándo reabre, quién la atiende y sus cajeros', () => {
  const dice = (cambios) => noAtiende(agencias(con((d) => Object.assign(de(d, 'continuidad:DEMO-02'), cambios)), AHORA)[0]);
  assert.equal(dice({ causas: [] }), 'Agencia de ejemplo 2 (Piura) · Cerrada · reabre el mié 6 · la atiende Agencia de ejemplo 1 · 2 cajeros caídos');
  assert.equal(dice({ reaperturaEstimada: null, atiendeEn: null, cajerosSinServicio: null }), 'Agencia de ejemplo 2 (Piura) · Cerrada por agua, riesgo sanitario · sin fecha de reapertura · nadie la reemplaza · cajeros sin dato');
  assert.match(dice({ estado: 'no_aperturo', cajerosSinServicio: 1 }), /No abrió por .* · 1 cajero caído$/);
  assert.match(dice({ cajerosSinServicio: 0 }), /Agencia de ejemplo 1$/);
});

test('una reapertura que ya pasó se reclama; la de hoy dice su hora', () => {
  assert.deepEqual([reapertura('2027-01-04T12:09:00Z', AHORA), reapertura('2027-01-04T18:00:00Z', AHORA), reapertura('2027-01-05T04:59:00Z', AHORA), reapertura('2027-01-05T13:00:00Z', AHORA)],
    ['debió reabrir el lun 4', 'reabre hoy a las 13:00', 'reabre hoy a las 23:59', 'reabre el mar 5']);
});

test('la tabla de agencias separa los cajeros caídos por sede y lista solo las agencias que no atienden', () => {
  const pinta = (d) => { const t = AHORA; return texto(registros('continuidad', { docs: d, agencias: agencias(d, t), t }, zona)); };
  const dice = pinta(DOCS);
  assert.match(dice, /No atienden Agencia de ejemplo 2 \(Piura\)/);
  assert.match(dice, /Cajeros caídos La atiende/);
  assert.match(dice, /600 2 Agencia de ejemplo 1 07:00/);
  assert.doesNotMatch(dice, /DEMO-/);
  assert.doesNotMatch(pinta(con((d) => { de(d, 'continuidad:DEMO-02').estado = 'restringida'; })), /No atienden|reabre|sin fecha/);
  assert.doesNotMatch(pinta(con((d) => { de(d, 'sede:DEMO-02').clase = 'almacen'; })), /No atienden/);
});

test('el respaldo, las sedes de una medida y lo que falta salen con su nombre', () => {
  const d = con((x) => {
    Object.assign(de(x, 'continuidad:DEMO-02'), { atiendeEn: 'DEMO-03' });
    de(x, 'medida:1').sedes = ['DEMO-02', 'NO-ESTA'];
    x.interno.faltantes.push({ tipo: 'equipo_seguridad', ambito: '14:brigada:noche', ultimoCorte: null, maxHoras: 12 });
  });
  const evidencias = contrastar(d, AHORA).lineas.flatMap((l) => l.evidencias.map((e) => e.texto)).join(' | ');
  assert.match(evidencias, /Respaldo Agencia de ejemplo 3: /);
  assert.doesNotMatch(evidencias, /DEMO-/);
  assert.match(texto(tablaMedidas({ docs: d, t: AHORA })), /Agencia de ejemplo 2, NO-ESTA/);
  assert.match(texto(faltantes('continuidad', { docs: d, t: AHORA }, zona)), /Agencia de ejemplo 3: último hace 34 h; el plazo es de 12 h/);
  assert.match(texto(faltantes('equipo_seguridad', { docs: d, t: AHORA }, zona)), /Lambayeque, brigada, turno noche: nunca reportó/);
  assert.equal(nombreAmbito('salud_personal', '20', d.interno, zona), 'Piura');
});

// --- T10: ningún campo que se pide se queda sin leer ---------------------------------------------------------------

/** Lo que se pide y no se muestra a propósito, con su motivo. Quitar uno de aquí obliga a mostrarlo. */
const SIN_MOSTRAR = {
  tipo: 'separa los registros', id: 'lo pone el servidor', rev: 'lo pone el servidor', autor: 'está en el historial de la consola', nota: 'es para quien carga: puede llevar algo que no toca mostrar en una sala',
  'sede.corte': 'el catálogo no vence', 'medida.corte': 'una medida vence por su fecha, no por su reporte',
  clientesDia: 'solo desempata el orden', suprimido: 'lo reemplaza suprimidos; vale para registros viejos',
};
const OTRO = {
  corte: () => '2027-01-04T11:00:00Z', ubigeo: () => '240101', lat: (v) => v + 3, lon: (v) => v + 3, sede: () => 'DEMO-03', respaldo: () => 'DEMO-01', atiendeEn: () => 'DEMO-01', sedes: () => ['DEMO-03'],
  departamento: () => '14', reaperturaEstimada: () => '2027-01-08T13:00:00Z', vigenteHasta: () => '2027-01-04T12:05:00Z', enlace: () => 'https://example.org/otro', ambito: () => ({ nivel: 'departamento', codigo: '24', nombre: 'Tumbes' }),
  umbralRio: () => ({ estacion: 'EST-DEMO-1', caudalAlerta: 900, caudalDesborde: 1000, unidad: 'm3/s', confirmadoPor: 'demo' }), suprimidos: () => ['internados'],
};
const opciones = (p) => p.enum || p.items?.enum || p.anyOf?.find((x) => x.enum)?.enum;
/** Un valor distinto del que hay, según lo que admite el contrato. */
function otro(campo, valor, p) {
  if (OTRO[campo]) return OTRO[campo](valor);
  const o = opciones(p);
  if (o) { const x = o.find((y) => y !== valor && !valor?.includes?.(y)); return Array.isArray(valor) ? [x] : x; }
  if (typeof valor === 'boolean') return !valor;
  if (typeof valor === 'number' || valor === null) return (valor ?? 0) + 6;
  return /^\d{4}-/.test(valor) ? '2027-01-08' : 'Otro texto';
}

test('una medida que vence en otro año lo dice: a fin de año «5 ene» no decía de cuál', () => {
  const vence = (dia, ahora) => medidas({ registros: [{ ...de(DOCS, 'medida:1'), estado: 'en_curso', vence: dia }] }, Date.parse(ahora))[0].fecha;
  assert.deepEqual([vence('2027-01-05', '2026-12-29T12:00:00Z'), vence('2027-01-05', '2027-01-01T04:59:00Z'), vence('2027-01-05', '2027-01-01T05:00:00Z'), vence(null, '2027-01-01T05:00:00Z')], ['5 ene 2027', '5 ene 2027', '5 ene', 'Sin fecha'], 'el año cambia a medianoche de Lima');
});

/** Todo lo que se puede llegar a leer, en un solo texto. */
function todo(docs) {
  const t = AHORA, estaciones = { 'EST-DEMO-1': [-5.19, -80.63] }, contraste = contrastar(docs, t, { estaciones }), tabla = agencias(docs, t, estaciones);
  const filas = afuera(docs, t), bloques = adentro(docs.interno, t, tabla), v = { t, docs, agencias: tabla, filas, proximo: proximo(docs, t) };
  for (const x of contraste.lineas) x.zona = x.lugar;
  return [
    pantalla1({ ...deDocs(docs, t, tabla), proximo: v.proximo }, t), ...contraste.lineas.map((l) => JSON.stringify([l.titulo, l.evidencias])),
    pantalla2(deLoQueViene(docs, t), t), tablaZonas(zonas(docs, t), modelos(docs.prospectiva, t)),
    ...['continuidad', 'infraestructura', 'salud_personal', 'equipo_seguridad', 'entorno', 'inspeccion'].map((x) => registros(x, v, zona)), ...filas.map((f) => detalleDimension(f, t)),
    tablaMedidas(v), tablaPeligros(peligros(v)), detalleVencidos(bloques, t, (tipo, a) => a),
  ].join('\n');
}

test('cada campo que el contrato interno pide cambia algo en alguna pantalla, o está dicho por qué no', () => {
  const base = con((d) => {
    d.externo.indicadores.find((i) => i.id === 'aviso-lluvia:20').nivel.rango = 1; // si no, el rojo tapa lo del río
    de(d, 'sede:DEMO-01').umbralRio = null;
    de(d, 'sede:DEMO-02').respaldo = 'DEMO-03';
    de(d, 'continuidad:DEMO-02').atiendeEn = null;
    Object.assign(de(d, 'registro_externo:1'), { valor: 3, unidad: 'sectores' });
  });
  const antes = todo(base), tipos = Object.entries(lee('interno.schema.json').$defs).filter(([, x]) => x.properties?.tipo);
  assert.equal(tipos.length, 9);
  const mudos = [];
  for (const [tipo, { properties }] of tipos) {
    const ids = base.interno.registros.filter((x) => x.tipo === tipo).map((x) => x.id);
    for (const [campo, p] of Object.entries(properties).filter(([c]) => !SIN_MOSTRAR[c] && !SIN_MOSTRAR[`${tipo}.${c}`])) {
      const seVe = ids.some((id) => {
        const d = structuredClone(base), r = de(d, id);
        r[campo] = otro(campo, r[campo], p.$ref ? {} : p);
        return todo(d) !== antes;
      });
      if (!seVe) mudos.push(`${tipo}.${campo}`);
    }
  }
  assert.deepEqual(mudos, []);
});

// --- T9: medidas ---------------------------------------------------------------------------------------------------

test('medidas: primero lo que espera decisión, de lo que vence antes a lo que vence después, con su estado', () => {
  const m = (titulo, estado, vence, plazo = 'corto') => ({ ...de(DOCS, 'medida:1'), titulo, estado, vence, plazo });
  const l = medidas({ registros: [m('en curso', 'en_curso', '2027-01-05'), m('propuesta sin fecha', 'propuesta', null), m('propuesta lejana', 'propuesta', '2027-02-01'), m('propuesta cercana', 'propuesta', '2027-01-06', 'largo'),
    m('vencida', 'aprobada', '2027-01-02'), m('hecha', 'terminada', '2027-01-02')] }, AHORA);
  assert.deepEqual(l.map((x) => x.titulo), ['vencida', 'propuesta cercana', 'propuesta lejana', 'propuesta sin fecha', 'en curso']);
  assert.equal(porDecidir(l), 3);
  assert.match(texto(filaMedida(l[1])), /6 ene propuesta cercana Por decidir · largo plazo · Canales/);
  assert.match(texto(filaMedida(l[0])), /Vencida vencida Aprobada · corto plazo · Canales · 2 ene/);
  const titulo = (lista) => texto(pantalla2(deLoQueViene(DOCS, AHORA, { medidas: lista, senales: [] }), AHORA));
  assert.match(titulo(l), /Medidas y señales Por decidir: 3 de 5 /);
  assert.match(titulo(Array(CABEN.medidas + 1).fill(l[4])), new RegExp(`Medidas y señales Ver las ${CABEN.medidas + 1} `));
  assert.doesNotMatch(titulo(Array(CABEN.medidas).fill(l[4])), /Por decidir|Ver las/);
});

// --- T14: qué está atrasado ----------------------------------------------------------------------------------------

test('fuentes: las atrasadas primero, con su último dato, su plazo y lo que afectan; el total cuadra con la franja', () => {
  const l = estadoFuentes(DOCS.externo, AHORA), { bien, total } = fuentesAlDia(DOCS.externo, AHORA);
  assert.deepEqual([l.filter((f) => f.alDia).length, l.length], [bien, total]);
  assert.deepEqual(l.slice(0, 2).map((f) => [f.id, f.afecta]), [['cdc-dengue', ['Salud']], ['sutran', ['Transporte']]]);
  const tarde = estadoFuentes(DOCS.externo, AHORA + 2.5 * 3600e3);
  assert.equal(tarde.find((f) => f.id === 'senamhi-umbrales').alDia, false, 'la edad se mide a la hora de mirar');
  const d = structuredClone(DOCS.externo);
  d.fuentes.push({ ...d.fuentes[0], id: 'mano', institucion: 'INDECI', clase: 'manual', estado: 'sin_dato', datosHasta: null });
  const dice = texto(detalleFuentes(d, AHORA));
  assert.match(dice, /Atrasada CDC Perú .*: Sala de dengue Última semana publicada: 49 de 2026\. 12 dic 21 días Salud Sin dato SUTRAN .* registro manual\. — 24 h Transporte Al día SENAMHI/);
  assert.match(dice, /no cuentan aquí: INDECI\./);
  assert.deepEqual([plazo(3), plazo(48), plazo(62 * 24)], ['3 h', '48 h', '62 días']);
});

const quebradas = (cambia = () => {}) => {
  const d = structuredClone(DOCS.externo), base = d.fuentes.find((f) => f.id === 'senamhi-umbrales');
  const capa = (n) => ({ ...base, id: `q${n}`, producto: `Capa ${n}`, estado: 'atrasado', datosHasta: '2027-01-02T05:00:00Z', maxAtrasoHoras: 38, detalle: 'SENAMHI no muestra nada más nuevo' });
  d.fuentes.push(...[1, 2, 3, 4, 5].map(capa));
  cambia(d);
  return d;
};

test('fuentes: lo que viaja en una dimensión prestada dice su propio tema', () => {
  const d = structuredClone(DOCS.externo), base = d.indicadores.find((i) => i.fuente === 'sutran');
  d.fuentes.push({ ...d.fuentes[0], id: 'osinergmin-luz' });
  d.indicadores.push({ ...base, id: 'luz-cortes:PE', fuente: 'osinergmin-luz', dimension: 'transporte' });
  assert.deepEqual(estadoFuentes(d, AHORA).find((f) => f.id === 'osinergmin-luz').afecta, ['Electricidad']);
  d.fuentes.push({ ...d.fuentes[0], id: 'inaigem-lagunas' });
  d.indicadores.push({ ...base, id: 'laguna:X', fuente: 'inaigem-lagunas', dimension: 'rios' });
  assert.deepEqual(estadoFuentes(d, AHORA).find((f) => f.id === 'inaigem-lagunas').afecta, ['Lagunas glaciares']);
});

test('fuentes: cinco capas del mismo aviso son una fila que dice cuántas junta, y la cuenta sigue cuadrando', () => {
  const d = quebradas(), filas = agrupa(estadoFuentes(d, AHORA)), junta = filas.find((g) => g.length > 1);
  assert.deepEqual(junta.map((f) => f.id), ['q1', 'q2', 'q3', 'q4', 'q5']);
  assert.equal(filas.flat().length, fuentesAlDia(d, AHORA).total);
  assert.equal(filas.flat().filter((f) => f.alDia).length, fuentesAlDia(d, AHORA).bien);
  assert.match(texto(detalleFuentes(d, AHORA)), /Atrasada SENAMHI, 5 fuentes: Capa 1 .*; Capa 5 .* SENAMHI no muestra nada más nuevo\./);
  const primeraAlDia = filas.findIndex((g) => g[0].alDia);
  assert.ok(filas.slice(primeraAlDia).every((g) => g[0].alDia), 'las atrasadas van primero');
});

test('fuentes: la que se queda atrás de sus pares, vence en otro plazo o tiene otro motivo va sola', () => {
  for (const cambio of [{ datosHasta: '2027-01-01T05:00:00Z' }, { maxAtrasoHoras: 40 }, { detalle: 'No respondió' }, { institucion: 'MTC' }]) {
    const filas = agrupa(estadoFuentes(quebradas((d) => Object.assign(d.fuentes.find((f) => f.id === 'q3'), cambio)), AHORA));
    assert.deepEqual(filas.filter((g) => g.some((f) => f.id.startsWith('q'))).map((g) => g.length).sort(), [1, 4], JSON.stringify(cambio));
  }
});

test('fuentes: la que vence con la pantalla abierta lo dice, y un robot callado también', () => {
  const dice = (h) => texto(detalleFuentes(DOCS.externo, AHORA + h * 3600e3));
  assert.doesNotMatch(dice(0), /Venció después|no llegaron datos nuevos/);
  assert.match(dice(2.5), /Umbrales de precipitación por estación Venció después de nuestra última lectura, 07:06/);
  assert.doesNotMatch(dice(2.5), /no llegaron datos nuevos/);
  assert.match(dice(3), /Desde entonces no llegaron datos nuevos/); // el documento es de las 07:06 y AHORA son las 07:10
});

test('fuentes: la que llega sin ninguna fecha dice «Sin dato», no que venció', () => {
  const d = quebradas((x) => Object.assign(x.fuentes.find((f) => f.id === 'q3'), { estado: 'ok', datosHasta: null, detalle: null }));
  const f = estadoFuentes(d, AHORA).find((x) => x.id === 'q3');
  assert.deepEqual([f.alDia, f.porque], [false, '']);
});

test('vencidos: un reporte que está vencido y además figura como faltante cuenta una vez, con su nombre', () => {
  const d = con((x) => {
    de(x, 'equipo_seguridad:20:brigada:dia').corte = '2027-01-03T12:00:00Z';
    x.interno.faltantes.push({ tipo: 'equipo_seguridad', ambito: '20:brigada:dia', ultimoCorte: '2027-01-03T12:00:00Z', maxHoras: 12 });
  });
  const bloques = adentro(d.interno, AHORA);
  assert.equal(vencidos(bloques), 2);
  const dice = texto(detalleVencidos(bloques, AHORA, (tipo, a) => nombreAmbito(tipo, a, d.interno, zona)));
  assert.match(dice, /Agencias que atienden Agencia de ejemplo 3 2 ene 12 h Equipo de seguridad Piura, brigada, turno día ayer 07:00 12 h/);
  assert.match(texto(detalleVencidos([{ id: 'entorno', titulo: 'Entorno', quienes: [{ ambito: 'X', ultimo: null, maxHoras: 6 }] }], AHORA, (tipo, a) => a)), /Nunca reportó 6 h/);
});

test('la franja dice de quién es el corte y solo abre lista donde hay algo que ver', () => {
  const dice = (docs, bloques) => franja({ docs, bloques, t: AHORA });
  assert.deepEqual(dice(DOCS, adentro(DOCS.interno, AHORA)).map((x) => [x.que, x.cuanto, x.abre]), [['Corte externo', '07:00', ''], ['Fuentes al día', '3 de 5', 'fuentes'], ['Datos internos vencidos', '1', 'vencidos']]);
  assert.deepEqual(dice({ externo: null }, null).map((x) => [x.cuanto, x.abre]), [['sin dato', ''], ['sin dato', ''], ['sin dato', '']]);
  assert.equal(dice(DOCS, [{ vencidos: 0 }])[2].abre, '');
});

// --- T18 -----------------------------------------------------------------------------------------------------------

test('lo que hay que verificar se cuenta al pie de la pantalla, abre la lista entera y no sale si no hay nada', () => {
  const con = (contraste) => /<button[^>]*data-todas[^>]*>Por verificar <b>(\d+)<\/b>/.exec(String(pantalla1({ ...deDocs(DOCS, AHORA), contraste }, AHORA)))?.[1];
  const lineas = (n) => Array.from({ length: n }, () => ({ incluye: [{}, {}] }));
  assert.deepEqual([con({ lineas: lineas(6) }), con({ lineas: [] }), con({ lineas: lineas(6), sinInterno: true })], ['12', undefined, undefined], 'cuenta casos, no grupos');
});

test('una ventana con datos inventados dice cuáles', () => {
  const d = { open: true, dataset: {}, querySelector: () => ({ focus() {} }) };
  abrirDetalle(d, 'Lluvia', '', { interno: true, prospectiva: false });
  assert.match(texto(d.innerHTML), /Lluvia Frente interno: datos de ejemplo Cerrar/);
  abrirDetalle(d, 'Lluvia', '', { interno: false, prospectiva: false });
  assert.doesNotMatch(d.innerHTML, /ejemplo/);
});
