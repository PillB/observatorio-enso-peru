// Pruebas de la propuesta de datos sanitarios. Las páginas de la Contraloría y la SUSALUD son reales, del 28 de diciembre de 2026.
// Las del CDC tienen su forma y cifras inventadas; los valores esperados se leyeron en ellas, no con este código.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PROPOSALS } from '../build.mjs';
import { muestra, pagina, salaFalsa } from './fake-salud.mjs';

const require = createRequire(import.meta.url);
const fuente = (n) => readFileSync(new URL(`../lib/${n}.js`, import.meta.url), 'utf8').split('// @export')[0];
// En n8n las bibliotecas van juntas en un nodo: aquí también.
const S = new Function(`${['salud-tablas', 'salud-sala', 'salud-lectura', 'salud-tapar', 'salud-incidentes', 'salud-armar'].map(fuente).join('\n')}
return { conLimite, COLUMNAS, INDICES, OTROS_UBIGEOS, leerPais, leerDepartamento, corteDe, anioDe, valoresDe, leerCsv, escribirCsv, indiceUbigeo, ubigeoDe, leerIndice, tarjetas, unirIncidentes, leerPublicado, yaPublicado, comprobarRetroceso, tablasDe, tapar, armar };`)();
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
/** Las tablas antes de tapar nada: con ellas se comprueba lo que se lee. */
const enteras = (l) => S.tablasDe(l.pais.paises, l.departamentos, S.indiceUbigeo(GEO));
const publicadoDe = (r) => ({ nueva: false, parents: ['c'], base: { base_tree: 't' }, lista: r.cuerpo.tree.map((f) => ({ path: f.path, sha: `sha-${f.path}` })), textos: Object.fromEntries(r.cuerpo.tree.map((f) => [f.path, f.content])) });

test('datos sanitarios: los acumulados son los de la sala', async () => {
  const l = await lectura();
  const t = enteras(l);
  const de = (e, d) => t.cdc_departamento.find((f) => f.enfermedad === e && f.departamento === d);
  const { confirmados, probables, casos, hospitalizados, fallecidos_atribuidos: atribuidos, fallecidos_en_investigacion: investigacion, fallecidos_total: total, ubigeo, anio_epidemiologico: anio } = de('dengue', 'TUMBES');
  assert.deepEqual([confirmados, probables, casos, hospitalizados, atribuidos, investigacion, total, ubigeo, anio], [2353, 2819, 5172, undefined, 9, 10, 19, '24', '2026']);
  assert.equal(de('dengue', 'NACIONAL').casos, 5172 + 4344, 'el país es la suma de sus departamentos');
  assert.equal(de('leptospirosis', 'MADRE DE DIOS').hospitalizados, 47);
  const r = armar(l);
  assert.equal(filas(r, 'cdc_departamento').length, 6);
  assert.equal(r.estado.resultado, 'completo');
});

const PERSONAS = ['confirmados', 'probables', 'casos', 'hospitalizados', 'fallecidos', 'fallecidos_atribuidos', 'fallecidos_en_investigacion', 'fallecidos_total', 'valor', 'total', 'esperado'];
const cdcDe = (r) => Object.fromEntries(Object.keys(S.COLUMNAS).map((t) => [t, filas(r, t)]));

test('datos sanitarios: ningún archivo da un conteo de 1 a 4 personas, y lo tapado se distingue de lo que falta', async () => {
  const l = await lectura();
  const r = armar(l);
  const completas = enteras(l);
  const publicadas = cdcDe(r);
  let tapadas = 0;
  for (const [t, suyas] of Object.entries(publicadas)) {
    assert.equal(suyas.length, completas[t].length, t);
    suyas.forEach((f, i) => {
      for (const c of PERSONAS.filter((x) => x in f)) {
        const antes = completas[t][i][c];
        const donde = `${t}, fila ${i}, ${c}`;
        const dice = f.suprimido.split(';').includes(c);
        tapadas += dice;
        assert.ok(!(Number(f[c]) >= 1 && Number(f[c]) <= 4), donde);
        if (antes >= 1 && antes <= 4) assert.ok(dice, `${donde}: era de 1 a 4`);
        if (antes === 0 || antes === undefined || antes === null) assert.ok(!dice, `${donde}: un cero o un «sin dato» no se tapa`);
        assert.equal(f[c], dice ? '' : String(antes ?? ''), donde);
      }
    });
  }
  assert.ok(tapadas > 0 && publicadas.cdc_distrito.some((f) => f.fallecidos === '0'));
  assert.deepEqual(S.leerCsv(archivo(r, 'cdc_departamento_historico.csv'), S.COLUMNAS.cdc_departamento, 'h').filter((f) => /^[1-4]$/.test(f.fallecidos_total)), []);
  for (const e of ['dengue', 'leptospirosis']) {
    const pais = publicadas.cdc_departamento.find((f) => f.enfermedad === e && f.departamento === 'NACIONAL');
    assert.deepEqual(r.estado.cdc.totales[e], { casos: pais.casos === '' ? null : Number(pais.casos), fallecidos: pais.fallecidos_total === '' ? null : Number(pais.fallecidos_total) });
  }
});

