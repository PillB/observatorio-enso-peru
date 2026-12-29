// Flujo de n8n de los cortes de agua. Los valores esperados se leyeron a mano en las fichas y en la página de la Sunass
// (26 de diciembre de 2026). En fichas.json los datos del trabajador están reemplazados por datos inventados.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
import L from '../lib/cortes.js';
import A from '../lib/cortes-alertas.js';
import P from '../lib/cortes-pdf.js';
import { cortesAgua as flujo } from '../cortes-agua.mjs';

const BASE = new URL('../', import.meta.url);
const leer = (p) => readFileSync(new URL(p, BASE), 'utf8');
const GEO = JSON.parse(leer('lib/cortes-ubigeo.json'));
const FICHAS = Object.fromEntries(Object.entries(JSON.parse(leer('test/fixtures/cortes-agua/fichas.json')))
  .map(([c, t]) => [c, t.map(([pagina, fuente, x, y, texto]) => ({ pagina, fuente, x, y, texto }))]));
const REGISTRO = leer('test/fixtures/cortes-agua/registro.html');
const DICIEMBRE = { desde: '2026-12-01', hasta: '2026-12-15' };
const filaDe = (codigo) => L.armarFila(L.leerRegistro(REGISTRO, DICIEMBRE).find((r) => r.codigo === codigo), L.leerFicha(FICHAS[codigo], codigo), GEO);

// ---- Lectura ----

test('lee dirección, lugar, razón y conexiones de una ficha', () => {
  const f = filaDe('078838');
  assert.deepEqual([f.ubigeo, f.departamento, f.provincia, f.distrito, f.direccion], ['150132', 'Lima', 'Lima', 'San Juan de Lurigancho', 'RESERVORIO CR-195']);
  assert.deepEqual([f.inicio, f.retorno_previsto, f.tipo, f.conexiones], ['2026-12-05 10:10', '2026-12-05 16:00', 'imprevista', '3241']);
  assert.deepEqual([f.causa, f.motivo, f.causa_origen], ['Bajo nivel de reservorio o baja presión', 'Otros', 'regla']);
});

test('suma las tres áreas de una ficha, también la que cambia de página', () => {
  const f = filaDe('078367'); // Miraflores 1898, Barranco 1229 y Santiago de Surco 4874
  assert.deepEqual([f.conexiones, f.distrito, f.ubigeo], ['8001', 'Miraflores; Barranco; Santiago de Surco', '1501']);
  assert.equal(f.direccion, 'Sector S059B En el cruce de la Av La Merced con Calle Manuel Augusto Olaechea');
});

test('si la ficha trae «-» en la dirección, va la localidad, con la palabra partida unida', () => {
  assert.equal(filaDe('079192').direccion, 'CHACHAPOYAS');
});

test('ningún dato del trabajador sale de la ficha', () => {
  for (const c of Object.keys(FICHAS)) assert.doesNotMatch(JSON.stringify(filaDe(c)), /QUISPE|JUANA|PRUEBA|@|CARGO/i);
});

test('una ficha de otro corte no se acepta', () => assert.throws(() => L.leerFicha(FICHAS['078838'], '078367'), /no es la de este corte/));

test('la descompresión coincide con zlib en bloques fijos, dinámicos y sin comprimir', () => {
  const ruido = Buffer.from(Array.from({ length: 3000 }, (_, i) => (i * 7919 + (i >> 3) * 31) % 256));
  for (const b of [Buffer.from('a'), Buffer.from('Av. Perú 123 '.repeat(4000)), ruido, Buffer.alloc(70000, 7)]) {
    for (const o of [{ level: 0 }, { level: 9 }, { strategy: 4 }]) assert.ok(Buffer.from(P.descomprimir(deflateSync(b, o))).equals(b));
  }
  const cortado = deflateSync(ruido).subarray(0, 900);
  assert.throws(() => P.descomprimir(cortado), /cortada|dañada/);
});

// ---- Registro y pedido ----

test('el registro falla si cambian sus columnas, faltan filas o hay cortes fuera del rango', () => {
  assert.equal(L.leerRegistro(REGISTRO, DICIEMBRE).length, 4);
  assert.throws(() => L.leerRegistro(REGISTRO.replace('>EPS<', '>Empresa<'), DICIEMBRE), /cambió de columnas/);
  assert.throws(() => L.leerRegistro(REGISTRO.replace('de 4 registros', 'de 5 registros'), DICIEMBRE), /dice tener 5 cortes y llegaron 4/);
  assert.throws(() => L.leerRegistro(REGISTRO, { desde: '2026-12-01', hasta: '2026-12-14' }), /fuera del rango/);
});

/** El registro con otras horas en un corte: inicio y las dos previstas, como las escribe la Sunass. */
function conHoras(codigo, ...horas) {
  const tr = REGISTRO.match(/<tr\b[\s\S]*?<\/tr>/g).find((f) => f.includes(codigo));
  const pendientes = [...horas];
  const html = REGISTRO.replace(tr, tr.replace(/\d\d\/\d\d\/\d\d \d\d:\d\d(?!:)/g, () => pendientes.shift()));
  assert.equal(pendientes.length, 0);
  return L.leerRegistro(html, DICIEMBRE).find((f) => f.codigo === codigo);
}

test('una hora de retorno con el mes o el día mal escrito no se publica como un corte de cientos de horas', () => {
  const retorno = (...horas) => conHoras('078838', ...horas).retorno;
  // 079643 y 079661, con el día de inicio dentro del rango de prueba: el error estuvo en una columna y en la otra.
  assert.equal(retorno('05/12/26 11:00', '06/12/26 15:00', '06/01/27 14:00'), '2026-12-06 15:00');
  assert.equal(retorno('05/12/26 05:00', '12/12/26 12:00', '05/12/26 12:00'), '2026-12-05 12:00');
  assert.equal(retorno('05/12/26 09:00', '05/12/26 09:00', '05/12/26 18:00'), '2026-12-05 18:00', 'una hora igual al inicio no cuenta');
  assert.equal(retorno('05/12/26 09:00', '05/11/26 18:00', '05/12/26 17:00'), '2026-12-05 17:00', 'ni una anterior');
  assert.equal(retorno('05/12/26 09:00', '05/12/26 18:00', '05/12/26 17:00'), '2026-12-05 18:00');
  assert.equal(retorno('11/12/26 12:00', '11/01/27 18:00', '11/01/27 18:00'), '2027-01-11 18:00', '079044: un corte de un mes, si las dos horas lo dicen');
  assert.equal(retorno('05/12/26 09:00', '08/12/26 18:00', '05/12/26 18:00'), '2026-12-08 18:00', 'justo tres días no es un error');
  const dudoso = (...horas) => L.armarFila(conHoras('078838', ...horas), L.leerFicha(FICHAS['078838'], '078838'), GEO).horario_dudoso;
  assert.deepEqual([dudoso('05/12/26 09:00', '05/12/26 09:00', '05/12/26 09:00'), dudoso('05/12/26 09:00', '04/12/26 18:00', '04/12/26 17:00'), dudoso('05/12/26 09:00', '05/12/26 18:00', '05/12/26 17:00')], ['si', 'si', 'no']);
});

