// La nota de cada variación crítica de «Alimentos y cosechas»: cómo leer la cifra, qué la explica, qué revisar y con qué cuidado usarla.
// El sustento va al final. Sale en el globo del Tablero (explica.js), como la de cada número de «Cómo amaneció». Solo textos, sin HTML.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { fechaConAno, fechaCorta } from '../tiempo.js';
import { clave, conjuntoDe, CRITICO, deCuanto, DICHO, lista, nivelConjunto, NOMBRE_COSTO, pct, primeros, soles, VIGILA } from './alimentos-modelo.js';
import { dice, esDelMes } from './alimentos-periodos.js';

const PROPIO = 'Criterio del equipo, no un nivel oficial.';
const POCOS = 10; // con menos registros de precio en uno de los dos meses, la nota pide confirmarlo
const hasta = (doc, id) => { const { datosHasta } = doc.fuentes.find((f) => f.id === id); return fechaConAno(datosHasta, Date.parse(doc.extraido)); };
const sinSigno = (v) => pct(Math.abs(v)).slice(1);
const enteros = (v) => `S/\u00a0${fmtNumber(Math.round(Math.abs(v)))}`, conDecimo = (v) => `S/\u00a0${fmtNumber(v, 1)}`;
const toneladas = (t) => `${fmtNumber(Math.abs(t))}\u00a0t menos`;
/** Una línea que solo sale si hay algo que decir. */
const si = (hay, que, dice) => (hay ? [[que, dice()]] : []);

