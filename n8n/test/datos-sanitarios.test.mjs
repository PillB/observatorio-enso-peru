// Pruebas de la propuesta de datos sanitarios. Las respuestas del CDC, la Contraloría y la SUSALUD son reales, del 28 de diciembre
// de 2026; los valores esperados se leyeron en ellas o en los Excel de la misma sala, no con este código.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PROPOSALS } from '../build.mjs';
import { muestra, pagina, salaFalsa } from './fake-salud.mjs';

const require = createRequire(import.meta.url);
const fuente = (n) => readFileSync(new URL(`../lib/${n}.js`, import.meta.url), 'utf8').split('// @export')[0];
// En n8n las bibliotecas van juntas en un nodo: aquí también.
const S = new Function(`${['salud-tablas', 'salud-sala', 'salud-lectura', 'salud-incidentes', 'salud-armar'].map(fuente).join('\n')}
return { conLimite, COLUMNAS, INDICES, OTROS_UBIGEOS, leerPais, leerDepartamento, corteDe, anioDe, valoresDe, leerCsv, escribirCsv, indiceUbigeo, ubigeoDe, leerIndice, tarjetas, unirIncidentes, leerPublicado, yaPublicado, comprobarRetroceso, armar };`)();
const GEO = require('../lib/cortes-ubigeo.json');
const AHORA = Date.parse('2026-12-28T21:40:00-05:00');
const LEEME = readFileSync(new URL('../nodes/salud-leeme.md', import.meta.url), 'utf8');
const VACIA = { nueva: true, parents: [], base: {}, lista: [], textos: {} };
const NADA = [{ statusCode: 200, data: pagina('contraloria.html') }, { statusCode: 200, data: pagina('susalud.html') }];
const flujo = PROPOSALS['datos-sanitarios/enso-n8n-datos-sanitarios.json'];
const cadenaDelFlujo = JSON.stringify(flujo);
const cfgDe = Object.fromEntries(flujo.nodes.find((n) => n.name === 'Configuración').parameters.assignments.assignments.map((x) => [x.name, x.value]));

async function lectura(sala = salaFalsa(), opciones, hasta = Infinity) {
  const paises = [];
  for (const e of ['dengue', 'leptospirosis']) paises.push(await S.leerPais(sala.pedir, e, sala.datos[e].corte));
  const departamentos = [];
  for (const p of paises) {
    for (const fila of p.departamento.filter((d) => d.departamento !== 'NACIONAL')) departamentos.push(await S.leerDepartamento(sala.pedir, { enfermedad: p.enfermedad, corte: p.corte, hasta, fila, provincias: p.provincia.filter((x) => x.departamento === fila.departamento) }, opciones));
  }
  return { pais: { paises }, departamentos };
}
const armar = (l, extra = {}) => S.armar({ ...l, respuestas: NADA, publicado: VACIA, indice: S.indiceUbigeo(GEO), ahora: AHORA, leeme: LEEME, ...extra });
const archivo = (r, n) => r.cuerpo.tree.find((f) => f.path === n)?.content;
const filas = (r, t) => S.leerCsv(archivo(r, `${t}.csv`), S.COLUMNAS[t], t);
const publicadoDe = (r) => ({ nueva: false, parents: ['c'], base: { base_tree: 't' }, lista: r.cuerpo.tree.map((f) => ({ path: f.path, sha: `sha-${f.path}` })), textos: Object.fromEntries(r.cuerpo.tree.map((f) => [f.path, f.content])) });

test('datos sanitarios: los acumulados son los de los Excel del CDC del mismo corte', async () => {
  const r = armar(await lectura());
  const de = (e, d) => filas(r, 'cdc_departamento').find((f) => f.enfermedad === e && f.departamento === d);
  const t = de('dengue', 'TUMBES');
  assert.deepEqual([t.confirmados, t.probables, t.casos, t.hospitalizados, t.fallecidos_atribuidos, t.fallecidos_en_investigacion, t.fallecidos_total, t.ubigeo, t.anio_epidemiologico], ['2772', '2120', '4892', '', '1', '4', '5', '24', '2026']);
  assert.equal(de('dengue', 'NACIONAL').casos, String(4892 + 4402), 'el país es la suma de sus departamentos');
  assert.equal(de('leptospirosis', 'MADRE DE DIOS').hospitalizados, '35');
  assert.equal(filas(r, 'cdc_departamento').length, 6);
  assert.equal(r.estado.resultado, 'completo');
});

