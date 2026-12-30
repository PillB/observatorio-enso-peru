// Lo que decía un número que venció sin otro que lo reemplace: «decía 55; no llegó otro». El número sigue en «s/d», sin color y sin cambio,
// porque un aviso de ayer no vale hoy; pero de cuánto era sirve para saber qué buscar. Función pura.
//
// Sale de armar otra vez los temas a la hora en que se hizo el documento, y no de las filas de ahora: con las horas pasan a otra lista los hechos
// que terminaron, y una cuenta hecha sobre lo que queda daba 14 donde la pantalla había mostrado 16.

/** Un cero no se repite: «decía 0» se leería como que no pasa nada. Lo que ya venía atrasado tiene su propio texto. */
const sirve = (y) => Boolean(y) && y.hay && !y.viejo && y.grande !== '0';
const dicho = (x, y) => (sirve(y) ? { ...x, que: y.que, extra: `decía ${y.grande}; no llegó otro`, motivo: `${x.motivo}. Lo último decía ${y.grande} ${y.que}`, hora: y.hora } : x);
const todos = (temas) => temas.flatMap((t) => [...t.numeros, ...t.despues]);

/** ``temas``: los de ahora (cincoTemas); ``alLlegar``: los mismos a la hora del documento. Se pide solo si a alguno le falta el dato. */
export function conLoUltimo(temas, alLlegar) {
  if (todos(temas).every((x) => x.hay)) return temas;
  const antes = new Map(todos(alLlegar()).map((y) => [y.id, y])), pon = (x) => (x.hay ? x : dicho(x, antes.get(x.id)));
  return temas.map((t) => ({ ...t, numeros: t.numeros.map(pon), despues: t.despues.map(pon) }));
}