const CAMPOS = { casos: 'casos t', confirmados: 'casos c', probables: 'casos p', hospitalizados: 'hospitalizados t', fallecidos: 'fallecidos t', fallecidos_atribuidos: 'fallecidos c', fallecidos_en_investigacion: 'fallecidos p', fallecidos_total: 'fallecidos t' };
/** Qué columna de cada fila cuenta qué: ``[columna, «medida parte#dimensión#categoría»]``. */
function cuentaDe(t, f) {
  if (t.endsWith('semana')) return [['valor', `${f.medida} t#Semana#${f.semana}`]];
  if (t.endsWith('edad_sexo')) return [['confirmados', 'c'], ['probables', 'p'], ['total', 't']].map(([c, x]) => [c, `${f.medida} ${x}#${f.dimension}#${f.categoria}`]);
  if (t.endsWith('cobertura')) return [['esperado', `${f.medida} t`]];
  return Object.entries(CAMPOS).filter(([c]) => c in f);
}
/** Cada cifra publicada, con null en las tapadas. */
function celdasDe(tablas) {
  const celdas = new Map();
  for (const [t, f] of Object.entries(tablas).flatMap(([n, suyas]) => suyas.map((x) => [n, x]))) {
    const lugar = [f.enfermedad, f.departamento, f.provincia, f.distrito].filter(Boolean).join('/');
    const tapadas = f.suprimido.split(';');
    for (const [c, que] of cuentaDe(t, f).filter(([x]) => f[x] !== '' || tapadas.includes(x))) celdas.set(`${lugar}#${que}`, f[c] === '' ? null : Number(f[c]));
  }
  return celdas;
}
/** Los totales de los que una cifra es parte. */
function totalesDe(clave) {
  const [lugar, que, dimension, categoria] = clave.split('#');
  const corte = dimension ? `#${dimension}#${categoria}` : '';
  const arriba = lugar.split('/').length === 2 ? `${lugar.split('/')[0]}/NACIONAL` : lugar.replace(/\/[^/]+$/, '');
  return [[dimension, `${lugar}#${que}`, dimension], [!que.endsWith('t'), `${lugar}#${que.slice(0, -1)}t${corte}`, 'partes'], [!lugar.endsWith('/NACIONAL'), `${arriba}#${que}${corte}`, 'lugares']]
    .filter(([hay]) => hay).map(([, total, tipo]) => [total, tipo]);
}
/** Una ecuación por suma: las incógnitas a un lado y lo que se ve al otro. */
function ecuacionesDe(celdas) {
  const grupos = new Map();
  const vistas = new Set(celdas.keys());
  for (const clave of vistas) {
    for (const [total, tipo] of totalesDe(clave)) {
      const k = `${total}@${tipo}`;
      grupos.set(k, (grupos.get(k) ?? new Set([total])).add(clave));
      vistas.add(total); // un total que no se publica también se recorre
    }
  }
  return [...grupos.values()].map(([...claves]) => {
    const signo = (k) => (k === claves[0] ? -1 : 1);
    const falta = (k) => (celdas.get(k) ?? null) === null;
    return { f: new Map(claves.filter(falta).map((k) => [k, signo(k)])), visto: claves.filter((k) => !falta(k)).reduce((a, k) => a - signo(k) * celdas.get(k), 0) };
  });
}
/** Lo que haría alguien con los CSV y papel: cada suma que cruza las tablas, con lo tapado como incógnita. Devuelve lo que logra despejar. */
function deducidas(tablas) {
  const celdas = celdasDe(tablas);
  const ecuaciones = ecuacionesDe(celdas);
  return { tapadas: [...celdas.values()].filter((v) => v === null).length, porSumas: porSumas(ecuaciones).filter((k) => celdas.has(k)), porCotas: porCotas(ecuaciones, celdas).filter((k) => celdas.has(k)) };
}

