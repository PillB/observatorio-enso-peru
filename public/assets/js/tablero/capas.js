// Las capas del mapa: una por peligro. Cada una dice qué hay en cada departamento y, si la fuente da más detalle, en cada
// provincia o distrito. Funciones puras, sin HTML. Un lugar sin dato no lleva color: no es lo mismo que «sin aviso».
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { POBLACION, PROVINCIA } from './lugares-peru.js';
import { colorPropio, eventosDe } from './reciente.js';
import { diaLima, fechaCorta } from './tiempo.js';

const vivo = (i) => i.estado === 'vigente';
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const dep = (i) => i.ambito.codigo.slice(0, 2);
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
/** Avisos de lluvia, por departamento y por provincia. */
function lluvia(lista) {
  const suyos = lista.filter((i) => i.familia === 'aviso-lluvia' && vivo(i)), provincias = suyos.filter((i) => i.ambito.nivel === 'provincia');
  const deptos = new Map(suyos.filter((i) => i.ambito.nivel === 'departamento').map((i) => [i.ambito.codigo, delAviso(i)]));
  const altas = junta(provincias.filter((i) => i.rango >= 2), dep, (i) => i.rango);
  for (const [c, v] of deptos) if (v.rango >= 2 && altas.has(c)) v.dice = `${n(altas.get(c).cuantos, 'provincia', 'provincias')} en naranja o rojo`;
  return { deptos, finos: new Map(provincias.map((i) => [i.ambito.codigo, delAviso(i)])), corte: 'provincia', de: suyos };
}

/** Los ríos se miden por estación, y una estación no trae su distrito: el mapa llega al departamento y el detalle, a la estación. */
function rios(lista) {
  const suyos = enDeptos(lista, 'rio-umbral').filter((i) => vivo(i) && i.rango !== null);
  return { deptos: new Map(suyos.map((i) => [i.ambito.codigo, { rango: i.rango, dice: i.valor ? `${n(i.valor, 'estación', 'estaciones')} sobre su umbral` : '' }])), finos: new Map(), corte: 'departamento', de: suyos };
}

function quebradas(lista) {
  const suyos = enDeptos(lista, 'quebradas-distritos').filter(vivo), distritos = lista.filter((i) => i.familia === 'aviso-quebradas' && vivo(i));
  return { deptos: new Map(suyos.map((i) => [i.ambito.codigo, { rango: i.rango, dice: i.valor ? `${n(i.valor, 'distrito', 'distritos')} en aviso` : '' }])),
    finos: new Map(distritos.map((i) => [i.ambito.codigo, delAviso(i)])), corte: 'distrito', de: suyos };
}

/** Lo que el Tablero pinta por acuerdo: un hecho suelto pinta su lugar, y el conteo por departamento dice dónde no hubo ninguno. */
const deHechos = (familias, conteo, uno, varios) => (lista) => {
  const hechos = eventosDe(lista, ...familias).filter((i) => i.ambito.codigo !== 'PE'), leidos = enDeptos(lista, conteo).filter((i) => vivo(i) && i.valor !== null);
  const deptos = new Map(leidos.map((i) => [i.ambito.codigo, { rango: i.valor ? 3 : 0, dice: i.valor ? n(i.valor, uno, varios) : '' }]));
  for (const [c, { rango, cuantos }] of junta(hechos, dep, colorPropio)) deptos.set(c, { rango, dice: n(cuantos, uno, varios) });
  const finos = junta(hechos.filter((i) => i.ambito.codigo.length === 6), (i) => i.ambito.codigo, colorPropio);
  return { deptos, finos: new Map([...finos].map(([c, v]) => [c, { rango: v.rango, dice: n(v.cuantos, uno, varios) }])), corte: 'distrito', de: leidos.length ? leidos : hechos };
};

/** Una emergencia de suministro sin lugar precisado no pinta ningún departamento: se dice en ``nota``. */
function combustible(lista) {
  const cuenta = lista.find((i) => i.familia === 'combustible' && vivo(i)), abiertas = eventosDe(lista, 'emergencia-suministro');
  const deptos = new Map(cuenta || abiertas.length ? TODOS.map((c) => [c, { rango: 0 }]) : []), sueltas = abiertas.filter((i) => i.ambito.nivel === 'nacional').length;
  for (const i of abiertas) if (deptos.has(i.ambito.codigo)) deptos.set(i.ambito.codigo, { rango: 3, dice: i.nombre.replace(/,.*$/, '') });
  return { deptos, finos: new Map(), corte: 'departamento', de: [cuenta, ...abiertas].filter(Boolean), nota: sueltas ? `${n(sueltas, 'declaratoria más rige', 'declaratorias más rigen')} sin precisar el departamento.` : '' };
}