test('datos sanitarios: los conteos de 1 a 4 personas salen como los publica el CDC', async () => {
  const r = armar(await lectura());
  const chicos = filas(r, 'cdc_provincia').filter((f) => Number(f.fallecidos) >= 1 && Number(f.fallecidos) <= 4);
  assert.ok(chicos.length > 0);
  const cuenta = (d) => filas(r, 'cdc_provincia').filter((f) => f.enfermedad === 'dengue' && f.departamento === d).reduce((a, f) => a + Number(f.fallecidos), 0);
  assert.deepEqual([cuenta('TUMBES'), cuenta('MADRE DE DIOS')], [5, 15]);
  const edades = filas(r, 'cdc_provincia_edad_sexo');
  assert.ok(edades.some((f) => Number(f.probables) >= 1 && Number(f.probables) <= 4));
  for (const f of edades) assert.equal(Number(f.confirmados) + Number(f.probables), Number(f.total), `${f.provincia}, ${f.medida}, ${f.categoria}`);
});

test('datos sanitarios: semanas, edades y sexo suman el acumulado en cada provincia', async () => {
  const r = armar(await lectura());
  const suma = (t, si) => filas(r, t).filter(si).reduce((a, f) => a + Number(f.valor ?? f.total), 0);
  for (const p of filas(r, 'cdc_provincia').filter((x) => Number(x.casos) > 0)) {
    const suya = (f) => f.enfermedad === p.enfermedad && f.provincia === p.provincia && f.medida === 'casos';
    assert.equal(suma('cdc_provincia_semana', suya), Number(p.casos), p.provincia);
    for (const d of ['Curso de vida', 'Sexo']) assert.equal(suma('cdc_provincia_edad_sexo', (f) => suya(f) && f.dimension === d), Number(p.casos), `${p.provincia}, ${d}`);
  }
  assert.ok(filas(r, 'cdc_provincia_cobertura').every((f) => f.estado === 'validado'));
  assert.ok(!filas(r, 'cdc_semana').some((f) => f.enfermedad === 'dengue' && f.medida === 'hospitalizados'), 'la sala no publica los de dengue');
});

test('datos sanitarios: una provincia que no cuadra se rechaza sola y un país que no cuadra detiene todo', async () => {
  const mala = salaFalsa();
  const tabla = (lugar, t) => mala.datos.dengue.lugares[lugar].values[`tab-${t}`].x.tag.attribs.data;
  tabla('TUMBES - ZARUMILLA', 'tbl_edad_sexo').Total[0] += 1;
  const r = armar(await lectura(mala));
  const rechazadas = filas(r, 'cdc_provincia_cobertura').filter((f) => f.estado !== 'validado');
  assert.deepEqual(rechazadas.map((f) => [f.provincia, f.medida, f.formato, f.estado]), [['ZARUMILLA', 'casos', 'edad', 'rechazado']]);
  assert.ok(!filas(r, 'cdc_provincia_edad_sexo').some((f) => f.enfermedad === 'dengue' && f.provincia === 'ZARUMILLA' && f.medida === 'casos'));
  const semanal = tabla('TUMBES - ZARUMILLA', 'tbl_casos_sem');
  const semana = Object.keys(semanal).find((k) => /^\d+$/.test(k));
  semanal[semana][0] += 1;
  semanal.Total[0] += 1;
  const dos = armar(await lectura(mala));
  assert.deepEqual(filas(dos, 'cdc_provincia_cobertura').filter((f) => f.estado !== 'validado').map((f) => f.formato), ['edad', 'sem'], 'una semana de más se nota aunque la tabla sume su total');
  tabla('Perú', 'tbl_dis')['Casos**'][0] += 1;
  await assert.rejects(S.leerPais(mala.pedir, 'dengue', '2026-12-28'), /sus provincias suman/);
});

