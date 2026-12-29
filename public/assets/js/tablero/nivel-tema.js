// El único lugar donde se decide el color de un tema: recibe lo que lleva dentro y devuelve el color, quién manda y su explicación. El botón, la
// barra, el globo y la ventana del tema leen solo esto. Funciones puras, sin HTML; de dónde sale cada componente, en color-tema.js.
//
// Un componente es {id, titulo, corto, rango, oficial, motivo, dice, corte, hora, turno, quien, rumbo, cambio, parcial}. ``rango``: 3 rojo, 2 naranja o ámbar, 1 amarillo, 0 sin alerta o
// ``null`` si no tiene color, y entonces ``motivo`` dice por qué: «dato» (falta o venció) o «corte» (nadie fijó desde cuánto alertarse).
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

/** {rango, chip, palabra, equipo, mandan, cuentan, falta, sinCorte, parcial}: el peor de todos. ``mandan``: los que tienen ese color, si pide atención;
 * ``cuentan``: todo lo que tiene color, del peor al mejor; ``equipo``: ninguna institución lo puso en ese color;
 * ``parcial``: es lo peor de lo que llegó, y lo que falta podría subirlo. En rojo nunca: ya no puede subir. */
export function nivelTema(componentes, nivel) {
  const cuentan = componentes.filter((x) => x.rango !== null).sort(peorPrimero), sin = (motivo) => componentes.filter((x) => x.rango === null && x.motivo === motivo).map((x) => x.titulo);
  const [peor] = cuentan, falta = sin('dato'), mandan = peor?.rango ? cuentan.filter((x) => x.rango === peor.rango) : [];
  const es = mandan.length ? { rango: peor.rango, chip: `r${peor.rango}`, palabra: palabraDe(peor), equipo: !peor.oficial } : enCalma(cuentan, falta, nivel);
  return { rango: es.rango, chip: es.chip, palabra: es.palabra, equipo: Boolean(es.equipo), mandan, cuentan, falta, sinCorte: sin('corte'), parcial: mandan.length > 0 && es.rango < 3 && (falta.length > 0 || cuentan.some((x) => x.parcial)) };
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
/** «2 de 5 en rojo»: cuántos de los que tienen color están en el peor. */
export const cuantosMandan = ({ mandan, cuentan, palabra }) => ({ cuantos: `${mandan.length} de ${cuentan.length}`, color: `en ${palabra.toLowerCase()}` });

const REGLA = 'El tema toma el peor color de lo que lleva dentro. Quitar un indicador de su vista no lo baja.';
const SIN = { Incompleto: 'Lo que se pudo leer no está en alerta, pero falta un dato y no se puede dar por verde.', 'Sin dato': 'No llegó ningún dato de este tema. No quiere decir que esté bien.', Atrasado: 'Lo último que llegó ya venció. No quiere decir que esté bien.',
  'Sin color': 'Nadie fija desde cuánto alertarse en estos indicadores. No quiere decir que esté bien.', 'Sin aviso': 'Las fuentes respondieron y no hay ningún aviso. No garantiza que no pase nada.', Verde: 'Ningún indicador llega a su corte de alerta.' };
const PARCIAL = 'Falta un dato: el color podría ser más alto.';
const mayuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const frase = (...partes) => partes.filter(Boolean).map((p) => `${mayuscula(p.replace(/\.$/, ''))}.`).join(' ');
const enLista = (titulo, l) => (l.length ? [[titulo, frase(l.join('; '))]] : []);
/** Seis precios que faltan son una sola fuente caída: nombrarlos uno por uno llenaba la explicación. */
const DE_PRECIO = /al por mayor en Lima/;
function agrupa(l) {
  const precios = l.filter((x) => DE_PRECIO.test(x));
  return precios.length > 1 ? [...l.filter((x) => !DE_PRECIO.test(x)), `precios al por mayor de ${precios.length} alimentos en Lima`] : l;
}
/** El cálculo, para mostrarlo al pasar el puntero o al tocar: {titulo, lineas}. ``cuando(componente)``: su fecha en palabras. */
export function explicaNivel(titulo, c, cuando, ahora) {
  const RUMBO = { peor: 'Empeora', mejor: 'Mejora', igual: 'Casi igual que antes' }, van = (x) => RUMBO[rumboDe(x, ahora)] || '';
  const manda = (x) => [`Manda: ${x.titulo}`, frase(palabraDe(x), van(x), x.dice, x.corte && `Corte: ${x.corte}`, x.hora && `Dato: ${cuando(x)}`, x.quien)];
  const otro = (x) => [mayuscula(x.titulo), frase(palabraDe(x), x.dice)];
  return {
    titulo: `${titulo}: ${c.palabra.toLowerCase()}${c.mandan.length && c.cuentan.length > 1 ? `, ${cuantosMandan(c).cuantos} ${cuantosMandan(c).color}` : ''}`,
    lineas: [['Cómo se calcula', c.mandan.length ? frase(c.parcial ? PARCIAL : '', REGLA) : frase(SIN[c.palabra], REGLA)], ...c.mandan.map(manda), ...c.cuentan.filter((x) => !c.mandan.includes(x)).map(otro),
      ...enLista('Falta el dato, y no cuenta como verde', agrupa(c.falta)), ...enLista('Sin color: nadie fijó un corte', c.sinCorte)],
  };
}
