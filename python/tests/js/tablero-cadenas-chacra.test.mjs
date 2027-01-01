// «En la chacra»: cuánto calor aguanta cada cultivo, cuánto hace donde se siembra y, solo de la papa, cuánto menos rinde según estudios. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ deHoy, entre, pasados, prepara, primero }, dice, vistas, { aLos, alimentos, alMes, elegido, enElOrigen, momento, pagina, QUIETO }] = await Promise.all(['chacra-modelo', 'chacra-dice', 'chacra-vistas', 'chacra'].map(de));

const sitio = (lugar, nombre, valor, usual, limite, mas = {}) => ({ lugar, nombre, valor, usual, sobre: valor - limite, estado: valor - limite > 0.9 ? 'pasa' : Math.abs(valor - limite) <= 0.9 ? 'en el límite' : 'dentro', usualPasa: usual > limite, seguidas: 7, enEtapa: 12, cuenta: valor - limite > 0.9, ...mas });
const regla = (alimento, limite, lugares, mas = {}) => ({ regla: `${alimento}-calor`, alimento, etapa: 'cuando florece', variable: 'media', limite, unidad: '°C', pierde: null, quePasa: 'Cuajan menos flores.', enElPeru: '', estudio: { cita: 'Alguien 2020', lugar: 'Lima', url: 'https://ejemplo.pe/1' }, fuente: { institucion: 'Estimación de ejemplo', url: 'https://ejemplo.pe' }, hasta: '2026-12-27', lugares, cosechas: [], ...mas });
const cosecha = (lugar, nombre, siembra, mes, parte, valor, menos, mas) => ({ lugar, nombre, siembra, cosecha: mes, parte, valor, usual: 13, sobre: valor - 15, completa: true, pct: (menos + mas) / 2, menos, mas });
const TOMATE = regla('tomate', 25, [sitio('1502', 'Barranca', 26, 20, 25), sitio('1401', 'Chiclayo', 29, 22, 25), sitio('1101', 'Ica', 30, 26, 25), sitio('0401', 'Arequipa', 19, 17, 25)]);
const PAPA = regla('papa', 15, [sitio('1502', 'Barranca', 24, 17, 15, { enEtapa: 0, cuenta: false })], { variable: 'minima', pierde: { pct: -7, menos: -4, mas: -13, por: '°C' }, cosechas: [
  cosecha('1502', 'Barranca', '2026-07', '2026-12', 30, 17, -8, -26), cosecha('1101', 'Ica', '2026-07', '2026-12', 40, 14, 0, 0), cosecha('1502', 'Barranca', '2026-08', '2027-01', 27, 19.5, -18, -58), cosecha('1101', 'Ica', '2026-08', '2027-01', 0.3, 16, -4, -13), cosecha('1502', 'Barranca', '2026-09', '2027-02', 12, 21.5, -26, -84), cosecha('1101', 'Ica', '2026-09', '2027-02', 6, 18, -12, -38)] });
const SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'tomate', nombre: 'Tomate' }, { id: 'limon', nombre: 'Limón' }];
const doc = (limites = [PAPA, TOMATE]) => ({ limites, origenes: [{ departamentos: [{ lugar: '15', nombre: 'Lima' }, { lugar: '14', nombre: 'Lambayeque' }, { lugar: '11', nombre: 'Ica' }, { lugar: '04', nombre: 'Arequipa' }] }] });
const HOY = '2027-01-01', AHORA = Date.parse('2027-01-01T12:00:00Z');
const estado = (alimento, mas = {}, limites) => ({ caja: { isConnected: true }, alimento, chacra: prepara(doc(limites), SON), mes: QUIETO, turno: null, ...mas });
const suyo = (id, limites) => elegido(estado(id, {}, limites));
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');
const P = { quieto: false, ahora: AHORA };

// --- Qué se cuenta --------------------------------------------------------------------------------------------------------

test('van los alimentos con un límite que se mira cada semana; sin ninguno, la vista no se ofrece', () => {
  assert.deepEqual(prepara(doc(), SON).l.map((f) => f.id), ['papa', 'tomate']);
  assert.equal(prepara(doc([regla('tomate', 2, [], { unidad: 'días', variable: 'días bajo el agua' })]), SON), null);
  assert.equal(prepara({ ...doc(), limites: undefined }, SON), null);
});

