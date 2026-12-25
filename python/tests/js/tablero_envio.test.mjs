// Lo que la consola decide al enviar (public/admin/tablero-envio.js) y la guardia de lo escrito. Sin pantalla.
import assert from 'node:assert/strict';
import test from 'node:test';

import { avisosDe, cambiosEntre, habitual, queChoca, reenvio } from '../../../public/admin/tablero-envio.js';
import { coincide } from '../../../public/admin/tablero-pegar.js';
import { conoceLugares, cuando, diaTexto, mostrar, plazo } from '../../../public/admin/tablero-piezas.js';

const AHORA = '2026-12-25T13:00:00Z'; // 25 dic 08:00 en Lima
const CIERRE = { corte: AHORA, nota: '', sede: 'DEMO-01', estado: 'cerrada', causas: ['agua', 'energia'], clientesImpactados: 300, cajerosSinServicio: 0, reaperturaEstimada: null, atiendeEn: null };
const guardada = (cambios = {}) => ({ tipo: 'continuidad', id: 'continuidad:DEMO-01', rev: 1, autor: 'canales1', ...CIERRE, ...cambios });
const choca = (vigente, mas = {}, saber = {}) => queChoca('continuidad', vigente, { registro: CIERRE, expectedRev: 0, ...mas }, { usuario: 'canales1', ...saber });

test('un reenvío sin cambios repite la hora del primer intento; con cualquier cambio, la hora es nueva', () => {
  const manda = reenvio();
  const arma = (nota) => (hora) => [{ registro: { nota, corte: hora } }];
  assert.equal(manda(arma('a'), '08:00')[0].registro.corte, '08:00');
  assert.equal(manda(arma('a'), '08:01')[0].registro.corte, '08:00');
  assert.equal(manda(arma('b'), '08:02')[0].registro.corte, '08:02');
  assert.equal(manda(arma('a'), '08:03')[0].registro.corte, '08:03', 'volver al texto de antes es otro envío');
});

test('lo propio que ya llegó no es un choque: misma cuenta, mismos valores, la revisión siguiente y casi la misma hora', () => {
  assert.equal(choca(guardada({ causas: ['energia', 'agua'] })), 'guardado', 'el orden de las causas no cuenta');
  assert.equal(choca(guardada({ corte: '2026-12-25T12:55:00Z' })), 'guardado', 'un reloj adelantado cinco minutos');
  assert.equal(choca(guardada({ corte: '2026-12-25T12:54:59Z' })), 'ajeno', 'más que eso es otro dato, aunque diga lo mismo');
  assert.equal(choca(guardada({ autor: 'canales2' })), 'ajeno');
  assert.equal(choca(guardada({ clientesImpactados: 301 })), 'ajeno');
  assert.equal(choca(guardada({ rev: 2 })), 'ajeno');
});

test('corregir un envío perdido no choca; agregar lo que ya está se dice; y sin nada guardado se vuelve a crear', () => {
  const perdido = { ...CIERRE, clientesImpactados: 30 };
  assert.equal(choca(guardada({ clientesImpactados: 30 }), {}, { perdidos: [perdido] }), 'corrige');
  assert.equal(choca(guardada({ clientesImpactados: 30, autor: 'canales2' }), {}, { perdidos: [perdido] }), 'ajeno');
  assert.equal(choca(guardada({ clientesImpactados: 5 }), { nuevo: true }), 'existe');
  assert.equal(choca(null), 'corrige');
});

const avisa = (tipo, r, sedes = []) => avisosDe(tipo, { corte: AHORA, ...r }, { sedes, ahora: AHORA }).map((x) => x.campo);

test('una agencia abierta con clientes sin atender, o con más de los que atiende, pide mirar otra vez', () => {
  const sedes = [{ id: 'DEMO-01', clientesDia: 300 }, { id: 'DEMO-02', clientesDia: null }];
  assert.deepEqual(avisa('continuidad', CIERRE, sedes), [], '300 de 300 es un día entero');
  assert.deepEqual(avisa('continuidad', { ...CIERRE, clientesImpactados: 301 }, sedes), ['clientesImpactados']);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, estado: 'abierta', clientesImpactados: 1 }, sedes), ['clientesImpactados']);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, estado: 'abierta', clientesImpactados: 0 }, sedes), []);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, clientesImpactados: null }, sedes), []);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, sede: 'DEMO-02', clientesImpactados: 10000 }, sedes), []);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, sede: 'DEMO-02', clientesImpactados: 10001 }, sedes), ['clientesImpactados']);
});

