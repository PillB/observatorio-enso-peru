// Lo que va hasta hoy de cada enfermedad: el número grande, y en su ventana, cuántos son confirmados y cuántos probables.
// Sin navegador: node --test python/tests/js/tablero-a-hoy.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { afuera } = await trae('modelo1.js'), { cincoTemas } = await trae('temas.js'), { conSemaforo } = await trae('semaforo.js'), { conPeriodo } = await trae('periodo-temas.js');
const { aHoyDe, detalleTipos } = await trae('a-hoy.js'), { deQueFecha, detalleTema, listaDe } = await trae('temas-vista.js'), E = await trae('efectos.js');
const { leeCapas } = await trae('capas.js');

const AHORA = Date.parse('2026-12-29T17:00:00Z'), CORTE = '2026-12-29T13:00:00Z';
const VALORES = [5585, 6679, 7653, 9743, 11309, 13319, 15973, 19292, 21586, 22231, 11592], NOV = 125045;
const fila = (id, valor, mas = {}) => ({ id: `${id}:PE`, dimension: 'salud', nombre: '', unidad: 'personas', fuente: 'f', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador: null, anterior: null, nivel: null, datosHasta: CORTE, estado: 'vigente', motivo: null, enlace: null, ...mas });
const SE = (mas = {}) => fila('dengue-se', 22231, { nombre: 'Casos de dengue de la SE 50, del 13/12 al 19/12', serie: { desde: '2026-10-11', dias: 7, valores: VALORES, incompletos: 2 }, ...mas });
const TOTAL = (mas = {}) => fila('dengue-a-hoy', 125296, { nombre: 'Casos de dengue del 01/11 al 29/12, confirmados y probables: puede subir', ...mas });
const FIRMES = fila('dengue-a-hoy-confirmados', 57852, { denominador: 125296 }), FIRMES_SE = (n = 7533) => fila('dengue-confirmados-se', n, { denominador: 22231 });
const filasDe = (l, ahora = AHORA) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: new Date(ahora - 3e5).toISOString(), fuentes: [{ id: 'f', clase: 'reporte', institucion: 'CDC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores: l } }, ahora);
const dengue = (l, periodo) => { const f = filasDe(l), t = conSemaforo(cincoTemas(f), f); return [(periodo ? conPeriodo(t, f, periodo) : t)[0].numeros.find((x) => x.id === 'dengue'), f]; };
const conFamilia = (i) => ({ ...i, familia: i.id.split(':')[0] });
const seVe = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();

test('en grande va todo lo sumado hasta el corte, y la última semana cerrada debajo; confirmados y probables no se nombran', () => {
  const [x] = dengue([SE(), TOTAL(), FIRMES]);
  assert.deepEqual([x.grande, x.acumulado, x.enSemana], ['125.296', '1 nov–29 dic; parcial', '13–19 dic: van 22.231']);
  assert.match(x.largo, /^1 nov–29 dic; puede subir; van 22\.231 del 13 al 19 dic; puede subir/);
  assert.doesNotMatch(JSON.stringify([x.grande, x.que, x.corto, x.extra, x.acumulado, x.enSemana, x.velocidad, x.largo]), /confirmad|probable/i);
});

test('el cambio sigue siendo entre semanas completas, aunque la suma llegue hasta hoy', () => {
  const con = dengue([SE(), TOTAL()])[0], sin = dengue([SE()])[0];
  assert.match(con.velocidad, /vs\. 2 sem\. antes, al 12 dic$/);
  assert.equal(con.velocidad, sin.velocidad);
  const [a, b] = [dengue([SE(), TOTAL()], 'temporada')[0], dengue([SE()], 'temporada')[0]];
  assert.deepEqual([a.grande, a.acumulado, b.grande, b.acumulado], ['125.296', '1 nov–29 dic; parcial', '125.045', '1 nov–26 dic; parcial']);
  assert.deepEqual([a.velocidad, a.variacion, a.cambio], [b.velocidad, b.variacion, b.cambio]);
  for (const p of ['mes', 'semana']) {
    const x = dengue([SE(), TOTAL()], p)[0];
    assert.deepEqual([x.grande, x.desdeNov, x.enSemana], [dengue([SE()], p)[0].grande, '', ''], `${p}: lo de «Hoy» no se queda`);
  }
});

test('sin el total de hoy, o si se quedó atrás, suma las semanas de su historia; sin historia, queda la semana', () => {
  for (const l of [[SE()], [SE(), TOTAL({ estado: 'atrasado', motivo: 'La sala llega hasta el 20/12' })]]) assert.deepEqual([dengue(l)[0].grande, dengue(l)[0].acumulado], ['125.045', '1 nov–26 dic; parcial']);
  const [x] = dengue([SE({ serie: undefined })]);
  assert.deepEqual([x.grande, x.extra, x.enSemana], ['22.231', 'del 13 al 19 dic; puede subir', undefined]);
  const viejo = dengue([SE({ estado: 'atrasado', motivo: 'La sala llega hasta el 20/12' }), TOTAL()])[0];
  assert.deepEqual([viejo.viejo, viejo.grande], [true, '22.231']);
});

const pie = (l, periodo) => { const f = filasDe(l); return seVe(deQueFecha(conPeriodo(conSemaforo(cincoTemas(f), f), f, periodo)[0].numeros)); };
test('en la sala, cada suma dice hasta qué día llega', () => {
  const diarrea = SE({ id: 'diarreas-se:PE', nombre: 'Episodios de diarrea de la SE 49, del 06/12 al 12/12', serie: { desde: '2026-10-11', dias: 7, valores: VALORES.slice(0, 10), incompletos: 1 } });
  assert.match(pie([SE(), TOTAL(), diarrea], 'hoy'), /^Casos parciales desde el 1 nov, al 29 dic; diarrea, al 19 dic/);
  const cerrada = { desde: '2026-10-11', dias: 7, valores: VALORES, incompletos: 0 };
  assert.match(pie([SE({ serie: cerrada })], 'hoy'), /^Casos desde el 1 nov, al 26 dic/);
});

test('en la sala, la que no tiene su total se nombra aparte: su número es de una semana', () => {
  const lepto = SE({ id: 'leptospirosis-se:PE', nombre: 'Casos de leptospirosis de la SE 50, del 13/12 al 19/12', serie: undefined });
  const dice = (...l) => pie(l, 'hoy');
  assert.equal(dice(SE(), TOTAL(), lepto), 'Casos parciales desde el 1 nov, al 29 dic; leptospirosis, solo la última semana');
  assert.equal(dice(SE(), TOTAL()), 'Casos parciales desde el 1 nov, al 29 dic');
  assert.match(pie([SE(), TOTAL(), lepto], 'temporada'), /^Leptospirosis, solo la última semana; /, 'y no «en el año»');
  assert.doesNotMatch(pie([SE(), TOTAL(), lepto], 'temporada'), /leptospirosis[^;]*en el año/i);
  assert.match(dice(lepto), /^Casos de la última semana$/);
});

test('cuando el total deja de darse, la tarjeta lo dice y la ventana da el motivo', () => {
  const [x] = dengue([SE({ serie: { desde: '2026-10-11', dias: 7, valores: VALORES.with(9, null), incompletos: 2 } })]);
  assert.deepEqual([x.grande, x.extra, x.desdeNov], ['22.231', 'del 13 al 19 dic; puede subir; sin total desde nov', undefined]);
  assert.match(x.largo, /no se da el total desde noviembre\. Falta una semana/);
});

test('en la sala, junto a una cifra del año, la suma dice que es desde noviembre', () => {
  const anual = { id: 'leptospirosis', que: 'casos de leptospirosis en 2026', boletin: true, hay: true, extra: 'acumulado' }, [con] = dengue([SE(), TOTAL()]);
  assert.equal(seVe(deQueFecha([con, anual])), 'Dengue: casos parciales desde el 1 nov, al 29 dic');
  assert.equal(String(deQueFecha([anual])), '');
});

test('al abrir el tema, los departamentos dicen que son de una semana y no partes del total', () => {
  const lima = SE({ id: 'dengue-se:15', valor: 7218, serie: undefined, ambito: { nivel: 'departamento', codigo: '15', nombre: 'Lima' } });
  const abierto = (...l) => { const f = filasDe(l); return seVe(detalleTema(conSemaforo(cincoTemas(f), f)[0], leeCapas(f), AHORA, f)); };
  assert.match(abierto(SE(), TOTAL(), lima), /Semana 13–19 dic: Lima 7218/);
  const [x, f] = dengue([SE(), TOTAL(), lima]), [y, g] = dengue([SE({ serie: undefined }), lima]);
  assert.match(seVe(listaDe(x, f, AHORA)), /^Semana 13–19 dic: Todos Lima 7218/);
  assert.match(seVe(listaDe(y, g, AHORA)), /^Todos Lima 7218/);
  const ira = (id, mas) => SE({ id, nombre: 'Episodios de infección respiratoria de la SE 50, del 13/12 al 19/12', ...mas });
  const h = filasDe([ira('respiratorias-se:PE'), ira('respiratorias-razon:15', { valor: 4200, serie: undefined, ambito: { nivel: 'departamento', codigo: '15', nombre: 'Lima' } })]);
  const r = conSemaforo(cincoTemas(h), h).flatMap((t) => [...t.numeros, ...t.despues]).find((n) => n.id === 'respiratorias');
  assert.ok(r.suma, 'va desde noviembre');
  assert.match(seVe(listaDe(r, h, AHORA)), /Lima 42/);
  assert.doesNotMatch(seVe(listaDe(r, h, AHORA)), /^Semana/, 'esas cifras son del año');
  assert.doesNotMatch(abierto(SE({ serie: undefined }), lima), /Semana 13–19 dic:/, 'sin total, el número grande ya es de esa semana');
});

test('pasar del total a una semana, o al revés, no es un cambio de la cifra', () => {
  const suma = [SE(), TOTAL()], sola = [SE({ serie: undefined })];
  for (const p of ['hoy', 'temporada']) {
    const foto = (l) => { const f = filasDe(l); return E.foto(conPeriodo(conSemaforo(cincoTemas(f), f), f, p)); };
    const cambia = (a, b) => E.compara(foto(a), foto(b), AHORA).filter((x) => x.tipo === 'numero' && x.id === 'dengue').map(E.diceCambio).join();
    assert.doesNotMatch(cambia(suma, sola) + cambia(sola, suma), /antes decía/, p);
    assert.equal(cambia(suma, [SE(), TOTAL({ valor: 125300 })]), '125.300, antes decía 125.296');
  }
});

test('las de cada semana suman lo que va de la última, solo si es la que sigue', () => {
  const serie = { desde: '2026-11-01', dias: 7, valores: [100, 100, 100, 100, 100, 90], incompletos: 1 };
  const con = (dias) => aHoyDe('diarreas', [fila('diarreas-se', 90, { serie }), fila('diarreas-avance', 40, { nombre: `Episodios de diarrea hasta ahora de la SE 50, ${dias}: puede subir` })].map(conFamilia));
  assert.deepEqual([con('del 13/12 al 19/12').valor, con('del 13/12 al 19/12').hasta], [630, '2026-12-19']);
  assert.deepEqual([con('del 20/12 al 26/12').valor, con('del 06/12 al 12/12').valor], [590, 590], 'ni saltar una semana ni contarla dos veces');
});

test('en enero, la cuenta que llega a diciembre no salta de año', () => {
  const de = (al, datosHasta) => aHoyDe('dengue', [TOTAL({ nombre: `Casos de dengue del 01/11 al ${al}, confirmados y probables: puede subir`, datosHasta })].map(conFamilia)).hasta;
  assert.deepEqual([de('02/01', '2027-01-04T13:00:00Z'), de('31/12', '2027-01-04T13:00:00Z')], ['2027-01-02', '2026-12-31']);
});

test('la ventana dice cuántos aporta cada tipo, hasta hoy y en la última semana cerrada', () => {
  const [x, f] = dengue([SE(), TOTAL(), FIRMES, FIRMES_SE()]), dice = seVe(detalleTipos(x, f));
  assert.match(dice, /Hasta hoy, 1 nov–29 dic 57\.852 \(46 %\) 67\.444 \(54 %\) 125\.296/);
  assert.match(dice, /Semana 13–19 dic, puede subir 7533 \(3\d %\) 14\.698 \(6\d %\) 22\.231/);
  assert.match(dice, /sospechoso/);
});

test('con 1 a 4 de un tipo no se dan los números: se sabrían restando; sin separar, no hay cuadro', () => {
  const [x, f] = dengue([SE(), TOTAL(), FIRMES, FIRMES_SE(22228)]);
  assert.doesNotMatch(seVe(detalleTipos(x, f)), /22\.228|Semana 13/);
  const [y, g] = dengue([SE(), TOTAL(), fila('dengue-a-hoy-confirmados', 3, { denominador: 125296 })]);
  assert.equal(seVe(detalleTipos(y, g)), '');
  const [w, k] = dengue([SE(), TOTAL(), FIRMES_SE()]);
  assert.match(seVe(detalleTipos(w, k)), /Total Semana 13–19 dic, puede subir 7533/, 'sin los de todo el periodo, queda la semana');
  const [z, h] = dengue([SE(), TOTAL()]);
  assert.equal(String(detalleTipos(z, h)), '');
});