test('de un alimento con varias reglas va la que se ve en una cosecha; si no, la que se pasa; si no, la de la etapa de ahora', () => {
  const dentro = regla('limon', 35, [sitio('2006', 'Sullana', 33, 31, 35)], { regla: 'fruto' }), flor = regla('limon', 20, [sitio('2006', 'Sullana', 25, 20, 20, { enEtapa: 0, cuenta: false })], { regla: 'flor' }), pasa = regla('limon', 30, [sitio('2006', 'Sullana', 33, 31, 30)], { regla: 'pasa' });
  assert.equal(suyo('limon', [flor, dentro]).regla.regla, 'fruto'); // de noche se pasa, pero ahora no florece
  assert.equal(suyo('limon', [flor, dentro, pasa]).regla.regla, 'pasa');
  assert.deepEqual(suyo('limon', [flor, dentro]).otras.map((r) => r.regla), ['flor']);
  assert.equal(suyo('papa').momentos.length, 3);
});

test('los lugares van del que más lo pasa al que menos, en el mismo orden todos los meses; donde no hay cultivo, al final', () => {
  assert.deepEqual(suyo('tomate').momentos[0].sitios.map((x) => x.nombre), ['Ica', 'Chiclayo', 'Barranca', 'Arequipa']);
  for (const m of suyo('papa').momentos) assert.deepEqual(m.sitios.map((x) => x.nombre), ['Barranca', 'Ica']);
  const sin = regla('tomate', 25, [sitio('1101', 'Ica', 30, 26, 25, { enEtapa: 0, cuenta: false }), sitio('0401', 'Arequipa', 19, 17, 25)]);
  assert.deepEqual(suyo('tomate', [sin]).momentos[0].sitios.map((x) => [x.nombre, x.vivo]), [['Arequipa', true], ['Ica', false]]);
});

test('se abre en el mes de hoy; sin cosecha este mes, en la que sigue; si no hay más, en la última', () => {
  const f = suyo('papa');
  assert.deepEqual(['2026-10-05', '2026-12-31', '2027-01-01', '2027-02-28', '2027-06-01'].map((d) => deHoy(f, d)), [0, 0, 1, 2, 2]);
  assert.equal(deHoy(suyo('tomate'), HOY), 0);
});

test('la noticia es de donde un año normal no lo pasa, aunque en otro lugar haga más calor', () => {
  const m = suyo('tomate').momentos[0], { l, noticia } = pasados(m);
  assert.deepEqual([l.length, noticia.map((x) => x.nombre), primero(m).nombre], [3, ['Chiclayo', 'Barranca'], 'Chiclayo']); // Ica, 30 °C, lo pasa cada año
  const todos = suyo('tomate', [regla('tomate', 25, [sitio('1101', 'Ica', 30, 26, 25), sitio('1103', 'Nazca', 31, 27, 25)])]).momentos[0];
  assert.equal(primero(todos).nombre, 'Nazca'); // si pasa cada año en todos, el que más
  assert.equal(pasados(suyo('papa').momentos[1]).l.map((x) => x.nombre).join(), 'Barranca'); // en Ica, en enero casi no se cosecha
});

test('entre un mes y otro el dibujo va por el medio, y la escala del termómetro no cambia', () => {
  const f = suyo('papa'), [x] = entre(f, 0.5);
  assert.deepEqual([x.valor, x.sobre, x.menos, x.mas], [18.25, 3.25, -13, -42]);
  assert.equal(entre(f, 2), f.momentos[2].sitios);
  assert.deepEqual(f.termometro, [12, 23]); // de 13 a 21,5, con aire
});

// --- Lo que se dice -------------------------------------------------------------------------------------------------------

const titulo = (id, k, limites) => { const f = suyo(id, limites), m = f.momentos[k ?? 0]; return `${dice.titular(f, m).join(': ')}. ${dice.segunda(f, m, HOY)} ${dice.gris(f, m)}`.replaceAll('\u00a0', ' '); };
test('de un cultivo de ahora: cuánto hace, cuánto aguanta, en cuántas provincias y en cuántas pasa cada año', () => {
  assert.equal(titulo('tomate'), 'Más calor del que aguanta: 29 °C de promedio en Chiclayo, Lambayeque; aguanta 25 °C. En 3 de 4 provincias hace más calor del que aguanta; en un año normal, en 1. Cuajan menos flores.');
  const uno = regla('tomate', 25, [sitio('1502', 'Barranca', 27, 20, 25), sitio('1401', 'Chiclayo', 29, 22, 25)]);
  assert.match(titulo('tomate', 0, [uno]), /En las 2 provincias hace más calor del que aguanta; en un año normal, en ninguna\./);
});