/** El efecto en el hogar: que un alimento suba mucho no dice cuánto se encarece la compra entera. */
function hogar(doc, codigo) {
  const x = conjuntoDe(doc, codigo);
  return si(x, 'Efecto en el hogar', () => `Comprar todos los alimentos básicos en ${DEP_NAMES[codigo]} cuesta ${sinSigno(x.cambio)} ${x.cambio < 0 ? 'menos' : 'más'} ${dice(doc).que} (${DICHO[nivelConjunto(x)]}).`);
}
function explica(x, antes) {
  const [n, , s] = x.empuja[0];
  return `${n}: ${conDecimo(s)} de los ${conDecimo(x.mas)} de aumento. Sin esa alza, el costo habría variado ${pct(100 * (x.mas - s) / antes)} en lugar de ${pct(x.cambio)}.`;
}
function costo(doc) {
  const [[codigo, x]] = primeros(doc), kilos = Object.entries(x.kilos).sort((a, b) => b[1] - a[1]), antes = x.costo - x.mas;
  return { titulo: `${NOMBRE_COSTO}, ${DEP_NAMES[codigo]}`, lineas: [
    ['Cómo leerlo', `Comprar los mismos alimentos costó ${enteros(antes)} por persona ${esDelMes(doc) ? 'en noviembre' : 'en los días con que se compara'} y ${enteros(x.costo)} ${dice(doc).ahora}. Para un hogar de cuatro personas, la diferencia es de ${enteros(4 * x.mas)} ${x.mas < 0 ? 'menos' : 'más'} al mes.`],
    ...si(x.mas > 0 && x.empuja.length, 'Qué lo explica', () => explica(x, antes)),
    ['Qué alimentos incluye', `Los de consumo habitual en ${DEP_NAMES[codigo]}, con sus kilos por persona al mes: ${lista(kilos.map(([n, k]) => `${n.toLowerCase()} ${fmtNumber(k / 12, 1)}`))}.`],
    ['Por qué importa', 'Las familias dejan de comprar poco de estos alimentos aunque suban, así que gastan más. Referencia: en Lima, si la papa sube 10 %, su consumo baja cerca de 2 % (Ministerio de Agricultura, Nota Técnica 2 de 2018).'],
    ['Qué hacer según el nivel', `Crítico, ${CRITICO} % o más en un mes: revisar qué alimento explica el alza y su abastecimiento. En vigilancia, de ${VIGILA} a ${CRITICO} %: seguir la evolución. El Programa Mundial de Alimentos llama «alta» a un alza de 10 % en una canasta; el corte de ${VIGILA} % es del equipo.`],
    ['Con qué cuidado usarlo', 'Sirve para comparar departamentos. No indica cuánto dinero necesita una familia: faltan el pan, sin precio publicado, y las comidas fuera del hogar. No es la canasta básica del INEI.'],
    ['Sustento', `Alimentos y kilos: INEI, Enaho 2025. Precios: mercados minoristas, SIEA y SISAP (MIDAGRI), al ${hasta(doc, 'precio')}, ${dice(doc).frente}.`]] };
}
function vieneDe({ origen = [] }) {
  const menos = origen.filter(([, t]) => t < 0), mas = origen.filter(([, t]) => t > 0);
  const sube = mas.length ? ` En cambio, llegó más desde ${lista(mas.map(([c, , v]) => `${DEP_NAMES[c]} (${pct(v)})`))}.` : '';
  return si(menos.length, 'De dónde llegó menos', () => `${lista(menos.map(([c, t, v]) => `${DEP_NAMES[c]}, ${toneladas(t)} (${pct(v)})`))}.${sube} Conviene verificar primero la cosecha y las vías donde cayó.`);
}
function riesgo(doc) {
  const [x] = doc.riesgo.alimentos;
  if (!x) return null;
  const n = x.alimento.toLowerCase();
  return { titulo: `Alimento básico en riesgo: ${n}`, lineas: [
    ['Cómo leerlo', `El precio de ${n} subió ${sinSigno(x.mes)} en la ciudad que queda en la mitad de las que tienen datos, y a Lima llegó ${sinSigno(x.ingreso)} menos ${dice(doc).que}. Es señal de una posible menor oferta, no una prueba.`],
    ...vieneDe(x),
    ['Por qué importa', `${x.hogares ? `Lo consume el ${Math.round(x.hogares)} % de los hogares del Perú` : 'Es de consumo habitual en la mayoría de los departamentos'}: un problema de oferta alcanzaría a la mayoría, no a una sola zona.`],
    ['Por qué aparece', `Es de consumo habitual, su precio sube 10 % o más ${dice(doc).enEl} y su ingreso a Lima cae 5 % o más. ${PROPIO}`],
    ['Con qué cuidado usarlo', 'El ingreso se mide solo en Lima: el producto pudo venderse en otra ciudad.'],
    ['Sustento', `Consumo: INEI, Enaho 2025. Precio: mercados minoristas, al ${hasta(doc, 'precio')}. Ingreso: mercados mayoristas de Lima, al ${hasta(doc, 'lima')}, ${esDelMes(doc) ? 'frente a los mismos días de noviembre' : dice(doc).frente}. MIDAGRI.`]] };
}
/** Las otras ciudades del departamento: el mapa muestra la que queda en la mitad y no la del titular. */
function otras(doc, c) {
  const l = (doc.porCiudad[c.departamento]?.[c.alimento] ?? []).filter(([n]) => n !== c.ciudad);
  return si(c.ciudad && l.length, `Otras ciudades de ${DEP_NAMES[c.departamento]}`, () => `${lista(l.map(([n, v]) => `${n} ${pct(v)}`))}.`);
}
/** «21 registros de precio en noviembre y 20 en diciembre»: de cuántos días sale. */
const cuantos = (doc, { registros: [antes, ahora] }, que) => (esDelMes(doc) ? `${antes} ${que} de precio en noviembre y ${ahora} en diciembre` : `${antes} ${antes === 1 ? 'día' : 'días'} de precio antes y ${ahora} ahora, con las mismas variedades`);
const alza = (doc, c) => ({ titulo: `${c.alimento} en ${c.ciudad || DEP_NAMES[c.departamento]}`, lineas: [
  ['Cómo leerlo', `Cada kilo cuesta ${soles(c.a - c.de)} más ${dice(doc).que}. El precio al por mayor subió ${sinSigno(c.mayorista)}: el alza viene desde el mercado mayorista, no solo del puesto de venta.`],
  ...otras(doc, c), ...hogar(doc, c.departamento),
  ['Por qué aparece', `Es una de las dos mayores alzas ${esDelMes(doc) ? 'del mes' : dice(doc).enEl} entre las ciudades con datos, confirmada en el mercado mayorista. ${PROPIO}`],
  ...si(Math.min(...c.registros) < POCOS, 'Con qué cuidado usarlo', () => 'Se basa en pocos registros de precio: conviene confirmarlo en el mercado.'),
  ['Sustento', `${cuantos(doc, c, 'registros')}, al ${hasta(doc, 'precio')}, preliminar. Mercados minoristas, SIEA (MIDAGRI).`]] });