test('el flujo y el sitio eligen la misma hora de retorno', () => {
  const horas = ['2026-12-05 09:00', '2026-12-05 12:00', '2026-12-05 18:00', '2026-12-08 12:00', '2026-12-08 12:01', '2026-11-05 18:00', '2027-01-05 18:00'];
  const casos = horas.flatMap((a) => horas.map((b) => [a, b]));
  const fuente = leer('../python/enso/tablero/ext_sunass.py');
  const regla = `${/^DISTAN = .*$/m.exec(fuente)[0]}\n${/^def _fin[\s\S]*?\n\n/m.exec(fuente)[0]}`;
  const programa = `import json, sys\nfrom datetime import datetime, timedelta\n${regla}\nh = lambda t: datetime.strptime(t, "%Y-%m-%d %H:%M")\nprint(json.dumps([_fin(h("2026-12-05 09:00"), h(a), h(b)).strftime("%Y-%m-%d %H:%M") for a, b in json.load(sys.stdin)]))`;
  const sitio = JSON.parse(execFileSync('python3', ['-I', '-c', programa], { input: JSON.stringify(casos), encoding: 'utf8' }));
  assert.deepEqual(casos.map((c) => L.retornoDe('2026-12-05 09:00', ...c)), sitio);
});

test('las fechas: 31 días sí, 32 no, y nunca una que no existe', () => {
  assert.deepEqual(L.comprobarPedido('2026-12-16', '2026-12-26').hastaSunass, '26/12/2026');
  assert.ok(L.comprobarPedido('2026-12-01', '2026-12-31'));
  assert.throws(() => L.comprobarPedido('2026-12-01', '2027-01-01'), /32 días/);
  assert.throws(() => L.comprobarPedido('2026-12-16', '2026-12-15'), /posterior/);
  assert.throws(() => L.comprobarPedido('2026-02-30', '2026-03-01'), /debe ser una fecha/);
});

test('solo se piden las fichas nuevas o cambiadas y las que comparten empresa y horario con ellas', () => {
  const filas = L.leerRegistro(REGISTRO, DICIEMBRE);
  const previas = ['079192', '078838', '078367'].map(filaDe).map((f) => ({ ...f, causa_origen: 'ficha' }));
  const pide = (p, f = filas, o = {}) => L.fichasPorLeer(f, p, { modelo: true, revisarDesde: '2026-12-16', ...o }).map((r) => r.codigo).sort();
  assert.deepEqual(pide([]), ['078367', '078838', '079192'], 'el anulado no se pide');
  assert.deepEqual(pide(previas), []);
  assert.deepEqual(pide(previas.map((f) => (f.codigo === '078838' ? { ...f, retorno_previsto: '2026-12-05 15:00' } : f))), ['078838']);
  assert.deepEqual(pide(previas.map((f) => (f.codigo === '078367' ? { ...f, causa_origen: 'pendiente' } : f))), ['078367']);
  const con = (codigo, c) => filas.map((f) => (f.codigo === codigo ? { ...f, ...c } : f));
  assert.deepEqual(pide(previas, con('078838', { motivo: 'ROTURA DE TUBERÍA DE AGUA POTABLE' })), ['078838'], 'motivo corregido');
  assert.deepEqual(pide(previas, con('078838', { empresa: 'OTRA EPS' })), ['078838'], 'empresa corregida');
  assert.deepEqual(pide(previas.map((f) => ({ ...f, empresa: `'=${f.empresa}` })), filas.map((f) => ({ ...f, empresa: `=${f.empresa}` }))), [], 'la marca contra fórmulas del CSV no es un cambio');
  assert.deepEqual(pide(previas.map((f) => ({ ...f, causa_origen: 'pendiente' })), filas, { modelo: false }), [], 'sin modelo no se relee lo pendiente');
  // La ficha puede corregirse sin que cambie el registro: lo reciente se relee. 078838 empezó el día 5.
  const dia = filas.find((f) => f.codigo === '078838').inicio.slice(0, 10);
  assert.deepEqual(pide(previas, filas, { revisarDesde: dia }), filas.filter((f) => f.estado !== 'ANULADO' && f.inicio.slice(0, 10) >= dia).map((f) => f.codigo).sort());
  assert.ok(pide(previas, filas, { revisarDesde: dia }).includes('078838'));
  const gemelo = { ...filas.find((f) => f.codigo === '078838'), codigo: '078839' };
  assert.deepEqual(pide(previas, [...filas, gemelo]), ['078838', '078839']);
});

test('una ficha que falló se vuelve a pedir con su grupo, aunque el registro no haya cambiado', () => {
  const filas = L.leerRegistro(REGISTRO, DICIEMBRE);
  const gemelo = { ...filas.find((f) => f.codigo === '078838'), codigo: '078839' };
  const previas = ['079192', '078838', '078367'].map(filaDe).map((f) => ({ ...f, causa_origen: 'ficha' }));
  const todas = [...previas, { ...previas[1], codigo: '078839' }]; // salieron los dos porque una ficha no abrió
  const pide = (porReleer) => L.fichasPorLeer([...filas, gemelo], todas, { modelo: false, revisarDesde: '2026-12-16', porReleer }).map((r) => r.codigo).sort();
  assert.deepEqual([pide([]), pide(['078838']), pide(['999999'])], [[], ['078838', '078839'], []]);
});

test('el día de revisión se cuenta en hora de Lima', () => {
  assert.equal(L.diaDeRevision(2, Date.parse('2026-12-28T03:00:00Z')), '2026-12-25', 'en Lima todavía es 27');
  assert.equal(L.diaDeRevision(2, Date.parse('2026-12-28T05:00:00Z')), '2026-12-26');
});

test('al releer una ficha se conserva la causa que halló el modelo, salvo que cambie el motivo', () => {
  const nueva = { causa: L.SIN_PRECISAR, causa_origen: 'pendiente', motivo: 'Otros' };
  const previa = { causa: 'Cambio de válvula', causa_origen: 'modelo', motivo: 'Otros' };
  assert.equal(L.conservarCausa(nueva, previa).causa, 'Cambio de válvula');
  assert.equal(L.conservarCausa(nueva, { ...previa, motivo: 'Rotura' }), nueva);
  assert.equal(L.conservarCausa(nueva, { ...previa, causa_origen: 'pendiente' }), nueva);
  assert.equal(L.conservarCausa(nueva, undefined), nueva);
  assert.equal(L.conservarCausa({ ...nueva, causa: 'Rotura', causa_origen: 'ficha' }, previa).causa, 'Rotura', 'lo que ahora dice la ficha manda');
});