test('la papa dice qué papa es y cuánto rinde según estudios, por hectárea y como rango', () => {
  assert.equal(titulo('papa', 1), 'Noches más calientes de lo que aguanta: 19,5 °C en Barranca, región Lima; aguanta 15 °C. Es la papa de la costa que se sembró en agosto y se cosecha en enero. Según estudios, con ese calor la hectárea rinde de 18 a 58 % menos. Cuajan menos flores.');
  assert.match(titulo('papa', 0), /se cosechó en diciembre/); assert.match(titulo('papa', 2), /se cosechará en febrero/);
  const f = suyo('papa', [{ ...PAPA, cosechas: PAPA.cosechas.map((c) => ({ ...c, completa: false })) }]);
  assert.match(dice.segunda(f, f.momentos[2], HOY), /febrero\. Está en la etapa que el calor daña\.$/);
  assert.deepEqual([{ menos: -18, mas: -58 }, { menos: 0, mas: 0 }, { menos: 0, mas: -0.3 }, { menos: -5.1, mas: -5.4 }, { menos: -27, mas: -87, alMenos: true }].map((x) => dice.rinde(x).replace('\u00a0', ' ')), ['de 18 a 58 % menos', 'lo de siempre', 'lo de siempre', '5 % menos', 'al menos 27 % menos']);
});

test('dentro de lo que aguanta, o al borde, no se anuncia calor ni se dice que rinda menos', () => {
  const dentro = titulo('tomate', 0, [regla('tomate', 25, [sitio('1502', 'Barranca', 22, 20, 25)])]), borde = titulo('tomate', 0, [regla('tomate', 25, [sitio('1502', 'Barranca', 25.6, 20, 25)])]);
  assert.match(dentro, /^Dentro de lo que aguanta: 22 °C de promedio en Barranca/); assert.match(borde, /^Al borde de lo que aguanta: 25,6 °C/);
  for (const x of [dentro, borde]) assert.doesNotMatch(x, /más calor|Más calor|rinde/);
  const frias = suyo('papa', [{ ...PAPA, cosechas: PAPA.cosechas.map((c) => ({ ...c, valor: 12, sobre: -3, menos: 0, mas: 0 })) }]);
  assert.doesNotMatch(dice.gris(frias, frias.momentos[0]), /rinde/);
});

test('sin cultivo en esa etapa no se dice que esté dentro de lo que aguanta: puede hacer más calor y no importar', () => {
  const nadie = regla('limon', 20, [sitio('2006', 'Sullana', 25, 20, 20, { enEtapa: 0, cuenta: false })], { variable: 'minima' });
  assert.equal(titulo('limon', 0, [nadie]).trim(), 'Fuera de la etapa que el calor daña: 25 °C de noche en Sullana; aguanta 20 °C.  Cuajan menos flores.');
  const poca = { ...PAPA, cosechas: PAPA.cosechas.map((c) => ({ ...c, parte: 0.5 })) };
  assert.match(titulo('papa', 1, [poca]), /^Casi no hay cosecha ese mes: 19,5 °C de noche en Barranca/); assert.doesNotMatch(titulo('papa', 1, [poca]), /rinde/);
});

