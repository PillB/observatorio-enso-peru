// Qué puede llevar un reporte (public/assets/js/reportar/reporte.js), el modo de pruebas y el atajo. Los ejemplos están escritos a mano.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leePruebas } from '../../../public/assets/js/lib/pruebas.js';
import { esAtajo } from '../../../public/assets/js/reportar/boton.js';
import { deDireccion, equipoDe, esImagen, esSelector, faltas, importa, limpia, MAX_IMAGEN, paquete, partes } from '../../../public/assets/js/reportar/reporte.js';

const b64 = (...bytes) => Buffer.from(bytes).toString('base64');
const JPEG = `data:image/jpeg;base64,${b64(0xff, 0xd8, 0xff, 0xe0, 0, 16, 74, 70, 73, 70, 0, 1)}`;
const WEBP = `data:image/webp;base64,${Buffer.from('RIFF\x10\0\0\0WEBPVP8 ', 'latin1').toString('base64')}`;
const ID = '0b7e6f0e-1f7e-4c57-9c39-2f3f0a4f1a11', OTRO = '5d2f0b1c-7a3e-4d1b-8a55-6f1e2d3c4b5a', NUEVO = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';
const reporte = (mas = {}) => ({ id: ID, creado: '2026-12-30T03:00:00.000Z', categoria: 'dato', gravedad: 'dano', titulo: 'El aviso dice naranja', paso: 'En la fuente es rojo', esperado: '', pasos: '', contexto: { vista: 'noticias' }, imagenes: [], ...mas });

test('la dirección da la pestaña y sus filtros; el lugar va aparte y lo demás no entra', () => {
  assert.deepEqual(deDireccion('#/noticias?tab=peru&dep=20&q=mi+nombre&peligro=lluvias'), { vista: 'noticias', filtros: { tab: 'peru', peligro: 'lluvias' }, lugar: '20' });
  assert.deepEqual(deDireccion('#/memoria?desde=1983&hasta=99999&area=200101'), { vista: 'memoria', filtros: { desde: '1983' }, lugar: '200101' });
  assert.deepEqual(deDireccion(''), { vista: '', filtros: {}, lugar: '' });
});

test('el código de un correo no entra ni con el nombre de un filtro conocido', () => {
  const clave = '9f86d081884c7d659a2feaa0c55ad015';
  for (const h of [`#/boletin?baja=${clave}`, `#/boletin?confirmar=${clave}`, `#/boletin?preferencias=${clave}`, `#/boletin?vista=${clave}`, `#/boletin?tab=${clave}`, `#/boletin?serie=${clave}`, `#/${clave}`]) {
    assert.ok(!JSON.stringify(deDireccion(h)).includes(clave), h);
  }
});

test('el navegador se nombra sin su identificación completa', () => {
  assert.equal(equipoDe('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0'), 'Edge en Windows');
  assert.equal(equipoDe('Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1'), 'Safari en iOS');
  assert.equal(equipoDe('curl/8'), 'Otro');
});

test('un selector no puede llevar texto, atributos ni cifras en un id', () => {
  for (const s of ['#theme-btn', '#main > section:nth-of-type(2) > h2', 'body > footer']) assert.ok(esSelector(s), s);
  for (const s of ['', '#distrito-200101', '[aria-label="Piura"]', 'h2, h3', '<b>', '#main > ', `#${'a'.repeat(500)}`]) assert.ok(!esSelector(s), s);
});

test('una imagen se reconoce por sus bytes y no por lo que declara', () => {
  assert.ok(esImagen(JPEG));
  assert.ok(esImagen(WEBP));
  const html = Buffer.from('<script>alert(1)</script>').toString('base64');
  for (const u of [`data:image/jpeg;base64,${html}`, `data:image/webp;base64,${html}`, `data:image/svg+xml;base64,${html}`, JPEG.replace('jpeg', 'webp'), 'https://ejemplo.pe/a.jpg', `${JPEG}" onerror="x`, null]) assert.ok(!esImagen(u), String(u).slice(0, 60));
});

test('el tope de una imagen es 300 KB justos', () => {
  const con = (n) => { const b = Buffer.alloc(n); b.set([0xff, 0xd8, 0xff]); return `data:image/jpeg;base64,${b.toString('base64')}`; };
  assert.equal(MAX_IMAGEN, 307200);
  assert.ok(esImagen(con(307200)));
  assert.ok(!esImagen(con(307203)));
});

test('sin título, qué pasó, tipo o gravedad no se guarda, y dice cuál falta', () => {
  assert.deepEqual(faltas(reporte()), []);
  assert.deepEqual(faltas(reporte({ titulo: '  ', categoria: 'inventada' })).map(([k]) => k), ['titulo', 'categoria']);
  assert.deepEqual(faltas(null).map(([k]) => k), ['titulo', 'paso', 'categoria', 'gravedad']);
});

