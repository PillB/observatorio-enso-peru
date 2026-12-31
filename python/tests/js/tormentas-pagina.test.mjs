// Tormentas en el navegador: la malla, qué se dice a cada hora, los lugares propios y la línea de «Lo que viene».
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import { contorno, descomprime, FUERA, paleta, BANDAS, SIN_DATO, valorEn } from '../../../public/assets/js/tablero/tormentas/malla.js';
import { capitales, decide, dice, dura, enPunto, espera, falta, faltantes, lluviaEn, titulares, tramo, ventanas, vigencia } from '../../../public/assets/js/tablero/tormentas/lectura.js';
import * as L from '../../../public/assets/js/tablero/tormentas/lugares.js';
import { acerca, describe as cuenta, deshace, leyenda, mueve, proyecta, recuadro } from '../../../public/assets/js/tablero/tormentas/mapa.js';
import { aciertos, costo, de10, PLUVIOMETROS } from '../../../public/assets/js/tablero/tormentas/aciertos.js';
import { tarjeta } from '../../../public/assets/js/tablero/publico/tormentas-tarjeta.js';
import { TARJETAS } from '../../../public/assets/js/tablero/tarjetas.js';

const T = (hhmm) => `2026-12-24T${hhmm}:00Z`;
const A = (hhmm) => Date.parse(T(hhmm));
const pares = (...n) => btoa(String.fromCharCode(...n));

/** 2 × 2 celdas de 1°: Piura arriba a la izquierda. `p`: la probabilidad de esa celda en cada ventana. */
function doc(p = [0, 10, 20, 40], extra = {}) {
  const malla = (v) => ({ norte: -5, oeste: -81, paso: 1, filas: 2, columnas: 2, datos: pares(v, 1, 0, 3) });
  const bordes = ['20:30', '21:30', '22:30', '23:30'];
  return {
    demo: false, imagen: { hora: T('20:00') }, generadoEn: T('20:20'), venceEn: T('21:30'),
    ventanas: p.map((v, i) => ({ ventana: i + 1, desde: T(bordes[i]), hasta: i < 3 ? T(bordes[i + 1]) : '2026-12-25T02:30:00Z', malla: malla(v) })),
    distritos: [{ ubigeo: '200101', nombre: 'Piura', p }], capitales: { 20: { total: 65, sinDato: {} }, 24: { total: 13, sinDato: {} } }, ambiente: [], ...extra,
  };
}
const PIURA = [-5.2, -80.6];
/** `a` capitales de Piura y `b` de Tumbes que el satélite no vio en esas ventanas (en todas, si no se dice). */
const ciegas = (a, b = 0, en = '1234') => ({ capitales: { 20: { total: 65, sinDato: a ? { [en]: a } : {} }, 24: { total: 13, sinDato: b ? { [en]: b } : {} } } });

describe('malla', () => {
  it('se descomprime por tramos y se consulta por punto, con los bordes de cada celda', () => {
    const m = { norte: -5, oeste: -81, paso: 0.5, filas: 2, columnas: 300, datos: pares(7, 255, 7, 45, SIN_DATO, 255, 9, 45) };
    const c = descomprime(m);
    assert.deepEqual([c[299], c[300], c[554], c[555]], [7, SIN_DATO, SIN_DATO, 9]);
    assert.equal(valorEn(m, c, -5.0, -81.0), 7);
    assert.equal(valorEn(m, c, -5.5, -81.0), SIN_DATO, 'el borde sur ya es de la fila siguiente');
    for (const [lat, lon] of [[-4.999, -81], [-6, -81], [-5.1, -81.001], [-5.1, 69]]) assert.equal(valorEn(m, c, lat, lon), null, `${lat}, ${lon}`);
  });

  it('una malla cortada no se pinta corrida: falla y dice cuánto falta', () => {
    assert.throws(() => descomprime({ filas: 2, columnas: 3, datos: pares(1, 5) }), /trae 5 celdas y se esperaban 6/);
  });
});

describe('lo que no es un número', () => {
  it('ni «sin dato» ni «fuera» se pintan o se leen como una probabilidad alta', () => {
    const t = paleta(BANDAS), alfa = (v) => t[v * 4 + 3];
    assert.deepEqual([alfa(9), alfa(10) > 0, alfa(FUERA), alfa(SIN_DATO) > 0], [0, true, 0, true]);
    assert.notDeepEqual([...t.subarray(SIN_DATO * 4, SIN_DATO * 4 + 3)], [...t.subarray(95 * 4, 95 * 4 + 3)]);
    const vs = ventanas(doc([SIN_DATO, FUERA, 0, 40]));
    assert.deepEqual(enPunto(vs, ...PIURA), ['sin dato', 'fuera', 0, 40]);
    assert.deepEqual(enPunto(vs, 40, -3), ['fuera', 'fuera', 'fuera', 'fuera']);
    assert.deepEqual([dice(0), dice('sin dato'), dice(null)], ['0 %', 'sin dato', 'sin dato']);
  });

  it('el borde rodea justo las celdas que llegan al porcentaje, y no las que no tienen dato', () => {
    const m = { filas: 2, columnas: 3 };
    assert.equal(contorno([20, 20, 19, 0, 0, SIN_DATO], m, 20), 'M0 0h2M0 1h2M0 0v1M2 0v1');
    assert.equal(contorno([0, 0, 0, 0, 0, FUERA], m, 10), '');
  });

  it('la lluvia de un punto se dice con los bordes de su clase', () => {
    const l = { norte: 0, oeste: -80, paso: 1, filas: 1, columnas: 4, clases: [1, 2.5, 5, 10, 20, 40] }, en = (c) => lluviaEn(l, [0, 3, 6, SIN_DATO], -0.5, -79.5 + c);
    assert.deepEqual([0, 1, 2, 3, 4].map(en), ['menos de 1 mm/h', 'de 5 a 10 mm/h', '40 mm/h o más', 'el satélite no da dato ahí', 'el satélite no da dato ahí']);
  });
});