test('datos sanitarios: un cambio de la sala falla con su nombre y no se lee como cero', async () => {
  const con = async (cambia) => { const s = salaFalsa(); cambia(s.datos.dengue.lugares['Perú']); return S.leerPais(s.pedir, 'dengue', '2026-12-28'); };
  const datos = (p, t) => p.values[`tab-${t}`].x.tag.attribs.data;
  await assert.rejects(con((p) => { delete datos(p, 'tbl_dep').Probables; }), /falta la columna Probables/);
  await assert.rejects(con((p) => { datos(p, 'tbl_dis')['Casos**'][0] = '<5'; }), /no es un conteo/);
  await assert.rejects(con((p) => { p.values['tab-tit_tbl_dep'] = 'Indicadores de leptospirosis por DIRIS - Perú, 2026*'; }), /se pidió Perú, 2026/);
  assert.deepEqual(S.valoresDe({ errors: { 'tab-x': { message: 'No se presentan defunciones en la selección actual.' }, 'tab-y': { message: 'object not found' } } }), [['x', null]]);
  assert.throws(() => S.corteDe('<p>mantenimiento</p>'), /corte diario/);
});

test('datos sanitarios: si la sesión se cae sigue donde quedó, y lo que no llega queda anotado', async () => {
  let veces = 0;
  const sala = salaFalsa();
  sala.cae = (lugar, e) => e === 'dengue' && lugar === 'TUMBES - TUMBES' && ++veces === 1;
  const bien = armar(await lectura(sala));
  assert.equal(bien.estado.cdc.cobertura.sin_archivo, 0);
  assert.equal(bien.estado.cdc.avisos.length, 1);
  assert.deepEqual(filas(bien, 'cdc_provincia_semana'), filas(armar(await lectura()), 'cdc_provincia_semana'), 'nada se repite ni falta');
  sala.cae = () => false;
  let mitad = 0;
  sala.caeEdad = (lugar, e) => e === 'dengue' && lugar === 'TUMBES - TUMBES' && ++mitad === 1;
  const aMedias = armar(await lectura(sala));
  assert.equal(mitad, 2, 'la provincia que quedó a medias se vuelve a pedir');
  for (const t of ['cdc_provincia_semana', 'cdc_provincia_edad_sexo', 'cdc_provincia_cobertura']) assert.deepEqual(filas(aMedias, t), filas(bien, t), `${t}: ni repetida ni a medias`);
  sala.cae = (lugar, e) => e === 'dengue' && lugar === 'TUMBES - TUMBES';
  const mal = armar(await lectura(sala));
  const faltan = filas(mal, 'cdc_provincia_cobertura').filter((f) => f.estado === 'sin_archivo');
  assert.ok(faltan.some((f) => f.provincia === 'TUMBES' && f.medida === 'casos' && f.formato === 'sem'));
  assert.equal(mal.estado.resultado, 'con_fallas');
  assert.equal(S.yaPublicado(mal.estado.cdc, mal.estado.cdc.corte), false, 'la corrida siguiente lo vuelve a pedir');
  assert.equal(S.yaPublicado(bien.estado.cdc, bien.estado.cdc.corte), true);
  assert.equal(S.yaPublicado(bien.estado.cdc, { ...bien.estado.cdc.corte, dengue: '2026-12-29' }), false);
});

