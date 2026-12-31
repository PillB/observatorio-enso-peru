// El costo mensual de los alimentos básicos, partido por alimento: con esto se comprueba que la cifra publicada salga de sus propios precios
// y se dice cuánto depende de un solo alimento. Funciones puras, sin HTML. Reglas y fuentes: docs/tablero/alimentos.md.

/** Lo que la fuente da por envase y no por kilo: cómo se dice y cuántos kilos trae. El aceite pesa 0,92 kg por litro. */
export const ENVASE = { Leche: { dice: 'la lata de 395 g', corto: 'lata', kilos: 0.395 }, Aceite: { dice: 'la botella de 900 ml', corto: 'botella', kilos: 0.83 } };
const suma = (l, k) => l.reduce((s, x) => s + x[k], 0);

/** Lo que cuesta cada alimento en el mes y lo que costaba con el precio del mes anterior, con los mismos kilos: [{ n, hoy, antes }]. */
export function partidas({ conjunto, alimentos }) {
  return Object.entries(conjunto.kilos).map(([n, kilos]) => {
    const { precio, mes } = alimentos.find((x) => x.n === n), hoy = (kilos / 12) * (precio / (ENVASE[n]?.kilos ?? 1));
    return { n, hoy, antes: hoy / (1 + mes / 100) };
  });
}
export const total = (l) => suma(l, 'hoy');
export const variacion = (l) => 100 * (suma(l, 'hoy') / suma(l, 'antes') - 1);
/** La variación si el precio de ese alimento no se hubiera movido: el resto de la canasta queda igual. */
export const sinSuAlza = (l, n) => variacion(l.map((x) => (x.n === n ? { ...x, hoy: x.antes } : x)));
const elQueMasEmpuja = (l) => [...l].sort((a, b) => b.hoy - b.antes - (a.hoy - a.antes))[0].n;

/** De unos departamentos, el alimento que más empuja en la mayoría y los que igual llegarían al corte sin su alza. null si no hay qué partir. */
export function decisivo(deptos, corte) {
  const partes = deptos.filter((d) => Object.keys(d.conjunto.kilos).length).map((d) => ({ codigo: d.codigo, l: partidas(d) }));
  if (!partes.length) return null;
  const empujan = partes.map((x) => elQueMasEmpuja(x.l)), veces = (n) => empujan.filter((x) => x === n).length, [n] = [...empujan].sort((a, b) => veces(b) - veces(a));
  return { n, siguen: partes.filter((x) => +sinSuAlza(x.l, n).toFixed(6) >= corte).map((x) => x.codigo) };
}