const P = 1000003;
const IGUAL = '='; // la cifra del otro lado; si falta, es cero
const mod = (x) => ((x % P) + P) % P;
const potencia = (b, e) => (e === 0 ? 1 : (potencia((b * b) % P, Math.floor(e / 2)) * (e % 2 ? b : 1)) % P);
function quitar(de, con, k) {
  const c = de.get(k);
  for (const [x, v] of con) {
    const n = mod((de.get(x) ?? 0) - c * v);
    if (n) de.set(x, n); else de.delete(x);
  }
}
/** Gauss-Jordan con restos: está despejada la incógnita que queda sola en su fila. */
function porSumas(ecuaciones) {
  const pivotes = new Map();
  for (const { f, visto } of ecuaciones) {
    const fila = new Map([...f, [IGUAL, visto]].map(([k, v]) => [k, mod(v)]).filter(([, v]) => v));
    for (const k of [...fila.keys()].filter((x) => pivotes.has(x))) quitar(fila, pivotes.get(k), k);
    const primera = [...fila].find(([x]) => x !== IGUAL);
    if (!primera) continue;
    const [k, v] = primera;
    for (const [x, y] of fila) fila.set(x, (y * potencia(v, P - 2)) % P);
    for (const otra of [...pivotes.values()].filter((o) => o.has(k))) quitar(otra, fila, k);
    pivotes.set(k, fila);
  }
  return [...pivotes].filter(([, f]) => f.size === (f.has(IGUAL) ? 2 : 1)).map(([k]) => k);
}
/** Y por cotas: lo tapado vale 1 o más, así que 5 repartido en cinco tapadas las dice todas. */
function porCotas(ecuaciones, celdas) {
  const cotas = new Map(ecuaciones.flatMap(({ f }) => [...f.keys()].map((k) => [k, [celdas.has(k) ? 1 : 0, Infinity]])));
  const con = (signo, [a, b]) => (signo > 0 ? [a, b] : [-b, -a]);
  const acotar = (f, visto, k) => {
    const otras = [...f].filter(([x]) => x !== k).map(([x, s]) => con(s, cotas.get(x)));
    const [a, b] = con(f.get(k), [visto - otras.reduce((n, o) => n + o[1], 0), visto - otras.reduce((n, o) => n + o[0], 0)]);
    const [x, y] = cotas.get(k);
    cotas.set(k, [Math.max(a, x), Math.min(b, y)]);
    return a > x || b < y;
  };
  const vuelta = () => ecuaciones.flatMap(({ f, visto }) => [...f.keys()].map((k) => acotar(f, visto, k))).some(Boolean);
  while (vuelta());
  return [...cotas].filter(([, [a, b]]) => a === b).map(([k]) => k);
}

test('datos sanitarios: lo tapado no se saca restando, ni cruzando dos tablas', async () => {
  const l = await lectura();
  const publicadas = cdcDe(armar(l));
  const d = deducidas(publicadas);
  assert.ok(d.tapadas > 100);
  assert.deepEqual([d.porSumas, d.porCotas], [[], []]);
  // La misma cuenta sí encuentra cifras si solo se borra lo de 1 a 4: no es que no sepa buscar.
  const soloChicas = Object.fromEntries(Object.entries(enteras(l)).map(([t, suyas]) => [t, suyas.map((f) => {
    const chicas = PERSONAS.filter((c) => f[c] >= 1 && f[c] <= 4);
    return { ...Object.fromEntries(S.COLUMNAS[t].map((c) => [c, chicas.includes(c) ? '' : String(f[c] ?? '')])), suprimido: chicas.join(';') };
  })]));
  assert.ok(deducidas(soloChicas).porSumas.length > 0 && deducidas(soloChicas).porCotas.length > 0);
});

test('datos sanitarios: el orden de las filas no dice qué lugar tiene más casos', async () => {
  const lugar = (f) => [f.enfermedad, f.departamento === 'NACIONAL' ? '~' : f.departamento, f.provincia ?? '', f.distrito ?? ''].join('|');
  const publicadas = cdcDe(armar(await lectura()));
  for (const [t, suyas] of Object.entries(publicadas)) {
    const lugares = [...new Set(suyas.map(lugar))];
    assert.deepEqual(lugares, [...lugares].sort(), t);
    assert.equal(suyas.filter((f, i) => i && lugar(f) !== lugar(suyas[i - 1])).length, lugares.length - 1, `${t}: cada lugar va junto`);
  }
});