test('datos sanitarios: una lectura a medias no pisa el detalle completo ya publicado', async () => {
  const DETALLE = ['cdc_edad_sexo.csv', 'cdc_provincia_semana.csv', 'cdc_provincia_edad_sexo.csv', 'cdc_provincia_cobertura.csv'];
  const antes = publicadoDe(armar(await lectura()));
  const sala = salaFalsa();
  for (const e of ['dengue', 'leptospirosis']) sala.datos[e].corte = '2026-12-29';
  sala.cae = (lugar, e) => e === 'dengue' && lugar === 'TUMBES - ZARUMILLA';
  const medias = await lectura(sala);
  const r = armar(medias, { publicado: antes });
  assert.deepEqual(DETALLE.filter((f) => archivo(r, f) !== undefined), []);
  assert.equal(filas(r, 'cdc_distrito')[0].fecha_corte, '2026-12-29', 'lo nacional sí avanza');
  assert.deepEqual([r.estado.cdc.corte.dengue, r.estado.cdc.corte_detalle.dengue, S.yaPublicado(r.estado.cdc, r.estado.cdc.corte)], ['2026-12-29', '2026-12-28', false]);
  sala.cae = () => false;
  const completa = armar(await lectura(sala), { publicado: antes });
  assert.deepEqual(DETALLE.filter((f) => archivo(completa, f) !== undefined), DETALLE);
  assert.equal(completa.estado.cdc.corte_detalle.dengue, '2026-12-29');
  assert.deepEqual(DETALLE.filter((f) => archivo(armar(medias), f) !== undefined), DETALLE, 'la primera vez no hay nada que cuidar');
});

test('datos sanitarios: si la sala cambia una tabla de provincia, no se publica vacía y se avisa', async () => {
  const antes = publicadoDe(armar(await lectura()));
  const sala = salaFalsa();
  for (const [lugar, p] of Object.entries(sala.datos.dengue.lugares)) {
    const d = p.values['tab-tbl_casos_sem']?.x?.tag.attribs.data;
    if (lugar.includes(' - ') && d) { d.Lugar = d.Distrito; delete d.Distrito; }
  }
  const r = armar(await lectura(sala), { publicado: antes });
  assert.equal(archivo(r, 'cdc_provincia_semana.csv'), undefined, 'queda la publicada');
  assert.deepEqual([r.estado.resultado, r.estado.cdc.rechazo_masivo], ['con_fallas', ['dengue, sem por provincia']]);
  assert.match(r.estado.fallas.join('\n'), /revisar si la sala cambió/);
  const una = salaFalsa();
  una.datos.dengue.lugares['TUMBES - ZARUMILLA'].values['tab-tbl_edad_sexo'].x.tag.attribs.data.Total[0] += 1;
  const s = armar(await lectura(una), { publicado: antes });
  assert.deepEqual([s.estado.cdc.rechazo_masivo, s.estado.cdc.corte_detalle.dengue, filas(s, 'cdc_provincia_semana').length > 0], [[], '2026-12-28', true]);
  assert.deepEqual(s.estado.fallas, ['CDC: 1 tablas no cuadran y no se publican; el motivo está en la cobertura y en departamentos_rechazados']);
  const luego = armar({ pais: { omitido: true, paises: [] }, departamentos: [] }, { publicado: publicadoDe(s) });
  assert.deepEqual(luego.estado.fallas, [], 'se avisa una vez por corte');
});

test('datos sanitarios: una fila de edades que no suma su total no se publica aunque los totales cuadren', async () => {
  const sala = salaFalsa();
  sala.datos.dengue.lugares['TUMBES - ZARUMILLA'].values['tab-tbl_edad_sexo'].x.tag.attribs.data.Confirmados[0] += 1;
  const r = armar(await lectura(sala));
  const mal = filas(r, 'cdc_provincia_cobertura').filter((f) => f.estado !== 'validado');
  assert.deepEqual(mal.map((f) => [f.provincia, f.formato, f.estado]), [['ZARUMILLA', 'edad', 'rechazado']]);
  assert.match(mal[0].motivo, /no suman su total/);
});

