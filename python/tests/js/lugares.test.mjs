// El buscador de lugares (public/assets/js/lib/lugares.js), con los nombres del catálogo publicado. Lo usan Mi zona y la
// Memoria de desastres. Se corre con `node --test` (la lanza tests/test_zona.py).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { it } from 'node:test';

import { MAX_OPCIONES, OTROS_NOMBRES, frase, listaOpciones, matchPlace, placeLabels, unaLetra } from '../../../public/assets/js/lib/lugares.js';

const N = JSON.parse(readFileSync(new URL('../../../public/assets/historico/resumen.json', import.meta.url), 'utf8')).nombres;
const L = placeLabels(N);
const busca = (t) => matchPlace(L, t);
const llano = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
/** Los lugares a los que lleva lo escrito: el que abre o los que ofrece. */
const lleva = (t) => { const m = busca(t); return m.code ? [m.code] : (m.choices || []).map(([, c]) => c); };

// Cómo lo escribe la gente y el ubigeo del INEI que esperaba, puesto a mano. Las diez primeras no encontraban nada.
const ABREN = [
  ['Chosica', '150118'], ['Castilla, Piura', '200104'], ['castilla piura', '200104'], ['piura castilla', '200104'], ['distrito de Castilla', '200104'],
  ['26 de octubre', '200115'], ['cata caos', '200105'], ['Cuzco', '08'], ['nasca', '1103'], ['SJL', '150132'],
  ['s.j.l.', '150132'], ['el Callao', '07'], ['Tumbez', '24'], ['Huaras', '0201'], ['provincia de Lima', '1501'], ['cercado de Lima', '150101'],
  ['ciudad de Piura', '20'], ['Sta. Rosa, Lima', '150139'], ['pto maldonado', '170101'], ['lobitos, talara', '200704'], ['Lurigancho-Chosica', '150118'],
  ['San Juan de Lurigancho', '150132'], ['veintiseis de octubre', '200115'], ['MÁNCORA', '200706'], ['el alto', '200702'], ['Lima', '15'], ['Lima, Lima', '1501'],
];
// Una letra mal: se ofrece, no se abre.
const OFRECEN = [
  ['Castila', '200104'], ['Castila, Piura', '200104'], ['castila piura', '200104'], ['trujilo', '1301'], ['sullna', '2006'], ['ventanila', '070106'],
  ['chosca', '150118'], ['surco', '150140'], ['miraflores lima', '150122'], ['castilla', '200104'], ['la merced', '120301'], ['porres', '150135'],
];

it('abre el lugar que la persona escribió a su manera', () => {
  for (const [texto, code] of ABREN) assert.equal(busca(texto).code, code, texto);
});

it('con una letra distinta ofrece el lugar y no lo abre solo', () => {
  for (const [texto, code] of OFRECEN) {
    const m = busca(texto);
    assert.equal(m.code, undefined, texto);
    assert.ok(m.choices.some(([, c]) => c === code), `${texto}: ${JSON.stringify(m.choices)}`);
  }
});

it('no inventa un lugar: lo que no se parece a ninguno no lleva a nada', () => {
  // «lluvias» y «inundación» son palabras de la página; «2004» es el código de una provincia, no un nombre.
  for (const t of ['xyzxyz', 'zzzz', 'lluvias', 'inundación', '2004', 'ca', 'la', '', '   ', '???', 'Nueva York', 'Buenos Aires del Norte']) assert.deepEqual(lleva(t), [], t);
});

it('el nombre como lo escribe la propia página lleva siempre a su lugar', () => {
  // Los 2 100 lugares: «Castilla, Piura, Piura» es como la página nombra a Castilla, y no encontraba nada.
  const mal = [];
  for (const [c, n] of Object.entries(N.distrito)) {
    const dep = N.departamento[c.slice(0, 2)], prov = N.provincia[c.slice(0, 4)];
    for (const t of [`${n}, ${prov}, ${dep}`, `distrito de ${n}, ${prov}, ${dep}`.toUpperCase()]) if (!lleva(t).includes(c)) mal.push([t, lleva(t)]);
  }
  for (const [c, n] of Object.entries(N.provincia)) if (!lleva(`provincia de ${n}`).includes(c)) mal.push([n, c]);
  for (const [c, n] of Object.entries(N.departamento)) if (busca(n).code !== c && !lleva(n).includes(c)) mal.push([n, c]);
  assert.deepEqual(mal, []);
});