// ---- Fichas que faltan ----

/** Corre un nodo Code con las salidas de los nodos anteriores que se le den. */
function correrNodo(archivo, salidas, entrada = [], nombres = [], mas = {}) {
  const $ = (n) => ({ isExecuted: n in salidas, first: () => ({ json: salidas[n] }) });
  const $input = { all: () => entrada.map((json) => ({ json })), first: () => ({ json: entrada[0] }) };
  return new Function('$', '$input', ...nombres, ...Object.keys(mas), leer(`nodes/cortes-${archivo}`))($, $input, ...nombres.map((n) => L[n]), ...Object.values(mas))[0].json;
}

test('los nodos aplican las reglas: juntar conserva la causa hallada y elegir respeta usar_modelo', () => {
  const nombres = ['conservarCausa', 'comprobarCobertura'];
  const previa = { ...filaDe('078367'), causa: 'Cambio de válvula', causa_origen: 'modelo' };
  const leida = { fila: { ...previa, causa: L.SIN_PRECISAR, causa_origen: 'pendiente' } };
  const { filas, pendientes } = correrNodo('juntar-fichas.js', { 'Elegir fichas': { previas: [previa] } }, [leida], nombres);
  assert.deepEqual([filas[0].causa, pendientes], ['Cambio de válvula', 0]);

  const previas = L.escribirCsv(['079192', '078838', '078367'].map((c) => ({ ...filaDe(c), causa_origen: c === '078367' ? 'pendiente' : 'ficha' })));
  const pide = (usar_modelo, revisar_dias = '2', csv = { statusCode: 200, data: previas }, estado = { statusCode: 404 }) => correrNodo('elegir-fichas.js', { 'Configuración': { usar_modelo, revisar_dias },
    'Leer rama': { statusCode: 200, body: { commit: { sha: 'a', commit: { tree: { sha: 'b' } } } } }, 'Leer CSV publicado': csv, 'Leer estado publicado': estado,
    'Comprobar pedido': DICIEMBRE }, [{ data: REGISTRO }], ['leerCsv', 'leerRegistro', 'fichasPorLeer', 'diaDeRevision']);
  assert.deepEqual([pide('si').fichas.map((f) => f.codigo), pide('no').fichas.length, pide('no').commit, pide('no').arbol], [['078367'], 0, 'a', 'b']);
  assert.equal(pide('no', '2', { statusCode: 404 }).previas.length, 0, 'sin archivo todavía, empieza de cero');
  assert.throws(() => pide('no', '2', { statusCode: 503 }), /503 al leer el CSV publicado/);
  // 078838 falló en la corrida anterior; 070001 falló en una que pidió otras fechas y sigue anotada.
  const conEstado = pide('no', '2', undefined, { statusCode: 200, data: JSON.stringify({ por_releer: ['078838', '070001'] }) });
  assert.deepEqual([conEstado.fichas.map((f) => f.codigo), conEstado.reintentos, conEstado.por_releer], [['078838'], ['078838'], ['070001']]);
  assert.throws(() => pide('no', '2', undefined, { statusCode: 503 }), /503 al leer el estado publicado/);
  assert.equal(pide('no', '100000').fichas.length, 3, 'revisar_dias sale de la configuración');
});

test('lo reciente se relee una vez al día, y solo cuenta una corrida que lo haya pedido', () => {
  const [hoy, ayer] = [L.diaDeRevision(0), L.diaDeRevision(1)];
  const deHoy = (html) => html.replaceAll('05/12/26', hoy.slice(2).split('-').reverse().join('/'));
  const conHoy = REGISTRO.match(/<tr\b[\s\S]*?<\/tr>/g).filter((f) => f.includes('078838')).map(deHoy).join('');
  const html = REGISTRO.replace(/<tr\b(?:(?!<\/tr>)[\s\S])*?<td[\s\S]*?<\/tr>/g, '').replace('</table>', `${conHoy}</table>`).replace(/Mostrando .*? registros/, 'Mostrando 1 - 1 de 1 registros');
  const publicadas = L.escribirCsv([{ ...L.armarFila(L.leerRegistro(html, { desde: hoy, hasta: hoy })[0], L.leerFicha(FICHAS['078838'], '078838'), GEO), causa_origen: 'ficha' }]);
  const elegir = (revision, pedido = { desde: L.diaDeRevision(14), hasta: hoy }) => correrNodo('elegir-fichas.js', { 'Configuración': { usar_modelo: 'si', revisar_dias: '2' },
    'Leer rama': { statusCode: 200, body: { commit: { sha: 'a', commit: { tree: { sha: 'b' } } } } }, 'Leer CSV publicado': { statusCode: 200, data: publicadas },
    'Leer estado publicado': { statusCode: 200, data: JSON.stringify({ revision }) }, 'Comprobar pedido': pedido }, [{ data: html }], ['leerCsv', 'leerRegistro', 'fichasPorLeer', 'diaDeRevision']);
  const visto = (...a) => { const p = elegir(...a); return [p.fichas.length, p.revision]; };
  assert.deepEqual([visto(undefined), visto(ayer), visto(hoy)], [[1, hoy], [1, hoy], [0, hoy]]);
  assert.deepEqual(visto(ayer, { desde: hoy, hasta: hoy }), [1, ayer], 'un pedido a mano que no cubre los últimos días no cuenta');
});

test('el estado anota las fichas por releer: las que fallaron ahora y las de otras fechas', () => {
  const fila = corte('1');
  const salidas = { 'Elegir fichas': { previas: [fila], fichas: [1, 2, 3, 4, 5], anterior: '', en_registro: 5, por_releer: ['070001'], revision: '2026-12-28' }, 'Comprobar pedido': DICIEMBRE,
    'Reunir filas': { fallas: [{ codigo: '078838', motivo: 'tiempo agotado' }] } };
  const mas = { conAlertas: (f) => f, GEO: 0, DENSIDAD: 0 };
  const { resumen } = correrNodo('armar-csv.js', salidas, [{ filas: [fila], anulados: [], mismo_corte: [] }], ['comprobarSalida', 'escribirCsv', 'resultadoDe'], mas);
  assert.deepEqual([resumen.por_releer, resumen.revision], [['070001', '078838'], '2026-12-28']);
});

