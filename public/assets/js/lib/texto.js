// Lo que escribe una persona, llevado a una forma en que «huayco», «huaico», «waico» y «HUAYCO!!» son la misma palabra.
//
// El Asistente reconocía cada tema con una lista de formas exactas: «huaico» sí y «huayco» no, «lluvia» sí y «llueve»
// no. Aquí cada palabra se compara por cómo suena (sin tildes, sin h muda, b y v iguales, y así), y los temas se
// escriben como raíces: «inund» sirve para inunda, inundó, inundando e inundación.

/** Sin tildes, mayúsculas ni signos. «Niño 3.4» queda «nino 3 4». */
export const plano = (s) => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

/** Los cambios de letra que no cambian cómo suena una palabra en el Perú, en orden: cada uno cuenta con los de antes. */
const SONIDOS = [
  [/ll/g, 'y'], [/(.)\1+/g, '$1'], [/x/g, 's'], [/ch/g, 'x'], [/ph/g, 'f'],
  [/^(?:[hg]?u|w)(?=a)/, 'w'], [/^(?:hu|u|w)(?=e)/, 'w'], [/h/g, ''], [/v/g, 'b'],
  [/qu(?=[ei])/g, 'k'], [/q/g, 'k'], [/c(?=[ei])/g, 's'], [/c/g, 'k'], [/z/g, 's'],
  [/g(?=[ei])/g, 'j'], [/gu(?=[ei])/g, 'g'], [/y(?![aeiou])/g, 'i'], [/n(?=[bp])/g, 'm'], [/(.)\1+/g, '$1'],
];
/** Una palabra (ya sin tildes) como suena: «huayco» → «waiko», «llover» y «yober» → «yober». Un número queda igual. */
export const suena = (w) => (/^\d+$/.test(w) ? w : SONIDOS.reduce((t, [de, a]) => t.replace(de, a), w));

/** Las abreviaturas de los mensajes de texto. «Soy» («soy de Piura») se lee «vivo»: tal cual sonaría como el índice SOI. */
const CORTAS = { soy: 'vivo', q: 'que', k: 'que', xq: 'porque', pq: 'porque', x: 'por', d: 'de', m: 'me', t: 'te', nro: 'numero', num: 'numero', tel: 'telefono', telf: 'telefono', fono: 'telefono', toy: 'estoy', ta: 'esta', tamos: 'estamos', pa: 'para', tb: 'tambien', dnd: 'donde' };

/** «Hola» suena igual que «ola», y «ola gigante» se quedaba en «gigante»: el saludo, que se escribe con h, pasa a ser otro. */
const HOLA = /^h+o+l+a+s*$/;

/** Las palabras de una frase, como suenan. */
export const palabras = (s) => plano(String(s ?? '').replace(/%/g, ' porcentaje ')).split(' ').filter(Boolean).map((w) => suena(HOLA.test(w) ? 'buenas' : CORTAS[w] || w));

/** Los saludos del principio y los ruegos del final: «hola buenas, bomberos por favor» pide lo mismo que «bomberos». */
const CORTESIA = new Set(palabras('buenas buenos buen dia dias tardes noches favor porfa porfavor gracias disculpe disculpen señor señorita amigo'));
const FAVOR = suena('favor');
export function sinCortesia(frase) {
  // «Por» solo es un ruego junto a «favor»: «¿por qué llueve?» no empieza con un ruego.
  const t = frase.filter((w, i) => !(w === 'por' && frase[i + 1] === FAVOR));
  let i = 0, j = t.length;
  while (i < j && CORTESIA.has(t[i])) i++;
  while (j > i && CORTESIA.has(t[j - 1])) j--;
  return i < j ? t.slice(i, j) : t;
}

/** Dónde deja de ser igual ``w`` a la raíz ``r``. */
function distinta(r, w) {
  let i = 0;
  while (i < r.length && r[i] === w[i]) i++;
  return i;
}
/** Para perdonar una letra se compara más a grandes rasgos: en «emergncia» la g ya no suena como en «emergencia». */
const grueso = (w) => w.replace(/k/g, 's').replace(/j/g, 'g').replace(/y/g, 'i').replace(/(.)\1+/g, '$1');
const CORTA = 5, LARGA = 7;
/** Si ``w`` empieza como la raíz ``r`` salvo una letra: cambiada, de más, de menos o dos seguidas al revés. La primera de
 * la raíz tiene que estar: sin eso, «fuente» pasaría por «puente». La última puede faltar solo si la raíz es larga, y en una
 * raíz corta no se perdona nada. */
export function casi(r, w) {
  const a = grueso(r), b = grueso(w), i = distinta(a, b);
  if (i === a.length) return true;
  if (i === 0 || a.length < CORTA) return false;
  if (i === a.length - 1) return a.length >= LARGA || b[i + 1] === a[i];
  const sigue = a.slice(i + 1), giro = grueso(a.slice(0, i) + a[i + 1] + a[i] + a.slice(i + 2));
  return b.startsWith(giro) || b.startsWith(sigue, i + 1) || b.startsWith(a.slice(i), i + 1) || b.startsWith(grueso(a.slice(0, i) + sigue));
}

/** La última letra de una raíz puede sonar de dos maneras según lo que siga: «desaparec» en desaparecer y en
 * desapareció suena con s, y «sec» en seco, con k. */
const DOBLES = { k: 's', g: 'j', i: 'y' };
const formas = (r) => (DOBLES[r.at(-1)] ? [r, r.slice(0, -1) + DOBLES[r.at(-1)]] : [r]);
/** Una pieza de un patrón: ``inund`` es una raíz, ``sos.`` la palabra entera, ``~emergenci`` acepta una letra mal. Con dos
 * letras o menos siempre es la palabra entera: «que», que suena «ke», no es el principio de «quebrada». */
function pieza(txt) {
  const r = suena(txt.replace(/[~.]/g, ''));
  if (txt.endsWith('.') || r.length <= 2) return (w) => w === r;
  if (txt.startsWith('~')) return (w) => formas(r).some((f) => casi(f, w));
  return (w) => formas(r).some((f) => w.startsWith(f));
}

/** Cuántas palabras caben entre dos piezas: «quitarme la vida», «quiero acabar con mi vida». Con ``+`` van seguidas y con
 * ``>`` delante caben más: «no puedo más con esta vida». */
const HUECO = 2, LEJOS = 5;
const HECHOS = new Map();
const parte = (y, i) => ({ hueco: i ? 0 : y.startsWith('>') ? LEJOS : HUECO, son: y.replace('>', '').split('/').map(pieza) });
/** «quier/quisier mori» → una lista de piezas, cada una con sus alternativas y las palabras que caben antes. */
function patron(p) {
  if (!HECHOS.has(p)) HECHOS.set(p, p.split(' ').flatMap((x) => x.split('+').map(parte)));
  return HECHOS.get(p);
}
/** Dónde termina el patrón si su pieza ``k`` se halla en ``t`` entre ``de`` y ``hasta``; -1 si no está. */
function sigue(t, piezas, k, de, hasta) {
  if (k === piezas.length) return de;
  for (let i = de; i < Math.min(hasta, t.length); i++) {
    if (!piezas[k].son.some((f) => f(t[i]))) continue;
    const fin = sigue(t, piezas, k + 1, i + 1, i + 2 + (piezas[k + 1]?.hueco || 0));
    if (fin >= 0) return fin;
  }
  return -1;
}

/** Si la frase (``palabras``) dice alguno de los patrones. */
export const dice = (t, patrones) => patrones.some((p) => sigue(t, patron(p), 0, 0, t.length) >= 0);
