// Una enfermedad en porcentaje: cuánto cambió su última semana completa contra la anterior y contra la primera de noviembre, y qué departamento tiene más casos.
// Las cifras del país son las de la sala del CDC del 28 de diciembre de 2026. Los porcentajes están sacados a mano, no con el código que se prueba.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leeCapas, TEMAS_CUENTAN } from '../../../public/assets/js/tablero/capas.js';
import { porCasos } from '../../../public/assets/js/tablero/capa-casos.js';
import { leyendaMapa, tinta } from '../../../public/assets/js/tablero/mapa.js';
import { mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';
import { medidaDe } from '../../../public/assets/js/tablero/medidas.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { departamentosDe, semanasDe, variacionDe, variacionPais } from '../../../public/assets/js/tablero/variacion.js';
import { conSigno, detalleVariacion } from '../../../public/assets/js/tablero/variacion-vista.js';

const AHORA = Date.parse('2026-12-29T17:00:00Z');
const PAIS = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, depto = (codigo) => ({ nivel: 'departamento', codigo, nombre: codigo });
const VALORES = [5585, 6679, 7653, 9784, 11491, 13415, 16062, 19378, 21590, 21620, 7510];
const serie = (mas = {}) => ({ desde: '2026-10-11', dias: 7, valores: VALORES, incompletos: 2, ...mas });
const fila = (id, ambito, valor, mas = {}) => ({ id: `${id}:${ambito.codigo}`, dimension: 'salud', nombre: 'Casos de dengue de la SE 50', unidad: 'personas', fuente: 'f', ambito, valor, denominador: null, nivel: null, datosHasta: '2026-12-29T13:00:00Z', estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const filasDe = (indicadores, ahora = AHORA) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: new Date(ahora - 3e5).toISOString(), fuentes: [{ id: 'f', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } }, ahora);
/** Más de un año después: 60 semanas completas, y dos que aún pueden subir. */
const LARGA = serie({ valores: [...Array(59).fill(20), 30, 1, 1] });
const unAnoDespues = () => { const mas = { serie: LARGA, datosHasta: '2027-12-21T13:00:00Z' }; return filasDe([fila('dengue-se', PAIS, 30, mas), fila('dengue-se', depto('15'), 30, mas)], Date.parse('2027-12-21T17:00:00Z')); };
/** Un departamento con sus tres últimas semanas: la primera de noviembre, la anterior y la última completa. Las dos que siguen aún pueden subir. */
const lugar = (codigo, [nov, antes, ahora], suben = [1, 1]) => fila('dengue-se', depto(codigo), ahora, { serie: serie({ valores: [50, 50, 50, nov, 50, 50, 50, antes, ahora, ...suben] }) });
const conDeptos = (...son) => filasDe([fila('dengue-se', PAIS, 21620, { serie: serie() }), ...son]);
/** Los demás del 29 de diciembre: con ellos, lo que falta para los 21 590 del país es menos que lo de Lima. */
const RESTO = [['13', 3738], ['14', 3088], ['02', 1212], ['22', 644], ['16', 629], ['24', 622]].map(([c, n]) => lugar(c, [50, n, n]));
const LIMA = lugar('15', [965, 4451, 6009]), PIURA = lugar('20', [1202, 2909, 3113], [90000, 90000]), ICA = lugar('11', [46, 320, 509]);
const capaDe = (filas, id = 'dengue') => porCasos(leeCapas(filas, TEMAS_CUENTAN, () => undefined)[id], filas);

test('compara la última semana completa con la anterior y con la primera de noviembre', () => {
  const v = variacionDe(serie(), 15);
  assert.equal(conSigno(v.semana), '+11 %'); // 21590 contra 19378; con la que aún sube, 7510 contra 21620, diría −65 %
  assert.equal(conSigno(v.noviembre), '+121 %'); // 21590 contra 9784
  assert.deepEqual([v.ahora, v.antes, v.primera, v.inicio, v.hasta], [21590, 19378, 9784, '2026-11-01', '2026-12-12']);
});

test('lo que no se puede comparar no lleva porcentaje', () => {
  assert.equal(variacionDe(serie({ valores: [9, 9, 9, 9, 9, 9, 9, 4, 12, 1, 1] }), 15), null); // de 4 a 12 no es «+200 %»
  assert.equal(variacionDe(serie({ valores: [9, 9, 9, 9, 9, 9, 9, 0, 12, 1, 1] }), 0), null); // de cero no hay porcentaje
  assert.equal(variacionDe(serie({ valores: [90, 90, 90, 90, 90, 90, 90, null, 120, 1, 1] }), 15), null);
  assert.equal(variacionDe(serie({ dias: 1 }), 15), null);
  assert.equal(variacionDe({ falta: 'no llegó' }, 15), null);
  const pocos = variacionDe(serie({ valores: [90, 90, 90, 7, 90, 90, 90, 100, 120, 1, 1] }), 15);
  assert.deepEqual([conSigno(pocos.semana), pocos.noviembre], ['+20 %', null]);
});

test('si la historia empieza después del 1 de noviembre, no se inventa el cambio desde noviembre', () => {
  const v = variacionDe(serie({ desde: '2026-11-08', valores: [11491, 13415, 16062, 19378, 21590, 21620, 7510] }), 15);
  assert.deepEqual([conSigno(v.semana), v.noviembre, v.inicio], ['+11 %', null, null]);
  assert.equal(variacionDe(serie({ desde: '2026-11-03' }), 15).noviembre, null); // empieza a mitad de la primera semana: no es la primera de noviembre
});

test('semana por semana: la que aún puede subir va sin porcentaje, y la suma se corta en un hueco', () => {
  const van = semanasDe(medidaDe('dengue-se'), filasDe([fila('dengue-se', PAIS, 21620, { serie: serie() })]));
  assert.deepEqual(van.map((s) => s.suma), [9784, 21275, 34690, 50752, 70130, 91720, 113340, 120850]);
  assert.deepEqual(van.map((s) => (s.semana === null ? null : conSigno(s.semana))), ['+28 %', '+17 %', '+17 %', '+20 %', '+21 %', '+11 %', null, null]);
  assert.deepEqual(van.map((s) => s.sube), [false, false, false, false, false, false, true, true]);
  assert.deepEqual(semanasDe(medidaDe('dengue-se'), unAnoDespues()), []); // pasado un año sumaría dos temporadas
  const hueco = semanasDe(medidaDe('dengue-se'), filasDe([fila('dengue-se', PAIS, 21620, { serie: serie({ valores: [...VALORES.slice(0, 5), null, ...VALORES.slice(6)] }) })]));
  assert.deepEqual(hueco.map((s) => s.suma), [9784, 21275, null, null, null, null, null, null]);
});

test('el departamento con más casos es el único del último tono, y lo dicen la leyenda y su cifra', () => {
  const capa = capaDe(conDeptos(PIURA, LIMA, ICA, ...RESTO)), de = (c) => capa.deptos.get(c);
  assert.deepEqual(capa.niveles, [601, 1503, 3005, 6009]); // 10, 25 y 50 % de 6009, hacia arriba
  assert.deepEqual([de('15').tramo, de('20').tramo, de('11').tramo], [4, 3, 0]);
  assert.deepEqual([de('15').lider, de('20').lider], [true, false]); // Piura tiene 90 000 en la semana que aún sube, y no manda
  assert.equal(de('15').dice, '6009 casos, 28 % del país; +35 % vs. sem. antes'); // 6009 de 21590; 6009 contra 4451
  assert.match(String(leyendaMapa(capa)), /6009: Lima, donde hay más/);
  assert.match(String(leyendaMapa(capa)), /Casos en la semana al 12 dic/);
});

test('si dos empatan, los dos van como primeros', () => {
  const capa = capaDe(conDeptos(LIMA, lugar('20', [1202, 2909, 6009]), ...RESTO));
  assert.match(capa.primero, /Lima y Piura/);
  assert.ok(capa.deptos.get('15').lider && capa.deptos.get('20').lider);
});

test('sin número no se dice «menos de 5» como si se supiera, ni se pinta como el tono más bajo', () => {
  const filas = conDeptos(LIMA, PIURA, lugar('18', [50, 60, null]), lugar('23', [50, 60, 40]), ...RESTO), v = capaDe(filas).deptos.get('18');
  assert.deepEqual([v.casos, v.dice, tinta(v)], [undefined, 'sin número: menos de 5, oculto o no llegó', 'tb-zsd']); // también se ocultan algunos con más de 5
  assert.equal(capaDe(filas).deptos.get('23').dice, '40 casos, menos de 1 % del país; −33 % vs. sem. antes');
  assert.equal(departamentosDe(medidaDe('dengue-se'), filas).find((d) => d.codigo === '18').semana, null);
});

test('sin la historia de los departamentos, el mapa queda por habitante, como estaba', () => {
  const filas = filasDe([fila('dengue-se', PAIS, 21620, { serie: serie() })]), antes = leeCapas(filas, TEMAS_CUENTAN, () => undefined).dengue;
  assert.equal(porCasos(antes, filas), antes);
});

test('si no llegó el departamento con más casos, no se nombra a otro como el primero', () => {
  for (const suya of [[], [lugar('15', [965, 4451, null])]]) { // no llegó, o le falta la última semana
    const filas = conDeptos(PIURA, ICA, ...RESTO, ...suya), antes = leeCapas(filas, TEMAS_CUENTAN, () => undefined).dengue;
    assert.equal(porCasos(antes, filas), antes); // faltan 8035 casos para los 21 590, y La Libertad tiene 3738
  }
});

test('la ventana nombra a los departamentos sin casos, y pasado un año no compara con noviembre', () => {
  const ventana = (filas, v) => String(detalleVariacion({ id: 'dengue', que: 'casos de dengue', variacion: v, semaforo: null }, filas));
  const hoy = ventana(conDeptos(LIMA, lugar('21', [50, 20, 0])), variacionDe(serie(), 15));
  assert.match(hoy, /Sin casos esa semana: Puno\./);
  assert.match(hoy, /Semana por semana/);
  const filas = unAnoDespues(), v = variacionDe(LARGA, 15);
  assert.doesNotMatch(ventana(filas, v), /Semana por semana|Sin casos/);
  assert.deepEqual([conSigno(departamentosDe(medidaDe('dengue-se'), filas)[0].semana), departamentosDe(medidaDe('dengue-se'), filas)[0].noviembre], ['+50 %', null]);
});

test('en la ventana, una semana del país que no llegó no dice «menos de 5»', () => {
  const x = { id: 'dengue', que: 'casos de dengue', variacion: variacionDe(serie(), 15), semaforo: null };
  const filas = filasDe([fila('dengue-se', PAIS, 21620, { serie: serie({ valores: [...VALORES.slice(0, 5), null, ...VALORES.slice(6)] }) })]);
  const texto = String(detalleVariacion(x, filas));
  assert.match(texto, /15 nov al 21 nov<\/th><td>sin número</);
  assert.doesNotMatch(texto, /<td>menos de 5/);
});

test('unas muertes elegidas en «Personalizar» conservan sus lugares: no se cambian por los casos de la semana', () => {
  const filas = conDeptos(PIURA, LIMA, ICA, ...RESTO), suyo = { lugares: [{ codigo: '20', depto: '20', valor: 7 }], capa: 'dengue' };
  const en = (x) => {
    const vivo = mapaVivo({ raiz: () => null, limites: { datos: { pais: null, distritos: {} }, trae: () => {} }, avisa: () => {}, numero: () => x });
    vivo.sigue(filas);
    vivo.acciones.kpi(x.id);
    const m = vivo.sigue(filas);
    return [m.capa.porCasos, m.donde?.lugares.map((l) => l.valor)];
  };
  assert.deepEqual(en({ id: 'dengue-muertes', donde: suyo }), [true, [7]]);
  assert.deepEqual(en({ id: 'dengue', donde: suyo }), [true, undefined]); // la tarjeta del dengue abre el mapa por casos, sin círculos de otra semana
});

test('si la fuente solo da el país, la ventana no inventa 25 departamentos sin número', () => {
  const de = (id, que) => String(detalleVariacion({ id, que, variacion: variacionDe(serie(), 15), semaforo: null }, filasDe([fila(id === 'dengue' ? 'dengue-se' : 'neumonias-se', PAIS, 21620, { serie: serie() }), LIMA])));
  assert.match(de('neumonias', 'casos de neumonía'), /solo da el total del país/);
  assert.doesNotMatch(de('neumonias', 'casos de neumonía'), /Por departamento/);
  assert.match(de('dengue', 'casos de dengue'), /Por departamento, semana al 12 dic/);
});

test('las muertes no van en porcentaje, y los casos sí', () => {
  const pais = (id) => variacionPais(medidaDe(id), filasDe([fila(id, PAIS, 3, { serie: serie({ valores: [90, 90, 90, 90, 90, 90, 90, 100, 300, 1, 1] }) })]));
  const filas = filasDe(['PE', '15'].map((c) => fila('dengue-muertes', c === 'PE' ? PAIS : depto(c), 300, { serie: serie({ valores: [90, 90, 90, 90, 90, 90, 90, 100, 300, 1, 1] }) }))), m = medidaDe('dengue-muertes');
  assert.equal(pais('dengue-muertes'), null);
  assert.ok(semanasDe(m, filas).every((s) => s.semana === null && s.noviembre === null) && departamentosDe(m, filas).every((d) => d.semana === null && d.noviembre === null));
  assert.equal(conSigno(pais('dengue-se').semana), '+200 %');
});

test('frente a su peor semana, 14 casos contra 5 no se comparan, y 30 contra 5 sí', () => {
  const pico = (c, v) => fila('dengue-pico', depto(c), v), filas = filasDe([fila('dengue-se', PAIS, 7300), fila('dengue-se', depto('04'), 14), pico('04', 5), fila('dengue-se', depto('03'), null, { estado: 'sin_dato', motivo: 'Menos de 5 personas: no se da el número' }), pico('03', 5), fila('dengue-se', depto('15'), 30), pico('15', 5), fila('dengue-se', depto('01'), 28), pico('01', 40)]);
  const { deptos } = leeCapas(filas, TEMAS_CUENTAN, () => undefined)['dengue-pico'];
  assert.deepEqual([tinta(deptos.get('04')), deptos.get('04').dice], ['tb-zsd', '14 casos: muy pocos para compararlos']); // sería 280 %, delante de todos
  assert.deepEqual([deptos.get('03').tramo, tinta(deptos.get('03'))], [0, 'tb-zsd']); // menos de 5 contra 5: tampoco se compara
  assert.match(deptos.get('15').dice, /^600 % de su peor semana: 30 casos, y entonces 5/); // con 30 o más sí es una alarma
  assert.match(deptos.get('01').dice, /^70 % de su peor semana: 28 casos, y entonces 40/);
  assert.equal(deptos.get('04').pocos, true); // la tabla por departamento escribe la frase, y no «0»
});

test('la ventana no repite nada en una tarjeta sin porcentaje', () => assert.equal(detalleVariacion({ variacion: null }, []), ''));