test('datos sanitarios: la foto del 28 de diciembre cumple lo mismo, también en las camas', () => {
  const carpeta = new URL('../../data/tablero/sanitario-2026-12-28/', import.meta.url);
  const leer = (n, columnas) => { const t = readFileSync(new URL(n, carpeta), 'utf8'); return S.leerCsv(t, columnas ?? t.split('\n')[0].split(','), n); };
  const cdc = Object.fromEntries(Object.entries(S.COLUMNAS).map(([t, c]) => [t, leer(`${t}.csv`, c)]));
  const chico = (v) => /^[1-4]\b(?![.,])/.test(v);
  for (const [t, suyas] of Object.entries(cdc)) assert.equal(suyas.filter((f) => PERSONAS.some((c) => chico(f[c] ?? ''))).length, 0, t);
  for (const e of ['dengue', 'leptospirosis']) {
    const d = deducidas(Object.fromEntries(Object.entries(cdc).map(([t, suyas]) => [t, suyas.filter((f) => f.enfermedad === e)])));
    assert.deepEqual([d.porSumas, d.porCotas], [[], []], e);
  }
  const CAMAS = ['total_ocupadas', 'hospitalizacion', 'uci', 'ucin', 'emergencia', 'uviclin', 'internamiento'];
  const camas = leer('camas_dengue.csv');
  assert.deepEqual(camas.map((f) => f.disa), camas.map((f) => f.disa).sort(), 'el orden tampoco delata');
  assert.ok(camas.every((f) => !CAMAS.some((c) => chico(f[c]))));
  assert.ok(camas.every((f) => f.suprimido.split(';').filter(Boolean).length !== 1), 'una sola celda tapada en una fila que suma se saca restando');
  assert.ok(leer('camas_disponibilidad_departamento.csv').every((f) => !chico(f.ocupadas_dengue) && (f.servicio !== 'uci' || (f.ocupadas_dengue === '') === (f.ocupadas_fuente === ''))));
  const deDengue = (f) => f.servicio === 'RESUMEN' || f.indicador === 'CAMAS OCUPADAS DENGUE' || /^ATEN/.test(f.indicador);
  assert.deepEqual(leer('camas_matrices_disa.csv').filter((f) => deDengue(f) && chico(f.valor_fuente)), []);
});

test('datos sanitarios: si falta una tabla, lo que se deduce por diferencia también se tapa', () => {
  const fila = (provincia, casos) => ({ enfermedad: 'dengue', departamento: 'TUMBES', provincia, casos });
  const vacias = Object.fromEntries(Object.keys(S.COLUMNAS).map((t) => [t, []]));
  const sem = (provincia, semana, valor) => ({ enfermedad: 'dengue', departamento: 'TUMBES', provincia, medida: 'casos', semana, valor });
  const t = S.tapar({ ...vacias, cdc_provincia: [fila('A', 30), fila('B', 3), fila('C', 20)], cdc_provincia_semana: [sem('A', 1, 10), sem('A', 2, 20)], cdc_semana: [sem(undefined, 1, 40), sem(undefined, 2, 13)] });
  assert.deepEqual(t.cdc_provincia.map((f) => f.suprimido), ['', 'casos', 'casos'], 'B es chica y C, la siguiente');
  const [uno] = S.tapar({ ...vacias, cdc_departamento: [{ enfermedad: 'dengue', departamento: 'NACIONAL', confirmados: 0, probables: 4, casos: 4 }] }).cdc_departamento;
  assert.deepEqual([uno.confirmados, uno.probables, uno.casos, uno.suprimido.split(';').sort()], [0, '', '', ['casos', 'probables']]);
});