describe('vigencia', () => {
  it('sirve hasta un segundo antes de vencer, y desde ahí no proyecta nada', () => {
    const d = doc();
    assert.equal(vigencia(d, A('20:22')).clase, 'normal');
    assert.equal(vigencia(d, A('20:45')).clase, 'normal');
    assert.equal(vigencia(d, A('20:46')).clase, 'demora');
    assert.deepEqual([vigencia(d, A('21:30') - 1000).vale, vigencia(d, A('21:30')).vale], [true, false]);
    assert.match(vigencia(d, A('21:30')).texto, /Sin datos desde las 15:00 del jue 24\. No se sabe si hay tormentas/);
  });

  it('si la hora en que vence no se puede leer, no vale: no se sabe hasta cuándo servía', () => {
    for (const venceEn of [undefined, null, '', 'mañana']) assert.deepEqual([vigencia(doc([0, 0, 0, 0], { venceEn }), A('20:22')).vale, vigencia(doc([0, 0, 0, 0], { venceEn }), A('20:22')).clase], [false, 'vencido']);
  });

  it('sin documento no dice que no hay tormentas', () => {
    const v = vigencia(null, A('20:00'));
    assert.equal(v.vale, false);
    assert.match(v.texto, /No se sabe si hay tormentas/);
  });

  it('con el reloj del equipo atrasado no se llama «ahora» a otra hora', () => {
    assert.equal(vigencia(doc(), A('20:15')).vale, true, 'cinco minutos de diferencia son normales');
    const v = vigencia(doc(), A('20:14'));
    assert.equal(v.vale, false);
    assert.match(v.texto, /hora de este equipo está atrasada/);
  });

  it('una ventana que termina mañana lo dice', () => {
    assert.equal(tramo({ desde: T('23:30'), hasta: '2026-12-25T02:30:00Z' }), '18:30 a 21:30', 'el día es el de Lima');
    assert.equal(tramo({ desde: '2026-12-25T03:10:00Z', hasta: '2026-12-25T06:10:00Z' }), '22:10 del jue 24 a 01:10 del vie 25');
    assert.equal(tramo({ desde: '2026-12-25T02:00:00Z', hasta: '2026-12-25T05:00:00Z' }), '21:00 a 00:00', 'las 00:00 cierran el jueves');
    assert.equal(tramo({ desde: '2026-12-25T02:01:00Z', hasta: '2026-12-25T05:01:00Z' }), '21:01 del jue 24 a 00:01 del vie 25');
    const madrugada = doc([0, 0, 0, 40], { imagen: { hora: '2026-12-25T02:50:00Z' } }); // las 21:50 del jueves
    madrugada.ventanas[3] = { ...madrugada.ventanas[3], desde: '2026-12-25T06:20:00Z', hasta: '2026-12-25T09:20:00Z' };
    assert.equal(tramo(ventanas(madrugada)[3]), '01:20 a 04:20 del vie 25', 'empieza y termina mañana: también se dice');
    assert.match(titulares(madrugada, 20)[0].texto, /^De 01:20 a 04:20 del vie 25: 1 capital/);
    assert.deepEqual([falta({ desde: T('22:30') }, A('20:20')), falta({ desde: T('20:20') }, A('20:20'))], ['empieza en 2 h 10 min', 'ya empezó']);
  });
});

describe('decidir por un lugar', () => {
  const con = (p, umbral, minutos, hora) => { const vs = ventanas(doc(p)); return decide(vs, enPunto(vs, ...PIURA), { umbral, minutos }, A(hora)); };

  it('avisa por la primera ventana que llega al umbral y dice hasta cuándo se puede decidir', () => {
    const d = con([0, 10, 20, 40], 40, 180, '20:20');
    assert.deepEqual([d.estado, d.ventana, d.p], ['a_tiempo', 3, 40]);
    assert.match(d.texto, /^40 % de probabilidad de lluvia fuerte a menos de 10 km, de 18:30 a 21:30\. Faltan 3 h 10 min: para tener 3 h, hay que decidir antes de las 15:30\.$/);
    assert.equal(con([0, 10, 20, 40], 20, 60, '20:20').ventana, 2);
    assert.equal(con([0, 10, 20, 39], 40, 60, '20:20').estado, 'tranquilo');
  });

  it('si no alcanza el tiempo que pidió dice cuánto falta, sin dar una orden: en el borde todavía alcanza', () => {
    assert.equal(con([0, 0, 0, 40], 40, 180, '20:30').estado, 'a_tiempo');
    const d = con([0, 0, 0, 40], 40, 180, '20:31');
    assert.equal(d.estado, 'ya');
    assert.match(d.texto, /Faltan 2 h 59 min y usted necesita 3 h\.$/);
    assert.doesNotMatch(d.texto, /ahora/);
    assert.match(con([60, 0, 0, 0], 40, 60, '20:40').texto, /^60 % de probabilidad de lluvia fuerte a menos de 10 km, desde ahora hasta las 16:30\.$/);
  });

  it('ni fuera del mapa ni sin dato es «tranquilo», y lo que sí se ve se dice', () => {
    const vs = ventanas(doc([90, 0, 0, 0]));
    assert.equal(decide(vs, enPunto(vs, -12, -77), { umbral: 20, minutos: 60 }, A('20:20')).estado, 'fuera');
    assert.equal(con([0, SIN_DATO, 0, 0], 20, 60, '20:20').estado, 'sin');
    assert.match(con([0, SIN_DATO, 0, 0], 20, 60, '20:20').texto, /no se sabe si llega a 20 %/);
    assert.deepEqual([con([0, SIN_DATO, 0, 40], 20, 60, '20:20').estado, con([0, SIN_DATO, 0, 40], 20, 60, '20:20').ventana], ['a_tiempo', 3]);
    assert.match(con([0, 0, 0, 0], 20, 60, '20:20').texto, /No descarta lluvia fuerte/);
  });

  it('dice las duraciones como se dicen', () => {
    assert.deepEqual([0, 5, 60, 61, 180].map(dura), ['0 min', '5 min', '1 h', '1 h 1 min', '3 h']);
  });
});

