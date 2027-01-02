// «Alimentos y cosechas», sin navegador: node --test python/tests/js/tablero-alimentos.test.mjs
// Las respuestas esperadas salen de casos escritos a mano, no del cálculo que se prueba.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const { capa, cuesta, enConjunto, laVista, motivo, nivelConjunto, pct, pedido, precio, sinColor, vigente, vistas } = await import(new URL('publico/alimentos-modelo.js', JS));
const { decisivo, partidas, sinSuAlza } = await import(new URL('publico/alimentos-costo.js', JS));
const { revisa, revisaMapa } = await import(new URL('publico/alimentos-documento.js', JS));
const { estaSemana, fichaDeAlimento, sello: elTitulo, titular } = await import(new URL('publico/alimentos-ficha.js', JS));
const { nota } = await import(new URL('publico/alimentos-notas.js', JS));
const { comparaciones, dice, quePeriodo } = await import(new URL('publico/alimentos-periodos.js', JS));
const { departamento, metodo, secciones } = await import(new URL('publico/alimentos-vistas.js', JS));
const { renglones } = await import(new URL('menu.js', JS));
const { porQueQueda, VACIA } = await import(new URL('pantallas-suyas.js', JS));
/** Lo que la vista de la persona le pasa a la página si no eligió nada, sin los dos archivos que la completan. */
const DEL_MES = { suya: { ...VACIA, periodo: 'mes' }, per: { es: null, falla: '' }, extra: { es: null, falla: '' } };
const leeJson = (ruta) => JSON.parse(readFileSync(new URL(ruta, PUBLICO), 'utf8'));
const CRUDO = leeJson('assets/tablero/alimentos/precios.json'), DOC = revisa(structuredClone(CRUDO)), PAIS = leeJson('assets/peru-map.json');
const HOY = Date.parse('2026-12-30T15:00:00Z');
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
/** Las tres secciones; ``quita``: tarjetas que la persona quitó. */
const vista = (doc, { elegida = '', marcado = '', orden = 'precio', quita = [], ahora = HOY } = {}) => secciones({ doc, elegida, marcado, orden, ahora, geo: { pais: PAIS, falla: '' }, ...DEL_MES }, (lista, todas) => ({ son: todas.filter((x) => !quita.includes(x.id)), pie: '' }));
/** Un documento ya revisado con otras cifras, para probar qué se dibuja. */
const sello = (doc, ahora = HOY) => plano(titular({ doc, ahora, ...DEL_MES }));
const copia = (cambia) => { const d = structuredClone(DOC); cambia(d); return d; };
/** El archivo como llega, con un cambio, por la misma revisión que la página. */
const llega = (cambia) => { const d = structuredClone(CRUDO); cambia(d); return revisa(d); };
const de = (d, codigo) => d.departamentos.find((x) => x.codigo === codigo);
/** Todos los departamentos con el mismo costo de lo básico, salvo los que se piden. */
const conConjunto = (valores) => copia((d) => { for (const x of d.departamentos) x.conjunto = { cambio: valores[x.codigo] ?? 1, costo: 100.4, mas: 14.6, empuja: [['Papa', 58], ['Ajo', 9], ['Yuca', 8]], kilos: {} }; });
/** El renglón «En nivel crítico» de la «i» de la tarjeta del costo. */
const enLaNota = (doc) => plano(nota(doc, 'conjunto').lineas.find(([que]) => que === 'En nivel crítico')?.[1] ?? '');

test('un departamento es crítico por lo que subió comer lo básico desde 10 % y queda en vigilancia desde 5 %', () => {
  assert.deepEqual([4.99, 5, 9.99, 10, -3].map((cambio) => nivelConjunto({ cambio })), [0, 1, 1, 2, 0]);
});

test('la primera tarjeta cuenta a los críticos y nombra al que más sube; los demás van en su «i»', () => {
  const dos = plano(vista(conConjunto({ '20': 14, '24': 11, '14': 7 }))['ali-criticas'].cuerpo);
  assert.match(dos, /^Costo mensual de alimentos básicos por persona: 2 departamentos en nivel crítico\. Mayor variación mensual: Piura i ▲ \+14 % Alimento básico en riesgo/);
  assert.match(enLaNota(conConjunto({ '20': 14, '24': 11, '14': 7 })), /Piura \(\+14 %\) y Tumbes \(\+11 %\)/);
  assert.match(plano(vista(conConjunto({ '20': 14 }))['ali-criticas'].cuerpo), /: un departamento en nivel crítico\. Mayor variación mensual: Piura/);
  const nadie = conConjunto({ '14': 7 });
  assert.match(plano(vista(nadie)['ali-criticas'].cuerpo), /: ningún departamento en nivel crítico\. Mayor variación mensual: Lambayeque/);
  assert.doesNotMatch(sello(nadie), /crítico/);
});

test('que un alimento se dispare no vuelve crítico al departamento: la tarjeta dice las dos cosas', () => {
  const t = plano(vista(DOC)['ali-criticas'].cuerpo);
  assert.match(t, /Papa en Jaén \( Cajamarca \): precio al consumidor.*\+105 %.*Costo de alimentos básicos en Cajamarca: \+7 %, en vigilancia/);
  assert.match(t, /Tomate en Piura.*Costo de alimentos básicos en Piura: \+16 %, crítico/);
});

