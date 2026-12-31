// «Alimentos y cosechas»: cada cifra que se ve, contra la que sale de precios.json con una cuenta aparte.
//   node --test python/tests/js/tablero-alimentos-cifras.test.mjs
// De la página se usa solo lo que dibuja. Lo que se espera se calcula aquí, desde el archivo y sin sus funciones: si la cuenta de la página
// cambia, esta no cambia con ella. ``AUDITA=1`` escribe cuántas cifras se compararon en cada sitio.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/publico/', PUBLICO);
const { revisa } = await import(new URL('alimentos-documento.js', JS));
const { estaSemana, fichaDeAlimento, titular } = await import(new URL('alimentos-ficha.js', JS));
const { nota } = await import(new URL('alimentos-notas.js', JS));
const { departamento, metodo, secciones } = await import(new URL('alimentos-vistas.js', JS));
const { VACIA } = await import(new URL('../pantallas-suyas.js', JS));
/** Lo que la vista de la persona le pasa a la página si no eligió nada, sin los dos archivos que la completan. */
const DEL_MES = { suya: { ...VACIA, periodo: 'mes' }, per: { es: null, falla: '' }, extra: { es: null, falla: '' } };
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, PUBLICO), 'utf8'));
const CRUDO = lee('assets/tablero/alimentos/precios.json'), PAIS = lee('assets/peru-map.json'), DOC = revisa(structuredClone(CRUDO));
const AHORA = Date.parse('2026-12-30T15:00:00Z');
const NOMBRE = { '01': 'Amazonas', '02': 'Áncash', '03': 'Apurímac', '04': 'Arequipa', '05': 'Ayacucho', '06': 'Cajamarca', '07': 'Callao', '08': 'Cusco', '09': 'Huancavelica', 10: 'Huánuco', 11: 'Ica', 12: 'Junín', 13: 'La Libertad', 14: 'Lambayeque', 15: 'Lima', 16: 'Loreto', 17: 'Madre de Dios', 18: 'Moquegua', 19: 'Pasco', 20: 'Piura', 21: 'Puno', 22: 'San Martín', 23: 'Tacna', 24: 'Tumbes', 25: 'Ucayali' };

// --- Lo que se espera: la cuenta aparte --------------------------------------------------------------------------------------

const PESA = { Leche: 0.395, Aceite: 0.83 }; // kilos de una lata de leche y de una botella de aceite: la fuente da el precio del envase
const DICE = { Leche: 'la lata de 395 g', Aceite: 'la botella de 900 ml' }, CORTO = { Leche: 'lata', Aceite: 'botella' };
const suma = (l) => l.reduce((a, b) => a + b, 0);
const mediana = (l) => { const o = [...l].sort((a, b) => a - b), m = o.length / 2; return o.length % 2 ? o[Math.floor(m)] : (o[m - 1] + o[m]) / 2; };
function cuentaDe(d) {
  const partes = Object.entries(d.conjunto.kilos).map(([n, anio]) => {
    const { precio, mes } = d.alimentos.find((x) => x.n === n), hoy = (anio / 12) * (precio / (PESA[n] ?? 1));
    return { n, mes, hoy, sube: hoy - hoy / (1 + mes / 100) };
  });
  const hoy = suma(partes.map((x) => x.hoy)), sube = suma(partes.map((x) => x.sube));
  return { hoy, sube, cambio: (100 * sube) / (hoy - sube), empuja: partes.sort((a, b) => b.sube - a.sube) };
}
const CUENTA = new Map(CRUDO.departamentos.filter((d) => d.conjunto).map((d) => [d.codigo, cuentaDe(d)]));
const ORDEN = [...CUENTA].sort((a, b) => b[1].cambio - a[1].cambio), CRITICOS = ORDEN.filter(([, x]) => x.cambio >= 10), VIGILADOS = ORDEN.filter(([, x]) => x.cambio >= 5 && x.cambio < 10);
const MUDOS = CRUDO.departamentos.filter((d) => !d.conjunto).map((d) => NOMBRE[d.codigo]).sort((a, b) => a.localeCompare(b, 'es'));
const crudo = (codigo) => CRUDO.departamentos.find((d) => d.codigo === codigo), delPais = (n) => CRUDO.alimentos.find((x) => x.n === n);

// --- Lo que se ve ----------------------------------------------------------------------------------------------------------