const carne = (doc, c) => (esDelMes(doc) ? carneDelMes(doc, c) : { ...alza(doc, { ...c, mayorista: null }), lineas: [
  ['Cómo leerlo', `Cada kilo cuesta ${soles(c.a - c.de)} más ${dice(doc).que}.`],
  ...si(c.otros.length, 'En otros departamentos', () => `También sube 10 % o más en ${lista(c.otros.map((o) => `${DEP_NAMES[o.departamento]} (${pct(o.cambio)})`))}.`),
  ...hogar(doc, c.departamento),
  ['Por qué aparece', `Es la mayor alza ${dice(doc).enEl} entre pollo, res, cerdo y oveja. ${PROPIO}`],
  ['Sustento', `${cuantos(doc, c, 'días')}. Mercados minoristas, SIEA (MIDAGRI), al ${hasta(doc, 'precio')}.`]] });
/** Con cuánto cuenta cada variedad: por lo que llega de ella o, si no se publica, todas igual. */
const comoPromedia = (m) => `Promedio de las mismas variedades en las dos fechas${m?.pesos ? `; cada una cuenta según cuánto llegó a Lima en ${m.pesos}` : ', todas con el mismo peso: no se publica cuánto llega de cada una'}.`;
const mayor = (doc, c) => ({ titulo: `${c.alimento} al por mayor en Lima`, lineas: [
  ['Cómo leerlo', `En los mercados mayoristas de Lima, cada kilo cuesta ${soles(c.a - c.de)} más ${dice(doc).que}.`],
  ['Por qué importa', 'Lima se informa casi a diario y las demás ciudades, tres veces por semana: un salto aparece aquí primero. Si sigue, suele llegar después al puesto de venta.'],
  ['Por qué aparece', `Es la mayor alza al por mayor ${dice(doc).enEl} entre los alimentos de la página. ${PROPIO}`],
  ['Con qué cuidado usarlo', 'Un salto de un día puede deshacerse al siguiente. Es el precio al por mayor, no lo que paga una familia.'],
  ['Sustento', `${comoPromedia(doc.alimentos.find((x) => x.n === c.alimento)?.mayor)} Mercados mayoristas de Lima, SIEA (MIDAGRI), al ${fechaConAno(doc.mayorHasta, Date.parse(doc.extraido))}.`]] });
const carneDelMes = (doc, c) => ({ titulo: `${c.alimento} en ${DEP_NAMES[c.departamento]}`, lineas: [
  ['Cómo leerlo', `En promedio, el kilo costó ${sinSigno(c.cambio)} más en diciembre que entre el 18 y el 30 de noviembre. Ese es el dato para comparar. El último día con precio costaba ${soles(c.hasta[1])}.`],
  ...si(c.otros.length, 'En otros departamentos', () => `También sube 20 % o más en ${lista(c.otros.map((o) => `${DEP_NAMES[o.departamento]} (${pct(o.cambio)})`))}: no es un problema solo local.`),
  ...hogar(doc, c.departamento),
  ['Por qué aparece', `Es la mayor alza del mes entre pollo, res, cerdo y oveja, y pasa de 20 %. ${PROPIO}`],
  ['Con qué cuidado usarlo', 'Los datos empiezan el 18 de noviembre: no permiten comparar con el año anterior.'],
  ['Sustento', `${c.registros[0]} días de precio en noviembre y ${c.registros[1]} en diciembre. Mercados minoristas, SISAP (MIDAGRI).`]] });