test('datos sanitarios: el nombre de un distrito sale sin la llamada a nota al pie', async () => {
  const sala = salaFalsa();
  const d = sala.datos.dengue.lugares['Perú'].values['tab-tbl_dis'].x.tag.attribs.data;
  const nombre = d.Distrito[0].replace(/\*/g, '');
  d.Distrito[0] = `${nombre}****`;
  const p = await S.leerPais(sala.pedir, 'dengue', '2026-12-28');
  assert.equal(p.distrito[0].distrito, nombre);
});

test('datos sanitarios: pasada la hora límite de la corrida no se pide más, y lo que falta se avisa', async () => {
  const antes = publicadoDe(armar(await lectura()));
  const sala = salaFalsa();
  await S.leerPais(sala.pedir, 'dengue', '2026-12-28');
  await S.leerPais(sala.pedir, 'leptospirosis', '2026-12-28');
  const nacionales = sala.pedidos;
  const l = await lectura(sala, undefined, Date.now() - 1);
  assert.equal(sala.pedidos, nacionales * 2, 'ningún pedido por departamento');
  const r = armar(l, { publicado: antes });
  assert.ok(r.estado.cdc.cobertura.sin_archivo > 0 && r.estado.cdc.cobertura.validado === 0);
  assert.equal(archivo(r, 'cdc_provincia_semana.csv'), undefined);
  assert.match(r.estado.fallas.join(), /la próxima corrida las vuelve a pedir/);
});

test('datos sanitarios: una sala lenta no pasa del tiempo que n8n da a un nodo', async () => {
  const sala = salaFalsa();
  const pais = await S.leerPais(sala.pedir, 'dengue', '2026-12-28');
  let ahora = 0;
  let ultimo = 0;
  const lento = (...a) => { ultimo = ahora; ahora += 25000; return sala.pedir(...a); };
  await assert.rejects(S.leerPais(S.conLimite(lento, 220000, () => ahora), 'dengue', '2026-12-28').then(() => S.leerPais(S.conLimite(lento, 220000, () => ahora), 'dengue', '2026-12-28')), /se acabó el tiempo/);
  assert.ok(ultimo < 220000);
  ahora = 0;
  const fila = pais.departamento.find((d) => d.departamento === 'TUMBES');
  const d = await S.leerDepartamento(lento, { enfermedad: 'dengue', corte: '2026-12-28', hasta: Infinity, fila, provincias: pais.provincia.filter((p) => p.departamento === 'TUMBES') }, { reloj: () => ahora });
  assert.ok(ultimo < 200000, `el último pedido salió a los ${ultimo / 1000} s`);
  assert.ok(d.cobertura.some((c) => c.estado === 'sin_archivo'));
});

test('datos sanitarios: a inicios de año puede no haber fallecidos, y eso no detiene la lectura', async () => {
  const sala = salaFalsa();
  const { values } = sala.datos.dengue.lugares['Perú'];
  const datos = (t) => values[`tab-${t}`].x.tag.attribs.data;
  const cero = (d, columna) => { d[columna] = d[columna].map(() => 0); };
  for (const c of ['Relacionados a dengue', 'En investigación', 'Total de fallecidos']) cero(datos('tbl_dep'), Object.keys(datos('tbl_dep')).find((k) => k.startsWith(c)));
  cero(datos('tbl_dis'), Object.keys(datos('tbl_dis')).find((k) => k.startsWith('Fallecidos')));
  values['tab-tbl_def_sem'] = null;
  const p = await S.leerPais(sala.pedir, 'dengue', '2026-12-28');
  assert.deepEqual([p.departamento.at(-1).fallecidos_total, p.semana.some((f) => f.medida === 'fallecidos'), p.semana.some((f) => f.medida === 'casos')], [0, false, true]);
  values['tab-tbl_casos_sem'] = null;
  await assert.rejects(S.leerPais(sala.pedir, 'dengue', '2026-12-28'), /casos por semana: falta la columna Departamento/);
});