test('de un reporte ajeno queda solo lo que se admite', () => {
  const r = limpia(reporte({ correo: 'x', titulo: 'a'.repeat(500), contexto: { vista: 'nada', url: 'https://x', filtros: { tab: 'peru', q: 'x' }, equipo: 'Mozilla/5.0', lugar: '20; DROP', codigo: 'zz', elemento: '[title=x]', sitio: 'C', publicada: 'ayer', ventana: { ancho: -1, alto: 700 } } }));
  assert.equal(r.titulo.length, 120);
  assert.ok(!('correo' in r));
  assert.deepEqual(r.contexto, { vista: '', filtros: { tab: 'peru' }, lugar: '', sitio: '', publicada: '', codigo: '', equipo: '', ventana: { ancho: 0, alto: 700 }, elemento: '' });
  assert.equal(limpia(reporte({ id: '1' })), null);
  assert.equal(limpia(reporte({ imagenes: [JPEG, JPEG, JPEG] })), null);
  assert.equal(limpia(reporte({ imagenes: ['data:image/jpeg;base64,PGI+'] })), null);
});

test('exportar e importar en otro navegador da lo mismo', () => {
  const r = limpia(reporte({ paso: 'Con «comillas», <b>, =1+1\ny otra línea', imagenes: [JPEG] }));
  assert.deepEqual(importa(paquete([r], '2026-12-30T04:00:00Z'), []), { nuevos: [r], repetidos: 0, malos: 0 });
});

test('importar no pisa: lo igual no se repite y lo distinto con el mismo número entra con otro', () => {
  const mio = limpia(reporte()), suyo = reporte({ titulo: 'Otro problema' });
  const out = importa(paquete([reporte(), suyo, reporte({ id: OTRO, categoria: 'x' })], ''), [mio], () => NUEVO);
  assert.deepEqual([out.nuevos.map((r) => [r.id, r.titulo]), out.repetidos, out.malos], [[[NUEVO, 'Otro problema']], 1, 1]);
  assert.equal(mio.titulo, 'El aviso dice naranja');
  // El mismo archivo otra vez: el que entró con otro número tampoco se repite.
  assert.equal(importa(paquete([suyo], ''), [mio, ...out.nuevos]).nuevos.length, 0);
});

test('un archivo que no es de reportes se rechaza entero, con el motivo', () => {
  assert.throws(() => importa('{"schema":', []), /no se puede leer/);
  assert.throws(() => importa('{"schema":"pyarcana.qa.v1","issues":[]}', []), /no es de reportes/);
  assert.throws(() => importa('null', []), /no es de reportes/);
  assert.throws(() => importa(paquete(Array(201).fill(reporte()), ''), []), /más de 200/);
});

test('el modo de pruebas se enciende con el enlace, se recuerda y se apaga', () => {
  const m = new Map(), guarda = (k, v) => { if (v === undefined) return m.get(k) ?? null; if (v === null) m.delete(k); else m.set(k, v); return true; };
  assert.equal(leePruebas('', guarda), false);
  assert.equal(leePruebas('?pruebas=1', guarda), true);
  assert.equal(leePruebas('?sitio=B', guarda), true);
  assert.equal(leePruebas('?pruebas=0', guarda), false);
  assert.equal(leePruebas('', guarda), false);
  assert.equal(leePruebas('?pruebas=1', (k, v) => (v === undefined ? null : false)), true, 'sin poder guardar vale para esta página');
});

test('el atajo no le quita la «@» a un teclado alemán', () => {
  const e = (mas) => ({ key: 'q', code: 'KeyQ', ctrlKey: true, altKey: true, metaKey: false, ...mas });
  assert.ok(esAtajo(e({}), false));
  assert.ok(!esAtajo(e({ key: '@' }), false));
  assert.ok(esAtajo(e({ key: 'œ' }), true));
  assert.ok(!esAtajo(e({ key: 'œ', ctrlKey: false, metaKey: true }), true), 'en Mac cierra el navegador');
  assert.ok(!esAtajo(e({ metaKey: true }), true));
  assert.ok(!esAtajo(e({ altKey: false }), false));
  assert.ok(!esAtajo(e({ repeat: true }), false));
});

test('todo archivo que se exporta se puede importar: ni 201 reportes ni más de 30 MB en uno', () => {
  const ids = (n) => Array.from({ length: n }, (_, i) => `${String(i).padStart(8, '0')}-0000-4000-8000-000000000000`);
  const grande = Buffer.alloc(307200); grande.set([0xff, 0xd8, 0xff]);
  const url = `data:image/jpeg;base64,${grande.toString('base64')}`; // 409 623 letras: dos por reporte, unos 38 en 30 MB
  for (const [l, minimo] of [[ids(201).map((id) => reporte({ id, titulo: `ñ ${id}` })), 2], [ids(80).map((id) => reporte({ id, titulo: id, imagenes: [url, url] })), 3], [ids(200).map((id) => reporte({ id })), 1]]) {
    const p = partes(l);
    assert.equal(p.length, minimo);
    assert.deepEqual(p.flat().map((r) => r.id), l.map((r) => r.id));
    for (const x of p) {
      const archivo = paquete(x, '2026-12-30T04:00:00.000Z');
      assert.ok(Buffer.byteLength(archivo) <= 31457280);
      assert.equal(importa(archivo, []).malos, 0);
    }
  }
  assert.deepEqual(partes([]), []);
});