/** En qué tramo cae ``v``: 0 es el más bajo. */
const tramoDe = (cortes, v) => cortes.filter((c) => v >= c).length;
/** Casos por habitantes, en tramos fijos: con el total, Lima saldría siempre peor solo por tener más gente. */
const tasa = (familia, por, cortes, dice) => (lista) => {
  const suyos = enDeptos(lista, familia).filter((i) => i.valor !== null && POBLACION[i.ambito.codigo]);
  const deptos = new Map(suyos.map((i) => { const v = i.valor / POBLACION[i.ambito.codigo] * por; return [i.ambito.codigo, { tramo: tramoDe(cortes, v), valor: v, dice: `${fmtNumber(v, v < 10 ? 1 : 0)} ${dice} (${fmtNumber(i.valor)} en total)` }]; }));
  return { deptos, finos: new Map(), corte: 'departamento', de: suyos };
};

/** Donde no hay nota de la Contraloría no se sabe: no visitó todos los establecimientos. */
function medicinas(lista) {
  const notas = eventosDe(lista, 'medicina-falta'), cuenta = lista.filter((i) => i.familia === 'medicinas' && vivo(i));
  const deptos = new Map([...junta(notas, dep, () => 0)].map(([c, v]) => [c, { tramo: 3, valor: v.cuantos, dice: n(v.cuantos, 'nota', 'notas') }]));
  return { deptos, finos: new Map(), corte: 'departamento', de: cuenta.length ? cuenta : notas, nota: 'La trama no es «sin faltantes»: la Contraloría no visitó todo.' };
}

const DENGUE = [1, 10, 50, 100], DIARREAS = [25, 40, 55, 70];
/** ``niveles``: 'oficial' (lo puso una institución), 'propio' (acuerdo del Tablero) o la lista de tramos de una tasa. */
export const CAPAS = {
  lluvia: { tema: 'inundacion', titulo: 'Aviso de lluvia', lee: lluvia, niveles: 'oficial' },
  rios: { tema: 'inundacion', titulo: 'Ríos', lee: rios, niveles: 'oficial' },
  quebradas: { tema: 'huaicos', titulo: 'Posible huaico', lee: quebradas, niveles: 'oficial' },
  agua: { tema: 'servicios', titulo: 'Agua', lee: deHechos(['corte-imprevisto', 'corte-programado'], 'agua-cortes', 'corte', 'cortes'), niveles: 'propio' },
  transporte: { tema: 'servicios', titulo: 'Vías', lee: deHechos(['tramo', 'via-limitada', 'via-demora'], 'vias', 'vía', 'vías'), niveles: 'propio' },
  combustible: { tema: 'servicios', titulo: 'Combustible', lee: combustible, niveles: 'propio' },
  dengue: { tema: 'sanitario', titulo: 'Dengue', lee: tasa('dengue-se', 1e5, DENGUE, 'casos por 100 000 habitantes en la semana'), niveles: DENGUE, unidad: 'Casos de la semana por 100 000 habitantes' },
  medicinas: { tema: 'sanitario', titulo: 'Medicinas', lee: medicinas, niveles: 'nota', unidad: 'Notas de faltantes en 30 días' },
  diarreas: { tema: 'enfermedades', titulo: 'Diarreas', lee: tasa('diarreas-casos', 1e3, DIARREAS, 'episodios por 1 000 habitantes en el año'), niveles: DIARREAS, unidad: 'Episodios del año por 1 000 habitantes' },
};
/** De qué fila de modelo1.js lee cada capa. */
const FILA = { dengue: 'salud', diarreas: 'enfermedades' };

