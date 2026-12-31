// El documento de «Cómo se conecta», sin navegador: node --test python/tests/js/cadenas-documento.test.mjs
// El caso bueno está escrito a mano (cifras inventadas). Cada daño dice qué regla tiene que notarlo: si la nota otra, la prueba falla.
import assert from 'node:assert/strict';
import test from 'node:test';

const { revisa } = await import(new URL('../../../public/assets/js/tablero/cadenas/documento.js', import.meta.url));

const nodo = (id, grupo) => ({ id, nombre: id, grupo, lugar: 'PE', unidad: 'u', hoy: { valor: 3, fecha: '2026-12-20' }, normal: { valor: 2, como: 'mediana de 2019 a 2025' },
  serie: [['2026-12-13', 1], ['2026-12-20', 3]], fuente: { institucion: 'Una', url: 'https://ejemplo.pe' }, maxDias: 10 });
const cifra = (li95, li80, valor, ls80, ls95) => ({ li95, li80, valor, ls80, ls95, por: '10 mm más', unidad: '%' });
const BANDA = { p05: 1, p10: 2, p25: 3, p50: 4, p75: 5, p90: 6, p95: 7 };
const niveles = () => [0, 10, 20, 30, 40].map((nivel) => ({ nivel, valor: [0, nivel / 10], li95: [0, 0], ls95: [0, nivel / 5] }));
const bueno = () => ({
  schema: 'tablero-cadenas/1', demo: true, examen: { origenes: 100, mejora: 5, li95: 0.1, ls95: 12, cobertura80: 75 }, generado: '2026-12-21T10:00:00Z', datosHasta: '2026-12-20',
  nodos: [nodo('lluvia', 'clima'), nodo('vias', 'vias'), nodo('diesel', 'combustible'), nodo('abasto', 'abasto'), nodo('precio', 'precio')],
  enlaces: [
    { id: 'e1', de: 'lluvia', a: 'abasto', signo: -1, evidencia: 'efecto', efecto: cifra(-9, -7, -5, -3, -1), rezago: { dias: 7 }, episodios: 8, pruebas: [{ que: 'adelantos', pasa: true }], firma: 'revisión aparte', frase: 'Más lluvia baja lo que llega' },
    { id: 'e2', de: 'diesel', a: 'precio', signo: 1, evidencia: 'asociacion', episodios: 4, efecto: cifra(-1, 0, 1, 2, 3), rezago: { dias: 14 }, frase: 'El diésel suele ir con el precio' },
    { id: 'e3', de: 'abasto', a: 'precio', signo: -1, evidencia: 'estudio', estudio: { cita: 'Alguien (2020)', url: 'https://ejemplo.pe/e' }, rezago: { dias: 0 }, frase: 'Según estudios, menos ingreso sube el precio' },
    { id: 'e4', de: 'vias', a: 'abasto', signo: -1, evidencia: 'sin-dato', frase: 'No hay historia de cierres para medirlo' }],
  juntos: [{ a: 'lluvia', b: 'vias', sobre: 'abasto', extra: { li95: -1, valor: 1, ls95: 3 }, episodios: 8, claro: false }],
  aportes: [{ nodo: 'abasto', desde: '2026-11-22', hasta: '2026-12-20', total: -10, partes: [{ de: 'lluvia', valor: -4, li80: -6, ls80: -2 }], sinExplicar: -6 }],
  pronosticos: [{ nodo: 'precio', corte: '2026-12-20', modelo: 'm', clase: 'modelo', semanas: [{ fecha: '2026-12-27', base: 4, pasa: { 10: 0.2 }, ...BANDA }, { fecha: '2027-01-03', base: 4, ...BANDA }],
    acierto: { origenes: 100, mejora: 8, li95: -1, ls95: 12, cobertura80: 70, crisis: { episodios: 2, cobertura80: 65 } }, publicable: true, firma: 'revisión aparte' }],
  respuestas: [{ de: 'lluvia', a: 'abasto', visto: [0, 40], semanas: [0, 1], niveles: niveles() }],
});
const con = (cambia) => { const d = bueno(); cambia(d); return () => revisa(d); };
const falla = (regla, cambia, palabra = '') => assert.throws(con(cambia), (e) => { assert.match(e.message, new RegExp(`^${regla}: .*${palabra}`, 's')); return true; });

