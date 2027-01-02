// Las frases de «Lo que arrastra El Niño». Las cifras y lo que dice cada flecha vienen del documento, con su fuente; aquí solo se juntan. Lo que se espera va en condicional.
import { html } from '../../lib/dom.js';
import { MES_CORTO, fmtNumber } from '../../lib/format.js';
import { lista } from '../publico/alimentos-modelo.js';
import { DE_CIEN, entreCuanto, suHistoria, suRango, susCifras } from './arrastre-modelo.js';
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

/** Los puntos de la economía se cuentan contra un año sin El Niño. Con «puntos del PBI» encima, «−0,1» se tomaba por lo que bajó la pesca: se dice qué es, mientras todo lo que lleva la caja quite. El total es de la propia economía, y se queda con sus puntos. */
const PUNTOS = 'puntos del PBI', quitan = (c) => [c.esperado, c.antes].every((x) => !x || x.valor < 0);
const loQueQuita = (c) => (c.unidad === PUNTOS && c.id !== 'pbi' && quitan(c) ? `lo que le ${/^l[ao]s /.test(conArticulo(c)) ? 'quitan' : 'quita'} a la economía del país, en puntos` : null);
/** Cuánto se produce contra el año antes de cada El Niño: es una cuenta, y no lo que El Niño hizo. En la caja solo cabe «si antes producía 100». */
const loQueEs = (c) => (c.unidad === DE_CIEN ? 'cuánto produce, si el año antes de El Niño producía 100' : loQueQuita(c));
export const enQue = (c) => loQueEs(c) ?? (c.id === 'pbi' && c.unidad === PUNTOS ? `${PUNTOS}, por El Niño` : c.unidad);
/** El nombre de una caja y qué cuenta, en una línea. */
export const conSuUnidad = (c) => `${c.nombre}${c.unidad ? `${loQueEs(c) ? ':' : ','} ${enQue(c)}` : ''}`;
export const dosPuntos = (c) => (loQueEs(c) ? ':' : '');
/** La unidad en un renglón de la caja: si no cabe, sin aquello con lo que se compara, que se lee al tocarla. */
const suCorta = (unidad) => (unidad.length > CABEN * 1.4 ? unidad.split(/ contra | sin /)[0] : unidad), unidadCorta = ({ unidad }) => (unidad === DE_CIEN ? 'si antes producía 100' : suCorta(unidad));
/** Los miles van separados con un espacio, y solo desde cinco cifras, como en las frases del documento: en una misma caja no pueden salir «271.279» y «271 279». */
export const num = (v) => fmtNumber(v, 1).replace(/^-/, '−').replace(/^(−?\d)\.(\d{3})(?![\d.])/, '$1$2').replace(/\./g, '\u00a0');
/** Lo que dice cuánto sube o baja algo lleva su signo siempre: «13,2 y después más de 10» se leía como que la comida iba a costar menos. */
const CAMBIA = / en 12 meses|^puntos de la población|^% contra /;
const conSigno = (v, unidad) => `${v > 0 && CAMBIA.test(unidad ?? '') ? '+' : ''}${num(v)}`;
const conMas = ({ valor, masDe: mas, unidad }) => `${mas ? 'más de ' : ''}${conSigno(valor, unidad)}`;
/** «de −1,2 a −1,7»: del que menos al que más. Si uno baja y otro sube, del que baja al que sube. */
const entre = ([a, b], unidad) => { const [x, y] = a * b < 0 ? [Math.min(a, b), Math.max(a, b)] : [a, b]; return `de ${conSigno(x, unidad)} a ${conSigno(y, unidad)}`; };
/** Lo que se espera: una cifra o, si hay más de una fuente o la fuente da un rango, de cuánto a cuánto. */
export function seEspera(c) {
  const [a, b] = suRango(c);
  return a === b ? conMas({ ...c.esperado, unidad: c.unidad }) : c.esperado.masDe ? `de ${conSigno(a, c.unidad)} a más de ${conSigno(b, c.unidad)}` : entre([a, b], c.unidad);
}
/** «Si la primera temporada de pesca empieza tarde, serían…»: tres lectores repitieron la cifra como un hecho. Va con su condición, corta en la caja y con qué es lo que empieza donde cabe. ``null`` si su frase trae una que aquí no está, y entonces la cifra se queda en la frase. */
const CONDICIONES = [[/^Si [^,]*pesca[^,]* empieza tarde,/u, [' si empieza tarde', ' si la pesca empieza tarde']]];
export const suCondicion = ({ dice }) => (/^Si /u.test(dice ?? '') ? CONDICIONES.find(([asi]) => asi.test(dice))?.[1] ?? null : ['', '']);
/** Lo que se espera, en la tabla: la cifra con su año y su condición, o la frase entera si la condición no se sabe decir en corto. */
export const enLaTabla = (c) => (suCondicion(c) ? `${suAno(c.esperado)}: ${seEspera(c)}${suCondicion(c)[1]}.` : c.dice);
/** Una cifra que no es la que se espera para el año: con lo que otros calculan, de cuánto a cuánto. */
export const fue = (x) => { const [a, b] = entreCuanto(x, x.otros); return a === b || !x.otros?.length ? conMas(x) : entre([a, b], x.unidad); };
const DE_TODO_EL_ANO = /en el año/;
/** «en Morropón (Piura), del 27 al 28 de diciembre»: lo que se contó en un lugar y unos días va con los dos. Con el mes solo, una lluvia de un día se leía como la de todo el mes. */
const DE_UNOS_DIAS = /^en (\p{Lu}[\p{L} ]*?)(?: \([^)]*\))?, del (\d+) al (\d+) de (\p{L}{3})/u;
const deUnosDias = (que = '') => { const [, lugar, de, a, mes] = que.match(DE_UNOS_DIAS) ?? []; return lugar ? `${lugar}, ${de} al ${a} ${mes}` : null; };
/** «Comida comprada para la casa, en Lima»: si es de un solo lugar, su fecha lo lleva. Sin él, desde Arequipa se preguntaba de dónde era. */
const DE_UN_LUGAR = /, en \p{Lu}[\p{L} ]*$/u;
const suMes = (t) => (t === 'verano' ? t : MES_CORTO.find((_, i) => mesDe(`2000-${String(i + 1).padStart(2, '0')}`) === t));
/** «enero y febrero de 2027» es «ene y feb 2027»: puesta solo como «2027», la cifra de dos meses se leía como la de todo el año. */
function deUnosMeses(cuando) {
  const [, a, y, b, ano] = cuando.match(/^(\p{L}+)(?: (a|y) (\p{L}+))? de (\d{4})/u) ?? [], desde = suMes(a), hasta = suMes(b);
  return desde ? `${desde}${hasta ? ` ${y} ${hasta}` : ''} ${ano}` : null;
}
/** De cuándo es una cifra: el año o los meses que nombra su fuente, el mes si es la última que se contó o, si habla de dos años, el evento o los dos. */
export function suAno({ cuando, evento, mes, unidad, que }) {
  if (mes) return deUnosDias(que) ?? (DE_TODO_EL_ANO.test(unidad) ? mes.slice(0, 4) : `${mesDe(mes).slice(0, 3)} ${mes.slice(0, 4)}${DE_UN_LUGAR.exec(que)?.[0] ?? ''}`);
  const l = [...new Set(cuando.match(/\d{4}/g) ?? [])];
  return l.length === 1 ? deUnosMeses(cuando) ?? l[0] : evento ?? l.map((x, i) => (i ? x.slice(2) : x)).join('-');
}
/** Las cifras de una frase, sin los años: «1,2 y 1,7». */
const CIFRAS = /(\d+,\d+(?: (?:y|a) \d+,\d+)?)/;
/** Lo primero que se lee es la frase de la economía tal como se firmó: trae los dos años de este El Niño, y con uno solo parecería que cuesta menos que el de 1998. Sin esa caja, de qué se habla. */
export function titular(m) {
  const { dice } = m.cajas.get('pbi') ?? {};
  return dice ? entera(dice).split(CIFRAS).map((x, i) => (i % 2 ? html`<strong>${x}</strong>` : x)) : 'El Niño pasa del mar al campo, a la pesca y a las carreteras, y de ahí a la gente.';
}
const LA = /^(Universidad|Sociedad|FAO|Organización|Cámara)/, EL = /^(Instituto|Ministerio|Banco|Fondo|Consejo|Observatorio|CDC|[A-ZÑ]{4,}$)/;
const conSuArticulo = (q) => (LA.test(q) ? `la ${q}` : EL.test(q) ? `el ${q}` : q);
/** Una misma casa firma de tres maneras, y con dos nombres parecerían dos. */
const EL_BANCO = /BCRP|^Banco Central/;
/** «BCP» solo se leía como el BCRP. */
const EL_OTRO_BANCO = /^BCP\b/;
/** «el Banco Central», «el Instituto Peruano de Economía», «la Universidad de Lima»: quién lo dice, con su nombre y sin el documento ni el diario en que salió. */
export const quienEs = (quien) => { const [q] = quien.split(','); return EL_BANCO.test(q) ? 'el Banco Central' : EL_OTRO_BANCO.test(q) ? `el banco ${q}` : conSuArticulo(q.replace(/ \([^)]*\)/, '')); };
export const segun = ({ dice, quien }) => (dice.includes('según') ? '' : `, según ${quienEs(quien)}`);
/** La misma pérdida en soles, con su frase tal como se firmó: tres de cuatro lectores no sabían cuánto es un punto. Se va con lo que se espera. */
const EN_SOLES = /(\d[\d\u00a0]* millones de soles)/;
export const enSoles = (c) => (c?.esperado?.enSoles ? entera(c.esperado.enSoles.dice).split(EN_SOLES).map((x, i) => (i % 2 ? html`<strong>${x}</strong>` : x)) : null);
/** De quién es cada cifra de lo que se espera, año por año: «En 2027, 1,2 lo calcula el Banco Central; 1,7, BBVA Research». La caja las junta en un «de … a …». */
function quienesEseAno(x, otros) {
  const l = [x, ...otros].map((o) => ({ v: num(Math.abs(o.valor)), quien: quienEs(o.quien) }));
  return html`${l.map(({ v, quien }, i) => html`${i ? '; ' : `En ${suAno(x)}, `}<b>${v}</b>${i ? ',' : ' lo calcula'} ${quien}`)}`;
}
export const quienesLoCalculan = ({ esperado: x, otrosEsperado, otroAno: y }) => html`${y?.otros.length ? html`${quienesEseAno(y, y.otros)}. ` : ''}${quienesEseAno(x, otrosEsperado)}`;
/** De quién es cada cifra de una caja: cada quien una vez, con sus años. */
export function deQuienEs(c) {
  const suyos = new Map(), l = c.soloFrase ? [c.esperado, c.ultimo, c.antes].filter(Boolean) : suHistoria(c).concat(c.otroAno?.otros ?? [], c.otrosEsperado).filter((x) => x.quien).reverse();
  for (const x of l) suyos.set(quienEs(x.quien), new Set([...(suyos.get(quienEs(x.quien)) ?? []), suAno(x)]));
  return [...suyos].map(([quien, anos]) => `${lista([...anos])}, ${quien}`).join('; ');
}
const SIN_CORTAR = /(\d) (?=%|\d{3}(?!\d))/g;
/** Una frase del documento, tal cual, sin que el renglón separe «3» de «%» ni «249» de «952». */
export const entera = (t) => t.replace(SIN_CORTAR, '$1\u00a0');
/** Lo último en recuperarse, de las que tienen quién lo diga. */
export function loUltimo(m) {
  const [x] = [...m.cajas.values()].filter((c) => c.columna > 0).flatMap((c) => c.vuelve.map((v) => ({ c, v }))).sort((p, q) => q.v.desde.localeCompare(p.v.desde));
  return x ? html`Lo último en recuperarse sería ${conArticulo(x.c)}, <strong>${x.v.dice}</strong>${segun(x.v)}.` : '';
}
/** Cómo se sabe lo que dice una flecha. */
export const CLASES = { medido: 'con datos', cuenta: 'cuenta publicada', estudio: 'un estudio', 'van juntos': 'van juntos, sin decir que uno traiga al otro', 'lo dice': 'lo dice quien se nombra aquí' };
/** En la clave todavía no se nombra a nadie. */
export const EN_LA_CLAVE = { ...CLASES, 'lo dice': 'alguien lo dice, con su nombre' };
/** Debajo del nombre va la unidad; si el nombre ya la dice, quién lo calcula: «Empleos de la pesca, −20 000» se repitió al aire como un hecho. */
const diceQuien = ({ nombre, unidad, esperado }) => Boolean(esperado) && nombre.toLowerCase().startsWith(unidad.split(/[ ,]/)[0]);
export const bajoElNombre = (c) => (diceQuien(c) ? html`<small class="arr-segun">según ${quienEs(c.esperado.quien.split(' (')[0])}</small>` : html`<small>${unidadCorta(c)}</small>`); // el primero, como en su frase: los dos no caben
/** Lo que no se lee en una caja porque no cabe: sin dibujo, con sus cifras; con él, su nombre o su unidad si van cortados. */
export const loQueNoSeLee = (c, ancha) => (!ancha ? `. ${deViva(c)}` : enCorto(c) === c.nombre && !diceQuien(c) && unidadCorta(c) === enQue(c) ? '' : `. ${conSuUnidad(c)}`);
const deViva = (c) => (c.soloFrase ? `${c.dice}${c.ultimo ? ` ${suAno(c.ultimo)}, ${fue(c.ultimo)}.` : ''}` : [conSuUnidad(c), ...susCifras(c).map((x) => `${suAno(x)}, ${x === c.esperado ? `${seEspera(c)}${suCondicion(c)[1]}` : fue(x)}`)].join('; '));