test('una o dos fichas caídas no detienen la corrida; tres o más, si pasan de una de cada cinco, sí', () => {
  const juntar = (bien, mal) => correrNodo('juntar-fichas.js', { 'Elegir fichas': { previas: [] } },
    [...Array(bien).fill({ fila: { codigo: '1', causa_origen: 'ficha' } }), ...Array(mal).fill({ falla: { codigo: '079999', motivo: 'tiempo agotado' } })], ['conservarCausa', 'comprobarCobertura']);
  assert.equal(juntar(9, 1).fallas.length, 1);
  assert.equal(juntar(4, 1).fallas.length, 1, 'justo una de cinco');
  assert.equal(juntar(12, 3).fallas.length, 3, 'tres de quince');
  assert.deepEqual([juntar(0, 1), juntar(0, 2), juntar(1, 2)].map((r) => r.fallas.length), [1, 2, 2], 'con pocas fichas, quedan anotadas y lo demás sale');
  assert.throws(() => juntar(6, 3), /3 de 9 fichas; no se publica nada\. La primera: 079999/);
  assert.throws(() => juntar(0, 8), /8 de 8/);
});

test('una ficha que ya había fallado puede fallar otra vez sin frenar la corrida ni tapar una caída nueva', () => {
  const juntar = (reintentos, ...malas) => correrNodo('juntar-fichas.js', { 'Elegir fichas': { previas: [], reintentos } },
    malas.map((codigo) => ({ falla: { codigo, motivo: 'tiempo agotado' } })), ['conservarCausa', 'comprobarCobertura']);
  assert.deepEqual(juntar(['078838'], '078838').fallas.map((f) => f.codigo), ['078838'], 'es 1 de 1, y el estado se publica');
  assert.throws(() => juntar(['078838'], '078838', '079997', '079998', '079999'), /3 de 3 fichas.*079997/, 'las otras son una caída nueva');
});

test('el estado distingue sin novedades, completo y parcial', () => {
  assert.deepEqual([[false, 0], [true, 0], [true, 1], [false, 1]].map(([cambio, fallidas]) => L.resultadoDe({ cambio, fallidas })), ['sin_novedades', 'completo', 'parcial', 'parcial']);
});

test('el CSV y su estado salen en un solo commit, hijo del que se leyó, y la rama no se fuerza', () => {
  const resumen = { resultado: 'parcial', fichas_pedidas: 10, sin_ficha: [{ codigo: '079999', motivo: 'tiempo agotado' }] };
  const arbol = (cambio) => correrNodo('preparar-arbol.js', { 'Armar CSV': { cambio, csv: 'codigo\n1\n', resumen },
    'Configuración': { archivo: 'c.csv', archivo_estado: 'estado.json' }, 'Elegir fichas': { arbol: 'arbol-leido' } });
  const { cuerpo } = arbol(true);
  assert.deepEqual([cuerpo.base_tree, cuerpo.tree.map((a) => a.path), cuerpo.tree[0].content], ['arbol-leido', ['c.csv', 'estado.json'], 'codigo\n1\n']);
  const sinCambio = arbol(false).cuerpo.tree;
  assert.deepEqual(sinCambio.map((a) => a.path), ['estado.json'], 'sin cambios en el CSV, el estado se guarda igual');
  const escrito = JSON.parse(sinCambio[0].content);
  assert.deepEqual([escrito.resultado, escrito.sin_ficha[0].codigo, escrito.csv_cambio], ['parcial', '079999', false]);

  const salidas = { 'Armar CSV': { mensaje: 'datos' }, 'Elegir fichas': { commit: 'commit-leido' }, 'Preparar árbol': { estado: escrito } };
  assert.deepEqual(correrNodo('preparar-commit.js', salidas, [{ statusCode: 201, body: { sha: 'a1' } }]), { message: 'datos', tree: 'a1', parents: ['commit-leido'] });
  assert.deepEqual(correrNodo('preparar-avance.js', salidas, [{ statusCode: 201, body: { sha: 'c1' } }]), { sha: 'c1', force: false });
  assert.equal(correrNodo('resumen.js', salidas, [{ statusCode: 200, body: { object: { sha: 'c1' } } }]).commit, 'c1');
  for (const [nodoDe, error] of [['preparar-commit.js', /422 al preparar/], ['preparar-avance.js', /422 al crear/], ['resumen.js', /422 al publicar; la rama quedó como estaba/]]) {
    assert.throws(() => correrNodo(nodoDe, salidas, [{ statusCode: 422, body: { message: 'no' } }]), error);
  }
});

// ---- Modelo ----

test('con usar_modelo en «no», ningún texto de las fichas llega al modelo ni al agente', () => {
  const si = flujo.nodes.find((n) => n.name === '¿Causas por aclarar?').parameters.conditions.conditions[0].leftValue;
  const abre = (pendientes, usar_modelo) => new Function('$json', '$', `return ${si.slice(3, -2)}`)({ pendientes }, () => ({ first: () => ({ json: { usar_modelo } }) }));
  assert.deepEqual([abre(3, 'si'), abre(3, 'no'), abre(3, ''), abre(0, 'si')], [true, false, false, false]);
  const entran = (n) => Object.entries(flujo.connections).filter(([, c]) => (c.main || []).flat().some((d) => d.node === n)).map(([k]) => k);
  assert.deepEqual([entran('Lotes para el modelo'), entran('Preguntar la causa'), entran('Causas sin resolver'), entran('¿Queda algo por investigar?'), entran('Agente investigador')],
    [['¿Causas por aclarar?'], ['Lotes para el modelo'], ['Preguntar la causa'], ['Causas sin resolver'], ['¿Queda algo por investigar?']]);
});


test('del modelo solo se acepta una causa de la lista', () => {
  const r = L.causasDelModelo([{ text: '```json\n[{"codigo":"1","causa":"Fuga en conexión"},{"codigo":"2","causa":"Sabotaje"},null]\n```' }, { text: 'No puedo.' }, { error: 'cuota' }]);
  assert.deepEqual([...r], [['1', 'Fuga en conexión']]);
});

// ---- Duplicados: las mismas pruebas para Python y para su respaldo ----

const corte = (codigo, cambia = {}) => ({ codigo, ubigeo: '060101', departamento: 'Cajamarca', provincia: 'Cajamarca', distrito: 'Cajamarca', direccion: 'JR ALFONSO UGARTE',
  inicio: '2026-12-02 09:00', retorno_previsto: '2026-12-02 16:00', tipo: 'imprevista', causa: 'Rotura de tubería de agua potable', motivo: 'Rotura', conexiones: '10000',
  cifra_dudosa: 'no', horario_dudoso: 'no', empresa: 'EPS SEDACAJ', estado_registro: 'completo', causa_origen: 'ficha', horas: '7', horas_seguidas: '7', densidad: '650', alerta: 'amarillo', _lugar: 'JR ALFONSO UGARTE Y JR TAHUANTINSUYO AV INDEPENDENCIA', ...cambia });

const sangrar = (s) => s.split('\n').map((l) => `    ${l}`).join('\n');
function conPython(entrada) {
  const programa = `import json, sys\ndef nodo(_items):\n${sangrar(leer('nodes/cortes-quitar-duplicados.py'))}\nprint(json.dumps(nodo([{"json": json.load(sys.stdin)}])[0]["json"]))`;
  return JSON.parse(execFileSync('python3', ['-I', '-c', programa], { input: JSON.stringify(entrada), encoding: 'utf8' }));
}
const conJavaScript = (entrada) => new Function('$', leer('nodes/cortes-quitar-duplicados.js'))(() => ({ first: () => ({ json: entrada }) }))[0].json;

