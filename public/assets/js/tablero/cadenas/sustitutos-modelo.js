// «En lugar de la papa»: cuánto cuesta la misma energía con otras comidas, y cuánto llega de ellas. Es una cuenta firmada que se repite en cada ronda (K16), no un efecto: nada aquí dice que una cosa suba por otra.

/** Las dos que se comparan con lo que falta. */
export const RAICES = ['camote', 'yuca'];
/** Todo el dibujo va en la misma escala, en % de la más larga de las tres: lo usual de lo que falta, lo que las dos tendrían que traer y lo más que trajeron. */
function tramos({ falta: { toneladas: falta, usual, record } }, suya, raices) {
  const juntas = raices.reduce((s, c) => s + c.toneladas, 0), tope = Math.max(usual, juntas + falta, record.toneladas), en = (t) => (100 * t) / tope;
  return { juntas, mas: (100 * falta) / juntas, llego: en(suya.toneladas), falta: en(falta), raices: raices.map((c) => en(c.toneladas)), record: en(record.toneladas) };
}
function una(x) {
  const de = (id) => x.comidas.find((c) => c.id === id), suya = de(x.id), raices = RAICES.map(de);
  return { ...x, suya, raices, dibujo: tramos(x, suya, raices), precios: x.comidas.toSorted((a, b) => a.energia - b.energia), masCara: Math.max(...x.comidas.map((c) => c.energia)) };
}
/** Casi siempre no hay ninguno: sale solo si falta 10 % o más, cambiar cuesta menos de la mitad y no alcanza. */
export function prepara({ sustitutos = [] }) {
  return { l: sustitutos.map(una) };
}