function lee(id, filas) {
  const { lee: lector, ...capa } = CAPAS[id], fila = filas.find((f) => f.id === (FILA[id] || id));
  const { de, ...dado } = lector(fila?.lista || []);
  const falta = !dado.deptos.size;
  return { id, ...capa, ...dado, falta, atrasada: de.length > 0 && de.every((i) => !vivo(i)), hora: masViejo(de), quien: de[0]?.institucion || '',
    motivo: falta ? fila?.lista.find((i) => !vivo(i) && i.motivo)?.motivo || 'No llegó su fuente' : '' };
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
  return { id: 'grave', titulo: 'Lo más grave', niveles: 'oficial', deptos, finos: finosDe(leidas), corte: 'provincia', falta: !deptos.size, atrasada: false,
    hora: masViejo(leidas.map((c) => ({ datosHasta: c.hora }))), quien: 'SENAMHI', motivo: deptos.size ? '' : 'No llegó ningún aviso', nota: faltan.length ? `Falta: ${faltan.join(' y ')}.` : '' };
}

/** Lo de varias capas junto: un distrito lleva lo suyo y lo de su provincia, y ``enDistrito`` se queda con lo peor. */
function finosDe(capas) {
  const m = new Map();
  for (const c of capas) for (const [codigo, { rango }] of c.finos) m.set(codigo, { rango: Math.max(m.get(codigo)?.rango ?? 0, rango) });
  return m;
}

// --- Dónde coinciden más temas -------------------------------------------------------------------------------------------

const alto = (v) => v.rango >= 2, tramoAlto = (v) => v.tramo >= 3;
/** Cuándo cuenta un tema en un lugar: naranja o rojo; o, sin nivel oficial, una tasa en los dos tramos más altos. ``provincia``: si su
 * dato sirve por provincia. Ríos y combustible solo se saben por departamento, y no se
 * reparten a sus provincias. Una nota de faltantes de medicinas no cuenta: es de un establecimiento, no de un departamento. */
const CUENTAN = [
  ['enfermedades', [['diarreas', tramoAlto, true]]], ['inundacion', [['lluvia', alto, true], ['rios', alto, false]]], ['huaicos', [['quebradas', alto, true]]],
  ['servicios', [['agua', alto, true], ['transporte', alto, true], ['combustible', alto, false]]], ['sanitario', [['dengue', tramoAlto, true]]],
];

/** Por provincia: el peor valor de sus distritos o, si la capa no es más fina, el de su departamento. */
function porProvincia(capa) {
  if (!capa.finos.size) return new Map(Object.keys(PROVINCIA).filter((p) => capa.deptos.has(p.slice(0, 2))).map((p) => [p, capa.deptos.get(p.slice(0, 2))]));
  const m = new Map(Object.keys(PROVINCIA).filter((p) => capa.deptos.has(p.slice(0, 2))).map((p) => [p, { rango: 0 }]));
  for (const [codigo, v] of capa.finos) { const p = codigo.slice(0, 4); if ((v.rango ?? 0) >= (m.get(p)?.rango ?? 0)) m.set(p, v); }
  return m;
}

/** Los temas en alerta de un lugar y los que no se pudieron leer. ``mira(id)``: el mapa de valores de una capa. */
function juntaTemas(codigo, cuentan, mira) {
  const temas = [], faltan = [];
  let rojos = 0;
  for (const [tema, capas] of cuentan) {
    const con = capas.map(([id, es]) => [mira(id).get(codigo), es]).filter(([v]) => v);
    if (con.some(([v]) => v.rango === 3)) rojos += 1;
    if (con.some(([v, es]) => es(v))) temas.push(tema);
    else if (!con.length) faltan.push(tema);
  }
  return { tramo: temas.length, valor: temas.length, rojos, temas, faltan, dice: `${n(temas.length, 'tema', 'temas')} en alerta${rojos ? `, ${fmtNumber(rojos)} en rojo` : ''}${faltan.length ? `, ${fmtNumber(faltan.length)} sin dato` : ''}` };
}

/** Cuántos de los cinco temas están en alerta en cada lugar. Se cuentan temas y no se suman niveles: un corte de agua y un aviso de
 * lluvia no se miden igual. ``activos``: los que la persona dejó encendidos. */