for (const [nombre, quitar] of [['Python', conPython], ['respaldo', conJavaScript]]) {
  const codigos = (e) => quitar({ previas: [], leidas: [], anulados: [], ...e }).filas.map((f) => f.codigo);
  test(`${nombre}: un código leído dos veces queda una vez, con la lectura nueva`, () => {
    const r = quitar({ previas: [corte('078650', { conexiones: '5' })], leidas: [corte('078650', { conexiones: '7' })], anulados: [] });
    assert.deepEqual(r.filas.map((f) => [f.codigo, f.conexiones]), [['078650', '7']]);
    assert.equal(r.actualizados, 1);
  });
  test(`${nombre}: el mismo corte con varios códigos queda una vez, y vale el registro completo`, () => {
    const r = quitar({ previas: [], anulados: [], leidas: [corte('078650'), corte('078652'), corte('078654', { estado_registro: 'incompleto', _lugar: 'JR ALFONSO UGARTE JR TAHUANTINSUYO AV VIA' })] });
    assert.deepEqual(r.filas.map((f) => f.codigo), ['078652']);
    assert.deepEqual(r.mismo_corte.map((p) => p.sale).sort(), ['078650', '078654']);
  });
  test(`${nombre}: dos cortes con los mismos datos en lugares distintos se quedan los dos`, () => {
    // Caso real: 078475 y 078476, reservorios Ensenada y Tiwinza de Puente Piedra.
    const a = corte('078476', { _lugar: 'RESERVORIO R-5C TIWINZA AH TIWINZA 390 AV VILLA POLO' });
    const b = corte('078475', { _lugar: 'RESERVORIO RPA-5 LA ENSENADA AH LA ENSENADA 368 PS FRANCISCO' });
    assert.deepEqual(codigos({ leidas: [a, b] }), ['078476', '078475']);
    assert.deepEqual(codigos({ leidas: [a, { ...b, _lugar: '' }] }), ['078476', '078475'], 'sin lugar no se decide');
  });
  test(`${nombre}: basta con que cambie el horario, el distrito o las conexiones para que sean dos cortes`, () => {
    for (const c of [{ inicio: '2026-12-02 10:00' }, { distrito: 'Jesús' }, { conexiones: '9000' }]) assert.equal(codigos({ leidas: [corte('1'), corte('2', c)] }).length, 2);
  });
  test(`${nombre}: un corte anulado sale, el orden es del más reciente al más antiguo y no quedan campos internos`, () => {
    const r = quitar({ previas: [corte('1'), corte('2', { inicio: '2026-12-01 00:00' })], leidas: [corte('3', { inicio: '2026-12-20 00:00' })], anulados: ['1', '8'] });
    assert.deepEqual([r.filas.map((f) => f.codigo), r.anulados], [['3', '2'], ['1']]);
    assert.ok(r.filas.every((f) => !('_lugar' in f)));
  });
}

test('Python y el respaldo deciden lo mismo en 300 lotes sintéticos', () => {
  let s = 7; const azar = (n) => { s = (s * 48271) % 2147483647; return s % n; };
  const lugares = ['', 'AV PERU 100 SECTOR 5', 'AV PERU 100 SECTOR 6 MZ A', 'JR LIMA 20', 'JR LIMA 20 URB ÑAÑA'];
  const alAzar = () => corte(String(100000 + azar(12)), { conexiones: ['', '10', '20'][azar(3)], estado_registro: ['completo', 'incompleto'][azar(2)], _lugar: lugares[azar(5)] });
  const lista = () => Array.from({ length: azar(9) }, alAzar);
  const lotes = Array.from({ length: 300 }, () => ({ previas: lista(), leidas: lista(), anulados: [String(100000 + azar(12))] }));
  const programa = `import json, sys\ndef nodo(_items):\n${sangrar(leer('nodes/cortes-quitar-duplicados.py'))}\nprint(json.dumps([nodo([{"json": e}])[0]["json"] for e in json.load(sys.stdin)]))`;
  const python = JSON.parse(execFileSync('python3', ['-I', '-c', programa], { input: JSON.stringify(lotes), encoding: 'utf8', maxBuffer: 1 << 26 }));
  const igual = ({ reglas, ...r }) => ({ ...r, mismo_corte: r.mismo_corte.map((p) => `${p.sale}>${p.queda}`).sort(), reglas: typeof reglas });
  assert.deepEqual(python.map(igual), lotes.map(conJavaScript).map(igual));
});

// ---- Publicación ----

test('no se publica si hay códigos repetidos o si se pierde un corte sin explicación', () => {
  const limpia = ({ _lugar, ...f }) => f;
  const [a, b] = [limpia(corte('1')), limpia(corte('2'))];
  const r = (filas, otros = {}) => ({ filas, anulados: [], mismo_corte: [], ...otros });
  assert.doesNotThrow(() => L.comprobarSalida(r([a, b]), { previas: [a] }));
  assert.throws(() => L.comprobarSalida(r([a, a]), { previas: [] }), /repetidos/);
  assert.throws(() => L.comprobarSalida(r([b]), { previas: [a] }), /Se perderían 1/);
  assert.doesNotThrow(() => L.comprobarSalida(r([b], { anulados: ['1'] }), { previas: [a] }));
});

test('el CSV se lee igual que se escribió y una celda no se abre como fórmula', () => {
  const { _lugar, ...f } = corte('1', { direccion: 'Av. "A", 2\nMz B', empresa: '=HYPERLINK("x")' });
  const csv = L.escribirCsv([f]);
  assert.deepEqual(L.leerCsv(csv), [{ ...f, empresa: `'=HYPERLINK("x")` }]);
  assert.equal(L.escribirCsv(L.leerCsv(csv)), csv);
});

// ---- Alertas ----

const DENSIDAD = JSON.parse(leer('lib/cortes-densidad.json'));
const alertas = (...filas) => A.conAlertas(filas, GEO, DENSIDAD).map((f) => [f.codigo, f.horas_seguidas, f.alerta]);
const de = (codigo, desde, hasta, cambia = {}) => corte(codigo, { inicio: `2026-12-${desde}`, retorno_previsto: `2026-12-${hasta}`, ...cambia });
const COMAS = { ubigeo: '150110', distrito: 'Comas' }; // más de 10 000 hab/km²; Cajamarca no llega a 1500

