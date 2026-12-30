// La nota técnica de cada variación crítica de «Alimentos y cosechas»: qué mide, cómo se calcula, umbrales, fuente, corte y límites.
// Sale en el globo del Tablero (explica.js), como la de cada número de «Cómo amaneció». Solo textos, sin HTML.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { fechaConAno } from '../tiempo.js';
import { conRango, CRITICO, enConjunto, lista, NOMBRE_COSTO, VIGILA } from './alimentos-modelo.js';

const PROPIO = 'Criterio del equipo, no un nivel oficial.';
const hasta = (doc, id) => { const { datosHasta } = doc.fuentes.find((f) => f.id === id); return fechaConAno(datosHasta, Date.parse(doc.extraido)); };
const MINORISTA = 'SIEA (MIDAGRI), precios al consumidor en mercados minoristas';
const mensual = (doc) => ['Corte', `Al ${hasta(doc, 'precio')}, frente a noviembre.`];

function costo(doc) {
  const [codigo, x] = enConjunto(doc)[0], kilos = Object.entries(x.kilos).sort((a, b) => b[1] - a[1]);
  return { titulo: NOMBRE_COSTO, lineas: [
    ['Qué mide', 'El gasto mensual que necesita una persona para adquirir las cantidades de alimentos básicos que se consumen en su departamento, y cuánto varió frente a noviembre.'],
    ['Alimento básico', `El que consumió, en un periodo de 15 días, al menos la mitad de los hogares del departamento. Son ${conRango(doc)} por departamento.`],
    ['Cómo se calcula', 'Kilos por persona al mes por el precio al consumidor de cada alimento, y se suman. Diciembre y noviembre usan las mismas cantidades. Se exige el precio de al menos 4 de cada 5 alimentos básicos.'],
    [`Alimentos en ${DEP_NAMES[codigo]} (${kilos.length})`, `Kilos por persona al mes: ${lista(kilos.map(([n, k]) => `${n.toLowerCase()} ${fmtNumber(k / 12, 1)}`))}.`],
    ['Umbrales', `Nivel crítico desde ${CRITICO} %; en vigilancia desde ${VIGILA} %. El 10 % es el corte de alza «alta» de una canasta de un mes a otro del Programa Mundial de Alimentos. ${PROPIO}`],
    ['Fuente', `Cantidades: INEI, Enaho 2025. Precios: ${MINORISTA}; carnes, SISAP (MIDAGRI).`], mensual(doc),
    ['Límites', 'No es la canasta básica de alimentos del INEI. Excluye el pan, sin precio publicado, y el consumo fuera del hogar. Las cantidades son de 2025. La papa tiene alta incidencia y su precio promedia variedades distintas.']] };
}
const riesgo = (doc) => ({ titulo: 'Alimento básico en riesgo', lineas: [
  ['Qué mide', 'Alimentos de consumo generalizado cuyo precio sube mientras disminuye su ingreso a Lima.'],
  ['Cómo se calcula', 'Precio: mediana de la variación mensual de las ciudades con dato. Ingreso: toneladas en los mercados mayoristas de Lima frente a los mismos días de noviembre.'],
  ['Umbrales', `Lo consume al menos el 50 % de los hogares del Perú, su precio sube 10 % o más y su ingreso cae 5 % o más. ${PROPIO}`],
  ['Sin reporte', 'La tarjeta también indica los alimentos básicos con precio en noviembre y ninguno en diciembre, en ciudades que sí reportan otros.'],
  ['Fuente', `INEI, Enaho 2025; ${MINORISTA} e ingreso a los mercados mayoristas de Lima.`],
  ['Corte', `Precio al ${hasta(doc, 'precio')}; ingreso al ${hasta(doc, 'lima')}.`],
  ['Límites', 'El ingreso mide solo Lima, no la oferta nacional. Un menor ingreso o la falta de reporte no demuestran escasez.']] });
const alza = (doc) => ({ titulo: 'Mayor alza de precio al consumidor', lineas: [
  ['Qué mide', 'Las dos mayores alzas mensuales de precio, de ciudades y alimentos distintos.'],
  ['Cómo se calcula', 'Promedio de los precios reportados en diciembre frente al promedio de noviembre, en la misma ciudad.'],
  ['Umbrales', `Alza de 30 % o más, con 5 registros o más en cada mes, y alza mayorista de 20 % o más en la misma ciudad. ${PROPIO}`],
  ['Fuente', `${MINORISTA} y mayoristas.`], mensual(doc),
  ['Límites', 'Corresponde a una ciudad y no a todo el departamento. Diciembre es preliminar.']] });
const carne = (doc) => ({ titulo: 'Mayor alza de precio en carnes', lineas: [
  ['Qué mide', 'La carne y el departamento con la mayor alza mensual de precio.'],
  ['Cómo se calcula', 'Promedio diario del 1 de diciembre al corte frente al promedio del 18 al 30 de noviembre.'],
  ['Umbrales', `Alza de 20 % o más, con 5 días o más de reporte en cada mes. ${PROPIO}`],
  ['Fuente', 'SISAP Ciudades (MIDAGRI), mercados minoristas.'], mensual(doc),
  ['Límites', 'La serie disponible empieza el 18 de noviembre: ese mes está incompleto y no hay comparación anual.']] });
const lima = (doc) => ({ titulo: 'Menor ingreso a los mercados mayoristas de Lima', lineas: [
  ['Qué mide', 'El alimento de alto volumen con la mayor caída anual de ingreso a Lima.'],
  ['Cómo se calcula', 'Toneladas ingresadas en diciembre hasta el corte frente a los mismos días del año anterior.'],
  ['Umbrales', `Alimentos con 10 000 toneladas o más en el periodo del año anterior y caída de 15 % o más. ${PROPIO}`],
  ['Fuente', 'SIEA (MIDAGRI), ingreso a los mercados mayoristas de Lima.'], ['Corte', `Al ${hasta(doc, 'lima')}.`],
  ['Límites', 'Mide solo Lima. Un menor ingreso no demuestra escasez: el producto pudo venderse en otro mercado.']] });

const NOTAS = { conjunto: costo, riesgo, precio: alza, carne, envio: lima };
/** ``tipo``: el de la tarjeta. Devuelve lo que dibuja el globo: { titulo, lineas: [[qué, dice]] }. */
export const nota = (doc, tipo) => (Object.hasOwn(NOTAS, tipo) ? NOTAS[tipo](doc) : null);