describe('resumen y tarjeta', () => {
  it('«Lo que viene» la tiene en su lista y le pide el documento a la ruta que lo da', async () => {
    const mia = TARJETAS.find((t) => t.id === 'tormentas');
    assert.equal((await mia.carga()).tarjeta, tarjeta);
    assert.equal(new URL(mia.documento, 'https://t.test/tablero/').href, 'https://t.test/api/tablero/tormentas');
  });

  it('primero la ventana que da tiempo, y si nadie llega dice cuál es el más alto', () => {
    const [lejos, pronto] = titulares(doc([0, 0, 0, 40]), 20);
    assert.equal(lejos.texto, 'De 18:30 a 21:30: 1 capital de distrito con 20 % o más de probabilidad de lluvia fuerte a menos de 10 km. La más alta, Piura, 40 %.');
    assert.equal(pronto.texto, 'De 15:30 a 18:30: ninguna capital de distrito llega a 20 % de probabilidad. No descarta lluvia fuerte.');
    assert.match(titulares(doc([0, 0, 25, 0]), 20)[1].texto, /La más alta, Piura, 25 %/, 'la tercera hora también entra en el segundo titular');
  });

  it('lo que el satélite no vio no se cuenta entre los que no llegan', () => {
    const texto = (p, a, b) => titulares(doc(p, ciegas(a, b)), 20)[0].texto;
    assert.match(texto([0, 0, 0, 40], 30, 1), /Piura, 40 %\. De 31 falta dato del satélite\.$/);
    assert.match(texto([0, 0, 0, 0], 30, 1), /: ninguna de las 47 capitales de distrito con dato llega a 20 % de probabilidad\. De 31 no se sabe\.$/);
    const nada = texto([null, null, null, null], 65, 13);
    assert.match(nada, /: no se sabe\. El satélite no dio dato de ninguna capital de distrito\.$/);
  });

  it('a quien le falta una hora no se le quita lo que sí se vio en las otras', () => {
    const una = doc([0, 0, 25, 0], { capitales: { 20: { total: 65, sinDato: { 4: 60, 34: 5 } }, 24: { total: 13, sinDato: { 4: 12, 1234: 1 } } } });
    assert.deepEqual([[3], [2], [0, 1, 2]].map((ks) => capitales(una, ks)), [{ total: 78, sin: 78, ciegas: 78 }, { total: 78, sin: 6, ciegas: 6 }, { total: 78, sin: 6, ciegas: 1 }]);
    assert.deepEqual(capitales(una, [2, 3], '24'), { total: 13, sin: 13, ciegas: 1 });
    const [lejos, pronto] = titulares(una, 20).map((t) => t.texto);
    assert.match(lejos, /: no se sabe\. El satélite no dio dato de ninguna/);
    assert.match(pronto, /: 1 capital de distrito con 20 % o más .* 25 %\. De 6 falta dato/);
    const repartidas = doc([0, 0, 0, 0], { capitales: { 20: { total: 65, sinDato: { 1: 65 } }, 24: { total: 13, sinDato: { 2: 13 } } } });
    assert.match(titulares(repartidas, 20)[1].texto, /: no se sabe\. A todas .* les falta dato del satélite en alguna hora; en lo que sí se vio, ninguna llega a 20 %\.$/);
  });

  it('dice qué modelo del tiempo no llegó', () => {
    const ambiente = [{ fuente: 'NOAA, GFS', corrida: T('12:00') }, { fuente: 'ECMWF, IFS', corrida: null }];
    assert.match(faltantes(doc([0, 0, 0, 0], { ambiente })), /^No llegó ECMWF, IFS:/);
    assert.equal(faltantes(doc()), '');
  });

  it('si ninguna copia dio la corrida que tocaba, dice cuál se usa y no la muestra como la de ahora', () => {
    const con = (...ambiente) => faltantes(doc([0, 0, 0, 0], { ambiente }));
    const gfs = { fuente: 'NOAA, GFS', corrida: T('12:00'), copia: 'Google' }, sin = { fuente: 'ECMWF, IFS', corrida: null, tocaba: T('06:00') };
    assert.equal(con({ ...gfs, tocaba: T('18:00') }), 'De NOAA, GFS se usa un pronóstico más viejo, el de las 07:00 del jue 24: el de las 13:00 del jue 24 no llegó de ninguna copia.');
    assert.equal(con(gfs, sin), 'No llegó ECMWF, IFS de ninguna copia: a 3 horas o más acierta menos que lo que dice la tabla.');
    assert.match(con({ ...gfs, tocaba: T('18:00') }, sin), /^No llegó ECMWF, IFS de ninguna copia: .* De NOAA, GFS se usa un pronóstico más viejo/);
    assert.equal(con(gfs), '', 'la segunda copia de la misma corrida es la misma corrida: no hay nada que avisar');
  });

  it('pide otra vez cuando toca el cálculo siguiente, y cada vez menos si no llega nada', () => {
    const minutos = (hora, seguidas) => espera(doc(), A(hora), seguidas) / 60e3; // el documento es de las 20:20
    assert.deepEqual([minutos('20:21', 0), minutos('20:33', 0)], [13, 2]);
    assert.deepEqual([1, 2, 3, 50].map((n) => minutos('20:40', n)), [4, 8, 10, 10]);
    assert.equal(espera(null, A('20:40'), 0) / 60e3, 2);
  });

  it('al lado del porcentaje va lo que cuesta elegirlo', () => {
    assert.deepEqual([0, 9.9, 10, 66, 90, 90.1, 95, null].map(de10), ['0 de cada 100', '10 de cada 100', '1 de cada 10', '7 de cada 10', '9 de cada 10', '90 de cada 100', '95 de cada 100', 'sin casos']);
    const x = (vistasPct, falsasPct, tiempoAvisadoPct = 1) => [{ desdePct: 20, vistasPct, falsasPct, tiempoAvisadoPct }];
    const con = (costa, fiabilidad = []) => ({ modelo: { fiabilidad, conTiempo: { costa, peru: x(66, 69) } } });
    assert.match(costo(con(x(80, 60)), 20), /8 de cada 10 lluvias fuertes en la costa y 7 de cada 10 en todo el Perú\. En 6 de cada 10 marcas en la costa y 7 de cada 10 en todo el Perú no llega lluvia fuerte\.$/);
    assert.match(costo(con(x(0, null)), 20), /0 de cada 100 lluvias fuertes en la costa y .* En 7 de cada 10 marcas en todo el Perú no llega/, 'sin marcas no hay cuántas sobran');
    assert.equal(costo(con(x(80, 60)), 30), '', 'sin su fila no se inventa un número');
    const nunca = costo(con(x(0, 100, 0)), 20);
    assert.match(nunca, /^Con 20 % se anuncian, 3 horas antes, 7 de cada 10 lluvias fuertes en todo el Perú\. En 7 de cada 10 marcas en todo el Perú no llega lluvia fuerte\. Cuánto acierta en la costa con 20 % no se sabe/);
    // 6000 veces dijo 55 % y ocurrió 50 %; 2000 veces dijo 75 % y ocurrió 90 %: (3000 + 1800) / 8000 = 60 %.
    assert.match(costo(con(x(80, 60), [[45, 0, 9000], [55, 50, 6000], [75, 90, 2000]]), 20), / Cuando dijo 50 % o más de 3 a 6 horas antes, llovió fuerte ahí 6 de cada 10 veces\.$/);
    assert.doesNotMatch(costo(con(x(80, 60), [[55, 50, 999]]), 20), /Cuando dijo/, 'con pocos casos se calla');
  });

  it('lo que casi nunca se marcó en la prueba no se muestra como «100 de cada 100»', () => {
    const fila = (desdePct, tiempoAvisadoPct) => ({ desdePct, empiezan: 8, diasConLluvia: 4, vistasPct: 0, vistasRango: [0, 0], falsasPct: 100, tiempoAvisadoPct });
    const zonas = { costa: [fila(20, 0.1), fila(50, 0)], peru: [fila(20, 1), fila(50, 1)] };
    const t = String(aciertos({ evento: { mmH: 5, radioKm: 10 }, ventanas: doc().ventanas, comprobacion: null, modelo: { dias: 1, diasExamen: 1, fiabilidad: [], conTiempo: zonas, validacion: zonas } }, 20));
    const [costa, peru] = t.split('Todo el Perú:');
    assert.match(costa, /50 %<\/th><td colspan="2">No se sabe: en esos días casi nunca se llegó a 50 %<\/td><td>casi nada<\/td>/);
    assert.deepEqual([costa, peru].map((x) => x.split('100 de cada 100').length - 1), [1, 2]);
  });

  it('donde el examen salió peor se publica el examen y se dice qué daba la otra prueba', () => {
    const filas = (vistasPct) => [{ desdePct: 20, empiezan: 8, diasConLluvia: 4, vistasPct, vistasRango: [0, 60], falsasPct: 77, tiempoAvisadoPct: 1 }];
    const con = (costa) => ({ evento: { mmH: 10, radioKm: 10 }, ventanas: doc().ventanas, comprobacion: null,
      modelo: { dias: 108, diasExamen: 26, fiabilidad: [], conTiempo: { costa: filas(costa), peru: filas(59) }, validacion: { costa: filas(70), peru: filas(59) } } });
    const peor = String(aciertos(con(37.5), 20));
    assert.match(peor, /En la costa se publica el examen, hecho en 26 días .* con 20 % se anunciaban 7 de cada 10 lluvias fuertes en la costa\./);
    assert.match(peor, /4 de cada 10/);
    assert.doesNotMatch(String(aciertos(con(70), 20)), /examen/);
  });

  it('dibuja lo dicho contra lo ocurrido: arriba es más, y un tramo con pocos casos no sale ni en el dibujo ni en la tabla', () => {
    const filas = [{ desdePct: 20, empiezan: 8, diasConLluvia: 4, vistasPct: 50, vistasRango: [0, 60], falsasPct: 77, tiempoAvisadoPct: 1 }], zonas = { costa: filas, peru: filas };
    const con = (fiabilidad) => String(aciertos({ evento: { mmH: 5, radioKm: 10 }, ventanas: doc().ventanas, comprobacion: null,
      modelo: { dias: 1, diasExamen: 1, fiabilidad, conTiempo: zonas, validacion: zonas } }, 20));
    const t = con([[10, 11, 5000], [40, 25, 1000], [82.9, 87.4, 999]]);
    const puntos = [...t.matchAll(/class="to-f-punto" cx="([\d.]+)" cy="([\d.]+)"/g)].map((x) => x.slice(1).map(Number));
    assert.equal(puntos.length, 2, 'el de 999 casos se calla');
    // De un punto al otro: 30 más dicho, a la derecha; 14 más ocurrido, hacia arriba (en un SVG, menos).
    assert.deepEqual([puntos[1][0] - puntos[0][0], puntos[1][1] - puntos[0][1]], [30, -14]);
    const [, x0, y0, x1, y1] = t.match(/class="to-f-justo" d="M([\d.]+) ([\d.]+)L([\d.]+) ([\d.]+)"/).map(Number);
    const enLaDiagonal = (x) => y0 + ((x - x0) * (y1 - y0)) / (x1 - x0);
    assert.ok(puntos[0][1] < enLaDiagonal(puntos[0][0]) && puntos[1][1] > enLaDiagonal(puntos[1][0]), 'dijo 10 y ocurrió 11: por encima; dijo 40 y ocurrió 25: por debajo');
    assert.match(t, /Donde más se aparta, dijo 40 % y ocurrió 25 %\./);
    assert.match(t, /<th scope="row">40 %<\/th><td>25 %<\/td>/);
    assert.doesNotMatch(t, /83 %|87 %/);
    assert.doesNotMatch(con([[10, 11, 5000]]), /to-fiable/, 'un punto solo no es un dibujo');
  });

  it('lo que midieron los pluviómetros es lo del informe, y cada porcentaje que se ofrece dice lo suyo', () => {
    const { senamhiMezcla: s } = JSON.parse(readFileSync(new URL('../../../docs/tablero/prueba-tormentas.json', import.meta.url), 'utf8'));
    const { fuertes, vistasPct } = s.vioElSatelite.peru;
    assert.deepEqual(PLUVIOMETROS, { estaciones: s.estaciones, desde: s.desde, hasta: s.hasta, fuertes, vioElSatelite: vistasPct,
      marcadas: Object.fromEntries(L.UMBRALES.map((u) => [u, [s.anunciado[u].peru.vistasPct, s.anunciado[u].peru.vioEnSecoPct]])) });
    const filas = L.UMBRALES.map((desdePct) => ({ desdePct, empiezan: 8, diasConLluvia: 4, vistasPct: 50, vistasRango: [0, 60], falsasPct: 77, tiempoAvisadoPct: 1 })), zonas = { costa: filas, peru: filas };
    for (const u of L.UMBRALES) {
      const t = String(aciertos({ evento: { mmH: 5, radioKm: 10 }, ventanas: doc().ventanas, comprobacion: null, modelo: { dias: 1, diasExamen: 1, fiabilidad: [], conTiempo: zonas, validacion: zonas } }, u));
      const [vistas, secos] = PLUVIOMETROS.marcadas[u].map(de10);
      assert.ok(t.includes(`Marcando desde ${u} %, en ${vistas} hubo una marca`) && t.includes(`en ${secos} casos sin lluvia`), t);
    }
  });

  it('si en vivo aciertan menos que lo habitual, dice «peor»', () => {
    const filas = [{ desdePct: 20, empiezan: 8, diasConLluvia: 4, vistasPct: 50, vistasRango: [0, 60], falsasPct: 77, tiempoAvisadoPct: 1 }], zonas = { costa: filas, peru: filas };
    const con = (mejoraPct, mejoraRango) => String(aciertos({ evento: { mmH: 10, radioKm: 10 }, ventanas: doc().ventanas,
      comprobacion: { desde: '2026-12-01', hasta: '2026-12-23', emitidos: 9, esperados: 9, diasConLluvia: 30, mejoraPct, mejoraRango },
      modelo: { dias: 1, diasExamen: 1, fiabilidad: [], conTiempo: zonas, validacion: zonas } }, 20));
    assert.match(con(12.5, [3, 20]), /fue 12\.5 % mejor que decir lo habitual a esa hora \(rango 3 a 20\)/);
    assert.match(con(-4, [-9, 1]), /fue 4 % peor que decir lo habitual a esa hora \(rango -9 a 1\)/);
    assert.match(con(0, [-2, 2]), /fue igual que decir lo habitual/);
  });

  it('la línea cuenta las sedes que llegan y no calla las que no se pudieron ver', () => {
    const sedes = [{ nombre: 'A', lat: PIURA[0], lon: PIURA[1] }, { nombre: 'B', lat: -6.5, lon: -79.5 }, { nombre: 'C' }];
    assert.deepEqual(tarjeta(doc([0, 0, 20, 40]), sedes, A('20:22')), {
      texto: 'Lluvia fuerte, 20 % de probabilidad o más: 1 de 3 sedes, de 17:30 a 21:30; 1 sin dato', hay: true, enlace: '#/publico/tormentas' });
    assert.match(tarjeta(doc([90, 0, 0, 0]), sedes, A('20:31')).texto, /1 de 3 sedes, de ahora a las 16:30; 1 sin dato$/);
    const no = tarjeta(doc([0, 0, 0, 19]), sedes, A('20:22'));
    assert.deepEqual([no.hay, no.texto], [false, 'Lluvia fuerte: ninguna de 2 sedes con dato llega a 20 % hasta las 21:30; 1 sin dato']);
    const ciegos = [SIN_DATO, SIN_DATO, SIN_DATO, SIN_DATO];
    assert.equal(tarjeta(doc(ciegos), Array(4).fill(sedes[0]), A('20:22')).texto, 'Lluvia fuerte: no se sabe, falta dato de 4 sedes');
    assert.equal(tarjeta(doc(ciegos), [sedes[0]], A('20:22')).texto, 'Lluvia fuerte: no se sabe, falta dato de 1 sede');
    assert.equal(tarjeta(doc([0, 0, 0, 0]), sedes.slice(0, 2), A('20:22')).texto, 'Lluvia fuerte: ninguna de 2 sedes llega a 20 % hasta las 21:30');
    assert.match(tarjeta(doc([0, SIN_DATO, 0, 0]), sedes, A('20:22')).texto, /; 2 sin dato$/);
  });

  it('sin sedes, la línea cuenta distritos', () => {
    assert.equal(tarjeta(doc([0, 0, 0, 40], ciegas(12)), [], A('20:22')).texto, 'Lluvia fuerte, 20 % de probabilidad o más: 1 distrito, de 18:30 a 21:30; 12 sin dato');
    const no = tarjeta(doc([0, 0, 0, 0]), [], A('20:22'));
    assert.deepEqual([no.hay, no.texto], [false, 'Lluvia fuerte: ninguno de 78 distritos llega a 20 % hasta las 21:30']);
    assert.equal(tarjeta(doc([0, 0, 0, 0], ciegas(65, 13)), [], A('20:22')).texto, 'Lluvia fuerte: no se sabe, falta dato de 78 distritos');
  });

  it('la línea vencida, sin documento o con el reloj corrido no trae un número que leer', () => {
    for (const [d, hora, dice_] of [[doc([90, 90, 90, 90]), '21:30', /desde las 15:00 del jue 24: no se sabe/], [null, '20:22', /todavía no llega/], [doc([90, 90, 90, 90], { demo: true }), '20:22', /ejemplo/], [doc(), '20:14', /está atrasada/]]) {
      const t = tarjeta(d, [], A(hora));
      assert.deepEqual([t.hay, /%/.test(t.texto)], [false, false]);
      assert.match(t.texto, dice_);
    }
  });

  it('la línea cabe en 95 letras con la red entera', () => {
    const muchas = [...Array(340).fill({ lat: PIURA[0], lon: PIURA[1] }), ...Array(340).fill({})];
    const largos = [[0, 0, 0, 40], [0, 0, 0, 0]].flatMap((p) => [muchas, []].map((s) => tarjeta(doc(p, { capitales: { 20: { total: 1891, sinDato: { 1234: 1190 } } } }), s, A('20:22')).texto));
    assert.ok(Math.max(...largos.map((t) => t.length)) <= 95, largos.map((t) => `${t.length} ${t}`).join('\n'));
  });
});