test('el caso escrito a mano pasa, y sale tal como entró', () => { const d = bueno(); assert.deepEqual(revisa(d), bueno()); });

test('un hueco se dice con su motivo y no es un cero', () => {
  assert.doesNotThrow(con((d) => { d.nodos[1].hoy = { valor: null, motivo: 'la fuente no respondió' }; }));
  falla('K2', (d) => { d.nodos[1].hoy = { valor: null }; }, 'vias');
  assert.doesNotThrow(con((d) => { d.nodos[1].serie[0][1] = null; }));
  assert.doesNotThrow(con((d) => { Object.assign(d.nodos[1], { hoy: { valor: null, motivo: 'sin conectar' }, serie: [], fuente: null }); }));
  falla('K2', (d) => { d.nodos[1].fuente = null; }, 'fuente');
  falla('K2', (d) => { Object.assign(d.nodos[1], { hoy: { valor: null, motivo: 'sin conectar' }, fuente: null }); }, 'fuente'); // tiene historia: de alguien es
});

test('fechas: inexistente, repetida o posterior a los datos', () => {
  falla('K2', (d) => { d.nodos[0].serie[0][0] = '2026-02-31'; });
  falla('K2', (d) => { d.nodos[0].serie[0][0] = '2026-12-20'; });
  falla('K2', (d) => { d.nodos[0].serie.push(['2026-12-21', 4]); }, '2026-12-20');
  falla('K7', (d) => { d.pronosticos[0].semanas[0].fecha = '2026-12-20'; });
});

test('para llamarse efecto hace falta pasar todas las pruebas y la firma aparte', () => {
  falla('K3', (d) => { d.enlaces[0].pruebas[0].pasa = false; }, 'e1');
  falla('K3', (d) => { d.enlaces[0].pruebas = []; });
  falla('K3', (d) => { delete d.enlaces[0].firma; }, 'firma');
  falla('K4', (d) => { d.enlaces[0].signo = 1; }, 'signo');
  assert.doesNotThrow(con((d) => { d.enlaces[0].signo = 1; d.enlaces[0].efecto = cifra(-9, -7, -5, -3, 1); }), 'si el rango incluye el cero, el signo no contradice nada');
});

test('lo que solo va junto no se cuenta como causa', () => {
  for (const frase of ['El diésel sube el precio', 'El precio subió con el diésel', 'Es por culpa del diésel', 'El diésel empuja el precio', 'El diésel encarece la papa']) falla('K5', (d) => { d.enlaces[1].frase = frase; }, 'e2');
  assert.doesNotThrow(con((d) => { d.enlaces[1].frase = 'Las semanas de diésel alto suelen ser semanas de precio alto'; }));
  falla('K6', (d) => { d.aportes[0] = { ...d.aportes[0], nodo: 'precio', partes: [{ de: 'diesel', valor: -4, li80: -6, ls80: -2 }] }; }, 'diesel');
  falla('K6', (d) => { d.aportes[0].nodo = 'precio'; }, 'lluvia'); // probado hacia lo que llega, no hacia el precio
  falla('K8', (d) => { d.respuestas[0].de = 'diesel'; d.respuestas[0].a = 'precio'; });
});

test('un estudio se nombra, y lo que no tiene dato no trae cifra', () => {
  falla('K3', (d) => { delete d.enlaces[2].estudio.url; }, 'e3');
  falla('K5', (d) => { d.enlaces[2].frase = 'Menos ingreso, precio más alto'; });
  falla('K3', (d) => { d.enlaces[3].efecto = cifra(1, 2, 3, 4, 5); }, 'e4');
});

test('los aportes y lo que no se explica suman el cambio', () => {
  falla('K6', (d) => { d.aportes[0].sinExplicar = -5; }, 'suman -9.00');
  assert.doesNotThrow(con((d) => { d.aportes[0].sinExplicar = -6.1; }), 'el redondeo a una cifra cabe');
  falla('K6', (d) => { d.aportes[0].sinExplicar = -6.2; });
});

test('el extra de dos causas entra en la suma solo si se probó que juntas pesan más', () => {
  const extra = (claro) => (d) => {
    d.juntos[0] = { ...d.juntos[0], claro, extra: { li95: claro ? 0.5 : -1, valor: 1, ls95: 3 } };
    d.aportes[0].partes.push({ de: 'vias', con: 'lluvia', valor: -2, li80: -3, ls80: -1 });
    d.aportes[0].sinExplicar = -4;
  };
  assert.doesNotThrow(con(extra(true)));
  falla('K6', extra(false), 'lluvia\\+vias');
  falla('K6', (d) => { extra(true)(d); d.juntos[0].sobre = 'precio'; }, 'lluvia');
});