const lima = (doc, c) => (esDelMes(doc) ? limaDelMes(doc, c) : { titulo: `${c.alimento}: ingreso a Lima`, lineas: [
  ['Cómo leerlo', `En siete días llegó a Lima ${sinSigno(c.cambio)} menos que en los mismos días del año anterior. ${dice(doc).frente[0].toUpperCase()}${dice(doc).frente.slice(1)}, varió ${pct(c.mes)}.`],
  ['Por qué aparece', `Es la mayor caída anual entre los alimentos que más llegan a Lima, de 350 toneladas al día o más. ${PROPIO}`],
  ['Con qué cuidado usarlo', 'No demuestra escasez: el producto pudo venderse en otra ciudad. Una semana con feriado también trae menos.'],
  ['Sustento', `Mercados mayoristas de Lima, SIEA (MIDAGRI), al ${hasta(doc, 'lima')}.`]] });
const limaDelMes = (doc, c) => ({ titulo: `${c.alimento}: ingreso a Lima`, lineas: [
  ['Cómo leerlo', `A Lima llegó ${sinSigno(c.cambio)} menos que hace un año. Frente a noviembre, el ingreso varió ${pct(c.mes)}; el precio al consumidor, ${pct(c.precio)} en un año. Conviene vigilar los dos datos.`],
  ...si(c.otros.length, 'De dónde falta', () => `${lista(c.otros.map((o) => `${DEP_NAMES[o.departamento]} (${deCuanto(o)})`))}. Son los primeros lugares donde verificar cosecha, vías y otros destinos de venta.`),
  ['Por qué aparece', `Es la mayor caída anual entre los alimentos que más llegan a Lima, de 10 000 toneladas o más. ${PROPIO}`],
  ['Con qué cuidado usarlo', 'No demuestra escasez: el producto pudo venderse en otra ciudad o directamente a supermercados y molinos.'],
  ['Sustento', `Mercados mayoristas de Lima, SIEA (MIDAGRI), al ${hasta(doc, 'lima')}, frente a los mismos días del año anterior.`]] });

const FIJAS = { conjunto: costo, riesgo }, DE_CRITICA = { precio: alza, carne, mayor, envio: lima };

// --- Las cifras de la lista y de la ficha ---------------------------------------------------------------------------------------------

const cuantasSuben = (doc, x) => (x.mueve ? `Sube en ${x.mueve.suben} ${x.mueve.suben === 1 ? 'ciudad' : 'ciudades'}, baja en ${x.mueve.bajan} e igual en ${x.mueve.de - x.mueve.suben - x.mueve.bajan}, de ${x.mueve.de} con precio en los dos tramos.` : x.nota === 'mercados' ? 'Son los mismos mercados de Lima y Callao en las dos fechas.' : `Es la ciudad que queda en la mitad de las ${doc.ciudades} con precio.`);
const extremosDe = (doc, x) => { const l = doc.departamentos.map((d) => [d.codigo, d.alimentos.find((y) => y.n === x.n)?.mes]).filter(([, v]) => Number.isFinite(v)).sort((a, b) => b[1] - a[1]); return l.length > 1 ? [l[0], l.at(-1)].map(([c, v]) => `${DEP_NAMES[c]} (${pct(v)})`) : null; };
function dePrecio(doc, x) {
  if (x.mes === null) return { titulo: `${x.n}: precio al consumidor`, lineas: [['Sin dato', 'No hay precio de las mismas variedades en los dos tramos de este periodo.']] };
  const van = extremosDe(doc, x);
  return { titulo: `${x.n}: precio al consumidor`, lineas: [['Cambio', `${pct(x.mes, 1)} ${dice(doc).enEl}, ${dice(doc).frente}.`], ['Dónde', cuantasSuben(doc, x)], ...si(van, 'De más a menos', () => `De ${van[0]} a ${van[1]}.`), ...si(x.anual !== null, 'En un año', () => `${pct(x.anual)}. Compara con los mismos días del año anterior y quita lo que sube siempre por la estación.`), ['Fuente', `Mercados minoristas, SIEA (MIDAGRI), al ${hasta(doc, 'precio')}`]] };
}
const deLima = (doc, x) => ({ titulo: `${x.n}: cuánto llega a Lima`, lineas: x.lima ? [
  ['Cambio', `${pct(x.lima.mes)}, ${dice(doc).id === 'hoy' ? 'frente al mismo día de la semana anterior' : dice(doc).frente}. Llegaron ${fmtNumber(x.lima.toneladas)}\u00a0t.`], ...si(x.lima.anual !== null, 'En un año', () => `${pct(x.lima.anual)}, frente a los mismos días.`),
  ...si(x.lima.hasta, 'Hasta qué día', () => `${fechaCorta(x.lima.hasta)}: su mercado todavía no reporta lo que sigue. No quiere decir que no haya llegado.`),
  ['Con qué cuidado usarlo', 'Llegar menos a Lima no prueba que falte: puede venderse en otro lugar. Un domingo o un feriado llega menos de todo.'], ['Fuente', `Mercados mayoristas de Lima, SIEA (MIDAGRI), al ${hasta(doc, 'lima')}`]] : [['Sin dato', 'La fuente no publica cuánto llega de este alimento.']] });