test('datos sanitarios: si las edades de un departamento no cuadran, sus provincias se leen igual', async () => {
  const sala = salaFalsa();
  sala.datos.dengue.lugares.TUMBES.values['tab-tbl_edad_sexo'].x.tag.attribs.data.Total[0] += 1;
  const r = armar(await lectura(sala));
  assert.deepEqual(r.estado.cdc.cobertura, armar(await lectura()).estado.cdc.cobertura);
  assert.equal(r.estado.cdc.departamentos_rechazados.length, 1);
  assert.match(r.estado.cdc.departamentos_rechazados[0], /^dengue, TUMBES, casos: La suma de Curso de vida/);
  const suyas = filas(r, 'cdc_edad_sexo').filter((f) => f.enfermedad === 'dengue' && f.departamento === 'TUMBES');
  assert.deepEqual([...new Set(suyas.map((f) => f.medida))], ['fallecidos']);
  assert.equal(S.yaPublicado(r.estado.cdc, r.estado.cdc.corte), true, 'la fuente no cuadra: volver a pedirla no lo arregla');
});

test('datos sanitarios: los confirmados de los distritos también suman lo del departamento', async () => {
  for (const c of ['Confirmados', 'Probables', 'Hospitalizados']) {
    const sala = salaFalsa();
    const d = sala.datos.leptospirosis.lugares['Perú'].values['tab-tbl_dis'].x.tag.attribs.data;
    d[Object.keys(d).find((k) => k.startsWith(c))][0] += 1;
    await assert.rejects(S.leerPais(sala.pedir, 'leptospirosis', '2026-12-28'), new RegExp(`sus provincias suman \\d+ ${c.toLowerCase()}`));
  }
});

test('datos sanitarios: un error del CDC deja sus archivos como estaban', async () => {
  const antes = publicadoDe(armar(await lectura()));
  const r = armar({ pais: { error: 'la sala respondió HTTP 503', paises: [] }, departamentos: [] }, { publicado: antes });
  assert.deepEqual(r.cuerpo.tree.map((f) => f.path), ['estado.json', 'README.md']);
  assert.deepEqual([r.estado.resultado, r.estado.cdc.resultado, r.estado.cdc.corte.dengue], ['con_fallas', 'error', '2026-12-28']);
  const tarde = armar({ pais: { omitido: true, paises: [] }, departamentos: [] }, { publicado: antes, ahora: Date.parse('2027-01-03T09:40:00-05:00') });
  assert.match(tarde.estado.fallas.join(), /más de 5 días/);
  assert.deepEqual(armar({ pais: { omitido: true, paises: [] }, departamentos: [] }, { publicado: antes, ahora: Date.parse('2027-01-02T09:40:00-05:00') }).estado.fallas, []);
});

test('datos sanitarios: el histórico guarda cada corte una vez y una lectura recortada no pasa', async () => {
  const l = await lectura();
  const primero = armar(l);
  const otra = salaFalsa();
  for (const e of ['dengue', 'leptospirosis']) otra.datos[e].corte = '2026-12-29';
  const l2 = await lectura(otra);
  const segundo = armar(l2, { publicado: publicadoDe(primero) });
  const cortes = (r) => S.leerCsv(archivo(r, 'cdc_departamento_historico.csv'), S.COLUMNAS.cdc_departamento, 'h').map((f) => f.fecha_corte);
  assert.deepEqual([cortes(primero).length, cortes(segundo).length, new Set(cortes(segundo)).size], [6, 12, 2]);
  assert.equal(cortes(armar(l2, { publicado: publicadoDe(segundo) })).length, 12);
  const previo = (casos) => ({ corte: { dengue: '2026-12-27' }, anio: { dengue: '2026' }, totales: { dengue: { casos } } });
  // Hoy hay 9294. El 90 % de 10326 es 9293,4 y el de 10327, 9294,3.
  S.comprobarRetroceso(previo(10326), l.pais.paises);
  assert.throws(() => S.comprobarRetroceso(previo(10327), l.pais.paises), /parece incompleta/);
  assert.throws(() => S.comprobarRetroceso({ ...previo(1), corte: { dengue: '2026-12-29' } }, l.pais.paises), /ya está publicado/);
});

