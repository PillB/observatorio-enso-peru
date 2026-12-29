// El radar en la página: qué dice de Piura y de Lima a cada hora, y qué no puede decir.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import { acierta, cuantosSinSaber, describe as describeMancha, enCiudad, enLugar, listaDeManchas, ningunoConLluvia, porcentajes, sinSaber, vigencia } from '../../../public/assets/js/tablero/tormentas/radar.js';
import { FUTURA, leyendaDeRadar } from '../../../public/assets/js/tablero/tormentas/radar-mapa.js';
import { LLUVIA } from '../../../public/assets/js/tablero/tormentas/malla.js';

const EJEMPLO = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/radar.json', import.meta.url), 'utf8'));
const IMAGEN = Date.parse('2026-12-28T20:00:00Z'), MIN = 60e3; // 15:00 en Lima
const A = (m) => IMAGEN + m * MIN;
const z = (m) => new Date(A(m)).toISOString().replace('.000Z', 'Z');
const llega = (m, maximoMmH = 12, aparta = 20) => ({ hora: z(m), entre: m ? [z(m - aparta), z(m + aparta)] : null, yaLlueve: m === 0, maximoMmH });
/** Un documento con el radar de Piura y, en su ciudad, lo que se pida. */
const doc = (ciudad = {}, otra = {}) => ({ ...EJEMPLO, radares: [{ ...EJEMPLO.radares[0], ciudad: { nombre: 'Piura', punto: [-5.2, -80.6], lluvia: null, fuerte: null, seSabeHasta: z(135), p: { lluvia: [], fuerte: [] }, ...ciudad }, ...otra }] });

describe('lo que se dice de una ciudad', () => {
  const casos = [
    [{ lluvia: llega(40), fuerte: llega(60, 16) }, 'Lluvia fuerte entre las 15:40 y las 16:20, hasta 16 mm/h', true, z(60)],
    [{ lluvia: llega(30, 16), fuerte: llega(60, 16) }, 'Lluvia en cualquier momento hasta las 15:50; después, lluvia fuerte entre las 15:40 y las 16:20, hasta 16 mm/h', true, z(30)],
    [{ lluvia: llega(70, 3), fuerte: llega(110, 16) }, 'Podría llegar lluvia entre las 15:50 y las 16:30; después, podría llegar lluvia fuerte entre las 16:30 y las 17:10, hasta 16 mm/h; a más de una hora de la imagen es poco seguro', true, z(70)],
    [{ fuerte: llega(61, 16) }, 'Podría llegar lluvia fuerte entre las 15:41 y las 16:21, hasta 16 mm/h; a más de una hora de la imagen es poco seguro', true, z(61)],
    [{ lluvia: llega(0, 9), fuerte: llega(0, 9) }, 'A las 15:00 había lluvia fuerte cerca, hasta 9 mm/h', true, null],
    [{ lluvia: llega(0, 9), fuerte: llega(40, 9) }, 'A las 15:00 ya llovía cerca; lluvia fuerte entre las 15:20 y las 16:00, hasta 9 mm/h', true, null],
    [{ lluvia: llega(32, 3) }, 'Lluvia en cualquier momento hasta las 15:52, hasta 3 mm/h', true, z(32)],
    [{ lluvia: llega(2, 3, 10) }, 'Habría llegado lluvia entre las 14:52 y las 15:12, hasta 3 mm/h', true, null],
    [{ lluvia: llega(30, 4, 10), fuerte: llega(90, 29, 35) }, 'Lluvia entre las 15:20 y las 15:40; después, podría llegar lluvia fuerte entre las 15:55 y las 17:05, hasta 29 mm/h; a más de una hora de la imagen es poco seguro', true, z(30)],
    [{ lluvia: llega(2, 4, 10), fuerte: llega(50, 29, 20) }, 'Habría llegado lluvia entre las 14:52 y las 15:12; después, lluvia fuerte entre las 15:30 y las 16:10, hasta 29 mm/h', true, z(50)],
    [{}, 'El radar no ve lluvia que llegue antes de las 17:15', false, null],
    [{ seSabeHasta: z(0) }, 'No se sabe: el aire que llega viene de donde el radar no alcanza a ver', false, null],
  ];
  for (const [ciudad, texto, hay, hora] of casos) {
    it(texto, () => {
      const c = enCiudad(doc(ciudad), 'PIU', A(12));
      assert.deepEqual([c.texto, c.hay, c.hora, c.vale], [texto, hay, hora, true]);
    });
  }

  it('sin documento, sin ese radar o vencido no dice que no llueve', () => {
    for (const [d, clave, ahora, texto] of [[null, 'LIM', A(10), 'Todavía no hay predicción con radar'], [doc(), 'LIM', A(10), 'Este radar no tiene imágenes recientes'],
      [doc(), 'PIU', A(135), 'Sin radar desde las 15:00'], [doc(), 'PIU', A(24 * 60), 'Sin radar desde las 15:00 del lun 28']]) {
      assert.deepEqual(enCiudad(d, clave, ahora), { texto, hay: false, hora: null, vale: false, detalle: [] });
    }
  });

  it('de un radar al que no se le puede creer dice por qué, y no que falten imágenes, aunque el otro sí hable', () => {
    const d = { ...doc(), sinComprobar: ['LIM'], ultimas: { ...EJEMPLO.ultimas, LIM: z(5) } };
    assert.deepEqual(enCiudad(d, 'LIM', A(10)), { texto: 'Todavía no damos predicción con este radar: marca lluvia donde el satélite no ve ninguna', hay: false, hora: null, vale: false, detalle: [] });
    assert.equal(enCiudad(d, 'PIU', A(10)).vale, true);
    assert.equal(vigencia({ ...d, radares: [] }, 'LIM', A(24 * 60)).sinComprobar, true, 'no vence: no es un dato viejo');
  });

  it('pasada la hora hasta la que se sabe, deja de decir que no llega nada', () => {
    const [r] = doc({ seSabeHasta: z(45) }).radares;
    assert.equal(enLugar(r, r.ciudad, A(44)).estado, 'nada');
    assert.equal(enLugar(r, r.ciudad, A(45)).estado, 'sin');
  });
});