test('una fecha que ya pasó o con el año mal elegido se avisa, y se lee con su año', () => {
  const r = (reaperturaEstimada) => avisosDe('continuidad', { ...CIERRE, reaperturaEstimada }, { ahora: AHORA }).map((x) => x.mensaje);
  assert.deepEqual(r('2026-01-10T13:00:00Z'), ['Reapertura estimada: 10 ene 08:00 ya pasó.']);
  assert.deepEqual(r('2025-12-30T13:00:00Z'), ['Reapertura estimada: 30 dic 2025 08:00 ya pasó.']);
  assert.deepEqual(r('2026-12-25T13:00:01Z'), []);
  assert.deepEqual(r('2027-12-26T13:00:00Z'), []);
  assert.deepEqual(r('2027-12-27T13:00:00Z'), ['Reapertura estimada: 27 dic 2027 08:00 es dentro de más de un año.']);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, corte: '2026-12-18T13:00:00Z' }), []);
  assert.deepEqual(avisa('continuidad', { ...CIERRE, corte: '2026-12-18T12:59:59Z' }), ['corte']);
  assert.deepEqual(avisa('inspeccion', { fecha: '2026-12-20', vence: '2026-12-19' }), ['vence']);
  assert.deepEqual(avisa('inspeccion', { fecha: '2026-12-20', vence: '2026-12-20' }), []);
});

test('«Sin daño» con sistemas afectados o una reparación en curso no cuadra', () => {
  const r = { dano: 'sin_dano', sistemas: [], avance: 'no_aplica', terminoEstimado: null };
  assert.deepEqual(avisa('infraestructura', r), []);
  assert.deepEqual(avisa('infraestructura', { ...r, sistemas: ['techo'], avance: 'en_curso' }), ['dano', 'avance']);
  assert.deepEqual(avisa('infraestructura', { ...r, dano: 'leve', sistemas: ['techo'], avance: 'en_curso', terminoEstimado: '2026-12-24' }), ['terminoEstimado']);
  assert.deepEqual(avisa('infraestructura', { ...r, dano: 'leve', avance: 'terminado', terminoEstimado: '2026-12-24' }), []);
});

test('el año se escribe solo si no es el de hoy, contado en Lima', () => {
  assert.equal(diaTexto('2026-01-04', '2026-12-25'), '4 ene');
  assert.equal(diaTexto('2027-01-04', '2026-12-25'), '4 ene 2027');
  assert.equal(cuando('2027-01-01T04:59:00Z', AHORA), '31 dic 23:59', 'en Lima todavía es 2026');
  assert.equal(cuando('2027-01-01T05:00:00Z', AHORA), '1 ene 2027 00:00');
  assert.equal(cuando('2026-12-24T23:00:00Z', AHORA), 'ayer 18:00');
});

test('30 días se lee mejor que 720 horas; hasta 48 horas se dicen en horas', () => {
  assert.deepEqual([12, 48, 72, 73, 720].map(plazo), ['12 horas', '48 horas', '3 días', '73 horas', '30 días']);
});

test('lo habitual entre las que vencieron es el valor más repetido', () => {
  const d = (...estados) => estados.map((estado) => ({ r: estado && { estado } }));
  assert.equal(habitual('continuidad', d('cerrada', 'abierta', 'abierta')), 'abierta');
  assert.equal(habitual('continuidad', d('cerrada', 'abierta')), 'cerrada');
  assert.equal(habitual('continuidad', d(null, null)), null);
});

test('la búsqueda no pide acentos, orden ni signos', () => {
  assert.ok(coincide('DEMO-01 · Agencia Chosica Lurigancho Lima', 'lima demo01'));
  assert.ok(coincide('Sede Ñaña', 'nana'));
  assert.ok(coincide('Cualquiera', ''));
  assert.ok(!coincide('DEMO-01 · Agencia Chosica', 'chosica piura'));
});

test('un distrito se nombra, y uno desconocido queda con su código', () => {
  conoceLugares({ departments: { 15: 'Lima' }, provinces: { 1501: 'Lima', 1505: 'Cañete' }, districts: { 150118: 'Lurigancho', 150507: 'Imperial' } });
  assert.equal(mostrar({ id: 'ubigeo', tipo: 'ubigeo' }, '150118'), '150118 Lurigancho, Lima');
  assert.equal(mostrar({ id: 'ubigeo', tipo: 'ubigeo' }, '150507'), '150507 Imperial, Lima', 'con el departamento, no con la provincia');
  assert.equal(mostrar({ id: 'ubigeo', tipo: 'ubigeo' }, '999999'), '999999');
  conoceLugares({});
});

test('el historial dice qué cambió, no todo lo que se guardó', () => {
  assert.deepEqual(cambiosEntre('continuidad', { ...CIERRE, corte: '2026-12-24T13:00:00Z' }, { ...CIERRE, estado: 'abierta', causas: [] }),
    [{ etiqueta: 'Estado', antes: 'Cerrada', despues: 'Abierta' }, { etiqueta: 'Causas', antes: 'Agua en el local o sin agua, Sin energía', despues: 'Ninguna' }]);
  const salud = { corte: AHORA, nota: '', departamento: '20', dotacion: 40, enfermos: null, internados: 0, criticos: 0, ausentes: 6, viviendasAfectadas: 0, suprimido: true, suprimidos: ['enfermos'] };
  assert.deepEqual(cambiosEntre('salud_personal', salud, { ...salud, suprimido: false, suprimidos: [] }),
    [{ etiqueta: 'Enfermos', antes: 'menos de 5', despues: 'No se sabe' }]);
});
