// Listas que no se muestran enteras. Una lista cortada sin decirlo se lee como completa: quien no encuentra su provincia,
// su peligro o su aviso entiende que no está. Por eso aquí cortar y contar lo que falta es una sola operación.

/** Las primeras ``tope`` y cuántas faltan. Si falta una sola, van todas: decir «y 1 más» ocupa lo mismo que nombrarla. */
export function corta(lista, tope) {
  const van = lista.length > tope + 1 ? lista.slice(0, tope) : lista;
  return { van, faltan: lista.length - van.length };
}

/** «A, B y C»; con ``tope``, «A, B, C y 5 más». «e» ante el sonido i: «Arequipa e Ica», «lluvias e inundaciones». */
export function joinEs(lista, tope = Infinity) {
  const { van, faltan } = corta(lista.filter(Boolean), tope);
  if (faltan) return `${van.join(', ')} y ${faltan} más`;
  const y = /^(i|í|hi(?!e))/i.test(van.at(-1) || '') ? 'e' : 'y';
  return van.length > 1 ? `${van.slice(0, -1).join(', ')} ${y} ${van.at(-1)}` : van[0] || '';
}
