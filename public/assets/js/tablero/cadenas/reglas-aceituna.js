// K29: la cosecha de aceituna del año que siguió a los inviernos con el mar más cálido. La frase se arma otra vez con los casos de al lado y tiene que salir igual: así no cuenta uno de más ni habla de lo que viene, y K12 no tiene nada más que mirar.
import { conFuente, enLima, esFecha, exige, firmado, num } from './reglas-base.js';

const EN_LETRAS = { 3: 'tres', 4: 'cuatro', 5: 'cinco' }, MITAD = 50;
/** El invierno de ahora viene después de todos los de la cuenta y los iguala con una décima de más o de menos: `mar` es cuánto más caliente estuvo, en °C. */
const IGUAL = 0.1, parejos = (a, b) => Math.abs(a - b) <= IGUAL + 1e-9;
const subenLosAnos = (l, tope) => l.every((a, i) => Number.isInteger(a) && a <= tope && (i === 0 || l[i - 1] < a));
/** Cada cosecha con su año, cuánto fue de cada 100 de lo usual y cuánto más caliente estuvo el mar el invierno de antes. */
const susCasos = (l, ano) => Object.hasOwn(EN_LETRAS, l?.length) && subenLosAnos(l.map((c) => c.cuando), ano) && l.every((c) => num(c.valor) && c.valor >= 0 && c.valor < MITAD && num(c.mar));
const igualAlMayor = (ahora, casos, ano) => subenLosAnos([ahora?.invierno], ano) && casos.at(-1).cuando <= ahora.invierno && parejos(ahora.mar, Math.max(...casos.map((c) => c.mar)));
const dice = ({ casos, ahora }) => `Al año siguiente de los ${EN_LETRAS[casos.length]} inviernos con el mar más cálido de 1950 a ${ahora.invierno - 1}, la cosecha de aceituna del país fue menos de la mitad de lo usual: ${new Intl.ListFormat('es').format(casos.map((c) => `${c.cuando}`))}. El invierno de ${ahora.invierno} fue tan cálido como el mayor de esos.`;

export function aceituna(x, doc) {
  const donde = 'la aceituna después de un invierno cálido', hoy = enLima(doc.generado), ano = Number(hoy.slice(0, 4));
  exige(doc.aceituna.length === 1 && firmado(x) && x.fuentes?.length > 0 && x.fuentes.every(conFuente), 'K29', `${donde}: viene más de una vez, no dice de dónde sale o quién lo revisó aparte`);
  exige(esFecha(x.vence) && hoy <= x.vence, 'K29', `${donde}: ya venció, o no dice hasta cuándo vale`);
  exige(susCasos(x.casos, ano), 'K29', `${donde}: un caso no dice cuándo, cuánto se cosechó o qué tan caliente estuvo el mar, no llegó o pasó de la mitad`);
  exige(igualAlMayor(x.ahora, x.casos, ano), 'K29', `${donde}: el último invierno no iguala al mayor de esos`);
  exige(x.frase === dice(x), 'K29', `${donde}: la frase no cuenta los casos de al lado: «${x.frase}»`);
}