const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/&nbsp;|\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
/** «▼ −2,4 %» → −2,4. «sin cambio» → 0. «sin dato» → null. Los miles van con punto. */
function cifra(t) {
  if (/sin dato/.test(t)) return null;
  if (/sin cambio/.test(t)) return 0;
  const m = /([−+-]?)\s*(\d[\d.]*(?:,\d+)?)/.exec(t);
  return m && (/[−-]/.test(m[1]) ? -1 : 1) * Number(m[2].replace(/\.(?=\d{3})/g, '').replace(',', '.'));
}
const pinta = (elegida, orden = 'precio') => secciones({ doc: DOC, elegida, orden, marcado: '', ahora: AHORA, geo: { pais: PAIS, falla: '' }, ...DEL_MES }, (lista, todas) => ({ son: todas, pie: '' }));
const mapaDe = (elegida) => {
  const h = String(pinta(elegida)['ali-mapa'].cuerpo), marcas = [...h.matchAll(/<text[^>]*tb-marca[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]);
  const zonas = [...h.matchAll(/<path d="[^"]*" class="tb-z(t(\d)|sd)[^"]*"[^>]*data-depto="(\d\d)"[^>]*><title>([^<]*)<\/title>/g)].map((m) => ({ tono: m[2] === undefined ? null : Number(m[2]), codigo: m[3], dice: plano(m[4]) }));
  const leyenda = new Map([...h.matchAll(/tb-m-t(\d)"><\/i>([^<]*)</g)].map((m) => [Number(m[1]), plano(m[2])]));
  return { h, zonas, marcas, leyenda };
};
const filas = (h) => [...String(h).matchAll(/<tr><th scope="row">([^]*?)<\/th>([^]*?)<\/tr>/g)].map((m) => [plano(m[1]), ...[...m[2].matchAll(/<td[^>]*>([^]*?)<\/td>/g)].map((c) => plano(c[1]))]);

// --- El cotejo -------------------------------------------------------------------------------------------------------------

const DEL_ARCHIVO = 0.005; // el archivo trae los cambios con dos decimales: 11,248 llega como 11,25 y se lee 11,3
/** Junta todo lo que no cuadra antes de fallar: una lista entera se arregla de una vez. Lo mostrado vale si es el redondeo de lo esperado. */
function cotejo(sitio) {
  const mal = [];
  let van = 0;
  const igual = (que, visto, espera) => { van++; if (visto !== espera) mal.push(`${que}: se ve «${visto}» y sale «${espera}»`); };
  const cerca = (que, visto, espera, dec = 0) => {
    van++;
    const bien = visto === null || espera === null ? visto === espera : Math.abs(visto - espera) <= 0.5 * 10 ** -dec + DEL_ARCHIVO + 1e-6;
    if (!bien) mal.push(`${que}: se ve ${visto} y sale ${espera === null ? 'sin dato' : espera.toFixed(dec + 2)}`);
  };
  const cierra = () => { if (process.env.AUDITA) console.log(`AUDITA ${sitio}: ${van - mal.length} de ${van}`); assert.deepEqual(mal, [], sitio); };
  return { igual, cerca, cierra };
}
const listaDe = (t) => t.replace(/ e (?=I)/, ' y ').split(/, | y /);

test('el costo publicado de cada departamento sale de sus kilos y sus precios, con lo que aporta cada alimento', () => {
  const c = cotejo('costo en el archivo');
  for (const [codigo, x] of CUENTA) {
    const { conjunto: j } = crudo(codigo);
    c.cerca(`${NOMBRE[codigo]}, cambio`, j.cambio, x.cambio, 1);
    c.cerca(`${NOMBRE[codigo]}, soles`, j.costo, x.hoy, 1);
    c.cerca(`${NOMBRE[codigo]}, alza en soles`, j.mas, x.sube, 1);
    j.empuja.forEach(([n, mes, soles], k) => {
      c.igual(`${NOMBRE[codigo]}, aporta ${k + 1}º`, n, x.empuja[k].n);
      c.cerca(`${NOMBRE[codigo]}, ${n}`, mes, x.empuja[k].mes, 2);
      c.cerca(`${NOMBRE[codigo]}, soles de ${n}`, soles, x.empuja[k].sube, 1);
    });
  }
  c.cierra();
});

test('el titular, la tarjeta, la tira plegada y la nota dicen los mismos departamentos y las mismas cifras', () => {
  const c = cotejo('titular, tarjeta, tira y nota del costo'), criticos = CRITICOS.map(([k]) => NOMBRE[k]), [codigo, x] = ORDEN[0], juntos = ORDEN.filter(([, y]) => Math.round(y.cambio) === Math.round(x.cambio)), vista = pinta('')['ali-criticas'];
  const frase = plano(titular({ doc: DOC, ahora: AHORA, ...DEL_MES })), tarjeta = plano(/<li class="tb-tema ali-critica">([^]*?)<\/li>/.exec(vista.cuerpo)[1]);
  c.igual('titular, sin dato', listaDe(/Sin dato: ([^.]*)\./.exec(frase)[1]).join(), MUDOS.join());
  c.cerca('tarjeta, cuántos', cifra(/persona: (\d+) departamentos/.exec(tarjeta)[1]), criticos.length);
  c.igual('tarjeta, el mayor', /Mayor variación mensual: (.*?) i ▲/.exec(tarjeta)[1], juntos.map(([k]) => NOMBRE[k]).join(' y '));
  c.cerca('tarjeta, cifra', cifra(/▲ \+\d+ %/.exec(tarjeta)[0]), x.cambio);
  const otros = [...tarjeta.split('También en nivel crítico')[1].split('. ')[0].matchAll(/([A-ZÁ][^,(:]*?) \((\+\d+ %)\)/g)];
  c.igual('tarjeta, los demás críticos', otros.map((m) => m[1].replace(/^y /, '')).join(), criticos.slice(juntos.length).join());
  otros.forEach((m, k) => c.cerca(`tarjeta, ${m[1]}`, cifra(m[2]), CRITICOS[k + juntos.length][1].cambio));
  c.cerca('tarjeta, en vigilancia', cifra(/otros (\d+), en el mapa/.exec(tarjeta)[1]), VIGILADOS.length);
  c.igual('tarjeta, de cuántos', /Son (\d+ de \d+) departamentos con dato/.exec(tarjeta)[1], `${criticos.length} de ${CUENTA.size}`);
  c.igual('tarjeta, sin precio', listaDe(/Sin precio suficiente: ([^.]*)\./.exec(tarjeta)[1]).join(), MUDOS.join());
  c.igual('tira plegada', listaDe(/En nivel crítico: (.*)$/.exec(vista.resumen()[0][1])[1]).join(), criticos.join());
  c.cerca('tira plegada, cifra', cifra(vista.resumen()[0][0]), x.cambio);
  const dice = Object.fromEntries(nota(DOC, 'conjunto').lineas.map(([que, t]) => [que, plano(t)])), leer = [...dice['Cómo leerlo'].matchAll(/S\/ (\d+)/g)].map((m) => Number(m[1]));
  [x.hoy - x.sube, x.hoy, 4 * x.sube].forEach((v, k) => c.cerca(`nota, soles ${k + 1}`, leer[k], v));
  const [, n, s, de, sin, con] = /^(.*?): S\/ ([\d,]+) de los S\/ ([\d,]+) .* variado (\S+) % en lugar de (\S+) %/.exec(dice['Qué lo explica']);
  c.igual('nota, alimento', n, x.empuja[0].n);
  c.cerca('nota, soles del alimento', cifra(s), x.empuja[0].sube, 1);
  c.cerca('nota, alza', cifra(de), x.sube, 1);
  c.cerca('nota, sin esa alza', cifra(sin), (100 * (x.sube - x.empuja[0].sube)) / (x.hoy - x.sube));
  c.cerca('nota, con ella', cifra(con), x.cambio);
  for (const [, que, kilos] of dice['Qué alimentos incluye'].split('mes: ')[1].matchAll(/([a-záéíóúñ ]+?) (\d+(?:,\d)?)(?=, | y |\.)/g)) {
    const [, anio] = Object.entries(crudo(codigo).conjunto.kilos).find(([k]) => k.toLowerCase() === que.replace(/^ ?y /, '').trim());
    c.cerca(`nota, kilos de ${que}`, cifra(kilos), anio / 12, 1);
  }
  c.cierra();
});

test('en el límite están solo los críticos que con la otra fuente no llegan a 10 %, y son los mismos en la tarjeta, el mapa y el detalle', () => {
  const van = CRITICOS.map(([k]) => k).filter((k) => crudo(k).conjunto.otraFuente < 10), nombres = van.map((k) => NOMBRE[k]).join();
  const tarjeta = plano(pinta('')['ali-criticas'].cuerpo), detalle = (k) => plano(departamento({ doc: DOC, depto: k, ahora: AHORA }));
  assert.equal(nombres, 'Pasco,Lambayeque');
  assert.equal([.../no llegan a 10 %: ([^.]*)\./.exec(tarjeta)[1].matchAll(/([A-ZÁ][^(,]*?) \(\+9,5 %\)/g)].map((m) => m[1]).join(), nombres);
  assert.deepEqual(mapaDe('costo').zonas.filter((z) => /en el límite/.test(z.dice)).map((z) => z.codigo).sort(), [...van].sort());
  assert.deepEqual(CRUDO.departamentos.map((d) => d.codigo).filter((k) => /crítico, en el límite: \+9,5 % con los precios diarios del SISAP/.test(detalle(k))).sort(), [...van].sort());
});

/** A qué tramo pertenece un valor, con los cortes escritos en la leyenda. */
const TRAMO = {
  conjunto: (v) => [v >= 10 ? '10 % o más, crítico' : v >= 5 ? '5 a 10 %, en vigilancia' : v >= 0.5 ? 'Hasta 5 %, sin alerta' : 'No subió'][0],
  precio: (v) => ['Estable o bajó', 'Hasta 10 %', '10 a 20 %', '20 a 30 %', '30 a 50 %', 'Más de 50 %'][[0.5, 10, 20, 30, 50].filter((k) => v > k).length],
  envio: (v) => ['No envió menos', 'Hasta 500 t menos', '500 a 1 000', '1 000 a 2 000', 'Más de 2 000 t menos'][[0, 500, 1000, 2000].filter((k) => -v > k).length],
};
/** En el de los envíos no se nombran: su nota dice qué significa no tener color. */
function cotejaMudos(c, cual, h, zonas) {
  const nombrados = /Sin dato en \d+ departamentos: (.*?)\. Ver por qué/.exec(plano(h))?.[1] ?? '';
  c.igual(`${cual}: quiénes no tienen color`, listaDe(nombrados).sort().join(), zonas.filter((z) => z.tono === null).map((z) => NOMBRE[z.codigo]).sort().join());
}
const COMO_ES = { escrita: (v) => v, dec: 0 };
/** Cada departamento del mapa: su cifra escrita, el tramo de su color y lo que dice al pasar el puntero. ``espera(codigo)``: el valor, o null sin dato. */
function cotejaMapa(c, elegida, tipo, espera, { escrita, dec } = COMO_ES) {
  const { h, zonas, marcas, leyenda } = mapaDe(elegida), cual = elegida || 'costo', conDato = zonas.filter((z) => z.tono !== null);
  c.igual(`${cual}: departamentos dibujados`, zonas.length, 25);
  for (const z of zonas) c.igual(`${cual}, ${NOMBRE[z.codigo]}, con dato`, z.tono !== null, espera(z.codigo) !== null);
  c.igual(`${cual}: cifras escritas`, marcas.length, conDato.length);
  conDato.filter((z) => espera(z.codigo) !== null).forEach((z) => {
    const v = espera(z.codigo);
    c.cerca(`${cual}, ${NOMBRE[z.codigo]}, cifra del mapa`, cifra(marcas[conDato.indexOf(z)]), escrita(v), dec);
    c.igual(`${cual}, ${NOMBRE[z.codigo]}, color`, leyenda.get(z.tono), TRAMO[tipo](v));
  });
  if (tipo !== 'envio') cotejaMudos(c, cual, h, zonas);
  return zonas;
}

test('el mapa del costo pinta y escribe la cuenta de cada departamento, y el puntero dice los mismos soles', () => {
  const c = cotejo('mapa del costo'), zonas = cotejaMapa(c, 'costo', 'conjunto', (k) => CUENTA.get(k)?.cambio ?? null);
  for (const z of zonas.filter((y) => CUENTA.has(y.codigo))) {
    const x = CUENTA.get(z.codigo), [, pct, nivel, hoy, mas] = /: (\S+) % en el mes, (.*?); S\/ (\d+) en diciembre, S\/ (\d+) más/.exec(z.dice);
    c.cerca(`${z.dice.slice(0, 14)}, %`, cifra(pct), x.cambio, 1);
    c.igual(`${z.dice.slice(0, 14)}, nivel`, nivel.split(', en el límite')[0], NIVEL(x.cambio));
    c.cerca(`${z.dice.slice(0, 14)}, soles`, cifra(hoy), x.hoy);
    c.cerca(`${z.dice.slice(0, 14)}, alza`, cifra(mas), x.sube);
  }
  c.cierra();
});

const clave = (n) => n.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ /g, '-');
const VISTAS = [...String(pinta('')['ali-mapa'].junto).matchAll(/<option value="([^"]*)"[^>]*>([^<]*)</g)].map((m) => [m[1], m[2]]);

test('cada mapa de un alimento pinta su cambio del mes y el puntero dice su precio, por unidad de venta', () => {
  const c = cotejo('mapas de cada alimento'), son = VISTAS.filter(([, t]) => / precio en el mes$/.test(t)).map(([, t]) => t.split(':')[0]);
  const cuantos = new Map();
  for (const d of CRUDO.departamentos) for (const x of d.alimentos) if (Number.isFinite(x.mes)) cuantos.set(x.n, (cuantos.get(x.n) ?? 0) + 1);
  c.igual('qué alimentos tienen mapa', [...son].sort().join(), [...cuantos].filter(([, k]) => k >= 5).map(([n]) => n).sort().join());
  for (const n of son) {
    const de = (k) => crudo(k).alimentos.find((x) => x.n === n);
    for (const z of cotejaMapa(c, clave(n), 'precio', (k) => de(k)?.mes ?? null).filter((y) => y.tono !== null)) {
      const [, soles, unidad] = /; S\/ ([\d,]+) (el kilo|la lata de 395 g|la botella de 900 ml)/.exec(z.dice) ?? [];
      c.cerca(`${n}, ${NOMBRE[z.codigo]}, precio`, cifra(soles ?? 'sin dato'), de(z.codigo).precio, 2);
      c.igual(`${n}, ${NOMBRE[z.codigo]}, unidad`, unidad, DICE[n] ?? 'el kilo');
    }
  }
  c.cierra();
});

test('el mapa y la tarjeta de lo que llega a Lima cuentan las mismas toneladas y nombran a los que más dejaron de enviar', () => {
  const c = cotejo('arroz que llega a Lima'), x = CRUDO.criticas.find((k) => k.tipo === 'envio'), de = (k) => x.envios.find((e) => e.departamento === k);
  cotejaMapa(c, `${clave(x.alimento)}-a-lima`, 'envio', (k) => (de(k) ? de(k).hoy - de(k).antes : null), { escrita: (v) => v / 1000, dec: 1 });
  const t = plano([...String(pinta('')['ali-criticas'].cuerpo).matchAll(/<li class="tb-tema ali-critica">([^]*?)<\/li>/g)].at(-1)[1]);
  c.cerca('tarjeta, %', cifra(/[▲▼] (\S+ %)/.exec(t)[1]), (-100 * x.menos) / (x.toneladas + x.menos));
  const bajan = x.envios.filter((e) => e.hoy < e.antes).sort((a, b) => a.hoy - a.antes - (b.hoy - b.antes)), nombra = [...t.split('Menor envío desde')[1].matchAll(/([A-ZÁ][^,(]*?) \((\S+ %|sin registro este año)\)/g)];
  c.igual('tarjeta, quiénes', nombra.map((m) => m[1].replace(/^y /, '')).join(), bajan.map((e) => NOMBRE[e.departamento]).join());
  nombra.forEach((m, k) => { const e = bajan[k]; if (e.hoy) c.cerca(`tarjeta, ${m[1]}`, cifra(m[2]), 100 * (e.hoy / e.antes - 1)); else c.igual(`tarjeta, ${m[1]}`, m[2], 'sin registro este año'); });
  const leer = plano(nota(DOC, x.id).lineas[0][1]);
  c.cerca('nota, un año', cifra(/llegó (\S+) %/.exec(leer)[1]), Math.abs(x.cambio));
  c.cerca('nota, frente a noviembre', cifra(/noviembre, el ingreso varió (\S+) %/.exec(leer)[1]), x.mes);
  c.cierra();
});

const SIN_ROTULO = / \((?:lata|botella)\)| Lima y Callao| sube y llega menos/g, alFinal = (v, signo) => (Number.isFinite(v) ? signo * v : Infinity);
function cotejaIngreso(c, x, rotulo, llega) {
  c.cerca(`${x.n}, llega a Lima`, cifra(llega), x.lima?.mes ?? null);
  c.igual(`${x.n}, sube y llega menos`, /sube y llega menos/.test(rotulo), x.mes >= 10 && x.lima?.mes <= -5);
}
test('la lista va del que más subió al que menos, o del que menos llega a Lima, con las cifras del archivo, y cada mes es la mediana de sus ciudades', () => {
  const c = cotejo('lista del país'), l = filas(pinta('')['ali-alimentos'].cuerpo), porOrden = { precio: (x) => alFinal(x.mes, -1), lima: (x) => alFinal(x.lima?.mes, 1) };
  for (const [orden, vale] of Object.entries(porOrden)) {
    const ven = filas(pinta('', orden)['ali-alimentos'].cuerpo).map(([n]) => vale(delPais(n.replace(SIN_ROTULO, ''))));
    c.igual(`orden por ${orden}`, ven.join(), [...CRUDO.alimentos].map(vale).sort((a, b) => (a === b ? 0 : a - b)).join());
  }
  for (const [rotulo, sem, mes, anio, soles, llega] of l) {
    const n = rotulo.replace(SIN_ROTULO, ''), x = delPais(n);
    c.cerca(`${n}, semana`, cifra(sem), x.semana?.cambio ?? null, 1);
    c.cerca(`${n}, mes`, cifra(mes), x.mes);
    c.cerca(`${n}, año`, cifra(anio), x.anual ?? null);
    c.cerca(`${n}, precio`, cifra(soles), x.precio, 2);
    cotejaIngreso(c, x, rotulo, llega);
    c.igual(`${n}, unidad`, / \((lata|botella)\)/.exec(rotulo)?.[1], CORTO[n]);
    if (x.nota === 'mercados') continue; // el pescado sale de mercados y no de ciudades
    const ciudades = CRUDO.departamentos.flatMap((d) => CRUDO.porCiudad[d.codigo]?.[n]?.map(([, v]) => v) ?? d.alimentos.filter((y) => y.n === n && Number.isFinite(y.mes)).map((y) => y.mes));
    c.cerca(`${n}, mediana de ${ciudades.length} ciudades`, x.mes, mediana(ciudades), 1);
  }
  c.cierra();
});

const parejas = (t) => [...t.matchAll(/([A-ZÁ][^,(.:]*?) \((\d+) %\)/g)].map((m) => m[1].replace(/^y /, '') + m[2]).join(), deben = (l) => l.map(([k, v]) => NOMBRE[k] + Math.round(v)).join();
function cotejaFicha(c, x) {
  const t = plano(String(fichaDeAlimento({ doc: DOC, elegida: '', ficha: x.n, ahora: AHORA })).replace(/<option[^]*?<\/option>/g, '')), [precio, volumen, origen, cosecha] = t.split(/Precio al consumidor|Cuánto llega a Lima|De dónde llega|Producción (?=[▲▼s]|Sin)/).slice(1);
  c.cerca(`${x.n}, precio`, cifra(/S\/ ([\d,]+)/.exec(precio)[1]), x.precio, 2);
  c.cerca(`${x.n}, mes`, cifra(/En el mes: ([^.]*)\./.exec(precio)[1]), x.mes);
  c.cerca(`${x.n}, año`, cifra(/En un año: ([^.]*)\./.exec(precio)[1]), x.anual ?? null);
  c.igual(`${x.n}, con ingreso a Lima`, / t en diciembre/.test(volumen), Boolean(x.lima));
  if (x.lima) {
    c.cerca(`${x.n}, toneladas`, cifra(volumen), x.lima.toneladas);
    c.cerca(`${x.n}, ingreso en el mes`, cifra(/noviembre: ([^.]*)\./.exec(volumen)[1]), x.lima.mes);
    c.cerca(`${x.n}, ingreso en un año`, cifra(/un año: ([^.]*)\./.exec(volumen)[1]), x.lima.anual);
    c.igual(`${x.n}, de dónde llega`, parejas(origen), deben(x.lima.origen));
  }
  if (x.produccion) { c.cerca(`${x.n}, producción`, cifra(cosecha.split('frente')[0]), x.produccion.cambio); c.igual(`${x.n}, quién produce`, parejas(cosecha.split('más producen:')[1]), deben(x.produccion.principales)); }
}
test('la ficha de cada alimento y lo de esta semana dicen lo del archivo', () => {
  const c = cotejo('fichas y semana'), t = plano(estaSemana({ doc: DOC })), sem = CRUDO.alimentos.filter((x) => x.semana).map((x) => [x.n, x.semana.cambio]);
  CRUDO.alimentos.forEach((x) => cotejaFicha(c, x));
  for (const [que, l] of [['subió', sem.filter(([, v]) => v >= 0.5).sort((a, b) => b[1] - a[1])], ['bajó', sem.filter(([, v]) => v <= -0.5).sort((a, b) => a[1] - b[1])]]) {
    const ven = t.split(`Lo que más ${que}`)[1].split('.')[0].split(': ')[1].split(';').map((y) => /^ ?(.*?) [▲▼] (.*)$/.exec(y).slice(1));
    ven.forEach(([n, v], k) => { c.igual(`semana, ${que} ${k + 1}º`, n, l[k][0]); c.cerca(`semana, ${n}`, cifra(v), l[k][1], 1); });
  }
  c.cierra();
});

const NIVEL = (v) => (v >= 10 ? 'crítico' : v >= 5 ? 'en vigilancia' : 'sin alerta');
function cotejaResumen(c, en, t, x) {
  if (!x) { c.igual(`${en}, sin nivel`, /Sin nivel: .*No significa que esté estable/.test(t), true); return; }
  const [, pct, nivel, hoy, mas] = /básicos: (\S+) % en el mes, (.*?)\. S\/ (\d+) en diciembre, S\/ (\d+) más/.exec(t);
  c.cerca(`${en}, costo`, cifra(pct), x.cambio);
  c.igual(`${en}, nivel`, nivel.split(', en el límite')[0], NIVEL(x.cambio));
  c.cerca(`${en}, soles`, cifra(hoy), x.hoy);
  c.cerca(`${en}, alza`, cifra(mas), x.sube);
}
function cotejaPrecios(c, en, l, d) {
  c.igual(`${en}, alimentos`, l.map(([n]) => n.replace(/ \((lata|botella)\)$/, '')).join(), d.alimentos.map((y) => y.n).join());
  for (const [rotulo, mes, anio, soles] of l) {
    const n = rotulo.replace(/ \((lata|botella)\)$/, ''), y = { mes: null, anual: null, precio: null, ...d.alimentos.find((k) => k.n === n) };
    c.igual(`${en}, ${n}, unidad`, / \((lata|botella)\)$/.exec(rotulo)?.[1], CORTO[n]);
    if (!/pocos días/.test(mes)) c.cerca(`${en}, ${n}, mes`, cifra(mes), y.mes);
    c.cerca(`${en}, ${n}, año`, cifra(anio), y.anual);
    c.cerca(`${en}, ${n}, precio`, cifra(soles), y.precio, 2);
  }
}
function cotejaCiudades(c, en, d) {
  for (const y of d.alimentos.filter((k) => Number.isFinite(k.mes) && CRUDO.porCiudad[d.codigo]?.[k.n])) c.cerca(`${en}, ${y.n}, mediana de sus ciudades`, y.mes, mediana(CRUDO.porCiudad[d.codigo][y.n].map(([, v]) => v)), 1);
}

const CONDIMENTOS = ['Ají', 'Rocoto'];
/** Cada lista, bajo su título: los que restan y los que suman no se pueden cruzar. */
function cotejaCultivos(c, en, h, p) {
  for (const [titulo, van] of [['restaron', p.baja], ['sumaron', p.sube]]) {
    const ul = h.split(`Los que más ${titulo}`)[1].split('</ul>')[0], ven = [...ul.matchAll(/<li><b>([^<]*)<\/b>([^]*?)<\/li>/g)].map((m) => [m[1], cifra(plano(m[2]).split('%')[0])]), deben = van.filter(([n]) => !CONDIMENTOS.includes(n));
    c.igual(`${en}, los que ${titulo}`, ven.map(([n]) => n).join(), deben.map(([n]) => n).join());
    ven.forEach(([n, v], k) => c.cerca(`${en}, ${n}`, v, deben[k][1]));
  }
}

test('el detalle de los 25 departamentos dice lo del archivo: el nivel, los precios y la producción', () => {
  const c = cotejo('detalle de los departamentos');
  for (const d of CRUDO.departamentos) {
    const h = String(departamento({ doc: DOC, depto: d.codigo, ahora: AHORA })), t = plano(h), en = NOMBRE[d.codigo];
    cotejaResumen(c, en, t, CUENTA.get(d.codigo));
    cotejaPrecios(c, en, filas(h), d);
    cotejaCiudades(c, en, d);
    if (d.produccion) c.cerca(`${en}, producción`, cifra(/En conjunto, (.*?) frente/.exec(t)[1]), d.produccion.cambio);
    if (d.produccion) cotejaCultivos(c, en, h, d.produccion);
  }
  c.cierra();
});

const sube20 = (x) => CRUDO.departamentos.filter((d) => d.codigo !== x.departamento).map((d) => [NOMBRE[d.codigo], d.alimentos.find((y) => y.n === x.alimento)?.mes ?? 0]).filter(([, v]) => v >= 20).sort((a, b) => b[1] - a[1]);
/** Lo que cada tarjeta escribe además de su cambio. */
const ADEMAS = {
  precio: (c, en, x, t) => {
    c.cerca(`${en}, mayorista en la tarjeta`, cifra(/mayorista subió (\S+) %/.exec(t)[1]), x.mayorista);
    c.cerca(`${en}, mayorista en la nota`, cifra(/al por mayor subió (\S+) %/.exec(plano(nota(DOC, x.id).lineas[0][1]))[1]), x.mayorista);
  },
  carne: (c, en, x, t) => c.igual(`${en}, dónde más`, [...t.split('También sube 20 % o más en')[1].split('. ')[0].matchAll(/([A-ZÁ][^,(]*?) \((\+\d+) %\)/g)].map((m) => m[1].replace(/^y /, '') + m[2]).join(), sube20(x).map(([n, v]) => `${n}+${Math.round(v)}`).join()),
};
function cotejaTarjeta(c, en, x, t) {
  const [, antes, ahora] = /De S\/ (\S+) a S\/ (\S+) por kilo/.exec(t);
  c.cerca(`${en}, precio de antes`, cifra(antes), x.de, 2);
  c.cerca(`${en}, precio de ahora`, cifra(ahora), x.a, 2);
  ADEMAS[x.tipo](c, en, x, t);
}

test('una alza que sale en una tarjeta es la misma en la ciudad, en el detalle y en su nota', () => {
  const c = cotejo('tarjetas de alzas'), todas = [...String(pinta('')['ali-criticas'].cuerpo).matchAll(/<li class="tb-tema ali-critica">([^]*?)<\/li>/g)].map((m) => [m[1], plano(m[1])]);
  const tarjeta = (x) => todas.find(([h]) => h.includes(`alimentos:${x.id}"`))[1];
  for (const x of CRUDO.criticas.filter((k) => k.tipo !== 'envio')) {
    const en = `${x.alimento} en ${x.ciudad || NOMBRE[x.departamento]}`, suyo = x.ciudad ? CRUDO.porCiudad[x.departamento][x.alimento].find(([n]) => n === x.ciudad)[1] : crudo(x.departamento).alimentos.find((y) => y.n === x.alimento).mes;
    c.cerca(`${en}, contra su precio`, x.cambio, 100 * (x.a / x.de - 1), 0);
    c.cerca(`${en}, contra el departamento`, x.cambio, suyo, 2);
    cotejaTarjeta(c, en, x, tarjeta(x));
  }
  for (const x of CRUDO.riesgo.alimentos) c.cerca(`${x.alimento}, en riesgo y en la lista`, x.mes, delPais(x.alimento).mes, 2);
  const envio = CRUDO.criticas.find((k) => k.tipo === 'envio');
  c.cerca(`${envio.alimento}, un año, en su nota y en la lista`, envio.precio, delPais(envio.alimento).anual, 2);
  c.cierra();
});

test('la fecha de cada fuente es la misma en todas partes, y la página no la cambia por la de hoy', () => {
  const c = cotejo('fechas'), dia = (id) => `${Number(CRUDO.fuentes.find((f) => f.id === id).datosHasta.slice(8))} dic`, s = pinta('');
  c.igual('tarjetas', plano(s['ali-criticas'].cuerpo).match(/al (\d+ dic)$/)[1], dia('precio'));
  c.igual('lista', plano(s['ali-alimentos'].cuerpo).match(/hasta el (\d+ dic)/)[1], dia('precio'));
  c.igual('titular, lo primero', plano(titular({ doc: DOC, ahora: AHORA, ...DEL_MES })).startsWith(`Precios al ${dia('precio')}; hoy pueden ser otros.`), true);
  for (const [vista, fuente] of [['', 'precio'], ['costo', 'precio'], ['limon', 'precio'], ['arroz-a-lima', 'lima']]) c.igual(`mapa ${vista}`, /<p class="tb-nota">([^<]*)</.exec(pinta(vista)['ali-mapa'].cuerpo)[1].includes(`al ${dia(fuente)}`), true);
  for (const [donde, h] of [['lista', s['ali-alimentos'].cuerpo], ['detalle', departamento({ doc: DOC, depto: '15', ahora: AHORA })]]) c.igual(`columna del mes, ${donde}`, plano(h).includes(`Mes al ${dia('precio')}, frente a nov`), true);
  c.igual('arroz', plano(s['ali-criticas'].cuerpo).match(/t del 1 al (\d+ dic)/)[1], dia('lima'));
  c.igual('nota del costo', plano(nota(DOC, 'conjunto').lineas.at(-1)[1]).match(/al (\d+ dic)/)[1], dia('precio'));
  c.igual('método', plano(metodo(DOC)).includes(`mercados mayoristas de Lima (se abre en otra pestaña) (al ${dia('lima')}`), true);
  c.cierra();
});
