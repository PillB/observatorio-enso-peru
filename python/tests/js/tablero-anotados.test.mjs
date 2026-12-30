// Lo que el equipo anota de afuera, en las pantallas: se ve entero, dice qué es y no cambia ninguna cifra oficial. Y qué pasa si la fuente oficial cambia.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { indicadores } from '../../../public/assets/js/tablero/afuera.js';
import { anotadosDe, danosDichos, seccionAnotados } from '../../../public/assets/js/tablero/anotados.js';
import { aceptar, consultor, vacio } from '../../../public/assets/js/tablero/consulta.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { anotadosIguales, comparten, oficiales } from '../../../public/assets/js/tablero/parecidos.js';
import { cincoTemas } from '../../../public/assets/js/tablero/temas.js';
import { alDia } from '../../../public/admin/tablero-campos.js';
import { comparador } from '../../../public/admin/tablero-parecidos.js';

globalThis.document ??= { baseURI: 'https://ejemplo.pe/tablero/' }; // los enlaces se resuelven contra la página
const EJEMPLOS = new URL('../../../docs/tablero/contrato/ejemplos/', import.meta.url);
const EXTERNO = { ...JSON.parse(readFileSync(new URL('externo.json', EJEMPLOS), 'utf8')), demo: false };
const INTERNO = JSON.parse(readFileSync(new URL('interno.json', EJEMPLOS), 'utf8'));
const AHORA = Date.parse('2027-01-04T12:00:00Z');
const texto = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replace(/ ([.,;:])/g, '$1');

