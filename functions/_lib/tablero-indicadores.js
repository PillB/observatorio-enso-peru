// Los totales del frente interno que se escriben directamente en la consola, como los leen las pantallas: `tablero-indicadores/1`.
//
// Van aparte del documento interno porque son de verdad aunque lo demás siga en demostración, y porque no vencen: el último valor vale hasta que
// alguien escribe otro, y va siempre con su hora. Solo los recibe quien ve el frente interno entero. No llevan `autor`.
//
// Cada revisión guardada es un valor de la serie. Uno de antes que se escribe después entra en su lugar y no cambia el vigente
// (tablero-registros.js); el que se guarda de nuevo a la misma hora reemplaza al anterior, y sin número lo quita.
import { valoresDe } from '../../public/assets/js/tablero/indicadores-base.js';
import { aRegistro, horaZ, leerVigentes } from './tablero-base.js';
import { abrirLasQueSe } from './tablero-cifrado.js';
import { tiposEnPantallas } from './tablero-permisos.js';

/** Cuántas revisiones de cada indicador se leen: con una al día, un mes. Se abren en cada consulta: 8 indicadores con 30 cuestan unos 4 de los 10 ms de CPU
 * que da el plan gratuito, y la comparación con la semana anterior necesita 14 días. */
export const SERIE_MAX = 30;

// Por su índice (demo, id, rev): no se recorre el historial.
const SERIES = `SELECT r.tipo, r.id, r.rev, r.corte, r.autor, r.cuerpo FROM vigentes v CROSS JOIN registros r ON r.demo = 0 AND r.id = v.id
  AND r.rev > (SELECT MAX(x.rev) FROM registros x WHERE x.demo = 0 AND x.id = v.id) - ?1 WHERE v.demo = 0 AND v.tipo = 'indicador' ORDER BY r.id, r.rev`;

function aIndicador(vigente, revisiones) {
  const { id, tema, nombre, unidad, sentido } = vigente, serie = valoresDe(vigente, revisiones);
  return serie.length ? [{ id, tema, nombre, unidad, sentido, ...serie.at(-1), serie }] : [];
}

/** Un indicador con una sola revisión que no abre no se muestra: su último valor o su cambio podrían no ser los de verdad. Se cuenta, y la página lo dice. */
function quitaIlegibles(vigentes, revisiones, cerradas) {
  const malos = new Set(cerradas.map((x) => x.id)), buenas = (l) => l.filter((f) => !malos.has(f.id)).map(aRegistro);
  for (const clase of new Set(cerradas.map((x) => `${x.clase} ${x.cual}`))) console.error('tablero', 'cifrado', clase); // qué llave o qué fila, nunca un valor
  return { vigentes: buenas(vigentes), revisiones: buenas(revisiones), ilegibles: malos.size };
}

export async function indicadoresInternos({ db, env, session }, ahora) {
  if (!tiposEnPantallas(session).includes('indicador')) return null;
  const [guardados, { results }] = await Promise.all([leerVigentes(db, 0, 'indicador'), db.prepare(SERIES).bind(SERIE_MAX).all()]);
  const [v, r] = await Promise.all([guardados, results].map((l) => abrirLasQueSe(env, 0, 'indicador', l)));
  const { vigentes, revisiones, ilegibles } = quitaIlegibles(v.filas, r.filas, [...v.cerradas, ...r.cerradas]);
  return {
    schema: 'tablero-indicadores/1', generadoEn: horaZ(ahora), ...(ilegibles ? { ilegibles } : {}),
    indicadores: vigentes.filter((x) => x.visible).flatMap((x) => aIndicador(x, revisiones.filter((y) => y.id === x.id))),
  };
}
