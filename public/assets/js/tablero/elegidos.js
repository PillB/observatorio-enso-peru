// Los números que cada persona eligió ver en cada tema: los de siempre, un total listo o una fórmula suya. Un indicador solo entra
// en su tema: uno guardado en otro se salta. Funciones puras, sin HTML.
import { calcula, listo } from './formulas.js';
import { medidaDe, medidasDe } from './medidas.js';
import { colorDe } from './color-tema.js';
import { conPeriodo } from './periodo-temas.js';
import { conSemaforo, medidaDelNumero } from './semaforo.js';
import { cincoTemas, deLejos, NUMEROS } from './temas.js';

/** Hasta cuántos números se eligen en un tema. En una vista propia, lo que no entra se corre dentro de su sección (seCorre, en pantalla1.js): la página no crece. */
export const CABEN = 6;
/** Un tema que ya trae más de los que caben (Servicios, con tres en un renglón) los conserva: si no, cambiar uno borraba el último. */
export const cabenEn = (tema) => Math.max(CABEN, tema.numeros.length);

const deSiempre = (tema) => tema.numeros.map((x) => ({ id: x.id, clase: 'siempre', numero: x.deHoy || x, entrada: [x.de, () => x] }));
const deMedida = (m, filas) => ({ id: m.id, clase: 'listo', numero: listo(m, filas), entrada: [m.fila, () => listo(m, filas)] });
const deFormula = (f, filas) => ({ id: f.id, clase: 'formula', formula: f, numero: calcula(f, filas), entrada: [medidaDe(f.medida).fila, () => calcula(f, filas)] });

/** Lo que se puede poner en ``tema`` (uno de cincoTemas, con sus números de siempre): [{id, clase, numero, entrada}]. */
export function opciones(tema, filas, formulas) {
  return [
    ...deSiempre(tema),
    ...medidasDe(tema.id).filter((m) => m.pais && !m.ya).map((m) => deMedida(m, filas)),
    ...formulas.filter((f) => medidaDe(f.medida).tema === tema.id).map((f) => deFormula(f, filas)),
  ];
}

/** Un indicador listo o una fórmula por su id; null si no es ninguno de los dos. */
export function numeroPor(id, filas, formulas) {
  const m = medidaDe(id), f = formulas.find((x) => x.id === id);
  return m ? listo(m, filas) : f ? calcula(f, filas) : null;
}

/** Los ids que se ven en ``tema``; ``perdidos``: los guardados que ya no existen o no son de este tema. */
export function idsDe(tema, son, guardados = []) {
  const hay = new Set(son.map((x) => x.id)), ids = guardados.filter((id) => hay.has(id)).slice(0, cabenEn(tema));
  return { ids: ids.length ? ids : tema.numeros.map((x) => x.id), perdidos: guardados.filter((id) => !hay.has(id)) };
}

/** El color de cada tema con el método y los pesos de la persona. Va aparte: los números, el orden y los avisos no lo siguen. */
export const conNiveles = (temas, { niveles }) => temas.map((t) => (niveles[t.id] ? { ...t, color: colorDe(t, deLejos, niveles[t.id]) } : t));

/** ``ids`` con ``nuevo`` donde estaba ``era``; sin ``nuevo``, lo quita, y sin ``era``, lo agrega al final. Se busca por su nombre y no por su lugar: otra pestaña
 * pudo quitar uno, y el lugar sería de otro. ``null`` si ya no está, si el nuevo ya se ve o si no cabe. */
export function enSuLugar(ids, era, nuevo, caben = CABEN) {
  const k = era === undefined ? ids.length : ids.indexOf(era);
  if (k < 0 || k >= caben || ids.includes(nuevo)) return null;
  return [...ids.slice(0, k), ...(nuevo ? [nuevo] : []), ...ids.slice(k + 1)];
}

/** Por la medida y no por el id: «respiratorias» y «respiratorias-se» son el mismo dato, y contado dos veces cambiaba «1 de 2» por «2 de 3». */
const cualEs = (x) => medidaDelNumero(x) ?? x.id;
/** Los temas con los números de la persona. Los de siempre que quitó pasan a ``despues``: se ven al abrir el tema. Su nivel, su lista y sus reglas siguen saliendo de la vista entera: elegir un número no
 * baja una alerta, y lo rojo que ningún número explica se nombra debajo (``mas``, en temas.js). */
export function conNumeros(temas, filas, { numeros, formulas, periodo = 'hoy' }) {
  if (!Object.keys(numeros).length) return temas;
  const elegidos = Object.fromEntries(temas.map((t) => {
    const son = opciones(t, filas, formulas);
    return [t.id, idsDe(t, son, numeros[t.id]).ids.map((id) => son.find((x) => x.id === id).entrada)];
  }));
  const suyos = new Map(cincoTemas(filas, { ...NUMEROS, ...elegidos }).map((t) => [t.id, t]));
  const quitados = (t, van) => [...t.numeros, ...t.despues].filter((x) => !van.some((y) => cualEs(y) === cualEs(x)));
  const con = conSemaforo(temas.map((t) => { const van = suyos.get(t.id); return numeros[t.id] ? { ...t, numeros: van.numeros, mas: van.mas, despues: quitados(t, van.numeros) } : t; }), filas);
  return conPeriodo(con, filas, periodo).map((t) => numeros[t.id] ? { ...t, numeros: t.numeros.map((x) => ({ ...x, personalizado: true })) } : t);
}
