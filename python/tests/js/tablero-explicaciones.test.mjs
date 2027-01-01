// Lo que sale al pasar por algo del Tablero: que siempre diga algo, que no se contradiga y que no repita.
import assert from 'node:assert/strict';
import test from 'node:test';
import { CAPAS } from '../../../public/assets/js/tablero/capas.js';
import { textoDe } from '../../../public/assets/js/tablero/explica.js';
import { SENTIDO } from '../../../public/assets/js/tablero/niveles.js';
import { explicaNumero } from '../../../public/assets/js/tablero/temas-vista.js';

const todo = ({ titulo, lineas }) => [titulo, ...lineas.flat()].join(' ');
const CLAVES = ['coinciden', 'grave', ...Object.keys(SENTIDO)];

test('la leyenda del mapa explica «Sin dato» en todas sus capas, también en las que juntan otras', () => {
  for (const capa of ['coinciden', 'grave', ...Object.keys(CAPAS).filter((id) => SENTIDO[id])]) {
    const dice = todo(textoDe(`${capa}:sd`));
    assert.match(dice, /sin dato.*No es lo mismo que estar en calma/, capa);
    assert.doesNotMatch(dice, /todavía no conoce|undefined/, capa);
  }
});

test('de un hecho no se pregunta qué tan probable es; de un pronóstico, siempre', () => {
  for (const [id, s] of Object.entries(SENTIDO)) {
    const preguntas = textoDe(id).lineas.map(([que]) => que), pronostico = s.certeza !== 'ocurre';
    if (pronostico) assert.ok(preguntas.includes('¿Qué tan probable?'), id);
    assert.doesNotMatch(todo(textoDe(id)), /no un pronóstico|undefined/, id);
    assert.ok(preguntas.includes('¿Ya pasa?') && preguntas.includes('Quién lo dice'), id);
  }
});

test('ninguna explicación da por acordado un corte que es una propuesta, ni nombra marcas que ya no existen', () => {
  for (const id of CLAVES) for (const nivel of ['', ':1', ':2', ':3', ':sd', ':0']) assert.doesNotMatch(todo(textoDe(`${id}${nivel}`)), /acuerdo del equipo|bandera|⚑/, `${id}${nivel}`);
});

test('«Dónde coinciden» se lee de una vez: cada renglón, en dos o tres frases, sin perder la regla ni sus límites', () => {
  const { lineas } = textoDe('coinciden'), dice = todo({ titulo: '', lineas });
  assert.ok(lineas.every(([, x]) => x.length <= 200), lineas.map(([q, x]) => `${q} ${x.length}`).join());
  for (const x of ['de 0 a 15', '1 en amarillo, 2 en naranja o ámbar y 3 en rojo', 'desde 2', 'sin dato', 'Cuidados intensivos', 'neumonía', 'más de una semana suma 1', 'lluvia, huaico, agua y vías', '12 no es el doble', 'fechas distintas', 'no es un nivel oficial']) assert.ok(dice.includes(x), x);
});

test('un número con color dice su color, su corte, de quién es y si ya pasa, y no repite quién lo pone', () => {
  const semaforo = { color: 'rojo', dice: '15', corte: 'desde 10', quien: 'una propuesta del equipo', fuente: 'MTC', hora: null, en: { rojo: [], ambar: [], nada: [] } };
  const { titulo, lineas } = explicaNumero({ que: 'tramos de vía cerrados', semaforo }, textoDe('transporte')), que = lineas.map(([q]) => q);
  assert.equal(titulo, 'Tramos de vía cerrados', 'qué cuenta ese 15, y no el nombre de su capa');
  assert.deepEqual(que, ['Rojo en el país', 'Corte para el rojo', 'Dato', '¿Ya pasa?']);
  assert.match(lineas[1][1], /desde 10\. Es una propuesta del equipo, no un aviso oficial/);
  assert.equal(explicaNumero({ que: 'x', semaforo: { ...semaforo, unSitio: true } }, null).lineas[0][0], 'Rojo', 'un precio de Lima no es del país');
  assert.deepEqual(explicaNumero({ que: 'x' }, textoDe('rios:3')), textoDe('rios:3'), 'sin color del equipo, lo que dice su aviso');
});
