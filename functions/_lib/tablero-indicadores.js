// Los totales del frente interno que se escriben directamente en la consola, como los leen las pantallas: `tablero-indicadores/1`.
//
// Van aparte del documento interno porque son de verdad aunque lo demás siga en demostración, y porque no vencen: el último valor vale hasta que
// alguien escribe otro, y va siempre con su hora. Solo los recibe quien ve el frente interno entero. No llevan `autor`.
//
// Cada revisión guardada es un valor de la serie. Uno de antes que se escribe después entra en su lugar y no cambia el vigente
// (tablero-registros.js); el que se guarda de nuevo a la misma hora reemplaza al anterior, y sin número lo quita.
import { valoresDe } from '../../public/assets/js/tablero/indicadores-base.js';
import { aRegistro, horaZ, leerVigentes } from './tablero-base.js';
import { tiposEnPantallas } from './tablero-permisos.js';

/** Cuántas revisiones de cada indicador se leen: con una al día, dos meses. Se leen en cada consulta, y la base da 5 millones de filas al día. */
export const SERIE_MAX = 60;

// Por su índice (demo, id, rev): no se recorre el historial.
const SERIES = `SELECT r.tipo, r.id, r.rev, r.corte, r.autor, r.cuerpo FROM vigentes v CROSS JOIN registros r ON r.demo = 0 AND r.id = v.id
  AND r.rev > (SELECT MAX(x.rev) FROM registros x WHERE x.demo = 0 AND x.id = v.id) - ?1 WHERE v.demo = 0 AND v.tipo = 'indicador' ORDER BY r.id, r.rev`;

function aIndicador(vigente, revisiones) {
  const { id, tema, nombre, unidad, sentido } = vigente, serie = valoresDe(vigente, revisiones);
  return serie.length ? [{ id, tema, nombre, unidad, sentido, ...serie.at(-1), serie }] : [];
}

export async function indicadoresInternos(db, session, ahora) {
  if (!tiposEnPantallas(session).includes('indicador')) return null;
  const [vigentes, { results }] = await Promise.all([leerVigentes(db, 0, 'indicador'), db.prepare(SERIES).bind(SERIE_MAX).all()]);
  const revisiones = results.map(aRegistro);
  return {
    schema: 'tablero-indicadores/1', generadoEn: horaZ(ahora),
    indicadores: vigentes.map(aRegistro).filter((v) => v.visible).flatMap((v) => aIndicador(v, revisiones.filter((r) => r.id === v.id))),
  };
}
