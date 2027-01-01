// El único lugar donde se decide el color de un tema: recibe lo que lleva dentro y devuelve el color, quién manda y su explicación. El botón, la
// barra, el globo y la ventana del tema leen solo esto. Funciones puras, sin HTML; de dónde sale cada componente, en color-tema.js.
//
// Un componente es {id, titulo, corto, rango, oficial, motivo, dice, corte, hora, turno, quien, rumbo, cambio, parcial, regla}. ``rango``: 3 rojo, 2 naranja o ámbar, 1 amarillo, 0 sin alerta o
// ``null`` si no tiene color, y entonces ``motivo`` dice por qué: «dato» (falta o venció) o «corte» (nadie fijó desde cuánto alertarse).
import { fmtNumber } from '../lib/format.js';
import { giro, PALABRA } from './cifras.js';

/** Los nombres de cada quien: el «Ámbar» del equipo no es el «Naranja» de un aviso. */
const DEL_EQUIPO = { 3: 'Rojo', 2: 'Ámbar', 1: 'Amarillo', 0: 'Verde' };
export const palabraDe = ({ rango, oficial }) => (oficial ? PALABRA : DEL_EQUIPO)[rango];
/** A igual color va primero lo oficial: un aviso no se presenta como criterio del equipo. */
const peorPrimero = (a, b) => b.rango - a.rango || Number(b.oficial) - Number(a.oficial);

/** Sin nada en amarillo o peor: qué se puede afirmar. Verde, solo si no falta nada. ``nivel``: el de las fuentes (temas.js). */
function enCalma(cuentan, falta, nivel) {
  if (falta.length) return ['Atrasado', 'Sin dato'].includes(nivel.palabra) ? nivel : { rango: null, chip: 'sin_dato', palabra: 'Incompleto' };
  if (cuentan.length) return { rango: 0, chip: 'r0', palabra: DEL_EQUIPO[0], equipo: true };
  return nivel.rango === 0 ? nivel : { rango: null, chip: 'conteo', palabra: 'Sin color' };
}

// --- Cómo se juntan las banderas del equipo ---------------------------------------------------------------------------------
//
// Un color solo tiene orden: rojo es peor que ámbar, y nadie midió cuánto. «El peor» y «el del medio» usan solo ese orden. El promedio supone
// una distancia y deja que varios verdes tapen un rojo: por eso se dice siempre qué quedó tapado (docs/tablero/preferencias.md).

export const METODOS = {
  peor: { nombre: 'El peor de todos', nota: 'Uno en rojo basta para el rojo. Cada indicador cuenta o no cuenta: aquí una fracción no cambia nada.' },
  medio: { nombre: 'El del medio, con pesos', nota: 'Se ordenan del peor al mejor y se toma el color donde se junta la mitad del peso. Si hay empate, el peor.' },
  promedio: { nombre: 'Promedio con pesos', nota: 'Verde vale 0, amarillo 0,5, ámbar 1 y rojo 2. Varios verdes pueden tapar un rojo.' },
};
export const DE_BASE_NIVEL = 'peor';
export const PESOS = [0, 0.25, 0.5, 0.75, 1];
const VALE = { 0: 0, 1: 0.5, 2: 1, 3: 2 };
/** Seis sextos suman 0,9999999999999999: sin este margen, un empate exacto saldría del lado del color más calmado. */
const CASI = 1e-9;
const llega = (a, b) => a >= b - CASI;
const suma = (l, de) => l.reduce((t, x) => t + de(x), 0);
/** El promedio de puntos y el color que le queda más cerca; a mitad de camino, el peor. */
const promedioDe = (l) => suma(l, (x) => x.peso * VALE[x.rango]) / suma(l, (x) => x.peso);
const cercaDe = (puntos) => (llega(puntos, 1.5) ? 3 : llega(puntos, 0.75) ? 2 : llega(puntos, 0.25) ? 1 : 0);
const JUNTA = {
  peor: (l) => Math.max(...l.map((x) => x.rango)),
  medio: (l) => [3, 2, 1, 0].find((r) => llega(2 * suma(l.filter((x) => x.rango >= r), (x) => x.peso), suma(l, (x) => x.peso))),
  promedio: (l) => cercaDe(promedioDe(l)),
};

