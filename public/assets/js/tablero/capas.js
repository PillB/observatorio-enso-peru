// Las capas del mapa: una por peligro. Cada una dice qué hay en cada departamento y, si la fuente da más detalle, en cada
// provincia o distrito. Funciones puras, sin HTML. Un lugar sin dato no lleva color: no es lo mismo que «sin aviso».
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { PALABRA, sinSubir, sonPocos } from './cifras.js';
import { POBLACION, PROVINCIA } from './lugares-peru.js';
import { camasOcupadas } from './medidas.js';
import { GENTE, VIVIENDAS } from './poblacion-distritos.js';
import { colorPropio, eventosDe } from './reciente.js';
import { TEMAS } from './temas.js';
import { diaLima, fechaCorta } from './tiempo.js';
import { leeVias } from './capa-vias.js';
import { sinMedida } from './modelo1.js';

const vivo = (i) => i.estado === 'vigente';
/** «, del 13/12 al 19/12», del nombre del indicador: el mapa por casos cuenta la última completa, que puede ser otra. */
export const semanaDe = (i) => /, del \d+\/\d+ al \d+\/\d+$/.exec(i.nombre || '')?.[0] || '';
const seSabe = (i) => i.valor !== null || sonPocos(i);
const reservado = (tramo, que) => ({ tramo, valor: 0, pocos: true, dice: `menos de 5 ${que}` });
export const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const dep = (i) => i.ambito.codigo.slice(0, 2);
const CODIGO = new Map(Object.entries(DEP_NAMES).map(([codigo, nombre]) => [nombre, codigo]));
/** Una estación o un embalse no trae el código de su departamento: lo dice entre paréntesis, «Tambogrande (Piura)». */
export const deptoDe = ({ nivel, codigo, nombre }) => (['estacion', 'punto'].includes(nivel) ? CODIGO.get(/\(([^()]+)\)$/.exec(nombre)?.[1]) || '' : codigo.slice(0, 2));
const enDeptos = (lista, familia) => lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento');
const masViejo = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;
const TODOS = Object.keys(POBLACION);

/** Junta por lugar: el peor ``rango`` y cuántos. */
function junta(lista, clave, rango) {
  const m = new Map();
  for (const i of lista) {
    const c = clave(i), antes = m.get(c) || { rango: 0, cuantos: 0 };
    m.set(c, { rango: Math.max(antes.rango, rango(i)), cuantos: antes.cuantos + 1 });
  }
  return m;
}

// --- Lectores: de una fila de modelo1.js a {deptos, finos, corte} ------------------------------------------------------

const delAviso = (i) => ({ rango: i.rango });
/** Avisos de lluvia, por departamento y por provincia. Una provincia lleva el nivel de su peor distrito; el distrito que tiene otro llega
 * aparte, y con ese se pinta: sin él, toda la provincia saldría en rojo por uno solo. */
function lluvia(lista) {
  const suyos = lista.filter((i) => i.familia === 'aviso-lluvia' && vivo(i)), provincias = suyos.filter((i) => i.ambito.nivel === 'provincia'), distritos = suyos.filter((i) => i.ambito.nivel === 'distrito');
  const deptos = new Map(suyos.filter((i) => i.ambito.nivel === 'departamento').map((i) => [i.ambito.codigo, delAviso(i)]));
  const altas = junta(provincias.filter((i) => i.rango >= 2), dep, (i) => i.rango);
  for (const [c, v] of deptos) if (v.rango >= 2 && altas.has(c)) v.dice = `${n(altas.get(c).cuantos, 'provincia', 'provincias')} en naranja o rojo`;
  return { deptos, finos: new Map([...provincias, ...distritos].map((i) => [i.ambito.codigo, delAviso(i)])), corte: 'provincia', de: suyos, explica: 'Son los avisos con número del SENAMHI. Su pronóstico de lluvia de 24 horas va aparte, en el Boletín.', nota: '' };
}

/** Los ríos se miden por estación, y una estación no trae su distrito: el mapa llega al departamento y el detalle, a la estación. */
function rios(lista) {
  const suyos = enDeptos(lista, 'rio-umbral').filter((i) => vivo(i) && i.rango !== null);
  return { deptos: new Map(suyos.map((i) => [i.ambito.codigo, { rango: i.rango, dice: i.valor ? `${n(i.valor, 'estación', 'estaciones')} sobre su umbral` : '' }])), finos: new Map(), corte: 'departamento', de: suyos };
}

/** Un distrito nuevo va aparte: el SENAMHI lo sigue nombrando con el distrito del que se separó. */
const DISTRITO_EN_AVISO = new Set(['aviso-quebradas', 'aviso-quebradas-origen']);
function quebradas(lista) {
  const suyos = enDeptos(lista, 'quebradas-distritos').filter(vivo), distritos = lista.filter((i) => DISTRITO_EN_AVISO.has(i.familia) && vivo(i));
  // Si el total de un departamento pasa de los que llegaron con su nombre, de los demás no se sabe: sin esto saldrían sin aviso. Los de ``-origen`` no
  // están en el total: contarlos tapaba el hueco de Huánuco.
  const llegaron = junta(distritos.filter((i) => i.familia === 'aviso-quebradas'), dep, () => 0), incompletos = new Set(suyos.filter((i) => i.valor > (llegaron.get(i.ambito.codigo)?.cuantos ?? 0)).map((i) => i.ambito.codigo));
  return { incompletos, deptos: new Map(suyos.map((i) => [i.ambito.codigo, { rango: i.rango, dice: i.valor ? `${n(i.valor, 'distrito', 'distritos')} en aviso` : '' }])),
    finos: new Map(distritos.map((i) => [i.ambito.codigo, delAviso(i)])), corte: 'distrito', de: suyos };
}

