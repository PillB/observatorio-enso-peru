// El documento de «Cómo se conecta», sin navegador: node --test python/tests/js/cadenas-documento.test.mjs
// El caso bueno está escrito a mano (cifras inventadas). Cada daño dice qué regla tiene que notarlo: si la nota otra, la prueba falla.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const { revisa } = await import(new URL('../../../public/assets/js/tablero/cadenas/documento.js', import.meta.url));
const { calendario } = await import(new URL('../../../public/assets/js/tablero/cadenas/reglas-calendario.js', import.meta.url));
const { costaria } = await import(new URL('../../../public/assets/js/tablero/cadenas/reglas-canasta.js', import.meta.url));

const nodo = (id, grupo) => ({ id, nombre: id, grupo, lugar: 'PE', unidad: 'u', hoy: { valor: 3, fecha: '2026-12-20' }, normal: { valor: 2, como: 'mediana de 2019 a 2025' },
  serie: [['2026-12-13', 1], ['2026-12-20', 3]], fuente: { institucion: 'Una', url: 'https://ejemplo.pe' }, maxDias: 10 });
const de = (lugar, serie, usual) => ({ lugar, nombre: `lugar ${lugar}`, lat: -11, lon: -77, serie, usual });
const CORTE = { via: 'PE-1S', lugar: '0402', km: '780', desde: '2026-12-19', que: 'huaico' };
const origenDe = (lugar, parte, cortes = [], desvio = 'abierto') => ({ lugar, nombre: `origen ${lugar}`, parte, cortes, desvio });
const cifra = (li95, li80, valor, ls80, ls95) => ({ li95, li80, valor, ls80, ls95, por: '10 mm más', unidad: '%' });
const pruebas = () => ['E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7', 'E8', 'E9'].map((id) => ({ id, que: `la prueba ${id}`, pasa: id === 'E8' ? null : true }));
const rivales = () => ['ultimo', 'ultimo-dia', 'estacional', 'ets', 'arima', 'promedio-4'].map((modelo, i) => ({ modelo, mejora: 5 + i }));
const BANDA = { p05: 1, p10: 2, p25: 3, p50: 4, p75: 5, p90: 6, p95: 7 };
const niveles = () => [0, 10, 20, 30, 40].map((nivel) => ({ nivel, valor: [0, nivel / 10], li95: [0, 0], ls95: [0, nivel / 5] }));
const bueno = () => ({
  schema: 'tablero-cadenas/1', demo: true, examen: { abasto: null, consumo: null, precio: { modelo: 'm', usa: [], origenes: 104, mejora: 5, li95: 0.1, ls95: 12, cobertura80: 75, rivales: rivales(), emergencia: { origenes: 26, mejora: -10, ls95: 4 } } }, generado: '2026-12-21T10:00:00Z', datosHasta: '2026-12-20',
  nodos: [nodo('lluvia', 'clima'), nodo('vias', 'vias'), nodo('diesel', 'combustible'), nodo('abasto', 'abasto'), { ...nodo('precio', 'precio'), reciente: { fecha: '2026-12-20', valor: 5, variedad: 'Una', indice: 3, antes: { fecha: '2026-11-22', valor: 2 } } }],
  origenes: [{ nodo: 'abasto', semanas: ['2026-12-13', '2026-12-20'], sinLugar: [0, 1], departamentos: [de('15', [1, 0], [9, 9]), de('12', [0, 2], [0, 1])], provincias: [de('1502', [1, 0], [8, 8])] }],
  caminos: [{ nodo: 'abasto', fecha: '2026-12-21', origenes: [origenDe('0401', 60, [CORTE]), origenDe('2006', 30, [], 'no-hay'), { lugar: 'otros', parte: 10 }] }],
  enlaces: [
    { id: 'e1', de: 'lluvia', a: 'abasto', signo: -1, evidencia: 'efecto', efecto: cifra(-9, -7, -5, -3, -1), rezago: { dias: 7 }, episodios: 8, pruebas: pruebas(), firma: 'revisión aparte', frase: 'Más lluvia baja lo que llega' },
    { id: 'e2', de: 'diesel', a: 'precio', signo: 1, evidencia: 'asociacion', episodios: 4, efecto: cifra(0.1, 0.5, 1, 2, 3), rezago: { dias: 14 }, frase: 'El diésel suele ir con el precio' },
    { id: 'e3', de: 'abasto', a: 'precio', signo: -1, evidencia: 'estudio', estudio: { cita: 'Alguien (2020)', url: 'https://ejemplo.pe/e' }, rezago: { dias: 0 }, frase: 'Según estudios, menos ingreso sube el precio' },
    { id: 'e4', de: 'vias', a: 'abasto', signo: -1, evidencia: 'sin-dato', motivo: 'No hay historia de cierres para medirlo' }],
  juntos: [{ a: 'lluvia', b: 'vias', sobre: 'abasto', extra: { li95: -1, valor: 1, ls95: 3 }, extraPct: { li95: -2, valor: 1, ls95: 4 }, episodios: 8, claro: false }],
  aportes: [{ nodo: 'abasto', desde: '2026-11-22', hasta: '2026-12-20', total: -10, partes: [{ de: 'lluvia', valor: -4, li80: -6, ls80: -2 }], sinExplicar: -6 }],
  pronosticos: [{ nodo: 'precio', corte: '2026-12-20', modelo: 'm', clase: 'modelo', semanas: [{ fecha: '2026-12-27', base: 4, pasa: { 10: 0.2 }, ...BANDA }, { fecha: '2027-01-03', base: 4, ...BANDA }],
    acierto: { origenes: 104, mejora: 8, li95: -1, ls95: 12, cobertura80: 70, crisis: { episodios: 2, cobertura80: 65 }, finDeAnio: { cobertura80: 70 }, ahora: { desde: '2026-11-30', casos: 14, cobertura80: 29 } }, rangos: [80, 90], movido: 1.6, publicable: true, firma: 'revisión aparte' }],
  respuestas: [{ de: 'lluvia', a: 'abasto', evidencia: 'efecto', visto: [0, 40], semanas: [0, 1], niveles: niveles() }],
});
const con = (cambia) => { const d = bueno(); cambia(d); return () => revisa(d); };
const falla = (regla, cambia, palabra = '') => assert.throws(con(cambia), (e) => { assert.match(e.message, new RegExp(`^${regla}: .*${palabra}`, 's')); return true; });

test('el caso escrito a mano pasa, y sale tal como entró', () => { const d = bueno(); assert.deepEqual(revisa(d), bueno()); });

test('un hueco se dice con su motivo y no es un cero', () => {
  assert.doesNotThrow(con((d) => { d.nodos[1].hoy = { valor: null, fecha: '2026-12-20', motivo: 'la fuente no respondió' }; }));
  falla('K2', (d) => { d.nodos[1].hoy = { valor: null, motivo: 'la fuente no respondió' }; }, 'con fecha'); // tiene historia: se sabe de qué semana es el hueco
  falla('K2', (d) => { d.nodos[1].hoy = { valor: null }; }, 'vias');
  assert.doesNotThrow(con((d) => { d.nodos[1].serie[0][1] = null; }));
  assert.doesNotThrow(con((d) => { Object.assign(d.nodos[1], { hoy: { valor: null, motivo: 'sin conectar' }, serie: [], fuente: null }); }));
  falla('K2', (d) => { d.nodos[1].fuente = null; }, 'fuente');
  falla('K2', (d) => { Object.assign(d.nodos[1], { hoy: { valor: null, fecha: '2026-12-20', motivo: 'sin conectar' }, fuente: null }); }, 'fuente'); // tiene historia: de alguien es
});

test('el último día suelto puede ir después de la semana, nunca antes', () => {
  const pon = (reciente) => (d) => { d.nodos[4].reciente = reciente; };
  const dia = (cambia = {}) => ({ valor: 5, fecha: '2026-12-20', indice: 4, variedad: 'Una', antes: { valor: 2, fecha: '2026-11-22' }, ...cambia });
  for (const bien of [{}, { fecha: '2026-12-14' }, { normal: null }, { normal: { valor: 2, como: 'mediana' } }]) assert.doesNotThrow(con(pon(dia(bien))));
  falla('K12', pon(dia({ normal: { valor: 2, como: 'una cifra provisional' } })));
  for (const malo of [{ fecha: '2026-12-13' }, { normal: { valor: 0, como: 'mediana' } }, { normal: { valor: 2 } }, { valor: undefined }, { fecha: '2026-12-32' }, { indice: undefined }, { variedad: '' }, { antes: undefined }, { antes: { valor: 2 } }, { antes: { valor: 2, fecha: '2026-12-20' } }, { valor: 0 }, { indice: -1 }, { antes: { valor: 0, fecha: '2026-11-22' } }]) falla('K2', pon(dia(malo)), 'último día');
});

test('lo usual de cada semana y los días sueltos van al lado de la serie', () => {
  const usuales = (l) => (d) => { d.nodos[3].usuales = l; }, sueltos = (...l) => (d) => { d.nodos[3].sueltos = l; };
  const dia = { fecha: '2026-12-21', valor: 9, desde: 1, hasta: 4 };
  assert.doesNotThrow(con(usuales([['2026-12-13', null], ['2026-12-20', 2]])));
  falla('K2', usuales([['2026-12-27', 2]]), 'lo usual');
  const vienen = (u) => (d) => { d.nodos[3].usualesQueVienen = u; };
  assert.doesNotThrow(con(vienen([['2026-12-27', 2], ['2027-01-03', null]])), 'las que siguen, al lado del pronóstico');
  for (const mal of [[['2026-12-20', 2]], [['2027-01-03', 2]], [['2026-12-27', 2], ['2026-12-27', 2]], [['2026-12-27', 'x']], [['mañana', 2]]]) falla('K2', vienen(mal), 'las semanas que vienen');
  falla('K2', (d) => { d.nodos[4].reciente.usualesQueVienen = [['2026-12-28', 2]]; }, 'las semanas que vienen');
  const anos = (a) => (d) => { d.nodos[3].normal.anos = a; };
  assert.doesNotThrow(con(anos([2021, 2025])));
  for (const mal of [[2025, 2021], [2021], [2021.5, 2025], [2021, 2021], [2021, 2025, 2026]]) falla('K2', anos(mal), 'lo usual');
  falla('K2', usuales([['2026-12-20', 'dos']]), 'lo usual');
  assert.doesNotThrow(con(sueltos(dia)));
  for (const mal of [{ fecha: '2026-12-20' }, { valor: null }, { desde: 5 }, { desde: undefined }, { desde: -1 }]) falla('K2', sueltos({ ...dia, ...mal }), 'sueltos');
});

test('entre cuántas veces lo usual suele quedar un precio: dos números en orden, o null, y solo en un precio', () => {
  const pon = (suele, grupo = 'precio') => (d) => { d.nodos.push({ ...nodo('otro', grupo), suele }); };
  for (const bien of [undefined, null, [0.62, 1.55], [1.1, 1.1]]) assert.doesNotThrow(con(pon(bien)));
  assert.doesNotThrow(con(pon([0.9, 1.4], 'consumo')));
  for (const mal of [[1.55, 0.62], [0, 1.5], [-0.3, 1.5], [0.62], [0.62, 1, 1.55], [0.62, '1,55'], [null, 1.55]]) falla('K2', pon(mal), 'veces lo usual');
  for (const grupo of ['abasto', 'clima']) falla('K2', pon([0.62, 1.55], grupo), 'veces lo usual');
});

test('el mayorista y el puesto van día por día, con el nombre de la variedad y solo en un puesto', () => {
  const pon = (visitas, grupo = 'consumo') => (d) => { d.nodos.push({ ...nodo('puesto', grupo), visitas }); };
  const dos = (cambia = {}) => ({ variedad: 'Una', mayor: [['2026-12-16', 1.5], ['2026-12-21', 1.6]], puesto: [['2026-12-18', 3]], ...cambia });
  assert.doesNotThrow(con(pon(dos())));
  falla('K2', pon(dos(), 'precio'), 'día por día de «puesto»');
  for (const lado of ['mayor', 'puesto']) {
    for (const mal of [undefined, [['2026-12-31', 1]], [['2026-12-16', 0]], [['2026-12-16', null]], [['2026-12-16', 1], ['2026-12-16', 2]], [['2026-02-31', 1]]]) falla('K2', pon(dos({ [lado]: mal })), 'día por día');
  }
  falla('K2', pon(dos({ variedad: '' })), 'variedad');
  falla('K12', pon(dos({ variedad: 'Una, sin revisar' })));
});

test('un precio puede subir de una manera y bajar de otra: dos vínculos, uno por sentido', () => {
  const sentidos = (...l) => (d) => { l.forEach((sentido, i) => d.enlaces.push({ ...d.enlaces[1], id: `s${i}`, de: 'abasto', a: 'diesel', ...(sentido === undefined ? {} : { sentido }) })); };
  for (const bien of [['alza', 'baja'], ['baja'], [undefined]]) assert.doesNotThrow(con(sentidos(...bien)));
  for (const mal of [['baja', 'baja'], ['alza', undefined], [undefined, 'alza'], ['alza', 'baja', 'alza']]) falla('K3', sentidos(...mal), 'mismos nodos');
  falla('K3', sentidos('sube'), 'sentido');
});

test('lo que vale solo para las bajas no reparte un cambio ni dibuja una curva', () => {
  falla('K6', (d) => { d.enlaces[0].sentido = 'baja'; d.respuestas = []; }, 'ese par no es un efecto medido');
  falla('K8', (d) => { d.enlaces[0].sentido = 'baja'; d.aportes = []; }, 'no sale de un vínculo probado');
});

test('lo que pasó después de hacerse un pronóstico va a su lado, también si lo desmiente', () => {
  const pasa = (fecha, indice, paso) => (d) => {
    d.nodos[4].reciente = { valor: 9, fecha, indice, variedad: 'Una', antes: { valor: 2, fecha: '2026-11-22' } };
    if (paso) d.pronosticos[0].paso = paso;
    if (paso && !paso.dentro90) Object.assign(d.pronosticos[0], { publicable: false, motivo: 'se salió de su rango' });
  };
  const el = (valor, dentro90, fecha = '2026-12-23', dentro = valor >= 2 && valor <= 6) => ({ fecha, valor, dentro, dentro90 });
  for (const [valor, dentro] of [[1, true], [7, true], [7.01, false], [0.99, false]]) {
    assert.doesNotThrow(con(pasa('2026-12-23', valor, el(valor, dentro))));
    falla('K7', pasa('2026-12-23', valor, el(valor, !dentro)), 'no dice bien');
  }
  for (const [valor, bien] of [[2, true], [6, true], [6.01, false], [1.99, false]]) { // de 2 a 6 es lo que se dibuja: fuera de ahí el pronóstico sigue, y se dice
    assert.doesNotThrow(con(pasa('2026-12-23', valor, el(valor, true, '2026-12-23', bien))));
    falla('K7', pasa('2026-12-23', valor, el(valor, true, '2026-12-23', !bien)), 'no dice bien');
  }
  falla('K7', pasa('2026-12-23', 5), 'calla lo que pasó el 2026-12-23');
  falla('K7', pasa('2026-12-23', 5, el(5, true, '2026-12-22')), 'calla');
  falla('K7', pasa('2026-12-23', 5, el(9, true)), 'calla'); // el precio de la variedad no es el de la serie pronosticada
  falla('K7', (d) => { pasa('2026-12-23', 20, el(20, true))(d); d.pronosticos[0].semanas[1].p95 = 30; }, 'no dice bien'); // el ancho de la otra semana no lo salva
  falla('K7', (d) => { pasa('2026-12-23', 20, el(20, false))(d); d.pronosticos[0].publicable = true; }, 'se da por publicable');
  falla('K7', (d) => { delete d.nodos[4].reciente; }, 'no trae su último día');
  falla('K7', (d) => { delete d.nodos[4].reciente; d.nodos[4].grupo = 'consumo'; d.examen.consumo = d.examen.precio; }, 'no trae su último día');
  assert.doesNotThrow(con((d) => { delete d.nodos[4].reciente; Object.assign(d.pronosticos[0], { publicable: false, motivo: 'su variedad no tiene precio' }); }));
  const toneladas = (paso) => (d) => { d.pronosticos[0].nodo = 'diesel'; Object.assign(d.pronosticos[0], { corte: '2026-12-13', publicable: false, motivo: 'en prueba', paso }); };
  assert.doesNotThrow(con(toneladas(el(3, true, '2026-12-20')))); // sin día suelto manda la última semana con dato
  falla('K7', toneladas(undefined), 'calla lo que pasó el 2026-12-20');
  assert.doesNotThrow(con((d) => { toneladas(undefined)(d); d.nodos[2].serie[1][1] = null; })); // una semana sin dato no desmiente nada
  const segunda = (d) => { pasa('2026-12-29', 20, el(20, true, '2026-12-29'))(d); d.pronosticos[0].semanas[1].p95 = 30; };
  assert.doesNotThrow(con(segunda)); // el 29 es de la semana que termina el 3 de enero, con su propio rango
});

test('fechas: inexistente, repetida o posterior a los datos', () => {
  falla('K2', (d) => { d.nodos[0].serie[0][0] = '2026-02-31'; });
  falla('K2', (d) => { d.nodos[0].serie[0][0] = '2026-12-20'; });
  assert.doesNotThrow(con((d) => { d.nodos[0].serie.push(['2026-12-21', 4]); })); // el día en que se hizo
  falla('K2', (d) => { d.nodos[0].serie.push(['2026-12-22', 4]); }, '2026-12-21');
  falla('K2', (d) => { d.generado = '2026-12-21T04:59:00Z'; d.nodos[0].serie.push(['2026-12-21', 4]); }, '2026-12-20'); // en Lima todavía era 20
  falla('K7', (d) => { d.pronosticos[0].semanas[0].fecha = '2026-12-20'; });
});

test('para llamarse efecto hace falta pasar todas las pruebas y la firma aparte', () => {
  for (const n of [0, 1, 2, 3, 4, 5, 8]) {
    falla('K3', (d) => { d.enlaces[0].pruebas[n].pasa = false; }, `e1.*trae: E${n + 1}$`);
    falla('K3', (d) => { d.enlaces[0].pruebas[n].pasa = null; }, `trae: E${n + 1}$`);
  }
  falla('K3', (d) => { d.enlaces[0].pruebas = [{ que: 'una inventada', pasa: true }]; }, 'E1, E2, E3, E4, E5, E6, E7, E8, E9');
  falla('K3', (d) => { delete d.enlaces[0].pruebas; }, 'E9');
  falla('K3', (d) => { delete d.enlaces[0].pruebas[2].que; }, 'E3');
  falla('K3', (d) => { d.enlaces[0].pruebas.push({ id: 'E2', que: 'otra vez', pasa: false }); }, 'E2'); // dos respuestas a la misma prueba
  falla('K3', (d) => { delete d.enlaces[0].firma; }, 'firma');
});

test('la causa escondida solo informa; 2026 desmiente si falla; ninguna se calla', () => {
  const pon = (n, pasa) => con((d) => { d.enlaces[0].pruebas[n].pasa = pasa; });
  for (const [n, pasa] of [[6, true], [6, false], [6, null], [7, true], [7, null]]) assert.doesNotThrow(pon(n, pasa));
  falla('K3', (d) => { d.enlaces[0].pruebas[7].pasa = false; }, 'trae: E8$');
  for (const n of [6, 7]) {
    falla('K3', (d) => { delete d.enlaces[0].pruebas[n].pasa; }, `trae: E${n + 1}$`);
    falla('K3', (d) => { d.enlaces[0].pruebas.splice(n, 1); }, `trae: E${n + 1}$`);
  }
});

test('un efecto que no se distingue de cero, o con el signo al revés, no es un efecto', () => {
  falla('K4', (d) => { d.enlaces[0].signo = 1; }, 'signo');
  falla('K4', (d) => { d.enlaces[0].efecto = cifra(-9, -7, -5, -3, 0); }, 'incluye el cero');
  falla('K4', (d) => { d.enlaces[0].efecto = cifra(-9, -3, 0, 3, 9); }, 'incluye el cero');
  falla('K4', (d) => { Object.assign(d.enlaces[0], { signo: 1, efecto: cifra(0, 1, 2, 3, 4) }); }, 'incluye el cero');
  assert.doesNotThrow(con((d) => { Object.assign(d.enlaces[0], { signo: 1, efecto: cifra(0.1, 1, 2, 3, 4) }); }));
});

test('lo que solo va junto no se cuenta como causa', () => {
  // Cada una lleva «suele» para que la detenga su verbo y no la falta de esa palabra.
  const causales = ['sube', 'subió', 'subirá', 'baja', 'bajaría', 'empuja', 'encarece', 'aumenta', 'eleva', 'reduce', 'redujo', 'dispara', 'afecta', 'explica', 'influye en', 'impacta', 'provoca', 'hace que caiga', 'lleva a perder'];
  for (const v of causales) falla('K5', (d) => { d.enlaces[1].frase = `El diésel suele ser lo que ${v} el precio`; }, 'e2.*como causa');
  for (const f of ['Suele ser por culpa del diésel', 'Por eso suele estar alto', 'Suele estar alto debido al diésel', 'El precio suele responder al diésel']) falla('K5', (d) => { d.enlaces[1].frase = f; }, 'como causa');
  falla('K5', (d) => { d.enlaces[1].frase = 'Diésel alto, precio alto'; }, 'no lo dice');
  for (const f of ['Las semanas de diésel alto suelen ser semanas de precio alto', 'Diésel y precio van juntos', 'Coinciden en el alimento más subsidiado']) assert.doesNotThrow(con((d) => { d.enlaces[1].frase = f; }), f);
  falla('K6', (d) => { d.aportes[0] = { ...d.aportes[0], nodo: 'precio', partes: [{ de: 'diesel', valor: -4, li80: -6, ls80: -2 }] }; }, 'diesel');
  falla('K6', (d) => { d.aportes[0].nodo = 'precio'; }, 'lluvia'); // probado hacia lo que llega, no hacia el precio
  falla('K8', (d) => { Object.assign(d.respuestas[0], { de: 'diesel', a: 'precio' }); });
  falla('K8', (d) => { Object.assign(d.respuestas[0], { de: 'diesel', a: 'precio', evidencia: 'asociacion' }); });
});

test('lo que se midió y no se ve se dice así, y no como «suele ir con»', () => {
  const mide = (evidencia, efecto, frase, signo = 1) => (d) => { Object.assign(d.enlaces[1], { evidencia, efecto, frase, signo }); };
  const cruza = cifra(-1, 0, 1, 2, 3), junta = 'El diésel suele ir con el precio', nada = 'No se ve que el diésel y el precio vayan juntos';
  falla('K4', mide('asociacion', cruza, junta), 'asociacion y su rango');
  falla('K4', mide('asociacion', cifra(0.1, 1, 2, 3, 4), junta, -1), 'signo');
  assert.doesNotThrow(con(mide('no-se-ve', cruza, nada)));
  falla('K4', mide('no-se-ve', cifra(0.1, 1, 2, 3, 4), nada), 'deja fuera');
  falla('K5', mide('no-se-ve', cruza, junta), 'no se ve');
  falla('K5', mide('no-se-ve', cruza, 'No se ve, pero el diésel sube el precio'), 'no se ve');
  falla('K3', (d) => { mide('no-se-ve', cruza, nada)(d); d.enlaces[1].episodios = 3; }, 'episodios'); // con tres casos, no verlo no dice nada
  falla('K8', (d) => { mide('no-se-ve', cruza, nada)(d); Object.assign(d.respuestas[0], { de: 'diesel', a: 'precio', evidencia: 'no-se-ve' }); });
});

test('una cosa se dice una sola vez, y una firma en blanco no es una firma', () => {
  falla('K3', (d) => { d.enlaces.push({ ...d.enlaces[3], id: 'e5', de: 'lluvia' }); }, 'mismos nodos');
  falla('K7', (d) => { d.pronosticos.push(d.pronosticos[0]); }, 'dos pronósticos');
  falla('K3', (d) => { d.enlaces[0].firma = '  '; }, 'firma');
  falla('K7', (d) => { d.pronosticos[0].firma = ' '; }, 'firma');
  falla('K7', (d) => { d.pronosticos[0].firma = true; }, 'firma');
});

test('un estudio se nombra, y lo que no tiene dato no trae cifra', () => {
  falla('K3', (d) => { delete d.enlaces[2].estudio.url; }, 'e3');
  falla('K5', (d) => { d.enlaces[2].frase = 'Menos ingreso, precio más alto'; });
  falla('K3', (d) => { d.enlaces[3].efecto = cifra(1, 2, 3, 4, 5); }, 'e4');
});

test('una cuenta dice un costo, con sus datos y su firma, y no reparte un cambio ni da una curva', () => {
  const CUENTA = { id: 'e3', de: 'abasto', a: 'precio', signo: -1, evidencia: 'cuenta', firma: 'Validación, 1 de enero', rezago: { dias: 0 }, centimos: { por10: [0.5, 2.1] }, fuente: { cita: 'MTC', url: 'https://ejemplo.pe/e' },
    frase: 'Un diésel 10 % más caro agrega entre 0,5 y 2,1 céntimos al costo de traer un kilo' };
  const va = (cambia = {}) => (d) => { d.enlaces[2] = { ...CUENTA, ...cambia }; d.respuestas = d.respuestas.filter((r) => r.evidencia !== 'estudio'); };
  assert.doesNotThrow(con(va()));
  for (const mal of [{ efecto: cifra(1, 2, 3, 4, 5) }, { centimos: undefined }, { centimos: { por10: [2.1, 0.5] } }, { centimos: { por10: [-1, 2] } }, { centimos: { por10: [1] } }]) falla('K3', va(mal), 'sus céntimos en orden');
  for (const mal of [{ fuente: undefined }, { fuente: { cita: 'MTC', url: 'ejemplo' } }, { firma: ' ' }]) falla('K3', va(mal), 'con qué datos');
  for (const frase of ['Un diésel más caro agrega 2 céntimos a un kilo', 'Un diésel más caro sube el costo y el precio']) falla('K5', va({ frase }), 'cuenta del costo');
  falla('K8', (d) => { va()(d); Object.assign(d.respuestas[0], { de: 'abasto', a: 'precio', evidencia: 'cuenta' }); }, 'cuál de los dos');
  falla('K6', (d) => { va()(d); d.aportes[0].nodo = 'precio'; d.aportes[0].partes[0].de = 'abasto'; }, 'no es un efecto medido');
});

test('los aportes y lo que no se explica suman el cambio', () => {
  falla('K6', (d) => { d.aportes[0].sinExplicar = -5; }, 'suman -9.00');
  assert.doesNotThrow(con((d) => { d.aportes[0].sinExplicar = -6.1; }), 'el redondeo a una cifra cabe');
  falla('K6', (d) => { d.aportes[0].sinExplicar = -6.2; });
});