/** Los precios de alimentos dicen lo mismo seis veces: juntos pesan como un indicador. Si no, en un promedio valdrían más que la energía, el agua y las vías juntas. */
export const esPrecio = ({ id }) => /^(papa|precio-.+)$/.test(id);
function reparte(l) {
  const n = l.filter((x) => x.peso > 0 && x.motivo !== 'corte' && esPrecio(x)).length;
  return l.map((x) => (n > 1 && esPrecio(x) ? { ...x, peso: x.peso / n, entero: x.peso, entre: n } : x));
}
/** Lo que eligió la persona puesto sobre los componentes. Lo que dice una institución no lleva peso: no se puede bajar desde «Personalizar».
 * ``uso``: el método con que se contó; si falta el dato de más de la mitad del peso, el peor, porque lo demás no representa al tema. */
function conPesos(componentes, { metodo = DE_BASE_NIVEL, pesos = {} }) {
  const con = reparte(componentes.map((x) => ({ ...x, peso: x.oficial ? 1 : pesos[x.id] ?? 1 }))), van = con.filter((x) => x.peso > 0);
  const pesan = van.filter((x) => !x.oficial && x.motivo !== 'corte'), conColor = pesan.filter((x) => x.rango !== null), pesa = (l) => suma(l, (x) => x.peso);
  return { van, fuera: con.filter((x) => x.peso === 0), conColor, metodo, uso: llega(2 * pesa(conColor), pesa(pesan)) ? metodo : 'peor' };
}

/** ¿Un dato más solo podría subirlo? Con el peor de todos o si manda una institución, sí; un promedio o el del medio también pueden bajar. */
const soloSube = ({ uso, manda }) => uso === 'peor' || manda;
/** Uno en ámbar que podría ser rojo solo sube; uno que no llegó, en un promedio, también puede bajarlo. */
const esParcial = (rango, falta, cuentan, como) => (rango === 3 ? falta.length > 0 && !soloSube(como) : rango > 0 && (falta.length > 0 || cuentan.some((x) => x.parcial)));
/** {rango, chip, palabra, equipo, mandan, cuentan, falta, sinCorte, parcial}: el peor de todos. ``mandan``: los que tienen ese color, si pide atención;
 * ``cuentan``: todo lo que tiene color, del peor al mejor; ``equipo``: ninguna institución lo puso en ese color;
 * ``parcial``: es el color de lo que llegó, y lo que falta podría cambiarlo. En rojo, no: ya no puede subir, y con el peor de todos tampoco bajar. */
export function nivelTema(componentes, nivel, como = {}) {
  const { van, fuera, conColor, metodo, uso } = conPesos(componentes, como), sin = (motivo) => van.filter((x) => x.rango === null && x.motivo === motivo).map((x) => x.titulo);
  const cuentan = van.filter((x) => x.rango !== null).sort(peorPrimero), falta = sin('dato'), oficial = cuentan.find((x) => x.oficial);
  const junto = conColor.length ? JUNTA[uso](conColor) : 0, rango = Math.max(junto, oficial?.rango ?? 0), manda = oficial?.rango === rango;
  const equipo = !manda, mandan = rango ? cuentan.filter((x) => (manda || uso === 'peor' ? x.rango === rango : x.rango >= rango)) : [];
  const calma = () => (fuera.some((x) => x.rango) && !cuentan.length ? { rango: null, chip: 'conteo', palabra: 'Sin color' } : enCalma(cuentan, falta, nivel));
  const es = rango ? { rango, chip: `r${rango}`, palabra: palabraDe({ rango, oficial: manda }), equipo } : calma();
  const tapados = [...cuentan, ...fuera].filter((x) => x.rango > (es.rango ?? 0)).sort(peorPrimero);
  return { rango: es.rango, chip: es.chip, palabra: es.palabra, equipo: Boolean(es.equipo), mandan, cuentan, falta, sinCorte: sin('corte'),
    metodo, uso, manda: manda && rango > 0, parcial: esParcial(rango, falta, cuentan, { uso, manda }), puntos: conColor.length ? promedioDe(conColor) : null, fuera, tapados };
}
/** Hacia dónde va un componente: lo que dice su serie o, si no la tiene, lo que cambió desde la lectura anterior. */
const rumboDe = (x, ahora) => x.rumbo || giro(x.cambio, ahora)?.tono || null;
/** Hacia dónde va lo que manda, para saber por dónde empezar cuando varios temas están en rojo. Con uno que empeora, empeora; «mejora», solo si se
 * sabe de todos: callar que falta uno sería una buena noticia inventada. */
