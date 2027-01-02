// «Otras 50 veces al doble de lo usual»: las frases firmadas y sus marcas, sobre lo que trae el documento de hoy.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ cuandoCaro }, { conDocumento, pagina }] = await Promise.all(['caras', 'pantalla'].map(de));
const DOC = JSON.parse(readFileSync(new URL('../../../public/assets/tablero/cadenas/cadenas.json', import.meta.url), 'utf8'));
const TODAS = 'Otras 40 veces estuvo así: la mitad volvió.', LENTAS = 'De las 9 lentas, 5 volvieron.', ULTIMAS = 'Las dos últimas, no.', NINO = 'En 18 de las 40 seguía.';
const caro = (id, mas = {}) => ({ id, desde: '2026-12-07', seisMeses: '2027-06-07', todas: { casos: 40, usualOMenos: 21, alDoble: 6 }, lentas: { casos: 9 }, fuentes: [{ institucion: 'Uno', url: 'https://uno.pe' }, { institucion: 'Dos', url: 'https://dos.pe' }], frases: { todas: TODAS, lentas: LENTAS, nino: NINO, ultimas: ULTIMAS }, ...mas });
const CARAS = [caro('papa'), caro('zanahoria', { lentas: null, frases: { todas: TODAS, lentas: null, nino: NINO, ultimas: ULTIMAS } })];
const ver = (id = 'papa', hoy = '2027-01-01', l = CARAS) => String(cuandoCaro(l, id, hoy));
const sinMarcas = (x) => String(x).replace(/<(svg)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();

test('las frases van juntas y del mismo tamaño, con cuántas tenían El Niño debajo, y las dos últimas a la vista con sus fuentes; la que no tarda en crecer no deja un «null»', () => {
  assert.ok(ver().includes(`<p data-desde="2">${TODAS} ${LENTAS}</p><p data-desde="2">${NINO}</p>`)); assert.match(sinMarcas(ver()), /Las dos últimas, no\. Uno.*; Dos.*\.$/);
  assert.ok(ver('zanahoria').includes(`<p data-desde="2">${TODAS}</p><p data-desde="2">${NINO}</p>`)); assert.doesNotMatch(ver('zanahoria'), /null|undefined/);
  assert.match(sinMarcas(ver()), /^Otras 40 veces al doble de lo usual, seis meses después/);
});

test('una marca por vez: las que volvieron, las de en medio y las que seguían al doble suman todas', () => {
  const de = (h) => [...h.matchAll(/<li class="car-(\w+)">([\s\S]*?)<\/li>/g)].map(([, c, x]) => [c, (x.match(/<rect /g) ?? []).length, Number(x.match(/<b>(\d+)<\/b>/)[1])]);
  assert.deepEqual(de(ver()), [['si', 21, 21], ['medio', 13, 13], ['no', 6, 6]]);
  const puestos = [...ver().matchAll(/<li class="car-si">([\s\S]*?)<\/li>/g)][0][1].match(/x="\d+" y="\d+"/g); assert.equal(new Set(puestos).size, 21); // ninguna tapa a otra
  assert.deepEqual(de(ver('papa', '2027-01-01', [caro('papa', { todas: { casos: 27, usualOMenos: 21, alDoble: 6 } })])).map(([c]) => c), ['si', 'no']); // un grupo vacío no va
});

test('vale hasta sus seis meses, y del que no está caro no se dice nada', () => {
  assert.deepEqual([ver('papa', '2027-06-07') !== '', ver('papa', '2027-06-08'), ver('limon'), String(cuandoCaro(undefined, 'papa', '2027-01-01'))], [true, '', '', '']);
});

test('en la página va al pie, mirando hoy y no una semana de atrás, y al lado de lo de «cuando llega menos»', () => {
  const abre = (id, atras, doc) => { const e = conDocumento({ caja: { isConnected: true }, n: 4, meta: null, vista: 'origen', alimento: id }, doc, Date.parse(DOC.generado)), a = e.son.find((x) => x.id === id); return String(pagina({ ...e, alimento: id, i: a.origen.semanas.length - 1 - atras, paso: -1, pasos: [], puesta: '' })); };
  const hoy = new Date().toISOString().slice(0, 10), vale = { ...DOC, caras: [caro('papa', { seisMeses: '2999-01-01' })], menosLlega: null }, hay = (h) => [h.includes(TODAS), h.includes('cad-otras')];
  assert.ok(hoy < '2999-01-01'); assert.deepEqual([hay(abre('papa', 0, vale)), hay(abre('papa', 1, vale)), hay(abre('tomate', 0, vale))], [[true, true], [false, false], [false, false]]); // sin nada que decir no queda la raya sola
});