const PIURA = { nivel: 'distrito', codigo: '200101', nombre: 'Piura (Piura)' }, PERU = { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' };
const DANOS = { fallecidos: null, desaparecidos: null, heridos: null, damnificados: null, afectados: null, viviendasDestruidas: null, viviendasAfectadas: null };
const hecho = (x = {}) => ({ id: 'registro_externo:a', corte: '2027-01-04T11:00:00Z', dimension: 'agua', ambito: PIURA, hecho: 'Tres sectores sin agua', detalle: null, inicio: null, situacion: 'en_curso', valor: null, unidad: null, danos: null,
  rango: null, fuente: 'Radio de ejemplo', fuenteClase: 'medio', confirmacion: 'por_confirmar', enlace: null, referencia: null, vigenteHasta: '2027-01-05T11:00:00Z', ...x });
const MOLDE = EXTERNO.indicadores[0];
const oficial = (id, dimension, x = {}) => ({ ...MOLDE, id, dimension, nivel: null, valor: 1, denominador: null, unidad: 'corte', nombre: `Oficial ${id}`, estado: 'vigente', datosHasta: '2027-01-04T09:00:00Z', ambito: PIURA, ...x });
const con = (hechos, mas = []) => ({ externo: { ...EXTERNO, indicadores: [...EXTERNO.indicadores, ...mas] }, interno: { ...INTERNO, demo: true }, prospectiva: null, hechos: { schema: 'tablero-hechos/1', total: hechos.length, hechos } });
const fila = (docs, id) => afuera(docs, AHORA).find((f) => f.id === id);
const detalle = (docs, id) => texto(detalleDimension(fila(docs, id), AHORA, { deAfuera: indicadores({ externo: docs.externo }, AHORA) }));

test('un hecho anotado se ve aunque lo interno sea de demostración, con todo lo que se escribió', () => {
  const h = hecho({ detalle: 'La planta paró por turbidez.', inicio: '2027-01-04T06:00:00Z', valor: 3, unidad: 'sectores', danos: { ...DANOS, heridos: 0, viviendasAfectadas: 1 }, enlace: 'https://ejemplo.pe/nota' });
  const dice = detalle(con([h]), 'agua');
  for (const parte of ['Anotado por el equipo (1)', 'No suma a las cifras oficiales', 'Por confirmar', 'Tres sectores sin agua: 3 sectores', 'Piura (Piura), desde', 'Daños: 0 heridos, 1 vivienda afectada.', 'La planta paró por turbidez.', '(medio de prensa)', 'vale hasta mañana 06:00']) assert.ok(dice.includes(parte), `falta «${parte}» en: ${dice.slice(0, 700)}`);
  assert.match(String(detalleDimension(fila(con([h]), 'agua'), AHORA)), /href="https:\/\/ejemplo\.pe\/nota"/);
});

test('un hecho de verdad no entra entre avisos de ejemplo, ni uno de ejemplo entre los de verdad; sin lo oficial, el de verdad queda', () => {
  const ids = (docs) => indicadores(docs, AHORA).filter((i) => i.anotado).map((i) => i.id);
  const d = con([hecho()]);
  assert.deepEqual([ids(d), ids({ ...d, externo: null }), ids({ ...d, externo: { ...d.externo, demo: true } })], [['registro_externo:a'], ['registro_externo:a'], ['registro_externo:1']]);
});

test('una víctima por confirmar, o de un hecho que ya terminó, no pone «Impacto humano» en crisis; confirmada, sí', () => {
  const grupo = (x) => { const d = con([hecho({ dimension: 'impacto', ambito: PERU, hecho: 'Fallecidos según la radio', valor: 2, unidad: 'personas', ...x })]); return fila({ ...d, externo: { ...d.externo, indicadores: [] } }, 'impacto').grupo; };
  assert.equal(grupo({ confirmacion: 'confirmado' }), 'crisis');
  assert.notEqual(grupo({}), 'crisis');
  assert.notEqual(grupo({ confirmacion: 'confirmado', situacion: 'termino' }), 'crisis');
});

test('un hecho de antes de los campos nuevos sigue en el tema que decía su texto; en uno nuevo manda el tema elegido', () => {
  const { detalle: _d, inicio, situacion, danos, fuenteClase, confirmacion, referencia, ...viejo } = hecho();
  const donde = (h) => afuera(con([h]), AHORA).filter((f) => f.lista.some((i) => i.id === h.id)).map((f) => f.id);
  for (const [dimension, dice, tema] of [['transporte', 'Grifos sin gasolina', 'combustible'], ['transporte', 'Matucana sin luz', 'luz'], ['salud', 'Faltan vacunas', 'medicinas'], ['salud', 'Casos de diarrea', 'enfermedades'], ['agua', 'Sin agua', 'agua']]) {
    assert.deepEqual(donde(alDia('registro_externo', { ...viejo, dimension, hecho: dice })), [tema], dice);
    assert.deepEqual(donde(hecho({ dimension, hecho: dice })), [dimension], dice);
  }
});

test('lo que escribe una persona no se ejecuta como código', () => {
  const malo = '<img src=x onerror=alert(1)>';
  const sale = String(detalleDimension(fila(con([hecho({ hecho: malo, detalle: malo, fuente: malo, enlace: 'javascript:alert(1)', ambito: { ...PIURA, nombre: malo } })]), 'agua'), AHORA));
  assert.doesNotMatch(sale, /<img|javascript:/);
});

test('ninguna cifra oficial cambia por lo anotado: ni víctimas, ni vías, ni cortes', () => {
  const vias = [oficial('vias:PE', 'transporte', { valor: 4, denominador: 9, unidad: 'tramos', ambito: PERU }), oficial('tramo:V-1', 'transporte', { unidad: 'tramo' }),
    oficial('fallecidos-lluvias:PE', 'impacto', { valor: 7, unidad: 'personas', ambito: PERU }), oficial('fallecidos-huaicos:PE', 'impacto', { valor: 2, unidad: 'personas', ambito: PERU }),
    oficial('agua-imprevistos:PE', 'agua', { valor: 5, denominador: 6, unidad: 'cortes', ambito: PERU })];
  const mios = ['agua', 'transporte', 'impacto', 'quebradas', 'lluvia', 'rios', 'salud', 'alimentos'].flatMap((dimension, k) => [
    hecho({ id: `registro_externo:${k}`, dimension, valor: 900, unidad: 'personas', ambito: PERU, danos: { ...DANOS, fallecidos: 500 } }),
    hecho({ id: `registro_externo:d${k}`, dimension, valor: 900, unidad: 'tramos', confirmacion: 'confirmado', fuenteClase: 'institucion', rango: 3 })]);
  const grandes = (docs) => new Map(cincoTemas(afuera(docs, AHORA)).flatMap((t) => [...t.numeros, ...t.despues]).map((x) => [x.id, x.grande]));
  const antes = grandes(con([], vias)), despues = grandes(con(mios, vias));
  assert.ok(antes.size >= 6 && [...antes.values()].includes('7'), 'la prueba dejó de encontrar los números');
  for (const [id, n] of antes) assert.equal(despues.get(id), n, id);
});

test('una cifra anotada nunca ocupa el lugar de la oficial en la fila de su tema', () => {
  const pais = oficial('fallecidos-lluvias:PE', 'impacto', { nombre: 'Fallecidos oficiales', valor: 7, unidad: 'personas', ambito: PERU }), mio = hecho({ dimension: 'impacto', hecho: 'Fallecidos según la radio', valor: 900, unidad: 'personas', ambito: PERU });
  const f = fila(con([mio], [pais]), 'impacto');
  assert.deepEqual([f.texto, f.cifra], ['Fallecidos oficiales; y 1 hecho anotado por el equipo, en el detalle', '7 personas']);
  const sola = fila(con([mio]), 'impacto');
  assert.deepEqual([sola.palabra, sola.texto], ['Registrado', 'Fallecidos según la radio, Perú, por confirmar']);
});

test('solo lo confirmado y en curso puede poner un tema en crisis', () => {
  const grupo = (x) => fila(con([hecho({ dimension: 'social', hecho: 'Saqueo en un mercado', ...x })]), 'social').grupo;
  assert.deepEqual([grupo({ confirmacion: 'confirmado' }), grupo({}), grupo({ confirmacion: 'confirmado', situacion: 'termino' })], ['crisis', 'riesgo', 'calma']);
  assert.match(fila(con([hecho({ dimension: 'social' })]), 'social').texto, /por confirmar$/);
});

test('lo que ya terminó pierde el color y va después de lo que sigue; lo vencido, al final', () => {
  const rojo = { rango: 3, confirmacion: 'confirmado', fuenteClase: 'institucion' };
  const d = con([hecho({ id: 'v', hecho: 'Vencido', vigenteHasta: '2027-01-04T11:30:00Z' }), hecho({ id: 't', hecho: 'Terminado', situacion: 'termino', ...rojo }), hecho({ id: 's', hecho: 'Sigue abierto', corte: '2027-01-04T08:00:00Z' })]);
  assert.equal(indicadores(d, AHORA).find((i) => i.id === 't').rango, null);
  const dice = detalle(d, 'agua');
  assert.deepEqual(['Sigue abierto', 'Terminado', 'Vencido'].map((x) => dice.indexOf(x)).every((x, i, a) => x > 0 && (!i || x > a[i - 1])), true, dice.slice(0, 500));
});

test('el tema que eligió la persona se respeta, y en lo de antes lo sigue diciendo el texto', () => {
  const h = hecho({ dimension: 'transporte', hecho: 'Paradero sin luz' }), { situacion, ...viejo } = h;
  const donde = (x) => afuera(con([x]), AHORA).filter((f) => f.lista.some((i) => i.anotado)).map((f) => f.id);
  assert.deepEqual([donde(h), donde(viejo)], [['transporte'], ['luz']]);
});

test('la lista de un número trae los hechos de su tema: los de víctimas, solo si dicen daños', () => {
  const con3 = [hecho({ id: 'h', dimension: 'quebradas', danos: { ...DANOS, fallecidos: 2 } }), hecho({ id: 'sin', dimension: 'quebradas' }), hecho({ id: 'i', dimension: 'impacto' }), hecho({ id: 'a' })];
  const filas = afuera(con(con3), AHORA), ids = (id, depto) => anotadosDe(id, filas, depto).map((i) => i.id).sort();
  assert.deepEqual([ids('victimas-huaicos'), ids('huaicos-vias'), ids('victimas-lluvias'), ids('agua'), ids('agua', '15'), ids('dengue')], [['h', 'i'], ['h', 'sin'], ['i'], ['a'], [], []]);
  assert.equal(String(seccionAnotados([], AHORA, [])), '');
  assert.match(texto(seccionAnotados(anotadosDe('agua', filas), AHORA, [], 12)), /hay 12 más en la consola/);
});

test('un daño que la fuente no dio no se escribe, y un cero sí', () => {
  assert.equal(danosDichos({ ...DANOS, fallecidos: 0, viviendasDestruidas: 1250 }), '0 fallecidos, 1250 viviendas destruidas');
  assert.equal(danosDichos(null), '');
});

// --- ¿Ya está en lo oficial? -----------------------------------------------------------------------------------------

const ids = (h, lista) => oficiales(h, lista).map((x) => x.i.id);

test('se parece si es del mismo tema, en un lugar que se toca y por esas fechas', () => {
  const corte = oficial('corte-imprevisto:1', 'agua');
  const casos = [
    [hecho(), corte, true, 'mismo distrito'], [hecho({ ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' } }), corte, true, 'su departamento'],
    [hecho({ ambito: { nivel: 'distrito', codigo: '200104', nombre: 'Castilla' } }), corte, false, 'el distrito de al lado'], [hecho({ ambito: PERU }), corte, false, 'todo el país'],
    [hecho({ dimension: 'transporte' }), corte, false, 'otro tema'], [hecho({ inicio: '2027-01-04T06:00:00Z' }), { ...corte, datosHasta: '2026-12-20T00:00:00Z' }, false, 'empezó dos semanas antes'],
    [hecho(), { ...corte, datosHasta: '2026-12-20T00:00:00Z' }, true, 'sigue abierto y no se dijo cuándo empezó'], [hecho(), { ...corte, datosHasta: '2027-01-09T00:00:00Z' }, false, 'es de después'],
    [hecho({ dimension: 'quebradas' }), oficial('tramo:V-9', 'transporte', { nombre: 'PE-1N, km 5, cerrada por huaico' }), true, 'el huaico que cortó una vía'],
    [hecho({ dimension: 'quebradas' }), oficial('tramo:V-9', 'transporte', { nombre: 'PE-1N, km 5, cerrada por erosión' }), false, 'una vía cerrada por otra causa'],
  ];
  for (const [h, i, si, dice] of casos) assert.equal(ids(h, [i]).length === 1, si, dice);
});

test('un muerto anotado en un huaico se compara con los fallecidos oficiales, no con los heridos ni con un cero', () => {
  const lista = ['fallecidos', 'heridos'].flatMap((f) => [oficial(`${f}-huaicos:200101`, 'impacto'), oficial(`${f}-lluvias:20`, 'impacto', { ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' } })]);
  const h = hecho({ dimension: 'quebradas', danos: { ...DANOS, fallecidos: 1 } });
  assert.deepEqual(ids(h, lista), ['fallecidos-huaicos:200101', 'fallecidos-lluvias:20'], 'el lugar más cercano primero');
  assert.deepEqual(ids(h, lista.map((i) => ({ ...i, valor: 0 }))), []);
  assert.deepEqual(ids(hecho({ dimension: 'impacto', hecho: 'Dos heridos en un derrumbe' }), lista), ['heridos-huaicos:200101', 'heridos-lluvias:20']);
  assert.equal(ids(hecho({ dimension: 'impacto', hecho: 'Una familia lo perdió todo' }), lista).length, 4, 'si no se sabe qué cuenta, se enseñan todos');
});

test('dos puntos solo se tocan si son el mismo, y un código de estación no se toma por un UBIGEO', () => {
  const estacion = (codigo) => ({ nivel: 'estacion', codigo });
  assert.deepEqual([comparten(estacion('200101'), PIURA), comparten(estacion('E1'), estacion('E1')) > 0, comparten(estacion('E1'), estacion('E2')), comparten(PERU, PERU), comparten(PERU, PIURA)], [0, true, 0, 1, 0]);
});

test('dos personas que anotan lo mismo se enteran; editar el propio o uno anulado no avisa', () => {
  const uno = hecho(), otro = hecho({ id: 'registro_externo:b', hecho: 'Piura sin agua' });
  const van = (h, id, lista = [uno, otro]) => anotadosIguales(h, lista, id).map((x) => x.id);
  assert.deepEqual([van(hecho()), van(uno, uno.id), van(uno, uno.id, [{ ...otro, situacion: 'anulado' }]), van(hecho({ dimension: 'luz' }))], [[uno.id, otro.id], [otro.id], [], []]);
});

// --- La fuente oficial cambia --------------------------------------------------------------------------------------------

test('en el detalle: enlazado, dice que ya está contado; si ese dato desaparece, lo dice y no lo da por cierto', () => {
  const corte = oficial('corte-imprevisto:1', 'agua', { nombre: 'Corte por rotura' }), h = hecho({ referencia: corte.id });
  assert.match(detalle(con([h], [corte]), 'agua'), /Detalla un dato oficial: Corte por rotura, Piura \(Piura\), 1 corte\. Ya está contado ahí/);
  const sinEl = detalle(con([h]), 'agua');
  assert.match(sinEl, /El dato oficial que detallaba \(corte-imprevisto:1\) ya no está en lo último que llegó/);
  const renumerado = detalle(con([h], [{ ...corte, id: 'corte-imprevisto:nuevo-1' }]), 'agua');
  assert.match(renumerado, /ya no está en lo último que llegó.*Quizá ya está en lo oficial: Corte por rotura/, 'si solo cambió el código, se vuelve a encontrar por lugar y fecha');
  assert.match(detalle(con([hecho()], [1, 2, 3, 4].map((k) => ({ ...corte, id: `corte-imprevisto:${k}` }))), 'agua'), /Quizá ya está en lo oficial: .*; y 2 más\./);
});

test('un dato oficial que llega sin lugar, sin hora o sin nombre de familia no rompe la comparación ni esconde los demás', () => {
  const bueno = oficial('corte-imprevisto:1', 'agua');
  const rotos = [null, {}, { ...bueno, id: 'corte-imprevisto:2', ambito: null }, { ...bueno, id: 'corte-imprevisto:3', datosHasta: null }, { ...bueno, id: 'corte-imprevisto:4', datosHasta: 'ayer' }, { ...bueno, id: 99 }, { ...bueno, id: 'corte-nuevo:5' }];
  assert.deepEqual(ids(hecho(), [...rotos, bueno]), ['corte-imprevisto:1']);
});

const pide = (externo, registros = []) => async (ruta) => { const x = ruta === 'externo' ? externo : registros; if (x instanceof Error) throw x; return ruta === 'externo' ? x : { registros }; };
const hechoEn = hecho, avisaDe = async (externo, registros, h) => { const c = comparador(pide(externo, registros)); await c.listo; return c.avisos(h, null); };

test('antes de guardar: el parecido se puede elegir; si no se pudo comparar, se dice por qué y se deja seguir', async () => {
  const ahora = new Date().toISOString().replace(/\.\d+Z/, 'Z'), hecho = (x) => hechoEn({ corte: ahora, ...x }), avisa = (e, r, h = hecho()) => avisaDe(e, r, h);
  const externo = { ...EXTERNO, generadoEn: ahora, indicadores: [oficial('corte-imprevisto:1', 'agua', { datosHasta: ahora })] };
  const [a] = await avisa(externo);
  assert.deepEqual([a.campo, a.referencia], ['referencia', 'corte-imprevisto:1']);
  assert.match(a.mensaje, /^Quizá ya está en lo oficial: Oficial corte-imprevisto:1, Piura/);
  assert.deepEqual(await avisa(externo, [], hecho({ referencia: 'corte-imprevisto:1' })), []);
  assert.match((await avisa(externo, [], hecho({ referencia: 'corte-imprevisto:9' })))[0].mensaje, /no está en lo último que llegó/);
  assert.deepEqual(await avisa(externo, [], hecho({ situacion: 'anulado' })), [], 'para anular no hace falta comparar');
  const porQue = async (x) => (await avisa(x)).map((y) => y.mensaje).join(' ');
  assert.match(await porQue(new Error('El servidor respondió 503.')), /^No se pudo comparar con lo oficial: El servidor respondió 503\. Mire en el tablero/);
  assert.match(await porQue(null), /todavía no llegó ningún dato oficial/);
  assert.match(await porQue({ ...externo, schema: 'tablero-externo/9' }), /una forma que esta página no conoce/);
  assert.match(await porQue({ ...externo, indicadores: { a: 1 } }), /lo oficial cambió de forma/);
  assert.match((await avisa(externo, new Error('x'), hecho({ referencia: 'corte-imprevisto:1' })))[0]?.mensaje ?? '', /lo que anotó el equipo/);
});

// --- En la memoria del navegador -------------------------------------------------------------------------------------------

test('al vencer la sesión, lo anotado sale de la memoria aunque la cuenta no viera lo interno', async () => {
  let responde = () => Response.json({ externo: EXTERNO, interno: null, prospectiva: null, hechos: con([hecho()]).hechos });
  const c = consultor({ pide: async () => responde(), visible: () => true, avisa() {}, ahora: () => AHORA });
  await c.consulta();
  assert.equal(c.estado().docs.hechos.total, 1);
  responde = () => new Response('{}', { status: 401 });
  await c.consulta();
  assert.deepEqual([c.estado().docs.hechos, Boolean(c.estado().docs.externo)], [null, true]);
});

test('un servidor de antes no manda hechos, y uno de otra versión no se interpreta', () => {
  assert.deepEqual(aceptar(vacio(), { externo: EXTERNO }).docs.hechos, null);
  assert.deepEqual(aceptar(vacio(), { hechos: { schema: 'tablero-hechos/2' } }), { docs: vacio(), raros: ['hechos'] });
});