test('la tarjeta no enumera a los que están en vigilancia, y si comer cuesta menos la cuenta lo dice', () => {
  const t = plano(vista(conConjunto({ '20': 14, '14': 7, '15': 7, '16': 7, '17': 7, '18': 7 }))['ali-criticas'].cuerpo);
  assert.match(t, /: un departamento en nivel crítico\./);
  assert.doesNotMatch(t, /En vigilancia, desde/);
  assert.equal(plano(cuesta({ costo: 90, mas: -3.2 }, dice(DOC))), 'S/ 90 en diciembre, S/ 3 menos que en noviembre');
});

test('la tarjeta de básico en riesgo sale solo si hay uno, y lo que una ciudad dejó de reportar se avisa sin decir que falta', () => {
  const con = (alimentos, callan) => plano(vista(copia((d) => { d.riesgo = { alimentos, callan }; }))['ali-criticas'].cuerpo);
  const papa = { alimento: 'Papa', mes: 30, ingreso: -8, hogares: 90.4 }, ajo = { alimento: 'Ajo', mes: 12, ingreso: -6, hogares: 67 };
  assert.match(con([papa, ajo], []), /Alimento básico en riesgo: Papa \. Precio al consumidor, variación mensual i ▲ \+30 % Llega a Lima 8 % menos que en noviembre\. También ajo \(precio \+12 %, ingreso a Lima −6 %\)\./);
  assert.doesNotMatch(con([papa], []), /sin precio reportado|Todas las ciudades/, 'si no falta ningún reporte no se dice nada');
  assert.match(con([papa], [{ departamento: '06', ciudad: 'Jaén', alimentos: ['Arroz', 'Ajo'] }]), /Alimentos básicos sin precio reportado en diciembre: arroz y ajo en Jaén\./);
  assert.doesNotMatch(con([], []), /básico en riesgo/i);
});

test('la semana es siempre un porcentaje con un decimal, aunque unos departamentos suban y otros bajen', () => {
  const con = (cambio) => plano(vista(copia((d) => { d.alimentos = [{ n: 'Zanahoria', precio: 6, mes: 21, anual: 85, lima: null, produccion: null, semana: cambio === null ? null : { cambio, suben: 6, bajan: 5, de: 16 } }]; }))['ali-alimentos'].cuerpo);
  assert.match(con(6.68), /Zanahoria De dónde viene ▲ \+6,7 % ▲ \+21 %/);
  assert.match(con(1.99), /Zanahoria De dónde viene ▲ \+2,0 % ▲ \+21 %/);
  assert.match(con(-0.22), /Zanahoria De dónde viene ▼ −0,2 %/);
  assert.match(con(0.04), /Zanahoria De dónde viene 0,0 % ▲ \+21 %/);
  assert.match(con(null), /Zanahoria De dónde viene sin dato/);
});

const lineas = (doc, id) => Object.fromEntries(nota(doc, id).lineas.map(([que, dice]) => [que, plano(dice)]));
test('cada tarjeta abre su propia nota: primero cómo leer la cifra, al final el sustento', () => {
  const ids = [...String(vista(DOC)['ali-criticas'].cuerpo).matchAll(/data-explica="alimentos:([\w-]+)"/g)].map((m) => m[1]);
  assert.deepEqual(ids, ['conjunto', 'riesgo', 'alza-1', 'alza-2', 'carne', 'lima']);
  for (const id of ids) {
    const n = nota(DOC, id);
    assert.deepEqual([n.lineas[0][0], n.lineas.at(-1)[0]], ['Cómo leerlo', 'Sustento'], id);
    assert.doesNotMatch(JSON.stringify(n), /undefined|NaN|null/);
  }
  assert.notEqual(nota(DOC, 'alza-1').titulo, nota(DOC, 'alza-2').titulo);
  assert.equal(nota(DOC, 'otra'), null);
});

test('la nota del costo dice cuánto paga un hogar de cuatro, qué alimento lo explica y cuáles son los básicos', () => {
  const doc = conConjunto({ '20': 17 }), x = de(doc, '20').conjunto;
  Object.assign(x, { costo: 117, mas: 17, empuja: [['Papa', 58, 12], ['Ajo', 9, 2]], kilos: { Papa: 60, Ajo: 6 } });
  const n = lineas(doc, 'conjunto');
  assert.match(n['Cómo leerlo'], /S\/ 100 por persona en noviembre y S\/ 117 en diciembre.* de S\/ 68 más al mes/);
  assert.match(n['Qué lo explica'], /^Papa: S\/ 12 de los S\/ 17 de aumento\. Sin esa alza, el costo habría variado \+5 % en lugar de \+17 %/);
  assert.match(n['Qué alimentos incluye'], /papa 5 y ajo 0,5\./);
});

