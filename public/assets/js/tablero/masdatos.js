// Lo que «Afuera» agrega cuando le sobra ancho: dónde más hay nivel, dónde está más alta la cifra y qué más se cuenta. Los
// lugares y las palabras son los de la fila (modelo1.js), y lo que no sale de su misma fuente o de su misma hora lo dice al
// lado: una cifra sin quién ni cuándo no se puede usar. Funciones puras, sin HTML.
import { fmtNumber } from '../lib/format.js';
import { cifra, deBoletin, deModelo, nombreDe } from './cifras.js';
import { conUbigeo, corta, enumera, esEmbalse, INSTITUCION, lugaresDe, masViejo, NOMBRADOS, queSon, rangoDe, respaldo } from './modelo1.js';
import { esEvento } from './reciente.js';
import { cuando } from './tiempo.js';

const LUGARES = 3;
/** Con un solo nivel hay sitio para nombrar más: «Piura, Lambayeque y 6 más» ya lo dice la fila. */
const SOLO_UNO = 4;
/** Letras que caben junto a una fila, unos tres renglones a 1366 × 768: con más, un mal día ya no entra en la pantalla. Un hecho va
 * entero o no va: cortado a la mitad engaña, y completo está en el detalle. */
const LETRAS = 135;
const FUENTES = 2;

const vivo = (i) => i.estado === 'vigente';
const esLugar = (i) => i.ambito.nivel !== 'nacional';

// --- Quién lo dice y de cuándo es ------------------------------------------------------------------------------------

/** Las instituciones de lo que la fila ya dice. */
const dicen = (f) => [...new Set((f.peores || (f.dichos.length ? f.dichos : f.lista)).map((i) => i.institucion))];

/** Lo que hay que decir junto a un agregado: de quién es si alguna no es de las que la fila nombra, y ahí todas, para que no
 * parezca de una sola; y la hora si no es la suya. */
function deQuien(son, hora, f, ahora) {
  const nombradas = dicen(f).slice(0, FUENTES), suyas = son.map((i) => i.institucion);
  return {
    quien: suyas.every((x) => nombradas.includes(x)) ? '' : enumera(suyas, NOMBRADOS, INSTITUCION),
    hora: cuando(hora, ahora) === cuando(f.hora, ahora) ? null : hora, boletin: son.every(deBoletin),
  };
}

// --- Dónde más hay nivel ---------------------------------------------------------------------------------------------

/** Un departamento va una sola vez, en el más alto de los suyos; una estación o una cuenca es ella misma. */
const lugar = (i) => (conUbigeo(i) ? i.ambito.codigo.slice(0, 2) : i.ambito.codigo);

/** Los lugares de un nivel que la fila no nombra, con lo que se sabe de cada uno. Lo que dice un modelo no es un aviso. Un rojo del
 * tablero nombra detrás el nivel de las fuentes, que va en ``oficial``. */
function queFaltan(f, rango, vistos) {
  const dicha = f.oficial || f, suyo = rango === rangoDe(dicha) && Boolean(dicha.peores), peores = suyo ? dicha.peores : f.lista.filter((i) => vivo(i) && i.rango === rango && i.clase !== 'modelo' && !vistos.has(lugar(i)));
  const son = [...lugaresDe(peores, f.lista)].slice(suyo ? NOMBRADOS : 0).filter(([, l]) => l.some((i) => esLugar(i) && i.clase !== 'modelo'));
  for (const i of peores) vistos.add(lugar(i));
  return { rango, son, suyo };
}

/** Los niveles y sus lugares, del más alto al más bajo: [{rango, donde, quien, hora, boletin}]. De varios avisos va la hora del más
 * viejo: la del más nuevo haría pasar por recién leído al otro. */
function niveles(f, ahora) {
  const vistos = new Set(), hay = [3, 2, 1].map((rango) => queFaltan(f, rango, vistos)).filter((x) => x.son.length);
  return hay.map(({ rango, son, suyo }) => {
    const todos = son.flatMap(([, l]) => l), nombres = enumera(son.map(([nombre]) => nombre), hay.length > 1 ? LUGARES : SOLO_UNO, queSon(todos));
    return { rango, donde: `${suyo ? 'además, ' : ''}${corta(nombres)}`, ...deQuien(todos, masViejo(todos), f, ahora) };
  });
}

