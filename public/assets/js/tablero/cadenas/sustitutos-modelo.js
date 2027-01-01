// «En lugar de la papa»: cuánto cuesta la misma energía con otras comidas, y cuánto llega de ellas. Es una cuenta firmada que se repite en cada ronda (K16), no un efecto: nada aquí dice que una cosa suba por otra.

/** Las dos que se comparan con lo que falta. */
export const RAICES = ['camote', 'yuca'];
/** Todo el dibujo va en la misma escala, en % de la más larga de las tres: lo usual de lo que falta, lo que bastaría que trajeran las dos y lo más que trajeron. */
function tramos({ falta: { toneladas: falta, usual, record } }, suya, raices, basta) {
  const tope = Math.max(usual, basta, record.toneladas), en = (t) => (100 * t) / tope;
  return { basta: en(basta), llego: en(suya.toneladas), falta: en(falta), raices: raices.map((c) => en(c.toneladas)), record: en(record.toneladas) };
}
function una(x) {
  const de = (id) => x.comidas.find((c) => c.id === id), suya = de(x.id), raices = RAICES.map(de), juntas = raices.reduce((s, c) => s + c.toneladas, 0);
  /* Alimentan más que la papa: con menos toneladas que las que faltan, bastaría. El documento que no lo cuenta así pide las mismas. */
  const basta = x.falta.bastaria ?? juntas + x.falta.toneladas;
  return { ...x, suya, raices, basta, dibujo: tramos(x, suya, raices, basta), precios: x.comidas.toSorted((a, b) => a.energia - b.energia), masCara: Math.max(...x.comidas.map((c) => c.energia)) };
}
/** Casi siempre no hay ninguno: sale solo si falta 10 % o más, cambiar cuesta menos de la mitad y no alcanza. */
export function prepara({ sustitutos = [] }) {
  return { l: sustitutos.map(una) };
}