test('un modelo se muestra solo si ganó: cada corte, justo dentro y justo fuera', () => {
  const corte = (donde, k, bien, mal) => {
    assert.doesNotThrow(con((d) => { donde(d)[k] = bien; }), `${k} ${bien}`);
    falla('K7', (d) => { donde(d)[k] = mal; }, 'publicable');
  };
  const examen = (d) => d.examen, solo = (d) => d.pronosticos[0].acierto, crisis = (d) => solo(d).crisis;
  for (const c of [['origenes', 100, 99], ['mejora', 5, 4.9], ['li95', 0.001, 0], ['cobertura80', 75, 74.9], ['cobertura80', 85, 85.1]]) corte(examen, ...c);
  for (const c of [['origenes', 100, 99], ['mejora', 0.1, 0], ['cobertura80', 70, 69.9], ['cobertura80', 90, 90.1]]) corte(solo, ...c);
  corte(crisis, 'cobertura80', 65, 64.9);
  corte(crisis, 'episodios', 1, 0);
  falla('K7', (d) => { d.examen = null; }, 'publicable');
  falla('K1', (d) => { delete d.examen; }, 'examen');
});

test('si ningún modelo gana va el simple, sin examen y sin mejora, pero con su margen comprobado', () => {
  const simple = (d) => { d.examen = null; Object.assign(d.pronosticos[0], { clase: 'simple', acierto: { ...d.pronosticos[0].acierto, mejora: 0 } }); };
  assert.doesNotThrow(con(simple));
  falla('K7', (d) => { simple(d); d.pronosticos[0].acierto.cobertura80 = 60; }, 'publicable');
  falla('K7', (d) => { simple(d); d.pronosticos[0].clase = 'otra'; }, 'con qué modelo');
});

test('los episodios separados deciden cómo se puede llamar un vínculo', () => {
  falla('K3', (d) => { d.enlaces[0].episodios = 7; }, 'episodios');
  falla('K3', (d) => { d.enlaces[1].episodios = 3; }, 'episodios');
  falla('K3', (d) => { delete d.enlaces[0].episodios; }, 'episodios');
});

test('un pronóstico publicable lleva firma, y el que no, su motivo', () => {
  falla('K7', (d) => { delete d.pronosticos[0].firma; }, 'firma');
  falla('K7', (d) => { d.pronosticos[0].publicable = false; }, 'por qué no');
  assert.doesNotThrow(con((d) => { Object.assign(d.pronosticos[0], { publicable: false, motivo: 'no le gana al último valor' }); d.pronosticos[0].acierto.li95 = -3; }));
  falla('K7', (d) => { d.pronosticos[0].semanas[1].p25 = 1.5; }, 'desorden');
});

test('un «qué pasaría» no sale de lo que ya se vio', () => {
  falla('K8', (d) => { d.respuestas[0].visto = [0, 39]; }, 'fuera de lo visto');
  falla('K8', (d) => { d.respuestas[0].niveles.pop(); });
  falla('K8', (d) => { d.respuestas[0].niveles[2].valor = [0]; }, 'incompleta');
});

test('«se potencian» solo si el extra se distingue de cero', () => {
  falla('K9', (d) => { d.juntos[0].claro = true; });
  assert.doesNotThrow(con((d) => { d.juntos[0] = { ...d.juntos[0], claro: true, extra: { li95: 0.5, valor: 1, ls95: 3 } }; }));
  falla('K9', (d) => { d.juntos[0] = { ...d.juntos[0], claro: true, episodios: 7, extra: { li95: 0.5, valor: 1, ls95: 3 } }; }, 'episodios');
});

test('sin esquema, sin rótulo de ejemplo o con un nodo repetido no se dibuja', () => {
  falla('K1', (d) => { d.schema = 'tablero-cadenas/2'; });
  falla('K1', (d) => { delete d.demo; }, 'ejemplo');
  falla('K2', (d) => { d.nodos.push(d.nodos[0]); }, 'repite');
  falla('K3', (d) => { d.enlaces[0].a = 'otro'; });
});