const deMayor = (doc, x) => ({ titulo: `${x.n}: al por mayor en Lima`, lineas: x.mayor ? [
  ['Precio', `${soles(x.mayor.precio)} por kilo.`], ['Cambio', `${pct(x.mayor.cambio, 1)} ${esDelMes(doc) ? 'en cuatro semanas' : dice(doc).enEl}.`], ...si(Number.isFinite(x.mayor.anual), 'En un año', () => `${pct(x.mayor.anual)}.`),
  ['Cómo se calcula', comoPromedia(x.mayor)],
  ['Para qué sirve', 'Llega casi todos los días y se mueve antes que el precio del puesto de venta.'], ['Fuente', `Mercados mayoristas de Lima, SIEA (MIDAGRI), al ${fechaConAno(doc.mayorHasta, Date.parse(doc.extraido))}`]] : [['Sin dato', 'La fuente no trae su precio al por mayor en Lima en los dos tramos.']] });
const deCamino = (doc, x) => { const l = doc.semanas[x.n].filter((v) => v !== null), alto = Math.max(...l), ahora = l.at(-1); return { titulo: `${x.n}: semana por semana`, lineas: [['Cómo leerlo', `Cada punto es el precio de una semana, desde el 1 de noviembre. Va de ${soles(l[0])} a ${soles(ahora)}.`], ['Lo más alto', `${soles(alto)}${ahora < alto ? `; hoy está ${pct(100 * (ahora / alto - 1)).replace('−', '')} por debajo` : ', y es el de ahora'}.`], ['Fuente', `Mercados minoristas, SIEA (MIDAGRI), al ${hasta(doc, 'precio')}`]] }; };
const DE_ALIMENTO = { precio: dePrecio, lima: deLima, mayor: deMayor, camino: deCamino };
/** «precio-papa»: la cifra de un alimento. null si no es una de esas. */
function deCifra(doc, id) {
  const [, que, cual] = /^(precio|lima|mayor|camino)-(.+)$/.exec(id) ?? [], x = que && doc.alimentos.find((y) => clave(y.n) === cual);
  return x ? DE_ALIMENTO[que](doc, x) : null;
}

/** ``id``: el de la tarjeta, o «precio-papa». Devuelve lo que dibuja el globo: { titulo, lineas: [[qué, dice]] }. */
export function nota(doc, id) {
  if (Object.hasOwn(FIJAS, id)) return FIJAS[id](doc);
  const c = doc.criticas.find((x) => x.id === id);
  return c ? DE_CRITICA[c.tipo](doc, c) : deCifra(doc, id);
}
