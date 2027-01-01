// K24: si la cifra oficial de lo sembrado fue otra después de un año con poca lluvia, caluroso o de precios altos.
import { CAUSA, dentro, enLima, enlaceWeb, EPISODIOS, esFecha, exige, firmado, num, ordenados } from './reglas-base.js';

/** La lluvia, el calor y el precio van siempre juntos: con la lluvia sola se creería que lo demás no se miró. Por eso no se acepta ni una clave de menos ni una de más. */
const PIEZA = ['id', 'firma', 'fuentes', 'titulo', 'campanas', 'vence', 'lluvia', 'calor', 'precio'];
const CIFRA = ['valor', 'rango', 'campanas', 'departamentos'], DICE = ['frase', 'evidencia'];
const trae = (x, claves) => x !== null && typeof x === 'object' && Object.keys(x).toSorted().join() === claves.toSorted().join();
const estanLasTres = (x) => trae(x, PIEZA) && trae(x.lluvia, [...DICE, 'porcentajeDeLluvia', ...CIFRA]) && trae(x.precio, [...DICE, 'porcentajeDePrecio', ...CIFRA])
  && trae(x.calor, [...DICE, 'grados', 'papa', 'verduras']) && trae(x.calor.papa, CIFRA) && trae(x.calor.verduras, CIFRA);
const CAMPANAS = /^(\d{4})-(\d{2}) a (\d{4})-(\d{2})$/;
/** «2000-01 a 2024-25»: cada campaña termina al año siguiente, y caben las que dice la cifra de la lluvia. */
const cabenEn = (texto, cuantas) => {
  const [, a, b, c, d] = (CAMPANAS.exec(texto) ?? []).map(Number);
  return (a + 1) % 100 === b && (c + 1) % 100 === d && c - a + 1 >= cuantas;
};
const medida = ({ valor, rango: [de, a], campanas, departamentos }, minimo) => ordenados([de, valor, a]) && campanas >= minimo && num(departamentos);
const noSeVe = (x) => medida(x, EPISODIOS['no-se-ve']) && dentro(0, x.rango);
/** Precio 50 % más alto y ni 5 % de diferencia: más que eso ya no es «casi la misma». */
const CASI = 5;
const entera = (v) => Math.round(Math.abs(v));
/** «Suele»: la lluvia y la cifra van juntas, y no se dice que una traiga a la otra. */
const LLUEVE = /llueve (\d+) % menos .*suele ser (\d+) % menor \(entre (\d+) y (\d+) %\), en los (\d+) departamentos/u, VALIA = /valía (\d+) % más .*entre (\d+) % menos y (\d+) % más/u;
const cifras = (regla, frase) => (regla.exec(frase) ?? []).slice(1).join();
function laLluvia(l, donde) {
  exige(l.evidencia === 'asociacion' && medida(l, EPISODIOS.asociacion) && l.rango[1] < 0, 'K24', `${donde}: con menos lluvia la cifra es menor, y su rango toca el cero o no dice de cuántas campañas sale`);
  exige(cifras(LLUEVE, l.frase) === [-l.porcentajeDeLluvia, ...[l.valor, l.rango[1], l.rango[0]].map(entera), l.departamentos].join(), 'K24', `${donde}: la frase de la lluvia no dice las cifras de al lado: «${l.frase}»`);
}
/** «No se ve» va con su tamaño: solo, se lee «no cambia». */
const lado = (v) => (entera(v) === 0 ? 'igual' : `${entera(v)} % ${v < 0 ? 'menor' : 'mayor'}`), deA = ({ rango }) => `de ${rango.map(lado).join(' a ')}`;
function elCalor(c, donde) {
  exige(c.evidencia === 'no-se-ve' && c.grados === 0.5 && noSeVe(c.papa) && noSeVe(c.verduras), 'K24', `${donde}: con medio grado más no se ve nada, y un rango deja fuera el cero o no dice de cuántas campañas sale`);
  exige(/^No se ve que/u.test(c.frase) && c.frase.includes(`con medio grado más, fue ${deA(c.papa)} en la papa, y ${deA(c.verduras)} en cebolla`), 'K24', `${donde}: la frase del calor no dice que no se ve, o no da su tamaño: «${c.frase}»`);
}
function elPrecio(p, donde) {
  exige(p.evidencia === 'no-se-ve' && noSeVe(p) && p.rango.every((v) => Math.abs(v) <= CASI), 'K24', `${donde}: con la papa más cara la cifra es casi la misma, y su rango pasa de ${CASI} % o deja fuera el cero`);
  exige(cifras(VALIA, p.frase) === [p.porcentajeDePrecio, ...p.rango.map(entera)].join(), 'K24', `${donde}: la frase del precio no dice las cifras de al lado: «${p.frase}»`);
}
/** Lo que se sabe es la cifra de las oficinas: cuando los agricultores dijeron en mayo que sembrarían más, ella casi no se movió. */
const OFICIAL = /cifra oficial/u, SEMBRARON = /sembr(ó|aron)(?!\p{L})/iu;
function loQueDicen({ lluvia, calor, precio }, donde) {
  [lluvia.frase, calor.frase, precio.frase].forEach((t) => exige(!CAUSA.test(t) && OFICIAL.test(t) && !SEMBRARON.test(t), 'K24', `${donde}: una frase dice que una cosa pasa por otra, o no dice que es la cifra oficial: «${t}»`));
}

export function siembra(x, doc) {
  const donde = `la cifra oficial de lo sembrado, «${x.id}»`;
  exige(doc.siembra.length === 1 && estanLasTres(x), 'K24', `${donde}: la lluvia, el calor y el precio van juntos, una sola vez y sin nada más`);
  exige(firmado(x) && x.fuentes.length > 0 && x.fuentes.every((f) => f.institucion && enlaceWeb(f.url)), 'K24', `${donde}: no dice de quién son sus datos o quién lo revisó aparte`);
  exige(esFecha(x.vence) && enLima(doc.generado) <= x.vence && cabenEn(x.campanas, x.lluvia.campanas), 'K24', `${donde}: ya venció, o no dice de qué campaña a cuál`);
  laLluvia(x.lluvia, donde);
  elCalor(x.calor, donde);
  elPrecio(x.precio, donde);
  exige(/otros años/u.test(x.titulo) && !/\d/u.test(x.titulo), 'K24', `${donde}: el título no dice que es de otros años, o promete una cifra: «${x.titulo}»`);
  loQueDicen(x, donde);
}
