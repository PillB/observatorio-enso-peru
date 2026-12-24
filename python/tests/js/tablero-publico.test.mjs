// El anfitrión de las subpestañas públicas, sin navegador: node --test python/tests/js/tablero-publico.test.mjs
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { pedida } = await import(new URL('publico.js', JS));
const { SUBPESTANAS } = await import(new URL('subpestanas.js', JS));
const { subpestana } = await import(new URL('pantalla3.js', JS));

const LISTA = [{ id: 'uno', nombre: 'Uno' }, { id: 'dos', nombre: 'Dos' }];

for (const [hash, id, resto] of [['#/publico', 'uno', ''], ['#/publico/', 'uno', ''], ['#/publico/dos', 'dos', ''], ['#/publico/dos/agua/piura', 'dos', 'agua/piura']]) {
  test(`${hash} abre «${id}» con resto «${resto}»`, () => {
    const p = pedida(hash, LISTA);
    assert.deepEqual([p.id, p.resto, p.sub?.id], [id, resto, id]);
  });
}

test('un id que no existe se distingue de no pedir ninguna', () => {
  assert.deepEqual(pedida('#/publico/tres', LISTA), { id: 'tres', resto: '', sub: undefined });
  for (const h of ['', '#/', '#/viene', '#/detalle/rios', '#/publicodos', '#/publico?x=1']) assert.equal(pedida(h, LISTA), null, h);
});

test('sin subpestañas registradas la dirección no abre nada, y nunca se confunde con el detalle con cuenta', () => {
  assert.equal(pedida('#/publico', []), null);
  assert.equal(subpestana('#/publico/dos'), null);
});

/** Lo que está mal en una lista de subpestañas. */
function reparos(lista) {
  const ids = lista.map((s) => s.id);
  return lista.flatMap((s, i) => [
    !/^[a-z][a-z0-9-]*$/.test(s.id) && `${s.id}: el id lleva solo minúsculas, números y guiones`,
    ids.indexOf(s.id) !== i && `${s.id}: id repetido`,
    !s.nombre && `${s.id}: falta el nombre`,
    typeof s.carga !== 'function' && `${s.id}: «carga» tiene que ser () => import(...)`,
    s.estilo && !existsSync(new URL(`../../css/tablero/${s.estilo}`, JS)) && `${s.id}: no existe css/tablero/${s.estilo}`,
  ]).filter(Boolean);
}

test('la lista del sitio está bien escrita, y la revisión sí encuentra lo que está mal', () => {
  const carga = () => {};
  assert.equal(reparos([{ id: 'Foto 1', nombre: 'x', carga }, { id: 'a', carga }, { id: 'a', nombre: 'x', carga: 'a.js', estilo: 'no-existe.css' }]).length, 5);
  assert.deepEqual(reparos(SUBPESTANAS), []);
});
