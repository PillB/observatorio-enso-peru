// Los umbrales propuestos de cada indicador: desde cuánto su nivel es medio o alto y qué tan grande es un cambio para marcarlo. Funciones puras; los números los
// calcula docs/tablero/umbrales/genera.mjs. No cambian el semáforo, que tiene sus propias reglas (cortes-gravedad.js): esto pinta la flecha y se lee en la ventana.
import { diaLima, DIA, ms } from './tiempo.js';
import { medidaDe } from './medidas.js';
import { indicadorDe, valorDe } from './formulas.js';
import { medidaDelNumero } from './semaforo.js';
import { UMBRALES } from './umbrales-datos.js';

export const PLAZOS = ['dia', 'semana', 'mes', 'ano'];
/** Los números que resumen una lista usan los de su total. */
const DE_OTRO = { lluvia: 'lluvia-provincias', rios: 'rio-umbral', quebradas: 'quebradas-distritos', 'huaicos-vias': 'vias', 'victimas-huaicos': 'fallecidos-huaicos', 'victimas-lluvias': 'fallecidos-lluvias' };
/** Un número sin umbral propio: subir la mitad es medio y duplicarse, alto, con al menos 5 antes. Es el tope de todos los demás. */
const GENERAL = { cambio: PLAZOS.map(() => [50, 100]), puntos: false, minimo: 5, general: true };
const GRADOS = ['gris', 'ambar', 'roja'], DICE = { gris: 'cambio bajo', ambar: 'cambio medio', roja: 'cambio alto' };

export const umbralDe = (x) => UMBRALES[medidaDelNumero(x) || DE_OTRO[x.id]] || UMBRALES[DE_OTRO[x.id]] || null;

const DE_PERIODO = { temporada: 'ano', mes: 'mes', semana: 'semana' };
const porDias = (dias) => (dias >= 300 ? 'ano' : dias >= 25 ? 'mes' : dias >= 6 ? 'semana' : 'dia');
const diaDe = (hora) => Date.parse(`${diaLima(ms(hora))}T00:00:00Z`) / DIA;
/** Contra cuándo compara la flecha: la semana anterior, el mismo tramo del año pasado o la lectura de antes. */
export function plazoDe({ cambio: c, variacion, tramo }) {
  if (c.plazo) return c.plazo;
  if (variacion || /semana anterior/.test(c.frente || '')) return 'semana';
  if (tramo?.periodo && DE_PERIODO[tramo.periodo]) return DE_PERIODO[tramo.periodo];
  return c.i?.anterior ? porDias(diaDe(c.i.datosHasta) - diaDe(c.i.anterior.datosHasta)) : 'dia';
}
/** Cuánto cambió, en lo que mide su umbral: puntos o %. Con menos que el mínimo antes, se compara contra el mínimo: de 1 a 2 no es «el doble». */
export function cuantoCambio({ delta, unidad, i, antes: lugares, baseObservada }, u) {
  if (unidad || u.puntos) return Math.abs(delta);
  const antes = lugares === undefined ? Math.max(Math.abs(baseObservada ?? (i.valor - delta)), u.minimo) : Math.max(lugares, GENERAL.minimo);
  return antes > 0 ? (Math.abs(delta) / antes) * 100 : Infinity;
}
/** El número cuenta lugares en naranja o rojo y su umbral mide el nivel de un lugar: uno y dos puntos no dicen nada de cuántos lugares más hay, así que va el general. */
export const cuentaLugares = (x) => x.cambio?.antes !== undefined && Boolean(umbralDe(x)?.puntos);
const sinBasePositiva = (c, u) => c.baseObservada <= 0 && !u.puntos && !u.minimo;
/** Verde si mejora; si empeora, su magnitud se compara con los cortes de su plazo. {grado, dice}. */
export function gradoDe(x, tono) {
  if (tono !== 'peor') return { grado: tono === 'mejor' ? 'verde' : 'gris', dice: '' };
  const u = (cuentaLugares(x) ? null : UMBRALES[x.cambio.umbral] || umbralDe(x)) || GENERAL, corte = (u.cambio || GENERAL.cambio)[PLAZOS.indexOf(plazoDe(x))] || GENERAL.cambio[0];
  if (sinBasePositiva(x.cambio, u)) return { grado: 'gris', dice: 'Sin base positiva para medir el porcentaje del umbral' };
  const cuanto = Number(cuantoCambio(x.cambio, u).toFixed(6)); // 2,3 − 2,1 da 0,1999…
  const grado = GRADOS[corte.filter((c) => cuanto >= c).length];
  const magnitud = Number.isFinite(cuanto) ? `; magnitud para el umbral: ${enCifra(Number(cuanto.toFixed(2)), u)}` : '';
  return { grado, dice: `${DICE[grado]} (medio desde ${enCifra(corte[0], u)}, alto desde ${enCifra(corte[1], u)})${magnitud}` };
}
/** La flecha de un tema que empeora lleva el color de la más seria de los números que mandan. Si ninguno dice cuánto cambió, va en ámbar: empeora, y no se sabe cuánto. */
export function gradoDelTema({ mandan }) {
  const son = mandan.filter((x) => x.cambio && x.cambio.delta !== 0 && (x.cambio.delta > 0) === Boolean(x.cambio.subirEsPeor)).map((x) => GRADOS.indexOf(gradoDe(x, 'peor').grado));
  return GRADOS[son.length ? Math.max(...son) : 1];
}
export const cortesDeLugares = () => parDicho(GENERAL.cambio[0], GENERAL);
const enCifra = (v, { puntos }) => `${String(v).replace('.', ',')}${puntos ? (v === 1 ? ' punto' : ' puntos') : ' %'}`;
export const parDicho = ([medio, alto], u) => `medio desde ${enCifra(medio, u)}, alto desde ${enCifra(alto, u)}`;

/** En qué nivel está el último dato del país, si el umbral mira ese número y no una tasa ni lo nuevo de la semana. ``null`` si no se puede decir. */
export function nivelDeHoy(x, filas) {
  const u = umbralDe(x), m = medidaDe(medidaDelNumero(x)), i = m && !m.alMenos && u?.mira === 'valor' ? indicadorDe(m, m.sitio || 'PE', filas) : null;
  const valor = i?.estado === 'vigente' ? valorDe(m, i) : null;
  if (valor === null) return null;
  return { valor, nivel: ['bajo', 'medio', 'alto'][u.nivel.filter((c) => (u.peor === 'sube' ? valor >= c : valor <= c)).length] };
}