it('con una letra de menos y su departamento, el distrito está entre los que ofrece', () => {
  // Se quita la letra del medio de cada nombre de cinco letras o más: 1 700 errores de dedo, uno por distrito.
  let bien = 0, total = 0;
  const mal = [];
  for (const [c, n] of Object.entries(N.distrito)) {
    if (n.length < 5) continue;
    const i = Math.floor(n.length / 2), t = `${n.slice(0, i)}${n.slice(i + 1)}, ${N.departamento[c.slice(0, 2)]}`;
    total++;
    if (lleva(t).includes(c)) bien++; else mal.push(t);
  }
  assert.ok(total > 1700, total);
  assert.ok(bien / total > 0.98, `${bien} de ${total}: ${mal.slice(0, 20)}`);
});

it('cada otro nombre está en su distrito según el nomenclátor del proyecto', () => {
  const G = JSON.parse(gunzipSync(readFileSync(new URL('../../enso/data/lugares.json.gz', import.meta.url)))).districts;
  const iniciales = (s) => s.split(' ').filter((w) => /^[A-Z]/.test(w)).map((w) => w[0]).join('');
  for (const [n, c] of Object.entries(OTROS_NOMBRES)) {
    const siglas = /^[A-Z]{3}$/.test(n) && iniciales(N.distrito[c]) === n;
    assert.ok(siglas || G[c].some(([p]) => ` ${llano(p)} `.includes(` ${llano(n)} `)), `${n} no está en ${N.distrito[c]}`);
  }
});

it('dice lo que halló en una frase corta, y cuántos no caben', () => {
  assert.equal(frase('xyz', busca('xyz')), 'No encontramos «xyz». Revise el nombre o elija en las listas.');
  assert.match(frase('Castila', busca('Castila')), /^No encontramos «Castila»\. ¿Quiso decir uno de estos\?$/);
  assert.match(frase('chosca', busca('chosca')), /¿Quiso decir este lugar\?$/);
  const rosa = busca('santa rosa'), n = Object.values(N.distrito).filter((x) => x === 'Santa Rosa').length;
  assert.ok(n > MAX_OPCIONES, 'el caso necesita más distritos que opciones');
  assert.equal(rosa.choices.length, n); // los que se llaman así van todos
  const otros = Object.values(N.distrito).filter((x) => x.startsWith('Santa Rosa ')).length; // «Santa Rosa de Quives»
  assert.equal(frase('santa rosa', rosa), `Hay ${n} lugares con ese nombre. ¿Cuál es el suyo? Hay ${otros} más que empiezan así: escriba más del nombre.`);
  const cha = busca('cha'), empiezan = cha.choices.length + cha.mas;
  assert.equal(cha.choices.length, MAX_OPCIONES);
  assert.match(frase('cha', cha), new RegExp(`Aquí van 8 de ${empiezan}: si no está el suyo`));
  assert.match(frase('cha', busca('cha')), /lugares que empiezan así/);
  assert.match(frase('  ', {}), /^Escriba el nombre/);
  for (const t of ['santa rosa', 'Castila', 'x'.repeat(500), 'cha']) assert.ok(frase(t, busca(t)).length <= 200, t);
});

it('cuenta los que empiezan igual y no se ofrecen, también cuando es uno solo', () => {
  // «San Pablo» se llaman cinco lugares, y uno más, «San Pablo de Pillao», empieza igual.
  const otros = (t) => [...new Set([...L].filter(([l]) => llano(l).startsWith(llano(t))).map(([, c]) => c))].filter((c) => !busca(t).choices.some(([, o]) => o === c)).length;
  for (const [t, dice] of [['San Pablo', 'Hay 1 más que empieza así'], ['Bellavista', 'Hay 1 más que empieza así'], ['San Juan', `Hay ${otros('San Juan')} más que empiezan así`]]) {
    assert.equal(busca(t).empiezan, otros(t), t);
    assert.ok(frase(t, busca(t)).includes(dice), frase(t, busca(t)));
  }
});

it('las opciones son enlaces, y lo escrito por la persona no entra como HTML', () => {
  const ops = String(listaOpciones(busca('castilla').choices, (c) => `#/zona?area=${c}`));
  assert.match(ops, /<li><a class="btn ghost" href="#\/zona\?area=200104" data-lugar="200104">Castilla · Piura, Piura<\/a><\/li>/);
  assert.equal(String(listaOpciones([], () => '')), '');
  assert.equal(String(listaOpciones(undefined, () => '')), '');
});

it('una letra: de más, de menos, cambiada o dos al revés; dos, no', () => {
  for (const [a, b] of [['casa', 'casas'], ['casas', 'casa'], ['cosa', 'casa'], ['acsa', 'casa'], ['casa', 'casa'], ['asa', 'casa'], ['cas', 'casa']]) assert.ok(unaLetra(a, b), `${a} ${b}`);
  for (const [a, b] of [['cosas', 'casa'], ['casa', 'saca'], ['c', 'casa'], ['caso', 'cesa']]) assert.ok(!unaLetra(a, b), `${a} ${b}`);
});