// --- Las cifras ------------------------------------------------------------------------------------------------------

/** Los lugares con el número más alto de la cifra que da la fila; con uno solo no hay con qué comparar. Un cambio en porcentaje no se
 * compara entre lugares: donde hubo pocos casos, el doble es casi nada. */
function dondeMas(f, ahora) {
  const [dada] = f.dichos;
  if (!dada || esLugar(dada) || dada.unidad === '%') return null;
  const son = f.lista.filter((i) => vivo(i) && i.familia === dada.familia && esLugar(i) && i.valor > 0).sort((a, b) => b.valor - a.valor);
  return son.length > 1 ? { que: f.asunto ? `${f.asunto}, donde más` : 'Donde más', dice: enumera(son.map((i) => `${i.ambito.nombre} ${fmtNumber(i.valor, 1)}`), LUGARES, queSon(son)), ...deQuien(son, masViejo(son), f, ahora) } : null;
}

/** De una familia va la cifra del país. Si solo hay lugares, uno: el embalse más vacío, que es el que puede dejar sin agua, y de
 * lo demás el valor más alto; y dice de cuántos lo es. */
function representa(son) {
  const pais = son.find((i) => !esLugar(i));
  if (pais) return { i: pais, que: nombreDe(pais), dice: cifra(pais) };
  const varios = son.length > 1, vacio = varios && esEmbalse(son[0]), [i] = [...son].sort((a, b) => (vacio ? a.valor - b.valor : b.valor - a.valor));
  if (vacio) return { i, que: `El más vacío de ${fmtNumber(son.length)} embalses con dato`, dice: `${i.ambito.nombre}, ${cifra(i)}` };
  return { i, que: `${nombreDe(i)}, ${i.ambito.nombre}`, dice: `${cifra(i)}${varios ? `, el valor más alto de ${fmtNumber(son.length)}` : ''}` };
}

const tronco = (i) => i.familia.split('-')[0];
/** Qué cifra va antes. Nunca por su tamaño: 358 muertes no son menos que un millón de episodios. Primero lo mejor
 * respaldado, luego lo del mismo asunto que la fila y luego las muertes. */
const turno = (i, dada) => respaldo(i) * 4 + !(dada && tronco(i) === tronco(dada)) * 2 + !i.familia.endsWith('-muertes');

/** Las otras cifras del tema, una por familia. La de un modelo lo dice. */
function otras(f, ahora) {
  const dichas = f.dichos.map((i) => i.familia), familias = new Map();
  for (const i of f.lista) if (vivo(i) && !esEvento(i) && i.rango === null && cifra(i) && !dichas.includes(i.familia)) familias.set(i.familia, [...(familias.get(i.familia) || []), i]);
  return [...familias.values()].map(representa).sort((a, b) => turno(a.i, f.dichos[0]) - turno(b.i, f.dichos[0]))
    .map(({ i, que, dice }) => ({ que: deModelo(que, i.clase === 'modelo'), dice, ...deQuien([i], i.datosHasta, f, ahora) }));
}

/** Lo que ocupa cada agregado, con su color (la palabra del nivel) o su nombre, su fuente y su fecha. */
const ocupa = (x) => (x.donde || `${x.que}: ${x.dice}`).length + (x.rango ? 9 : 0) + (x.quien ? x.quien.length + 3 : 0) + (x.hora ? 8 : 0);

/** Lo que se agrega de un tema: {niveles, hechos: [{que, dice, quien, hora, boletin}], fuente: la de la fila}. Los niveles van
 * siempre; los hechos, en su orden y mientras quepan. */
export function masDatos(f, ahora) {
  const suyos = niveles(f, ahora), fuente = enumera(dicen(f), FUENTES, INSTITUCION), hechos = [];
  let queda = LETRAS - fuente.length - suyos.reduce((a, x) => a + ocupa(x), 0);
  for (const x of [dondeMas(f, ahora), ...otras(f, ahora)].filter(Boolean)) if (ocupa(x) <= queda) { hechos.push(x); queda -= ocupa(x); }
  return { niveles: suyos, hechos, fuente };
}
