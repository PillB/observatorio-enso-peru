// K24: si las oficinas de agricultura informan menos siembra después de un año con poca lluvia, caluroso o de precios altos.
import { CAUSA, dentro, enLima, enlaceWeb, EPISODIOS, esFecha, exige, firmado, JUNTAS, num, ordenados } from './reglas-base.js';

/** La lluvia, el calor y el precio van siempre juntos: con la lluvia sola se creería que lo demás no se miró. Por eso no se acepta ni una clave de menos ni una de más. */
const PIEZA = ['id', 'firma', 'fuentes', 'frase', 'campanas', 'vence', 'lluvia', 'calor', 'precio'];
const CIFRA = ['valor', 'rango', 'campanas', 'departamentos'], DICE = ['frase', 'evidencia'];
const trae = (x, claves) => x !== null && typeof x === 'object' && Object.keys(x).toSorted().join() === claves.toSorted().join();
const estanLasTres = (x) => trae(x, PIEZA) && trae(x.lluvia, [...DICE, 'porcentajeDeLluvia', ...CIFRA]) && trae(x.precio, [...DICE, 'porcentajeDePrecio', ...CIFRA])
  && trae(x.calor, [...DICE, 'grados', 'papa', 'verduras']) && trae(x.calor.papa, CIFRA) && trae(x.calor.verduras, CIFRA);
const CAMPANAS = /^(\d{4})-(\d{2}) a (\d{4})-(\d{2})$/;
/** «2000-01 a 2024-25»: cada campaña termina al año siguiente, y caben las que dice la cifra de la lluvia. */
const anos = (x) => (CAMPANAS.exec(x.campanas) ?? []).slice(1).map(Number);
const cabenEn = ([a, b, c, d], cuantas) => (a + 1) % 100 === b && (c + 1) % 100 === d && c - a + 1 >= cuantas;
const medida = ({ valor, rango: [de, a], campanas, departamentos }, minimo) => ordenados([de, valor, a]) && campanas >= minimo && num(departamentos);
const noSeVe = (x) => medida(x, EPISODIOS['no-se-ve']) && dentro(0, x.rango);
/** Precio 50 % más alto y ni 5 % de diferencia: más que eso ya no es «casi la misma». */
const CASI = 5;
const entera = (v) => Math.round(Math.abs(v));
const LLUEVE = /llueve (\d+) % menos .*informar (\d+) % menos .*\(entre (\d+) y (\d+) % menos\), en los (\d+) departamentos/u;
const VALIA = /valía (\d+) % más .*entre (\d+) % menos y (\d+) % más/u, TITULO = /^De (\d{4}) a (\d{4}), no se ve que .* con el calor ni con el precio\. .*lluvia, .* informar (\d+) % menos\.$/u;
const cifras = (regla, frase) => (regla.exec(frase) ?? []).slice(1).join();
function laLluvia(l, donde) {
  exige(l.evidencia === 'asociacion' && medida(l, EPISODIOS.asociacion) && l.rango[1] < 0, 'K24', `${donde}: con menos lluvia se informa menos papa, y su rango toca el cero o no dice de cuántas campañas sale`);
  exige(cifras(LLUEVE, l.frase) === [-l.porcentajeDeLluvia, ...[l.valor, l.rango[1], l.rango[0]].map(entera), l.departamentos].join(), 'K24', `${donde}: la frase de la lluvia no dice las cifras de al lado: «${l.frase}»`);
}
function elCalor(c, donde) {
  exige(c.evidencia === 'no-se-ve' && num(c.grados) && noSeVe(c.papa) && noSeVe(c.verduras), 'K24', `${donde}: con el calor no se ve nada, y un rango deja fuera el cero o no dice de cuántas campañas sale`);
  exige(/^No se ve que/u.test(c.frase), 'K24', `${donde}: con el calor no se ve, y su frase no lo dice así: «${c.frase}»`);
}
function elPrecio(p, donde) {
  exige(p.evidencia === 'no-se-ve' && noSeVe(p) && p.rango.every((v) => Math.abs(v) <= CASI), 'K24', `${donde}: con la papa más cara se informa casi lo mismo, y su rango pasa de ${CASI} % o deja fuera el cero`);
  exige(cifras(VALIA, p.frase) === [p.porcentajeDePrecio, ...p.rango.map(entera)].join(), 'K24', `${donde}: la frase del precio no dice las cifras de al lado: «${p.frase}»`);
}
/** Lo que se sabe es lo que informan las oficinas: cuando los agricultores dijeron en mayo que sembrarían más, ellas casi no lo recogieron. */
const INFORMA = /inform/iu, SEMBRARON = /sembr(ó|aron)(?!\p{L})/iu;
function loQueDicen({ frase, lluvia, calor, precio }, donde) {
  [frase, lluvia.frase, calor.frase, precio.frase].forEach((t) => exige(!CAUSA.test(t) && INFORMA.test(t) && !SEMBRARON.test(t), 'K24', `${donde}: una frase dice que una cosa pasa por otra, o no dice que es lo que se informa: «${t}»`));
  [frase, lluvia.frase].forEach((t) => exige(JUNTAS.test(t), 'K5', `${donde}: una frase no dice que solo van juntas: «${t}»`));
}

export function siembra(x, doc) {
  const donde = `lo que se informa sembrado, «${x.id}»`;
  exige(doc.siembra.length === 1 && estanLasTres(x), 'K24', `${donde}: la lluvia, el calor y el precio van juntos, una sola vez y sin nada más`);
  exige(firmado(x) && x.fuentes.length > 0 && x.fuentes.every((f) => f.institucion && enlaceWeb(f.url)), 'K24', `${donde}: no dice de quién son sus datos o quién lo revisó aparte`);
  exige(esFecha(x.vence) && enLima(doc.generado) <= x.vence && cabenEn(anos(x), x.lluvia.campanas), 'K24', `${donde}: ya venció, o no dice de qué campaña a cuál`);
  laLluvia(x.lluvia, donde);
  elCalor(x.calor, donde);
  elPrecio(x.precio, donde);
  const [primera, , ultima] = anos(x);
  exige(cifras(TITULO, x.frase) === [primera, ultima + 1, entera(x.lluvia.valor)].join(), 'K24', `${donde}: el título no dice las cifras de al lado: «${x.frase}»`);
  loQueDicen(x, donde);
}