test('más de 8 horas es rojo en cualquier distrito; la densidad sube un paso lo demás', () => {
  const nivel = (hasta, lugar) => alertas(de('1', '02 00:00', `02 ${hasta}`, lugar))[0][2];
  assert.deepEqual(['08:01', '08:00', '06:00', '05:59', '04:00', '03:59'].map((h) => nivel(h)), ['rojo', 'amarillo', 'amarillo', 'verde', 'verde', 'verde']);
  assert.deepEqual(['08:01', '08:00', '06:00', '05:59', '04:00', '03:59'].map((h) => nivel(h, COMAS)), ['rojo', 'naranja', 'naranja', 'amarillo', 'amarillo', 'verde']);
});

test('los tramos seguidos de una zona cuentan como un solo corte', () => {
  // Caso real: 079121 a 079123, avenida España de Trujillo, tres tramos de cinco horas.
  assert.deepEqual(alertas(de('1', '13 11:50', '13 16:50'), de('2', '13 16:50', '13 21:50'), de('3', '13 21:50', '14 02:50')), [['1', '15', 'rojo'], ['2', '15', 'rojo'], ['3', '15', 'rojo']]);
  assert.deepEqual(alertas(de('1', '13 08:00', '13 13:00'), de('2', '13 14:01', '13 19:00')).map((f) => f[1]), ['5', '4.98'], 'más de una hora con agua los separa');
  assert.deepEqual(alertas(de('1', '13 00:00', '13 10:00'), de('2', '13 01:00', '13 02:00'), de('3', '13 10:30', '13 12:00')).map((f) => f[1]), ['12', '12', '12'], 'uno dentro de otro no acorta el bloque');
  for (const otro of [{ direccion: 'AV PERU', conexiones: '5' }, { empresa: 'OTRA' }, { distrito: 'Jesús', ubigeo: '060108' }]) assert.equal(alertas(de('1', '13 08:00', '13 13:00'), de('2', '13 13:00', '13 18:00', otro))[0][1], '5');
  const sinLugar = { direccion: '', conexiones: '' };
  assert.equal(alertas(de('1', '13 08:00', '13 13:00', sinLugar), de('2', '13 13:00', '13 18:00', sinLugar))[0][1], '5');
});

test('la misma zona escrita de dos formas sigue siendo un solo corte', () => {
  // Casos reales, con la dirección, las horas y las conexiones de la Sunass.
  const dos = (a, b, x, y, cambia = {}) => alertas(de('1', ...a, { ...cambia, direccion: x }), de('2', ...b, { ...cambia, direccion: y })).map((f) => f[1]);
  assert.deepEqual(dos(['22 10:00', '22 14:00'], ['22 14:20', '22 16:00'], 'Urb. Enapu.', 'Urb.Enapu', { conexiones: '' }), ['6', '6'], 'cambia la puntuación');
  assert.deepEqual(dos(['05 08:00', '05 15:05'], ['05 16:00', '05 21:10'], 'Reservorios de pantillay y chupapata', 'Reservorio de pantillay y chupapata', { conexiones: '2000' }), ['13.17', '13.17']);
  assert.deepEqual(dos(['07 05:00', '07 11:00'], ['07 11:00', '07 14:00'], 'Urb. 7 de mayo', '7 de Mayo.', { conexiones: '117' }), ['9', '9']);
  // 078475 y 078476: dos reservorios a la misma hora, con las mismas conexiones. No se siguen: son dos cortes.
  assert.deepEqual(dos(['08 12:00', '08 20:00'], ['08 12:00', '08 20:00'], 'RESERVORIO R-5C TIWINZA', 'RESERVORIO RPA-5 LA ENSENADA'), ['8', '8']);
  assert.deepEqual(alertas(de('1', '08 08:00', '08 13:00', { direccion: 'A' }), de('2', '08 13:00', '08 18:00', { direccion: 'B', motivo: 'Otros' })).map((f) => f[1]), ['5', '5'], 'otro motivo');
  assert.deepEqual(dos(['08 08:00', '08 13:00'], ['08 13:00', '08 18:00'], 'A', 'B', { conexiones: '' }), ['5', '5'], 'sin conexiones no se decide');
});

test('sin una duración creíble no hay color', () => {
  assert.deepEqual(alertas(de('1', '13 08:00', '13 08:00', COMAS), de('2', '13 08:00', '13 07:00')), [['1', '', 'sin dato'], ['2', '', 'sin dato']]);
});

test('la densidad de un corte con varios distritos es la del más denso, y sin dato no sube la alerta', () => {
  const varios = { ubigeo: '1501', distrito: 'Miraflores; Barranco; Santiago de Surco' };
  assert.equal(A.densidadDe(varios, GEO, DENSIDAD), Math.max(...['150122', '150104', '150140'].map((u) => DENSIDAD.distritos[u])));
  assert.equal(A.densidadDe({ ubigeo: '080914', distrito: 'Megantoni' }, GEO, DENSIDAD), '');
  assert.equal(A.densidadDe({ ubigeo: '', distrito: '' }, GEO, DENSIDAD), '');
  assert.equal(A.nivelDe(7, ''), 'amarillo');
});

test('la tabla ya publicada, sin columnas de alerta, se lee y sale completa', () => {
  const { _lugar, horas, horas_seguidas, densidad, alerta, ...f } = corte('1');
  const [nueva] = A.conAlertas(L.leerCsv(`${Object.keys(f).join(',')}\n${Object.values(f).join(',')}\n`), GEO, DENSIDAD);
  assert.doesNotThrow(() => L.comprobarSalida({ filas: [nueva], anulados: [], mismo_corte: [] }, { previas: [f] }));
  assert.deepEqual([nueva.horas, nueva.alerta], ['7', 'amarillo']);
});

// ---- Agente ----

const herramienta = (nombre, codigo, filas, previas = []) => {
  const nodos = { 'Juntar fichas': { filas }, 'Elegir fichas': { previas } };
  return new Function('query', '$', leer(`nodes/cortes-herramienta-${{ leer_ficha: 'leer-ficha', cortes_cercanos: 'cercanos' }[nombre]}.js`))({ codigo }, (n) => ({ first: () => ({ json: nodos[n] }) }));
};
const leido = (codigo, inicio, causa, mas = {}) => ({ codigo, inicio, causa, empresa: 'EPS', distrito: 'Santa Cruz de Flores', direccion: 'AH', _detalle: `texto ${codigo}`, ...mas });

test('cortes_cercanos da los de la misma empresa y distrito, del más próximo al más lejano, y también los ya publicados', () => {
  const filas = [leido('000001', '2026-12-11 17:00', 'x'), leido('000002', '2026-12-07 17:00', 'x'), leido('000003', '2026-12-11 17:00', 'x', { empresa: 'OTRA' }),
    leido('000004', '2026-12-11 17:00', 'x', { distrito: 'Mala' }), leido('000005', '2026-11-20 17:00', 'x')];
  const previas = [leido('000006', '2026-12-10 09:00', 'Rotura', { _detalle: undefined }), leido('000002', '2026-12-07 17:00', 'vieja')];
  const r = JSON.parse(herramienta('cortes_cercanos', '000001', filas, previas));
  assert.deepEqual(r.map((x) => [x.codigo, x.causa]), [['000006', 'Rotura'], ['000002', 'x']]);
  assert.match(herramienta('cortes_cercanos', '000005', filas), /No hay otros cortes/);
});