test('cada lugar dice su región una vez, y Lima dice cuál', () => {
  assert.deepEqual([{ nombre: 'Barranca', zona: 'Lima' }, { nombre: 'Ica', zona: 'Ica' }, { nombre: 'Lima', zona: 'Lima' }, { nombre: 'Casma', zona: '' }].map(dice.conZona), ['Barranca, región Lima', 'Ica', 'la provincia de Lima', 'Casma']);
  assert.deepEqual([{ limite: 15, unidad: '°C', variable: 'minima' }, { limite: 2, unidad: 'días', variable: 'días bajo el agua' }, { limite: null, unidad: '°C', variable: 'media' }].map((r) => dice.suLimite(r).replace('\u00a0', ' ')), ['15 °C de noche', '2 días bajo el agua', '']);
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------

const fila = (h, nombre) => String(h).match(new RegExp(`<li><button[^>]*data-lugar[^>]*>(?:(?!</li>).)*<b>${nombre}</b>.*?</li>`, 's'))[0];
const anchos = (h, clase) => [...h.matchAll(new RegExp(`<rect class="${clase}" x="([\\d.]+)%" y="\\d+" width="([\\d.]+)%"`, 'g'))].map((m) => [+m[1], +m[2]]);
test('el naranja empieza en lo que aguanta; lo que pasa también cada año va claro', () => {
  const h = pagina(estado('tomate'), P); // de 16 a 31: 15 grados de largo
  assert.deepEqual(anchos(fila(h, 'Chiclayo'), 'cha-hay'), [[0, 60]]); assert.deepEqual(anchos(fila(h, 'Chiclayo'), 'cha-sobre'), [[60, 26.67]]);
  assert.deepEqual(anchos(fila(h, 'Ica'), 'cha-sobre cha-cada'), [[60, 6.67]]); assert.deepEqual(anchos(fila(h, 'Ica'), 'cha-sobre'), [[66.67, 26.67]]);
  assert.deepEqual(anchos(fila(h, 'Arequipa'), 'cha-hay'), [[0, 20]]); assert.deepEqual(anchos(fila(h, 'Arequipa'), 'cha-sobre'), []);
  assert.match(String(h), /lo pasa también en un año normal/); assert.doesNotMatch(String(pagina(estado('papa'), P)), /lo pasa también/);
});

test('el tubo de la hectárea va del peor caso del estudio al mejor; sin una pérdida que se sostenga no hay tubo', () => {
  const h = fila(pagina(estado('papa'), P), 'Barranca'), x = (c) => h.match(new RegExp(`class="${c}" x="([\\d.]+)%?"[^>]*width="([\\d.]+)%"`)).slice(1).map(Number);
  assert.deepEqual([x('cha-da'), x('cha-puede')], [[0, 42], [42, 40]]);
  const peor = fila(pagina(estado('papa', {}, [{ ...PAPA, cosechas: PAPA.cosechas.map((c) => ({ ...c, alMenos: true })) }]), P), 'Barranca');
  assert.match(peor, /class="cha-da" x="0" y="4" width="0\.00%"/); assert.match(peor, /class="cha-puede" x="0\.00%" y="4" width="82\.00%"/); // más calor del que se probó: no hay peor caso
  const t = String(pagina(estado('tomate'), P));
  assert.doesNotMatch(t, /cha-tubo|rinde/); assert.match(sinMarcas(t), /Semanas que lo pasa/); assert.match(sinMarcas(fila(t, 'Chiclayo')), / 7 semanas seguidas/); assert.doesNotMatch(sinMarcas(fila(t, 'Arequipa')), /semana/);
});

test('los meses: uno por cosecha, tan alto como lo que ahí se cosecha, y naranja solo si sus noches lo pasaron', () => {
  const meses = (lugar) => [...String(pagina(estado('papa', { mes: { ...QUIETO, lugar } }), P)).matchAll(/data-mes="(\d)" aria-pressed="(\w+)"><small aria-hidden="true">(\d+)<\/small><svg[^>]*><rect class="([\w-]+)"[^>]*height="([\d.]+)"/g)].map((m) => m.slice(1));
  assert.deepEqual(meses(''), [['0', 'false', '30', 'cha-sobre', '46.0'], ['1', 'true', '27', 'cha-sobre', '41.4'], ['2', 'false', '12', 'cha-sobre', '18.4']]);
  assert.deepEqual(meses('1101').map((m) => m[3]), ['cha-hay', 'cha-sobre', 'cha-sobre']);
  assert.doesNotMatch(String(pagina(estado('tomate'), P)), /cha-meses/);
  assert.match(sinMarcas(pagina(estado('papa'), P)), /ene : 27 de cada 100; 4,5 °C más de lo que aguanta/);
  assert.match(sinMarcas(pagina(estado('papa'), P)), /Región Lima: de cada 100 hectáreas de papa sembradas de julio a setiembre, cuántas se cosechan cada mes/);
});

test('quien no ve el termómetro oye el lugar, cuánto hace, lo usual y lo que aguanta', () => {
  const oye = (id, nombre) => fila(pagina(estado(id), P), nombre).match(/visually-hidden">([^<]*)</)[1].replaceAll('\u00a0', ' ');
  assert.equal(oye('papa', 'Barranca'), 'Barranca, región Lima: 19,5 °C de noche, y suele ser 13 °C; 4,5 °C más de lo que aguanta, que son 15 °C; la hectárea rinde de 18 a 58 % menos, según estudios');
  assert.match(oye('papa', 'Ica'), /; ahí casi no hay cultivo en esa etapa$/);
  assert.match(oye('tomate', 'Arequipa'), /6 °C menos de lo que aguanta/);
});

test('las 26 semanas: la línea se corta donde no se pudo leer, la escala es de todos los lugares y la raya va en lo que aguanta', () => {
  const con = (x, serie, usuales) => ({ ...x, serie, usuales }), d = ['2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'];
  const r = regla('tomate', 25, [con(sitio('1502', 'Barranca', 26, 20, 25), [24, null, 25.9, 26], [20, 20, 20, 20]), con(sitio('1401', 'Chiclayo', 29, 22, 25), [25.5, 27, 28, 29], [21, 21, 22, 22])], { semanas26: d }), f = suyo('tomate', [r]);
  const h = String(vistas.historia(f, '1502')), y = (q) => (60 * (1 - (q - 19.5) / 10)).toFixed(1); // de 20 a 29, con medio grado de aire
  assert.match(h, new RegExp(`class="cad-linea" d="M12\\.50 ${y(24)}M62\\.50 ${y(25.9)}L87\\.50 ${y(26)}"`));
  assert.match(h, /class="cha-limite" x1="0" x2="100%" y1="45\.00%"/);
  assert.match(h, /del 6 dic al 27 dic: 2 de 4 semanas con más calor del que aguanta/); assert.match(String(vistas.historia(f, '1401')), /: 3 de 4 semanas/); // 25,5 está a menos de lo que yerra la temperatura
  assert.match(sinMarcas(vistas.semanas(f, '1502')), /13 dic s\/d 20 °C/);
  assert.doesNotMatch(h, /cha-sobre/); // el calor de antes, con el cultivo en otra etapa, no le hizo nada
  assert.equal(vistas.historia(suyo('tomate'), '1502'), ''); assert.equal(vistas.semanas(suyo('tomate'), '1502'), ''); // un documento de antes no las trae
  assert.match(String(pagina(estado('tomate', {}, [r]), P)), /cha-historia/);
  assert.doesNotMatch(String(pagina(estado('papa', {}, [{ ...PAPA, semanas26: d, lugares: r.lugares }]), P)), /cha-historia/); // la papa se mira por cosechas
});

test('el mapa: naranja donde lo pasa y hay cultivo, y sin un punto inventado', () => {
  const pais = { width: 10, height: 10, departments: [{ d: 'M0 0' }], points: { 1502: [1, 2], 1101: [3, 4] } }, f = suyo('papa');
  const puntos = (m) => [...String(vistas.mapa(pais, m, '1502')).matchAll(/class="(cha-punto[^"]*)" cx="(\d)"/g)].map((x) => x.slice(1));
  assert.deepEqual(puntos(f.momentos[1]), [['cha-punto cha-sobre cha-punto-si', '1'], ['cha-punto', '3']]);
  assert.equal(puntos(suyo('tomate').momentos[0]).length, 2); // de cuatro, los dos que el mapa conoce
});

// --- Los meses que pasan ----------------------------------------------------------------------------------------------------

test('se cuenta hasta el último mes y ahí se queda, en menos de cinco segundos; el lugar que se mira no cambia', () => {
  assert.deepEqual([aLos(0, 5), aLos(400, 5), aLos(4000, 5)], [{ k: 0, corre: true }, { k: 0.5, corre: true }, { k: 5, corre: false }]);
  assert.equal(aLos(4600, 40).corre, false);
  const e = estado('papa', { mes: { ...QUIETO, lugar: '1101' } }), cola = []; let pintas = 0;
  alMes(e, 'corre', () => { pintas += 1; }, { hoy: HOY, reloj: (f) => cola.push(f) });
  for (const t of [100, 500, 3000]) cola.shift()(t);
  assert.deepEqual([e.mes, cola.length, pintas], [{ k: 2, corre: false, lugar: '1101' }, 0, 4]);
  alMes(e, 'corre', () => {}, { hoy: HOY, reloj: (f) => cola.push(f) }); alMes(e, 'corre', () => {}, { hoy: HOY });
  cola.shift()(900); assert.deepEqual([e.mes.corre, cola.length], [false, 0]); // al tocar de nuevo, para
});

test('las flechas y los meses llevan a donde dicen, sin pasarse', () => {
  const e = estado('papa'), va = (que) => { alMes(e, que, () => {}, { hoy: HOY }); return momento(e, HOY).i; };
  assert.deepEqual([va('antes'), va('antes'), va('1'), va('sigue'), va('sigue')], [0, 0, 1, 2, 2]);
});

test('quien pidió que nada se mueva no ve un botón que no haría nada, y mientras corre no se habla encima', () => {
  assert.doesNotMatch(String(pagina(estado('papa'), { ...P, quieto: true })), /data-mes="corre"/);
  const e = estado('papa'), oye = () => String(pagina(e, P)).match(/role="status"[^>]*>([^<]*)</)[1], hoy = oye();
  e.mes = { k: 0.5, lugar: '', corre: true }; assert.equal(oye(), hoy); assert.match(String(pagina(e, P)), />Parar</);
  e.mes = { k: 2, lugar: '', corre: false }; assert.match(oye(), /febrero/);
});

test('los botones marcan el alimento que pasa calor con una seña que también se oye', () => {
  const h = String(alimentos(estado('papa'), HOY)), uno = String(alimentos(estado('tomate', {}, [regla('tomate', 25, [sitio('1502', 'Barranca', 22, 20, 25)])]), HOY));
  assert.equal(h.match(/Con más calor del que aguanta/g).length, 2); assert.doesNotMatch(uno, /cha-calor/);
});

test('en la otra pantalla va un renglón con el calor de ese alimento, y solo si ahora hay cultivo al que le importe', () => {
  const ve = (id, limites) => sinMarcas(enElOrigen(estado(id, {}, limites), HOY)).trim();
  assert.equal(ve('papa'), 'Calor en la chacra: 19,5 °C de noche en Barranca, región Lima; aguanta 15 °C. Ver la chacra');
  assert.equal(ve('tomate'), 'Calor en la chacra: 29 °C de promedio en Chiclayo, Lambayeque; aguanta 25 °C. Ver la chacra');
  assert.equal(ve('limon'), ''); // sin límite en el documento: no se muestra el de otro alimento
  assert.equal(ve('limon', [regla('limon', 20, [sitio('2006', 'Sullana', 25, 20, 20, { enEtapa: 0, cuenta: false })])]), '');
  assert.equal(enElOrigen({ alimento: 'papa', chacra: null }, HOY), '');
});

test('una temperatura de hace semanas dice hace cuántos días es', () => {
  assert.match(sinMarcas(pagina(estado('tomate'), { ...P, ahora: Date.parse('2027-01-20T12:00:00Z') })), /hace 24 días/);
  assert.doesNotMatch(sinMarcas(pagina(estado('tomate'), P)), /hace \d+ días/);
});

// --- Lo que no va en la pantalla ------------------------------------------------------------------------------------------

test('nada dice que por el calor llegue menos a Lima o cueste más, ni habla de cómo se hizo', () => {
  const donde = new URL('../../../public/assets/js/tablero/cadenas/', import.meta.url);
  for (const f of readdirSync(donde).filter((x) => x.startsWith('chacra'))) {
    const s = readFileSync(new URL(f, donde), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '');
    assert.deepEqual([f, s.match(/llega(?:rá|ron)? (?:menos|a Lima)|encarec|cuesta|subi(?:rá|ó)|toneladas|debido|a causa|todav[ií]a|\baún\b|pendiente|validaci|revisad|la prueba|\.cuidado\b|\.confianza\b/gi)], [f, null]);
    for (const [p] of s.matchAll(/<p\b(?![^>]*data-desde)[^>]*>/g)) assert.fail(`${f}: ${p} sin data-desde`);
  }
});
