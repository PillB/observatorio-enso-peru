// Las frases de «Lo que arrastra El Niño». Las cifras y lo que dice cada flecha vienen del documento, con su fuente; aquí solo se juntan. Lo que se espera va en condicional.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { suRango, susCifras } from './arrastre-modelo.js';
import { mesDe } from './chacra-dice.js';

/** Cuántas letras caben en un renglón de una caja. */
const CABEN = 24;
/** Cómo se llama en el dibujo la caja que no cabe con su nombre entero; lo segundo, en un teléfono, donde cabe una palabra. */
const CORTO = { mar: ['El Niño'], calor: ['Calor'], lluvia: ['Lluvia'], pesca: ['Pesca'], agroexport: ['Fruta para exportar', 'Fruta'], comida: ['Campo'], caminos: ['Carreteras destruidas', 'Vías'], combustible: ['Combustible y fletes', 'Diésel'], salud: ['Dengue'], industria: ['Fábricas'], empleo: ['Empleo'], precios: ['Precio de la comida', 'Precios'], pbi: ['Economía'], pobreza: ['Pobreza'] };
/** Con su artículo, dentro de una frase. */
const CON_ARTICULO = { mar: 'El Niño', calor: 'el calor', lluvia: 'la lluvia', pesca: 'la pesca', agroexport: 'la fruta para exportar', comida: 'el campo', caminos: 'las carreteras', combustible: 'el combustible', salud: 'el dengue', industria: 'las fábricas', empleo: 'el empleo', precios: 'el precio de la comida', pbi: 'la economía', pobreza: 'la pobreza' };
export const conArticulo = (c) => CON_ARTICULO[c.id] ?? c.nombre;
export const enCorto = (c, telefono = false) => { const [largo, corto = largo] = CORTO[c.id] ?? [c.nombre]; return telefono ? corto : c.nombre.length > CABEN || c.columna === 0 ? largo : c.nombre; };
export const pregunta = () => '¿Qué golpea El Niño después del mar, y cuánto?';

/** La unidad en un renglón de la caja: si no cabe, sin aquello con lo que se compara, que se lee al tocarla. */
export const unidadCorta = ({ unidad }) => (unidad.length > CABEN * 1.4 ? unidad.split(/ contra | sin /)[0] : unidad);
/** Los miles van separados con un espacio, y solo desde cinco cifras, como en las frases del documento: en una misma caja no pueden salir «271.279» y «271 279». */
const num = (v) => fmtNumber(v, 1).replace(/^-/, '−').replace(/^(−?\d)\.(\d{3})(?![\d.])/, '$1$2').replace(/\./g, '\u00a0');
const conMas = ({ valor, masDe: mas }) => `${mas ? 'más de ' : ''}${num(valor)}`;
/** «de −1,2 a −1,7»: del que menos al que más. Si uno baja y otro sube, del que baja al que sube. */
const entre = ([a, b]) => { const [x, y] = a * b < 0 ? [Math.min(a, b), Math.max(a, b)] : [a, b]; return `de ${num(x)} a ${num(y)}`; };
/** Lo que se espera: una cifra o, si hay más de una fuente o la fuente da un rango, de cuánto a cuánto. */
export function seEspera(c) {
  const [a, b] = suRango(c);
  return a === b ? conMas(c.esperado) : c.esperado.masDe ? `de ${num(a)} a más de ${num(b)}` : entre([a, b]);
}
export const fue = (x) => conMas(x);
const DE_TODO_EL_ANO = /en el año/;
/** De qué año es una cifra, o de qué mes si es la última que se contó: el que nombra su fuente o, si habla de dos, el evento o los dos. */
export function suAno({ cuando, evento, mes, unidad }) {
  if (mes) return DE_TODO_EL_ANO.test(unidad) ? mes.slice(0, 4) : `${mesDe(mes).slice(0, 3)} ${mes.slice(0, 4)}`;
  const l = [...new Set(cuando.match(/\d{4}/g) ?? [])];
  return l.length === 1 ? l[0] : evento ?? l.map((x, i) => (i ? x.slice(2) : x)).join('-');
}
/** Las cifras de una frase, sin los años: «1,2 y 1,7». */
const CIFRAS = /(\d+,\d+(?: (?:y|a) \d+,\d+)?)/;
/** Lo primero que se lee es la frase de la economía tal como se firmó: trae los dos años de este El Niño, y con uno solo parecería que cuesta menos que el de 1998. Sin esa caja, de qué se habla. */
export function titular(m) {
  const { dice } = m.cajas.get('pbi') ?? {};
  return dice ? dice.split(CIFRAS).map((x, i) => (i % 2 ? html`<strong>${x}</strong>` : x)) : 'El Niño pasa del mar al campo, a la pesca y a las carreteras, y de ahí a la gente.';
}
const LA = /^(Universidad|Sociedad|FAO|Organización|Cámara)/, EL = /^(Instituto|Ministerio|Banco|Fondo|Consejo|Observatorio)/;
const conSuArticulo = (q) => (LA.test(q) ? `la ${q}` : EL.test(q) ? `el ${q}` : q);
/** «el IPE», «el ENFEN», «la Universidad de Lima»: quién lo dice, sin el documento ni el diario en que salió. */
export function enSiglas(quien) {
  const sigla = quien.match(/\(([A-ZÑ]{2,})\)/)?.[1] ?? quien.match(/^([A-ZÑ]{4,})\b/)?.[1];
  return sigla ? `el ${sigla}` : conSuArticulo(quien.split(',')[0]);
}
export const segun = ({ dice, quien }) => (dice.includes('según') ? '' : `, según ${enSiglas(quien)}`);
/** Lo último en recuperarse, de las que tienen quién lo diga. */
export function loUltimo(m) {
  const [x] = [...m.cajas.values()].filter((c) => c.columna > 0).flatMap((c) => c.vuelve.map((v) => ({ c, v }))).sort((p, q) => q.v.desde.localeCompare(p.v.desde));
  return x ? html`Lo último en recuperarse sería ${conArticulo(x.c)}, <strong>${x.v.dice}</strong>${segun(x.v)}.` : '';
}
/** Cómo se sabe lo que dice una flecha. */
export const CLASES = { medido: 'con datos', cuenta: 'cuenta publicada', estudio: 'un estudio', 'van juntos': 'van juntos, sin decir que uno traiga al otro', 'lo dice': 'alguien lo dice, sin contarlo' };
/** Una caja entera, para quien no ve el dibujo. */
export const deViva = (c) => (c.soloFrase ? `${c.dice}${c.ultimo ? ` ${suAno(c.ultimo)}, ${fue(c.ultimo)}.` : ''}` : [[c.nombre, c.unidad].filter(Boolean).join(', '), ...susCifras(c).map((x) => `${suAno(x)}, ${x === c.esperado ? seEspera(c) : fue(x)}`)].join('; '));