export function rumboDelTema({ mandan }, ahora) {
  const son = mandan.map((x) => rumboDe(x, ahora));
  if (son.includes('peor')) return 'peor';
  return son.length && son.every((r) => r === 'mejor') ? 'mejor' : null;
}
/** Cuántos indicadores distintos: uno con regla del equipo y nivel de una institución entra dos veces en el cálculo y es uno solo. */
const cuantos = (l) => new Set(l.map((x) => x.id)).size;
export const sonVarios = ({ cuentan }) => cuantos(cuentan) > 1;
/** «2 de 5 en rojo»: cuántos de los que tienen color están en el peor. */
export function cuantosMandan({ mandan, cuentan, palabra, uso, manda, puntos }) {
  if (uso === 'peor' || manda) return { cuantos: `${cuantos(mandan)} de ${cuantos(cuentan)}`, color: `en ${palabra.toLowerCase()}` };
  return uso === 'medio' ? { cuantos: 'el del medio', color: `de ${cuantos(cuentan)}` } : { cuantos: `promedio ${fmtNumber(puntos, 2)}`, color: 'de 2' };
}
/** «1 en rojo no se refleja»: lo que está peor que el color del tema, por el método o por un peso de 0. Sin esto, elegir otra cuenta escondería una alerta. */
export function loTapado({ tapados }) {
  const [peor] = tapados, son = tapados.filter((x) => x.rango === peor.rango).length, mas = tapados.length - son;
  return peor ? `${son} en ${palabraDe(peor).toLowerCase()}${mas ? ` y ${mas} más` : ''} no se ${tapados.length === 1 ? 'refleja' : 'reflejan'}` : '';
}

const REGLA = {
  peor: 'El tema toma el peor color de lo que lleva dentro. Quitar un indicador de su vista no lo baja.',
  medio: 'Usted eligió «El del medio»: se ordenan del peor al mejor y se toma el color donde se junta la mitad del peso.',
  promedio: 'Usted eligió el promedio: verde vale 0, amarillo 0,5, ámbar 1 y rojo 2, y se toma el color más cercano.',
};
/** La regla que se usó, y por qué no fue la elegida. */
const reglaDe = ({ metodo, uso, manda }) => [uso !== metodo ? 'Falta el dato de más de la mitad del peso, y por eso se usó el peor de todos' : '', REGLA[uso], manda && uso !== 'peor' ? 'Aquí manda el nivel de una institución, que ningún peso baja' : ''];
/** Por qué no hay color. Si la persona los quitó todos de la cuenta, no es que nadie haya fijado un corte. */
const porQueSin = (c) => (c.palabra === 'Sin color' && !c.sinCorte.length && c.fuera.length ? 'Usted les puso 0 a todos los indicadores que dan color, y no queda ninguno. No quiere decir que esté bien.' : c.palabra === 'Verde' && c.tapados.length ? 'Con la cuenta que usted eligió, el resultado no llega a amarillo, aunque hay indicadores en alerta.' : SIN[c.palabra]);
const exacto = (n) => Math.abs(Math.round(n * 100) / 100 - n) < CASI;
const pesoEscrito = (x) => fmtNumber(x.entero ?? x.peso, 2);
/** Una suma escrita, con lo de los precios dividido aparte: con «0,17» seis veces, la cuenta no cerraba. */
function sumaEscrita(l, de) {
  const precios = l.filter((x) => x.entre);
  return [...(precios.length ? [`(${precios.map(de).join(' + ')}) ÷ ${precios[0].entre}`] : []), ...l.filter((x) => !x.entre).map(de)].join(' + ');
}
/** La división, con sus números: se puede rehacer a mano y da el mismo color. Un divisor que no es exacto con dos decimales va como suma, y un resultado redondeado, con «≈». */
function division({ cuentan, uso, puntos }) {
  const l = cuentan.filter((x) => !x.oficial), entre = suma(l, (x) => x.peso);
  if (uso !== 'promedio' || !l.length) return [];
  const vale = (x) => { const v = fmtNumber(VALE[x.rango], 1), w = pesoEscrito(x); return w === '1' ? v : `${v} × ${w}`; };
  return [['La cuenta', `(${sumaEscrita(l, vale)}) ÷ ${exacto(entre) ? fmtNumber(entre, 2) : `(${sumaEscrita(l, pesoEscrito)})`} ${exacto(puntos) ? '=' : '≈'} ${fmtNumber(puntos, 2)}`]];
}
const SIN = { Incompleto: 'Lo que se pudo leer no está en alerta, pero falta un dato y no se puede dar por verde.', 'Sin dato': 'No llegó ningún dato de este tema. No quiere decir que esté bien.', Atrasado: 'Lo último que llegó ya venció. No quiere decir que esté bien.',
  'Sin color': 'Estos indicadores no tienen un nivel de alerta. No quiere decir que esté bien.', 'Sin aviso': 'Las fuentes respondieron y no hay ningún aviso. No garantiza que no pase nada.', Verde: 'Ningún indicador llega a su corte de alerta.' };
