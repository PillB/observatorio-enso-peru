// Las vistas completas de «Cómo amaneció» y «Lo que viene» como las arma app.js, para las pruebas que dibujan esas pantallas.
const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { leeCapas } = await import(new URL('capas.js', JS));
const { INICIAL } = await import(new URL('mapa-vivo.js', JS));
const { adentro, afuera } = await import(new URL('modelo1.js', JS));
const { medidas, senales } = await import(new URL('modelo2.js', JS));
const { capaPrevista, JUNTOS, leeLoQueViene, temasPrevistos } = await import(new URL('porvenir.js', JS));
const { cincoTemas, contexto } = await import(new URL('temas.js', JS));

/** Lo que se arma de unas filas: los temas, lo que queda al pie y el mapa, sin el dibujo. */
export function deFilas(filas) {
  const capas = leeCapas(filas);
  return { filas, temas: cincoTemas(filas), sueltas: contexto(filas), mapa: { ...INICIAL, capas, capa: capas.coinciden, dibujo: '', falta: '' }, bloques: null, demo: {}, proximo: null };
}

export const deDocs = (docs, ahora, sedes = []) => ({ ...deFilas(afuera(docs, ahora)), bloques: docs.interno && adentro(docs.interno, ahora, sedes) });

/** ``capa`` y ``dia``: lo que alguien tocó en el mapa. */
export function deLoQueViene(docs, ahora, { dengue = null, capa = 'lluvia-viene', dia = JUNTOS, ...mas } = {}) {
  const leido = leeLoQueViene(docs, dengue, ahora), filas = afuera(docs, ahora);
  return { docs, viene: { leido, temas: temasPrevistos(leido, { camas: leeCapas(filas).uviclin, filas }), capa: capaPrevista(capa, dia, leido) }, geo: { pais: null, falla: false },
    medidas: medidas(docs.interno, ahora), senales: senales(docs, ahora), avances: [], demo: {}, hayInterno: Boolean(docs.interno), ...mas };
}