const seguro = (mas = {}) => ({ a: 'lluvia', b: 'vias', sobre: 'abasto', claro: true, episodios: 8, pruebas: pruebas(), firma: 'revisión aparte', extra: { li95: 0.5, valor: 1, ls95: 3 }, extraPct: { li95: 0.1, valor: 2, ls95: 4 }, ...mas });
test('el extra de dos causas entra en la suma solo si se probó que juntas pesan más', () => {
  const extra = (claro) => (d) => {
    if (claro) d.juntos[0] = seguro();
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
  const examen = (d) => d.examen.precio, solo = (d) => d.pronosticos[0].acierto, crisis = (d) => solo(d).crisis;
  for (const c of [['origenes', 104, 103], ['mejora', 5, 4.9], ['li95', 0.001, 0], ['cobertura80', 75, 74.9], ['cobertura80', 85, 85.1]]) corte(examen, ...c);
  for (const c of [['origenes', 104, 103], ['mejora', 0.1, 0], ['cobertura80', 70, 69.9], ['cobertura80', 90, 90.1]]) corte(solo, ...c);
  corte(crisis, 'cobertura80', 65, 64.9);
  corte(crisis, 'episodios', 1, 0);
  corte((d) => solo(d).finDeAnio, 'cobertura80', 70, 69.9);
  corte((d) => d.examen.precio.rivales[1], 'mejora', 0.1, 0); // no basta con ganarle al elegido de antemano
  corte((d) => d.examen.precio.emergencia, 'mejora', -25, -25.1);
  corte((d) => d.examen.precio.emergencia, 'ls95', 0, -0.1);
  corte((d) => d.examen.precio.emergencia, 'origenes', 1, 0);
  for (const k of ['rivales', 'emergencia']) falla('K7', (d) => { delete d.examen.precio[k]; }, 'publicable');
  falla('K7', (d) => { d.examen.precio.rivales = []; }, 'publicable');
  falla('K7', (d) => { d.examen.precio.modelo = 'otro'; }, 'publicable');
  falla('K7', (d) => { d.nodos[4].grupo = 'abasto'; }, 'publicable'); // aprobó en precios: de las toneladas no dice nada
  falla('K7', (d) => { d.examen.precio.rivales.pop(); }, 'publicable');
  falla('K7', (d) => { d.examen.precio.usa = ['lluvia']; }, 'publicable');
  assert.doesNotThrow(con((d) => { d.examen.precio.usa = ['lluvia']; d.examen.precio.rivales.push({ modelo: 'sin-otros', mejora: 2 }); }));
  falla('K1', (d) => { d.examen.precio.li95 = 9; }, 'examen');
  falla('K1', (d) => { delete d.examen.precio.usa; }, 'examen');
  for (const g of ['abasto', 'consumo']) falla('K1', (d) => { delete d.examen[g]; }, 'examen');
  falla('K7', (d) => { d.nodos[4].grupo = 'consumo'; }, 'publicable'); // ni de lo que paga quien compra en el puesto
  falla('K7', (d) => { d.examen = null; }, 'publicable');
  falla('K1', (d) => { delete d.examen; }, 'examen');
});

test('en fin de año el margen se prueba aparte, y solo se dibujan los rangos que pasaron', () => {
  const hecho = (corte) => (d) => {
    const semana = (n) => new Date(Date.parse(corte) + 6048e5 * n).toISOString().slice(0, 10);
    d.datosHasta = corte; d.pronosticos[0].corte = corte; delete d.pronosticos[0].acierto.finDeAnio;
    d.pronosticos[0].semanas.forEach((s, i) => { s.fecha = semana(i + 1); });
    d.nodos.forEach((n) => { n.serie = []; n.hoy = { valor: 3, fecha: corte }; });
    Object.assign(d.nodos[4].reciente, { fecha: corte, antes: { fecha: '2025-01-01', valor: 2 } }); d.origenes = [];
  };
  for (const corte of ['2026-11-27', '2027-01-23']) assert.doesNotThrow(con(hecho(corte)), corte); // el lunes siguiente cae el 28 de noviembre y el 24 de enero
  for (const corte of ['2026-11-28', '2026-12-31', '2027-01-22']) falla('K7', hecho(corte), 'publicable');
  for (const mal of [undefined, [], [50, 90], [80, 80], [80, 95]]) falla('K7', (d) => { d.pronosticos[0].rangos = mal; }, 'rangos');
  assert.doesNotThrow(con((d) => { Object.assign(d.pronosticos[0], { rangos: undefined, publicable: false, motivo: 'en prueba' }); }));
});

test('a un alimento que se mueve mucho le toca el rango ancho, y si se mueve demasiado, ninguno', () => {
  const con2 = (...x) => (d) => { Object.assign(d.pronosticos[0], { clase: 'simple' }, ...x); };
  const ancho = { rangoAncho: true, movido: 2, acierto: { origenes: 20, mejora: 0, li95: 0, ls95: 0, cobertura80: 75 } };
  for (const bien of [[], [{ movido: 0 }], [ancho], [ancho, { movido: 1.601 }], [ancho, { movido: 2.5 }]]) assert.doesNotThrow(con(con2(...bien)), JSON.stringify(bien));
  for (const mal of [[{ movido: 1.601 }], [{ movido: undefined }], [{ movido: null }], [{ movido: '1' }], [{ movido: -1 }], [ancho, { movido: 1.6 }], [ancho, { movido: 2.501 }], [ancho, { rangoAncho: 'sí' }]]) falla('K7', con2(...mal), 'rango que le toca');
  for (const mal of [{ origenes: 19 }, { cobertura80: 74.9 }, { cobertura80: 85.1 }]) falla('K7', con2(ancho, { acierto: { ...ancho.acierto, ...mal } }), 'sin haber ganado');
  assert.doesNotThrow(con((d) => { Object.assign(d.pronosticos[0], { movido: 2.9, publicable: false, motivo: 'se mueve demasiado' }); }));
});

test('lo que falla ahora se dice, aunque en dos años haya acertado', () => {
  const ahora = (x) => (d) => { d.pronosticos[0].acierto.ahora = x; };
  assert.doesNotThrow(con(ahora({ desde: '2026-11-30', casos: 1, cobertura80: 0 }))); // malo también vale: lo que no vale es callarlo
  for (const mal of [undefined, { casos: 14, cobertura80: 29 }, { desde: '2026-11-30', casos: 0, cobertura80: 29 }, { desde: '2026-11-30', casos: 14 }]) falla('K7', ahora(mal), 'últimas semanas');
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

test('un pronóstico se muestra mientras le quede una semana por venir', () => {
  const hasta = (dia) => (d) => { d.datosHasta = dia; };
  assert.doesNotThrow(con(hasta('2027-01-02')));
  falla('K7', hasta('2027-01-03'), '2027-01-03'); // su última semana ya pasó
  falla('K7', (d) => { d.pronosticos[0].corte = '2026-12-21'; }, '2026-12-21'); // con datos que la página no tiene
});

test('un «qué pasaría» dice si lo medimos aquí o viene de un estudio', () => {
  const deEstudio = (evidencia) => (d) => { Object.assign(d.respuestas[0], { de: 'abasto', a: 'precio', evidencia }); };
  assert.doesNotThrow(con(deEstudio('estudio')));
  falla('K8', deEstudio('efecto'), 'cuál de los dos');
  falla('K8', deEstudio(undefined), 'cuál de los dos');
});

test('un «qué pasaría» no sale de lo que ya se vio', () => {
  falla('K8', (d) => { d.respuestas[0].visto = [0, 39]; }, 'fuera de lo visto');
  falla('K8', (d) => { d.respuestas[0].niveles.pop(); });
  falla('K8', (d) => { d.respuestas[0].niveles[2].valor = [0]; }, 'incompleta');
});

test('«se potencian» solo si el extra se distingue de cero en las dos escalas, con sus pruebas y su firma', () => {
  const pon = (mas) => (d) => { d.juntos[0] = seguro(mas); };
  const nada = { li95: -0.1, valor: 1, ls95: 3 }, alReves = { li95: -4, valor: -2, ls95: -1 };
  assert.doesNotThrow(con(pon()));
  assert.doesNotThrow(con(pon({ extra: alReves, extraPct: alReves }))); // juntas pesan menos: también se sabe
  falla('K9', pon({ extra: nada }), 'incluye el cero');
  falla('K9', pon({ extraPct: nada }), 'incluye el cero');
  falla('K9', pon({ extraPct: alReves }), 'incluye el cero');
  falla('K9', pon({ episodios: 7 }), 'episodios');
  falla('K9', pon({ pruebas: [] }), 'E1, E2');
  falla('K9', pon({ firma: undefined }), 'firma');
  falla('K9', pon({ extraPct: undefined }), 'incompleto');
  falla('K9', pon({ claro: 'sí' }), 'incompleto');
  falla('K9', pon({ claro: false, episodios: 5 }), 'por qué');
  assert.doesNotThrow(con(pon({ claro: false, episodios: 5, motivo: 'solo cinco episodios' })));
  assert.doesNotThrow(con(pon({ claro: false, extraPct: nada })));
});

test('las mismas semanas de otros años tienen que ser las mismas', () => {
  const pon = (cual, atras) => (d) => { cual(d.origenes[0]).atras = atras; };
  for (const cual of [(o) => o, (o) => o.departamentos[1]]) {
    assert.doesNotThrow(con(pon(cual, [[1, null], [0, 3]])));
    assert.doesNotThrow(con(pon(cual, [])));
    for (const mal of [[[1]], [[1, 2], [1, 2, 3]], [[1, -2]], [null], { 2019: [1, 2] }]) falla('K10', pon(cual, mal), 'años anteriores');
  }
});

test('de dónde salió lo que llegó: los lugares y el total dicen lo mismo', () => {
  const o = (cambia) => (d) => cambia(d.origenes[0]);
  const llega = (total) => (d) => { d.nodos[3].serie[1][1] = total; };
  for (const [total, bien] of [[1, true], [0.9, false], [5, true], [5.1, false]]) bien ? assert.doesNotThrow(con(llega(total)), `${total}`) : falla('K10', llega(total), 'suman 3'); // dos departamentos: una tonelada más media por cada uno
  assert.doesNotThrow(con(llega(null)), 'una semana sin total no se puede comparar');
  falla('K10', (d) => { d.origenes[0].departamentos[1].serie[1] = 9; }, 'suman 10');
  const sinLugar = (t, deja) => (d) => { d.nodos[3].serie[1][1] = 100; d.origenes[0].sinLugar[1] = t; d.origenes[0].departamentos[1].serie[1] = deja; };
  assert.doesNotThrow(con(sinLugar(10, 90)), 'hasta 10 de cada 100 pueden venir sin lugar');
  falla('K10', sinLugar(10.1, 90), 'sin lugar de 100');
  falla('K10', sinLugar(-500, 600), 'sin lugar de 100');
  falla('K10', o((x) => { x.sinLugar.pop(); }), 'sin lugar cada semana');
  falla('K10', o((x) => { delete x.sinLugar; }), 'sin lugar cada semana');
  falla('K10', o((x) => { x.provincias[0].serie[0] = 2.6; }), 'más que su departamento');
  assert.doesNotThrow(con(o((x) => { x.provincias[0].serie[0] = 2.5; })), 'el redondeo cabe');
  falla('K10', o((x) => { x.provincias.push(de('1506', [2, 0], [1, 1])); x.provincias[0].serie[0] = 2; }), 'más que su departamento');
  falla('K10', o((x) => { x.semanas[1] = '2026-12-27'; }), 'no tiene');
  falla('K10', o((x) => { x.semanas.reverse(); }), 'no tiene');
  for (const nodo of ['otro', 'precio']) falla('K10', o((x) => { x.nodo = nodo; }), 'no es de toneladas');
  falla('K10', (d) => { d.origenes.push(structuredClone(d.origenes[0])); }, 'dos orígenes');
  falla('K10', o((x) => { x.provincias[0].lugar = '0501'; }), 'sin su departamento');
  for (const [k, v] of [['lat', -18.5], ['lat', 0.1], ['lon', -81.5], ['lon', -68.5]]) falla('K10', o((x) => { x.departamentos[0][k] = v; }), 'mapa');
  falla('K10', o((x) => { x.departamentos[1].lugar = '15'; }), 'repite');
  falla('K10', o((x) => { x.departamentos[1].lugar = '1201'; }), 'código');
  falla('K10', o((x) => { delete x.departamentos[0].lat; }), 'mapa');
  falla('K10', o((x) => { x.departamentos[0].serie = [1]; }), 'semanas');
  falla('K10', o((x) => { x.departamentos[0].usual[0] = -1; }), 'negativas');
  assert.doesNotThrow(con(o((x) => { x.departamentos[0].usual[0] = null; })), 'no hay años para decir lo usual');
  for (const bien of [undefined, {}, { 4: [-9, 10], 1: null }, { 1: [-100, 0] }]) assert.doesNotThrow(con(o((x) => { x.suele = bien; })));
  for (const mal of [{ 4: [10, -9] }, { 4: [-9] }, { 4: [-101, 3] }, { 0: [-1, 1] }, { 4: [-9, 'diez'] }]) falla('K10', o((x) => { x.suele = mal; }), 'suele moverse');
  falla('K1', (d) => { delete d.origenes; }, 'origenes');
});

test('lo que se muestra habla de lo que pasa y no del trabajo; lo que falta va en el motivo', () => {
  const textos = [(d, t) => { d.nodos[0].nombre = t; }, (d, t) => { d.nodos[0].unidad = t; }, (d, t) => { d.nodos[0].normal.como = t; }, (d, t) => { d.nodos[4].reciente.variedad = t; }, (d, t) => { d.nodos[0].fuente.institucion = t; },
    (d, t) => { d.enlaces[0].frase = t; }, (d, t) => { d.enlaces[0].efecto.por = t; }, (d, t) => { d.enlaces[0].efecto.unidad = t; }, (d, t) => { d.caminos[0].origenes[0].nombre = t; },
    (d, t) => { d.caminos[0].origenes[0].cortes = [{ ...CORTE, entre: t }]; }, (d, t) => { d.caminos[0].origenes[0].restringida = [{ ...CORTE, que: t }]; }];
  for (const pon of textos) falla('K12', (d) => pon(d, 'Todavía no está medido'), 'habla del trabajo');
  for (const t of ['Aún no se sabe', 'cifra por aprobar', 'modelo en prueba', 'sin validar', 'Creemos que baja', 'pendiente', 'en validación', 'dato provisional', 'cifra sin firmar', 'No revisado']) falla('K12', (d) => { d.nodos[0].nombre = t; }, 'habla del trabajo');
  for (const t of ['Aúnan esfuerzos', 'Lluvia en la cuenca', 'mediana de la misma época']) assert.doesNotThrow(con((d) => { d.nodos[0].nombre = t; }), t);
  falla('K3', (d) => { d.enlaces[3].frase = 'Una vía cerrada y lo que llega'; }, 'una frase para mostrar');
  falla('K3', (d) => { delete d.enlaces[3].motivo; }, 'no dice por qué');
  falla('K3', (d) => { delete d.enlaces[0].frase; }, 'no trae su frase');
});

test('el documento que va con la página pasa la misma revisión que se le pide a cualquiera', async () => {
  const doc = JSON.parse(await readFile(new URL('../../../public/assets/tablero/cadenas/cadenas.json', import.meta.url), 'utf8'));
  assert.equal(revisa(doc), doc);
  assert.equal(doc.demo, false, 'lo que se publica no es de ejemplo');
});

test('qué caminos tienen hoy una vía cortada: una cuenta que suma 100 y dice dónde', () => {
  const c = (cambia) => (d) => cambia(d.caminos[0], d.caminos[0].origenes);
  for (const [parte, bien] of [[59.8, true], [60.2, true], [59.7, false], [60.3, false]]) bien ? assert.doesNotThrow(con(c((_, l) => { l[0].parte = parte; }))) : falla('K11', c((_, l) => { l[0].parte = parte; }), 'no suman 100');
  for (const mal of ['otro', 'precio']) falla('K11', c((x) => { x.nodo = mal; }), 'no son de un alimento');
  falla('K11', c((x) => { x.fecha = '2026-12-22'; }), 'de qué día');
  falla('K11', c((_, l) => { l[1].lugar = '0401'; }), 'repiten');
  for (const mal of [{ desvio: 'quizás' }, { parte: -1 }, { nombre: '' }, { cortes: undefined }]) falla('K11', c((_, l) => { Object.assign(l[0], mal); }), 'repiten un origen, o');
  for (const mal of [{ via: '' }, { lugar: '04' }, { que: '' }, { desde: '2026-12-32' }, { desde: '2026-12-22' }]) falla('K11', c((_, l) => { l[0].cortes = [{ ...CORTE, ...mal }]; }), 'vino sin vía');
  assert.doesNotThrow(con(c((_, l) => { l[0].cortes = [{ ...CORTE, km: undefined }]; })), 'sin kilómetro se dibuja igual');
  falla('K11', c((_, l) => { l[2].cortes = [CORTE]; }), 'otros');
  const tramo = { ...CORTE, km: '709', hasta: '782', puntos: 11 }, pone = (...cortes) => c((_, l) => { l[0].cortes = cortes; });
  for (const bien of [[tramo], [tramo, { ...CORTE, km: '833' }], [tramo, { ...CORTE, km: '658' }], [tramo, { ...CORTE, via: 'PE-1N', km: '760' }], [tramo, { ...CORTE, km: undefined }]]) assert.doesNotThrow(con(pone(...bien)));
  for (const mal of [[CORTE, { ...CORTE, km: '830' }], [{ ...CORTE, km: '830' }, CORTE], [CORTE, { ...CORTE }], [tramo, { ...CORTE, km: '832' }], [tramo, { ...CORTE, km: '760' }]]) falla('K11', pone(...mal), 'un mismo cierre');
  falla('K11', pone({ ...CORTE, hasta: '779' }), 'vino sin vía');
  const medio = (...x) => c((_, l) => { l[0].restringida = x; });
  assert.doesNotThrow(con(medio(CORTE, { ...CORTE, km: '900' })), 'un paso a medias en el mismo punto que un cierre no se cuenta dos veces: son listas distintas');
  falla('K11', medio({ ...CORTE, que: '' }), 'vino sin vía');
  falla('K11', medio(CORTE, { ...CORTE, km: '790' }), 'un mismo cierre');
  falla('K11', c((_, l) => { l[2].restringida = [CORTE]; }), 'otros');
  const otra = (desvio, desvioRestringido) => c((_, l) => { Object.assign(l[0], { desvio, desvioRestringido }); });
  assert.doesNotThrow(con(otra('abierto', 3)));
  for (const mal of [['no-hay', 3], ['abierto', 0], ['abierto', 1.5]]) falla('K11', otra(...mal), 'otra ruta');
  falla('K11', (d) => { d.caminos.push(d.caminos[0]); }, 'dos veces');
  falla('K1', (d) => { delete d.caminos; }, 'caminos');
});

test('la vuelta por un corte: sus partes dan el total, el total sale de los kilómetros y los precios, y solo va donde hay que darla', () => {
  const dia = (fecha, valor) => ({ fecha, valor });
  const VIAJE = { km: 992, kmLarga: 1619, antes: dia('2026-02-04', 14.49), hoy: dia('2026-12-20', 21.1), pct: { via: 63, diesel: 46, extra: 29, juntos: 138 },
    centimos: { via: [2.9, 10.6], diesel: [2.1, 7.7], juntos: [6.4, 23] } };
  const pct = (cambia) => ({ pct: { ...VIAJE.pct, ...cambia } }), centimos = (cambia) => ({ centimos: { ...VIAJE.centimos, ...cambia } });
  const va = (cambia = {}, i = 0) => (d) => { d.caminos[0].origenes[i].viaje = { ...VIAJE, ...cambia }; };
  assert.doesNotThrow(con(va()));
  const barato = { hoy: dia('2026-12-20', 9), pct: { via: 63, diesel: -38, extra: -24, juntos: 1 }, centimos: { via: [2.9, 10.6], diesel: [-6.4, -1.7], juntos: [0, 0.3] } };
  assert.doesNotThrow(con(va(barato)), 'con un diésel más barato, la vuelta sale casi igual');
  const igual = { km: 1000, kmLarga: 1003, hoy: dia('2026-12-20', 14.49), pct: { via: 0, diesel: 0, extra: 0, juntos: 0 }, centimos: { via: [0, 0.1], diesel: [0, 0], juntos: [0, 0.1] } };
  assert.doesNotThrow(con(va(igual)), 'una vuelta de tres kilómetros no se lleva la página');
  const corta = { km: 76, kmLarga: 133, antes: dia('2026-02-04', 10.43), hoy: dia('2026-12-20', 18.14), pct: { via: 76, diesel: 74, extra: 57, juntos: 207 }, centimos: { via: [0.1, 0.7], diesel: [0.1, 0.7], juntos: [0.5, 1.9] } };
  assert.doesNotThrow(con(va(corta)), 'en una ruta corta, medio kilómetro redondeado pesa');
  falla('K11', va({ ...barato, centimos: { ...barato.centimos, diesel: [-1.7, -6.4] } }), 'no dan el total');
  for (const mal of [{ extra: 28 }, { juntos: 137 }, { via: 62.6, extra: 29.4 }, { extra: 31, juntos: 140 }]) falla('K11', va(pct(mal)), 'no dan el total');
  for (const mal of [{ kmLarga: 992 }, { km: 0 }, { pct: undefined }, { centimos: undefined }]) falla('K11', va(mal), 'no dan el total');
  for (const mal of [{ via: [10.6, 2.9] }, { juntos: [23] }, { juntos: undefined }, { via: [4.2, 10.6] }, { diesel: [2.1, 15.4] }, { via: [10.6, 2.9], diesel: [7.7, 2.1], juntos: [23, 6.4] }]) falla('K11', va(centimos(mal)), 'no dan el total');
  for (const mal of [{ antes: undefined }, { antes: dia('2026-12-20', 14.49) }, { hoy: dia('2026-12-22', 21.1) }, { hoy: dia('2026-12-05', 21.1) }, { hoy: dia('2026-12-20', 0) }]) falla('K11', va(mal), 'de qué días');
  assert.doesNotThrow(con(va({ hoy: dia('2026-12-06', 21.1) })), 'a los 14 días todavía vale');
  falla('K11', va({}, 1), 'no tiene la vía cortada');
  falla('K11', (d) => { va()(d); d.caminos[0].origenes[0].desvio = 'cortado'; }, 'no tiene la vía cortada');
  falla('K11', (d) => { va()(d); d.caminos[0].origenes[0].cortes = []; }, 'no tiene la vía cortada');
});

test('lo que un origen mandó y suele mandar es lo que dice la tabla, en las mismas cuatro semanas', () => {
  // En la tabla, Barranca mandó 1 de las 4 toneladas que llegaron (una vino sin lugar) y suele mandar 16 de las 19 de los departamentos.
  const pesa = (cambia, lugar = '1502', i = 0) => (d) => { Object.assign(d.caminos[0].origenes[i], { lugar, ...cambia }); };
  const ANTES = ['2026-11-22', '2026-11-29', '2026-12-06'], antes = (v) => [v, 0, 0];
  const masAtras = (d) => { const o = d.origenes[0]; o.semanas.unshift(...ANTES); o.sinLugar.unshift(...antes(1)); d.nodos[3].serie.unshift(...antes(141).map((v, i) => [ANTES[i], v]));
    [...o.departamentos, ...o.provincias].forEach((x) => { x.serie.unshift(...antes(70)); x.usual.unshift(...antes(70)); }); };
  for (const bien of [{ ahora: 25 }, { suele: 84.2 }, { ahora: 25, suele: 84.2 }]) assert.doesNotThrow(con(pesa(bien)), JSON.stringify(bien));
  for (const mal of [{ ahora: 24.8 }, { ahora: 25.2 }, { ahora: 33.3 }, { suele: 84 }, { suele: 84.4 }, { ahora: null }, { suele: '84.2' }, { ahora: 25, suele: 60 }]) falla('K11', pesa(mal), 'no es lo que dice la tabla');
  for (const nadie of [{ ahora: 25 }, { ahora: 0 }]) falla('K11', pesa(nadie, '0401'), 'no es lo que dice la tabla');
  falla('K11', pesa({ suele: 84.2 }, 'otros', 2), 'no es lo que dice la tabla');
  falla('K11', (d) => { pesa({ ahora: 25 })(d); d.origenes = []; }, 'no es lo que dice la tabla');
  assert.doesNotThrow(con((d) => { masAtras(d); pesa({ ahora: 25, suele: 84.2 })(d); }), 'la quinta semana de atrás no cuenta');
});

/** Una papa a mano: 19 °C son 4 sobre 15, y a 7 % por grado pierde 28. Veintiséis domingos hasta el 20 de diciembre. */
const DOMINGOS = Array.from({ length: 26 }, (_, i) => new Date(Date.UTC(2026, 11, 20 - 7 * (25 - i))).toISOString().slice(0, 10));
const sitio = (cambia = {}) => { const x = { lugar: '1502', nombre: 'Barranca', valor: 18.3, usual: 14, sobre: 3.3, estado: 'pasa', enEtapa: 12, cuenta: true, ...cambia };
  return { serie: DOMINGOS.map((_, k) => (k === 25 ? x.valor : k === 3 ? null : 17.1)), usuales: DOMINGOS.map((_, k) => (k === 25 ? x.usual : 14.2)), ...x }; };
const cosecha = (cambia = {}) => ({ lugar: '1502', nombre: 'Barranca', siembra: '2026-08', cosecha: '2027-01', desde: '2026-09-07', hasta: '2026-10-11', valor: 19, usual: 14, sobre: 4, completa: true, mas: -52, pct: -28, menos: -16, alMenos: false, ...cambia });
const papa = (cambia = {}) => ({ regla: 'papa-noche', alimento: 'papa', unidad: '°C', etapa: 'al formar tubérculos', limite: 15, probadoHasta: 21.7, quePasa: 'Forma menos tubérculos', estudio: { cita: 'FAO', url: 'https://ejemplo.pe/e' },
  fuente: { institucion: 'SENAMHI' }, hasta: '2026-12-20', semanas26: DOMINGOS, pierde: { pct: -7, menos: -4, mas: -13, por: '°C' }, lugares: [sitio()], cosechas: [cosecha()], ...cambia });
const agua = (cambia = {}) => papa({ regla: 'papa-agua', unidad: 'días', pierde: null, lugares: [], cosechas: [], hasta: null, fuente: null, limite: 2, semanas26: [], ...cambia });
const limites = (...l) => con((d) => { d.limites = l; });
const pasan = (hace, buenos) => buenos.forEach((x) => assert.doesNotThrow(limites(hace(x)), JSON.stringify(x)));
const noPasan = (hace, malos, que) => malos.forEach((x) => falla('K13', (d) => { d.limites = [hace(x)].flat(); }, que));
const conSitio = (x) => papa({ lugares: [sitio(x)], cosechas: [] }), conCosecha = (x) => papa({ cosechas: [cosecha(x)] });

test('cuánto aguanta cada cultivo: de un estudio, con su unidad y de estos días', () => {
  pasan((x) => x, [papa(), agua(), papa({ semanas26: undefined })]);
  assert.doesNotThrow(limites(papa(), agua()));
  noPasan(() => [papa(), papa()], [0], 'dos veces');
  noPasan(papa, [{ estudio: { cita: 'FAO', url: '' } }, { etapa: '' }, { unidad: '' }, { quePasa: undefined }], 'de qué estudio sale');
  noPasan(papa, [{ hasta: null }, { hasta: '2026-12-05' }, { hasta: '2027-02-01' }, { fuente: null }], 'de quién es la temperatura');
  falla('K12', (d) => { d.limites = [papa({ cuidado: 'Cifra provisional' })]; }, 'habla del trabajo');
});

test('pasar el límite, estar en el borde o no pasarlo es lo que dicen los grados', () => {
  pasan(conSitio, [{ enEtapa: 0, cuenta: false }, { enEtapa: null, cuenta: false }, { valor: 15.1, sobre: 0.1, estado: 'en el límite', cuenta: false }, { valor: 12, sobre: -3, estado: 'dentro', cuenta: false },
    { valor: 15.9, sobre: 0.9, estado: 'pasa' }, { valor: 15.9, sobre: 0.9, estado: 'en el límite', cuenta: false }, { enEtapa: 2, cuenta: false }, { enEtapa: 2 }]);
  noPasan(conSitio, [{ estado: 'en el límite', cuenta: false }, { estado: 'mal', cuenta: false }, { nombre: '' }, { lugar: '15' }, { sobre: 4 }, { valor: null }], 'un lugar repetido');
  noPasan(conSitio, [{ valor: 12, sobre: -3 }, { valor: 20, sobre: 5, estado: 'dentro', cuenta: false }, { valor: 16.1, sobre: 1.1, estado: 'en el límite', cuenta: false }, { valor: 13.9, sobre: -1.1, estado: 'en el límite', cuenta: false }], 'un lugar repetido');
  noPasan(conSitio, [{ cuenta: undefined }, { cuenta: false }, { enEtapa: 0 }, { enEtapa: 1.9 }, { enEtapa: 2.1, cuenta: false }, { enEtapa: undefined }], 'un lugar repetido');
  noPasan(papa, [{ lugares: [sitio(), sitio()] }, { limite: null, pierde: null, cosechas: [] }], 'un lugar repetido');
});

test('las semanas de atrás son veintiséis domingos seguidos y terminan en lo de hoy', () => {
  const corre = (n) => DOMINGOS.map((f) => new Date(Date.parse(f) + n * 864e5).toISOString().slice(0, 10));
  const sabados = corre(-1), tres = (x) => x.slice(-3);
  noPasan(papa, [{ semanas26: [...DOMINGOS.slice(0, 3), '2026-07-20', ...DOMINGOS.slice(4)] }, { semanas26: corre(-7) }, { semanas26: [] }, { semanas26: sabados, hasta: '2026-12-19' }], 'las semanas de atrás');
  noPasan(papa, [{ semanas26: tres(DOMINGOS), lugares: [sitio({ serie: [17, 17, 18.3], usuales: [14, 14, 14] })] }], 'las semanas de atrás');
  const cambia = (k, i, v) => ({ [k]: sitio()[k].with(i, v) });
  noPasan(conSitio, [cambia('serie', 25, 19.3), cambia('usuales', 25, 15), cambia('usuales', 1, null), cambia('serie', 0, '17'), { serie: [18.3] }, { usuales: undefined }], 'las semanas de atrás');
  noPasan(agua, [{ semanas26: DOMINGOS, hasta: '2026-12-20' }], 'las semanas de atrás');
});

test('qué parte del cultivo estaba en esa etapa cada domingo: 26 cifras de 0 a 100, y la última es la de hoy', () => {
  const con12 = (i, v) => ({ etapas: DOMINGOS.map(() => 12).with(i, v) }), pocas = { etapas: [12] };
  pasan(conSitio, [{}, con12(0, 0), con12(0, 100), con12(0, null), { ...con12(25, null), enEtapa: null, cuenta: false }, { ...con12(25, null), enEtapa: undefined, cuenta: false }]);
  noPasan(conSitio, [con12(25, 11), con12(25, null), con12(0, -1), con12(0, 101), con12(0, '12'), pocas], 'las semanas de atrás');
});

test('cuánto se pierde solo va donde se sostiene, y dice hasta dónde se probó', () => {
  noPasan(papa, [{ pierde: null }, { pierde: { pct: -7, menos: -13, mas: -4, por: '°C' } }, { pierde: { pct: 7, menos: 13, mas: 4, por: '°C' } }, { pierde: { pct: -7, menos: -4, mas: -13 } }], 'sin una pérdida que se sostenga');
  noPasan(papa, [{ probadoHasta: null }, { probadoHasta: 15 }, { limite: null, lugares: [], semanas26: [] }], 'hasta dónde se probó');
});

test('una cosecha es de un lugar de la lista, de este año y una sola vez', () => {
  noPasan(conCosecha, [{ cosecha: '2026-07' }, { siembra: '2026-13' }, { valor: null }, { pct: -60 }, { completa: undefined }], 'una cosecha sin');
  noPasan(conCosecha, [{ siembra: '2020-01', cosecha: '2020-06' }, { cosecha: '2029-06' }, { lugar: '2501', nombre: 'Otro' }], 'repetida, de otro año');
  noPasan(papa, [{ cosechas: [cosecha(), cosecha()] }], 'repetida, de otro año');
});

test('cuánto se pierde en una cosecha sale de sus grados', () => {
  const nada = { pct: 0, menos: 0, mas: 0 }, tope = { valor: 23, sobre: 8, pct: -46.9, menos: -26.8, mas: -87.1 };
  // A 17 en un año normal ya se pierde 14: de 86 a 72 es 16,3 menos, y no 28.
  pasan(conCosecha, [{}, { valor: 14.5, sobre: -0.5, ...nada }, { ...tope, alMenos: true }, { usual: 17, pct: -16.3, menos: -8.7, mas: -35.1 }, { pct: -28.3 }]);
  const mal = 'no sale de su temperatura';
  noPasan(conCosecha, [{ sobre: 9 }, { sobre: undefined }, { valor: 13, sobre: -2 }, { pct: -30 }, { menos: -14 }, { mas: -56 }, { ...nada }], mal);
  noPasan(conCosecha, [{ ...tope, alMenos: false }, { alMenos: true }, { ...tope, alMenos: true, pct: -56 }, { usual: 17 }, { pct: -130, menos: -16, mas: -170 }], mal);
});

test('los días de la temperatura de una cosecha son semanas enteras, ya pasadas, entre la siembra y la cosecha', () => {
  const van = ([desde, hasta, mes = '2027-01']) => conCosecha({ desde, hasta, cosecha: mes });
  pasan(van, [['2026-09-07', '2026-10-11'], ['2026-12-14', '2026-12-20'], [undefined, undefined]]);
  const sueltos = [['2026-09-12', '2026-10-10'], ['2026-10-12', '2026-10-11'], ['2026-09-07', undefined], ['7 set', '11 oct']];
  const fuera = [['2026-07-27', '2026-10-11'], ['2026-11-30', '2026-12-27'], ['2026-09-07', '2026-10-11', '2026-10']];
  noPasan(van, [...sueltos, ...fuera], 'los días de la temperatura');
});

/** Tres casos a mano: usual 14; 17 un año (2 grados sobre 15, a 7 % cada uno) y 18 el otro. */
const caso = (valor, pct, menos, mas) => ({ valor, sobre: Number((valor - 15).toFixed(1)), pct, menos, mas, alMenos: false });
const porVenir = (cambia = {}) => ({ lugar: '1502', nombre: 'Barranca', parte: 30, siembra: '2027-04', cosecha: '2027-09', desde: '2027-05-10', hasta: '2027-06-13', usual: 14,
  da: [caso(14, 0, 0, 0), caso(17, -14, -8, -26), caso(18, -21, -12, -39)], ...cambia });
/** Con una sola cosecha, las juntas son esa. */
const sola = ({ lugar, nombre, parte, da }) => ({ lugar, nombre, parte, da: da.map((x) => ({ pct: x?.pct, menos: x?.menos, mas: x?.mas, alMenos: x?.alMenos })) });
const tres = (cambia = {}) => ({ nombres: ['usual', '1998', '1983'], evidencia: 'cuenta', firma: 'otro programa', fuente: { institucion: 'SENAMHI', url: 'https://ejemplo.pe' }, cosechas: [porVenir()], juntas: (cambia.cosechas ?? [porVenir()]).map(sola), ...cambia });
const conTres = (x) => papa({ casos: tres(x) }), conPorVenir = (x) => conTres({ cosechas: [porVenir(x)] });
/** El tomate no tiene una pérdida que se sostenga: solo en qué meses pasaría su límite. */
const porMes = (cambia = {}) => ({ lugar: '1502', nombre: 'Barranca', valores: [{ mes: '2027-04', da: [14, 17, 18] }, { mes: '2027-05', da: [14, 15.5, 16.5] }], pasa: [[], ['2027-04'], ['2027-04', '2027-05']], ...cambia });
const conMeses = (meses) => papa({ pierde: null, cosechas: [], casos: tres({ cosechas: undefined, meses }) }), conMes = (x) => conMeses([porMes(x)]);

test('tres casos: dicen de qué años son, de quién es la temperatura y quién los revisó', () => {
  const mal = 'de qué años son', nombres = [undefined, ['1998', 'usual', '1983'], ['usual', '1998'], ['usual', '1998', '1998'], ['usual', 'espera', '1983'], ['usual', '1998', '2026']];
  pasan(conTres, [{}, { cosechas: [] }, { nombres: ['usual', '1998', '2025'] }]);
  noPasan(conTres, [...nombres.map((n) => ({ nombres: n })), { firma: '' }, { evidencia: 'efecto' }, { evidencia: undefined }, { fuente: undefined }, { fuente: { institucion: 'SENAMHI', url: '' } }, { fuente: { url: 'https://ejemplo.pe' } }], mal);
  noPasan(conTres, [{ meses: [porMes()] }, { cosechas: undefined, meses: [porMes()] }], 'se cuenta por cosecha');
});

test('tres casos: lo que se pierde en una cosecha sale de sus grados, y todavía puede cambiar', () => {
  const da = (i, x) => ({ da: porVenir().da.with(i, x) }), mal = 'no sale de sus grados';
  const empezada = { siembra: '2026-11', cosecha: '2027-04', desde: '2026-12-07', hasta: '2027-01-10', da: [caso(16.4, -9.8, -5.6, -18.2), caso(17.6, -18.2, -10.4, -33.8), caso(18, -21, -12, -39)] };
  pasan(conPorVenir, [{}, empezada, { siembra: '2027-07', cosecha: '2027-12', desde: '2027-08-09', hasta: '2027-09-12' }]);
  noPasan(conPorVenir, [da(1, caso(17, -18, -8, -26)), da(1, { ...caso(17, -14, -8, -26), sobre: 3 }), da(1, null), da(2, null), da(0, null), da(2, caso(17, -14, -7, -26)), { da: [] }, { da: porVenir().da.slice(0, 2) }], mal);
  noPasan(conPorVenir, [da(0, caso(16, -7, -4, -13)), { usual: 13 }, { usual: undefined }, { ...empezada, desde: '2026-11-02', hasta: '2026-12-20' }, { desde: '2027-05-11' }, { lugar: '2501' }, { nombre: '' }], mal);
  noPasan(conPorVenir, [{ cosecha: '2028-02' }, { cosecha: '2027-04' }, { cosecha: 'setiembre' }, { siembra: 'abril' }], mal);
  noPasan(conTres, [{ cosechas: [porVenir(), porVenir()] }], mal);
  const tope = { ...caso(22, -46.9, -26.8, -87.1), alMenos: true };
  pasan(conPorVenir, [{ da: [caso(14, 0, 0, 0), tope, { ...tope, valor: 23, sobre: 8 }] }]);
  noPasan(conPorVenir, [{ da: [caso(14, 0, 0, 0), { ...tope, alMenos: false }, { ...tope, valor: 23, sobre: 8 }] }], mal);
});

test('tres casos: las últimas cuatro semanas se comparan con las mismas de aquellos años', () => {
  const s = sitio(), CANETE = { lugar: '1505', nombre: 'Cañete' }, va = { lugar: '1502', nombre: 'Barranca', da: [s.valor - s.usual + 0.3, 3.2, 2.9] }, mal = 'las últimas semanas';
  const ahora = (x = {}) => conTres({ ahora: { desde: '2026-11-23', hasta: '2026-12-20', entonces: [{ desde: '1997-11-23', hasta: '1997-12-20' }, { desde: '1982-11-23', hasta: '1982-12-20' }], lugares: [va], ...x } });
  const entonces = (i, x) => ({ entonces: ahora().casos.ahora.entonces.with(i, x) });
  pasan(ahora, [{}, { lugares: [] }]);
  noPasan(ahora, [{ desde: '2026-11-30' }, { desde: '2026-11-16', hasta: '2026-12-13' }, { entonces: [] }, entonces(0, { desde: '1998-11-23', hasta: '1998-12-20' }), entonces(1, { desde: '1982-11-16', hasta: '1982-12-13' }), entonces(1, { desde: '1982-12-01', hasta: '1982-12-20' })], mal);
  noPasan(ahora, [{ ...va, ...CANETE }, { ...va, nombre: '' }, { ...va, da: [va.da[0] + 1, 3.2, 2.9] }, { ...va, da: [va.da[0], 3.2] }, { ...va, da: [va.da[0], null, 2.9] }].map((x) => ({ lugares: [x] })), mal);
  const tramo = (ano) => ({ desde: `${ano}-11-16`, hasta: `${ano}-12-13` });
  noPasan(ahora, [{ lugares: [va, va] }, { ...tramo(2026), entonces: [tramo(1997), tramo(1982)] }], mal); // de la semana pasada, todas
});

test('tres casos: las cosechas juntas de un lugar pesan lo que se siembra en cada una', () => {
  const mayo = porVenir({ siembra: '2027-05', cosecha: '2027-10', desde: '2027-06-07', hasta: '2027-07-11', parte: 10, da: [caso(14, 0, 0, 0), caso(15, 0, 0, 0), caso(16, -7, -4, -13)] });
  const cero = { pct: 0, menos: 0, mas: 0, alMenos: false }, bien = { lugar: '1502', nombre: 'Barranca', parte: 40, da: [cero, { pct: -10.5, menos: -6, mas: -19.5, alMenos: false }, { pct: -17.5, menos: -10, mas: -32.5, alMenos: false }] };
  const van = (...juntas) => conTres({ cosechas: [porVenir(), mayo], juntas }), mal = 'las cosechas juntas', con = (i, x) => ({ ...bien, da: bien.da.with(i, { ...bien.da[i], ...x }) });
  pasan((j) => van(j), [bien]);
  noPasan((j) => van(j), [con(1, { pct: -7 }), con(1, { menos: -5 }), con(2, { mas: -26 }), con(2, { alMenos: true }), { ...bien, parte: 30 }, { ...bien, nombre: '' }, { ...bien, lugar: '1505' }, { ...bien, da: bien.da.slice(0, 2) }], mal);
  noPasan((j) => conTres({ cosechas: [porVenir(), mayo], juntas: j }), [undefined, [], [bien, bien]], mal);
  const CANETE = { lugar: '1505', nombre: 'Cañete' };
  const conOtro = (juntas) => papa({ lugares: [sitio(), sitio(CANETE)], casos: tres({ cosechas: [porVenir(), mayo, porVenir(CANETE)], juntas }) });
  pasan(conOtro, [[bien, sola(porVenir(CANETE))]]);
  noPasan(conOtro, [[bien, bien], [bien]], mal);
});

test('tres casos: el mes en que se separan los dos años sale de sus grados', () => {
  const sobre = Array.from({ length: 12 }, (_, i) => (i < 3 ? [[3, 3.9], [0.1, 1], [3, 3.9]][i] : [1.5, 2.5])), uno = (x = {}) => ({ anos: [{ lugar: '1502', nombre: 'Barranca', sobre, separan: '04', ...x }] }), mal = 'en que se separan';
  const juntos = sobre.map(() => [3, 2.1]), diciembre = juntos.with(11, [0, 1]), antes1998 = sobre.with(0, [3, 2]);
  pasan(conTres, [uno(), { anos: [] }, uno({ sobre: juntos, separan: null }), uno({ sobre: diciembre, separan: '12' }), uno({ sobre: antes1998, separan: null })]);
  noPasan(conTres, [uno({ separan: '03' }), uno({ separan: null }), uno({ sobre: juntos }), uno({ sobre: antes1998 }), uno({ sobre: antes1998, separan: '01' }), uno({ sobre: sobre.slice(0, 11) }), uno({ sobre: sobre.with(7, [1, null]) }), uno({ sobre: sobre.with(7, [1]) }), uno({ lugar: '2501' }), uno({ nombre: '' }), { anos: [uno().anos[0], uno().anos[0]] }], mal);
});

test('tres casos: lo que llega a Lima de esos lugares es de los meses de sus cosechas, de temporadas que ya terminaron, y suma', () => {
  const CANETE = { lugar: '1505', nombre: 'Cañete' }, dos = [{ lugar: '1502', nombre: 'Barranca', pct: [20, 15] }, { ...CANETE, pct: [10, 5.1] }], mal = 'lo que llega a Lima';
  const abasto = (x = {}) => papa({ lugares: [sitio(), sitio(CANETE)], casos: tres({ cosechas: [porVenir(), porVenir(CANETE)], abasto: { temporadas: [['2025-09'], ['2026-09']], pct: [30, 20.1], lugares: dos, sinPerder: [], sinNombrar: [], ...x } }) });
  const deUno = { lugares: dos.slice(0, 1), pct: [20, 15] };
  pasan(abasto, [{}, { pct: [30.1, 20] }, { ...deUno, sinNombrar: ['Cañete'] }]);
  const quieta = porVenir({ ...CANETE, da: [caso(14, 0, 0, 0), caso(14, 0, 0, 0), caso(14.5, 0, 0, 0)] }), conQuieta = (x = {}) => papa({ lugares: [sitio(), sitio(CANETE)], casos: tres({ cosechas: [porVenir(), quieta], abasto: { temporadas: [['2025-09'], ['2026-09']], ...deUno, sinPerder: ['Cañete'], sinNombrar: [], ...x } }) });
  pasan(conQuieta, [{}, { sinPerder: [], sinNombrar: ['Cañete'] }]);
  noPasan(conQuieta, [{ lugares: dos, pct: [30, 20.1], sinPerder: [] }, { sinPerder: [] }, { sinPerder: undefined }], mal);
  noPasan(abasto, [{ ...deUno, sinPerder: ['Cañete'] }], mal);
  noPasan(abasto, [{ pct: [31, 20.1] }, { pct: [30] }, { temporadas: [['2025-09'], ['2026-10']] }, { temporadas: [['2026-09'], ['2027-09']] }, { temporadas: [['2026-09']] }, { temporadas: [] }, { temporadas: [], pct: [], lugares: dos.map((x) => ({ ...x, pct: [] })) }, deUno, { sinNombrar: undefined }, { sinNombrar: ['Cañete'] }, { ...deUno, sinNombrar: ['Huaral'] },
    { lugares: [dos[0], dos[0]], pct: [40, 30] }, { lugares: [dos[0], { ...dos[1], nombre: '' }] }, { lugares: [dos[0], { ...dos[1], pct: [10] }] }, { lugares: [{ ...dos[0], pct: [101, 15] }, { ...dos[1], pct: [-71, 5.1] }] }], mal);
});

test('tres casos: lo que faltaría en Lima es de los meses de esas cosechas, va de menos a más y no pasa de lo que esos lugares mandan', () => {
  const CANETE = { lugar: '1505', nombre: 'Cañete' }, mal = 'lo que faltaría en Lima', quieta = (x) => porVenir({ ...x, da: [caso(14, 0, 0, 0), caso(14, 0, 0, 0), porVenir().da[2]] });
  const abasto = { temporadas: [['2025-09'], ['2026-09']], pct: [20, 15.2], lugares: [{ lugar: '1502', nombre: 'Barranca', pct: [20, 15.2] }], sinPerder: [], sinNombrar: [] };
  const lima = (x = {}, mas = {}) => conTres({ abasto, lima: { meses: ['2027-09'], da: [null, [1, 5], [2, 8]], ...x }, ...mas });
  pasan(lima, [{}, { da: [null, [0, 0], [0, 20]] }]);
  noPasan(lima, [{ meses: ['2027-10'] }, { meses: [] }, { meses: undefined }, { da: [[0, 1], [1, 5], [2, 8]] }, { da: [null, null, [2, 8]] }, { da: [null, [5, 1], [2, 8]] }, { da: [null, [1, 5], [2, 21]] }, { da: [null, [-1, 5], [2, 8]] },
    { da: [null, [1, 5.5], [2, 8]] }, { da: [null, [1], [2, 8]] }, { da: [null, [1, 5]] }, { da: undefined }], mal);
  noPasan((x) => lima({}, x), [{ abasto: undefined }], mal);
  const conIslay = (da) => papa({ lugares: [sitio(), sitio(CANETE)], casos: tres({ cosechas: [quieta(), porVenir(CANETE)], abasto: { ...abasto, sinNombrar: ['Cañete'] }, lima: { meses: ['2027-09'], da } }) });
  pasan(conIslay, [[null, null, [2, 8]]]); // solo pierde el que el mercado no nombra: un 0 diría que no falta nada
  noPasan(conIslay, [[null, [0, 0], [2, 8]]], mal);
});

test('tres casos: lo que mandaron la última vez es de esa temporada, cuadra con lo que entró y la frase lleva sus cifras', () => {
  const abasto = { temporadas: [['2025-09'], ['2026-09']], pct: [20, 15.2], lugares: [{ lugar: '1502', nombre: 'Barranca', pct: [20, 15.2] }], sinPerder: [], sinNombrar: [] };
  const bueno = { meses: ['2026-09'], hasta: '2026-09-27', estos: -40, demas: 14, todo: -6, porMes: [-6], frase: 'Mandaron 40 % menos, y las demás, 14 % más.' };
  const con = (x = {}) => conTres({ abasto, lima: { meses: ['2027-09'], da: [null, [1, 5], [2, 8]], paso: { ...bueno, ...x } } });
  pasan(con, [{}, { estos: 0, demas: 0, todo: 0, porMes: [0], frase: 'Mandaron lo usual.' }]);
  noPasan(con, [{ meses: ['2025-09'] }, { hasta: '2026-10-04' }, { hasta: '2026-08-30' }, { hasta: undefined }, { todo: 16 }, { todo: -42 }, { estos: -101 }, { demas: 14.3 }, { porMes: [] }, { porMes: [null] },
    { frase: undefined }, { frase: 'Mandaron 40 % menos.' }, { frase: 'Mandaron 49 % menos, y las demás, 14 % más.' }, { frase: 'Mandaron 140 % menos, y las demás, 14 % más.' }], 'lo que faltaría en Lima');
  const calor = { mes: '2026-09', mandaron: -78, quita: [14, 47], frase: 'Mandaron 78 % menos, y ese calor quita de 14 a 47 %.' }, conCalor = (x = {}) => con({ calor: { ...calor, ...x } });
  pasan(conCalor, [{}, { quita: [14, 77], frase: 'Mandaron 78 % menos, y ese calor quita de 14 a 77 %.' }]);
  noPasan(conCalor, [{ mes: '2025-09' }, { mes: undefined }, { mandaron: -47 }, { mandaron: 78 }, { quita: [47, 14] }, { quita: [47] }, { quita: [-14, 47] }, { quita: [14, 78], frase: 'Mandaron 78 % menos, y ese calor quita de 14 a 78 %.' }, { quita: [14.4, 47] }, { quita: undefined },
    { frase: undefined }, { frase: 'Mandaron 78 % menos.' }, { frase: 'Mandaron 81 % menos, y ese calor quita de 14 a 47 %.' }], 'lo que faltaría en Lima');
  noPasan((x) => con({ calor, ...x }), [{ porMes: [1] }], 'lo que faltaría en Lima');
  falla('K12', (d) => { d.limites = [con({ frase: `${bueno.frase} Cifra provisional.` })].flat(); }, 'habla del trabajo');
  falla('K12', (d) => { d.limites = [conCalor({ frase: `${calor.frase} Cifra provisional.` })].flat(); }, 'habla del trabajo');
});

test('las provincias frescas están lejos del límite y salen una sola vez', () => {
  const HUANCAYO = { lugar: '1201', nombre: 'Huancayo', valor: 8.1 }, mal = 'dice estar fresca', con = (x = {}) => papa({ frescas: [HUANCAYO], sinDecir: ['Huánuco'], ...x }), una = (x) => ({ frescas: [{ ...HUANCAYO, ...x }] });
  pasan(con, [{}, { frescas: [], sinDecir: [] }, una({ valor: 14 })]);
  noPasan(con, [una({ valor: 14.1 }), una({ valor: 16 }), una({ valor: null }), una({ lugar: '12' }), una({ nombre: '' }), { frescas: [HUANCAYO, HUANCAYO] }, { sinDecir: ['Huancayo'] }, { sinDecir: ['Barranca'] }, { sinDecir: [''] }, { sinDecir: undefined }, { frescas: undefined }, una({ nombre: 'Barranca' })], mal);
  noPasan(agua, [{ limite: null, frescas: [], sinDecir: [] }], mal);
});

test('tres casos: los meses en que se pasa el límite salen de sus grados, y no ha empezado ninguno', () => {
  const con = (pasa, ...l) => ({ valores: l.map(([mes, ...da]) => ({ mes, da })), pasa }), mal = 'no salen de sus grados', abril = ['2027-04'], dos = ['2027-04', '2027-05'];
  pasan(conMeses, [[]]);
  pasan(conMes, [{}, con([[], [], abril], ['2027-04', 14, 15.9, 16.9]), con([[], abril, abril], ['2027-04', 14, 15.9, 16.9]), con([[], [], []], ['2027-12', 14, 14, 14])]);
  noPasan(conMes, [{ pasa: [[], [], dos] }, { pasa: [abril, abril, dos] }, { pasa: [[], abril] }, { pasa: [[], dos, dos] }, { lugar: '2501' }, { nombre: '' }, { valores: undefined }], mal);
  noPasan(conMeses, [[porMes(), porMes()], undefined], '');
  noPasan(conMes, [con([[], [], []], ['2027-04', 14, null, null]), con([[], ['2026-12'], ['2026-12']], ['2026-12', 14, 17, 18]), con([[], ['2028-04'], ['2028-04']], ['2028-04', 14, 17, 18]), con([[], dos, dos], ['2027-05', 14, 17, 18], ['2027-04', 14, 17, 18])], mal);
  noPasan(conMes, [con([[], ['2027-03'], ['2027-03']], ['2027-03', 14, 17, 18])], 'es de verano');
});

test('un precio que saltó: lo que pasó con otras verduras, al lado de un día cualquiera y por una semana', () => {
  const FRASE = 'En otras 31 verduras, una semana después de un alza de golpe el precio había bajado 10 % o más en 5 de cada 10 casos, y había subido 10 % o más en 2. En una semana cualquiera, había bajado en 2 y había subido en 2.';
  const alza = (cambia = {}) => ({ id: 'alza-limon', clase: 'alza', alimento: 'limon', nodo: 'precio', evidencia: 'cuenta', firma: 'otro programa', frase: FRASE, salto: { fecha: '2026-12-18', veces: 3.7 }, ahora: { fecha: '2026-12-20', veces: 3.3 },
    desde: '2026-12-19', hasta: '2026-12-26', despues: { baja: [5, 4, 6], sube: [2, 1, 3] }, cualquiera: { baja: 2, sube: 2 }, cuenta: { casos: 142, verduras: 31, desde: '2019-01-01', hasta: '2025-10-31', hecha: '2026-01-15' }, ...cambia });
  const pon = (...l) => (d) => { d.avisos = l; };
  assert.doesNotThrow(con(pon()));
  for (const bien of [{}, { desde: '2026-12-14', hasta: '2026-12-21', salto: { fecha: '2026-12-12', veces: 1.5 } }]) assert.doesNotThrow(con(pon(alza(bien)))); // el 21 es hoy: vale ese día entero
  falla('K14', pon(alza(), alza()), 'dos veces');
  for (const malo of [{ firma: '' }, { evidencia: 'efecto' }, { clase: 'otra' }]) falla('K14', pon(alza(malo)), 'no es un alza');
  for (const malo of [{ cualquiera: undefined }, { cualquiera: { baja: 2 } }, { despues: { baja: [5, 6, 4], sube: [2, 1, 3] } }, { despues: { baja: [50, 40, 60], sube: [2, 1, 3] } }, { cuenta: { ...alza().cuenta, hecha: undefined } }, { cuenta: { ...alza().cuenta, casos: 0 } }]) falla('K14', pon(alza(malo)), 'una semana cualquiera');
  for (const frase of ['', `El limón bajará. ${FRASE}`, FRASE.replace('31', '30'), FRASE.replace('otras 31 verduras', 'las verduras'), `${FRASE} La próxima semana subirá`]) falla('K14', pon(alza({ frase })), 'otras verduras');
  for (const malo of [{ salto: { fecha: '2026-12-18', veces: 1.4 } }, { desde: '2026-12-13', hasta: '2026-12-20', salto: { fecha: '2026-12-12', veces: 2 } }, { hasta: '2026-12-27' }, { ahora: { fecha: '2026-12-22', veces: 3 } }, { ahora: { fecha: '2026-12-18', veces: 3 } }, { desde: '2026-12-18', hasta: '2026-12-25' }]) falla('K14', pon(alza(malo)), 'ya pasó la semana');
  falla('K14', (d) => { pon(alza({ nodo: 'abasto' }))(d); }, 'no muestra');
  falla('K14', (d) => { pon(alza())(d); d.nodos[4].reciente.fecha = '2026-12-17'; }, 'no muestra');
});

const LLUVIA = { 2008: [3, 13, 33, 227, 235, 31], 2012: [6, 5, 81, 290, 139, 64], 2017: [1, 4, 126, 217, 477, 32], 2023: [1, 4, 8, 35, 257, 219] };
const anio = (ano, cambia = {}) => { const l = LLUVIA[ano], s = l[2] + l[3] + l[4] + l[5]; return { ano, lluvia: [...l, 5, 1, 0, 0, 0, 0, 1, 2], semanas: [l[2], l[2] + l[3], s], cosecha: Array(12).fill(20), usual: Array(12).fill(25), ...cambia }; };
/** El limón de Sullana, con los cuatro años de lluvia y uno seco que corre. */
const deLluvia = () => {
  const vacio = Array(12).fill(null), FRASE = 'Cuando de enero a abril llueven 400 mm o más en Sullana, la cosecha suele ser menor. Pasó las cuatro veces desde 2007: 2008, 2012, 2017 y 2023.';
  const ahora = (cambia = {}) => ({ ano: 2026, lluvia: [5, 15, 40, 60, 70, 20, 1, 0, 0, 0, 2, 3, 203, 390], semanas: [40, 100, 170, 190], cosecha: vacio, usual: vacio, hasta: '2026-12-20', apuesta: null, ...cambia });
  const limon = (cambia = {}) => ({ id: 'limon-lluvia', alimento: 'limon', evidencia: 'asociacion', firma: 'otro programa', frase: FRASE, nombre: 'Sullana', umbral: 400, desde: 2007, mesesDeLluvia: [1, 4], anos: [2008, 2012, 2017, 2023].map((a) => anio(a)),
    secos: { anos: 16, semanas: [...Array(17).fill(200), 318] }, ahora: ahora(), fuenteLluvia: { institucion: 'NASA', url: 'https://ejemplo.pe' }, fuenteCosecha: { institucion: 'BCRP', url: 'https://ejemplo.pe' }, ...cambia });
  return { FRASE, ahora, limon };
};
test('«las seis veces» dice desde qué año se miró, y ningún año dibujado es de antes', () => {
  const { FRASE, limon } = deLluvia(), pon = (x) => (d) => { d.repeticiones = [limon(x)]; };
  assert.doesNotThrow(con(pon({})));
  [{ desde: undefined }, { desde: 2001 }, { desde: 2009, frase: FRASE.replace('desde 2007', 'desde 2009') }].forEach((malo) => falla('K15', pon(malo), 'desde cuándo se miró'));
});
test('años en que pasó lo mismo: los elige la lluvia, la frase los nombra a todos y el que corre no se adelanta', () => {
  const { FRASE, ahora, limon } = deLluvia();
  const precio = (cambia = {}, ...mas) => ({ pide: 4, soles: '2026-11', frase: 'En 2012 y 2017 llovió y el limón costó 5.', fuente: { institucion: 'EMMSA', url: 'https://ejemplo.pe' }, anos: [[2012, 5], [2013, 3], [2017, 11], ...mas].map(([ano, soles]) => ({ ano, soles })), ...cambia });
  const pon = (...l) => (d) => { d.repeticiones = l; }, mojado = { lluvia: [5, 15, 140, 160, 170, 20, 1, 0, 0, 0, 2, 3, 203, 390], semanas: [140, 300, 470, 490] };
  const costo = (sale, cumple) => ({ pide: 4, sale, cumple }), salio = (sale, cumple, pide = -20) => ({ pide, sale, cumple }), cambiaAno = (i, x) => limon().anos.map((a, k) => (k === i ? { ...a, ...x } : a));
  for (const bien of [{}, { ahora: ahora({ ...mojado, apuesta: { primera: null, segunda: null, precio: null } }) }, { ahora: ahora({ ...mojado, apuesta: { primera: salio(-20, true), segunda: salio(-10, false, -25), precio: costo(4, true) } }) }, { precio: null }, { precio: precio() }, { precio: precio({}, [2026, 7]), ahora: ahora({ ...mojado, apuesta: { primera: null, segunda: null, precio: costo(3.99, false) } }) },
    { ahora: ahora({ lluvia: [5, 15, null, 60, 70, 20, 1, 0, 0, 0, 2, 3, 203, 390], semanas: [null, 60, 130, 150] }) }]) assert.doesNotThrow(con(pon(limon(bien))));
  falla('K15', pon(limon(), limon()), 'dos veces');
  for (const malo of [{ firma: undefined }, { evidencia: 'efecto' }, { fuenteLluvia: { institucion: 'NASA' } }, { nombre: '' }]) falla('K15', pon(limon(malo)), 'solo va junto');
  for (const frase of [FRASE.replace('suele ser', 'será'), FRASE.replace('suele ser menor', 'suele bajar por eso'), undefined]) falla('K5', pon(limon({ frase })), 'no lo dice');
  falla('K12', pon(limon({ frase: `Cifra provisional. ${FRASE}` })), 'habla del trabajo');
  for (const frase of [FRASE.replace('2012, ', ''), FRASE.replace('y 2023', ', 2023 y 2027')]) falla('K15', pon(limon({ frase })), 'no nombra los mismos');
  const tres = { anos: limon().anos.slice(0, 3), frase: FRASE.replace(' y 2023', '') };
  for (const malo of [tres, { umbral: 530 }, { anos: limon().anos.toReversed() }, { anos: cambiaAno(0, { semanas: [33, 260, 700] }) }, { anos: cambiaAno(0, { cosecha: [20] }) }, { anos: cambiaAno(0, { usual: Array(12).fill('25') }) }]) falla('K15', pon(limon(malo)), 'no pasó la raya');
  for (const semanas of [[...Array(17).fill(200), 400], [...Array(17).fill(200), 100], [318]]) falla('K15', pon(limon({ secos: { anos: 16, semanas } })), 'año seco');
  const enero = ahora({ lluvia: [5, 15, 40, 0, ...Array(10).fill(null)], semanas: [40], hasta: '2026-01-25' });
  falla('K15', pon(limon({ ahora: enero })), 'no ha llegado'); // un cero en febrero, el 25 de enero, diría que no llovió
  assert.doesNotThrow(con(pon(limon({ ahora: { ...enero, lluvia: [5, 15, 40, ...Array(11).fill(null)] } }))));
  for (const malo of [{ hasta: '2026-12-27' }, { ano: 2023 }, { lluvia: [1] }]) falla('K15', pon(limon({ ahora: ahora(malo) })), 'el año que corre');
  for (const malo of [{ apuesta: { primera: null, segunda: null, precio: null } }, mojado, ...[{ primera: salio(-19, true) }, { segunda: undefined }, { precio: undefined }, { precio: costo(3.99, true) }, { precio: costo(4, false) }].map((x) => ({ ...mojado, apuesta: { primera: null, segunda: null, precio: null, ...x } }))]) falla('K15', pon(limon({ ahora: ahora(malo) })), 'cómo salió');
  for (const malo of [precio({}, [2026, 4]), precio({}, [2023, 3.9], [2026, 2]), precio({ frase: '' }), precio({ frase: 'El limón subió por la lluvia' }), precio({ soles: undefined }), precio({ fuente: { institucion: 'EMMSA' } }), precio({ anos: [] }), precio({}, [2011, 2])]) falla('K15', pon(limon({ precio: malo })), 'no separan');
  falla('K12', pon(limon({ precio: precio({ frase: 'Cifra provisional del limón.' }) })), 'habla del trabajo');
});
test('lo que llovió en noviembre y diciembre: la frase lleva sus cifras, este año la pasó y ningún año dibujado la desmiente', () => {
  const { ahora, limon } = deLluvia(), pon = (x) => (d) => { d.repeticiones = [x]; };
  const MM = 'Desde 2000, esos dos meses no habían pasado de 18 mm.', antes = (x = {}, nov = 5, dic = 15) => { const a = ahora({ antes: { desde: 2000, mayor: 16, frase: MM, ...x } }); a.lluvia = [nov, dic, ...a.lluvia.slice(2)]; return limon({ ahora: a }); };
  for (const bien of [antes(), antes({ mayor: 18 }), antes({ frase: null, mayor: 900 }), antes({ desde: 2008, mayor: 11, frase: MM.replace('2000', '2008') })]) assert.doesNotThrow(con(pon(bien))); // noviembre y diciembre de 2007, con 16 mm, son de antes de «desde 2008»
  const dice = (x) => ({ frase: MM.replace(...x) });
  for (const malo of [antes({}, 5, 13), antes({ mayor: 19 }), antes({ mayor: 15 }), antes({ desde: 1998 }), antes(dice(['18', '15'])), antes(dice([' mm', ''])), antes({ frase: `${MM} Hubo 3.` }), antes(dice(['Desde', 'Por eso, desde']))]) falla('K15', pon(malo), 'antes de enero');
  falla('K12', pon(antes(dice(['esos', 'aún falta medir esos']))), 'habla del trabajo');
});

test('en lugar de lo que falta: más barato y no alcanza, las dos cosas o ninguna', () => {
  // Un kilo de papa se paga 4 y al pelarlo quedan 800 kcal: 5 soles por 1 000. Faltan 2 000 t; las dos raíces traen 2 000 y rinden 1 000 kcal por kilo: harían falta 3 600 en total.
  const come = (id, kilo, kcal, bota, energia, toneladas) => ({ id, nombre: id, kilo, kcal, bota, energia, toneladas, ultimo: { fecha: '2026-12-21', valor: kilo } });
  const comidas = () => [come('papa', 4, 100, 20, 5, 8000), come('camote', 1, 100, 0, 1, 1000), come('yuca', 2, 200, 50, 2, 1000), come('olluco', 3, 60, null, 5, 500), come('arroz', 3, 300, 0, 1, null)];
  const frases = (cambia = {}) => ({ titular: 'Con yuca o camote, las mismas calorías cuestan menos de la mitad que con papa, pero entre los dos no alcanzan para cubrir la papa que falta.', kilo: 'Lo que costaba un kilo de papa al por mayor en Lima alcanzaba para dos de yuca.',
    energia: 'Las mismas calorías cuestan menos.', olluco: null, arroz: null, falta: 'El 27 de diciembre no alcanzan. Llegaron 2000 toneladas menos de papa. De los dos llegaron 2000: bastaría con 3600, pero lo más que ha llegado, desde 2019, es 3500.', ...cambia });
  const sale = (cambia = {}) => ({ id: 'papa', nodo: 'abasto', evidencia: 'cuenta', firma: 'otro programa', desde: '2026-11-23', hasta: '2026-12-20', fuentes: [{ institucion: 'MIDAGRI', url: 'https://ejemplo.pe' }], comidas: comidas(),
    recomienda: { institucion: 'INS', fecha: '2026-12-15', url: 'https://ejemplo.pe', comidas: ['camote', 'olluco'] }, falta: { toneladas: 2000, usual: 10000, bastaria: 3600, record: { toneladas: 3500, hasta: '2023-12-24' } }, frases: frases(), ...cambia });
  const pon = (...l) => (d) => { d.sustitutos = l; }, cambiaComida = (id, x) => ({ comidas: comidas().map((c) => (c.id === id ? { ...c, ...x } : c)) }), falta = (x) => ({ falta: { ...sale().falta, ...x } });
  const noPasa = (palabra, ...malos) => malos.forEach((x) => falla('K16', pon(sale(x)), palabra));
  for (const bien of [[], [sale()], [sale({ frases: frases({ kilo: null }) })], [sale(falta({ record: { toneladas: 3552, hasta: '2023-12-24' } }))], [sale({ ...falta({ record: { toneladas: 3601, hasta: '2023-12-24' } }), frases: frases({ falta: frases().falta.replace('3500', '3600') }) })], [sale({ desde: '2026-11-16', hasta: '2026-12-13' })]]) assert.doesNotThrow(con(pon(...bien)));
  falla('K16', pon(sale(), sale()), 'dos veces');
  noPasa('es una cuenta', { firma: ' ' }, { evidencia: 'efecto' }, { fuentes: [] }, { fuentes: [{ institucion: 'MIDAGRI' }] }, { recomienda: undefined }, { recomienda: { ...sale().recomienda, fecha: '2026-12-22' } }, { recomienda: { ...sale().recomienda, fecha: '2026-02-31' } });
  noPasa('cuatro semanas', { nodo: 'precio' }, { nodo: 'otro' }, { desde: '2026-11-30' }, { desde: '2026-11-22', hasta: '2026-12-19' }, { desde: '2026-11-30', hasta: '2026-12-27' }, { desde: '2026-11-02', hasta: '2026-11-29' });
  noPasa('no nombra ninguna', ...[undefined, [], ['camote', 'mashua']].map((l) => ({ recomienda: { ...sale().recomienda, comidas: l } })));
  noPasa('a una comida', { comidas: undefined }, { comidas: comidas().slice(1) }, { comidas: comidas().filter((c) => c.id !== 'yuca') }, { comidas: [...comidas(), comidas()[4]] });
  noPasa('a una comida', ...[{ toneladas: null }, { bota: 100 }, { bota: undefined }, { energia: 1.03 }, { kilo: 0, energia: 0 }, { nombre: '' }, { ultimo: { fecha: '2026-12-22', valor: 1 } }, { ultimo: undefined }].map((x) => cambiaComida('camote', x)));
  noPasa('menos de 10 %', { falta: undefined }, falta({ usual: 9000 }), falta({ toneladas: 2010 }), { ...falta({ toneladas: 990, usual: 10000 }), ...cambiaComida('papa', { toneladas: 9010 }) });
  noPasa('menos de la mitad', cambiaComida('yuca', { kilo: 2.53, energia: 2.53 }));
  noPasa('alguna vez llegó', falta({ record: { toneladas: 3603, hasta: '2023-12-24' } }), falta({ record: undefined }), falta({ record: { toneladas: 3500 } }));
  noPasa('sin decir que no alcanza', ...[{ titular: 'Con yuca o camote, las mismas calorías cuestan menos de la mitad.' }, { titular: 'El camote y la yuca no alcanzan.' }, { titular: 'Con yuca o camote hay más calorías, pero no alcanzan.' }, { falta: 'Harían falta 100 % más.' }, { falta: null }, { energia: null }, { kilo: 'Un kilo de papa alcanzaba para dos de yuca.' }, { kilo: undefined },
    { olluco: 'El olluco subió porque no hay papa.' }].map((x) => ({ frases: frases(x) })), { frases: undefined });
  const dicho = frases().falta, conFrase = (x) => ({ frases: frases(x) });
  noPasa('no sale de las toneladas', ...[['menos de papa', '2000', '2100'], ['los dos', '2000', '2100'], ['', '3600', '4000'], ['', '3500', '3700']].map(([cerca, a, b]) => { const i = dicho.indexOf(a, cerca === 'los dos' ? dicho.indexOf('los dos') : 0); return conFrase({ falta: dicho.slice(0, i) + b + dicho.slice(i + 4) }); }),
    falta({ bastaria: 4000 }), falta({ bastaria: undefined }), { ...falta({ bastaria: 4000 }), ...conFrase({ falta: dicho.replace('3600', '4000') }) }, conFrase({ falta: 'Las dos no alcanzan.' }), conFrase({ arroz: 'El arroz cuesta menos que los dos.' }), conFrase({ olluco: 'El olluco cuesta más que la papa.' }));
  assert.doesNotThrow(con(pon(sale({ ...conFrase({ arroz: 'El arroz cuesta menos que los dos.', olluco: 'El olluco cuesta más que la papa.' }), comidas: comidas().map((c) => ({ ...c, ...({ arroz: { kilo: 2.9, energia: 0.97 }, olluco: { kilo: 3.1, energia: 5.17 } })[c.id] })) }))));
  const grande = { comidas: comidas().map((c) => ({ ...c, toneladas: c.toneladas && 10 * c.toneladas })), falta: { toneladas: 20000, usual: 100000, bastaria: 36000, record: { toneladas: 35000, hasta: '2023-12-24' } } };
  assert.doesNotThrow(con(pon(sale({ ...grande, ...conFrase({ falta: 'Los dos no alcanzan: 20.000 menos de papa; llegaron 20.000, bastaría con 36.000 y lo más, desde 2019, es 35.000.' }) }))));
  falla('K12', pon(sale({ frases: frases({ energia: 'Cifra provisional de las calorías.' }) })), 'habla del trabajo');
});

/** Un día por fila desde el 1 de diciembre: con agua hasta el 9 y casi sin agua desde el 10. Las cifras son inventadas. */
const canal = (cambia = {}) => ({ id: 'poechos-piura', alimento: 'limon', evidencia: 'cuenta', firma: 'otro programa', unidad: 'm³/s', hoy: { valor: 1.86, fecha: '2026-12-19' }, bajo: { de: 5, desde: '2026-12-10', dias: 10 },
  normal: { desde: 9.2, hasta: 17.1, anos: 10, dentro: 8 }, usuales: [['2026-12-05', 10, 20], ['2026-12-12', 9.5, 18], ['2026-12-19', 9.2, 17.1]], vence: '2026-12-24', causa: null,
  serie: Array.from({ length: 19 }, (_, i) => [`2026-12-${String(i + 1).padStart(2, '0')}`, i < 9 ? 15 : 1.86]), fuente: { institucion: 'Quien lo opera', url: 'https://ejemplo.pe' },
  lluvia: { desde: '2026-12-07', hasta: '2026-12-20', mm: 236.4, fuente: { institucion: 'Un satélite', url: 'https://ejemplo.pe' } }, frases: {
    lleva: 'El canal llevó 1,9 m³/s el 19 de diciembre, y menos de 5 desde el 10. En estas semanas, en 8 de los 10 años anteriores, llevó de 9 a 17.',
    riega: 'De él riega un valle, donde del 7 al 20 de diciembre llovieron cerca de 240 mm. El otro riega de otra represa.' }, ...cambia });
const enCanal = (dia, v) => ({ serie: canal().serie.map(([f, x]) => [f, f === dia ? v : x]) });
const enFrases = (k, antes, despues) => ({ frases: { ...canal().frases, [k]: canal().frases[k].replace(antes, despues) } });
const TAPADA = { que: 'barro tapó la toma', fuentes: [{ institucion: 'Un diario', fecha: '2026-12-12', url: 'https://ejemplo.pe/n' }] };
const seTapo = { causa: TAPADA, ...enFrases('lleva', 'desde el 10.', 'desde el 10: barro tapó la toma.') };
const conCanal = (...l) => (d) => { d.riego = l; }, noPasaCanal = (palabra, ...malos) => malos.forEach((x) => falla('K20', conCanal(canal(x)), palabra));
test('el canal casi sin agua: más de una semana, en una época en que suele llevar más, y vence', () => {
  for (const bien of [[], [canal()], [canal(enCanal('2026-12-15', null))], [canal(enCanal('2026-12-10', 4.99))], [canal({ vence: '2026-12-26' })], [canal({ vence: '2026-12-21' })]]) assert.doesNotThrow(con(conCanal(...bien)));
  falla('K20', conCanal(canal(), canal()), 'dos veces');
  noPasaCanal('es una cuenta', { firma: ' ' }, { evidencia: 'efecto' }, { alimento: '' }, { unidad: '' }, { fuente: { institucion: 'Quien lo opera' } }, { fuente: undefined });
  noPasaCanal('uno por uno', { hoy: { valor: 1.86, fecha: '2026-12-22' }, serie: [...canal().serie, ['2026-12-20', 1.86], ['2026-12-21', 1.86], ['2026-12-22', 1.86]] }, { hoy: { valor: 1.86, fecha: '2026-12-18' } }, { hoy: { valor: 2, fecha: '2026-12-19' } },
    { serie: canal().serie.slice(0, -1) }, { serie: canal().serie.filter((_, i) => i !== 14) }, { serie: undefined }, enCanal('2026-12-15', -1));
  noPasaCanal('venció', { vence: '2026-12-20' }, { vence: '2026-12-27' }, { vence: undefined });
  noPasaCanal('más de una semana', enCanal('2026-12-15', 5), enCanal('2026-12-10', null), enCanal('2026-12-09', 4.9), { bajo: { de: 5, desde: '2026-12-10', dias: 11 } }, { bajo: undefined },
    { serie: canal().serie.map(([f]) => [f, f < '2026-12-13' ? 15 : 1.86]), bajo: { de: 5, desde: '2026-12-13', dias: 7 } });
  noPasaCanal('suele llevar así de poco', ...[{ anos: 7, dentro: 5 }, { dentro: 9 }, { desde: 5 }, { desde: 18 }].map((x) => ({ normal: { ...canal().normal, ...x } })), { normal: { ...canal().normal, desde: 5 }, usuales: [['2026-12-19', 5, 17.1]] }, { usuales: [] },
    { usuales: [['2026-12-19', 9, 17.1]] }, { usuales: [['2026-12-12', 9.2, 17.1]] }, { usuales: [['2026-12-12', 20, 10], ['2026-12-19', 9.2, 17.1]] });
});

test('las dos frases del canal van juntas, dicen las cifras de al lado, la lluvia de esas semanas y nada del precio', () => {
  noPasaCanal('una frase sin la otra', { frases: undefined }, { frases: { riega: canal().frases.riega } }, { frases: { lleva: canal().frases.lleva } }, enFrases('riega', ' El otro riega de otra represa.', ''));
  noPasaCanal('las cifras de al lado', ...[['1,9', '2,0'], ['menos de 5', 'menos de 6'], ['en 8 de', 'en 9 de'], ['los 10 años', 'los 11 años'], ['de 9 a', 'de 10 a'], ['a 17', 'a 18'], ['el 19 de', 'el 18 de'], ['desde el 10', 'desde el 9']].map((x) => enFrases('lleva', ...x)));
  const llovio = (x) => ({ lluvia: { ...canal().lluvia, ...x } }), dice = (...x) => enFrases('riega', ...x), seco = dice('llovieron cerca de 240 mm', 'casi no llovió');
  for (const bien of [{ ...llovio({ mm: 3 }), ...seco }, { ...llovio({ hasta: '2026-12-13' }), ...dice('al 20', 'al 13') }]) assert.doesNotThrow(con(conCanal(canal(bien))));
  noPasaCanal('cuánto llovió', { lluvia: undefined }, seco, llovio({ mm: 3 }), { ...llovio({ mm: 10 }), ...seco }, dice('240', '250'), dice('al 20', 'al 19'), dice('del 7', 'del 6'), dice(', donde del 7 al 20 de diciembre llovieron cerca de 240 mm', ''), llovio({ fuente: undefined }), llovio({ fuente: { institucion: 'Un satélite' } }),
    { ...llovio({ desde: '2026-11-30' }), ...dice('del 7', 'del 30 de noviembre') }, { ...llovio({ desde: '2026-12-14' }), ...dice('del 7', 'del 14') }, { ...llovio({ hasta: '2026-12-19' }), ...dice('al 20', 'al 19') }, { ...llovio({ hasta: '2026-12-27' }), ...dice('al 20', 'al 27') });
  noPasaCanal('habla del precio', ...['Por eso faltó agua.', 'El limón subió.', 'El precio del limón es otro.', 'El limón está caro.'].map((x) => dice('otra represa.', `otra represa. ${x}`)));
  falla('K12', conCanal(canal(dice('otra represa.', 'otra represa. Cifra provisional.'))), 'habla del trabajo');
});

test('un corte que viene del mes anterior nombra los dos meses', () => {
  const dia = (i) => new Date(Date.UTC(2026, 10, 16 + i)).toISOString().slice(0, 10), largo = {
    serie: Array.from({ length: 34 }, (_, i) => [dia(i), i < 9 ? 15 : 1.86]), bajo: { de: 5, desde: '2026-11-25', dias: 25 }, lluvia: { ...canal().lluvia, desde: '2026-11-23' } };
  const frases = (corte, llovio) => ({ frases: { lleva: canal().frases.lleva.replace('desde el 10', `desde el ${corte}`), riega: canal().frases.riega.replace('del 7', `del ${llovio}`) } });
  assert.doesNotThrow(con(conCanal(canal({ ...largo, ...frases('25 de noviembre', '23 de noviembre') }))));
  noPasaCanal('las cifras de al lado', { ...largo, ...frases('25', '23 de noviembre') });
  noPasaCanal('cuánto llovió', { ...largo, ...frases('25 de noviembre', '23') });
});

test('por qué se cortó el canal solo se dice con quién lo cuenta', () => {
  assert.doesNotThrow(con(conCanal(canal(seTapo))));
  noPasaCanal('no quién lo cuenta', { causa: undefined }, ...[[], undefined, [{ ...TAPADA.fuentes[0], url: 'ejemplo.pe' }], [{ ...TAPADA.fuentes[0], fecha: undefined }], [{ ...TAPADA.fuentes[0], institucion: '' }]].map((fuentes) => ({ ...seTapo, causa: { ...TAPADA, fuentes } })), { ...seTapo, causa: { ...TAPADA, que: '' } });
  noPasaCanal('las cifras de al lado', { causa: TAPADA }, { ...seTapo, causa: null }, { ...seTapo, causa: { ...TAPADA, que: 'otra cosa tapó la toma' } });
});

/** El documento de estas pruebas es del 21 de diciembre de 2026. Las cifras son inventadas. */
const meses = (...l) => l.map(([mes, extraordinaria, fuerte, moderada, debil, neutra, fria]) => ({ mes, extraordinaria, fuerte, moderada, debil, neutra, fria }));
const dura = (cambia = {}) => ({ id: 'costa', region: 'Niño 1+2', indice: 'ICEN', numero: 22, fecha: '2026-12-15', vence: '2027-01-19', titulo: 'Tabla 10. Probabilidades mensuales para la región Niño 1+2 (diciembre 2026 – marzo 2027)', pagina: 30,
  meses: meses(['2026-12', 100, 0, 0, 0, 0, 0], ['2027-01', 90, 10, 0, 0, 0, 0], ['2027-02', 50, 31, 20, 0, 0, 0], ['2027-03', 20, 30, 20, 10, 10, 8]), fuente: { institucion: 'ENFEN, Informe Técnico N.° 22 de 2026', url: 'https://ejemplo.pe/22' },
  comunicado: { numero: '22-2026', fecha: '2026-12-16', cita: 'Se espera que el evento acabe entre julio y agosto de 2027.' }, termina: ['2027-07', '2027-08'], proximo: '2026-12-30',
  caminos: [{ id: '1998', termina: '2027-08', mar: [3, 3, 3, 3, 3, 2, 2, 1, 0.5, 0, 0, -1] }, { id: '1983', termina: '2027-11', mar: [3, 3, 3, 3, 4, 4, 4, 3, 2, 1, 1, 0] }, { id: 'largo', termina: null, anos: [{ ano: 1983 }, { ano: 2015, desde: '2027-09' }], mar: [3, 3, 3, 3, 4, 4, 4, 3, 2, 2, 2, 2] }], ...cambia });
const conDura = (...l) => (d) => { d.duracion = l; }, noPasaDura = (palabra, ...malos) => malos.forEach((x) => falla('K22', conDura(dura(x)), palabra));
test('cuánto dura El Niño: la tabla de la costa, del informe que se nombra, con meses que siguen y suman 100', () => {
  const termina = (cita, l) => ({ comunicado: { ...dura().comunicado, cita }, termina: l }), sinPrimero = { meses: dura().meses.slice(1) };
  for (const bien of [[], [dura()], [dura({ proximo: null })], [dura(termina(null, null))], [dura(sinPrimero)], [dura({ vence: '2026-12-21' })], [dura(termina('Julio y agosto de 2027 serían los últimos meses.', ['2027-07', '2027-08']))], [dura(termina('Acabaría en setiembre de 2027.', ['2027-09', '2027-09']))], [dura(termina('Acabaría en septiembre de 2027.', ['2027-09', '2027-09']))],
    [dura(termina('Acabaría entre diciembre y enero de 2028.', ['2027-12', '2028-01']))]]) assert.doesNotThrow(con(conDura(...bien)));
  falla('K22', conDura(dura(), dura()), 'dos veces');
  noPasaDura('no es la de la costa', { titulo: 'Tabla 9. Probabilidades mensuales para la región Niño 3.4 (Pacífico central)' }, { titulo: 'Tabla 9. Regiones Niño 1+2 y Niño 3,4' }, { titulo: 'Tabla 9. Regiones Niño 1+2 y Niño 3.4' }, { titulo: 'Tabla 9. Probabilidades mensuales' }, { indice: 'ONI' }, { id: 'centro' });
  noPasaDura('de qué informe', { numero: 23 }, { numero: '22' }, { pagina: undefined }, { fuente: undefined }, { fuente: { institucion: 'ENFEN', url: 'https://ejemplo.pe/22' } }, { fuente: { ...dura().fuente, url: 'ejemplo.pe' } });
  noPasaDura('venció', { vence: '2026-12-20' }, { vence: '2027-01-20' }, { vence: undefined }, { fecha: undefined }, { fecha: '2026-12-22' }, { fecha: '2026-12', vence: '2026-12-30' }, { vence: '2026-12-3' });
  noPasaDura('uno tras otro', { meses: [] }, { meses: undefined }, { meses: dura().meses.filter((_, i) => i !== 2) }, { meses: dura().meses.toReversed() }, { meses: [{ ...dura().meses[0], mes: '2026-13' }] }, { meses: [{ ...dura().meses[0], mes: 'diciembre' }] });
  noPasaDura('ya pasó', { meses: [{ ...dura().meses[0], mes: '2026-11' }, ...dura().meses] });
  const cambiaMes = (x) => ({ meses: dura().meses.map((m, i) => (i === 3 ? { ...m, ...x } : m)) });
  noPasaDura('2027-03 no suma 100', ...[{ fria: 7 }, { fria: 13 }, { fria: undefined }, { fria: null }, { fuerte: 30.5 }, { fuerte: -1, fria: 39 }, { extraordinaria: 101, fuerte: 0, moderada: 0, debil: 0, neutra: 0, fria: 0 }].map(cambiaMes));
});

test('cuándo acaba El Niño solo se dice con la oración del ENFEN, y el peor caso no lleva mes', () => {
  const dice = (cambia, mas) => ({ comunicado: { ...dura().comunicado, ...cambia }, ...mas });
  noPasaDura('de qué comunicado', { comunicado: undefined }, dice({ numero: '22' }), dice({ fecha: undefined }), dice({ fecha: '2026-12-22' }), dice({ fecha: '2026-11-31' }), { proximo: '2026-12-16' }, { proximo: 'pronto' }, { proximo: undefined });
  noPasaDura('no es lo que dice', { termina: undefined }, dice({ cita: null }), { termina: ['2027-06', '2027-08'] }, { termina: ['2027-07', '2027-09'] }, { termina: ['2027-08', '2027-07'] }, { termina: ['2027-07'] }, { termina: ['2028-07', '2028-08'] }, { termina: ['julio', 'agosto'] }, { termina: ['2027-7', '2027-8'] },
    dice({ cita: 'El mayor calor sería en 2027.' }, { termina: ['2027-05', '2027-05'] }), { termina: [] });
  const [a, b, c] = dura().caminos;
  noPasaDura('los caminos', { caminos: undefined }, { caminos: [a, b] }, { caminos: [b, a, c] }, { caminos: [a, b, { ...c, termina: '2027-12' }] }, { caminos: [{ ...a, termina: null }, b, c] }, { caminos: [a, { ...b, termina: '1983' }, c] },
    { caminos: [{ ...a, termina: '2027-09' }, b, c] }, { caminos: [a, { ...b, mar: b.mar.with(11, null) }, c] }, { caminos: [a, { ...b, mar: undefined }, c] }, { caminos: [{ ...a, mar: a.mar.slice(0, 11) }, b, c] },
    { caminos: [a, b, { ...c, mar: b.mar }] }, { caminos: [a, b, { ...c, mar: undefined }] }, { caminos: [a, b, { ...c, mar: c.mar.slice(0, 11) }] }, { caminos: [a, b, { ...c, mar: c.mar.with(3, 0.5) }] }, { caminos: [a, b, { ...c, mar: c.mar.with(3, '3') }] }, { caminos: [a, b, { ...c, mar: c.mar.with(11, undefined) }] });
  noPasaDura('los caminos', ...[{ anos: undefined }, { anos: [{ ano: 1983 }] }, { anos: [{ ano: 1983 }, { ano: 2015 }] }, { anos: [{ ano: 1983 }, { ano: 2015, desde: '2028-09' }] }, { anos: [{ ano: 1998 }, c.anos[1]] }, { anos: [...c.anos, { ano: 2026, desde: '2027-11' }] },
    { mar: c.mar.with(2, 3.1) }, { mar: c.mar.with(11, null) }].map((x) => ({ caminos: [a, b, { ...c, ...x }] })));
});

test('pasado 2027 los caminos no van: hablarían de un año que ya fue', () => {
  const en2028 = (caminos) => (d) => { d.generado = '2028-01-05T12:00:00Z'; d.duracion = [dura({ fecha: '2028-01-02', vence: '2028-02-06', meses: meses(['2028-01', 0, 0, 0, 50, 50, 0]), caminos, comunicado: { ...dura().comunicado, fecha: '2028-01-02', cita: null }, termina: null, proximo: null })]; };
  const dice = (caminos) => { try { con(en2028(caminos))(); return ''; } catch (e) { return String(e); } };
  assert.match(dice(dura().caminos), /K22.*los caminos/); assert.doesNotMatch(dice([]), /K22/); // lo demás de ese documento es viejo y otra regla lo dice
});

test('lo que costó la comida en 1998 va con su firma, con sus doce meses y con el año que fue distinto', () => {
  const caro = { ano: 1998, que: 'doce verduras', meses: Array(12).fill(9), alimentos: { papa: Array(12).fill(1) }, frases: ['En 1998, caras de abril a junio.', 'En 2023 fue distinto.'], usual: 'dos años', fuente: { institucion: 'INEI', url: 'https://ejemplo.pe' }, firma: 'Validación' };
  const [a, b, c] = dura().caminos, lleva = (x, en = 0) => ({ caminos: [a, b, c].map((y, i) => (i === en ? { ...y, caro: { ...caro, ...x } } : y)) });
  assert.doesNotThrow(con(conDura(dura(lleva({})))));
  noPasaDura('lo que costó la comida', lleva({}, 1), ...[{ ano: 2023 }, { firma: ' ' }, { meses: Array(11).fill(9) }, { alimentos: { papa: [1] } }, { frases: caro.frases.slice(0, 1) }, { frases: [caro.frases[1], caro.frases[0]] }, { frases: [caro.frases[0], 'En 1998 también.'] },
    { frases: ['En 1998, El Niño subió los precios.', caro.frases[1]] }, { usual: '' }, { fuente: undefined }, { fuente: { ...caro.fuente, url: 'ejemplo.pe' } }].map((x) => lleva(x)));
  falla('K12', conDura(dura(lleva({ usual: 'dos años, pendiente de revisar' }))), 'habla del trabajo');
  const COSECHA = { alimento: 'papa', dice: 'En 1998 se cosechó algo más, pero vino antes: de enero a marzo, 50 % más; de junio a julio, 20 % menos. La cosecha sola no lo explica: ya estaba cara desde abril.', miles: { ano: [1000, 1040], 'enero a marzo': [200, 300], 'junio a julio': [100, 80] }, fuente: { institucion: 'INEI', url: 'https://ejemplo.pe' }, firma: 'Validación' };
  const cosecha = (x) => lleva({ alimentos: { papa: [0, 9, 24, 25, 80, 9, 9, 9, 9, 9, 9, 9] }, cosecha: { ...COSECHA, ...x } }), dice = (de, a) => { assert.ok(COSECHA.dice.includes(de)); return { dice: COSECHA.dice.replace(de, a) }; };
  assert.doesNotThrow(con(conDura(dura(cosecha({})))));
  noPasaDura('lo que costó la comida', ...[{ firma: '' }, { fuente: { institucion: 'INEI', url: 'inei' } }, { miles: undefined }, { miles: { ...COSECHA.miles, ano: [1000, 990] } }, { miles: { ...COSECHA.miles, ano: [1000, 1100] } }, { miles: { ano: [1000, 1040], 'enero a marzo': [200, 300] } }, { miles: { ...COSECHA.miles, 'junio a julio': [100, 90] } }, { miles: { ...COSECHA.miles, agosto: [1, 2] } },
    dice('algo más', 'más'), dice('En 1998', 'Se vio que en 1998'), dice('50 % más', '51 % más'), dice('20 % menos', '20 % más'), dice('desde abril', 'desde marzo'), dice('desde abril', 'desde abril, creemos'), dice('La cosecha sola no lo explica:', 'Eso lo explica:'), dice('La cosecha sola no lo explica: ya', 'Ya'), dice('20 % menos', '20 % menos, y 7 % en la sierra'), dice('pero vino antes', 'y por eso subió')].map(cosecha));
  const con2023 = (x) => conDura(dura(lleva({ frases: [caro.frases[0], x] })));
  assert.doesNotThrow(con(con2023('En 2023 fue distinto: con El Niño todavía ahí, costaban lo de siempre.'))); falla('K12', con2023('En 2023 todavía no se sabe.'), 'habla del trabajo');
});

test('los meses cálidos seguidos suman desde su primer mes, y «si acaba» es en los meses que dice el ENFEN', () => {
  const julio = { mes: '2027-07', meses: 17 }, agosto = { mes: '2027-08', meses: 18 }, diciembre = { mes: '2027-12', meses: 22 };
  const calido = { desde: '2026-03', hasta: '2026-10', meses: 8, umbral: 0.5, siAcaba: [julio, agosto], siSigue: diciembre, masLargos: { meses: 17, desde: ['1997-04'] }, dice: 'Van 8. Si acaba, 17 o 18; los más largos, 17. Si sigue, 22, y ninguno duró tanto.',
    fuente: { institucion: 'IGP', url: 'https://ejemplo.pe/icen' }, firma: 'revisión aparte' };
  const lleva = (x, mas = {}) => ({ calido: { ...calido, ...x }, ...mas }), sinMes = { termina: null, comunicado: { ...dura().comunicado, cita: null } };
  const enDiciembre = { termina: ['2027-12', '2027-12'], comunicado: { ...dura().comunicado, cita: 'Acabaría en diciembre de 2027.' } }, corto = 'Van 8. Si acaba, 17 o 18; los más largos, 17.', SIN_FIN = 'Van 8. Los más largos, 17. Si llegara a diciembre de 2027 serían 22, y ninguno duró tanto.';
  for (const bien of [lleva({}), lleva({ siAcaba: [], dice: SIN_FIN }), lleva({ siAcaba: [], dice: SIN_FIN }, sinMes), lleva({ siSigue: null, dice: corto }), lleva({ siAcaba: [diciembre], siSigue: null, dice: 'Van 8. Si acaba, 22; los más largos desde 1950, 17.' }, enDiciembre)]) assert.doesNotThrow(con(conDura(dura(bien))));
  noPasaDura('los meses cálidos', ...['Van 8. Si acaba, 17 o 18; los más largos, 19 y no 17. Si sigue, 22.', 'Van 8. Si acaba, 17 o 18; los más largos, 17. Llegará a 22.', 'Van 8. Si acaba, 17 o 18; los más largos, 17. Si sigue, serán 22.', `${calido.dice} Como en 2028.`].map((dice) => lleva({ dice }))); // una cifra de más, o algo que se da por hecho
  noPasaDura('los meses cálidos', lleva({}, sinMes), lleva({ siAcaba: [diciembre] }, enDiciembre), ...[{ hasta: '2026-010' }, { firma: null }, { meses: 9 }, { meses: 9, dice: `${calido.dice} 9` }, { umbral: 0.4 }, { desde: '2026-02' }, { desde: undefined }, { fuente: undefined },
    { dice: 'Van 8. Si acaba, 17 o 18. Si sigue, más.' }, { dice: 'Van 8. Si acaba, 17 o 118; los más largos, 17. Si sigue, 22.' }, { masLargos: undefined }, { masLargos: { meses: 16 } }, { siAcaba: [agosto] }, { siAcaba: [julio] }, { siAcaba: [agosto, julio] }, { siAcaba: undefined },
    { siAcaba: [julio, { ...agosto, meses: 17 }] }, { siSigue: undefined }, { siSigue: { mes: '2027-11', meses: 21 }, dice: `${calido.dice} 21` }, { siSigue: null, dice: `${corto.slice(0, -1)}, y ninguno duró tanto.` }, { hasta: '2026-12', meses: 10, dice: `${calido.dice} 10` }].map((x) => lleva(x)));
});

/** La cadena de El Niño a la gente, con cifras inventadas: seis cajas dicen algo de 2027, el mínimo; el dengue solo trae lo contado, y el combustible viene de afuera. */
const DE_QUIEN = { quien: 'Uno', fecha: '2026-12-18', url: 'https://ejemplo.pe/uno', cita: 'lo que dijo' };
const dijo = (valor, mas = {}) => ({ valor, cuando: '2027', unidad: 'u', seguridad: 'media', ...DE_QUIEN, ...mas }), midio = (valor, mas = {}) => dijo(valor, { cuando: '1998', evento: '1997-98', ...mas });
const VENCE = { vence: { fecha: '2026-12-31', que: 'sale el que sigue' } }, CONTADO = { valor: 9, unidad: 'casos', mes: '2026-11', que: 'lo contado', quien: 'Otro', url: 'https://ejemplo.pe/otro', vence: '2026-12-31' };
const unaCaja = (id, columna, mas = {}) => ({ id, columna, nombre: id, unidad: 'u', dice: `Lo que se espera de ${id}`, diceAntes: null, esperado: dijo(-1, VENCE), antes: midio(-2), fuentes: [DE_QUIEN], ...mas });
const elAno = (ano, total, mas = {}) => ({ ano, total, campo: total / 2, pesca: total / 4, fabricas: total / 4, hidrocarburos: 0, otros: 0, ...mas });
const tramo = (de, a, clase, texto, mas = {}) => ({ de, a, clase, texto, ...DE_QUIEN, ...mas });
const cadena = () => ({ id: 'nino', firma: 'revisión aparte', quienes: 'Lo que ya publicaron otros', columnas: ['a', 'b', 'c', 'd', 'e'],
  cajas: [unaCaja('mar', 0), unaCaja('calor', 1), unaCaja('lluvia', 1, { esperado: dijo(300, { masDe: true, ...VENCE }), antes: midio(320, { masDe: true }), soloFrase: true }), unaCaja('salud', 2, { esperado: undefined, ultimo: CONTADO }),
    unaCaja('comida', 2, { otrosEsperado: [dijo(1)], otrosAntes: [midio(-3)], vuelve: [{ desde: '2027-07', dice: 'en la segunda mitad', ...DE_QUIEN }], porDuracion: { unidad: 'v', dice: 'Si dura más, el doble', central: dijo(-8), siDuraMas: dijo(-17) } }),
    unaCaja('combustible', 3, { afuera: true, esperado: undefined, antes: undefined }), unaCaja('precios', 3), unaCaja('pbi', 4, { partes: [elAno(1998, 2), elAno(2027, 1, { esperado: true })] })],
  flechas: [tramo('mar', 'calor', 'estudio', 'El mar calienta el aire'), tramo('mar', 'lluvia', 'estudio', 'Con el mar caliente llueve'), tramo(['lluvia', 'calor'], 'salud', 'estudio', 'Las dos, juntas'), tramo('calor', 'comida', 'van juntos', 'En los veranos calientes salió menos'),
    tramo('lluvia', 'comida', 'medido', 'El agua arrasa sembríos', { cuando: 'marzo de 2017' }), tramo('comida', 'precios', 'lo dice', 'Según Uno, los precios pueden subir'), tramo('combustible', 'precios', 'lo dice', 'Según Uno, sube el flete', { cuando: 'diciembre' }), tramo('comida', 'pbi', 'cuenta', 'Es parte de lo que pierde el país')] });
/** Cambia una caja, una flecha o la cadena entera. */
const conCadena = (cambia = () => {}) => (d) => { const x = cadena(); cambia(x); d.arrastre = [x]; }, suCaja = (id, mas) => conCadena((x) => Object.assign(x.cajas.find((c) => c.id === id), mas)), suFlecha = (i, mas) => conCadena((x) => Object.assign(x.flechas[i], mas));
const noEncadena = (palabra, ...malos) => malos.forEach((m) => falla('K25', m, palabra));

test('la cadena de El Niño: cada caja con su cifra, su unidad y quién la dijo', () => {
  for (const bien of [conCadena(), (d) => { d.arrastre = []; }, suCaja('mar', { esperado: dijo(-1, { vence: { fecha: '2026-12-21' } }) }), suCaja('pbi', { partes: undefined }), suCaja('mar', { esperado: dijo(-1, { fecha: '2026-12-21', ...VENCE }) }), suCaja('calor', { antes: undefined })]) assert.doesNotThrow(con(bien));
  falla('K25', (d) => { d.arrastre = [cadena(), cadena()]; }, 'dos veces');
  noEncadena('quién la revisó', conCadena((x) => { x.firma = ' '; }), conCadena((x) => { x.firma = null; }), conCadena((x) => { x.quienes = ''; }), conCadena((x) => { x.columnas.pop(); }));
  noEncadena('repite una caja', conCadena((x) => { x.cajas.push(unaCaja('mar', 0)); }), conCadena((x) => { x.cajas = x.cajas.slice(0, 5); }), conCadena((x) => { for (let i = 0; i < 7; i += 1) x.cajas.push(unaCaja(`otra-${i}`, 0)); }));
  assert.doesNotThrow(con(conCadena((x) => { for (let i = 0; i < 6; i += 1) x.cajas.push(unaCaja(`otra-${i}`, 0)); }))); // catorce
  noEncadena('nombre, frase o columna', suCaja('mar', { nombre: '' }), suCaja('mar', { dice: null }), suCaja('mar', { columna: -1 }), suCaja('pbi', { columna: 5 }), suCaja('mar', { columna: 0.5 }));
  noEncadena('ninguna cifra', suCaja('salud', { antes: undefined }));
  noEncadena('misma unidad', suCaja('mar', { antes: midio(-2, { unidad: 'km' }) }), suCaja('comida', { otrosEsperado: [dijo(1, { unidad: '' })] }), suCaja('comida', { otrosAntes: [midio(1, { unidad: 'v' })] }), suCaja('mar', { unidad: 'km' }));
  noEncadena('lo de otra vez', ...[{ evento: '' }, { valor: null }, { cuando: undefined }, { quien: '' }, { cita: '' }, { url: 'ejemplo.pe' }, { fecha: '18 de diciembre' }].map((m) => suCaja('mar', { antes: midio(-2, m) })), suCaja('comida', { otrosAntes: [midio(1, { evento: undefined })] }));
  noEncadena('de dónde salen', suCaja('combustible', { fuentes: [] }), suCaja('mar', { fuentes: [{ quien: 'Uno' }] }), suCaja('mar', { fuentes: [{ ...DE_QUIEN, quien: '' }] }));
  noEncadena('cuándo se recupera', ...[{ quien: '' }, { dice: '' }, { desde: 'julio' }, { desde: '2027-13' }].map((m) => suCaja('comida', { vuelve: [{ desde: '2027-07', dice: 'en julio', ...DE_QUIEN, ...m }] })));
  noEncadena('no suman', ...[elAno(1998, 2, { otros: 0.1 }), elAno(1998, 2, { otros: undefined }), elAno(1998, 2, { otros: -1, campo: 2 }), elAno(1998, 3), elAno(2027, 2, { esperado: true })].map((p) => suCaja('pbi', { partes: [p] })));
  falla('K12', suCaja('mar', { dice: 'Una cifra provisional' }));
  falla('K12', suFlecha(0, { texto: 'No se ha aprobado' }));
});

test('la cadena de El Niño: lo que pasó las otras veces sale de sus casos, y se va antes de que haya una más', () => {
  const CASOS = [['1992', 24], ['de 1997 a 1998', 15], ['2015', 61]].map(([cuando, valor]) => ({ cuando, valor })), VEZ = { dice: 'Desde 1990, las tres veces que se juntaron, se pescó de 15 a 61 de cada 100 toneladas.', unidad: 'de cada 100 toneladas', casos: CASOS, fuentes: [DE_QUIEN], ...VENCE };
  const veces = (m) => suCaja('comida', { otrasVeces: { ...VEZ, ...m } }), dicen = (dice) => veces({ dice }), elUltimo = (m) => veces({ casos: CASOS.map((x, i) => (i === 2 ? { ...x, ...m } : x)) });
  for (const bien of [{}, { casos: CASOS.slice(1), dice: 'Desde 1990, las dos veces, de 15 a 61 de cada 100 toneladas.' }, { vence: { ...VENCE.vence, fecha: '2026-12-21' } }, { vence: { ...VENCE.vence, fecha: '2027-06-23' } }]) assert.doesNotThrow(con(veces(bien)));
  noEncadena('lo que dan sus casos', veces({ casos: undefined }), veces({ casos: [] }), veces({ casos: CASOS.slice(2), dice: 'Desde 1990, las una veces, de 61 a 61 de cada 100 toneladas.' }), veces({ casos: CASOS.slice(1) }), veces({ casos: [...CASOS, { cuando: '2023', valor: 53 }] }),
    ...[{ valor: '61' }, { valor: 62 }, { cuando: '' }, { cuando: '1992' }, { cuando: '2027' }].map(elUltimo), veces({ unidad: '' }), veces({ dice: '' }),
    ...['Hubo cinco: las cinco veces, de 15 a 61 de cada 100 toneladas.', 'Desde 1990, las tres veces, de 24 a 61 de cada 100 toneladas.', 'Otras tres veces, de 15 a 61 de cada 100 toneladas.', 'Desde 1990, las tres veces, de 61 a 15 de cada 100 toneladas.', 'Desde 1990, las tres veces, de 15 a 61 de cada 100 soles.', 'En 2027, como las tres veces, de 15 a 61 de cada 100 toneladas.', 'Volvería como las tres veces, de 15 a 61 de cada 100 toneladas.', `${VEZ.dice} Lo usual son 2581.`].map(dicen));
  noEncadena('las otras veces no dice de dónde', veces({ fuentes: undefined }), veces({ fuentes: [] }), veces({ fuentes: [DE_QUIEN, { ...DE_QUIEN, cita: '' }] }));
  noEncadena('las otras veces ya venció', ...[undefined, { fecha: '2027-01-31' }, { ...VENCE.vence, fecha: '2026-12-20' }, { ...VENCE.vence, fecha: '2027-06-24' }].map((vence) => veces({ vence })));
  falla('K12', dicen(`${VEZ.dice} Cifra provisional.`)); falla('K12', suCaja('salud', { ultimo: { ...CONTADO, dice: 'Cifra provisional' } }));
});

test('la cadena de El Niño: lo que queda de cada 100 cabe entre nada y el doble, y su frase y su cita dicen cuánto cambió', () => {
  const U = 'de cada 100 que producía el año antes de El Niño', CITA = 'Pesca: -35,7 % en 2026 y 14,9 % en 2027', DICE = 'En 2026 habría producido 36 % menos, y en 2027 quedaría 26 % por debajo.';
  const nivel = ({ v = 74, otro = 64, antes = 90, dice = DICE, cita = CITA } = {}) => suCaja('calor', { unidad: U, dice, esperado: dijo(v, { ...VENCE, unidad: U, cita, otroAno: { valor: otro, cuando: '2026' } }), antes: midio(antes, { unidad: U }) });
  for (const bien of [{}, { antes: 0 }, { v: 200 }, { antes: 200 }, { otro: 136 }]) assert.doesNotThrow(con(nivel(bien)), JSON.stringify(bien));
  noEncadena('menos de 0 ni más de 200', nivel({ v: -26 }), nivel({ v: 201 }), nivel({ antes: -10 }), nivel({ antes: 250 }), nivel({ otro: -36 }));
  noEncadena('la cifra del otro año', nivel({ otro: 36 }), nivel({ otro: 65 }), nivel({ dice: 'En 2026 habría producido 64, y en 2027, 74.' }), nivel({ cita: 'Pesca: 64 en 2026' }));
});

test('la cadena de El Niño: lo que otros calculan es de un año que la caja trae, y su cita lo dice', () => {
  const otro = (m = {}) => suCaja('pbi', { partes: [elAno(1998, 2), elAno(2026, 1.1, { esperado: true }), elAno(2027, 1, { esperado: true })], otrosEsperado: [dijo(-1.5), dijo(-1.2, { cuando: '2026', cita: 'restará 1,2 puntos al avance de 2026 y 1,5 en 2027', ...m })] });
  assert.doesNotThrow(con(otro())); assert.doesNotThrow(con(otro({ cuando: '2027', cita: 'lo que dijo' })));
  noEncadena('un año que la caja no trae', otro({ cuando: '2025', cita: '1,2 en 2025' }), otro({ cuando: '1998', cita: '1,2 en 1998' }), otro({ cita: 'restará 1,3 en 2026' }), otro({ cita: 'restará 1,2' }), suCaja('comida', { otrosEsperado: [dijo(1, { cuando: '2026', cita: '1 en 2026' })] }));
});

test('la cadena de El Niño: lo que se espera dice cuánto, quién y qué día, y vence', () => {
  const espera = (m) => suCaja('calor', { esperado: dijo(-1, { ...VENCE, ...m }) });
  noEncadena('quién lo dijo o qué día', ...[{ valor: '1' }, { cuando: '' }, { quien: '' }, { cita: undefined }, { url: '' }, { fecha: '2026' }, { fecha: '2026-12-22' }].map(espera), suCaja('comida', { otrosEsperado: [dijo(1, { fecha: '2026-12' })] }));
  noEncadena('ya venció', espera({ vence: { fecha: '2026-12-20' } }), espera({ vence: undefined }), espera({ vence: { fecha: 'pronto' } }));
  const conSuRango = (mas, dice = 'Serían entre -3 y 0') => suCaja('calor', { dice, esperado: dijo(-1, { seguridad: 'baja', ...VENCE, ...mas }) });
  assert.doesNotThrow(con(conSuRango({ rango: [-3, 0] })));
  assert.doesNotThrow(con(suCaja('salud', { dice: 'Serían entre 1 y 9', esperado: dijo(5, { rango: [1, 9], ...VENCE }) })));
  noEncadena('sin su rango', conSuRango({}), conSuRango({ rango: [-3] }), conSuRango({ rango: [0, -3] }), conSuRango({ rango: [-3, 0] }, 'Sería 1 menos'), suCaja('calor', { dice: 'Serían entre -9 y -2', esperado: dijo(-1, { seguridad: 'baja', rango: [-9, -2], ...VENCE }) }), suCaja('salud', { esperado: dijo(5, VENCE) }));
  noEncadena('dos «más de»', suCaja('lluvia', { soloFrase: undefined }));
  assert.doesNotThrow(con(suCaja('lluvia', { soloFrase: undefined, antes: midio(320) })));
  const dura = cadena().cajas[4].porDuracion;
  noEncadena('si dura más', ...[{ siDuraMas: dijo(-17, { quien: 'Otro' }) }, { siDuraMas: undefined }, { central: dijo(null) }, { dice: '' }, { unidad: undefined }].map((m) => suCaja('comida', { porDuracion: { ...dura, ...m } })));
  const COSTO = dijo(-30000, { unidad: 'millones de soles', cuando: '2026 y 2027', quien: 'Uno (U), en Radio', dice: 'Son casi 30 000 millones de soles, según Uno.' });
  const cuesta = (m) => suCaja('pbi', { partes: undefined, esperado: dijo(-1, { ...VENCE, enSoles: { ...COSTO, ...m } }) });
  for (const bien of [{}, { dice: 'Son casi 30\u00a0000 millones de soles, según Uno.' }, { valor: -900, dice: 'Uno calcula 900 millones de soles.' }]) assert.doesNotThrow(con(cuesta(bien)));
  noEncadena('lo que cuesta en soles', ...[{ valor: 30000 }, { valor: '-30000' }, { valor: -3000 }, { cuando: '' }, { quien: '' }, { quien: 'Otro' }, { cita: '' }, { url: 'ejemplo.pe' }, { fecha: '2026-12-22' }, { fecha: '2026' }, { unidad: 'soles' }, { dice: '' }, { dice: undefined },
    { dice: 'Son casi 30 000 millones de dólares, según Uno.' }, { dice: 'Son casi 30 000 millones de soles.' }, { dice: 'Son 20 000 o 30 000 millones de soles, según Uno.' }, { dice: 'Son muchos millones de soles, según Uno.' }].map(cuesta));
  falla('K12', cuesta({ dice: 'Son casi 30 000 millones de soles, según Uno, cifra provisional.' }));
  const empleos = (m, mas = {}) => suCaja('calor', { dice: 'Uno calcula 20 000 menos en 2027, además de los 81 000 de 2026.', esperado: dijo(-20000, { ...VENCE, cuando: '2027', cita: '81,000 jobs in 2026 and 20,000 in 2027', otroAno: { valor: -81000, cuando: '2026', ...m } }), ...mas });
  assert.doesNotThrow(con(empleos())); assert.doesNotThrow(con(empleos({}, { dice: 'Además de los 81\u00a0000 de 2026, Uno calcula 20 000 menos.' })));
  const baja = (valor, cita = 'Pesca: -35,7 % en 2026 y 14,9 % en 2027') => empleos({ valor }, { dice: 'En 2026 habría caído 35,7 %, y en 2027 quedaría 26 % por debajo.', esperado: dijo(-26, { ...VENCE, cuando: '2027', cita, otroAno: { valor, cuando: '2026' } }) });
  for (const v of [-35.7, -36]) assert.doesNotThrow(con(baja(v))); noEncadena('la cifra del otro año', baja(-35), baja(-37), baja(-35.6), baja(-36, 'Pesca: 14,9 % en 2027, y en 2026 menos'));
  noEncadena('la cifra del otro año', ...[{ valor: 81000 }, { valor: '-81000' }, { valor: -1000 }, { valor: -810 }, { cuando: '2027' }, { cuando: '2025' }, { cuando: '202' }, { cuando: 'verano de 2026' }].map((m) => empleos(m)), empleos({}, { esperado: dijo(-20000, { ...VENCE, cuando: '2027', cita: '20,000 in 2027', otroAno: { valor: -81000, cuando: '2026' } }) }), empleos({}, { dice: 'Uno calcula 20 000 menos en 2027.' }), empleos({}, { dice: 'Uno calcula 81 000 menos.' }));
  const sinCifra = (mas) => suCaja('salud', mas);
  noEncadena('le quedó algo de 2027', sinCifra({ otrosEsperado: [dijo(1)] }), sinCifra({ vuelve: [{ desde: '2027-07', dice: 'en julio', ...DE_QUIEN }] }), sinCifra({ porDuracion: dura }), sinCifra({ partes: [elAno(2027, 1, { esperado: true })] }));
  noEncadena('quién lo mide', ...[{ valor: null }, { unidad: '' }, { que: '' }, { mes: '2026-12' }, { mes: 'noviembre' }, { quien: undefined }, { url: '' }].map((m) => suCaja('salud', { ultimo: { ...CONTADO, ...m } })));
  assert.doesNotThrow(con(suCaja('salud', { ultimo: { ...CONTADO, vence: '2026-12-21' } }))); // su último día vale
  noEncadena('medido ya venció', suCaja('salud', { ultimo: { ...CONTADO, vence: '2026-12-20' } }), suCaja('salud', { ultimo: { ...CONTADO, vence: undefined } }));
  const crece = (mas, ultimo = {}) => suCaja('pbi', { ultimo: { ...CONTADO, sinElNino: 'El país crece, pero menos: en 2027, 1,5 puntos menos, según Uno.', ...ultimo }, partes: [elAno(1998, 2), elAno(2027, 1.5, { esperado: true })], esperado: dijo(-1.5, VENCE), ...mas });
  assert.doesNotThrow(con(crece({})));
  noEncadena('dice que crece menos', crece({}, { valor: 0 }), crece({}, { valor: -1 }), crece({}, { sinElNino: '' }), crece({}, { sinElNino: null }), crece({ partes: undefined }), crece({ partes: [elAno(1998, 2)] }), crece({ partes: undefined, esperado: undefined }), ...['en 2027, 15 puntos menos, según Uno.', 'en 1998, 2 puntos menos, según Uno.', 'en 2027, 1,5 puntos menos.',
    'en 2027, 1,5 puntos menos, según Uno, y en 1998, 2.', 'menos, según Uno.'].map((sinElNino) => crece({}, { sinElNino })));
  falla('K12', crece({}, { sinElNino: 'Crece, cifra provisional: en 2027, 1,5 puntos menos, según Uno.' }));
  noEncadena('menos de 6 cajas', suCaja('calor', { esperado: undefined }));
});

test('la cadena de El Niño: una flecha dice de dónde sale y no se presenta como lo que no es', () => {
  noEncadena('una caja que no está', suFlecha(0, { a: 'nadie' }), suFlecha(0, { de: 'nadie' }), suFlecha(2, { de: ['lluvia', 'nadie'] }), suFlecha(2, { de: [] }), suFlecha(0, { de: 'calor' }));
  noEncadena('hacia atrás', suFlecha(0, { de: 'pbi' }), suFlecha(2, { de: ['lluvia', 'pbi'] }), suFlecha(5, { a: 'combustible' }));
  noEncadena('no dice de dónde sale', ...[{ texto: '' }, { cita: '' }, { quien: undefined }, { url: 'http://ejemplo.pe' }, { fecha: '' }].map((m) => suFlecha(0, m)));
  assert.doesNotThrow(con(suFlecha(0, { fecha: '2017' }))); // un estudio dice el año
  noEncadena('algo que no es', suFlecha(5, { clase: 'medido', cuando: 'marzo de 2017' }), suFlecha(5, { clase: 'estudio' }), suFlecha(5, { clase: 'cuenta' }), suFlecha(5, { texto: 'Los precios suben' }), suFlecha(4, { cuando: undefined }), suFlecha(0, { cuando: 'marzo de 2017' }), suFlecha(7, { cuando: 'marzo de 2017' }),
    suFlecha(3, { texto: 'El calor baja lo que sale' }), suFlecha(3, { texto: 'Según Uno, salió menos' }), suFlecha(3, { cuando: 'verano' }), suFlecha(0, { clase: 'efecto' }), suFlecha(0, { clase: 'toString' }));
  noEncadena('trae una cifra', suFlecha(0, { texto: 'El mar sube 3 grados' }));
  noEncadena('la misma flecha', suFlecha(2, { de: ['lluvia', 'lluvia'] }), conCadena((x) => { x.flechas.push(tramo('calor', 'salud', 'estudio', 'Con más calor hay más')); }));
  noEncadena('no llega ninguna flecha', conCadena((x) => { x.flechas.splice(0, 1); }));
});

/** Cómo se adaptan, con hechos inventados: uno de cada clase y de cada grupo. */
const unHecho = (id, grupo, mas = {}) => ({ id, grupo, hace: 'empresas', clase: 'lo dice', dice: 'Según Uno, cosecharon antes.', cifras: [], fuentes: [DE_QUIEN], ...(grupo === 'otras-veces' ? { cuando: '1998' } : VENCE), ...mas });
const seAdaptan = () => ({ id: 'nino', firma: 'revisión aparte', hechos: [unHecho('antes', 'haciendo', { caja: 'comida' }),
  unHecho('arroz', 'haciendo', { hace: 'agricultores', clase: 'encuesta', dice: 'En mayo de 2026 pensaban sembrar 21,2 % menos arroz.', cifras: [{ valor: -21.2, unidad: '%' }] }),
  unHecho('cuesta', 'cuesta', { dice: 'Según Uno, cuesta más de 100 000 dólares.', cifras: [{ valor: 100000, unidad: 'dólares', masDe: true }] }),
  unHecho('entonces', 'otras-veces', { clase: 'medido', dice: 'En 1998 salieron 890 mil toneladas; lo usual eran 780 mil.', cifras: [{ valor: 890, unidad: 'mil t' }, { valor: 780, unidad: 'mil t' }] })] });
const conHechos = (cambia = () => {}) => (d) => { const x = seAdaptan(); cambia(x); d.arrastre = [cadena()]; d.adaptacion = [x]; }, suHecho = (i, mas) => conHechos((x) => Object.assign(x.hechos[i], mas));
const noSeAdapta = (palabra, ...malos) => malos.forEach((m) => falla('K27', m, palabra));

test('cómo se adaptan: cada hecho dice quién, de dónde sale y hasta cuándo vale, y solo sus números', () => {
  for (const bien of [conHechos(), (d) => { d.adaptacion = []; }, suHecho(0, { vence: { fecha: '2026-12-21', que: 'hoy' } }), suHecho(0, { vence: { fecha: '2027-04-23', que: 'a los 123 días' } }), suHecho(0, { caja: undefined }), suHecho(1, { dice: 'En mayo de 2026 pensaban sembrar un área 21,2 % menor.' }), conHechos((x) => { x.hechos = x.hechos.slice(0, 1); }), conHechos((x) => { for (let i = 0; i < 4; i += 1) x.hechos.unshift(unHecho(`otro-${i}`, 'haciendo')); })]) assert.doesNotThrow(con(bien));
  noSeAdapta('quién lo revisó', conHechos((x) => { x.firma = null; }));
  noSeAdapta('repite un hecho', conHechos((x) => { x.hechos[1].id = 'antes'; }), conHechos((x) => { x.hechos = []; }), conHechos((x) => { for (let i = 0; i < 5; i += 1) x.hechos.unshift(unHecho(`otro-${i}`, 'haciendo')); }));
  noSeAdapta('quién lo hace', ...[{ hace: 'gobierno' }, { grupo: 'consejos' }, { dice: ' ' }].map((m) => suHecho(0, m)));
  noSeAdapta('de dónde sale', ...[undefined, [], [DE_QUIEN, { ...DE_QUIEN, quien: '' }], [{ ...DE_QUIEN, cita: '' }], [{ ...DE_QUIEN, fecha: 'mayo' }], [{ ...DE_QUIEN, url: 'http://ejemplo.pe' }]].map((fuentes) => suHecho(0, { fuentes })));
  noSeAdapta('las cifras de al lado', suHecho(1, { dice: 'En mayo de 2026 pensaban sembrar 21 % menos arroz.' }), suHecho(1, { dice: 'En mayo de 2026 pensaban sembrar 21,2 % más arroz.' }), suHecho(1, { cifras: [] }), suHecho(0, { cifras: [{ valor: 3, unidad: '%' }] }),
    suHecho(2, { dice: 'Según Uno, cuesta 100 000 dólares.' }), suHecho(1, { cifras: [{ valor: -21.2, unidad: '' }] }), suHecho(1, { cifras: [{ valor: '-21.2', unidad: '%' }] }), suHecho(3, { cifras: [{ valor: 890, unidad: 'mil t' }, { valor: 890, unidad: 'mil t' }] }));
  noSeAdapta('ya venció', suHecho(0, { vence: { fecha: '2026-12-20', que: 'ayer' } }), suHecho(0, { vence: { fecha: '2027-04-24', que: 'a los 124 días' } }), suHecho(0, { vence: undefined }), suHecho(0, { vence: { fecha: '2026-12-31' } }), suHecho(0, { vence: { fecha: 'pronto', que: 'x' } }), suHecho(0, { cuando: '1998' }), suHecho(3, { cuando: undefined }), suHecho(3, VENCE));
  noSeAdapta('una caja de la cadena que no está', suHecho(0, { caja: 'nadie' }), (d) => { d.adaptacion = [seAdaptan()]; });
  noSeAdapta('no empieza por lo que ya hacen', conHechos((x) => { x.hechos = x.hechos.slice(2); }), conHechos((x) => { x.hechos.reverse(); }), conHechos((x) => { x.hechos.push(unHecho('tarde', 'haciendo')); }));
});

test('cómo se adaptan: son hechos y no consejos, y lo que pensaban sembrar no es lo sembrado', () => {
  for (const consejo of ['conviene esperar', 'convendría esperar', 'deben esperar', 'debería esperar', 'debemos esperar', 'hay que esperar', 'habría que esperar', 'tienen que esperar', 'recomiendan esperar', 'recomendaron esperar', 'aconsejan esperar', 'lo mejor es esperar', 'es mejor esperar']) noSeAdapta('da un consejo', suHecho(0, { dice: `Según Uno, ${consejo}.` }));
  for (const hecho of ['lo debido ya se pagó', 'salió mejor', 'eran deberes', 'su gremio mantiene que es poco']) assert.doesNotThrow(con(suHecho(0, { dice: `Según Uno, ${hecho}.` })));
  noSeAdapta('algo que no es', suHecho(0, { dice: 'Cosecharon antes.' }), suHecho(0, { dice: 'Fue poco, Según Uno.' }), suHecho(0, { clase: 'medido' }), suHecho(0, { clase: 'toString' }), suHecho(1, { clase: 'medido' }), suHecho(0, { clase: 'encuesta' }), suHecho(0, { dice: 'Según Uno, sembraron antes.' }), suHecho(0, { dice: 'Según Uno, se sembró antes.' }), suHecho(0, { dice: 'Según Uno, hay más hectáreas sembradas.' }), suHecho(0, { dice: 'Según Uno, fueron sembrados antes.' }));
  falla('K12', suHecho(0, { dice: 'Según Uno, falta aprobarlo.' }), 'habla del trabajo');
  falla('K12', suHecho(1, { cifras: [{ valor: -21.2, unidad: '%, provisional' }] }), 'habla del trabajo');
});

/** Cuánto tardó en volver cada cosa, con renglones inventados: uno de cada estado. */
const unRenglon = (id, estado, meses, mas = {}) => ({ id, que: 'La cosecha', dice: 'Bajó de 1200 a 300 toneladas en 2017, y en 2018 fueron 1250.', cifras: [1200, 300, 1250].map((valor) => ({ valor, unidad: 'toneladas' })), estado, ...(meses ? { meses, desde: 'golpe' } : {}), evento: '2017', lugar: 'Perú', clase: 'medido', fuentes: [DE_QUIEN], ...mas });
const seDemora = () => ({ id: 'otros', firma: 'revisión aparte', vence: { ...VENCE.vence }, renglones: [unRenglon('pronto', 'volvio', 12), unRenglon('tarde', 'volvio', 24, { dice: 'Bajó de 1200 a 300 toneladas en 2017, y en 2019 fueron 1250.' }),
  unRenglon('precios', 'sigue', 18, { clase: 'estudio', dice: 'Según Uno, siguen 4 % más altos.', cifras: [{ valor: 4, unidad: '%' }], desde: 'empieza' }), unRenglon('barro', 'no-vuelve', null, { dice: 'El barro le quitó la mitad.', cifras: [] })] });
const conVuelta = (cambia = () => {}) => (d) => { const x = seDemora(); cambia(x); d.vuelta = [x]; }, suRenglon = (i, mas) => conVuelta((x) => Object.assign(x.renglones[i], mas));
const noVuelve = (palabra, ...malos) => malos.forEach((m) => falla('K28', m, palabra));

test('cuánto tarda en volver: firmado, sin vencer, y cada renglón dice qué es, en qué El Niño, de dónde sale y sus números', () => {
  for (const bien of [conVuelta(), (d) => { d.vuelta = []; }, conVuelta((x) => { x.vence.fecha = '2026-12-21'; }), conVuelta((x) => { x.vence.fecha = '2027-04-23'; }), conVuelta((x) => { x.renglones = x.renglones.slice(3); }), conVuelta((x) => { for (let i = 0; i < 4; i += 1) x.renglones.unshift(unRenglon(`otro-${i}`, 'volvio', 1)); }), suRenglon(3, { meses: undefined }), suRenglon(2, { meses: 120 })]) assert.doesNotThrow(con(bien));
  noVuelve('quién lo revisó', conVuelta((x) => { x.firma = ''; }), (d) => { d.vuelta = [seDemora(), { ...seDemora(), id: 'dos' }]; });
  noVuelve('ya venció', conVuelta((x) => { x.vence.fecha = '2026-12-20'; }), conVuelta((x) => { x.vence.fecha = '2027-04-24'; }), conVuelta((x) => { x.vence = undefined; }), conVuelta((x) => { x.vence.que = ''; }), conVuelta((x) => { x.vence.fecha = 'pronto'; }), conVuelta((x) => { x.vence.fecha = '2027-02-31'; }));
  noVuelve('repite un renglón', conVuelta((x) => { x.renglones[1].id = 'pronto'; }), conVuelta((x) => { x.renglones = []; }), conVuelta((x) => { for (let i = 0; i < 5; i += 1) x.renglones.unshift(unRenglon(`otro-${i}`, 'volvio', 1)); }));
  noVuelve('no dice qué es', ...['que', 'dice', 'evento', 'lugar'].map((c) => suRenglon(0, { [c]: ' ' })));
  noVuelve('de dónde sale', ...[undefined, [], [DE_QUIEN, { ...DE_QUIEN, quien: '' }], [{ ...DE_QUIEN, cita: '' }], [{ ...DE_QUIEN, fecha: 'mayo' }], [{ ...DE_QUIEN, url: 'http://ejemplo.pe' }]].map((fuentes) => suRenglon(0, { fuentes })));
  noVuelve('las cifras de al lado', suRenglon(0, { cifras: [] }), suRenglon(3, { cifras: [{ valor: 50, unidad: '%' }] }), suRenglon(2, { cifras: [{ valor: 4, unidad: '' }] }), suRenglon(2, { cifras: [{ valor: '4', unidad: '%' }] }), suRenglon(2, { dice: 'Según Uno, siguen 5 % más altos.' }));
});

test('cuánto tarda en volver: los años de la vara son los que van en su frase, desde que empezó el último El Niño que nombra', () => {
  const de = (meses, evento, dice, mas = {}) => conVuelta((x) => { x.renglones = [unRenglon('uno', 'sigue', meses, { evento, dice, cifras: [], ...mas })]; });
  for (const bien of [de(24, '2017', 'Seguía igual en 2019.'), de(13, '2017', 'Seguía igual en 2019.'), de(48, '2014 a 2017', 'Bajó en 2015 y 2016, y en 2018 volvió.'), de(12, '1998 y 2023', 'Bajó en 1998, y en 1999 volvió. Bajó en 2023, y en 2024 volvió.'), de(12, '2023-2024', 'La campaña de 2023-2024 fue mala.'), de(36, 'Uno fuerte, de 1994 a 2019', 'Siguen altos.', { desde: 'empieza' })]) assert.doesNotThrow(con(bien));
  noVuelve('no son los años', de(36, '2017', 'Seguía igual en 2019.'), de(12, '2017', 'Seguía igual en 2019.'), de(25, '2017', 'Seguía igual en 2019.'), de(12, '2014 a 2017', 'En 2018 volvió.'), de(12, '2017', 'Volvió.'));
});

test('cuánto tarda en volver: lo que ya pasó, de lo que volvió primero a lo que no vuelve, y sin fecha para lo que viene', () => {
  noVuelve('algo que no es', suRenglon(0, { clase: 'estudio' }), suRenglon(2, { clase: 'medido' }), suRenglon(2, { dice: 'Siguen 4 % más altos. Según Uno, es mucho.' }), suRenglon(0, { clase: 'lo dice' }), suRenglon(0, { clase: 'toString' }));
  noVuelve('cuántos meses y desde cuándo', ...[{ meses: undefined }, { meses: 0 }, { meses: 121 }, { meses: 12.5 }, { meses: '12' }, { desde: undefined }, { desde: 'hoy' }, { estado: 'vuelve' }].map((m) => suRenglon(0, m)), suRenglon(3, { meses: 12 }), suRenglon(3, { desde: 'golpe' }));
  for (const viene of ['volverá', 'volverán', 'tardaría', 'durará', 'se recuperarían', 'subirá', 'bajarán', 'seguirá', 'sería', 'habrá', 'podría', 'tendrán', 'va a volver', 'van a volver', 'como en 2027']) noVuelve('habla de lo que viene', suRenglon(3, { dice: `El barro ${viene}.` }));
  noVuelve('habla de lo que viene', suRenglon(3, { evento: '2027' }));
  for (const ya of ['bajó en 2026', 'está en la mayoría', 'llegó a seguir', 'de la ganadería']) assert.doesNotThrow(con(suRenglon(3, { dice: `El barro ${ya}.` })));
  noVuelve('no va de lo que vuelve primero', conVuelta((x) => { x.renglones.reverse(); }), suRenglon(0, { meses: 25 }), conVuelta((x) => { x.renglones = [x.renglones[2], x.renglones[0]]; }), conVuelta((x) => { x.renglones = [x.renglones[3], x.renglones[2]]; }));
  falla('K12', suRenglon(3, { dice: 'El barro todavía está.' }), 'habla del trabajo');
  falla('K12', suRenglon(0, { lugar: 'Perú, provisional' }), 'habla del trabajo');
});

/** La aceituna, con cifras inventadas: tres cosechas, y el último invierno tan cálido como el mayor. */
const unaCosecha = (cuando, valor, mar) => ({ cuando, valor, mar });
const delOlivo = () => ({ id: 'invierno', firma: 'revisión aparte', vence: '2026-12-21', fuentes: [DE_QUIEN], casos: [unaCosecha(1984, 49, 3), unaCosecha(1998, 20, 3.5), unaCosecha(2024, 0, 2.5)], ahora: { invierno: 2026, mar: 3.6 },
  frase: 'Al año siguiente de los tres inviernos con el mar más cálido de 1950 a 2025, la cosecha de aceituna del país fue menos de la mitad de lo usual: 1984, 1998 y 2024. El invierno de 2026 fue tan cálido como el mayor de esos.' });
const conOlivo = (cambia = () => {}) => (d) => { const x = delOlivo(); cambia(x); d.aceituna = [x]; }, suCosecha = (i, mas) => conOlivo((x) => Object.assign(x.casos[i], mas));
const sinOlivo = (palabra, ...malos) => malos.forEach((m) => falla('K29', m, palabra));

test('la aceituna después de un invierno cálido: solo lo que pasó, con cada cosecha y cada invierno al lado', () => {
  for (const bien of [conOlivo(), (d) => { d.aceituna = []; }, conOlivo((x) => { x.ahora.mar = 3.4; }), conOlivo((x) => { x.vence = '2027-11-30'; }), conOlivo((x) => { x.casos.push(unaCosecha(2026, 10, 3)); x.frase = x.frase.replace('los tres', 'los cuatro').replace('1998 y 2024', '1998, 2024 y 2026'); })]) assert.doesNotThrow(con(bien));
  sinOlivo('quién lo revisó', conOlivo((x) => { x.firma = null; }), conOlivo((x) => { x.fuentes = undefined; }), conOlivo((x) => { x.fuentes = []; }), conOlivo((x) => { x.fuentes = [DE_QUIEN, { ...DE_QUIEN, quien: '' }]; }), (d) => { d.aceituna = [delOlivo(), { ...delOlivo(), id: 'otra' }]; });
  sinOlivo('ya venció', conOlivo((x) => { x.vence = '2026-12-20'; }), conOlivo((x) => { x.vence = undefined; }), conOlivo((x) => { x.vence = 'zafra'; }));
  sinOlivo('pasó de la mitad', ...[{ valor: 50 }, { valor: null }, { valor: -1 }, { mar: undefined }, { cuando: '1984' }, { cuando: 1998 }, { cuando: 1999 }].map((m) => suCosecha(0, m)), suCosecha(2, { cuando: 2027 }), conOlivo((x) => { x.casos.pop(); }), conOlivo((x) => { x.casos = undefined; }));
  sinOlivo('no iguala al mayor', ...[{ invierno: 2026, mar: 3.3 }, { invierno: 2026, mar: 3.7 }, { invierno: 2026 }, { invierno: 2027, mar: 3.5 }, { invierno: '2026', mar: 3.5 }, undefined].map((ahora) => conOlivo((x) => { x.ahora = ahora; })),
    conOlivo((x) => { x.casos.push(unaCosecha(2026, 10, 3)); x.ahora.invierno = 2025; })); // la cosecha de 2026 sale del invierno de 2025, que ya no es de los de antes
  sinOlivo('no cuenta los casos', suCosecha(0, { cuando: 1983 }), conOlivo((x) => { x.ahora.invierno = 2025; }), conOlivo((x) => { x.frase += ' En 2027 será igual.'; }), conOlivo((x) => { x.frase = undefined; }), conOlivo((x) => { x.casos.push(unaCosecha(2026, 10, 3)); }));
});

test('cuando llega menos: las dos frases, de otras verduras, y una cifra que a la cuarta semana ya no se nota', async () => {
  const firmado = JSON.parse(await readFile(new URL('../../enso/data/cadenas/partes/menos-llega.json', import.meta.url), 'utf8')).menosLlega;
  // El caso escrito a mano es del 21 de diciembre de 2026: lo firmado se hizo después, y para pasar lleva otra fecha.
  const suya = { hecha: '2026-12-21' }, caso = (x) => (d) => { d.menosLlega = { ...structuredClone(firmado), ...suya, ...x }; }, rechaza = (palabra, ...malos) => malos.forEach((x) => falla('K18', caso(x), palabra));
  assert.doesNotThrow(con(caso({})));
  assert.doesNotThrow(con((d) => { delete d.menosLlega; }));
  rechaza('solo va junto', { evidencia: 'efecto' }, { firma: '' }, { fuente: undefined }, { fuente: { institucion: 'MIDAGRI' } }, { fuente: { url: 'https://ejemplo.pe' } });
  rechaza('vuelve a contar', { hecha: firmado.hecha }, { hecha: '2025-11-15', hasta: '2025-11-02' }, { desde: '2025-12-29' }, { hasta: '2026-12-22' }, { desde: undefined });
  assert.doesNotThrow(con(caso({ hecha: '2025-11-16', hasta: '2025-11-02' }))); // 400 días justos
  const frase = (a, b) => ({ frase: firmado.frase.replace(a, b) });
  rechaza('una sola de sus dos frases', { vuelve: undefined }, { vuelve: {} }, { frase: undefined }, frase('suele estar', 'está'), frase('el precio', 'el precio de la papa'), frase('suele estar 3 % o más por encima', 'suele estar 3 % o más por encima por eso'), { vuelve: { frase: 'Después el precio baja solo.' } });
  rechaza('no son los medidos', frase('3 %', '4 %'), frase('3 %', '0 %'), frase('10 %', '12 %'), frase('otras 25', 'otras 18'), frase('otras 25', '25'), { menos: 20 }, { verduras: 18 }, { sube: { valor: 4.6, rango: [2.9, 6] } }, { sube: { valor: 7, rango: [3.2, 6] } }, { sube: undefined }, frase('.', ', en 9 de 10 casos.'));
  const [a, b, c, d4] = firmado.semanas, queda = (valor, ...rango) => ({ semanas: [a, b, c, { valor, rango }] });
  rechaza('todavía se nota', { semanas: undefined }, { semanas: [a, b, d4] }, { semanas: [a, b, { valor: 1.1 }, d4] }, queda(0.1, 0.05, 0.6), queda(0.1, -0.5, 1.6), { semanas: [{ valor: 3.2, rango: [-0.1, 4.2] }, b, c, d4] }, { semanas: [{ valor: 5, rango: [2.3, 4.2] }, b, c, d4] });
  falla('K12', caso({ vuelve: { frase: 'Cifra provisional: a las cuatro semanas ya no se nota.' } }), 'habla del trabajo');
});

test('un precio al doble desde hace un mes: lo que pasó otras veces, con los que tardan en crecer al lado, y nunca del limón', async () => {
  const { frases, todas, lentas, conNino } = JSON.parse(await readFile(new URL('../../enso/data/cadenas/temporadas-caras.json', import.meta.url), 'utf8'));
  // El precio de las cuatro últimas semanas va en 3 y lo usual en 1. El caso es del 21 de diciembre de 2026.
  const semanas = (v) => ['2026-11-29', '2026-12-06', '2026-12-13', '2026-12-20'].map((f, i) => [f, v[i]]), sale = (x = {}) => ({ id: 'papa', nodo: 'precio', evidencia: 'cuenta', firma: 'otro programa', fuentes: [{ institucion: 'MIDAGRI', url: 'https://ejemplo.pe' }],
    desde: '2026-12-07', seisMeses: '2027-06-07', hasta: '2026-12-20', todas, lentas, conNino, frases, ...x });
  const pon = (x, serie = [3, 3, 3, 3], usuales = [1, 1, 1, 1]) => (d) => { Object.assign(d.nodos[4], { serie: semanas(serie), usuales: semanas(usuales), sueltos: undefined }); d.caras = [sale(x)]; };
  const noPasa = (palabra, ...malos) => malos.forEach((x) => falla('K21', pon(x), palabra)), dice = (cual, a, b) => ({ frases: { ...frases, [cual]: frases[cual].replace(a, b) } });
  const sinLasLentas = { lentas: null, frases: { ...frases, lentas: null } };
  for (const bien of [{}, { id: 'cebolla' }, { id: 'zanahoria', ...sinLasLentas }, { hasta: '2026-12-13' }]) assert.doesNotThrow(con(pon(bien)));
  falla('K21', (d) => { pon({})(d); d.caras.push(sale()); }, 'dos veces');
  noPasa('es una cuenta', { evidencia: 'efecto' }, { firma: '' }, { fuentes: [] }, { fuentes: [{ institucion: 'MIDAGRI' }] }, { id: 'limon', ...sinLasLentas });
  noPasa('sus seis meses', { desde: '2026-12-08', seisMeses: '2027-06-08' }, { hasta: '2026-12-19' }, { hasta: '2026-12-27' }, { desde: '2026-11-02', seisMeses: '2027-05-03', hasta: '2026-11-29' }, { seisMeses: '2027-06-14' }, { seisMeses: undefined }, { desde: '2026-06-15', seisMeses: '2026-12-14' });
  assert.doesNotThrow(con(pon({ desde: '2026-06-22', seisMeses: '2026-12-21' }))); // el último día de sus seis meses todavía vale
  for (const [serie, usuales] of [[[3, 3, 3, 3], [3, 3, 3, 3]], [[3, 3, 3, 3], [null, null, null, null]], [[9, 1, 1, 1], [3.1, 3, 3, 3]]]) falla('K21', pon({}, serie, usuales), 'sobre lo usual');
  assert.doesNotThrow(con(pon({}, [null, 3, 3, 3], [2, 2, 2, null])));
  falla('K21', (d) => { pon({ nodo: 'abasto' })(d); d.nodos[3].serie = semanas([3, 3, 3, 3]); d.nodos[3].usuales = semanas([1, 1, 1, 1]); }, 'sobre lo usual'); // toneladas, no un precio
  noPasa('le falta una frase', { frases: undefined }, { frases: { ...frases, todas: '' } }, { frases: { ...frases, ultimas: undefined } }, { frases: { ...frases, nino: undefined } }, dice('nino', 'había', 'habrá'), dice('todas', 'una verdura', 'la papa'), dice('ultimas', 'costaban más', 'subieron'), dice('todas', 'la mitad ya costaba', 'la mitad ya costará'), dice('lentas', 'la mitad costaba', 'la mitad va a costar'), dice('lentas', 'costaban', 'volverán a costar'));
  noPasa('no son los de la cuenta', dice('nino', '23', '24'), dice('nino', '11', '12'), { conNino: undefined }, { conNino: { casos: 23, usualOMenos: 12 } }, dice('todas', '50', '40'), dice('todas', '7 seguían', '5 seguían'), dice('todas', 'la mitad', 'la mayoría'), { todas: { ...todas, usualOMenos: 24 } }, { todas: undefined }, dice('lentas', '13', '14'), dice('lentas', '1,5', '1,3'), { lentas: undefined }, sinLasLentas, { id: 'tomate', ...sinLasLentas }, { id: 'zanahoria' }, { id: 'zanahoria', lentas: null }, { id: 'zanahoria', ...sinLasLentas, lentas });
  falla('K12', pon(dice('ultimas', 'Las dos', 'Dato provisional: las dos')), 'habla del trabajo');
});

test('el calendario del año: tres caminos con el que se espera primero, y nada que se lea como más de lo que es', async () => {
  // En setiembre llegan 8 de cada 100 kg, 4 de esa siembra: no pueden pasar más de 50 de cada cien. Lo de enero ya se decidió.
  const da = (pasa, menos, mas) => ({ pasa, menos, mas }), fuente = { institucion: 'SENAMHI', url: 'https://ejemplo.pe' }, doce = (v) => Array(12).fill(v);
  const ya = (x) => ({ siembra: '2026-08', riesgo: ['2026-09', '2026-10'], cosecha: '2027-01', decidida: true, parte: 2, mes: 8, siempre: 0, da: [da(20, -10, -30), da(20, -10, -30), da(20, -10, -30)], ...x });
  const abril = (x) => ({ siembra: '2027-04', riesgo: ['2027-05', '2027-06'], cosecha: '2027-09', decidida: false, parte: 4, mes: 8, siempre: 1, da: [da(6, -1, -2), da(31, -5, -17), da(41, -5, -18)], ...x });
  const marzo = { ...abril(), siembra: '2027-03', riesgo: ['2027-04', '2027-05'], cosecha: '2027-08', da: [null, null, null] };
  const lugares = [{ lugar: '1502', nombre: 'Barranca', manda: 30, pasa: ['1983', 'largo'] }, { lugar: '0401', nombre: 'Arequipa', manda: 10, pasa: [] }];
  const lima = (x) => ({ lima: { meses: ['2027-09'], da: [null, [2, 7], [2, 8]], tope: { da: [2, 13], frase: 'Si se repitiera, que ningún pronóstico da: de 2 a 13 de cada 100 kg de papa.' }, ...x } });
  const entonces = (...anos) => ({ entonces: { fuente, anos: anos.map(([ano, ...pct]) => ({ ano, pct, ha: null })) } }), conHa = (ha) => ({ entonces: { fuente, anos: [{ ano: '1983', pct: [-23], ha }] } }), lluvia = (x) => ({ lluvia: { fuente, mm: 28, caminos: [doce(0), doce(100), doce(100)], usual: doce(5), ...x } });
  const FIRMADOS = [[[1, 1998]], [[1, 1983]], [[1, 1983], [9, 2015]]], tabla = JSON.parse(await readFile(new URL('../../enso/data/cadenas/partes/duracion.json', import.meta.url))).duracion.map((x) => ({ ...x, fecha: '2026-12-15', vence: '2027-01-19', comunicado: { ...x.comunicado, fecha: '2026-12-15' } }));
  const bueno = (x) => ({ alimento: 'papa', regla: 'papa-noche', riesgo: 'noches de más de 15 °C', de: 'siembra', evidencia: 'cuenta', firma: 'otro programa', fuente, estimada: fuente, hasta: '2026-12-20', ano: 2027, caminos: ['1998', '1983', 'largo'], anos: FIRMADOS,
    piso: 'Hasta marzo, el mar estaría más caliente que en 1983 y en 1998.', sobre: [doce(1), doce(-2), doce(3)], lugares, otros: 60, siembras: [ya(), marzo, abril()], ...entonces(['1998', 1, 8], ['1983', -23]), ...lima(), ...x });
  const pon = (...l) => (d) => { d.duracion = tabla; d.calendario = l; }, sinPerdida = (s) => ({ ...s, da: s.da.map((d) => d && { pasa: d.pasa }) }), solo = (s, x) => ({ siembras: [s], ...x });
  const noPasa = (palabra, ...malos) => malos.forEach((x) => falla('K24', pon(bueno(x)), palabra));
  for (const bien of [{}, lluvia(), { lima: undefined }, lima({ tope: undefined }), { lima: undefined, siembras: [ya(), marzo, abril()].map(sinPerdida) }, solo(abril({ da: [{ pasa: 0 }, da(31, -5, -17), da(41, -5, -18)] })), conHa(-22), { sobre: [0, 1, 2].map((v) => [null, null, null, ...doce(v).slice(3)]) }]) assert.doesNotThrow(con(pon(bueno(bien))), JSON.stringify(bien));
  falla('K24', pon(bueno(), bueno()), 'dos veces');
  assert.doesNotThrow(con(pon(bueno(), bueno({ alimento: 'olluco', regla: 'olluco-noche' }))));
  noPasa('es una cuenta', { evidencia: 'efecto' }, { firma: ' ' }, { fuente: { institucion: 'SENAMHI' } }, { estimada: undefined }, { riesgo: '' }, { de: 'cosecha' });
  noPasa('no es de este año', { hasta: '2026-12-05' }, { hasta: '2026-12-22' }, { ano: 2025 }, { ano: 2028 });
  falla('K24', (d) => { d.calendario = [bueno()]; }, 'sin una tabla del ENFEN');
  noPasa('los caminos', { anos: undefined }, { anos: FIRMADOS.with(2, [[1, 1983], [7, 2026]]) }, { anos: FIRMADOS.with(2, [[1, 2026]]) }, { anos: [FIRMADOS[1], FIRMADOS[0], FIRMADOS[2]] }, { caminos: ['1983', '1998', 'largo'] }, { caminos: ['1998', '1983', 'tope'] }, { caminos: ['1998', '1983', 'largo', 'tope'] }, { caminos: undefined });
  noPasa('le falta su calor', { sobre: [doce(1), doce(1)] }, { sobre: [doce(1), doce(1), [null, ...doce(1).slice(1)]] }, { sobre: [doce(1), doce(1), doce(1).slice(1)] }, { sobre: [doce(1), doce(1), doce('1')] });
  noPasa('no suma 100', { otros: 61 }, { otros: -10, lugares: [{ ...lugares[0], manda: 100 }, lugares[1]] }, { lugares: [lugares[0], { ...lugares[1], lugar: '1502' }] }, { lugares: [{ ...lugares[0], pasa: ['tope'] }, lugares[1]] }, { lugares: [{ ...lugares[0], nombre: '' }, lugares[1]] });
  noPasa('repetida', { siembras: [] }, ...[{ riesgo: ['2027-06', '2027-05'] }, { riesgo: ['2027-03', '2027-05'] }, { riesgo: ['2027-05', '2027-10'] }, { cosecha: '2027-13' }, { parte: 9 }, { parte: 0 }, { siempre: 52 }, { decidida: undefined }, { decidida: true }, { decidida: true, da: [da(6, -1, -2), da(6, -1, -2), da(6, -1, -2)] }].map((x) => solo(abril(x))),
    solo(ya({ da: [da(20, -10, -30), da(20, -10, -30), da(21, -10, -30)] })), solo(ya({ da: [null, null, null] })), solo(ya({ decidida: false })), { siembras: [abril(), abril()] }, { siembras: [ya({ cosecha: '2026-12' }), abril()] });
  noPasa('pasa más de lo que manda', ...[[da(52, -1, -2), da(31, -5, -17), da(41, -5, -18)], [da(6, -2, -1), da(31, -5, -17), da(41, -5, -18)], [da(6, 1, -2), da(31, -5, -17), da(41, -5, -18)], [null, da(31, -5, -17), da(41, -5, -18)], [da(6), da(31, -5, -17), da(41, -5, -18)], [da(0, -1, -2), da(31, -5, -17), da(41, -5, -18)], [da(6, -1, -101), da(31, -5, -17), da(41, -5, -18)], [da(6, -1, -2), da(31, -5, -17)]].map((x) => ({ siembras: [abril({ da: x })] })));
  noPasa('pasa más de lo que manda', { lima: undefined, siembras: [abril({ da: [6, 31, 41].map((v) => da(v, -1)) })] });
  const cero = { siembras: [abril({ da: Array(3).fill({ pasa: 3 }) })], lima: undefined }; // en un año usual ya pasa 1: dos más es redondeo
  noPasa('de donde no se mira', cero);
  assert.doesNotThrow(con(pon(bueno({ ...cero, siembras: [abril({ da: Array(3).fill({ pasa: 4 }) })] }))));
  assert.doesNotThrow(con(pon(bueno({ ...cero, otros: 40, lugares: [{ ...lugares[0], manda: 50 }, lugares[1]] }))));
  noPasa('se quedan cortos', { piso: undefined }, { piso: 'Hasta marzo, el mar estaría más caliente que en 1983.' });
  noPasa('no va de menos a más', ...[{ da: [null, [7, 2], [2, 8]] }, { da: [null, [2, 7]] }, { da: [null, [2, 7], [2, 14]] }, { meses: ['2028-01'] }, { tope: { da: [2, 13], frase: 'Si se repitiera el calor de 2026: de 2 a 13 de cada 100 kg de papa.' } }, { tope: { da: [2, 13], frase: 'Ningún pronóstico da: ningún pronóstico, de 2 a 12 de cada 100 kg.' } }].map(lima));
  noPasa('aquellos años', { entonces: undefined }, entonces(), entonces(['2015', -3]), entonces(['1998', 8, 1]), entonces(['1998', -1], ['1998', -2]), entonces(['1998', -101]), conHa(undefined), conHa(-101), conHa('22'), { entonces: { anos: [{ ano: '1998', pct: [1] }] } });
  noPasa('a la lluvia', lluvia({ usual: doce(5).slice(1) }), lluvia({ caminos: [doce(0), doce(100)] }), lluvia({ caminos: [doce(0), doce(0), doce(101)] }), lluvia({ caminos: [doce(0), doce(0), doce(null)] }), lluvia({ mm: undefined }), lluvia({ fuente: undefined }));
  falla('K12', pon(bueno({ riesgo: 'noches sin validar' })), 'habla del trabajo');
  falla('K12', pon(bueno({ piso: 'Hasta marzo, más que en 1983 y en 1998, sin validar.' })), 'habla del trabajo');
  // «De dónde llega»: en setiembre, de 200 kg, Barranca 90: 45 de cada 100. Esas siembras mandan 4 de 8: 50. Contra 43, son más de 6 de más. De menos, hasta la mitad.
  const semanas = ['2026-08-24', '2026-08-31', '2026-09-07', '2026-09-14', '2026-09-21', '2026-09-28'], HOY = { generado: '2026-12-21T10:00:00Z', datosHasta: '2026-12-20', duracion: tabla, origenes: [] }, solo24 = (x, doc) => calendario(bueno(x), { ...HOY, ...doc });
  const deSetiembre = (kg, l = semanas, todo = 200) => ({ ...HOY, origenes: [{ nodo: 'abasto-papa', semanas: l, departamentos: [{ usual: l.map((_, i) => (i ? todo : 9000)) }], provincias: [{ lugar: '1502', usual: l.map(() => kg) }, { lugar: '1101', usual: l.map(() => 200 - kg) }] }] }), cuadra = (...x) => calendario(bueno(), deSetiembre(...x));
  for (const kg of [90, 89, 199]) assert.doesNotThrow(() => cuadra(kg), `${kg}`);
  assert.throws(() => calendario(bueno({ siembras: [abril({ parte: 2, da: [da(6, -1, -2), da(21, -5, -17), da(21, -5, -18)] })] }), deSetiembre(102)), /K24: .*De dónde llega/u, '25 de cada 100 es menos de la mitad de 51');
  assert.doesNotThrow(() => calendario(bueno({ siembras: [abril({ parte: 2, da: [da(6, -1, -2), da(21, -5, -17), da(21, -5, -18)] })] }), deSetiembre(100)));
  for (const kg of [87]) assert.throws(() => cuadra(kg), /K24: .*De dónde llega/u, `${kg}`);
  assert.throws(() => cuadra(10), /K24/u);
  assert.doesNotThrow(() => cuadra(10, semanas.slice(0, 5)), 'con tres semanas de ese mes no alcanza para comparar');
  assert.doesNotThrow(() => cuadra(0, semanas, 0), 'si en ese mes no llegaba nada, no hay con qué comparar');
  const conTabla = (x) => () => solo24({}, { duracion: [{ ...tabla[0], ...x }] }), desdeOctubre = tabla[0].caminos.map((c) => (c.anos ? { ...c, anos: [c.anos[0], { ...c.anos[1], desde: '2027-10' }] } : c));
  for (const malo of [{ meses: [{ ...tabla[0].meses[0], mes: '2028-01' }] }, { caminos: desdeOctubre }, { caminos: [] }]) assert.throws(conTabla(malo), /K24: .*de su año y de los mismos caminos/u);
  // En julio de 2027: lo que ya pasó es igual en los tres, lo de la lluvia va en blanco, y lo de marzo ya no se dice.
  const julio = { generado: '2027-07-06T10:00:00Z', datosHasta: '2027-07-04' }, desde = (m, v) => [...doce(0.5).slice(0, m), ...doce(v).slice(m)], enBlanco = (m) => doce(0).map((v, i) => (i < m ? null : v));
  const pasado = (x) => ({ hasta: '2027-07-04', piso: undefined, sobre: [1, -2, 3].map((v) => desde(6, v)), siembras: [abril({ decidida: true, da: Array(3).fill(da(31, -5, -17)) }), abril({ siembra: '2027-06', riesgo: ['2027-07', '2027-08'], cosecha: '2027-11' })], ...lluvia({ caminos: [6, 6, 6].map(enBlanco) }), ...x });
  assert.doesNotThrow(() => solo24(pasado(), julio));
  for (const [malo, palabra] of [[{ sobre: [1, -2, 3].map((v) => desde(5, v)) }, 'uno que ya pasó'], [lluvia({ caminos: [6, 6, 5].map(enBlanco) }), 'uno que ya pasó'], [lluvia({ caminos: [6, 6, 7].map(enBlanco) }), 'le falta un mes'],
    [{ siembras: [abril()] }, 'da por pasado lo que falta'], [{ piso: bueno().piso }, 'se sigue diciendo después'], [{ hasta: '2027-06-19' }, 'dos semanas']]) assert.throws(() => solo24(pasado(malo), julio), new RegExp(`K24: .*${palabra}`, 'u'), palabra);
  // El de 2027 se ve desde diciembre de 2026 hasta el 31 de diciembre de 2027 de Lima.
  const fin = (generado, x) => () => solo24({ hasta: generado.slice(0, 10), piso: undefined, sobre: Array(3).fill(doce(1)), lima: undefined, siembras: [abril({ decidida: true, da: Array(3).fill(da(31, -5, -17)) })], ...x }, { generado, datosHasta: generado.slice(0, 10) });
  assert.doesNotThrow(fin('2028-01-01T04:00:00Z', { hasta: '2027-12-31' }));
  for (const malo of [fin('2028-01-01T06:00:00Z'), fin('2026-11-30T10:00:00Z', { piso: bueno().piso })]) assert.throws(malo, /K24: .*no es de este año/u);
  // La misma suma en las dos pantallas, y la pérdida solo si su límite la trae.
  const abasto = { temporadas: [['2025-09'], ['2026-09']], pct: [20, 15.2], lugares: [{ lugar: '1502', nombre: 'Barranca', pct: [20, 15.2] }], sinPerder: [], sinNombrar: [] };
  const junto = (suyo, x) => con((d) => { d.duracion = tabla; d.limites = [papa(suyo)]; d.calendario = [bueno(x)]; }), enCasos = (da98, da83) => ({ casos: tres({ abasto, lima: { meses: ['2027-09'], da: [null, da98, da83] } }) });
  assert.doesNotThrow(junto(enCasos([0, 1], [2, 7]), lima({ da: [[0, 1], [2, 7], [2, 8]] })));
  assert.throws(junto(enCasos([0, 1], [2, 8]), lima({ da: [[0, 1], [2, 7], [2, 8]] })), /K24: .*otra cosa que los tres casos/u);
  assert.throws(junto({ pierde: null, cosechas: [] }), /K24: .*sin una pérdida probada/u);
});

const PIURA = { departamento: '20', nombre: 'Piura', modelo: 'arboles+propio', clase: 'modelo', desde: '2026-12-21', hasta: '2027-01-17', vale: '2026-12-29', cambio: { p05: -3, p10: -2.1, p25: 0, p50: 2, p75: 5, p90: 8.9, p95: 11 },
  acierto: { origenes: 150, cobertura80: 79.5, anchoMayor: 40, mejora: 9.9, li95: 5.8, contra: 'ultimo+propio' }, publicable: true, firma: 'otro programa' };
test('lo básico de un departamento: cuatro semanas desde un lunes, con su examen, y nunca una probabilidad de pasar un corte', () => {
  const pon = (...l) => (d) => { d.basicos = l.map((x) => ({ ...PIURA, ...x })); }, examen = (x) => ({ acierto: { ...PIURA.acierto, ...x } });
  const simple = { clase: 'simple', acierto: { origenes: 150, cobertura80: 72, anchoMayor: 40 } }, mudo = { departamento: '10', cambio: null, publicable: false, firma: undefined, motivo: 'su último precio es del 18' };
  assert.doesNotThrow(con(pon({}, mudo, { ...simple, departamento: '04' })));
  falla('K17', pon({}, {}), 'dos veces');
  for (const x of [{ pasa: { 10: 0.2 } }, { frase: 'Subirá' }]) falla('K17', pon(x), 'solo va el rango');
  for (const x of [{ departamento: 'Piura' }, { nombre: '' }, { desde: '2026-12-15', hasta: '2027-01-11', vale: '2026-12-23' }, { hasta: '2027-01-10' }, { vale: '2027-01-17' }]) falla('K17', pon(x), 'cuatro semanas enteras');
  falla('K17', pon({ desde: '2026-12-14', hasta: '2027-01-10', vale: '2026-12-22' }, { departamento: '04', desde: '2026-12-07', hasta: '2027-01-03', vale: '2026-12-15' }), 'hoy es 2026-12-21');
  falla('K17', pon({ desde: '2026-12-28', hasta: '2027-01-24', vale: '2027-01-05' }), 'hoy es'); // una que no ha empezado
  const pasada = { desde: '2026-12-14', hasta: '2027-01-10', vale: '2026-12-22' };
  assert.doesNotThrow(con(pon(pasada, { ...pasada, departamento: '04' }))); // la de la semana pasada aguanta hasta el martes, si son todas
  falla('K17', pon({}, { ...pasada, departamento: '04' }), 'las mismas semanas');
  for (const x of [{ publicable: undefined }, { ...mudo, motivo: '' }]) falla('K17', pon(x), 'por qué no');
  for (const cambio of [null, { ...PIURA.cambio, p50: 6 }, { p10: 1, p90: 2 }, { ...PIURA.cambio, pasa10: 0.2 }]) falla('K17', pon({ cambio }), 'desorden');
  for (const x of [{ firma: '' }, { clase: 'otra' }, { ...simple, clase: 'modelo' }, examen({ mejora: 4.9 }), examen({ li95: 0 }), examen({ cobertura80: 69.9 }), examen({ cobertura80: 90.1 }), examen({ cobertura80: null }), examen({ origenes: 103 }), { acierto: undefined }]) falla('K17', pon(x), 'sin haber ganado');
  const cifras = (p05, p10, p90, p95) => ({ cambio: { ...PIURA.cambio, p05, p10, p25: p10, p50: p10, p75: p90, p90, p95 } });
  for (const x of [cifras(-25, -20, 20.1, 30), cifras(-9, -8, -2, 0.4), examen({ anchoMayor: 10 }), examen({ anchoMayor: undefined })]) falla('K17', pon(x), 'más ancho');
  for (const x of [cifras(-25, -20, 20, 30), cifras(-9, -8, -2, 0.5), { ...cifras(-50, -40, 40, 50), publicable: false, motivo: 'muy ancho' }]) assert.doesNotThrow(con(pon(x)));
  assert.doesNotThrow(con(pon({ ...examen({ mejora: 0 }), publicable: false, firma: undefined, motivo: 'bajó' }))); // sin publicarse puede no cumplir
});

test('lo que ya cambió lo básico lleva las cuatro semanas que terminan el día antes del pronóstico y entre qué cifras suele andar', () => {
  const ya = { desde: '2026-11-23', hasta: '2026-12-20', pct: 18, usual: [-3.4, 4.5] }, pon = (x, y = {}) => (d) => { d.basicos = [{ ...PIURA, ...y, yaCambio: x }]; };
  const mudo = { publicable: false, firma: undefined, motivo: 'su rango mide 41 puntos' };
  for (const [x, y] of [[ya], [{ ...ya, pct: -2 }], [ya, mudo], [undefined, { ...mudo, cambio: null }]]) assert.doesNotThrow(con(pon(x, y)));
  const malas = [null, 18, { ...ya, desde: '2026-11-16', hasta: '2026-12-13' }, { ...ya, desde: '2026-11-22' }, { ...ya, hasta: undefined }, { ...ya, pct: null }, { ...ya, usual: undefined }, { ...ya, usual: [4.5, -3.4] }, { ...ya, usual: [1] }, { ...ya, suma: 20 }];
  for (const x of malas) falla('K17', pon(x), 'cuánto cambió ya');
  falla('K17', pon(ya, { ...mudo, cambio: null }), 'cuánto cambió ya');
});

test('la frase de lo básico da el rango de 8 de cada 10, y si queda todo de un lado del cero, el de 9', () => {
  const dice = (p10, p90, nombre = 'Piura', p05 = p10 - 2, p95 = p90 + 2) => costaria({ nombre, cambio: { ...PIURA.cambio, p05, p10, p90, p95 } }).match(/^En los mercados (del? .+), lo básico costaría (.+) en las próximas cuatro semanas que en las cuatro que terminaron\.$/).slice(1);
  assert.deepEqual(dice(-2.1, 8.9), ['de Piura', 'de 2 % menos a 9 % más']);
  assert.deepEqual(dice(3.4, 8.6, 'Callao'), ['del Callao', 'de 1 a 11 % más']);
  assert.deepEqual([dice(-0.4, 6)[1], dice(-0.6, 6)[1], dice(-5, 0.3)[1], dice(-5, 0.5)[1]], ['de 2 % menos a 8 % más', 'de 1 % menos a 6 % más', 'de 7 % menos a 2 % más', 'de 5 % menos a 1 % más']);
});

test('un cierre por protesta: los días y las semanas juntos, con todas las ciudades y sin contar solo el peor caso', async () => {
  const ciudades = [['Una', 30], ['Dos', 21], ['Tres', 5], ['Cuatro', -5]].map(([nombre, valor]) => ({ nombre, valor }));
  const DIAS = { frase: 'Con pocos días, no se ve que suba.', evidencia: 'no-se-ve', valor: 0.3, rango: [-0.6, 1.3], episodios: 4, ciudades: 9, desde: '2019-01', hasta: '2025-12' };
  const SEMANAS = { frase: 'Con el sur bloqueado, el precio oficial subió más de 20 % sobre las demás en dos de cinco ciudades: Una y Dos. En Seis ese precio casi no se actualizó, pero lo que pagaron las familias sí subió más que en el norte y el centro. En las otras dos, el precio oficial quedó de −5 a +5 %. Cinco dejó de informar.', evidencia: 'cuenta', bloqueadas: 6, ciudades, precioQuieto: ['Seis'], sinInformar: ['Cinco'], desde: '2022-10', hasta: '2026-12' };
  const cierre = (x = {}) => ({ id: 'protesta', firma: 'otro programa', fuentes: [{ institucion: 'MTC', url: 'https://ejemplo.pe' }], dias: DIAS, semanas: SEMANAS, ...x });
  const pon = (...l) => (d) => { d.bloqueos = l; }, dias = (x) => cierre({ dias: { ...DIAS, ...x } }), semanas = (x) => cierre({ semanas: { ...SEMANAS, ...x } });
  const noPasa = (palabra, ...malos) => malos.forEach((x) => falla('K19', pon(x), palabra));
  for (const bien of [[], [cierre()], [dias({ rango: [0, 1.3] })], [semanas({ frase: SEMANAS.frase.replace(/ En Seis.*?centro\./, '').replace('cinco', 'cuatro'), precioQuieto: [], bloqueadas: 5 })], [semanas({ frase: SEMANAS.frase.replace('En Seis', 'En Seis y Ocho').replace('cinco', 'seis'), precioQuieto: ['Seis', 'Ocho'], bloqueadas: 7 })], [semanas({ frase: SEMANAS.frase.replace('Cinco dejó', 'Cinco y Siete dejaron'), sinInformar: ['Cinco', 'Siete'], bloqueadas: 7 })],
    [semanas({ frase: SEMANAS.frase.replace(/ Cinco.*/, ''), sinInformar: [], bloqueadas: 5 })], [semanas({ frase: SEMANAS.frase.replace('a +5', 'a 0'), ciudades: ciudades.with(2, { nombre: 'Tres', valor: 0 }) })], JSON.parse(await readFile(new URL('../../enso/data/cadenas/partes/bloqueos.json', import.meta.url))).bloqueos]) assert.doesNotThrow(con(pon(...bien)));
  falla('K19', pon(cierre(), cierre()), 'dos veces');
  falla('K19', pon(cierre(), cierre({ id: 'otro' })), 'una sola vez');
  const { precioQuieto: _, ...sinQuietas } = SEMANAS;
  noPasa('van juntos', cierre({ semanas: sinQuietas }), cierre({ dias: undefined }), cierre({ semanas: null }), cierre({ nota: 'ojo' }), dias({ comoMucho: 2 }), semanas({ sinInformar: undefined, callaron: [] }));
  noPasa('de quién son', cierre({ firma: ' ' }), cierre({ fuentes: [] }), cierre({ fuentes: [{ institucion: 'MTC' }] }));
  noPasa('de qué mes', dias({ desde: '2019' }), dias({ hasta: '2018-12' }), semanas({ hasta: '2027-01' }), semanas({ hasta: '2022-13' }));
  noPasa('deja fuera el cero', dias({ evidencia: 'asociacion' }), dias({ rango: [0.1, 1.3] }), dias({ valor: 1.4 }), dias({ episodios: 3 }), dias({ ciudades: null }));
  for (const frase of ['Con pocos días, todo sigue igual.', 'Con pocos días, no se ve, pero sube.', 'No se ve que suba más de 2 %.', 'No se ve: las protestas encarecen.']) falla('K5', pon(dias({ frase })), 'no lo dice así');
  noPasa('todas las ciudades', semanas({ evidencia: 'efecto' }), semanas({ bloqueadas: 5 }), semanas({ bloqueadas: 7 }), semanas({ ciudades: ciudades.toReversed() }), semanas({ sinInformar: ['Una'] }), semanas({ precioQuieto: ['Dos'] }), semanas({ precioQuieto: ['Cinco'] }), semanas({ ciudades: ciudades.with(1, { nombre: 'Dos', valor: 21.4 }) }), semanas({ ciudades: ciudades.with(1, { nombre: '', valor: 21 }) }));
  const mal = (...l) => l.map(([de, a]) => { assert.notEqual(SEMANAS.frase.replace(de, a), SEMANAS.frase); return semanas({ frase: SEMANAS.frase.replace(de, a) }); });
  noPasa('no cuenta cuántas', ...mal(['20 %', '25 %'], ['en dos de cinco ciudades', 'en dos de cada cinco ciudades'], ['dos de cinco', 'tres de cinco'], ['dos de cinco', 'dos de cuatro'], [': Una y Dos', ': Una'], ['otras dos', 'otras tres'], ['de −5', 'de −3'], ['a +5', 'a +8'], [' Cinco dejó de informar.', ''], ['Cinco', 'Tres'], ['En Seis', 'En Tres'], [/ En Seis.*?centro\./, ''], ['pero lo que pagaron las familias sí subió más que en el norte y el centro', 'y quizá subió'], ['sí subió más que', 'sí subió 28 % más que'], ['En las otras dos, el precio oficial', 'En las otras dos, la comida']));
  noPasa('no cuenta cuántas', semanas({ precioQuieto: [], bloqueadas: 5 }), ...mal(['el precio oficial subió', 'la comida subió']));
  noPasa('no cuenta cuántas', semanas({ ciudades: ciudades.with(1, { nombre: 'Dos', valor: 20 }) }), semanas({ frase: 'Con el sur bloqueado, el precio oficial subió en Una 30 % más que en otras. En Tres, casi lo mismo.' }), ...mal(['20 %', '40 %']), semanas({ frase: SEMANAS.frase.replace('dos de cinco ciudades: Una y Dos', 'cuatro de cinco ciudades: Una, Dos, Tres y Cuatro').replace('otras dos, el precio oficial quedó de −5 a +5', 'otras ninguna, el precio oficial quedó de 0 a 0').replace('20', '-9') }));
  falla('K12', pon(semanas({ frase: `Cifra provisional. ${SEMANAS.frase}` })), 'habla del trabajo');
});

test('la cifra oficial de lo sembrado: la lluvia, el calor y el precio juntos, con sus cifras y sin decir que una cosa pasa por otra', async () => {
  const de = (valor, rango, x = {}) => ({ valor, rango, campanas: 20, departamentos: 13, ...x });
  const LLUVIA = { ...de(-4.4, [-7.4, -1.6]), evidencia: 'asociacion', porcentajeDeLluvia: -30, frase: 'Cuando llueve 30 % menos al sembrar, la cifra oficial suele ser 4 % menor (entre 2 y 7 %), en los 13 departamentos donde llueve.' };
  const SECA = { evidencia: 'cuenta', campana: '2018-19', lluviaAntes: 4.9, porcentajeDeLluvia: -42, esperado: -2.3, valor: -7.1, departamentos: 13, frase: 'En 2018-19 llovió casi como siempre antes de sembrar y 42 % menos al sembrar. Con una lluvia así la cifra oficial suele bajar 2 %, y ese año bajó 7 %: la lluvia sola no lo explica.' };
  const CALOR = { evidencia: 'no-se-ve', grados: 0.5, papa: de(-1.4, [-3.7, 1.1]), verduras: de(2.8, [-0.2, 5.8]), frase: 'No se ve que el calor cambie la cifra oficial: con medio grado más, fue de 4 % menor a 1 % mayor en la papa, y de igual a 6 % mayor en cebolla y tomate.' };
  const PRECIO = { ...de(1.7, [-1.3, 4.7]), evidencia: 'no-se-ve', porcentajeDePrecio: 50, frase: 'Cuando valía 50 % más antes de sembrar, la cifra oficial fue casi la misma: entre 1 % menos y 5 % más.' };
  const pieza = (x = {}) => ({ id: 'papa', firma: 'otro programa', fuentes: [{ institucion: 'MIDAGRI', url: 'https://ejemplo.pe' }], titulo: 'Qué se sembró en otros años', campanas: '2000-01 a 2019-20', vence: '2026-12-31', lluvia: LLUVIA, seca: SECA, calor: CALOR, precio: PRECIO, ...x });
  const pon = (...l) => (d) => { d.siembra = l; }, lluvia = (x) => pieza({ lluvia: { ...LLUVIA, ...x } }), seca = (x) => pieza({ seca: { ...SECA, ...x } }), calor = (x) => pieza({ calor: { ...CALOR, ...x } }), precio = (x) => pieza({ precio: { ...PRECIO, ...x } });
  const noPasa = (palabra, ...malos) => malos.forEach((x) => falla('K26', pon(x), palabra)), dice = (x, a, b) => ({ frase: x.frase.replace(a, b) });
  const deVerdad = JSON.parse(await readFile(new URL('../../enso/data/cadenas/partes/siembra.json', import.meta.url))).siembra;
  for (const bien of [[], [pieza()], [pieza({ vence: bueno().generado.slice(0, 10) })], [lluvia({ campanas: 4 })], [precio({ rango: [-1, 5] })], [pieza({ lluvia: { ...LLUVIA, valor: -5.4, rango: [-8.4, -3], departamentos: 9, frase: LLUVIA.frase.replace('4 %', '5 %').replace('2 y 7', '3 y 8').replace('13', '9') }, seca: { ...SECA, departamentos: 9 } })], [seca({ campana: '2019-20', frase: SECA.frase.replace('2018-19', '2019-20') })], [seca({ campana: '2001-02', frase: SECA.frase.replace('2018-19', '2001-02') })], [seca({ porcentajeDeLluvia: -31, esperado: -3.5, frase: SECA.frase.replace('42 %', '31 %').replace('bajar 2 %', 'bajar 4 %') })], [seca({ lluviaAntes: -10 })], [seca({ lluviaAntes: 10 })], [calor({ papa: de(1, [0.4, 2.2].map((v) => v - 1)), frase: CALOR.frase.replace('4 % menor a 1 %', '1 % menor a 1 %') })], deVerdad]) assert.doesNotThrow(con(pon(...bien)));
  falla('K26', pon(pieza(), pieza()), 'dos veces');
  falla('K26', pon(pieza(), pieza({ id: 'otra' })), 'una sola vez');
  noPasa('van juntos', pieza({ calor: undefined }), pieza({ precio: null }), pieza({ seca: undefined }), seca({ rango: [-9, -5] }), seca({ esperado: undefined, espera: -2.3 }), pieza({ nota: 'ojo' }), lluvia({ comoMucho: 2 }), precio({ papa: 1 }), calor({ papa: undefined }), calor({ verduras: { ...CALOR.verduras, campanas: undefined, anos: 3 } }), calor({ tomate: 1 }));
  noPasa('de quién son', pieza({ firma: ' ' }), pieza({ fuentes: [] }), pieza({ fuentes: [{ institucion: 'MIDAGRI' }] }));
  noPasa('ya venció', pieza({ vence: '2026-10-01' }), pieza({ vence: 'nunca' }), ...['2000 a 2019', '2000-02 a 2019-20', '2000-01 a 2019-21', '2001-02 a 2019-20'].map((campanas) => pieza({ campanas })));
  noPasa('toca el cero', lluvia({ evidencia: 'efecto' }), lluvia({ rango: [-7.4, 0] }), lluvia({ valor: -1.5 }), lluvia({ campanas: 3 }), lluvia({ departamentos: null }));
  noPasa('la lluvia no dice', lluvia({ porcentajeDeLluvia: -20 }), lluvia({ valor: -5.4 }), lluvia({ rango: [-8.4, -1.6] }), lluvia({ rango: [-7.4, -2.6] }), lluvia({ departamentos: 12 }), lluvia({ frase: 'Con menos lluvia, la cifra oficial suele ser menor.' }), lluvia(dice(LLUVIA, 'suele ser', 'es')));
  noPasa('la campaña más seca no es una', seca({ evidencia: 'asociacion' }), seca({ lluviaAntes: 10.1 }), seca({ lluviaAntes: -10.1 }), seca({ lluviaAntes: null }), seca({ porcentajeDeLluvia: -30 }), seca({ esperado: -3.6 }), seca({ esperado: 0 }), seca({ valor: 7.1 }), seca({ departamentos: 12 }), ...['2020-21', '1999-00', '2018-20', 'la de 2018'].map((campana) => seca({ campana })));
  noPasa('la frase de la campaña más seca', seca({ campana: '2017-18' }), seca({ porcentajeDeLluvia: -41 }), seca({ valor: -8 }), seca({ esperado: -1.4 }), ...[['En 2018-19', 'Por la sequía, En 2018-19'], ['En 2018-19 llovió', 'Llovió'], [' casi como siempre antes de sembrar y', ''], ['una lluvia así', 'menos lluvia'], ['suele bajar', 'baja'], ['no lo explica', 'lo explica'], [': la lluvia sola no lo explica', ''], ['no lo explica.', 'no lo explica. Vuelve en 2027.']].map(([a, b]) => { assert.ok(SECA.frase.includes(a)); return seca(dice(SECA, a, b)); }));
  noPasa('con medio grado más no se ve nada', calor({ evidencia: 'asociacion' }), calor({ grados: 1 }), calor({ papa: de(-1.4, [-3.7, -0.1]) }), calor({ verduras: de(2.8, [0.1, 5.8]) }), calor({ verduras: de(2.8, [-0.2, 5.8], { campanas: 3 }) }), calor({ papa: de(-4, [-3.7, 1.1]) }));
  noPasa('no da su tamaño', calor({ frase: 'No se ve que el calor cambie la cifra oficial.' }), calor(dice(CALOR, 'No se ve que', 'Es falso que')), calor({ papa: de(-1.4, [-2.7, 1.1]) }), calor({ papa: de(-1.4, [-3.7, 2.1]) }), calor({ verduras: de(2.8, [-1.2, 5.8]) }), calor({ verduras: de(2.8, [-0.2, 4.8]) }));
  noPasa('de otros años', pieza({ titulo: 'Qué se sembrará este año' }), pieza({ titulo: 'En otros años, 4 % menos' }));
  noPasa('pasa de 5 %', precio({ evidencia: 'asociacion' }), precio({ rango: [0.1, 4.7] }), precio({ rango: [-1.3, 5.1] }), precio({ rango: [-5.1, 4.7] }), precio({ campanas: 3 }));
  noPasa('precio no dice', precio({ porcentajeDePrecio: 40 }), precio({ rango: [-2.3, 4.7] }), precio({ rango: [-1.3, 3.7] }), precio({ frase: 'Con la papa cara, la cifra oficial fue casi la misma.' }));
  noPasa('pasa por otra', calor(dice(CALOR, 'cambie', 'reduce')), lluvia(dice(LLUVIA, 'donde llueve.', 'donde llueve, por culpa de la sequía.')), calor(dice(CALOR, 'oficial', 'usual')), precio(dice(PRECIO, 'la cifra', 'sembraron, y la cifra')), precio(dice(PRECIO, 'la cifra', 'se sembró, y la cifra')));
  falla('K12', pon(calor({ frase: `${CALOR.frase} Cifra provisional.` })), 'habla del trabajo');
});

test('un corte es de una protesta solo si el reporte lo dice: callado no se marca', () => {
  const marca = (protesta) => (d) => { d.caminos[0].origenes[0].cortes = [{ ...CORTE, protesta }]; };
  assert.doesNotThrow(con(marca(true)));
  for (const malo of [false, 'quizá']) falla('K11', marca(malo), 'sin vía, provincia, motivo');
});

test('sin esquema, sin rótulo de ejemplo o con un nodo repetido no se dibuja', () => {
  falla('K1', (d) => { d.schema = 'tablero-cadenas/2'; });
  falla('K1', (d) => { delete d.demo; }, 'ejemplo');
  falla('K2', (d) => { d.nodos.push(d.nodos[0]); }, 'repite');
  falla('K3', (d) => { d.enlaces[0].a = 'otro'; });
});

/** El mismo pronóstico, del puesto y con la regla que se examinó: dice 30 de cada 100, y lo usual es 17. */
const ALZA = { corte: 5, usual: 0.17, destaca: true, vale: '2026-12-29', firma: 'revisión aparte', acierto: { lunes: 150, casos: 90, paso: 44, usual: 17 } };
const delPuesto = (d, mas = {}) => {
  const p = d.pronosticos[0], regla = 'junta+corrige';
  Object.assign(d.nodos[4], { grupo: 'consumo' });
  d.examen = { ...d.examen, precio: null, consumo: { ...d.examen.precio, modelo: regla } };
  Object.assign(p, { modelo: regla, alza: { ...ALZA, ...mas } });
  p.semanas[0].pasa = { 5: 0.3, 10: 0.2 };
  return p;
};

test('a quién se nombra porque va a costar más: pasa de lo usual por 10 puntos, con firma, con su examen y solo esta semana', () => {
  const con2 = (mas, despues = () => {}) => (d) => { despues(delPuesto(d, mas), d); }, dice = (v) => (p) => { p.semanas[0].pasa[5] = v; };
  for (const bien of [con2({}), con2({ destaca: false }, dice(0.26)), con2({}, dice(0.27)), con2({ usual: 0 }), con2({ usual: 0.2 }), con2({}, (p, d) => { d.generado = '2026-12-30T04:59:00Z'; })]) assert.doesNotThrow(con(bien));
  for (const mas of [{ destaca: false }, { destaca: undefined }, { usual: 0.21 }, { usual: -0.01 }, { usual: null }]) falla('K23', con2(mas), mas.destaca === undefined && 'destaca' in mas ? '' : 'nombra|calla');
  falla('K23', con2({}, dice(0.26)), 'nombra');
  for (const destaca of [true, false]) falla('K23', con2({ destaca }, (p) => { delete p.semanas[0].pasa; }), 'nombra');
  for (const mas of [{ corte: 10 }, { seguro: true }]) falla('K23', con2(mas), 'otro corte');
  for (const mas of [{ firma: ' ' }, { acierto: undefined }, { acierto: { ...ALZA.acierto, paso: 25 } }, { acierto: { ...ALZA.acierto, lunes: 103 } }, { acierto: { ...ALZA.acierto, casos: 0 } }, { acierto: { ...ALZA.acierto, usual: 0 } }]) falla('K23', con2(mas), 'firma');
  for (const vale of ['2026-12-28', '2027-01-05', undefined]) falla('K23', con2({ vale }), 'vale hasta');
  falla('K23', con2({}, (p, d) => { d.generado = '2026-12-30T05:00:00Z'; }), 'ya no habla de esta semana');
  falla('K23', con2({}, (p) => { p.alza = null; }), 'otro corte');
});

test('esa probabilidad solo va con el pronóstico que se examinó', () => {
  const con2 = (despues) => (d) => { despues(delPuesto(d), d); };
  falla('K23', con2((p) => { Object.assign(p, { publicable: false, motivo: 'se mueve demasiado' }); }), 'no se publica');
  falla('K23', con2((p, d) => { p.modelo = 'brecha+corrige'; d.examen.consumo.modelo = p.modelo; }), 'distinto');
  falla('K23', con2((p) => { Object.assign(p, { clase: 'simple', rangoAncho: true, movido: 2, acierto: { ...p.acierto, origenes: 20, cobertura80: 80 } }); }), 'distinto');
  falla('K23', (d) => { const p = delPuesto(d); d.nodos[4].grupo = 'precio'; d.examen.precio = d.examen.consumo; p.semanas[0].pasa = { 5: 0.3 }; }, 'distinto');
});
