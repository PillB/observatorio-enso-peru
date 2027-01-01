// El corte provisional del Chira en Sullana, que el equipo aceptó el 31 de diciembre de 2026, en la ficha de los expertos. Es el mismo de su umbral propuesto (propuestas.mjs).
// Solo esa ficha: lo que entra y sale de Poechos sigue sin color, porque el corte no se probó para la represa.
const ID = 'caudal-sullana';
const desde = (v) => [[{ mira: 'valor', desde: v }]];
const PORQUE = 'Provisional: el equipo lo aceptó el 31 de diciembre de 2026, a la espera de un ingeniero del río. No hallamos un umbral oficial para este punto. Aguas abajo, en el puente Simón Rodríguez, la prensa cita 1300 como rojo del SENAMHI. ¿Lo dejan así o qué corte le ponen?';
const DANO = {
  tipo: 'parcial',
  texto: 'Desde 2016, en 11 crecidas que llegaron a entre 1300 y 1799 no se reportó ningún desborde; de 1800 a 2499 se reportó en 1 de 3, y desde 2500, en 4 de 6. Son pocos casos. Se comparó lo más alto en 24 horas, lo mismo que muestra esta ficha.',
  discutir: '¿Desde qué caudal entra agua a los cultivos en Sullana, y desde cuál llega a las casas? El 1800 se apoya en un solo desborde, el del 12 de marzo de 2026.',
  enlace: ['Informe del 12 de marzo de 2026, con 1850 m³/s en Sullana (PECHP, PDF)', 'https://servicios.regionpiura.gob.pe/datosh/pdf/2026-03-12'],
};
/** El caudal lo dice el operador; el daño, la prensa, que ese día solo da el caudal de otro punto (1579,79 en el puente Simón Rodríguez). */
const NOTICIA = ['El desborde del 12 de marzo de 2026 (El Tiempo)', 'https://eltiempo.pe/local/sullana-crecida-del-rio-arraso-con-cultivos-de-arroz-y-platano/'];
export function conChira(ficha, umbrales) {
  if (ficha.id !== ID) return ficha;
  const [medio, alto] = umbrales[ID].nivel;
  return { ...ficha, corte: { ...ficha.corte, ambar: desde(medio), rojo: desde(alto), porque: PORQUE }, dano: DANO, enlaces: [NOTICIA] };
}