describe('lugares propios', () => {
  const caja = (valor) => { const m = new Map(valor === undefined ? [] : [['tormentas-lugares/1', valor]]); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) }; };

  it('lo que se guarda se vuelve a leer, y lo dañado no rompe la página', () => {
    const c = caja(), estado = { umbral: 40, minutos: 60, lugares: [{ nombre: 'Bodega', lat: -5.2, lon: -80.6 }] };
    assert.equal(L.guarda(estado, c), true);
    assert.deepEqual(L.lee(c), estado);
    for (const malo of ['{', 'null', '[]', '{"umbral":33,"minutos":"x","lugares":"no"}', '{"lugares":[{"nombre":"x","lat":"a"},null]}']) {
      assert.deepEqual(L.lee(caja(malo)), { umbral: 20, minutos: 180, lugares: [] }, malo);
    }
    assert.equal(L.guarda(estado, { setItem() { throw new Error('lleno'); } }), false);
    assert.equal(L.guarda(estado, { setItem() {}, getItem: () => null }), false, 'hay navegadores que aceptan y no guardan');
  });

  it('una lista vacía que no se pudo escribir borra la que había; lo demás se queda como estaba', () => {
    const con = JSON.stringify({ umbral: 40, minutos: 60, lugares: [{ nombre: 'Bodega', lat: -5.2, lon: -80.6 }] });
    const lleno = () => { throw new Error('lleno'); }, vacia = { umbral: 40, minutos: 60, lugares: [] };
    for (const setItem of [lleno, () => {}]) {
      const c = caja(con);
      assert.equal(L.guarda(vacia, { ...c, setItem }), false);
      assert.deepEqual(L.lee(c).lugares, []);
      const d = caja(con);
      assert.equal(L.guarda({ ...vacia, lugares: [{ nombre: 'Otra', lat: -5, lon: -80 }] }, { ...d, setItem }), false);
      assert.equal(L.lee(d).lugares[0].nombre, 'Bodega');
    }
    const sin = caja(JSON.stringify({ ...vacia, minutos: 120 }));
    L.guarda(vacia, { ...sin, setItem: lleno });
    assert.equal(L.lee(sin).umbral, 40, 'sin lugares que borrar, el porcentaje guardado no se pierde');
    const terco = caja(con);
    assert.equal(L.guarda(vacia, { ...terco, setItem: lleno, removeItem: lleno }), false);
    assert.equal(L.lee(terco).lugares.length, 1);
  });

  it('dos pestañas: vale lo que hizo cada una, se haya podido guardar o no', () => {
    const [a, b, c, d] = ['A', 'B', 'C', 'D'].map((nombre) => ({ nombre, lat: -5, lon: -80 })), con = (umbral, minutos, ...lugares) => ({ umbral, minutos, lugares });
    // Esta leyó A y B, quitó B y agregó C sin poder guardar; la otra, mientras tanto, quitó A y agregó D.
    assert.deepEqual(L.junta(con(20, 180, a, b), con(20, 180, a, c), con(20, 180, b, d)), con(20, 180, d, c));
    assert.deepEqual(L.junta(con(20, 180), con(30, 180), con(20, 60)), con(30, 60), 'el porcentaje de esta y los minutos de la otra');
    assert.deepEqual(L.junta(con(20, 180, a), con(20, 180, a, c), con(20, 180, a, c)), con(20, 180, a, c), 'las dos agregaron el mismo: queda una vez');
  });

  it('un CSV sale y entra igual, con comas, comillas y punto y coma', () => {
    const lista = [{ nombre: 'Bodega "La Unión", Sullana', lat: -4.9, lon: -80.6875 }, { nombre: 'Colegio', lat: -12.05, lon: -77.04 }];
    assert.deepEqual(L.deCsv(L.aCsv(lista)), { buenos: lista, malas: [] });
    assert.deepEqual(L.deCsv('\uFEFFnombre;latitud;longitud\r\nTienda;-5,2;-80,6\r\n;-5;-80\r\nMadrid;40,4;-3,7\r\n'), { buenos: [{ nombre: 'Tienda', lat: -5.2, lon: -80.6 }], malas: [3, 4] });
  });

  it('un nombre que una hoja de cálculo leería como fórmula se guarda sin ella', () => {
    assert.equal(L.lugar({ nombre: '=HYPERLINK("http://x")', lat: -5, lon: -80 }).nombre, 'HYPERLINK("http://x")');
    assert.equal(L.lugar({ nombre: ' =+-@ ', lat: -5, lon: -80 }), null);
    assert.equal(L.lugar({ nombre: '\r=1+1\u202Eabc\n', lat: -5, lon: -80 }).nombre, '1+1 abc', 'ni escondida detrás de un signo que no se ve');
    // El corte a 80 letras puede caer en un espacio: el lugar releído se llamaba distinto y «Quitar» decía «Se quitó» sin quitarlo.
    const largo = L.lugar({ nombre: `${'x'.repeat(79)} y más`, lat: -5, lon: -80 });
    assert.deepEqual(L.lugar(largo), largo);
  });

  it('las coordenadas se pegan como las copia un mapa', () => {
    for (const t of ['-5.19, -80.63', '-5.19,-80.63', '-5,19; -80,63', ' -5,19  -80,63 ', '-5.19\t-80.63']) {
      const l = L.lugar({ nombre: 'X', ...L.coordenadas(t) });
      assert.deepEqual([l?.lat, l?.lon], [-5.19, -80.63], t);
    }
    for (const t of ['', '-5.19', '-80.63, -5.19', '1 2 3', 'Piura']) assert.equal(L.lugar({ nombre: 'X', ...L.coordenadas(t) }), null, t);
  });

  it('cada porcentaje que se ofrece tiene su fila en la tabla de aciertos', async () => {
    const { readFileSync } = await import('node:fs');
    const ejemplo = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/tormentas.json', import.meta.url), 'utf8'));
    for (const zona of ['costa', 'peru']) assert.deepEqual(ejemplo.modelo.conTiempo[zona].map((x) => x.desdePct), L.UMBRALES);
  });

  it('cada lugar que se quiso agregar entró, ya estaba, venía repetido o no cupo, y el mensaje cuenta los cuatro', () => {
    const agencia = (i) => ({ nombre: `Agencia ${i}`, lat: -5, lon: -80 });
    const uno = agencia(1), archivo = Array.from({ length: 800 }, (_, i) => agencia(i + 1));
    const dice_ = (lista, nuevos) => { const r = L.agrega(lista, nuevos); return [r.lugares.length, L.resumen(r)]; };
    assert.deepEqual(dice_([], [uno]), [1, 'Agregado a sus lugares.']);
    assert.deepEqual(dice_([], archivo.slice(0, 3)), [3, 'Agregados 3 lugares a sus lugares.']);
    assert.deepEqual(dice_([uno], [uno]), [1, 'No se agregó: ya estaba en su lista.']);
    assert.deepEqual(dice_([uno], [uno, { ...uno, lat: -5.1 }]), [2, 'Entraron 1 de 2. 1 ya estaba en su lista.']);
    assert.deepEqual(dice_([], archivo), [500, 'Entraron 500 de 800. Su lista llegó a 500 lugares, el máximo: 300 no se vigilan, desde «Agencia 501».']);
    assert.deepEqual(dice_(archivo.slice(0, 499), archivo.slice(490, 501)), [500, 'Entraron 1 de 11. 9 ya estaban en su lista. Su lista llegó a 500 lugares, el máximo: no se vigila «Agencia 501».']);
    assert.deepEqual(dice_(archivo.slice(0, 500), [agencia(501)]), [500, 'No se agregó: su lista llegó a 500 lugares, el máximo. Quite alguno para agregar otro.']);
    assert.deepEqual(dice_(archivo.slice(0, 500), [uno]), [500, 'No se agregó: ya estaba en su lista.'], 'con la lista llena, lo que ya estaba no es una falta de sitio');
    assert.deepEqual(dice_([uno], []), [1, 'No se agregó ningún lugar.']);
    // Una fila repetida en el archivo no «ya estaba en su lista»: si no cupo la primera, ese lugar no se vigila.
    assert.deepEqual(dice_(archivo.slice(0, 500), [agencia(501), agencia(501)]), [500, 'Entraron 0 de 2. 1 venía repetido. Su lista llegó a 500 lugares, el máximo: no se vigila «Agencia 501».']);
    assert.deepEqual(dice_([], [uno, uno, uno]), [1, 'Entraron 1 de 3. 2 venían repetidos.']);
  });

  it('busca sin tildes, por varias palabras y primero lo que empieza así', () => {
    const lista = L.prepara({ schema: 'lugares-osm/1', tipos: ['mercado', 'colegio'], distritos: ['Sullana', 'Piura'],
      lugares: 'Gran Mercado Unión\t0\t0\t-48000\t-806000\nUnión\t1\t1\t-52000\t-806000\nMercado Unión\t0\t0\t-49000\t-807000' });
    const nombres = (t) => L.busca(lista, t).lugares.map((l) => l.nombre);
    assert.deepEqual(nombres('union'), ['Unión', 'Mercado Unión', 'Gran Mercado Unión']);
    assert.deepEqual(nombres('mercado sullana'), ['Mercado Unión', 'Gran Mercado Unión']);
    assert.deepEqual(nombres('un'), []);
    assert.deepEqual([L.busca(lista, 'union', 1).total, L.busca(lista, 'union', 1).lugares.length], [3, 1]);
    assert.deepEqual([lista[1].lat, lista[1].lon], [-5.2, -80.6]);
    assert.throws(() => L.prepara({ schema: 'otra/2' }), /lista de lugares desconocida/);
  });
});