test('datos sanitarios: semanas, edades y sexo suman el acumulado en cada provincia', async () => {
  const l = await lectura();
  const t = enteras(l);
  const suma = (tabla, si) => t[tabla].filter(si).reduce((a, f) => a + (f.valor ?? f.total), 0);
  for (const p of t.cdc_provincia.filter((x) => x.casos > 0)) {
    const suya = (f) => f.enfermedad === p.enfermedad && f.provincia === p.provincia && f.medida === 'casos';
    assert.equal(suma('cdc_provincia_semana', suya), p.casos, p.provincia);
    for (const d of ['Curso de vida', 'Sexo']) assert.equal(suma('cdc_provincia_edad_sexo', (f) => suya(f) && f.dimension === d), p.casos, `${p.provincia}, ${d}`);
  }
  for (const f of t.cdc_provincia_edad_sexo) assert.equal(f.confirmados + f.probables, f.total, `${f.provincia}, ${f.medida}, ${f.categoria}`);
  assert.ok(t.cdc_provincia_cobertura.every((f) => f.estado === 'validado'));
  assert.ok(!t.cdc_semana.some((f) => f.enfermedad === 'dengue' && f.medida === 'hospitalizados'), 'la sala no publica los de dengue');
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
  await assert.rejects(S.leerPais(mala.pedir, 'dengue', '2026-12-28'), /sus provincias no suman/);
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
  const leida = await lectura(sala);
  const mal = armar(leida);
  const faltan = enteras(leida).cdc_provincia_cobertura.filter((f) => f.estado === 'sin_archivo');
  assert.ok(faltan.some((f) => f.provincia === 'TUMBES' && f.medida === 'casos' && f.formato === 'sem'));
  assert.equal(mal.estado.resultado, 'con_fallas');
  assert.equal(S.yaPublicado(mal.estado.cdc, bien.estado.cdc.corte), false, 'la corrida siguiente lo vuelve a pedir');
  assert.equal(S.yaPublicado(bien.estado.cdc, bien.estado.cdc.corte), true);
  assert.equal(S.yaPublicado(bien.estado.cdc, { ...bien.estado.cdc.corte, dengue: '2026-12-29' }), false);
});

test('datos sanitarios: un corte leído a medias no se publica, y el siguiente sale entero', async () => {
  const antes = publicadoDe(armar(await lectura()));
  const sala = salaFalsa();
  for (const e of ['dengue', 'leptospirosis']) sala.datos[e].corte = '2026-12-29';
  const nuevo = { dengue: '2026-12-29', leptospirosis: '2026-12-29' };
  sala.cae = (lugar, e) => e === 'dengue' && lugar === 'TUMBES - ZARUMILLA';
  const medias = await lectura(sala);
  const delCdc = (r) => r.cuerpo.tree.map((f) => f.path).filter((f) => f.startsWith('cdc_') || f.startsWith('cierre-'));
  for (const publicado of [antes, VACIA]) {
    const r = armar(medias, { publicado });
    // Ni una parte: con otro tapado del mismo corte, los dos commits juntos dejarían despejar cifras.
    assert.deepEqual([delCdc(r), r.estado.cdc.resultado, r.estado.cdc.pendiente.corte], [[], 'incompleto', nuevo]);
    assert.equal(S.yaPublicado(r.estado.cdc, nuevo), false);
    assert.match(r.estado.fallas.join(), /no se publica hasta leerlo entero/);
  }
  const r = armar(medias, { publicado: antes });
  assert.equal(r.estado.cdc.corte.dengue, '2026-12-28', 'el estado sigue diciendo lo que hay en la rama');
  const estado = { ...antes, textos: { ...antes.textos, 'estado.json': archivo(r, 'estado.json') } };
  sala.cae = () => false;
  const completa = armar(await lectura(sala), { publicado: estado });
  assert.equal(delCdc(completa).length, 9);
  assert.deepEqual([completa.estado.cdc.corte, completa.estado.cdc.corte_detalle, completa.estado.cdc.pendiente, completa.estado.fallas], [nuevo, nuevo, undefined, []]);
});

test('datos sanitarios: un distrito que no está en la lista del INEI se avisa', async () => {
  const sala = salaFalsa();
  const d = sala.datos.dengue.lugares['Perú'].values['tab-tbl_dis'].x.tag.attribs.data;
  d.Distrito[0] = 'DISTRITO NUEVO';
  const r = armar(await lectura(sala));
  assert.deepEqual(r.estado.fallas, ['CDC: 1 distritos sin ubigeo, por un nombre nuevo o cambiado: MADRE DE DIOS / MANU / DISTRITO NUEVO']);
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
  assert.equal(r.estado.cdc.pendiente.departamentos.length, 4);
  assert.equal(archivo(r, 'cdc_provincia_semana.csv'), undefined);
  assert.match(r.estado.fallas.join(), /la próxima corrida lo vuelve a pedir/);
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
    await assert.rejects(S.leerPais(sala.pedir, 'leptospirosis', '2026-12-28'), new RegExp(`sus provincias no suman los ${c.toLowerCase()}`));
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
  // Hoy hay 9516. El 90 % de 10573 es 9515,7 y el de 10574, 9516,6.
  S.comprobarRetroceso(previo(null), l.pais.paises);
  S.comprobarRetroceso(previo(10573), l.pais.paises);
  assert.throws(() => S.comprobarRetroceso(previo(10574), l.pais.paises), /parece incompleta/);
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