describe('la lista de manchas dice lo que no trae', () => {
  const [r] = EJEMPLO.radares, con = (n, vistas = n) => listaDeManchas({ ...r, manchas: Array(n).fill(r.manchas[0]), manchasVistas: vistas });
  for (const [n, vistas, titulo, nota] of [
    [3, 3, 'Las 3 manchas', ''],
    [16, 16, 'Las 16 manchas', ''],
    [17, 17, 'Las 17 manchas', 'En la imagen llevan flecha las 15 más intensas.'],
    [40, 41, 'Las 40 más intensas de 41 manchas', 'En la imagen llevan flecha las 15 más intensas. La otra solo está pintada en el mapa.'],
    [40, 50, 'Las 40 más intensas de 50 manchas', 'En la imagen llevan flecha las 15 más intensas. Las otras 10 solo están pintadas en el mapa.'],
  ]) it(`${n} de ${vistas}`, () => assert.deepEqual(con(n, vistas), { titulo, nota }));
});

describe('con una sola imagen', () => {
  const una = doc({ seSabeHasta: z(0) }, { imagenes: 1, manchas: [{ ...EJEMPLO.radares[0].manchas[0], rumbo: null, tendencia: null, velocidadKmH: 0, futuro: [] }] });
  it('no dice que la lluvia esté quieta ni que no llegue', () => {
    const c = enCiudad(una, 'PIU', A(9));
    assert.equal(c.texto, 'Todavía no se sabe: con una sola imagen no se ve hacia dónde va la lluvia');
    assert.match(c.detalle[1].valor, /^todavía no se sabe hacia dónde va ni si crece, hasta/);
    const [r] = doc({}, { imagenes: 2 }).radares, m = { ...r.manchas[0], rumbo: 'oeste', velocidadKmH: 30 };
    assert.match(describeMancha(r, { ...m, tendencia: null }), /^iba al oeste a 30 km\/h, todavía no se sabe si crece, /);
    assert.match(describeMancha(r, { ...m, tendencia: 'recién aparece' }), /^iba al oeste a 30 km\/h, recién aparecía, /);
  });
});

describe('de cuántos distritos no se sabe', () => {
  const de = (n, imagenes = 5) => sinSaber({ distritosVistos: 108, imagenes }, n);
  it('lo dice con su motivo, y calla solo si se sabe de todos', () => {
    assert.equal(de(0), '');
    assert.match(de(37), /^De 37 de las 108 capitales de distrito a su alcance no se sabe: están detrás de un cerro/);
    assert.match(de(108, 1), /^De las 108 capitales .* no se sabe si llegará lluvia: con una sola imagen/);
  });
  it('son más cuanto más vieja es la imagen', () => {
    const d = doc({}, { distritosSinSaber: [37, 40, 50, 60] }), [r] = d.radares;
    assert.deepEqual([0, 44, 45, 74, 75, 104, 105, 134].map((m) => cuantosSinSaber(r, d.ventanas, A(m))), [37, 37, 40, 40, 50, 50, 60, 60]);
    assert.match(enCiudad(d, 'PIU', A(80)).detalle.at(-1).valor, /; de 50 no se sabe$/);
  });
  it('donde no se ve lluvia, dice hasta qué hora se sabe', () => {
    const dice = (sinSaberDe, m) => ningunoConLluvia(doc({}, { distritos: [], distritosVistos: 108, distritosSinSaber: sinSaberDe }).radares[0], EJEMPLO.ventanas, A(m));
    const de = (x) => `En ninguna de las ${x} capitales de distrito a su alcance se veía lluvia cerca, ni se ve llegar antes de las `;
    assert.equal(dice([49, 55, 65, 70], 10), `${de('otras 59')}15:45 (en 38 de ellas, antes de las 17:15).`);
    assert.equal(dice([49, 55, 65, 70], 80), `${de('otras 43')}16:45 (en 38 de ellas, antes de las 17:15).`);
    assert.equal(dice([49, 55, 65, 70], 110), `${de('otras 38')}17:15.`);
    assert.equal(dice([0, 0, 0, 0], 10), `${de('108')}17:15.`);
    assert.equal(dice([30, 108, 108, 108], 10), `${de('otras 78')}15:45.`);
    assert.equal(dice([30, 108, 108, 108], 50), '');
  });
});

