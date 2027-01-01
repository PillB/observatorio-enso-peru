// Los íconos del mapa de «Cómo amaneció» y qué cerró cada vía. Los casos están escritos a mano.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leyendaIconos, ponIconos, porQueCerradas, senalesDe } from '../../../public/assets/js/tablero/senales.js';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { panelMapa } from '../../../public/assets/js/tablero/temas-vista.js';

const AHORA = Date.parse('2026-12-31T15:00:00Z'), HORA = '2026-12-31T13:00:00Z';
const i = (id, dimension, codigo, mas = {}) => ({ id, dimension, nombre: id, unidad: 'u', fuente: 'f', ambito: { nivel: codigo.length === 6 ? 'distrito' : 'departamento', codigo, nombre: 'X (Y)' }, valor: null, denominador: null, nivel: null, datosHasta: HORA, estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const via = (n, codigo, causa) => i(`tramo:${n}`, 'transporte', codigo, { nombre: `PE-3N, km ${n}+100 a ${n}+200, cerrada por ${causa}. Tramo: Uno - Dos` });
const filasDe = (...indicadores) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: HORA, fuentes: [{ id: 'f', clase: 'reporte', institucion: 'Una', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 48 }], indicadores } }, AHORA);
const FILAS = filasDe(via(1, '200304', 'derrumbe'), via(2, '200304', 'Huaico'), via(3, '200101', 'huaico'), via(4, '040101', 'erosión de plataforma'),
  i('rio-umbral:20', 'rios', '20', { valor: 1, nivel: { original: 'rojo', rango: 3, escala: 'x' } }), i('rio-umbral:15', 'rios', '15', { valor: 1, nivel: { original: 'naranja', rango: 2, escala: 'x' } }));
const CAPAS = leeCapas(FILAS);
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('qué cerró las vías de un departamento: una vez cada causa, la que más se repite primero', () => {
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '20'), 'por huaico y derrumbe');
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '04'), 'por erosión de plataforma');
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '15'), '');
});

test('cada departamento lleva un ícono por cada rojo, y la leyenda dice en cuántos; lo que no llegó dice «s/d», no cero', () => {
  assert.deepEqual(['20', '04', '15'].map((c) => senalesDe(CAPAS, c)), [['via', 'agua'], ['via'], []], 'un río en naranja no lleva ícono');
  assert.equal(texto(leyendaIconos(CAPAS)), 'vía cerrada: 2 emergencia de combustible: s/d huaico o río en rojo: 1');
});

const PAIS = { width: 500, height: 100, departments: [{ code: '20', d: 'M0 0', label: [100, 40] }, { code: '23', d: 'M0 0', label: [200, 90] }] };
test('van debajo del número, uno al lado del otro, y en el borde de abajo suben', () => {
  const van = [...String(ponIconos(PAIS, () => ['via', 'agua'])).matchAll(/translate\(([\d.]+) ([\d.]+)\)/g)].map((m) => [+m[1], +m[2]]);
  assert.deepEqual(van, [[88, 64], [112, 64], [188, 60], [212, 60]]);
});

test('se quitan con su botón, y no salen con un número encima', () => {
  const sitio = { innerHTML: '', childElementCount: 1 };
  const limites = { trae() {}, datos: { pais: PAIS, distritos: {} } }, vivo = mapaVivo({ raiz: () => sitio, limites, avisa() {} });
  const hay = () => { const v = vivo.sigue(FILAS); vivo.pinta(); return [/tb-senal-via/.test(sitio.innerHTML), /data-iconos/.test(panelMapa(v, '', AHORA)), /tb-leyenda-i/.test(panelMapa(v, '', AHORA))]; };
  assert.deepEqual(hay(), [true, true, true]);
  vivo.acciones.iconos();
  assert.deepEqual(hay(), [false, true, false], 'el botón queda para volver a ponerlos');
  vivo.acciones.iconos(); vivo.acciones.kpi('rios');
  assert.deepEqual(hay(), [false, false, false]);
  vivo.acciones.capa('coinciden');
  assert.deepEqual(hay(), [true, true, true]);
});