// --- Los años de las otras veces ------------------------------------------------------------------------------------------------------

const susDos = ({ cuando }) => cuando.match(/\d{4}/g), SON = { 2: 'dos', 3: 'tres', 4: 'cuatro' };
/** «2023-24», que no se parte en dos renglones. */
const suAnoCorto = (c) => susDos(c).map((x, i) => (i ? x.slice(2) : x)).join('-\u2060');
/** Dos medios años que comparten uno son de un mismo El Niño: «1997-98, 1998» se leía como contado dos veces. */
function juntas(casos) {
  const l = [];
  for (const c of casos) {
    const comparten = susDos(c)[0] === susDos(l.at(-1)?.at(-1) ?? { cuando: '0000' }).at(-1);
    if (comparten) l.at(-1).push(c); else l.push([c]);
  }
  return l;
}
/** «en 1992, dos veces entre 1997 y 1998, y en 2015-16 y 2023-24». */
export function enQueAnos(casos) {
  const l = [];
  for (const g of juntas(casos)) {
    if (g.length > 1) l.push(`${SON[g.length]} veces entre ${susDos(g[0])[0]} y ${susDos(g.at(-1)).at(-1)}`, []);
    else l.push([...(l.pop() ?? []), suAnoCorto(g[0])]);
  }
  const dichos = l.filter((x) => x.length).map((x) => (Array.isArray(x) ? `en ${lista(x)}` : x));
  return dichos.length > 1 ? `${dichos.slice(0, -1).join(', ')}, y ${dichos.at(-1)}` : dichos[0];
}