const loParcial = (c) => (c.parcial ? `Falta un dato: el color podría ${soloSube(c) ? 'ser más alto' : 'cambiar'}` : '');
const mayuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const frase = (...partes) => partes.filter(Boolean).map((p) => `${mayuscula(p.replace(/\.$/, ''))}.`).join(' ');
const enLista = (titulo, l) => (l.length ? [[titulo, frase(l.join('; '))]] : []);
/** Seis precios que faltan son una sola fuente caída: nombrarlos uno por uno llenaba la explicación. */
const DE_PRECIO = /al por mayor en Lima/;
function agrupa(l) {
  const precios = l.filter((x) => DE_PRECIO.test(x));
  return precios.length > 1 ? [...l.filter((x) => !DE_PRECIO.test(x)), `precios al por mayor de ${precios.length} alimentos en Lima`] : l;
}
/** De quién son los colores que no pone una institución, una sola vez: repetirlo en cada indicador alargaba la explicación. */
function deQuienes({ cuentan }) {
  const reglas = [...new Set(cuentan.map((x) => x.regla).filter(Boolean))], hay = cuentan.some((x) => x.oficial);
  return reglas.length ? [['De quién es el color', `${hay ? 'Donde no dice qué institución lo pone, es' : 'Es'} ${reglas.join(' o ')}, no un aviso oficial.`]] : [];
}
/** El cálculo, para mostrarlo al pasar el puntero o al tocar: {titulo, lineas}. ``cuando(componente)``: su fecha en palabras. */
export function explicaNivel(titulo, c, cuando, ahora) {
  const RUMBO = { peor: 'Empeora', mejor: 'Mejora', igual: 'Casi igual que antes' }, van = (x) => RUMBO[rumboDe(x, ahora)] || '', pesa = (x) => c.uso !== 'peor' && x.peso !== 1 && `Pesa ${pesoEscrito(x)}${x.entre ? ` entre ${x.entre}` : ''}`;
  const doble = (x) => [...c.cuentan, ...c.fuera].filter((y) => y.id === x.id).length > 1, nombre = (x) => `${x.titulo}${doble(x) ? (x.oficial ? ', nivel de la institución' : ', criterio del Tablero') : ''}`;
  const manda = (x) => [c.uso === 'peor' || c.manda ? `Manda: ${nombre(x)}` : mayuscula(nombre(x)), frase(palabraDe(x), pesa(x), van(x), x.dice, x.corte && `Corte: ${x.corte}`, x.hora && `Dato: ${cuando(x)}`, x.quien)];
  const otro = (x) => [mayuscula(nombre(x)), frase(palabraDe(x), pesa(x), x.dice, x.oficial && x.quien)];
  return {
    titulo: `${titulo}: ${c.palabra.toLowerCase()}${c.mandan.length && sonVarios(c) ? `, ${cuantosMandan(c).cuantos} ${cuantosMandan(c).color}` : ''}`,
    lineas: [['Cómo se calcula', frase(c.mandan.length ? loParcial(c) : porQueSin(c), ...reglaDe(c))], ...division(c), ...enLista('Ojo', [loTapado(c)].filter(Boolean)), ...c.mandan.map(manda), ...c.cuentan.filter((x) => !c.mandan.includes(x)).map(otro),
      ...enLista('No cuentan: usted les puso 0', c.fuera.map((x) => (x.rango === null ? `${nombre(x)}${x.motivo === 'dato' ? ' (sin dato)' : ''}` : `${nombre(x)} (${palabraDe(x).toLowerCase()})`))), ...enLista('Falta el dato, y no cuenta como verde', agrupa(c.falta)), ...enLista('Sin color: no tienen un nivel de alerta', c.sinCorte), ...deQuienes(c)],
  };
}