test('las herramientas responden con un aviso si el agente pide un código que no existe', () => {
  for (const h of ['leer_ficha', 'cortes_cercanos']) assert.match(herramienta(h, '999999', [leido('000001', '2026-12-11 17:00', 'x')]), /No hay una ficha leída/);
});

test('la causa del agente completa la del modelo, pero no la reemplaza por «sin precisar»', () => {
  const pendientes = ['000001', '000002', '000003', '000004'].map((c) => leido(c, '2026-12-11 17:00', L.SIN_PRECISAR, { causa_origen: 'pendiente' }));
  const lista = (o) => JSON.stringify(Object.entries(o).map(([codigo, causa]) => ({ codigo, causa })));
  const salidas = { 'Elegir fichas': [{ previas: [], anulados: [] }], 'Juntar fichas': [{ filas: pendientes, fallas: [] }],
    'Preguntar la causa': [{ text: lista({ '000001': 'Cambio de válvula', '000002': L.SIN_PRECISAR, '000003': L.SIN_PRECISAR }) }],
    'Agente investigador': [{ output: lista({ '000002': 'Falta de electricidad', '000003': L.SIN_PRECISAR, '000004': 'Inventada' }) }] };
  const $ = (n) => ({ isExecuted: true, first: () => ({ json: salidas[n][0] }), all: () => salidas[n].map((json) => ({ json })) });
  const nombres = ['causasDelModelo', 'SIN_PRECISAR'];
  const [{ json }] = new Function('$', ...nombres, leer('nodes/cortes-reunir-filas.js'))($, ...nombres.map((n) => L[n]));
  assert.deepEqual(json.leidas.map((f) => [f.causa, f.causa_origen]), [['Cambio de válvula', 'modelo'], ['Falta de electricidad', 'agente'], [L.SIN_PRECISAR, 'agente'], [L.SIN_PRECISAR, 'pendiente']]);
  salidas['Agente investigador'] = [{ error: 'cuota' }];
  const [{ json: sinAgente }] = new Function('$', ...nombres, leer('nodes/cortes-reunir-filas.js'))($, ...nombres.map((n) => L[n]));
  assert.deepEqual(sinAgente.leidas.map((f) => f.causa_origen), ['modelo', 'pendiente', 'pendiente', 'pendiente'], 'si el agente falla, se reintenta');
});

test('las palabras sueltas no pisan el motivo que marcó la empresa', () => {
  // Textos de las fichas reales 079581, 079083, 079111, 079373, 079605 y 079013, resumidos.
  const casos = [
    ['Corte de servicio de electricidad', 'Desprendimiento de fusibles en la subestación del pozo', 'Falta de electricidad'],
    ['Rotura de línea de impulsión', 'Terceros rompieron la tubería de la línea de impulsión del pozo 5', 'Rotura de línea de impulsión'],
    ['Mantenimiento de redes secundarias', 'CERRADO POR MAL USO DE EQUIPOS DE BOMBEO LO CUAL GENERA BAJA PRESION', 'Bajo nivel de reservorio o baja presión'],
    ['Problemas en colectores', 'Atoro en la cámara de bombeo', 'Problemas en colectores'],
    ['Rotura de línea de impulsión', 'Rotura de eje en la bomba principal del Pozo 481', 'Falla de bomba o pozo'],
    ['Rotura de línea de impulsión', 'Rotura de tubería por activación de la quebrada, que paralizó el pozo', 'Lluvia, huaico o agua turbia'],
  ];
  for (const [motivo, detalle, causa] of casos) assert.equal(L.causaDe('IMPREVISTA', motivo, detalle).causa, causa, detalle);
});

test('una quebrada explica el corte, salvo que sea claramente el nombre de un lugar', () => {
  const causa = (detalle) => L.causaDe('IMPREVISTA', 'Rotura de tubería de agua potable', detalle).causa;
  for (const lugar of ['ROTURA DE TUBERIA EN AA.HH. QUEBRADA VERDE', 'AAHH QUEBRADA VERDE: SE ACTIVO LA BOMBA TRAS REPARAR LA TUBERIA', 'ROTURA EN URB. LA QUEBRADA', 'TUBERIA ROTA EN CALLE QUEBRADA HONDA', 'A.H. QUEBRADA VERDE, MZ B']) {
    assert.equal(causa(lugar), 'Rotura de tubería de agua potable', lugar);
  }
  // Fichas reales 078585, 078853, 079013 y 079025, resumidas.
  for (const activa of ['POR ACTIVACION DE QUEBRADAS QUE ALIMENTAN LA CAPTACION', 'POZO BARRANCOS, QUEBRADA FERNANDEZ CAUDAL ALTO', 'EN LA QUEBRADA FERNANDEZ DEBIDO A SU ACTIVACION DE LA MISMA',
    'SE ACTIVARON QUEBRADAS ORIGINANDO QUE EL CAUCE VULNERE LOS SOPORTES', 'LA QUEBRADA SE ACTIVÓ Y ROMPIÓ LA TUBERÍA', 'DESBORDE DE LA QUEBRADA',
    'ROTURA POR QUEBRADA ACTIVADA', 'LA QUEBRADA SE HA ACTIVADO', 'LA QUEBRADA SE ACTIVÓ EL DÍA DE AYER', 'AUMENTO DEL CAUDAL DE LA QUEBRADA', 'LA TUBERIA SE ROMPIO AL PASAR LA QUEBRADA',
    'ROTURA EN LA QUEBRADA POR EL PASO DEL AGUA', 'ROTURA EN EL SECTOR QUEBRADA FERNANDEZ DEBIDO A LA ACTIVACION', 'EL SECTOR QUEBRADA FERNANDEZ SE ACTIVO Y ARRASTRO LA TUBERIA',
    'ROTURA EN LA QUEBRADA PRODUCTO DE LAS PRECIPITACIONES', 'ROTURA EN LA QUEBRADA FERNANDEZ POR EL PASO DEL AGUA', 'EL AGUA SE LLEVO LA TUBERIA EN QUEBRADA FERNANDEZ']) {
    assert.equal(causa(activa), 'Lluvia, huaico o agua turbia', activa);
  }
});