test('datos sanitarios: al cambiar el año, el último corte del anterior queda en su carpeta', async () => {
  const antes = publicadoDe(armar(await lectura()));
  const nueva = salaFalsa();
  for (const e of ['dengue', 'leptospirosis']) nueva.datos[e] = JSON.parse(JSON.stringify(nueva.datos[e]).replaceAll(', 2026', ', 2027').replace('2026-12-28', '2027-01-12'));
  const l = await lectura(nueva);
  const enero = { ahora: Date.parse('2027-01-12T21:40:00-05:00') };
  const cierres = (r) => r.cuerpo.tree.filter((f) => f.path.startsWith('cierre-'));
  assert.equal(cierres(armar(l, { publicado: antes, ...enero })).length, 16);
  // Dengue cambia primero; leptospirosis, después de otro corte de 2026.
  const [dengue27, lepto27] = l.pais.paises;
  const vieja = await lectura();
  const uno = armar({ ...l, pais: { paises: [dengue27, vieja.pais.paises[1]] } }, { publicado: antes, ...enero });
  assert.deepEqual([...new Set(cierres(uno).map((f) => f.path.split('/').slice(0, 2).join('/')))], ['cierre-2026/dengue']);
  assert.equal(cierres(uno).find((f) => f.path === 'cierre-2026/dengue/cdc_semana.csv').sha, 'sha-cdc_semana.csv');
  const dos = armar({ ...l, pais: { paises: [dengue27, lepto27] } }, { publicado: publicadoDe(uno), ...enero });
  assert.deepEqual([...new Set(cierres(dos).map((f) => f.path.split('/').slice(0, 2).join('/')))], ['cierre-2026/leptospirosis']);
  assert.equal(cierres(dos).length, 8);
  assert.deepEqual(cierres(armar(l, { publicado: publicadoDe(dos), ...enero })), []);
  S.comprobarRetroceso({ corte: { dengue: '2026-12-28' }, anio: { dengue: '2026' }, totales: { dengue: { casos: 999999 } } }, l.pais.paises);
  assert.equal(S.anioDe('Casos de dengue según semana epidemiológica - Perú, 2026*', '2027-01-04'), '2026');
  assert.throws(() => S.anioDe('Casos de dengue según semana epidemiológica - Perú, 2026*', '2027-02-01'), /muestra el año 2026/);
});

test('datos sanitarios: el ubigeo separa a los distritos con el mismo nombre y no adivina', () => {
  const indice = S.indiceUbigeo(GEO);
  const u = (departamento, provincia, distrito) => S.ubigeoDe(indice, { departamento, provincia, distrito });
  assert.deepEqual([u('PIURA', 'PIURA'), u('PIURA', 'SULLANA'), u('NACIONAL')], ['2001', '2006', '']);
  assert.deepEqual([u('PIURA', 'MORROPON', 'SALITRAL'), u('PIURA', 'SULLANA', 'SALITRAL')], ['200406', '200608']);
  assert.equal(u('APURIMAC', 'GRAU', 'MARISCAL GAMARRA****'), '030703');
  assert.equal(u('PIURA', 'SULLANA', 'SALITRE'), '');
});