describe('mapa', () => {
  const base = { width: 600, height: 900, lonLat: { lon0: -82, lat1: 1, k: 45, cos: 0.98 }, departments: [{ code: '20', d: 'M100 200L160 200L160 260L100 260Z' }] };

  it('tocar un punto devuelve el mismo punto', () => {
    const [x, y] = proyecta(base, -5.2, -80.6), [lat, lon] = deshace(base, x, y);
    assert.ok(Math.abs(lat + 5.2) < 1e-9 && Math.abs(lon + 80.6) < 1e-9);
    assert.ok(proyecta(base, -6, -80)[1] > proyecta(base, -5, -80)[1], 'el sur va abajo');
  });

  it('el acercamiento no se sale del mapa y el departamento queda centrado', () => {
    assert.deepEqual(recuadro(base, '99'), [0, 0, 600, 900]);
    assert.deepEqual(recuadro(base, '20'), [85, 185, 90, 90]);
    assert.deepEqual(acerca([0, 0, 600, 900], 1.67, base), [0, 0, 600, 900]);
    const [x, y, w, h] = acerca([560, 860, 40, 40], 0.5, base);
    assert.ok(w === 40 && x + w <= 600 && y + h <= 900);
  });

  it('las flechas corren el mapa un tercio y se detienen en el borde', () => {
    assert.deepEqual(mueve([100, 100, 90, 90], [1, 0], base), [130, 100, 90, 90]);
    assert.deepEqual(mueve([10, 800, 90, 90], [-1, 1], base), [0, 810, 90, 90]);
    assert.deepEqual(mueve([0, 0, 600, 900], [1, 1], base), [0, 0, 600, 900]);
  });

  it('una tormenta se cuenta en palabras: rumbo, si crece y cuánto llueve', () => {
    const t = { id: 3, rumbo: 'oeste', velocidadKmH: 25, tendencia: 'crece', maximoMmH: 40, areaKm2: 300 };
    assert.equal(cuenta(t), 'Tormenta 3: va al oeste a 25 km/h, crece; hasta 40 mm/h en 300 km²');
    assert.match(cuenta({ ...t, rumbo: null, tendencia: null }), /casi no se mueve, recién aparece/);
  });
});

describe('leyenda', () => {
  it('nombra el gris solo si hay celdas sin dato: un hueco no es un lugar seco', () => {
    for (const k of [-1, 3]) {
      assert.match(String(leyenda(k, [1, 2.5, 5, 10, 20, 40], true, 15)), /Sin dato/);
      assert.doesNotMatch(String(leyenda(k, [1, 2.5, 5, 10, 20, 40], false, 15)), /Sin dato/);
    }
    assert.match(String(leyenda(3, [1, 2.5, 5, 10, 20, 40], false, 15)), /Borde de 15 %/);
  });
});
