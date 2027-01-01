// ``tablero-externo/2`` no escribe los campos vacíos. La pantalla tiene que decir lo mismo con las dos formas, y lo que falta nunca puede parecer calma.
// Sin navegador: node --test python/tests/js/tablero-sin-vacios.test.mjs. Con ``DOCUMENTO=externo.json`` usa ese, por ejemplo uno del día.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

const RAIZ = new URL('../../../', import.meta.url), trae = (m) => import(new URL(`public/assets/js/tablero/${m}`, RAIZ));
const { aceptar, vacio } = await trae('consulta.js'), { afuera } = await trae('modelo1.js'), { cincoTemas } = await trae('temas.js'), { conSemaforo } = await trae('semaforo.js');
const { conPeriodo } = await trae('periodo-temas.js'), { PERIODOS } = await trae('periodo.js'), { fallaDeForma } = await import(new URL('functions/_lib/tablero-forma.js', RAIZ));
const { tarjeta } = await trae('temas-vista.js');
const lee = () => JSON.parse(readFileSync(process.env.DOCUMENTO || new URL('docs/tablero/contrato/ejemplos/externo.json', RAIZ), 'utf8'));
const VACIOS = ['denominador', 'nivel', 'motivo', 'anterior', 'enlace'];
/** Como lo escribe el robot, sin el nombre de la escala de cada nivel. */
const sinEscala = (doc) => ({ ...doc, indicadores: doc.indicadores.map((i) => { const { escala: _, ...nivel } = i.nivel || {}; return i.nivel ? { ...i, nivel } : i; }) });
/** Quita los vacíos como lo hará el robot, escrito aparte. */
const corto = (doc) => ({ ...doc, schema: 'tablero-externo/2', indicadores: doc.indicadores.map((i) => Object.fromEntries(Object.entries(i).filter(([k, v]) => v !== null || !VACIOS.includes(k)))) });
const entra = (externo) => aceptar(vacio(), { externo }).docs;

test('las dos formas de un documento dan la misma pantalla, en los cuatro periodos', () => {
  const largo = lee(), breve = corto(largo), ahora = Date.parse(largo.generadoEn);
  assert.ok(breve.indicadores.some((i) => !('motivo' in i)) && JSON.stringify(breve).length < JSON.stringify(largo).length);
  const ve = (doc) => { const filas = afuera(entra(doc), ahora), temas = conSemaforo(cincoTemas(filas), filas); return [filas, ...PERIODOS.map((p) => conPeriodo(temas, filas, p.id))]; };
  assert.deepEqual(ve(breve), ve(largo));
  assert.deepEqual(entra(breve).externo.indicadores, largo.indicadores.map((i) => ({ ...i })));
});

test('un campo que no vino es «no se sabe», y un cero escrito sigue siendo cero', () => {
  const [uno] = lee().indicadores, de = (mas) => entra({ ...lee(), schema: 'tablero-externo/2', indicadores: [{ id: uno.id, ambito: uno.ambito, estado: 'vigente', ...mas }] }).externo.indicadores[0];
  assert.deepEqual(VACIOS.map((k) => de({ valor: 0 })[k]), Array(5).fill(null));
  assert.equal(de({ valor: 0, denominador: 0 }).denominador, 0);
  assert.deepEqual(entra({ ...lee(), schema: 'tablero-externo/3' }).externo, null, 'una versión que no se conoce no se interpreta');
});

test('el servidor acepta un nivel que no vino solo en la forma corta, y nunca uno mal escrito', () => {
  const largo = lee(), breve = corto(largo), sinNivel = (doc, nivel) => ({ ...doc, indicadores: doc.indicadores.map((i) => { const { nivel: _, ...x } = i; return nivel ? { ...x, nivel } : x; }) });
  assert.equal(fallaDeForma('externo', breve), null);
  assert.equal(fallaDeForma('externo', sinNivel(breve)), null);
  assert.match(fallaDeForma('externo', sinNivel(largo)), /nivel sin un rango/);
  assert.match(fallaDeForma('externo', sinNivel(breve, { rango: 7 })), /nivel sin un rango/);
});

test('sin el nombre de la escala de cada nivel, el servidor lo recibe y todas las pantallas dicen lo mismo', () => {
  const doc = corto(lee()), sin = sinEscala(doc), ahora = Date.parse(doc.generadoEn);
  assert.ok(doc.indicadores.some((i) => i.nivel?.escala) && !sin.indicadores.some((i) => i.nivel?.escala));
  assert.equal(fallaDeForma('externo', sin), null);
  // Lo que se dibuja, y no las filas: esas llevan el nivel tal como vino.
  const ve = (d) => { const filas = afuera(entra(d), ahora), temas = conSemaforo(cincoTemas(filas), filas); return PERIODOS.map((p) => conPeriodo(temas, filas, p.id).map((t) => String(tarjeta(t, ahora)))); };
  assert.deepEqual(ve(sin), ve(doc));
});
test('ninguna página, consola ni servidor lee el nombre de la escala de un nivel', () => {
  const leen = ['public/assets/js/tablero', 'public/admin', 'functions'].flatMap((c) => readdirSync(new URL(c, RAIZ), { recursive: true }).filter((a) => /\.m?js$/.test(a)).map((a) => `${c}/${a}`))
    .filter((a) => /nivel\??\.escala|\.escala\b|\{[^}]*\bescala\b[^}]*\} = [^;]*nivel/.test(readFileSync(new URL(a, RAIZ), 'utf8')));
  assert.deepEqual(leen, []);
});