test('los nombres sueltos salen del texto que va al modelo y las palabras del corte se quedan', () => {
  assert.equal(L.sinPersonas('FUGA J PRUEBA-RVC COORDINAR CON TEC JUANA PRUEBA QUISPE (SZ)', ''), 'FUGA [nombre]-RVC COORDINAR CON TEC [nombre] (SZ)');
  assert.equal(L.sinPersonas('TUBO ROTO REPORTA CAPATAZ PRUEBA Y OPERARIO JUANA PRUEBA GRUPO FUNCIONAL', ''), 'TUBO ROTO REPORTA [nombre] Y OPERARIO [nombre] GRUPO FUNCIONAL');
  assert.equal(L.sinPersonas('EN PROCESO DE REGULARIZACIÓN.J.PRUEBA-M', ''), 'EN PROCESO DE REGULARIZACIÓN.[nombre]-M');
  assert.equal(L.sinPersonas('LA EPS INFORMA A LA POBLACIÓN. REPORTA FUGA EN A.H. SAN ALBINO', ''), 'LA EPS INFORMA A LA POBLACIÓN. REPORTA FUGA EN A.H. SAN ALBINO');
  assert.equal(L.sinPersonas('ROTURA D TUBERIA EN MZ B LOTE 4, SUSPENCIÓN DEL SERVICIO', ''), 'ROTURA D TUBERIA EN MZ B LOTE 4, SUSPENCIÓN DEL SERVICIO');
});

// ---- Flujo ----

const texto = leer('cortes-agua/enso-n8n-cortes-agua.json');
const nodo = (nombre) => flujo.nodes.find((n) => n.name === nombre);

test('cortes de agua: el flujo no trae claves ni correos', () => {
  assert.doesNotMatch(texto, /AIza[\w-]{20}|AQ\.[\w-]{20}|gh[pousr]_\w{20}|github_pat_\w+|sk-[\w-]{20}|Bearer [\w.-]{20}/);
  assert.doesNotMatch(texto, /[\w.+-]+@[\w-]+\.\w+/);
  const usadas = flujo.nodes.flatMap((n) => Object.values(n.credentials || {})).map((c) => `${c.name}|${c.id}`);
  assert.deepEqual([...new Set(usadas)].sort(), ['GitHub ENSO (n8n)|JFHwj9JHLMkHWCLT', 'Google Gemini(PaLM) Api account|']);
});

test('cortes de agua: se importa apagado, sin formulario abierto a internet, y escribe solo en su rama de datos', () => {
  assert.equal(flujo.active, false);
  const abiertos = flujo.nodes.filter((n) => /formTrigger|webhook|chatTrigger/i.test(n.type) && !n.disabled);
  assert.deepEqual(abiertos.map((n) => n.name), []);
  assert.equal(flujo.nodes.length, new Set(flujo.nodes.map((n) => n.name)).size);
  const valores = Object.fromEntries(nodo('Configuración').parameters.assignments.assignments.map((a) => [a.name, a.value]));
  assert.equal(valores.usar_modelo, 'no', 'el texto de las fichas no sale de n8n si nadie lo decide');
  assert.equal(valores.api, 'https://api.github.com', 'a esa dirección se manda la credencial de GitHub');
  assert.deepEqual([valores.repo, valores.rama, valores.archivo], ['PillB/observatorio-enso-peru', 'data-cortes-agua', 'cortes_sunass.csv']);
  const escriben = flujo.nodes.filter((n) => n.type.endsWith('.httpRequest') && n.parameters.method !== 'GET' && n.parameters.url.includes('/repos/'));
  assert.deepEqual(escriben.map((n) => `${n.parameters.method} ${n.parameters.url.split('}}/').pop()}`), ['POST git/trees', 'POST git/commits', "PATCH git/refs/heads/{{ $('Configuración').first().json.rama }}"]);
  assert.match(nodo('Leer CSV publicado').parameters.url, /\?ref=\{\{ \$json\.body\.commit\?\.sha \}\}$/, 'el CSV se lee en el commit del que sale el nuevo');
  assert.match(nodo('Leer estado publicado').parameters.url, /\?ref=\{\{ \$\('Leer rama'\)\.first\(\)\.json\.body\.commit\?\.sha \}\}$/, 'y el estado, en el mismo');
});

test('el CSV trae todas las columnas que exige el Tablero', () => {
  const [, lista] = /_COLUMNAS = \{([^}]+)\}/.exec(leer('../python/enso/tablero/ext_sunass_detalle.py'));
  const exige = [...lista.matchAll(/"(\w+)"/g)].map((m) => m[1]);
  assert.ok(exige.length > 10);
  assert.deepEqual(exige.filter((c) => !L.COLUMNAS.includes(c)), []);
});

test('la Sunass recibe el nombre del proyecto en cada pedido', () => {
  const pedidos = flujo.nodes.filter((n) => n.parameters.url?.includes('sunass'));
  assert.deepEqual(pedidos.map((n) => n.name), ['Buscar en la Sunass', 'Bajar ficha']);
  for (const n of pedidos) assert.match(n.parameters.headerParameters?.parameters.find((h) => h.name === 'User-Agent')?.value ?? '', /^Observatorio-ENSO-Peru\/\S+ \(\+https:\/\/github\.com\/PillB\/observatorio-enso-peru;/, n.name);
});

test('cortes de agua: conexiones y referencias entre nodos existen', () => {
  const nombres = new Set(flujo.nodes.map((n) => n.name));
  const destinos = Object.values(flujo.connections).flatMap((c) => Object.values(c).flat(2)).map((d) => d.node);
  const citados = [...texto.matchAll(/\$\('([^']+)'\)/g)].map((m) => m[1]);
  assert.ok(destinos.length > 30 && citados.length > 5);
  assert.deepEqual([...Object.keys(flujo.connections), ...destinos, ...citados].filter((n) => !nombres.has(n)), []);
});

test('cada nodo Code compila con sus bibliotecas, tal como lo recibe n8n', () => {
  const AsyncFunction = (async () => {}).constructor;
  const conCodigo = flujo.nodes.filter((n) => n.parameters.jsCode);
  assert.ok(conCodigo.length > 10);
  for (const n of conCodigo) assert.doesNotThrow(() => new AsyncFunction('$input', '$', 'query', n.parameters.jsCode), n.name);
});

test('la Sunass recibe una ficha por segundo y la credencial de GitHub solo va a api.github.com', () => {
  assert.deepEqual(nodo('Bajar ficha').parameters.options.batching.batch, { batchSize: 1, batchInterval: 1000 });
  assert.deepEqual([nodo('Pausa').parameters.amount, nodo('Pausa').parameters.unit], [1, 'seconds']);
  const antes = Object.entries(flujo.connections).filter(([, c]) => JSON.stringify(c).includes('"Bajar ficha"')).map(([n]) => n);
  assert.deepEqual(antes, ['Pausa'], 'nada llega a la descarga sin pasar por la pausa');
  const api = nodo('Configuración').parameters.assignments.assignments.find((a) => a.name === 'api').value;
  assert.equal(api, 'https://api.github.com');
  for (const n of flujo.nodes.filter((x) => x.credentials?.githubApi)) assert.ok(n.parameters.url.startsWith("={{ $('Configuración').first().json.api }}/repos/"), n.name);
});
