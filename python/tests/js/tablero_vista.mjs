// La vista completa de «Cómo amaneció» como la arma app.js, para las pruebas que dibujan esa pantalla.
const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { leeCapas } = await import(new URL('capas.js', JS));
const { INICIAL } = await import(new URL('mapa-vivo.js', JS));
const { adentro, afuera } = await import(new URL('modelo1.js', JS));
const { cincoTemas, contexto } = await import(new URL('temas.js', JS));

/** Lo que se arma de unas filas: los temas, lo que queda al pie y el mapa, sin el dibujo. */
export function deFilas(filas) {
  const capas = leeCapas(filas);
  return { filas, temas: cincoTemas(filas), sueltas: contexto(filas), mapa: { ...INICIAL, capas, capa: capas.coinciden, dibujo: '', falta: '' }, bloques: null, demo: {}, proximo: null };
}

export const deDocs = (docs, ahora, sedes = []) => ({ ...deFilas(afuera(docs, ahora)), bloques: docs.interno && adentro(docs.interno, ahora, sedes) });