const LAGUNA = (i) => i.ambito.nombre.replace(/ \(.*$/, ''), COLOR_LAGUNA = (i) => (!vivo(i) ? 'sin dato' : i.rango ? PALABRA[i.rango].toLowerCase() : `verde${sinMedida(i) ? ', sin nivel publicado' : ''}`);
/** El INAIGEM vigila cinco lagunas: un departamento sin ninguna no está «sin peligro», no se sabe. Tampoco va en verde uno al que le falta la
 * lectura de una de las suyas: pudo estar en rojo. Lo alto que sí se leyó pinta igual. */
function lagunas(lista) {
  const todas = lista.filter((i) => i.familia === 'laguna'), vivas = todas.filter(vivo), faltan = todas.filter((i) => !vivo(i)), deptos = new Map();
  for (const c of new Set(vivas.map((i) => deptoDe(i.ambito)))) {
    const suyas = todas.filter((i) => deptoDe(i.ambito) === c).sort((a, b) => vivo(b) - vivo(a) || b.rango - a.rango);
    if (suyas[0].rango || suyas.every(vivo)) deptos.set(c, { rango: suyas[0].rango, dice: suyas.map((i) => `${LAGUNA(i)}, ${COLOR_LAGUNA(i)}`).join('; ') });
  }
  return { deptos, finos: new Map(), corte: 'departamento', de: vivas, explica: 'Solo hay estación en cinco lagunas: donde no hay color, no se sabe.', nota: faltan.length ? `Hoy falta ${faltan.map((i) => i.ambito.nombre).join(', ')}.` : '' };
}

/** Un departamento del que no llegó ningún hecho suelto. El reporte de vías cuenta ahí las que llevan más de una semana con el paso
 * restringido, y no las lista: sin esto saldrían como «sin reporte». */
function sinHechos({ valor, denominador }, uno, varios, nada) {
  if (valor) return { rango: 3, dice: n(valor, uno, varios) };
  return denominador ? { rango: 1, dice: `${n(denominador, uno, varios)} con paso restringido hace más de una semana` } : { rango: 0, dice: nada };
}
/** Lo que el Tablero pinta por acuerdo: un hecho suelto pinta su lugar, y el conteo por departamento dice dónde no hubo ninguno. */
const deHechos = (familias, conteo, uno, varios, nada) => (lista) => {
  const hechos = eventosDe(lista, ...familias).filter((i) => i.ambito.codigo !== 'PE'), leidos = enDeptos(lista, conteo).filter((i) => vivo(i) && i.valor !== null);
  const afectados = new Map(leidos.map((i) => [i.ambito.codigo, i.denominador])); // el total del reporte de vías, también las que no lista
  const deptos = new Map(leidos.map((i) => [i.ambito.codigo, sinHechos(i, uno, varios, nada)]));
  for (const [c, { rango, cuantos }] of junta(hechos, dep, colorPropio)) deptos.set(c, { rango, dice: n(Math.max(cuantos, afectados.get(c) || 0), uno, varios) });
  const finos = junta(hechos.filter((i) => i.ambito.codigo.length === 6), (i) => i.ambito.codigo, colorPropio);
  return { deptos, finos: new Map([...finos].map(([c, v]) => [c, { rango: v.rango, dice: n(v.cuantos, uno, varios) }])), corte: 'distrito', de: leidos.length ? leidos : hechos };
};

const EN_24 = (k) => `${n(k, 'corte registrado', 'cortes registrados')} en 24 horas`;
/** El color sale solo de los cortes aún sin retorno: ``luz-cortes`` cuenta también los programados y los que ya tienen su retorno anotado. Con el
 * total del país leído, un departamento sin cuenta es uno donde ninguna empresa registró cortes. Sin él, no se sabe. De una copia sale lo que
 * trae, y la capa dice que es una copia. */
function electricidad(lista) {
  const cuentas = lista.filter((i) => i.familia === 'luz-cortes' && i.valor !== null), pais = cuentas.find((i) => i.ambito.codigo === 'PE'), hechos = eventosDe(lista, 'luz-sin-retorno');
  const registrados = new Map(cuentas.map((i) => [i.ambito.codigo, i.valor])), deptos = new Map(pais && vivo(pais) ? TODOS.map((c) => [c, { rango: 0, dice: 'ningún corte registrado en 24 horas' }]) : []);
  for (const i of enDeptos(cuentas, 'luz-cortes')) if (i.valor) deptos.set(i.ambito.codigo, { rango: 0, dice: EN_24(i.valor) });
  for (const [c, { rango, cuantos }] of junta(hechos, dep, colorPropio)) deptos.set(c, { rango, dice: registrados.get(c) ? `${EN_24(registrados.get(c))}; aún sin retorno, contando anteriores: ${fmtNumber(cuantos)}` : `${n(cuantos, 'corte', 'cortes')} aún sin retorno` });
  return { deptos, finos: new Map(), corte: 'departamento', de: pais ? [pais] : hechos, nota: pais && !vivo(pais) ? `${pais.motivo}.` : '' };
}

/** Una emergencia de suministro sin lugar precisado no pinta ningún departamento: se dice en ``nota``. */
function combustible(lista) {
  const cuenta = lista.find((i) => i.familia === 'combustible' && vivo(i)), abiertas = eventosDe(lista, 'emergencia-suministro');
  const deptos = new Map(cuenta || abiertas.length ? TODOS.map((c) => [c, { rango: 0, dice: 'ninguna emergencia de suministro' }]) : []), sueltas = abiertas.filter((i) => i.ambito.nivel === 'nacional').length;
  for (const i of abiertas) if (deptos.has(i.ambito.codigo)) deptos.set(i.ambito.codigo, { rango: 3, dice: i.nombre.replace(/,.*$/, '') });
  return { deptos, finos: new Map(), corte: 'departamento', de: [cuenta, ...abiertas].filter(Boolean), nota: sueltas ? `${n(sueltas, 'emergencia de suministro más rige', 'emergencias de suministro más rigen')} para todo el país.` : '' };
}

/** En qué tramo cae ``v``: 0 es el más bajo. */
const tramoDe = (cortes, v) => cortes.filter((c) => v >= c).length;
/** Casos por habitantes, en tramos fijos: con el total, Lima saldría siempre peor solo por tener más gente. ``conPoblacion``: la familia que trae
 * la población con que la fuente calcula su propia tasa. La del censo es otra: en Tumbes daba 25 % más de lo que publica el CDC. ``enTasa``: la misma
 * cuenta con los casos de otra semana (capa-casos.js). */
const tasa = (familia, por, cortes, dice, conPoblacion) => (lista) => {
  const suya = new Map(enDeptos(lista, conPoblacion).filter((i) => i.denominador).map((i) => [i.ambito.codigo, i.denominador])), gente = (c) => suya.get(c) || POBLACION[c];
  const suyos = enDeptos(lista, familia).filter((i) => seSabe(i) && gente(i.ambito.codigo));
  const enTasa = (codigo, casos, al = '') => { const v = casos / gente(codigo) * por; return { tramo: tramoDe(cortes, v), valor: v, dice: `${sinSubir(v)} ${dice}${al} (${fmtNumber(casos)} en total)` }; };
  const deptos = new Map(suyos.map((i) => [i.ambito.codigo, sonPocos(i) ? reservado(tramoDe(cortes, por / gente(i.ambito.codigo)), 'casos') : enTasa(i.ambito.codigo, i.valor)]));
  return { deptos, finos: new Map(), corte: 'departamento', de: suyos, enTasa };
};

/** Donde no hay nota de la Contraloría no se sabe: no visitó todos los establecimientos. */
function medicinas(lista) {
  const notas = eventosDe(lista, 'medicina-falta'), cuenta = lista.filter((i) => i.familia === 'medicinas' && vivo(i));
  const deptos = new Map([...junta(notas, dep, () => 0)].map(([c, v]) => [c, { tramo: 3, valor: v.cuantos, dice: n(v.cuantos, 'nota', 'notas') }]));
  return { deptos, finos: new Map(), corte: 'departamento', de: cuenta.length ? cuenta : notas, nota: 'Con trama: sin notas de la Contraloría.' };
}

/** Un conteo por departamento, sin dividir: para fallecidos, cada uno cuenta. */
const conteo = (familia, cortes, uno, varios) => (lista) => {
  const suyos = enDeptos(lista, familia).filter(seSabe);
  return { deptos: new Map(suyos.map((i) => [i.ambito.codigo, sonPocos(i) ? reservado(tramoDe(cortes, 1), varios) : { tramo: tramoDe(cortes, i.valor), valor: i.valor, dice: n(i.valor, uno, varios) }])), finos: new Map(), corte: 'departamento', de: suyos };
};

// --- Cuánta gente alcanza ---------------------------------------------------------------------------------------------
// Un mapa de áreas pintado con totales solo muestra dónde vive más gente (CDC, «Data maps»): se pinta la parte de cada lugar, y el
// total se dice al lado. Los cortes son fijos, y no los de cada día: así el color de hoy se compara con el de ayer.

/** Qué parte de la gente vive en distritos con aviso naranja o rojo, por departamento y por provincia. ``lector``: el del aviso. */
const enAviso = (lector, cortes) => (lista) => {
  const { deptos, finos, de, incompletos } = lector(lista), suma = new Map();
  for (const [codigo, gente] of GENTE) {
    const en = ((finos.get(codigo) || finos.get(codigo.slice(0, 4)))?.rango ?? 0) >= 2 ? gente : 0;
    for (const k of [codigo.slice(0, 2), codigo.slice(0, 4)]) { const s = suma.get(k) || [0, 0]; suma.set(k, [s[0] + en, s[1] + gente]); }
  }
  const valor = ([en, son]) => ({ tramo: tramoDe(cortes, en / son * 100), valor: en / son * 100, personas: en, dice: en ? `${sinSubir(en / son * 100, 0)} % de su gente, ${fmtNumber(en)} personas` : 'nadie en naranja o rojo' });
  // Con el departamento en naranja y sin el detalle de sus distritos no se sabe cuánta gente es: queda como sin dato.
  const sabe = ([c, v]) => v.rango < 2 || suma.get(c)?.[0] > 0, alMenos = (c, v) => (incompletos?.has(c) ? { ...v, dice: `al menos ${v.dice}` } : v);
  const van = new Map([...deptos].filter(sabe).map(([c]) => [c, alMenos(c, valor(suma.get(c)))]));
  return { deptos: van, finos: new Map([...suma].filter(([k]) => k.length === 4 && van.has(k.slice(0, 2))).map(([k, s]) => [k, valor(s)])), corte: 'provincia', de };
};

/** Conexiones sin agua por cada mil viviendas. Hay cortes que no dicen a cuántas alcanzan: se dice, y el total es «al menos». */
function sinAgua(lista) {
  const leidos = enDeptos(lista, 'agua-cortes').filter((i) => vivo(i) && i.valor !== null), cortes = eventosDe(lista, 'corte-imprevisto', 'corte-programado');
  const deptos = new Map(leidos.map(({ ambito: { codigo }, valor: cuantos }) => {
    const suyos = cortes.filter((i) => dep(i) === codigo), son = suyos.reduce((s, i) => s + (i.valor || 0), 0), callan = suyos.filter((i) => !i.valor).length, v = son / VIVIENDAS[codigo] * 1000;
    if (cuantos && !son) return [codigo, null];
    return [codigo, { tramo: tramoDe(SIN_AGUA, v), valor: v, dice: son ? `${callan ? 'al menos ' : ''}${fmtNumber(son)} conexiones, ${sinSubir(v)} por 1 000 viviendas` : 'ningún corte' }];
  }).filter(([, v]) => v));
  return { deptos, finos: new Map(), corte: 'departamento', de: leidos };
}

/** La semana frente a la peor de los tres años anteriores. «Veces lo usual» no sirve de color: en diciembre casi no hay dengue (Lima tuvo 24,
 * 6 y 0 casos en esta semana), y toda la costa saldría igual de oscura. */
/** Si ni la semana ni la peor llegan a estos casos, no se comparan: Arequipa, con 14 contra 5, salía primera, delante de Lima con 7218. Es un criterio nuestro, no una
 * regla oficial. Con 30 o más en una de las dos, el porcentaje sí dice algo: 40 casos donde lo peor fueron 5 es una alarma. */
const POCOS_CASOS = 30;
/** Va con la trama, y no con el tono más bajo: no se sabe si está bien o mal. */
const sinComparar = (i) => ({ tramo: 0, valor: 0, pocos: true, aMedias: true, dice: `${sonPocos(i) ? 'menos de 5' : fmtNumber(i.valor)} casos: muy pocos para compararlos` });
function frenteAlPico(lista) {
  const suyos = enDeptos(lista, 'dengue-se').filter(seSabe), pico = new Map(enDeptos(lista, 'dengue-pico').filter((i) => i.valor).map((i) => [i.ambito.codigo, i.valor]));
  const deptos = new Map(suyos.filter((i) => pico.has(i.ambito.codigo)).map((i) => {
    const era = pico.get(i.ambito.codigo);
    if (i.valor < POCOS_CASOS && era < POCOS_CASOS) return [i.ambito.codigo, sinComparar(i)];
    if (sonPocos(i)) return [i.ambito.codigo, reservado(tramoDe(PICO, 100 / era), 'casos')];
    const v = i.valor / era * 100;
    return [i.ambito.codigo, { tramo: tramoDe(PICO, v), valor: v, dice: `${sinSubir(v, 0)} % de su peor semana: ${fmtNumber(i.valor)} casos${semanaDe(i)}, y entonces ${fmtNumber(era)}` }];
  }));
  return { deptos, finos: new Map(), corte: 'departamento', de: suyos };
}

/** La fuente ya trae la razón, por cada 10 mil niños; por cada 100 se entiende sin hacer cuentas. */
function porCadaNino(lista) {
  const suyos = enDeptos(lista, 'respiratorias-razon').filter((i) => i.valor !== null);
  return { deptos: new Map(suyos.map((i) => { const v = i.valor / 100; return [i.ambito.codigo, { tramo: tramoDe(NINOS, v), valor: v, dice: `${sinSubir(v, 0)} episodios por cada 100 niños en el año` }]; })), finos: new Map(), corte: 'departamento', de: suyos };
}

/** Qué parte de las camas está ocupada. La fuente da las libres y, de denominador, todas. Donde no informa ningún hospital no sale nada: es
 * «sin dato», y no «camas libres». */
const ocupacion = (libres) => (lista) => {
  const suyos = enDeptos(lista, libres).filter((i) => camasOcupadas(i.valor, i.denominador) !== null);
  const deptos = new Map(suyos.map((i) => { const v = camasOcupadas(i.valor, i.denominador); return [i.ambito.codigo, { tramo: tramoDe(CAMAS, v), valor: v, deHoy: vivo(i), dice: `${sinSubir(v, 0)} % ocupadas: ${i.valor === 1 ? 'queda' : 'quedan'} ${fmtNumber(i.valor)} de ${fmtNumber(i.denominador)}` }]; }));
  return { deptos, finos: new Map(), corte: 'departamento', de: suyos };
};

const PERSONAS = [10, 25, 50, 75], SIN_AGUA = [1, 5, 20, 50], PICO = [10, 25, 50, 100], CAMAS = [50, 70, 85, 95], MEDIDA = [1, 2, 3, 5], NINOS = [60, 80, 100, 120];
const DENGUE = [1, 10, 50, 100], LEPTO = [0.1, 1, 5, 10], MUERTES = [1, 10, 30, 100], DIARREAS = [25, 50, 100, 200];
/** ``aparte``: mide otra cosa que el nivel de hoy, como lo acumulado del año o cuánta gente alcanza, o no cuenta en «Dónde coinciden», como la
 * electricidad: no entra en la tabla de todos los temas.
 * ``niveles``: 'oficial' (lo puso una institución), 'propio' (acuerdo del Tablero) o la lista de tramos de una tasa. */
export const CAPAS = {
  'lluvia-gente': { tema: 'inundacion', titulo: 'Gente en aviso de lluvia', lee: enAviso(lluvia, PERSONAS), leido: true, aparte: true, niveles: PERSONAS, unidad: '% de la gente que vive en zona naranja o roja' },
  'quebradas-gente': { tema: 'huaicos', titulo: 'Gente en aviso de huaico', lee: enAviso(quebradas, PERSONAS), aparte: true, niveles: PERSONAS, unidad: '% de la gente que vive en distritos en naranja o rojo' },
  'agua-gente': { tema: 'servicios', titulo: 'Conexiones sin agua', lee: sinAgua, aparte: true, niveles: SIN_AGUA, unidad: 'Conexiones sin agua por 1 000 viviendas' },
  'dengue-pico': { tema: 'enfermedades', titulo: 'Dengue frente a su peor semana', lee: frenteAlPico, aparte: true, niveles: PICO, unidad: '% de su peor semana de 2023 a 2025' },
  lluvia: { tema: 'inundacion', titulo: 'Aviso de lluvia', lee: lluvia, leido: true, niveles: 'oficial' },
  rios: { tema: 'inundacion', titulo: 'Ríos', lee: rios, niveles: 'oficial' },
  'lluvia-medida': { tema: 'inundacion', titulo: 'Lluvia ya medida', lee: conteo('umbral-lluvia', MEDIDA, 'estación llegó a su umbral', 'estaciones llegaron a su umbral'), aparte: true, niveles: MEDIDA, unidad: 'Estaciones que llegaron a su umbral de lluvia' },
  quebradas: { tema: 'huaicos', titulo: 'Posible huaico', lee: quebradas, niveles: 'oficial' },
  lagunas: { tema: 'huaicos', titulo: 'Lagunas glaciares', lee: lagunas, aparte: true, niveles: 'oficial' },
  agua: { tema: 'servicios', titulo: 'Agua', lee: deHechos(['corte-imprevisto', 'corte-programado'], 'agua-cortes', 'corte', 'cortes', 'ningún corte en el registro de la SUNASS'), niveles: 'propio' },
  luz: { tema: 'servicios', titulo: 'Electricidad', lee: electricidad, aparte: true, niveles: 'propio' },
  transporte: { tema: 'servicios', turno: true, titulo: 'Vías', lee: leeVias, niveles: 'propio' },
  combustible: { tema: 'servicios', titulo: 'Energía', lee: combustible, niveles: 'propio' },
  dengue: { tema: 'enfermedades', titulo: 'Dengue', lee: tasa('dengue-se', 1e5, DENGUE, 'casos por 100 000 habitantes en la semana', 'dengue-casos'), niveles: DENGUE, unidad: 'Casos de la semana por 100 000 habitantes' },
  leptospirosis: { tema: 'enfermedades', titulo: 'Leptospirosis', lee: tasa('leptospirosis-se', 1e5, LEPTO, 'casos por 100 000 habitantes en la semana', 'dengue-casos'), niveles: LEPTO, unidad: 'Casos de la semana por 100 000 habitantes' },
  muertes: { tema: 'enfermedades', titulo: 'Fallecidos por dengue', lee: conteo('dengue-muertes', MUERTES, 'fallecido', 'fallecidos'), aparte: true, niveles: MUERTES, unidad: 'Fallecidos en el año, con los que se investigan' },
  camas: { tema: 'sanitario', titulo: 'Camas ocupadas', lee: ocupacion('camas-disponibles'), niveles: CAMAS, unidad: '% de camas ocupadas, por cualquier enfermedad' },
  uviclin: { tema: 'sanitario', titulo: 'Camas solo para dengue', lee: ocupacion('camas-uviclin-libres'), niveles: CAMAS, unidad: '% ocupado en las unidades solo para dengue' },
  uci: { tema: 'sanitario', titulo: 'Cuidados intensivos', lee: ocupacion('camas-uci-disponibles'), aparte: true, niveles: CAMAS, unidad: '% de camas UCI ocupadas' },
  medicinas: { tema: 'sanitario', titulo: 'Medicinas', lee: medicinas, niveles: 'nota', unidad: 'Lugares con falta de medicinas en 30 días' },
  respiratorias: { tema: 'enfermedades', titulo: 'Respiratorias, menores de 5', lee: porCadaNino, aparte: true, niveles: NINOS, unidad: 'Episodios en el año por cada 100 niños menores de 5' },
  diarreas: { tema: 'enfermedades', titulo: 'Diarreas', lee: tasa('diarreas-se', 1e5, DIARREAS, 'episodios por 100 000 habitantes en la semana'), aparte: true, niveles: DIARREAS, unidad: 'Episodios de la semana por 100 000 habitantes' },
};
/** De qué filas de modelo1.js lee cada capa. */
const DE_SALUD = ['salud', 'enfermedades'], FILAS = { 'lluvia-gente': ['lluvia'], 'quebradas-gente': ['quebradas'], 'agua-gente': ['agua'], 'dengue-pico': DE_SALUD, 'lluvia-medida': ['lluvia'], respiratorias: DE_SALUD, camas: ['salud'], uviclin: ['salud'], uci: ['salud'], dengue: DE_SALUD, leptospirosis: DE_SALUD, muertes: DE_SALUD, diarreas: DE_SALUD };

/** De qué indicadores es cada capa de salud: el motivo de una que falta sale de los suyos, y no del dengue atrasado de su misma fila. */
const SUYOS = { camas: 'camas-', uviclin: 'camas-', uci: 'camas-', dengue: 'dengue-', 'dengue-pico': 'dengue-', muertes: 'dengue-', leptospirosis: 'leptospirosis-', respiratorias: 'respiratorias-', diarreas: 'diarreas-' };
function lee(id, filas) {
  const { lee: lector, ...capa } = CAPAS[id], suyas = filas.filter((f) => (FILAS[id] || [id]).includes(f.id)), lista = suyas.flatMap((f) => f.lista);
  const { de, ...dado } = lector(lista, { conUltimo: suyas.some((f) => f.conUltimo) });
  const falta = !dado.deptos.size;
  return { id, ...capa, ...dado, falta, atrasada: de.length > 0 && de.every((i) => !vivo(i)), hora: masViejo(de), quien: de[0]?.institucion || '',
    motivo: falta ? lista.find((i) => !vivo(i) && i.motivo && i.familia.startsWith(SUYOS[id] || ''))?.motivo || 'No llegó su fuente' : '' };
}

/** «Lo más grave»: el nivel oficial más alto de cada departamento y de qué peligro es. Los colores que el Tablero pone por acuerdo no
 * entran: un corte de agua de nueve horas dejaría en rojo al mismo nivel que un aviso extremo. Van en su propia capa. */
const OFICIALES = ['quebradas', 'lluvia', 'rios'];
function grave(capas) {
  const suyas = OFICIALES.map((id) => capas[id]), leidas = suyas.filter((c) => !c.falta), deptos = new Map();
  for (const c of TODOS) {
    const con = leidas.filter((x) => x.deptos.has(c)).map((x) => ({ id: x.id, titulo: x.titulo, ...x.deptos.get(c) }));
    if (!con.length) continue;
    const rango = Math.max(...con.map((x) => x.rango)), por = con.filter((x) => x.rango === rango && rango > 0);
    // Sin todas las capas, «sin aviso» no se puede afirmar: queda como sin dato.
    if (rango || con.length === suyas.length) deptos.set(c, { rango, por: por.map((x) => x.id), dice: por.map((x) => x.titulo.toLowerCase()).join(', ') });
  }
  const faltan = suyas.filter((c) => c.falta).map((c) => c.titulo.toLowerCase());
  return { id: 'grave', titulo: 'Lo más grave', niveles: 'oficial', deptos, incompletos: capas.quebradas.incompletos, finos: finosDe(leidas), corte: 'provincia', falta: !deptos.size, atrasada: false,
    hora: masViejo(leidas.map((c) => ({ datosHasta: c.hora }))), quien: 'SENAMHI', motivo: deptos.size ? '' : 'No llegó ningún aviso', nota: faltan.length ? `Falta: ${faltan.join(' y ')}.` : '' };
}

/** Lo de varias capas junto: en cada lugar, lo peor de lo que cada una dice de él. */
function finosDe(capas) {
  const codigos = new Set(capas.flatMap((c) => [...c.finos.keys()]));
  return new Map([...codigos].map((codigo) => [codigo, { rango: Math.max(0, ...capas.map((c) => enDistrito(c, codigo)?.rango ?? 0)) }]));
}

// --- Dónde coinciden más temas -------------------------------------------------------------------------------------------

/** La intensidad de un tema en un lugar, de 0 a 3, como los colores: 1 vigilar, 2 alerta y 3 lo más alto. Lo que no tiene nivel oficial usa
 * la bandera del equipo en ese departamento (gravedad.js), la misma que sale junto a su número: ``medida`` dice cuál. */
const nivelado = (v) => v.rango, BANDERA = { rojo: 3, ambar: 2, verde: 0 };
export const MAXIMO = 3;
const ALERTA = 2;
/** Con qué capas se mide un tema en un lugar y cómo pasa cada una a intensidad. Desde 2, el tema está en alerta. ``provincia``: si su
 * dato sirve por provincia. La neumonía solo se sabe del país. Ríos, combustible y dengue solo se saben por departamento, y no se reparten a sus provincias: la
 * tasa de Piura no es la de Ayabaca. «Sanitario» cuenta con 85 % de camas ocupadas, en
 * general, o 60 % en las unidades de dengue; una nota de faltantes de medicinas es de un establecimiento, y no cuenta. */
const CUENTAN = [
  ['enfermedades', [['dengue', 'dengue-se', false], ['leptospirosis', 'leptospirosis-se', false], ['diarreas', 'diarreas-se', false]]], ['inundacion', [['lluvia', nivelado, true], ['rios', nivelado, false]]], ['huaicos', [['quebradas', nivelado, true]]],
  ['servicios', [['agua', nivelado, true], ['transporte', nivelado, true], ['combustible', nivelado, false]]], ['sanitario', [['camas', 'camas-ocupacion', false], ['uviclin', 'camas-uviclin-ocupacion', false]]],
];

/** Por provincia: el peor valor de sus distritos o, si la capa no es más fina, el de su departamento. */
function porProvincia(capa) {
  if (!capa.finos.size) return new Map(Object.keys(PROVINCIA).filter((p) => capa.deptos.has(p.slice(0, 2))).map((p) => [p, capa.deptos.get(p.slice(0, 2))]));
  const m = new Map(Object.keys(PROVINCIA).filter((p) => capa.deptos.has(p.slice(0, 2))).map((p) => [p, { rango: 0, ...(capa.atrasada && { aMedias: true }) }]));
  for (const [codigo, v] of capa.finos) { const p = codigo.slice(0, 4); if ((v.rango ?? 0) >= (m.get(p)?.rango ?? 0)) m.set(p, v); }
  return m;
}

/** De 0 a 5, en qué quinto del máximo cae una suma: es el tono del mapa. */
export const quinto = (puntos, de) => Math.ceil(puntos / de * 5);
/** La intensidad de un lugar, sus temas en alerta y los que no se pudieron leer. ``mira(id, grado)``: el mapa de intensidades de una capa; ``de``: lo
 * más que se puede sumar. */
function juntaTemas(codigo, cuentan, mira, de) {
  const temas = [], faltan = [];
  let rojos = 0, puntos = 0;
  for (const [tema, capas] of cuentan) {
    const con = capas.map(([id, grado]) => mira(id, grado).get(codigo)).filter((v) => v !== undefined);
    const mide = Math.max(0, ...con);
    puntos += mide;
    if (mide === MAXIMO) rojos += 1;
    if (mide >= ALERTA) temas.push(tema);
    else if (!con.length) faltan.push(tema);
  }
  return { tramo: quinto(puntos, de), valor: puntos, de, rojos, temas, faltan, dice: `Intensidad ${fmtNumber(puntos)} de ${fmtNumber(de)}: ${n(temas.length, 'tema', 'temas')} en alerta${rojos ? `, ${fmtNumber(rojos)} en rojo` : ''}${faltan.length ? `, ${fmtNumber(faltan.length)} sin dato` : ''}` };
}

/** Un cero que no se sabe (``aMedias``) no suma ni dice que ese lugar esté bien. */
const enGrados = (m, grado) => new Map([...m].filter(([, v]) => !v.aMedias).map(([codigo, v]) => [codigo, grado(v)]));
/** Un departamento sin color queda fuera, como sin dato: no se sabe si está bien. */
const deBanderas = (medida, bandera) => new Map(TODOS.map((c) => [c, BANDERA[bandera(medida, c)]]).filter(([, v]) => v !== undefined));
/** Cuánto pesan juntos los cinco temas en cada lugar: la suma de la intensidad de cada uno, de 0 a 3. Contar solo temas dejaba igual a un
 * lugar con cinco en naranja y a otro con cinco en rojo. ``activos``: los que la persona dejó encendidos. */
function coinciden(capas, activos, bandera) {
  const cuentan = CUENTAN.filter(([t]) => activos.includes(t)), finas = new Map(), gruesas = new Map(), de = MAXIMO * cuentan.length;
  const fina = (id, grado) => finas.get(id) || finas.set(id, enGrados(porProvincia(capas[id]), grado)).get(id);
  const gruesa = (id, grado) => gruesas.get(id) || gruesas.set(id, typeof grado === 'string' ? deBanderas(grado, bandera) : enGrados(capas[id].deptos, grado)).get(id);
  const deptos = new Map(TODOS.map((c) => [c, juntaTemas(c, cuentan, gruesa, de)]).filter(([, v]) => v.faltan.length < cuentan.length));
  const solas = cuentan.map(([t, l]) => [t, l.filter(([, , sirve]) => sirve)]).filter(([, l]) => l.length);
  const finos = new Map(Object.keys(PROVINCIA).map((p) => [p, juntaTemas(p, solas, fina, de)]).filter(([, v]) => v.faltan.length < solas.length));
  const leidas = Object.values(capas).filter((c) => c.hora && !c.atrasada), viejas = cuentan.flatMap(([, l]) => l.map(([id]) => capas[id])).filter((c) => c.atrasada);
  // Un tema con una capa leída y otra no parece completo: se dice cuál falta, porque un «0» puede ser solo de la que sí llegó.
  const aMedias = cuentan.map(([, l]) => l.map(([id]) => capas[id])).filter((l) => !l.every((c) => c.falta)).flatMap((l) => l.filter((c) => c.falta).map((c) => c.titulo.toLowerCase()));
  return { id: 'coinciden', titulo: 'Dónde coinciden más temas', niveles: 'temas', maximo: de, deptos, finos, corte: 'provincia', falta: !deptos.size, atrasada: false, activos, porQue: Object.fromEntries(cuentan.map(([t, l]) => [t, l.map(([id]) => capas[id]).find((c) => c.falta)?.motivo || ''])),
    hora: masViejo(leidas.map((c) => ({ datosHasta: c.hora }))), quien: '', motivo: deptos.size ? '' : 'No hay un dato por lugar de lo que eligió contar', nota: [...viejas.map((c) => `${c.titulo}: lo último que leímos es del ${fechaCorta(diaLima(Date.parse(c.hora)))}.`), aMedias.length ? `Falta: ${aMedias.join(', ')}.` : ''].filter(Boolean).join(' ') };
}

export const TEMAS_CUENTAN = CUENTAN.map(([t]) => t);
/** Los que tienen con qué contarse por lugar: uno sin capas no cambiaría nada al elegirlo. */
export const TEMAS_CON_LUGAR = CUENTAN.filter(([, l]) => l.length).map(([t]) => t);
/** Lo que pinta «Dónde coinciden». Con un solo tema elegido no hay nada que coincida: va su primera capa, con sus rangos. */
export function deCoinciden(capas, activos) {
  if (activos.length !== 1) return capas.coinciden;
  const solo = TEMAS.find((t) => t.id === activos[0]).capas[0];
  return { ...capas[solo], id: 'coinciden', solo, activos };
}
const SIN_BANDERA = () => null;
/** Todas las capas, ya leídas, por su id. ``bandera(medida, codigo)``: el color del equipo en un departamento, o ``null``. Llega de afuera porque
 * gravedad.js usa este archivo. */
export function leeCapas(filas, activos = TEMAS_CUENTAN, bandera = SIN_BANDERA) {
  const capas = Object.fromEntries(Object.keys(CAPAS).map((id) => [id, lee(id, filas)]));
  return { coinciden: coinciden(capas, activos, bandera), grave: grave(capas), ...capas };
}

/** Lo que dice una capa de un departamento, o ``null`` si no hay dato. */
export const enLugar = (capa, codigo) => capa.deptos.get(codigo) || null;
const altura = (v) => v.rango ?? v.tramo;
const cuenta = (v) => v.valor ?? 0;
/** Lo que se sabe de un distrito: lo suyo o, si no figura aparte, lo de su provincia. */
export const enDistrito = (capa, codigo) => capa.finos.get(codigo) || capa.finos.get(codigo.slice(0, 4)) || null;
/** Las provincias de un departamento en esa capa, de la peor a la menos grave: [{codigo, nombre, rango…}]. */
export function provinciasDe(capa, depto) {
  if (capa.provincias) return capa.provincias(depto); // las vías se cuentan: el peor distrito no es el total de su provincia
  const m = new Map();
  for (const [codigo, v] of capa.finos) { const p = codigo.slice(0, 4); if (codigo.startsWith(depto) && (!m.has(p) || altura(v) > altura(m.get(p)))) m.set(p, v); }
  return [...m].map(([codigo, v]) => ({ codigo, nombre: PROVINCIA[codigo] || codigo, ...v })).sort((a, b) => altura(b) - altura(a) || a.nombre.localeCompare(b.nombre, 'es'));
}

const peorDe = (capa, codigo) => { const v = capa.deptos.get(codigo.slice(0, 2)); return v ? altura(v) : -1; };
/** Cuántas de sus provincias o distritos comparten el peor nivel del departamento: Cusco, en rojo por 3 de sus distritos, no va antes
 * que Tacna, con casi la mitad. Contando temas, cuántas provincias tienen alguno: hay temas que solo se saben por departamento, y ninguna
 * provincia llega a la cuenta de su departamento. */
function conEseNivel(capa) {
  const lugares = new Map(), largo = capa.corte === 'distrito' ? 6 : 4;
  const entra = capa.niveles === 'temas' ? (v) => v.temas.length > 0 : (v, codigo) => altura(v) > 0 && altura(v) === peorDe(capa, codigo);
  for (const [codigo, v] of capa.finos) if (entra(v, codigo)) { const d = codigo.slice(0, 2); lugares.set(d, (lugares.get(d) || new Set()).add(codigo.slice(0, largo))); }
  return new Map([...lugares].map(([d, son]) => [d, son.size]));
}

const cuantosTemas = (v) => v.temas?.length || 0, cuantosRojos = (v) => v.rojos || 0;
/** Los departamentos con algo que decir, del peor al menos grave; a igual intensidad, donde más temas están en alerta y más en rojo; a igual nivel, donde abarca más lugares y, si no se sabe, donde
 * vive más gente. */
export function ranking(capa) {
  const abarca = conEseNivel(capa), lugares = (x) => abarca.get(x.codigo) || 0;
  return [...capa.deptos].filter(([, v]) => altura(v) > 0 || cuenta(v) > 0).map(([codigo, v]) => ({ codigo, nombre: DEP_NAMES[codigo], ...v }))
    .sort((a, b) => altura(b) - altura(a) || cuenta(b) - cuenta(a) || cuantosTemas(b) - cuantosTemas(a) || cuantosRojos(b) - cuantosRojos(a) || lugares(b) - lugares(a) || POBLACION[b.codigo] - POBLACION[a.codigo]);
}