describe('lo que el radar de Lima no ve', () => {
  it('va con lo que dice de Lima, y no con lo de Piura', () => {
    const dato = (clave) => enCiudad(EJEMPLO, clave, Date.parse(EJEMPLO.radares.find((r) => r.clave === clave).imagen) + 15 * MIN).detalle.find((d) => d.nombre === 'Qué no ve');
    assert.match(dato('LIM').valor, /no garúa/);
    assert.equal(dato('PIU'), undefined);
  });
});

describe('la hora de la imagen', () => {
  const clase = (m) => vigencia(doc(), 'PIU', A(m)).clase;
  it('normal hasta 45 minutos, después atrasada, y a las 2 horas y cuarto ya no vale', () => {
    assert.deepEqual([0, 45, 46, 134, 135].map(clase), ['normal', 'normal', 'demora', 'demora', 'vencido']);
  });
  it('con el reloj del equipo atrasado no muestra nada', () => {
    assert.deepEqual([clase(-5), clase(-6)], ['normal', 'sin']);
  });
});

describe('cuánto acierta', () => {
  it('sin medir lo dice, y sin lluvias suficientes también', () => {
    assert.match(acierta({ aciertos: null }), /no está medido/);
    assert.match(acierta({ aciertos: { dias: 4, diasConLlegadas: 0, dijo: 0, dijoYLlego: 0, llegaron: 0, minutosDeError: null } }), /En 4 días de imágenes no hubo lluvias suficientes/);
  });
  it('dice las dos cuentas sin cambiarlas de lugar', () => {
    const t = acierta({ aciertos: { dias: 30, diasConLlegadas: 9, dijo: 100, dijoYLlego: 60, llegaron: 200, minutosDeError: [10, 25] } });
    assert.match(t, /9 con lluvia.*llegadas anunciadas, 100, y se cumplieron 60; llegadas que hubo, 200, y había anunciado 60\. .*La hora falló por 10 minutos o menos/);
  });
  it('con un solo caso no parece que acierte siempre', () => {
    assert.match(acierta({ aciertos: { dias: 5, diasConLlegadas: 1, dijo: 1, dijoYLlego: 1, llegaron: 1, minutosDeError: null } }), /llegadas anunciadas, 1, y se cumplieron 1;/);
  });
  it('solo da los porcentajes que pasaron el examen, cada uno con su media hora', () => {
    const d = doc({ p: { lluvia: [80, 60], fuerte: [null, 35] } }, { habla: { lluvia: 2, fuerte: 2 } }), [r] = d.radares;
    assert.deepEqual(porcentajes(r, r.ciudad, d.ventanas, A(74)).map((x) => ({ ...x, desde: Date.parse(x.desde), hasta: Date.parse(x.hasta) })), [{ desde: A(45), hasta: A(75), p: 35, que: 'fuerte' }]);
    assert.deepEqual(porcentajes(r, r.ciudad, d.ventanas, A(75)), [], 'una media hora que ya terminó no tiene probabilidad');
    assert.deepEqual(porcentajes(doc().radares[0], doc().radares[0].ciudad, d.ventanas, A(5)), []);
  });
  it('si todo lo anunciado fue falso, o nada de lo que llegó se anunció, lo dice con sus cuentas', () => {
    const de = (x) => acierta({ aciertos: { dias: 12, diasConLlegadas: 6, dijoYLlego: 0, minutosDeError: null, ...x } });
    assert.match(de({ dijo: 40, llegaron: 0 }), /llegadas anunciadas, 40, y se cumplieron 0;/);
    assert.match(de({ dijo: 0, llegaron: 25 }), /llegadas que hubo, 25, y había anunciado 0\./);
  });
});

describe('el mapa', () => {
  it('lo proyectado no usa ningún color de lo medido', () => {
    assert.equal(FUTURA.filter(([, c]) => LLUVIA.some(([, x]) => x === c)).length, 0);
    assert.deepEqual(FUTURA.map(([n]) => n), LLUVIA.map(([n]) => n));
  });
  it('en Lima habla de la fuerza del eco y en ningún lado de milímetros; en Piura, al revés', () => {
    const [piura, lima] = EJEMPLO.radares.map((r) => String(leyendaDeRadar(r, null)));
    assert.match(lima, />23 a 29<.*>49 o más<.*dBZ/s); // de 1 a 2,5 mm/h con Z = 200 R^1,6
    assert.doesNotMatch(lima + JSON.stringify(enCiudad(EJEMPLO, 'LIM', A(5))), /mm/);
    assert.match(enCiudad(EJEMPLO, 'LIM', A(5)).texto, /eco (débil|fuerte)/);
    assert.doesNotMatch(piura, /eco/);
    assert.match(piura, /El radar no alcanza a ver/);
  });
});