test('la nota del básico en riesgo nombra de dónde llegó menos, y la de pocas muestras lo dice', () => {
  const doc = copia((d) => { d.riesgo.alimentos[0].origen = [['15', -8800, -68], ['11', -1218, -55], ['10', 2778, 16]]; d.criticas[0].registros = [5, 30]; d.criticas[1].registros = [10, 30]; });
  assert.match(lineas(doc, 'riesgo')['De dónde llegó menos'], /^Lima, 8800 t menos \(−68 %\) e Ica, 1218 t menos \(−55 %\)\. En cambio, llegó más desde Huánuco \(\+16 %\)/);
  assert.deepEqual(['alza-1', 'alza-2'].map((id) => 'Registros' in lineas(doc, id)), [true, false]);
  assert.equal('De dónde llegó menos' in lineas(copia((d) => { d.riesgo.alimentos[0].origen = []; }), 'riesgo'), false);
});

test('en el mapa del costo, con casi todo quieto y la papa disparada, el departamento no se ve como un 0', () => {
  const apurimac = capa(DOC, laVista(DOC, 'costo'), '').deptos.get('03'), quietos = de(DOC, '03').alimentos.filter((x) => Math.abs(x.mes) < 0.5).length;
  assert.ok(quietos >= 9, 'el caso sigue siendo el de muchos precios quietos');
  assert.deepEqual([apurimac.valor, apurimac.tramo], ['+16', 4]);
  assert.match(plano(departamento({ doc: DOC, depto: '21', ahora: HOY })), /Sin nivel: solo 2 días de precio en diciembre\./);
});

test('el mapa abre con el alimento que más subió, y el costo por departamento queda como dato general', () => {
  assert.deepEqual([vistas(DOC)[0].id, vistas(DOC)[1].id], ['papa', 'costo']);
  assert.match(plano(vista(DOC)['ali-mapa'].cuerpo), /^Papa: precio al consumidor, por departamento/);
  const doc = copia((d) => { d.alimentos.unshift({ ...d.alimentos[0], n: 'Kion' }); }); // el primero de la lista sin mapa: abre el que sigue
  assert.equal(vistas(doc)[0].id, 'papa');
  assert.match(String(vista(DOC)['ali-criticas'].cuerpo), /data-vista="costo" data-de="12"/, 'la tarjeta del costo lleva a su mapa');
});

test('dos departamentos que se leen con la misma cifra comparten el primer lugar en la tarjeta', () => {
  const t = (a, b) => plano(vista(conConjunto({ '03': a, '20': b }))['ali-criticas'].cuerpo);
  assert.match(t(17.3, 16.8), /Mayor variación mensual: Apurímac y Piura i ▲ \+17 % Alimento básico en riesgo/);
  assert.match(t(17.3, 16.4), /Mayor variación mensual: Apurímac i ▲ \+17 % Alimento básico en riesgo/);
  assert.match(enLaNota(conConjunto({ '03': 17.3, '20': 16.4 })), /Apurímac \(\+17 %\) y Piura \(\+16 %\)/);
});

test('el mapa de un alimento pinta su cambio del mes, marca el que se tocó y deja sin color al que no tiene dato', () => {
  const doc = copia((d) => { for (const x of d.departamentos) x.alimentos = [{ n: 'Papa', precio: 5, mes: 31, anual: null }]; de(d, '08').alimentos = []; de(d, '20').alimentos[0].mes = 0.4; });
  const c = capa(doc, vistas(doc).find((v) => v.id === 'papa'), '06');
  assert.deepEqual([c.deptos.get('06').tramo, c.deptos.get('06').valor, c.deptos.get('06').lider], [4, '+31', true]);
  assert.deepEqual([c.deptos.get('20').tramo, c.deptos.get('20').valor, c.deptos.get('20').lider], [0, '0', false]);
  assert.equal(c.deptos.has('08'), false);
});