function coinciden(capas, activos) {
  const cuentan = CUENTAN.filter(([t]) => activos.includes(t)), finas = new Map();
  const fina = (id) => finas.get(id) || finas.set(id, porProvincia(capas[id])).get(id);
  const deptos = new Map(TODOS.map((c) => [c, juntaTemas(c, cuentan, (id) => capas[id].deptos)]).filter(([, v]) => v.faltan.length < cuentan.length));
  const solas = cuentan.map(([t, l]) => [t, l.filter(([, , sirve]) => sirve)]);
  const finos = new Map(Object.keys(PROVINCIA).map((p) => [p, juntaTemas(p, solas, fina)]).filter(([, v]) => v.faltan.length < cuentan.length));
  const leidas = Object.values(capas).filter((c) => c.hora && !c.atrasada), viejas = Object.values(capas).filter((c) => c.atrasada && activos.includes(c.tema));
  return { id: 'coinciden', titulo: 'Dónde coinciden más temas', niveles: 'temas', deptos, finos, corte: 'provincia', falta: !deptos.size, atrasada: false, activos,
    hora: masViejo(leidas.map((c) => ({ datosHasta: c.hora }))), quien: '', motivo: deptos.size ? '' : 'No llegó ninguna capa', nota: viejas.map((c) => `${c.titulo}: dato atrasado, del ${fechaCorta(diaLima(Date.parse(c.hora)))}.`).join(' ') };
}

export const TEMAS_CUENTAN = CUENTAN.map(([t]) => t);
/** Todas las capas, ya leídas, por su id. */
export function leeCapas(filas, activos = TEMAS_CUENTAN) {
  const capas = Object.fromEntries(Object.keys(CAPAS).map((id) => [id, lee(id, filas)]));
  return { coinciden: coinciden(capas, activos), grave: grave(capas), ...capas };
}

/** Lo que dice una capa de un departamento, o ``null`` si no hay dato. */
export const enLugar = (capa, codigo) => capa.deptos.get(codigo) || null;
const altura = (v) => v.rango ?? v.tramo;
const cuenta = (v) => v.valor ?? 0;
/** Lo que se sabe de un distrito: lo peor entre lo suyo y lo de su provincia. */
export function enDistrito(capa, codigo) {
  const con = [capa.finos.get(codigo), capa.finos.get(codigo.slice(0, 4))].filter(Boolean);
  return con.sort((a, b) => altura(b) - altura(a))[0] || null;
}
/** Las provincias de un departamento en esa capa, de la peor a la menos grave: [{codigo, nombre, rango…}]. */
export function provinciasDe(capa, depto) {
  const m = new Map();
  for (const [codigo, v] of capa.finos) { const p = codigo.slice(0, 4); if (codigo.startsWith(depto) && (!m.has(p) || altura(v) > altura(m.get(p)))) m.set(p, v); }
  return [...m].map(([codigo, v]) => ({ codigo, nombre: PROVINCIA[codigo] || codigo, ...v })).sort((a, b) => altura(b) - altura(a) || a.nombre.localeCompare(b.nombre, 'es'));
}

const peorDe = (capa, codigo) => { const v = capa.deptos.get(codigo.slice(0, 2)); return v ? altura(v) : -1; };
/** Cuántas de sus provincias o distritos comparten el peor nivel del departamento: Cusco, en rojo por 3 de sus distritos, no va antes
 * que Tacna, con casi la mitad. */
function conEseNivel(capa) {
  const m = new Map();
  for (const [codigo, v] of capa.finos) if (altura(v) && altura(v) === peorDe(capa, codigo)) m.set(codigo.slice(0, 2), (m.get(codigo.slice(0, 2)) || 0) + 1);
  return m;
}

/** Los departamentos con algo que decir, del peor al menos grave; a igual número de temas, donde
 * más están en rojo; a igual nivel, donde abarca más lugares y, si no se sabe, donde
 * vive más gente. */
export function ranking(capa) {
  const abarca = conEseNivel(capa), lugares = (x) => abarca.get(x.codigo) || 0;
  return [...capa.deptos].filter(([, v]) => altura(v) > 0 || cuenta(v) > 0).map(([codigo, v]) => ({ codigo, nombre: DEP_NAMES[codigo], ...v }))
    .sort((a, b) => altura(b) - altura(a) || cuenta(b) - cuenta(a) || (b.rojos || 0) - (a.rojos || 0) || lugares(b) - lugares(a) || POBLACION[b.codigo] - POBLACION[a.codigo]);
}