test('datos sanitarios: los incidentes salen por revisar, sin repetirse y sin rodear un bloqueo', () => {
  const [cgr] = S.INDICES;
  assert.ok(!cadenaDelFlujo.toLowerCase().includes('digemid.minsa'), 'su sitio rechaza la lectura automática: no se le pide nada');
  const l = S.leerIndice(cgr, { statusCode: 200, data: pagina('contraloria.html') }, '2026-12-28');
  assert.ok(l.filas.some((f) => /control de fármacos del Hospital Regional de Huacho/.test(f.titulo) && f.categoria === 'abastecimiento_medicinas' && f.fecha_publicacion === '2026-12-21'));
  assert.ok(l.filas.every((f) => f.estado === 'por revisar'));
  assert.ok(!l.filas.some((f) => /socavón/.test(f.titulo)), 'un socavón en la Costa Verde no es de salud');
  assert.deepEqual(S.leerIndice(cgr, { statusCode: 403 }, 'x').estado, 'bloqueada');
  assert.deepEqual(S.leerIndice(cgr, { statusCode: 200, data: 'One moment, please…' }, 'x').estado, 'cambio_de_formato');
  assert.deepEqual(S.leerIndice(cgr, { error: 'timeout' }, 'x').estado, 'caida');
  const aviso = (titulo) => `<li><h3><a href="/institucion/contraloria/noticias/1-x">${titulo}</a></h3><time datetime="2026-12-20"></time>`;
  for (const [titulo, n] of [['Cierre de centros de salud en Piura', 1], ['Establecimientos de salud sin agua potable', 1], ['Puestos de salud con equipos en mal estado', 1], ['Clausuran una clínica', 1],
    ['Hospital de Piura: falta de medicamentos', 1], ['Centro de salud sin medicinas', 1], ['Hospital de Tumbes carece de vacunas e insumos', 1], ['Puesto de salud con stock insuficiente de pruebas rápidas', 1],
    ['Hospital de Piura atiende sin falta de medicamentos', 0], ['Falta de personal en el hospital de Piura', 0], ['Cierre de una carretera en Piura', 0]]) {
    assert.equal(S.leerIndice(cgr, { statusCode: 200, data: aviso(titulo) }, 'x').filas.length, n, titulo);
  }
  const vacio = { pais: { error: 'x', paises: [] }, departamentos: [] };
  const conBloqueo = (respuestas) => armar(vacio, { respuestas }).estado.fallas;
  assert.deepEqual(conBloqueo(NADA), ['CDC: x']);
  assert.deepEqual(conBloqueo([{ statusCode: 403 }, NADA[1]]), ['CDC: x', 'Contraloría: bloqueada, HTTP 403']);
  const revisado = l.filas.map((f) => ({ ...f, estado: 'descartado' }));
  assert.deepEqual(S.unirIncidentes(revisado, l.filas), S.unirIncidentes(revisado, []), 'lo que alguien ya revisó no se pisa');
});

test('datos sanitarios: solo se crea la rama si no existe; un archivo que no se puede leer detiene la corrida', () => {
  assert.equal(S.leerPublicado({ statusCode: 404 }, {}, {}).nueva, true);
  const rama = { statusCode: 200, body: { commit: { sha: 'c', commit: { tree: { sha: 't' } } } } };
  const arbol = { statusCode: 200, body: { tree: [{ path: 'estado.json' }] } };
  assert.throws(() => S.leerPublicado({ statusCode: 500 }, arbol, {}), /500 al leer la rama/);
  assert.throws(() => S.leerPublicado(rama, arbol, { 'estado.json': { statusCode: 502, data: '' } }), /502 al leer estado.json/);
  assert.deepEqual(S.leerPublicado(rama, arbol, { 'otro.csv': { statusCode: 404 } }).textos, {}, 'uno que no está en la lista empieza vacío');
  assert.throws(() => S.leerCsv('a,b\n1,2\n', ['a', 'c'], 'x.csv'), /columnas esperadas/);
});

test('datos sanitarios: el flujo no trae claves ni modelo, escribe en su rama y sin forzar', () => {
  const texto = JSON.stringify(flujo);
  assert.deepEqual([cfgDe.repo, cfgDe.rama], ['PillB/observatorio-enso-peru', 'data-sanitario']);
  assert.ok(!/gh[pousr]_\w{20}|github_pat_|Bearer |AIza/.test(texto));
  assert.ok(!texto.includes('langchain') && !texto.includes('force: true'));
  assert.equal(flujo.active, false);
  const codigos = flujo.nodes.filter((n) => n.type.endsWith('.code'));
  const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor;
  for (const n of codigos) assert.ok(new AsyncFunction('$', '$input', n.parameters.jsCode), n.name);
  for (const t of Object.keys(S.COLUMNAS)) assert.ok(LEEME.includes(`${t}.csv`), t);
});