test('el mapa en conjunto usa cuatro tonos del semáforo: gris, amarillo claro, ámbar y rojo', () => {
  const doc = conConjunto({ '20': 14, '14': 7, '06': 3, '15': -1 }), c = capa(doc, vistas(doc).find((v) => v.tipo === 'conjunto'), '');
  assert.deepEqual(['20', '14', '06', '15'].map((k) => c.deptos.get(k).tramo), [4, 3, 1, 0]);
  const t = String(vista(doc, { elegida: 'costo' })['ali-mapa'].cuerpo);
  assert.match(t, /tb-m-t4"><\/i>10\u00a0% o más, crítico/);
  assert.match(t, /tb-m-t3"><\/i>5 a 10\u00a0%, en vigilancia/);
});

test('un alimento con dato en menos de cinco departamentos no entra al mapa', () => {
  const doc = copia((d) => { d.departamentos.forEach((x, k) => { x.alimentos = [{ n: 'Yuca', precio: 1, mes: k < 5 ? 2 : null, anual: null }, { n: 'Kion', precio: 1, mes: k < 4 ? 2 : null, anual: null }]; }); });
  const ids = vistas(doc).map((v) => v.id);
  assert.deepEqual([ids.includes('yuca'), ids.includes('kion')], [true, false]);
});

test('el envío a Lima cuenta toneladas de menos; el que no envía no queda pintado como cero', () => {
  const doc = copia((d) => { d.criticas.find((c) => c.tipo === 'envio').envios = [{ departamento: '22', hoy: 1000, antes: 3500 }, { departamento: '14', hoy: 900, antes: 100 }]; });
  const c = capa(doc, vistas(doc).find((v) => v.tipo === 'envio'), '');
  assert.deepEqual([c.deptos.get('22').tramo, c.deptos.get('22').valor, c.deptos.get('14').tramo, c.deptos.get('14').valor, c.deptos.size], [4, '−2,5', 0, '+0,8', 2]);
});

test('cada departamento sin color lleva su motivo, y no es lo mismo no reportar que reportar dos días', () => {
  assert.deepEqual([motivo({ falta: { dias: 1, ultimo: '2026-12-05' } }, DOC), motivo({ falta: { dias: 0, ultimo: '2026-11-20' } }, DOC), motivo({ falta: { dias: 0, ultimo: null } }, DOC), motivo({ falta: { dias: 9, ultimo: '2026-12-30', basicos: true } }, DOC)],
    ['solo 1 día de precio en diciembre', 'sin precio en diciembre; el último es del 20 nov', 'no figura en los precios del MIDAGRI', 'faltan precios de sus alimentos básicos en uno de los dos meses']);
  assert.deepEqual(sinColor(DOC, { tipo: 'conjunto' }).map(([n]) => n).sort(), ['Amazonas', 'Cusco', 'Puno', 'San Martín', 'Tumbes', 'Áncash']);
});

test('un número vacío se lee «sin dato», y un cambio que se redondea a cero va sin signo', () => {
  const t = plano(departamento({ doc: copia((d) => { de(d, '20').alimentos = [{ n: 'Papa', precio: null, mes: null, anual: 3 }]; }), depto: '20', ahora: HOY }));
  assert.match(t, /Papa sin dato ▲ \+3 % sin dato/);
  assert.deepEqual([pct(0.3), pct(-0.2), pct(-1.6), precio(4.5)].map(plano), ['0 %', '0 %', '−2 %', '4,50']);
});

test('una fuente vence al terminar su plazo, contado en Lima, y la página lo dice', () => {
  const f = { datosHasta: '2026-12-28', maxDias: 10 };
  assert.deepEqual([vigente(f, Date.parse('2027-01-08T04:59:00Z')), vigente(f, Date.parse('2027-01-08T05:01:00Z'))], [true, false]);
  assert.match(plano(vista(DOC, { ahora: Date.parse('2027-02-01T15:00:00Z') })['ali-criticas'].cuerpo), /Atrasado SIEA/);
});

test('si falta un departamento, una fecha o una cifra, la página lo dice y no dibuja a medias', () => {
  assert.throws(() => llega((d) => d.departamentos.splice(d.departamentos.findIndex((x) => x.codigo === '24'), 1)), /no trae Tumbes/);
  assert.throws(() => llega((d) => d.departamentos.push(d.departamentos[0])), /repite un departamento/);
  assert.throws(() => llega((d) => { d.fuentes[0].datosHasta = '28/12/2026'; }), /«precio» no trae hasta qué día/);
  assert.throws(() => llega((d) => { d.criticas[0].cambio = null; }), /una variación crítica vino incompleta/);
  assert.throws(() => llega((d) => { d.criticas[0].departamento = '99'; }), /nombra un departamento que no existe/);
  assert.throws(() => llega((d) => { de(d, '20').conjunto.cambio = null; }), /el conjunto de Piura vino incompleto/);
  assert.throws(() => llega((d) => { delete d.alimentos[0].semana.bajan; }), /sin cuántos suben y bajan/);
  assert.throws(() => llega((d) => { delete d.riesgo; }), /no trae los básicos en riesgo/);
  assert.throws(() => llega((d) => { d.riesgo.alimentos[0].ingreso = null; }), /básico en riesgo vino incompleto/);
  assert.throws(() => revisa({}), /otro formato/);
  for (const malo of [{}, null, { ...PAIS, departments: PAIS.departments.slice(1) }]) assert.throws(() => revisaMapa(malo), /otra forma/);
});

test('la foto publicada cuadra: el ejemplo es de la tabla y los niveles salen de sus alimentos', () => {
  const { ejemplo: j } = DOC, fila = DOC.alimentos.find((x) => x.n === j.alimento);
  assert.equal(j.extremos[1][1], fila.precio, 'la ciudad de la mitad es la del precio que se muestra');
  assert.ok(j.extremos[0][1] < fila.precio && fila.precio < j.extremos[2][1]);
  for (const [codigo, x] of enConjunto(DOC)) {
    let hoy = 0, antes = 0;
    for (const [n, kilos] of Object.entries(x.kilos)) {
      const a = de(DOC, codigo).alimentos.find((y) => y.n === n), soles = (kilos / 12) * (a.precio / ({ Leche: 0.395, Aceite: 0.83 }[n] ?? 1));  // la fuente da la lata de 395 g y la botella de 900 ml
      hoy += soles; antes += soles / (1 + a.mes / 100);
    }
    assert.ok(Math.abs(100 * (hoy / antes - 1) - x.cambio) < 0.02 && Math.abs(hoy - x.costo) < 0.06, `${codigo}: ${x.cambio}`);
  }
  for (const f of DOC.fuentes) assert.match(f.url, /^https?:\/\/[\w.]+(\.gob\.pe|powerbi\.com)\//);
});

test('la dirección lleva departamento y vista en cualquier orden, y lo que no existe se ignora', () => {
  assert.deepEqual(['06/papa', 'papa', '06', '99/nada', '', 'constructor', '20/costo', '20/presion'].map((r) => Object.values(pedido(r, DOC))), [['06', 'papa'], ['', 'papa'], ['06', ''], ['', ''], ['', ''], ['', ''], ['20', 'costo'], ['20', '']]);
});

test('en el menú va entre «Cómo amaneció» y «Lo que viene», también si la cuenta no ve una de las dos', () => {
  const lista = [{ id: 'dengue', nombre: 'Dengue' }, { id: 'ali', nombre: 'Ali', antesDe: 2 }], ve = (l) => renglones(l, lista).map((r) => r.nombre);
  assert.deepEqual(ve([1, 2, 3, 4]), ['Cómo amaneció', 'Ali', 'Lo que viene', 'Detalle', 'Indicadores', 'Datos públicos']);
  assert.deepEqual([ve([2]), ve([1, 4]), renglones([1], []).map((y) => y.nombre)], [['Ali', 'Lo que viene', 'Datos públicos'], ['Cómo amaneció', 'Ali', 'Indicadores', 'Datos públicos'], ['Cómo amaneció']]);
});

test('una tarjeta que se quita sale de la lista, y plegada la tira sigue nombrando todas', () => {
  const sin = vista(DOC, { quita: ['alza-1'] })['ali-criticas'];
  assert.doesNotMatch(plano(sin.cuerpo), /Papa en Jaén/);
  assert.match(sin.resumen().map(([, que]) => que).join(), /papa en Jaén/);
  assert.match(sin.resumen()[0].join(' '), /\+17.% costo de alimentos básicos en Junín\. En nivel crítico: Junín, Apurímac.* y Lambayeque/);
  assert.match(sin.resumen()[1].join(' '), /papa, básico en riesgo/);
});

// --- Lo que puede cambiar en el archivo sin que nadie avise. Cada caso pasaba callado o rompía la página antes de esta revisión. -------------

test('un archivo que cambió por dentro no se dibuja: la página dice qué cambió y dónde', () => {
  const piura = (d) => de(d, '20'), papa = (l) => l.find((x) => x.n === 'Papa'), conCosto = (d) => d.departamentos.filter((x) => x.conjunto);
  const casos = [
    [/en Piura falta el precio o el cambio del mes de Papa/, (d) => { papa(piura(d).alimentos).n = 'Papa blanca'; }],
    [/la lista nombra Papa blanca, que no está en ningún departamento/, (d) => { papa(d.alimentos).n = 'Papa blanca'; }],
    [/el costo de Piura no sale de sus precios/, (d) => { for (const x of piura(d).alimentos) x.precio *= 1000; }],
    [/el costo de Apurímac no sale de sus precios: dice 0\.1638/, (d) => { for (const x of conCosto(d)) x.conjunto.cambio /= 100; }],
    [/falta el precio o el cambio del mes de Papa/, (d) => { papa(piura(d).alimentos).mes = null; }],
    [/falta el precio o el cambio del mes de Papa/, (d) => { papa(piura(d).alimentos).precio = 0; }],
    [/Piura repite un alimento/, (d) => { piura(d).alimentos.push({ ...piura(d).alimentos[0], precio: 1 }); }],
    [/Piura vino sin su costo y sin decir por qué/, (d) => { Object.assign(piura(d), { conjunto: null, alimentos: [] }); }],
    [/Apurímac vino sin las cantidades/, (d) => { for (const x of conCosto(d)) delete x.conjunto.kilos; }],
    [/ningún departamento trae el costo/, (d) => { for (const x of conCosto(d)) x.conjunto = null; d.criticas = []; }],
    [/la lista de alimentos vino vacía/, (d) => { d.alimentos = []; }],
    [/la producción de Lima vino incompleta/, (d) => { de(d, '15').produccion.cambio = null; }],
    [/la producción de Lima vino incompleta/, (d) => { delete de(d, '15').produccion.sube; }],
    [/no trae qué día se extrajo/, (d) => { delete d.extraido; }],
    [/«precio» llega a un día posterior al de la extracción/, (d) => { d.fuentes[0].datosHasta = '2027-01-01'; }],
    [/«pescado» llega al 2026-12-30 y los precios son de 2027-01/, (d) => { d.extraido = '2027-01-20'; d.fuentes[0].datosHasta = '2027-01-18'; }],
    [/Piura no dice bien hasta qué día/, (d) => { piura(d).hasta = '23 dic'; }],
  ];
  for (const [dice, cambia] of casos) assert.throws(() => llega(cambia), dice, String(cambia));
  assert.doesNotThrow(() => llega(() => {}), 'la foto publicada pasa la misma revisión');
});

test('los departamentos sin dato se nombran arriba y en el mapa, y no se leen como tranquilos', () => {
  const faltan = 'Amazonas, Áncash, Cusco, Puno, San Martín y Tumbes', cuerpos = vista(DOC);
  assert.ok(sello(DOC).endsWith(`Sin dato: ${faltan}.`), sello(DOC));
  assert.match(enLaNota(DOC), /^8 de 19 departamentos con dato: /);
  assert.match(plano(cuerpos['ali-mapa'].cuerpo), new RegExp(`Sin dato en 6 departamentos: ${faltan}\\. Ver por qué`));
  assert.doesNotMatch(plano(cuerpos['ali-criticas'].cuerpo), /Todas las ciudades/);
  const calma = conConjunto({}); // los 25 con dato y ninguno crítico
  assert.doesNotMatch(sello(calma) + plano(vista(calma)['ali-criticas'].cuerpo), /sin (dato|precio suficiente)/i);
});

test('se dice cuánto depende el nivel crítico de un solo alimento, con una cuenta hecha a mano', () => {
  // Papa: 12 kg al año a S/ 6, y costaba 3 (+100 %). Arroz: 24 kg a S/ 5,50, y costaba 5 (+10 %). Al mes: hoy 6 + 11 = 17; antes 3 + 10 = 13. Sube 30,8 %.
  // Si la papa no hubiera subido: 3 + 11 = 14 sobre 13, +7,7 %. Si no hubiera subido el arroz: 6 + 10 = 16 sobre 13, +23,1 %.
  const uno = (codigo, papa) => ({ codigo, conjunto: { kilos: { Papa: 12, Arroz: 24 } }, alimentos: [{ n: 'Papa', precio: 3 * (1 + papa / 100), mes: papa }, { n: 'Arroz', precio: 5.5, mes: 10 }] });
  const l = [{ n: 'Papa', hoy: 6, antes: 3 }, { n: 'Arroz', hoy: 11, antes: 10 }];
  assert.deepEqual([sinSuAlza(l, 'Papa'), sinSuAlza(l, 'Arroz')].map((v) => v.toFixed(1)), ['7.7', '23.1']);
  assert.deepEqual(decisivo([uno('03', 100), uno('20', 100)], 7), { n: 'Papa', siguen: ['03', '20'] });
  assert.deepEqual(decisivo([uno('03', 100), uno('20', 100)], 8), { n: 'Papa', siguen: [] });
  assert.equal(decisivo([], 10), null);
  assert.match(enLaNota(DOC), /Sin el alza en papa, solo Piura seguiría en nivel crítico\./);
});

test('con un departamento en nivel crítico su tarjeta no se puede quitar, y «Personalizar» dice por qué; sin ninguno, sí', () => {
  const fijas = (doc) => { let van; secciones({ doc, elegida: '', marcado: '', ahora: HOY, geo: { pais: PAIS, falla: '' }, ...DEL_MES }, (lista, todas) => { van = todas; return { son: todas, pie: '' }; }); return van.filter((x) => porQueQueda(x, 1)).map((x) => `${x.id}: ${porQueQueda(x, 1)}`); };
  assert.deepEqual(fijas(DOC), ['conjunto: hay departamentos en nivel crítico']);
  assert.deepEqual([fijas(conConjunto({ '20': 9.99 })), fijas(conConjunto({ '20': 10 })).length], [[], 1]);
});

test('Piura dice que su último precio es del 23, donde se lea su cifra; los demás no llevan nota', () => {
  const pie = (depto) => plano(departamento({ doc: DOC, depto, ahora: HOY }));
  assert.match(pie('20'), /En Piura, último precio, 23 dic/);
  assert.doesNotMatch(pie('15'), /último precio/);
  assert.match(plano(vista(DOC)['ali-criticas'].cuerpo), /Tomate en Piura.*En Piura, último precio, 23 dic/);
  for (const id of ['costo', 'papa']) assert.match(capa(DOC, vistas(DOC).find((v) => v.id === id), '').deptos.get('20').dice, /; último precio, 23 dic$/);
});

test('en la producción no salen condimentos y un salto de tres veces o más se marca por verificar', () => {
  const con = (sube) => plano(departamento({ doc: copia((d) => { de(d, '20').produccion = { cambio: 2, baja: [], sube }; }), depto: '20', ahora: HOY }));
  const t = con([['Ají', 80], ['Rocoto', 17], ['Pimiento piquillo', 9], ['Ajo', 12], ['Zapallo', 199.4], ['Maíz morado', 200]]);
  assert.doesNotMatch(t, /Ají|Rocoto|Pimiento/);
  assert.match(t, /Ajo ▲ \+12 % Zapallo ▲ \+199 % Maíz morado ▲ \+200 % salto atípico(?!, por)/);
});

test('a una tarjeta no le puede faltar una de las cifras que escribe', () => {
  const sin = { precio: ['de', 'a', 'mayorista', 'registros'], carne: ['de', 'a', 'hasta', 'registros'], envio: ['toneladas', 'menos', 'mes', 'precio', 'envios'] };
  for (const [tipo, campos] of Object.entries(sin)) for (const campo of campos) assert.throws(() => llega((d) => { delete d.criticas.find((c) => c.tipo === tipo)[campo]; }), /precios\.json no se puede usar: .*(le falta una de sus cifras|vino incompleta)/, `${tipo}, ${campo}`);
  const con = (cambia) => () => llega((d) => cambia(d.criticas.find((c) => c.tipo === 'carne')));
  for (const cambia of [(c) => { c.registros = [21]; }, (c) => { c.hasta = [null, 12]; }]) assert.throws(con(cambia), /a la variación de «Pollo» le falta una de sus cifras/);
  assert.throws(() => llega((d) => { delete de(d, '15').alimentos; }), /los alimentos de Lima vienen de otra forma/);
});

test('el título es la fecha de los precios y no la de quien mira; pasado el plazo, dice que no se actualizó', () => {
  assert.equal(elTitulo(DOC), 'Alimentos: reporte al 30 dic 2026');
  assert.match(sello(DOC), /^Precios al 30 dic\. Último mes: promedio de diciembre frente al de noviembre\. Ingreso a Lima al 29 dic\./);
  assert.match(sello(DOC, Date.parse('2027-01-20T15:00:00Z')), /^Precios al 30 dic, sin actualizar desde entonces\./);
});

/** Tres alimentos con lo justo: uno sube y llega menos, otro llega mucho menos sin subir, y otro sin dato de ingreso. */
const TRES = [['Papa', 30, -8], ['Arroz', 0, -24], ['Pollo', 6, null]].map(([n, mes, llega]) => ({ n, precio: 5, mes, anual: 10, semana: null, lima: llega === null ? null : { toneladas: 1000, mes: llega, anual: -3, origen: [['10', 41], ['12', 31]] }, produccion: { cambio: -4, principales: [['21', 17]] } }));
test('la lista se ordena por alza o por lo que menos llega a Lima; el que no tiene dato va al final y no como un cero', () => {
  const orden = (o) => [...String(vista(copia((d) => { d.alimentos = TRES; }), { orden: o })['ali-alimentos'].cuerpo).matchAll(/<tr><th scope="row">([^]*?)<\/tr>/g)].map((m) => plano(m[1]));
  assert.deepEqual(orden('precio').map((t) => t.split(' ')[0]), ['Papa', 'Pollo', 'Arroz']);
  const l = orden('lima');
  assert.deepEqual(l.map((t) => t.split(' ')[0]), ['Arroz', 'Papa', 'Pollo']);
  assert.match(l[2], /sin dato$/);
  assert.deepEqual(l.map((t) => /sube y llega menos/.test(t)), [false, true, false], 'las dos señales juntas');
});

test('la ficha de un alimento junta precio, volumen, origen y producción, y dice el motivo solo si tiene fuente', () => {
  const doc = copia((d) => { d.alimentos = TRES; }), t = (n, d = doc) => plano(String(fichaDeAlimento({ doc: d, elegida: '', ficha: n, ahora: HOY })).replace(/<option[^]*?<\/option>/g, ''));
  assert.match(t('Papa'), /S\/ 5,00 el kilo En el mes: ▲ \+30 % \. En un año: ▲ \+10 %.*1000 t en diciembre Frente a noviembre: ▼ −8 %.*Huánuco \(41 %\) y Junín \(31 %\) de lo que llegó a Lima en diciembre.*▼ −4 % frente al año anterior.*Puno \(17 %\)/);
  assert.doesNotMatch(t('Papa'), /Motivo/);
  assert.match(t('Pollo'), /no publica cuánto llega de este alimento.*Sin origen publicado/);
  const con = llega((d) => { d.alimentos[0].motivo = { texto: 'Lluvias en Huánuco', fuente: 'Senamhi', url: 'https://www.senamhi.gob.pe/x', fecha: '2026-12-20' }; });
  assert.match(plano(fichaDeAlimento({ doc: con, elegida: '', ficha: con.alimentos[0].n, ahora: HOY })), /Motivo: Lluvias en Huánuco \( Senamhi.*, 20 dic\)/);
  for (const falta of ['fuente', 'url', 'fecha']) assert.throws(() => llega((d) => { const m = { texto: 'Lluvias', fuente: 'Senamhi', url: 'https://www.senamhi.gob.pe/x', fecha: '2026-12-20' }; delete m[falta]; d.criticas[0].motivo = m; }), /un motivo vino sin fuente o sin fecha/, falta);
  assert.throws(() => llega((d) => { delete d.alimentos[0].lima; }), /sin su ingreso a Lima o sin su producción/);
  assert.throws(() => llega((d) => { d.alimentos.find((x) => x.lima).lima.origen = [['99', 40]]; }), /ingreso a Lima de .* vino incompleto/);
});

test('esta semana va aparte, con sus fechas: lo que más se movió, y los hechos solo con fuente', () => {
  const con = (l, hechos = []) => plano(estaSemana({ doc: copia((d) => { d.alimentos = l.map(([n, cambio]) => ({ ...TRES[0], n, semana: { cambio, suben: 1, bajan: 1, de: 3 } })); d.hechos = hechos; }) }));
  const t = con([['Papa', 0.4], ['Ajo', 7.2], ['Yuca', 2], ['Kion', 3], ['Choclo', 1], ['Limón', -2.2], ['Huevos', -6.3]]);
  assert.match(t, /^Esta semana, del 24 dic al 30 dic Lo que más subió \(3 de 4\): Ajo ▲ \+7,2 % ; Kion ▲ \+3,0 % ; Yuca ▲ \+2,0 % \. Lo que más bajó \(2 de 2\): Huevos ▼ −6,3 % ; Limón ▼ −2,2 %/);
  assert.match(t, /Hechos de la semana: ninguno\./);
  assert.match(con([['Papa', 0.4]]), /Lo que más subió: ninguno\. Lo que más bajó: ninguno\./);
  assert.match(con([['Papa', 0]], [{ texto: 'Vía cerrada', fuente: 'MTC', url: 'https://www.gob.pe/mtc', fecha: '2026-12-27' }]), /Vía cerrada \( MTC.*, 27 dic\)/);
});

test('el pescado está en la lista con su lugar, y su nota dice que son los mismos mercados', () => {
  const t = plano(vista(DOC)['ali-alimentos'].cuerpo);
  assert.match(t, /Pescado bonito Lima y Callao/);
  assert.match(t, /† Pescado: solo Lima y Callao publican precio; el año, solo Lima/);
});

test('la leche es solo la lata y el aceite la botella: se dicen por envase y no se mezclan con la leche fresca', () => {
  const con = DOC.departamentos.filter((d) => d.alimentos.some((x) => x.n === 'Leche')).map((d) => [d.codigo, de(DOC, d.codigo).alimentos.find((x) => x.n === 'Leche').precio]);
  assert.ok(con.length >= 18 && con.every(([, precio]) => precio >= 3.8), `la leche fresca va de S/ 2,75 a S/ 4 y bajaría el promedio: ${JSON.stringify(con)}`);
  assert.ok(!con.some(([codigo]) => codigo === '05') && !('Leche' in de(DOC, '05').conjunto.kilos), 'en Ayacucho solo hay leche fresca: la lata queda sin precio y fuera de su costo');
  const [lata, botella, papa] = ['Leche', 'Aceite', 'Papa'].map((n) => partidas({ conjunto: { kilos: { [n]: 12 } }, alimentos: [{ n, precio: 4, mes: 0 }] })[0].hoy);
  assert.deepEqual([lata, botella, papa].map((v) => +v.toFixed(2)), [10.13, 4.82, 4]);
});

// --- El mes lo da el último precio -------------------------------------------------------------------------------------------------

/** El mismo archivo con sus fuentes del mes en otra fecha. */
const alDia = (hasta, extraido) => llega((d) => { d.extraido = extraido; for (const f of d.fuentes) if (['precio', 'carnes', 'pescado', 'lima'].includes(f.id)) f.datosHasta = hasta; });
/** Todo lo que la página puede escribir con ese documento. */
function todoLoQueDice(doc) {
  const v = (elegida) => { const s = vista(doc, { elegida }); return Object.values(s).map((x) => `${plano(x.cuerpo)} ${x.resumen().flat().join(' ')}`).join(' '); };
  const notas = ['conjunto', 'riesgo', ...doc.criticas.map((c) => c.id)].map((id) => JSON.stringify(nota(doc, id)));
  const otras = [sello(doc), plano(metodo(doc)), quePeriodo(doc), comparaciones(doc)[0][1], plano(departamento({ doc, depto: '21', ahora: HOY })), plano(departamento({ doc, depto: '06', ahora: HOY })), ...['Papa', 'Pollo'].map((ficha) => plano(fichaDeAlimento({ doc, elegida: '', ficha, ahora: HOY })))];
  return [...['', 'costo', 'papa', 'papa-soles', 'pollo'].map(v), ...notas, ...otras].join(' ');
}

test('con precios de enero toda la página dice enero y diciembre: no queda un «noviembre» del mes anterior', () => {
  const t = todoLoQueDice(alDia('2027-01-18', '2027-01-19')).replaceAll('Desde el 1 de noviembre', '').replaceAll('del 1 de noviembre', '').replaceAll('1 al 7 de noviembre', '').replaceAll('desde noviembre', '');
  assert.doesNotMatch(t, /noviembre|frente a nov\b/);
  for (const dice of [/promedio de enero frente al de diciembre/, /S\/ \d+ en enero, S\/ \d+ más que en diciembre/, /frente a los mismos días de diciembre/, /días de precio en diciembre y \d+ en enero/, /solo 2 días de precio en enero/, /llegó a Lima en enero/, /enero, parcial\./]) assert.match(t, dice);
});

test('en los primeros días de enero se ve diciembre completo, y se dice que ya cerró', () => {
  const doc = alDia('2026-12-31', '2027-01-06');
  assert.match(plano(metodo(doc)), /: diciembre, completo\./);
  assert.match(sello(doc), /promedio de diciembre frente al de noviembre/);
  assert.doesNotMatch(todoLoQueDice(doc), /en enero|sigue abierto/);
});
