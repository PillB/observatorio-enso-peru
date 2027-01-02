// El canal del riego, debajo de la lluvia del limón: un hecho con sus dos frases, mientras lo último medido valga. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const { canal, suCanal } = await de('canal');
const dia = (k) => new Date(Date.UTC(2026, 11, 1 + k)).toISOString().slice(0, 10);
/** Veinte días: nueve con 15, uno sin medir, y desde el 11 casi sin agua. La escala la da lo usual, que llega a 20. */
const CANAL = (mas = {}) => ({ id: 'x', alimento: 'limon', unidad: 'm³/s', hoy: { valor: 2, fecha: dia(19) }, bajo: { de: 5, desde: dia(10), dias: 10 }, normal: { desde: 9.2, hasta: 17.1, anos: 10, dentro: 8 },
  usuales: [[dia(5), 10, 20], [dia(12), 10, 18], [dia(19), 9.2, 17.1]], vence: dia(24), serie: Array.from({ length: 20 }, (_, k) => [dia(k), k < 9 ? 15 : k === 9 ? null : 2]), causa: null, fuente: { institucion: 'El operador', url: 'https://ejemplo.pe/o' },
  lluvia: { desde: dia(6), hasta: dia(19), mm: 390, fuente: { institucion: 'Un satélite', url: 'https://ejemplo.pe/s' } }, frases: { lleva: 'El canal llevó 2.', riega: 'El otro valle riega de otra represa.' }, ...mas });
const ver = (mas) => String(canal(CANAL(mas))), sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/ \(se abre en otra pestaña\)/g, '').replace(/[\s\u00a0]+/g, ' ');
const cajas = (clase, h = ver()) => [...h.matchAll(new RegExp(`class="${clase}" x="([\\d.]+)" y="([\\d.]+)" width="([\\d.]+)" height="([\\d.]+)"`, 'g'))].map((m) => m.slice(1).map(Number));

test('sale al lado de su alimento y hasta el día en que vence; después, o sin canal, nada', () => {
  const l = [CANAL()], hay = (...x) => suCanal(l, ...x) !== null;
  assert.deepEqual([hay('limon', dia(24)), hay('limon', dia(25)), hay('papa', dia(20)), suCanal(undefined, 'limon', dia(1)), String(canal(null))], [true, false, false, null, '']);
});
test('una barra por día, a su altura; el que no se midió queda en blanco', () => {
  const b = cajas('can-agua'); assert.equal(b.length, 19); assert.deepEqual(b.map(([x]) => Math.floor(x)), [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]);
  assert.deepEqual([b[0], b.at(-1)].map(([, y, , h]) => [y, h]), [[25, 75], [90, 10]]); // 15 y 2, de 20
});
test('lo usual va en los siete días que terminan en su fecha, y de canto a canto del dibujo', () => {
  assert.deepEqual(cajas('can-usual'), [[0, 0, 6, 50], [6, 10, 7, 40], [13, 14.5, 7, 39.5]]);
  assert.match(ver(), /class="can-corte" d="M10 0V100"/); // al empezar el primer día casi sin agua
});
test('las dos frases van juntas y a la vista con poco texto, y se dice de cuándo es y quién lo mide', () => {
  assert.match(ver(), /<p data-desde="1">El canal llevó 2\.<\/p><p data-desde="1">El otro valle riega de otra represa\.<\/p>/);
  const t = sinMarcas(ver()); assert.match(t, /Hasta el 20 dic .*lo usual: 9 a 17 20 dic: 2\b/); assert.match(t, /Fuente: El operador \./);
  assert.match(ver().replaceAll('\u00a0', ' '), /aria-label="Agua del canal, día por día, del 1 dic al 20 dic: pasó de 15(,0)? a 2(,0)? m³\/s"/);
  assert.doesNotMatch(t, /precio|cuesta|debido|por eso|undefined|null|NaN/);
});
test('si se sabe qué lo tapó, van al lado quiénes lo cuentan, con su día', () => {
  const causa = { que: 'barro tapó la toma', fuentes: [{ institucion: 'Un diario', fecha: '2026-12-12', url: 'https://ejemplo.pe/n' }, { institucion: 'Otro', fecha: '2026-12-24', url: 'https://ejemplo.pe/m' }] };
  assert.match(sinMarcas(ver({ causa })), /Fuentes: El operador ; Un diario , 12 dic; Otro , 24 dic\./);
});
