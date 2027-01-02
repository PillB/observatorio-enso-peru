// Pantalla 1, «Cómo amaneció»: qué dice cada fila. Funciones puras, sin HTML.
import { valeElUltimo } from './capa-vias.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { daNivel, indicadores, internoQueCuenta, termino } from './afuera.js';
import { cambio, cambioNivel, cifra, deBoletin, frenteA, nombreDe, PALABRA, semanaDe, todaviaSube } from './cifras.js';
import { CAUSA, porLugar, sedesActivas } from './contraste.js';
import { notasMtcDe } from './notas-mtc.js';
import { colorPropio, esAntiguo, esCorte, esEvento, esRojoPropio, eventosDe, temaDe, ligada } from './reciente.js';
import { esSuprimido } from './reglas.js';
import { cuando, diaLima, diaSemana, horasDesde, ms } from './tiempo.js';

export { cifra, nombreDe, PALABRA };

export const DIMENSIONES = [
  ['lluvia', 'Lluvia'], ['rios', 'Ríos y embalses'], ['quebradas', 'Quebradas'], ['lagunas', 'Lagunas glaciares'], ['agua', 'Agua'], ['luz', 'Electricidad'], ['transporte', 'Transporte'],
  ['combustible', 'Energía'], ['enfermedades', 'Enfermedades'], ['salud', 'Salud'], ['medicinas', 'Medicinas'], ['impacto', 'Impacto humano'], ['social', 'Problemas sociales'], ['alimentos', 'Alimentos'], ['enfen', 'ENFEN'],
];

/** Cuántos lugares nombra una fila. */
export const NOMBRADOS = 2;

/** Qué se cuenta en «y 3 … más»: el nombre de uno y el de varios. */
export const LUGAR = ['lugar', 'lugares'], DEPARTAMENTO = ['departamento', 'departamentos'], INSTITUCION = ['institución', 'instituciones'];

/** «Piura, Tumbes y 3 departamentos más». Sin ``que``, «y 3 más»: solo donde la frase ya dice qué se cuenta. */
export function enumera(nombres, max = NOMBRADOS, que = null) {
  const u = [...new Set(nombres)];
  const visibles = u.slice(0, max), resto = u.length - visibles.length;
  if (resto > 0) return `${visibles.join(', ')} y ${resto} ${que ? `${que[Number(resto > 1)]} ` : ''}más`;
  return visibles.length > 1 ? `${visibles.slice(0, -1).join(', ')} y ${visibles.at(-1)}` : visibles[0] || '';
}

/** Los lugares en el orden en que importan: primero donde hay sedes propias y después donde más provincias comparten el
 * peor nivel. En orden alfabético, Piura con siete provincias en rojo quedaba escondida detrás de «y 3 más». */
function porExtension(lista, interno) {
  const depto = (i) => (/^\d+$/.test(i.ambito.codigo) ? i.ambito.codigo.slice(0, 2) : '');
  const propios = new Set(interno ? sedesActivas(interno).map((s) => s.ubigeo.slice(0, 2)) : []);
  const cuenta = new Map();
  const clave = (i) => `${depto(i)}:${i.rango}:${i.estado}`;
  for (const i of lista) if (i.ambito.nivel === 'provincia') cuenta.set(clave(i), (cuenta.get(clave(i)) || 0) + 1);
  const peso = (i) => propios.has(depto(i)) * 1000 + (cuenta.get(clave(i)) || 0);
  return [...lista].sort((a, b) => peso(b) - peso(a));
}

const vivo = (i) => i.estado === 'vigente';
export const masViejo = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;

const masNuevo = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort().at(-1) || null;

const esEstacion = (i) => i.ambito.nivel === 'estacion';
export const esEmbalse = (i) => i.familia === 'embalse';
/** De dos embalses, el más vacío; uno sin cifra no es el más vacío. */
export const masVacio = (a, b) => (a.valor === null) - (b.valor === null) || a.valor - b.valor;

/** Cómo se llama un departamento: como lo escribe la fuente o, si solo dio partes de él, como está en el catálogo. */
const nombreDep = (codigo, lista, ambito) => lista.find((i) => i.ambito.codigo === codigo)?.ambito.nombre || DEP_NAMES[codigo] || ambito.nombre;

/** Las provincias que se pueden contar: las del aviso de lluvia vienen todas. Del de quebradas llegan solo las que tienen aviso, así que
 * «5 de 7» diría un total que no es. */
const contable = (i) => i.ambito.nivel === 'provincia' && i.familia !== 'aviso-quebradas';

/** El nombre de un departamento en ese nivel, con la parte que lo tiene: «Talara (Piura)» o «Piura (3 de 8 provincias)».
 * El nivel de un departamento es el más alto de sus provincias: decir solo «Piura» mandaría gente al otro extremo. */
function parte({ ambito, clase }, peores, lista) {
  const codigo = ambito.codigo.slice(0, 2);
  const suyas = (l) => l.filter((i) => contable(i) && i.ambito.codigo.startsWith(codigo));
  const enNivel = suyas(peores), todas = suyas(lista), nombre = nombreDep(codigo, lista, ambito);
  // Un huaico escrito a mano es de su distrito. Los de un aviso no se nombran uno por uno: el 28-12-2026 eran 332.
  if (ambito.nivel === 'distrito' && clase === 'manual' && !enNivel.length) return ambito.nombre.endsWith(`(${nombre})`) ? ambito.nombre : `${ambito.nombre} (${nombre})`;
  if (enNivel.length === 1 && enNivel[0].ambito.nombre !== nombre) return `${enNivel[0].ambito.nombre} (${nombre})`;
  if (enNivel.length === 1) return `la provincia de ${nombre}`; // «Tumbes, provincia y Chiclayo» se leía como tres lugares
  return enNivel.length && enNivel.length < todas.length ? `${nombre} (${enNivel.length} de ${todas.length} provincias)` : nombre;
}

/** ¿Su código es el de un departamento, una provincia o un distrito? */
export const conUbigeo = (i) => /^\d+$/.test(i.ambito.codigo) && !['estacion', 'punto', 'cuenca'].includes(i.ambito.nivel);

/** Los lugares de una lista, con lo que se sabe de cada uno: las estaciones por su nombre, con lo escrito a mano, que es de otro
 * lugar y no un resumen de ellas; o, si no hay, uno por departamento.
 * El total nacional no es un lugar si hay otros más finos. */
export function lugaresDe(peores, lista) {
  const hayEstacion = peores.some(esEstacion);
  const finos = peores.filter((i) => i.ambito.nivel !== 'nacional' && (!hayEstacion || esEstacion(i) || i.clase === 'manual'));
  const son = new Map();
  for (const i of finos.length ? finos : peores) {
    const nombre = conUbigeo(i) ? parte(i, peores, lista) : i.ambito.nombre;
    son.set(nombre, [...(son.get(nombre) || []), i]);
  }
  return son;
}

/** Qué son esos lugares. ``lugaresDe`` nombra uno por departamento, salvo lo escrito a mano, que es de su distrito. */
export function queSon(lista) {
  if (lista.every(esEstacion)) return ['estación', 'estaciones'];
  return lista.every((i) => conUbigeo(i) && i.clase !== 'manual') ? DEPARTAMENTO : LUGAR;
}
const lugares = (peores, lista) => enumera([...lugaresDe(peores, lista).keys()]);
/** Lo mismo, y dice qué son los que no nombra. En una fila no cabe en un mal día, salvo en «Quebradas», que contó distritos y nadie lo supo. */
const lugaresDichos = (peores, lista) => enumera([...lugaresDe(peores, lista).keys()], NOMBRADOS, queSon(peores.filter((i) => i.ambito.nivel !== 'nacional')));

/** Dónde rige el nivel de una fila. El del aviso de quebradas dice que es un aviso: «Rojo, Piura» se leía como que ya bajó un huaico, y
 * uno registrado a mano, que sí bajó, va aparte. */
const deQuebradas = (i) => ['aviso-quebradas', 'aviso-quebradas-origen', 'quebradas-distritos'].includes(i.familia);
function dondeRigeNivel(peores, lista, dice = lugares) {
  const avisos = peores.filter(deQuebradas), hechos = peores.filter((i) => !avisos.includes(i));
  if (!avisos.length) return dice(peores, lista);
  return [hechos.length && `Registrado en ${lugaresDichos(hechos, lista)}`, `${hechos.length ? 'aviso' : 'Aviso'} de posible huaico en ${lugaresDichos(avisos, lista)}`].filter(Boolean).join('; ');
}

/** Lo que no se pudo leer de lo que da nivel. Una estación suelta va en el detalle, salvo que su última lectura fuera
 * naranja o roja: una crecida es justo lo que deja muda a una estación. */
function sinLeer(lista) {
  const faltan = lista.filter((i) => !vivo(i) && daNivel(i) && (!esEstacion(i) || i.rango >= 2));
  const lugaresQueFaltan = faltan.some((i) => i.ambito.nivel !== 'nacional') ? faltan.filter((i) => i.ambito.nivel !== 'nacional') : faltan;
  return enumera(lugaresQueFaltan.sort((a, b) => (b.rango ?? 0) - (a.rango ?? 0))
    .map((i) => (i.rango >= 2 ? `${i.ambito.nombre}, que estaba en ${PALABRA[i.rango].toLowerCase()}` : i.ambito.nombre)));
}

/** Después de tres días, un nivel que no se pudo volver a leer ya no va en el titular: queda en su fila, con su fecha. Es el
 * plazo con que el robot deja de contar una estación muda (``HORAS_MUDA`` en ``ext_senamhi.py``). */
const HORAS_MUDA = 72;

/** Los que tenían nivel y callan. No el de un aviso que llegó a su término ni lo escrito a mano que venció: esos terminaron. */
const quedaron = (lista) => lista.filter((i) => i.estado === 'atrasado' && i.clase !== 'manual' && i.rango > 0 && !termino(i));

/** De esos, los que dan el nivel de la fila. El resumen de ríos del país o de un departamento repite el nivel de su estación muda con la
 * hora de otra: si está la estación, vale la suya. */
function callan(lista) {
  const l = quedaron(lista).filter(daNivel);
  return l.filter((i) => i.familia !== 'rio-umbral' || !l.some((e) => esEstacion(e) && e.rango === i.rango));
}

/** El nivel más alto que tenía lo que dejó de llegar, dónde y de cuándo es (con varios lugares, la hora del más viejo). Una fuente que calla no puede parecer una
 * mejora, y un nivel de hace semanas no tapa a uno que calló hoy. Lo escrito a mano no calla: tiene su propio término. */
function ultimoNivel(lista, ahora) {
  const todos = callan(lista), nuevos = todos.filter((i) => horasDesde(i.datosHasta, ahora) <= HORAS_MUDA);
  const callados = nuevos.length ? nuevos : todos;
  if (!callados.length) return null;
  const rango = Math.max(...callados.map((i) => i.rango)), peores = callados.filter((i) => i.rango === rango);
  return { rango, donde: (peores.every(deQuebradas) ? lugaresDichos : lugares)(peores, lista), hora: masViejo(peores), peores, reciente: nuevos.length > 0 };
}

/** El nivel más alto que se sabe de una fila, también el de una fuente que calla. */
export const ultimoRango = (f) => Math.max(rangoDe(f), ...quedaron(f.lista).map((i) => i.rango));

export const estabaEn = ({ rango, donde }) => `estaba en ${PALABRA[rango].toLowerCase()} en ${donde}`;

/** El aviso de lluvia trae siempre los 25 departamentos, con o sin aviso. Si llegó cortado, que los demás estén en calma no dice nada de los que no vinieron. */
export function deptosSinLluvia(lista) {
  const suyos = lista.filter((i) => i.familia === 'aviso-lluvia'), leidos = new Set(suyos.filter((i) => vivo(i) && i.rango !== null).map((i) => i.ambito.codigo));
  return suyos.length ? Object.keys(DEP_NAMES).filter((codigo) => !leidos.has(codigo)).length : 0;
}
function deptosSinLeer(lista) {
  const faltan = deptosSinLluvia(lista);
  return faltan ? { nombre: `el aviso de lluvia en ${faltan === 1 ? '1 departamento' : `${faltan} departamentos`}`, institucion: lista.find((i) => i.familia === 'aviso-lluvia').institucion } : null;
}
/** La fila cuando alguna fuente da nivel. Un «sin peligro» con otra fuente de avisos caída no se puede afirmar. */
function conNivel(lista) {
  const leidos = lista.filter((i) => vivo(i) && i.rango !== null).sort((a, b) => b.rango - a.rango);
  if (!leidos.length) return null;
  const rango = leidos[0].rango;
  const caida = lista.find((i) => !vivo(i) && daNivel(i)) || deptosSinLeer(lista);
  if (rango === 0 && caida) return { chip: 'sin_dato', palabra: 'Incompleto', texto: `Falta: ${caida.nombre.toLowerCase()} (${caida.institucion})`, hora: leidos[0].datosHasta };
  const peores = leidos.filter((i) => i.rango === rango);
  const donde = rango === 0 ? 'Ninguna zona con aviso' : lugares(peores, lista), texto = rango === 0 ? donde : dondeRigeNivel(peores, lista);
  return { chip: `r${rango}`, palabra: PALABRA[rango], texto, donde, hora: masViejo(peores), peores, falta: sinLeer(lista), modelo: peores.every((i) => i.clase === 'modelo') };
}

/** Un reporte oficial antes que un recuento de notas de prensa, y lo que ya pasó antes que lo que un modelo prevé: 7 vías
 * cortadas importan más que 13 notas o que 634 km con crecida posible. */
export const respaldo = (i) => (i.clase === 'modelo' ? 2 : i.fuente === 'titulares' ? 1 : 0);
const nacionalPrimero = (a, b) => respaldo(a) - respaldo(b) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional')
  || esEmbalse(a) - esEmbalse(b) || (esEmbalse(a) ? masVacio(a, b) : (b.valor ?? 0) - (a.valor ?? 0)); // de los embalses, el más vacío, y después de lo que se cuenta

const delPais = (lista, familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor !== null);

/** El total del año, si no hay semana que mostrar: solo crece y no dice si hoy está peor. El período sale de su nombre. */
function dengueDelAnio(lista) {
  const i = delPais(lista, 'dengue-casos');
  const que = i && /^Casos de dengue de (.+)$/.exec(i.nombre);
  return que ? { texto: `Dengue: ${fmtNumber(i.valor)} casos en ${que[1]}`, hora: i.datosHasta, dichos: [i] } : null;
}

/** Dengue: los casos de la última semana cerrada y, si se puede comparar, cuánto cambió. */
function dengue(lista, corto) {
  const cambia = delPais(lista, 'dengue-cambio'), semana = delPais(lista, 'dengue-se');
  if (!semana) return dengueDelAnio(lista);
  const texto = `Dengue: ${fmtNumber(semana.valor)} casos ${semanaDe(semana.nombre) || 'en una semana'}`;
  const sube = todaviaSube(semana.nombre, semana.datosHasta);
  if (sube || !cambia) return { texto: `${texto}${sube ? ', puede subir' : ''}`, hora: semana.datosHasta, dichos: [semana] };
  const contra = corto && cambia.valor !== 0 ? `${frenteA(cambia.valor)} (vs semana anterior)` : frenteA(cambia.valor, corto ? 'la anterior' : 'la semana anterior');
  return { texto: `${texto}, ${contra}${corto ? '' : dondeSube(lista)}`, hora: semana.datosHasta, dichos: [semana, cambia] };
}

/** El departamento donde el dengue sube más rápido. Con menos de cien casos en la semana, dos más ya son un porcentaje
 * enorme: no cuentan. */
export const CASOS_MINIMOS = 100;
function dondeSube(lista) {
  const casos = new Map(lista.filter((i) => i.familia === 'dengue-se').map((i) => [i.ambito.codigo, i.valor]));
  const [mayor] = lista.filter((i) => i.familia === 'dengue-cambio' && i.ambito.nivel === 'departamento' && vivo(i) && i.valor > 0 && casos.get(i.ambito.codigo) >= CASOS_MINIMOS)
    .sort((a, b) => b.valor - a.valor);
  return mayor ? `; sube más en ${mayor.ambito.nombre}` : '';
}

/** Muertes por toda causa del último mes cerrado, contra el mismo mes del año anterior. «Por toda causa» va siempre: no son
 * muertes por lluvias ni por dengue. El mes sale del nombre que arma ``ext_defunciones.py``. */
function muertes(lista) {
  const i = delPais(lista, 'defunciones-cambio');
  const mes = i && /^Muertes por toda causa en (\p{L}+) frente a /u.exec(i.nombre);
  return mes ? { texto: `muertes por toda causa en ${mes[1]}: ${frenteA(i.valor, 'hace un año')}`, hora: i.datosHasta, dichos: [i] } : null;
}

/** Salud: dengue y, si hay, muertes. ``asunto``: de qué es la primera cifra; junto a las muertes, sus casos se leerían como muertes. Si no hay ninguna cifra vigente de dengue se dice: es lo que esa fila muestra siempre. */
function deSalud(lista) {
  const m = muertes(lista), d = dengue(lista, Boolean(m));
  if (!m && !d) return null;
  const texto = [d ? d.texto : 'Dengue: sin dato al día', m?.texto].filter(Boolean).join('; ');
  return { chip: 'conteo', palabra: 'Conteo', texto, hora: (d || m).hora, boletin: true, asunto: d ? 'Dengue' : '', dichos: [d, m].flatMap((x) => x?.dichos || []) };
}

const CONTAGIO = [['diarreas', 'Diarrea'], ['respiratorias', 'Respiratorias en menores de 5 años'], ['leptospirosis', 'Leptospirosis']];
/** Enfermedades: cuánto más o menos que el año pasado hay de cada una. Un total que solo crece no dice si está peor. */
function contagio(lista) {
  const son = CONTAGIO.map(([f, nombre]) => [nombre, delPais(lista, `${f}-cambio`)]).filter(([, i]) => i);
  if (!son.length) return null;
  const texto = son.map(([nombre, i]) => `${nombre}: ${frenteA(i.valor)}`).join('; ');
  return { chip: 'conteo', palabra: 'Conteo', texto: `${texto}, frente al mismo periodo del año pasado`, hora: masViejo(son.map(([, i]) => i)), boletin: true, dichos: son.map(([, i]) => i) };
}

/** Alimentos: en qué ciudades se encareció más la vida que en el resto del país, y si a Lima le está llegando comida. */
function precios(lista) {
  const suyos = lista.filter((i) => i.familia === 'precios-anual' && vivo(i)), pais = suyos.find((i) => i.ambito.codigo === 'PE');
  if (!pais) return null;
  const con = (v) => `${v > 0 ? '+' : ''}${fmtNumber(v, 1)} %`, ciudad = (i) => `${i.nombre.replace(/^.*ciudad de /, '')} ${con(i.valor)}`;
  const altas = suyos.filter((i) => i !== pais && i.valor > pais.valor).sort((a, b) => b.valor - a.valor).slice(0, 2);
  const llega = lista.find((i) => i.familia === 'mercado-total-cambio' && vivo(i) && i.valor !== null);
  return { chip: 'conteo', palabra: 'Alza', texto: `Precios en un año: ${[...altas.map(ciudad), `el país ${con(pais.valor)}`].join('; ')}`, hora: pais.datosHasta, dichos: [pais, llega].filter(Boolean),
    nota: llega ? `Ingreso a Lima el ${cuandoCorto(llega)}: ${fmtNumber(Math.abs(llega.valor))} % ${llega.valor < 0 ? 'menos' : 'más'} que lo usual` : '' };
}
const cuandoCorto = (i) => diaLima(ms(i.datosHasta)).split('-').slice(1).reverse().join('/');

/** Medicinas: dónde encontró faltantes la Contraloría y cuál es la nota más nueva. Sin notas no se dice «hay medicinas». */
function medicinas(lista, sueltos) {
  const cuenta = lista.find((i) => i.familia === 'medicinas' && vivo(i)), notas = eventosDe(sueltos, 'medicina-falta');
  if (!cuenta) return null;
  if (!notas.length && cuenta.valor) return { chip: 'conteo', palabra: 'Conteo', texto: `La Contraloría informó faltantes en ${cuenta.valor === 1 ? 'una nota' : `${fmtNumber(cuenta.valor)} notas`} en 30 días; no llegó el detalle`, hora: cuenta.datosHasta };
  if (!notas.length) return { chip: 'conteo', palabra: 'Conteo', texto: 'La Contraloría no informó faltantes en 30 días; visita unos pocos establecimientos', hora: cuenta.datosHasta, calma: true };
  return { chip: 'conteo', palabra: 'Faltantes', texto: `En ${enumera(notas.map((i) => i.ambito.nombre), 3, LUGAR)}, según ${notas.length === 1 ? 'una nota' : `${notas.length} notas`} de la Contraloría`, hora: notas[0].datosHasta, dichos: [cuenta] };
}

/** Combustible sin ninguna emergencia nueva. Una anterior que sigue abierta se dice: «ninguna nueva» sola parecería calma. */
function combustible(lista, sueltos) {
  const cuenta = lista.find((i) => i.familia === 'combustible' && vivo(i));
  if (!cuenta || eventosDe(sueltos, 'emergencia-suministro').length) return null;
  if (cuenta.valor > 0 && sueltos.some((i) => i.familia === 'emergencia-suministro')) return { chip: 'conteo', palabra: 'Conteo', texto: `${fmtNumber(cuenta.valor)} ${cuenta.valor === 1 ? 'emergencia de suministro abierta' : 'emergencias de suministro abiertas'} del MINEM; no llegó el detalle`, hora: cuenta.datosHasta };
  const siguen = cuenta.valor > 0 ? `; ${cuenta.valor === 1 ? 'sigue abierta una anterior' : `siguen abiertas ${fmtNumber(cuenta.valor)} anteriores`}` : '';
  const nuevas = eventosDe(sueltos, 'emergencia-anunciada').length ? 'La última emergencia de suministro que declaró el MINEM aún no empieza' : 'El MINEM no declaró emergencias de suministro nuevas';
  return { chip: 'conteo', palabra: 'Conteo', texto: `${nuevas}${siguen}`, hora: cuenta.datosHasta, calma: true };
}

/** El lugar de una emergencia. Si su norma no lo dice, tampoco se dice que sea todo el Perú. */
const dondeRige = (i) => (i.nombre.includes('(lugar no precisado)') ? 'lugar no precisado' : i.ambito.nombre);

/** Las emergencias de suministro abiertas en el último mes, una por producto: dos a la vez se nombran las dos. */
function emergencias(lista) {
  const abiertas = eventosDe(lista, 'emergencia-suministro'), lugaresDe = new Map();
  if (!abiertas.length) return null;
  for (const i of abiertas) {
    const producto = i.nombre.match(/^Suministro de (.+?) en emergencia/)?.[1] || 'combustible';
    lugaresDe.set(producto, (lugaresDe.get(producto) || new Set()).add(dondeRige(i)));
  }
  const l = [...lugaresDe].map(([producto, donde]) => [producto, [...donde]]);
  const texto = l.length === 1 ? `Suministro de ${l[0][0]} en emergencia: ${enumera(l[0][1], 3, LUGAR)}`
    : `Suministro en emergencia: ${l.map(([producto, donde]) => `${producto} (${enumera(donde, NOMBRADOS, LUGAR)})`).join('; ')}`;
  return { chip: 'r3', palabra: PALABRA[3], texto, hora: abiertas[0].datosHasta, dichos: abiertas, propio: true };
}

/** Lo anotado por el equipo solo da la fila si no hay nada oficial, y se dice que es suyo. */
function soloConteo(lista) {
  const [i] = lista.filter((x) => vivo(x)).sort((a, b) => Boolean(a.anotado) - Boolean(b.anotado) || nacionalPrimero(a, b));
  if (!i) return null;
  if (i.anotado) return { chip: 'conteo', palabra: 'Registrado', texto: `${i.terminado ? 'Ya terminó: ' : ''}${recorta(i.nombre)}, ${i.ambito.nombre}${dudoso(i)}`, hora: i.datosHasta, de: i, calma: i.valor === 0 || i.terminado };
  return { chip: 'conteo', palabra: i.valor === null ? 'Estado' : 'Conteo', texto: `${nombreDe(i)}${i.ambito.nivel === 'nacional' ? '' : `, ${i.ambito.nombre}`}`, hora: i.datosHasta, boletin: deBoletin(i), modelo: i.clase === 'modelo', de: i, calma: i.valor === 0 };
}

/** Los estados que una institución nombra sin darles color, como el del ENFEN: ninguna cuenta de niveles los ve.
 * Las horas de un corte de agua no son un estado: su color lo pone el tablero. */
export const sinColor = (lista) => lista.filter((i) => i.nivel?.texto && i.rango === null && !esCorte(i));

export const mayuscula = (x) => x.charAt(0).toUpperCase() + x.slice(1);

/** El indicador de un nivel que ya no llega, si es de un solo lugar: solo entonces su cifra es la de ese nivel. */
const unLugar = (peores) => (peores.length === 1 && peores[0].ambito.nivel !== 'nacional' ? peores[0] : null);

/** Si la fuente que da el nivel está caída o atrasada, un conteo de otra no la reemplaza: la fila dice lo que falta. */
function sinVigente(todos, ahora) {
  const conNivelPropio = todos.filter((i) => !vivo(i) && daNivel(i));
  const lista = conNivelPropio.length ? conNivelPropio : todos;
  const [i] = lista.filter((x) => x.estado === 'atrasado').sort(nacionalPrimero);
  const antes = ultimoNivel(todos, ahora);
  if (antes) return { chip: 'atrasado', palabra: 'Atrasado', texto: antes.peores.every(deQuebradas) ? `El aviso ${estabaEn(antes)}` : mayuscula(estabaEn(antes)), hora: antes.hora, de: unLugar(antes.peores), estaba: antes.rango };
  if (i) return { chip: 'atrasado', palabra: 'Atrasado', texto: sinColor([i]).length ? `Decía: ${i.nivel.texto}` : i.motivo, hora: i.datosHasta, boletin: deBoletin(i), de: i };
  return { chip: 'sin_dato', palabra: 'Sin dato', texto: lista[0]?.motivo || 'Ninguna fuente conectada', hora: null };
}

/** Qué cuenta el número, cuando su unidad sola no lo dice. */
const CUENTA = { 'umbral-lluvia': 'sobre su umbral', 'rio-umbral': 'sobre su umbral', 'quebradas-distritos': 'con aviso' };
const cifraConCuenta = (i) => [cifra(i), CUENTA[i.familia]].filter(Boolean).join(' ');

/** El número que acompaña a un nivel: el del propio lugar en ese nivel. El de otro lugar no: «Piura, 72,5 %» con el embalse
 * de Arequipa sería falso. Un total del país solo si se sabe decir qué cuenta (``CUENTA``): «Piura, 634,8 km» con los
 * kilómetros de todo el Perú se leía como de Piura. */
function deNivel(peores, lista) {
  const donde = new Set(peores.map((i) => i.ambito.codigo));
  const propio = (i) => peores.includes(i) * 4 + Boolean(i.anterior) * 2 + (i.ambito.nivel === 'nacional');
  return lista.filter((i) => vivo(i) && cifra(i) && (donde.has(i.ambito.codigo) || (i.ambito.nivel === 'nacional' && CUENTA[i.familia]))).sort((a, b) => propio(b) - propio(a))[0];
}

/** ¿La cifra es de todo el país y la fila nombra un lugar? */
const esAjeno = (i, peores) => i.ambito.nivel === 'nacional' && Boolean(peores?.some((p) => p.ambito.nivel !== 'nacional'));

/** La cifra de una fila y el indicador que la ``da``. */
function cifraDe(fila, lista) {
  const hecho = fila.peores?.find((i) => i.clase === 'manual');
  if (hecho) return { cifra: escrito(hecho), da: hecho };
  if (fila.nota) return { cifra: fila.nota };
  const i = fila.de || (fila.peores && deNivel(fila.peores, lista));
  if (!i || fila.chip === 'sin_dato') return { cifra: '' };
  return { cifra: [cifraConCuenta(i), esAjeno(i, fila.peores) && 'en todo el Perú'].filter(Boolean).join(' '), da: i };
}

function numero(fila, lista, ahora) {
  const dicha = cifraDe(fila, lista);
  return { ...dicha, cambio: dicha.da ? cambio(dicha.da, ahora) : '' };
}

const LARGO = 90;
const recorta = (x) => (x.length > LARGO ? `${x.slice(0, LARGO).trimEnd()}…` : x);
/** Lo que alguien escribió a mano al registrar un nivel, que es lo que explica el color, y su propia cifra. La de otro
 * indicador no: «Huaico en Chosica: 42 distritos» le daba al huaico la cuenta de todo el país. */
function escrito(i) {
  return [recorta(i.nombre), cifra(i)].filter(Boolean).join(': ');
}

/** Lo que calla y todavía cuenta para el titular. */
function silencio(lista, ahora) {
  const antes = ultimoNivel(lista, ahora);
  return antes?.reciente ? { ...antes, cuando: cuando(antes.hora, ahora) } : null;
}

/** Lo que el equipo pidió ver en rojo aunque nadie le ponga nivel: de qué conteo sale y cómo se dice. */
const PROPIO = { agua: ['agua-imprevistos', 'Cortes imprevistos'], transporte: ['vias', 'Vías nacionales interrumpidas'] };

/** Los departamentos de un conteo, del que tiene más al que tiene menos. */
const conCuenta = (lista, familia) => lista.filter((i) => i.familia === familia && vivo(i) && i.valor > 0 && i.ambito.nivel === 'departamento')
  .sort((a, b) => b.valor - a.valor);

/** Las vías con su distrito: las cerradas y, si no hay ninguna, las restringidas de la última semana. */
function porVias(lista) {
  const cerradas = eventosDe(lista, 'tramo'), limitadas = eventosDe(lista, 'via-limitada');
  const suyas = [cerradas, limitadas, eventosDe(lista, 'via-demora')].find((l) => l.length);
  if (!suyas) return null;
  const rango = colorPropio(suyas[0]), pais = lista.find((i) => i.familia === 'vias' && i.ambito.codigo === 'PE' && vivo(i));
  return { chip: `r${rango}`, palabra: PALABRA[rango], texto: `${rango === 3 ? 'Vías cerradas' : 'Paso restringido'} en ${enumera(suyas.map((i) => i.ambito.nombre))}`,
    hora: suyas[0].datosHasta, ...(cerradas.length && pais ? { de: pais } : { dichos: suyas }), propio: true };
}

const juntas = (...frases) => frases.filter(Boolean).map((x, k) => (k ? x.charAt(0).toLowerCase() + x.slice(1) : x)).join('; ');

/** Cuántos cortes hay en cada departamento, de más a menos. */
function porDepto(cortes) {
  const m = new Map();
  for (const { ambito: { codigo } } of cortes) m.set(codigo.slice(0, 2), (m.get(codigo.slice(0, 2)) || 0) + 1);
  return [...m].sort((a, b) => b[1] - a[1]).map(([codigo, n]) => [DEP_NAMES[codigo], n]);
}

/** Dónde están los imprevistos que dan su color a la fila. Los de otro color no se nombran: se leerían como del mismo. */
function dondeImprevistos(lista, imprevistos) {
  const peor = Math.max(...imprevistos.map(colorPropio));
  return imprevistos.length ? porDepto(imprevistos.filter((i) => colorPropio(i) === peor)).map(([nombre]) => nombre) : conCuenta(lista, 'agua-imprevistos').map((i) => i.ambito.nombre);
}

/** Los cortes de agua en curso: el imprevisto lleva el color del más grave (sin sus horas, rojo; en verde o
 * sin densidad, ninguno, y sigue en «Crisis activa») y el programado cuenta si pasa de 8 horas seguidas. ``cinta`` son solo los programados en rojo. */
function porCortes(lista) {
  const pais = lista.find((i) => i.familia === 'agua-imprevistos' && i.ambito.codigo === 'PE' && vivo(i) && i.valor > 0);
  const imprevistos = eventosDe(lista, 'corte-imprevisto'), largos = eventosDe(lista, 'corte-programado').filter(esRojoPropio);
  const rango = pais ? (imprevistos.length ? Math.max(...imprevistos.map(colorPropio)) : 3) : 0;
  const donde = dondeImprevistos(lista, imprevistos), deImprevistos = pais && (donde.length ? `Cortes imprevistos en ${enumera(donde)}` : 'Cortes imprevistos');
  const deLargos = largos.length && `Cortes programados de más de 8 horas en ${enumera(largos.map((i) => i.ambito.nombre))}`;
  if (deLargos && rango < 3) return { chip: 'r3', palabra: PALABRA[3], texto: juntas(deLargos, deImprevistos), cinta: deLargos, hora: largos[0].datosHasta, propio: true };
  return pais ? { ...(rango ? { chip: `r${rango}`, palabra: PALABRA[rango] } : { chip: 'conteo', palabra: 'Conteo' }), texto: juntas(deImprevistos, deLargos), cinta: deLargos, hora: pais.datosHasta, de: pais, propio: true, ocurre: true } : null;
}

/** Lo que la cuenta dice de sí misma si viene de una copia. */
const deCopia = (i) => (i?.estado === 'atrasado' ? i.motivo : '');

/** Los cortes de luz imprevistos aún sin retorno. Solo se nombran los del color de la fila. Si vienen de una copia, se dice. */
function porLuz(lista) {
  const abiertos = eventosDe(lista, 'luz-sin-retorno'), rango = Math.max(0, ...abiertos.map(colorPropio));
  if (!rango) return null;
  const suyos = abiertos.filter((i) => colorPropio(i) === rango), cuenta = lista.find((i) => i.familia === 'luz-abiertos');
  const texto = `Cortes aún sin retorno en ${enumera(porDepto(suyos).map(([nombre]) => nombre))}`;
  return { chip: `r${rango}`, palabra: PALABRA[rango], texto: juntas(texto, deCopia(cuenta)), hora: suyos[0].datosHasta,
    de: [cuenta].find((i) => i && vivo(i)), propio: true, ocurre: true };
}

/** Sin ninguno abierto: cuántos hubo en el día. Las empresas registran tarde, y por eso no se dice «no hay cortes». */
function luz(lista, sueltos) {
  const cuenta = lista.find((i) => i.familia === 'luz-cortes' && i.ambito.codigo === 'PE' && vivo(i));
  if (!cuenta || eventosDe(sueltos, 'luz-sin-retorno').length) return null;
  const abiertos = lista.find((i) => i.familia === 'luz-abiertos' && vivo(i))?.valor;
  if (abiertos) return { chip: 'conteo', palabra: 'Conteo', texto: `${fmtNumber(abiertos)} ${abiertos === 1 ? 'corte' : 'cortes'} de luz aún sin retorno; no llegó el detalle`, hora: cuenta.datosHasta, ocurre: true };
  return { chip: 'conteo', palabra: 'Conteo', texto: cuenta.valor ? `${fmtNumber(cuenta.valor)} ${cuenta.valor === 1 ? 'corte' : 'cortes'} de luz en 24 horas; ningún imprevisto de esas 24 horas sigue sin retorno` : 'Las empresas no registraron cortes de luz en 24 horas', hora: cuenta.datosHasta, calma: true };
}

function rojoPropio(id, lista) {
  if (id === 'luz') return porLuz(lista);
  if (id === 'combustible') return emergencias(lista);
  if (id === 'agua') return porCortes(lista);
  const vias = id === 'transporte' && porVias(lista);
  if (vias) return vias;
  const [familia, frase] = PROPIO[id] || [];
  const pais = lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor > 0);
  if (!pais) return null;
  const donde = conCuenta(lista, familia).map((i) => i.ambito.nombre);
  return { chip: 'r3', palabra: PALABRA[3], texto: donde.length ? `${frase} en ${enumera(donde)}` : frase, hora: pais.datosHasta, de: pais, propio: true };
}

/** Sin ninguna nota a la vista: que no hubo, o que se contaron y no llegó cuáles son. */
const sinNotas = (n) => (n ? `La Defensoría publicó ${n === 1 ? 'una nota' : `${fmtNumber(n)} notas`} sobre protestas en 7 días; no llegó el detalle` : 'La Defensoría no informó protestas nuevas en 7 días');

/** Problemas sociales: la última protesta ligada a la emergencia. Si solo hay de otro motivo, la última va en «Además»; y si no
 * hubo ninguna, se dice. */
function protestas(lista) {
  const cuenta = lista.find((i) => i.familia === 'protestas' && vivo(i)), todas = eventosDe(lista, 'protesta');
  const suya = todas.find(ligada), ultima = suya || todas[0];
  if (!cuenta) return null;
  if (!ultima) return { chip: 'conteo', palabra: 'Conteo', texto: sinNotas(cuenta.valor), hora: cuenta.datosHasta, calma: !cuenta.valor };
  const texto = `${recorta(ultima.nombre)}${cuenta.valor > 1 ? `; y ${n(cuenta.valor - 1, 'nota', 'notas')} más en 7 días` : ''}`;
  return { chip: 'conteo', palabra: suya ? 'Nuevo' : 'Otro motivo', texto, hora: ultima.datosHasta, dichos: [ultima, cuenta], ocurre: Boolean(suya), calma: !suya };
}

/** Solo queda información de antes: no se muestra como si fuera de hoy, se dice dónde está. Si además falta una fuente de hoy, la
 * fila dice eso: «Antiguo» se leería como que no pasó nada. */
function soloAntiguo(lista, antiguos) {
  if (!antiguos.length || lista.some((i) => !vivo(i))) return null;
  return { chip: 'atrasado', palabra: 'Antiguo', texto: 'Sin dato nuevo; lo anterior está en su detalle, como agravante', hora: masNuevo(antiguos) };
}

const dudoso = (i) => (i.porConfirmar ? ', por confirmar' : '');
/** Un hecho sin nivel que el equipo registró a mano: así entra lo que solo cuenta la prensa, como un grifo sin gasolina. Los
 * daños a las personas llevan su cifra, y el ENFEN es un estado. */
function registrado(lista) {
  const [i] = lista.filter((x) => x.clase === 'manual' && vivo(x) && !x.terminado && x.rango === null && !['impacto', 'enfen'].includes(temaDe(x)))
    .sort((a, b) => b.datosHasta.localeCompare(a.datosHasta));
  return i ? { chip: 'conteo', palabra: 'Registrado', texto: `${recorta(i.nombre)}, ${i.ambito.nombre}${dudoso(i)}`, hora: i.datosHasta, de: i } : null;
}

const deSuTema = (lista, sueltos) => protestas(lista) || combustible(lista, sueltos) || luz(lista, sueltos) || medicinas(lista, sueltos) || contagio(lista) || deSalud(lista) || precios(lista) || soloConteo(lista);

/** Lo que dice una fila cuando ninguna fuente le pone nivel: lo de su tema o, si es más nuevo, lo registrado a mano. */
function sinNivel(lista, sueltos) {
  const suyo = deSuTema(lista, sueltos), mano = registrado(lista);
  return mano && (!suyo || suyo.calma || mano.hora >= suyo.hora) ? mano : suyo;
}

/** Los hechos que siguen abiertos aunque hoy no llegue su fuente, y hasta cuántos días después de ocurridos se dicen. */
const ANTES = { tramo: { que: 'vías cerradas', conteo: 'vias', dias: Infinity }, 'emergencia-suministro': { que: 'suministro en emergencia', conteo: 'combustible', dias: 30 } };

/** El último reporte de vías cuando el de hoy no salió: no lleva color, pero dice qué estaba cerrado. Una vía no se abre porque
 * falte un reporte: ni las notas de prensa ni un modelo la reemplazan, y un nivel registrado a mano la acompaña. */
function deAntes(sueltos, ahora) {
  const cerradas = sueltos.filter((i) => ANTES[i.familia] && i.estado === 'atrasado' && horasDesde(i.datosHasta, ahora) <= ANTES[i.familia].dias * 24).sort((a, b) => b.datosHasta.localeCompare(a.datosHasta));
  if (!cerradas.length) return null;
  return { chip: 'atrasado', palabra: 'Atrasado', texto: `${cerradas[0].motivo}: ${ANTES[cerradas[0].familia].que} en ${enumera(cerradas.map(dondeRige), NOMBRADOS, LUGAR)}`, hora: sueltos.find((i) => i.familia === ANTES[cerradas[0].familia].conteo)?.datosHasta ?? null, estaba: 3, ocurre: true };
}

/** La fila que dan las fuentes, sin mirar el rojo propio. Es la que cuenta para el titular. */
function deFuentes({ lista, antiguos, sueltos }, ahora) {
  const caida = lista.some((i) => !vivo(i) && daNivel(i)), nivel = conNivel(lista), vias = deAntes(sueltos, ahora);
  if (vias) return nivel && rangoDe(nivel) ? { ...nivel, texto: juntas(nivel.texto, vias.texto) } : vias;
  return nivel || (!caida && sinNivel(lista, sueltos)) || soloAntiguo(lista, antiguos) || sinVigente(lista, ahora);
}

/** El nivel oficial que el rojo propio dejaría sin decir: «; naranja en Tumbes», «; estaba en rojo en Tumbes». */
function nivelTapado(oficial, antes) {
  if (rangoDe(oficial)) return `; ${oficial.palabra.toLowerCase()} en ${oficial.texto}${oficial.modelo ? ' (modelo)' : ''}`;
  return antes ? `; ${estabaEn(antes)}` : '';
}

/** Un nivel oficial igual o más alto va antes que el propio, y entonces el propio se dice aparte. El propio va antes que un nivel menor, pero lo
 * nombra y guarda la fila de las fuentes en ``oficial``. */
function conPropio(id, { lista, sueltos }, oficial, ahora) {
  const propio = rojoPropio(id, sueltos);
  if (!propio) return oficial;
  if (rangoDe(oficial) && rangoDe(oficial) >= rangoDe(propio) && !oficial.modelo) return { ...oficial, tambien: propio.texto };
  return { ...propio, texto: `${propio.texto}${nivelTapado(oficial, ultimoNivel(lista, ahora))}`, falta: oficial.falta, oficial };
}

/** Las lagunas: las del color más alto por su nombre y, aparte, las que están en uno menor. En verde se dice cuántas no publican su nivel: ese
 * verde no tiene una medición a la vista. */
export const sinMedida = (i) => i.rango === 0 && !/\d/.test(i.nivel.texto);
function deLagunas(fila, lista) {
  if (!fila.peores) return fila;
  const vivas = lista.filter((i) => vivo(i) && i.rango !== null), sin = vivas.filter(sinMedida).length;
  if (!rangoDe(fila)) return { ...fila, texto: `${n(vivas.length, 'laguna', 'lagunas')} en verde${sin ? `; ${fmtNumber(sin)} sin nivel publicado` : ''}` };
  const otras = [2, 1].filter((r) => r < rangoDe(fila)).map((r) => [r, vivas.filter((i) => i.rango === r)]).filter(([, l]) => l.length);
  return { ...fila, texto: juntas(fila.texto, ...otras.map(([r, l]) => `en ${PALABRA[r].toLowerCase()}, ${enumera(l.map((i) => i.ambito.nombre))}`)) };
}

/** Las víctimas que anotó el equipo no van junto a las oficiales, porque se leerían sumadas: la fila dice que hay y el detalle las muestra. */
function conVictimasAnotadas(id, lista, fila) {
  const k = id === 'impacto' && !fila.de?.anotado ? lista.filter((i) => i.anotado && vivo(i)).length : 0;
  return k ? { ...fila, texto: `${fila.texto}; y ${n(k, 'hecho anotado', 'hechos anotados')} por el equipo, en el detalle` } : fila;
}

/** La fila de un tema con lo reciente. Un hecho registrado a mano sin nivel no se pierde: si no llena la fila, suma
 * su lugar o, si la fila ya nombra ese lugar por otro motivo, el hecho entero. */
function filaDe(id, datos, ahora) {
  if (id === 'lagunas') return deLagunas(deFuentes(datos, ahora), datos.lista);
  const fila = conVictimasAnotadas(id, datos.lista, conPropio(id, datos, deFuentes(datos, ahora), ahora)), mano = registrado(datos.lista);
  if (!mano || fila.de === mano.de) return fila;
  if (fila.chip === 'r0') return { ...mano, oficial: fila };
  if (sinNoticia(fila)) return { ...mano, texto: `${mano.texto}. ${fila.texto}` }; // falta la fuente: el hecho va entero, y se dice qué falta
  return { ...fila, texto: `${fila.texto}; además, ${fila.texto.includes(mano.de.ambito.nombre) ? mano.texto : `${mano.de.ambito.nombre}${dudoso(mano.de)}`}` };
}

// --- Crisis, riesgo o en calma ------------------------------------------------------------------------------------

/** Lo que dicen ``peores`` ya pasó: lo midió una estación, lo informó una entidad o lo registró el equipo. Un aviso y un
 * modelo hablan de lo que puede pasar, aunque estén en rojo. */
const yaPaso = (f) => Boolean(f.peores?.some((i) => !['aviso', 'modelo'].includes(i.clase)));
/** Lo que se registra a mano en estos temas ya ocurrió, con el nivel que sea o sin él: un puente cerrado, un saqueo. En salud,
 * medicinas y alimentos se registra lo que puede agravarse: ahí solo un rojo es crisis. Lo que terminó o está por confirmar no lo es. */
const YA_OCURRE = new Set(['agua', 'luz', 'transporte', 'combustible', 'social', 'impacto']);
const enPie = (i) => !i.terminado && !i.porConfirmar;
const aMano = (f) => YA_OCURRE.has(f.id) && f.lista.some((i) => i.clase === 'manual' && vivo(i) && enPie(i) && i.rango !== 0 && i.valor !== 0);
const conVictimas = (f) => f.id === 'impacto' && f.chip === 'conteo' && f.de?.valor > 0 && enPie(f.de);
const sinNoticia = (f) => f.calma || ['r0', 'sin_dato'].includes(f.chip) || (f.chip === 'atrasado' && !f.estaba);

/** «crisis»: ya ocurre y corta un servicio, un paso o la calma. «riesgo»: puede agravarse. «calma»: nada nuevo o sin dato. */
export function grupoDe(f) {
  if (sinNoticia(f)) return 'calma';
  return (f.propio && f.chip === 'r3') || f.ocurre || aMano(f) || conVictimas(f) || (f.chip === 'r3' && yaPaso(f)) ? 'crisis' : 'riesgo';
}

/** Qué tan grave es una fila: su color; un conteo pesa entre amarillo y naranja; lo que calla, lo último que se supo, y el
 * ENFEN va al final porque es un estado del país, no un hecho. */
function criticidad(f) {
  if (f.id === 'enfen') return 0;
  if (f.chip === 'conteo') return 1.5;
  return f.chip === 'atrasado' ? f.estaba - 0.5 : rangoDe(f);
}

/** Las filas de un grupo: la más grave primero y, a igual gravedad, en el orden de la persona si tiene uno (``orden``) o la más
 * reciente. Una sin grupo se ve en «En riesgo»: no puede faltar. */
export const delGrupo = (filas, grupo, orden = []) => filas.filter((f) => (f.grupo || 'riesgo') === grupo)
  .sort((a, b) => criticidad(b) - criticidad(a) || orden.indexOf(a.id) - orden.indexOf(b.id) || (b.hora || '').localeCompare(a.hora || ''));

/** Las filas de «Frente externo»: solo lo reciente. ``antiguos`` son los antecedentes de cada tema y ``dichos``, los indicadores cuyo
 * número ya da la fila. */
export function afuera(docs, ahora) {
  const todos = indicadores(docs, ahora);
  return DIMENSIONES.map(([id, titulo]) => {
    const suyos = porExtension(todos.filter((i) => temaDe(i) === id), internoQueCuenta(docs));
    const antiguos = suyos.filter((i) => esAntiguo(i, ahora)), completa = suyos.filter((i) => !antiguos.includes(i));
    const lista = completa.filter((i) => !esCorte(i));
    const dicho = filaDe(id, { lista, antiguos, sueltos: completa }, ahora);
    const antes = cambioNivel(dicho.peores || [], ahora, (l) => lugares(l, lista));
    const { da, ...num } = numero(dicho, lista, ahora);
    const fila = { id, titulo, lista: completa, antiguos, faltan: completa.filter((i) => !vivo(i)).length, antes: silencio(lista, ahora), nuevo: antes.nuevo, nivelAntes: antes.texto, ...dicho, ...num, dichos: dicho.dichos || (da ? [da] : []), ...(id === 'transporte' ? { notas: notasMtcDe(docs), conUltimo: valeElUltimo(completa, ahora) } : {}) };
    return { ...fila, grupo: grupoDe(fila) };
  });
}

// --- La cinta de avisos y eventos en rojo ------------------------------------------------------------------------------------

/** Cuántos hechos sueltos de un tema entran en la cinta; el total siempre se dice. */
const EN_CINTA = 5;
const conSuCuenta = (l) => l.map((i) => `${i.ambito.nombre} ${fmtNumber(i.valor)}`).join(', ');

/** De dónde sale un rojo: lo puso una fuente oficial, un modelo o una persona. Lo que pinta el tablero por su cuenta es «propio». */
const ORIGENES = { modelo: 'modelo', manual: 'manual' };
const origenDe = (i) => ({ tipoOrigen: ORIGENES[i.clase] || 'oficial', emisor: i.institucion });
const propioDe = (i) => ({ tipoOrigen: 'propio', emisor: i.institucion });

/** Los rojos que dan las fuentes de un tema, uno por cada origen: un aviso oficial y un registro a mano no van en la misma frase. */
function avisosDe(f) {
  const fila = f.oficial || f;
  if (fila.chip !== 'r3' || fila.propio) return [];
  const grupos = new Map();
  for (const i of fila.peores) {
    const o = origenDe(i), clave = `${o.tipoOrigen}:${o.emisor}`;
    grupos.set(clave, { ...o, peores: [...(grupos.get(clave)?.peores || []), i] });
  }
  return [...grupos.values()].map(({ peores, ...o }) => ({ tema: f.id, titulo: f.titulo, ...o,
    texto: [dondeRigeNivel(peores, f.lista, lugaresDichos), cifraDe({ chip: 'r3', peores }, f.lista).cifra].filter(Boolean).join(' · '), hora: masViejo(peores) }));
}

const EN_ROJO = { agua: ['corte-imprevisto', 'corte imprevisto', 'cortes imprevistos'], luz: ['luz-sin-retorno', 'corte aún sin retorno', 'cortes aún sin retorno'] };
/** Un corte de luz que toca dos departamentos llega una vez por cada uno: «registro-departamento». */
const registro = (i) => i.id.replace(/^(luz-.*)-\d\d$/, '$1');
const registros = (l) => new Set(l.map(registro)).size;
/** Cada corte una sola vez, con todos sus departamentos. */
const porRegistro = (l) => [...new Set(l.map(registro))].map((id) => {
  const suyos = l.filter((i) => registro(i) === id);
  return suyos.length === 1 ? suyos[0] : { ...suyos[0], ambito: { ...suyos[0].ambito, nombre: enumera(suyos.map((i) => i.ambito.nombre)) } };
});

/** Los cortes en rojo, por departamento. ``null`` si solo llegó su conteo: entonces no se sabe cuántos lo están. */
function cortesEnRojo(f) {
  const [familia, uno, varios] = EN_ROJO[f.id] || [], cortes = eventosDe(f.lista, familia), rojos = cortes.filter(esRojoPropio), n = registros(rojos);
  if (!cortes.length) return null;
  return `${fmtNumber(n)} ${n === 1 ? uno : varios} en rojo: ${porDepto(rojos).map(([nombre, n]) => `${nombre} ${fmtNumber(n)}`).join(', ')}`;
}

/** El texto de una fila sin lo que no está en rojo, si lo tiene aparte. */
const soloRojo = (r) => r.cinta || r.texto;

function resumenPropio(f) {
  const [familia] = PROPIO[f.id] || [], r = rojoPropio(f.id, f.lista);
  if (r?.chip !== 'r3') return [];
  if (!r.de) return [{ tema: f.id, titulo: f.titulo, ...propioDe(f.lista.find((i) => vivo(i) && esRojoPropio(i))), texto: soloRojo(r), hora: r.hora }];
  const enRojo = cortesEnRojo(f);
  if (enRojo) return [{ tema: f.id, titulo: f.titulo, ...propioDe(r.de), texto: juntas(enRojo, r.cinta), hora: r.hora }];
  const total = fmtNumber(r.de.valor), donde = conSuCuenta(conCuenta(f.lista, familia));
  const uno = r.de.valor === 1;
  const que = f.id === 'agua' ? (uno ? 'corte imprevisto en curso' : 'cortes imprevistos en curso') : (uno ? 'vía nacional interrumpida' : 'vías nacionales interrumpidas');
  return [{ tema: f.id, titulo: f.titulo, ...propioDe(r.de), texto: donde ? `${total} ${que}: ${donde}` : `${total} ${que}`, hora: r.hora }];
}

const suceso = (f) => (i) => ({ tema: f.id, titulo: f.titulo, ...propioDe(i), texto: f.id === 'agua' ? `${i.ambito.nombre}: ${i.nombre.replace(/^Tipo: imprevista\. /, '').replace(/\. Dirección: .*$/, '')}` : `${i.ambito.nombre}: ${i.nombre.replace(/\. (?:Tramo|Ruta alterna): .*$/, '')}`, hora: i.datosHasta });

/** Solo lo rojo y vigente: los avisos y umbrales oficiales, los cortes de agua imprevistos o de más de 8 horas, las vías nacionales cortadas y las
 * emergencias de suministro de combustible o gas. */
export function alertasRojas(filas) {
  const avisos = filas.flatMap(avisosDe);
  const resumen = filas.flatMap(resumenPropio);
  const sueltos = filas.flatMap((f) => porRegistro(eventosDe(f.lista.filter(esRojoPropio), 'corte-imprevisto', 'corte-programado', 'luz-sin-retorno', 'tramo')).slice(0, EN_CINTA).map(suceso(f)));
  return [...avisos, ...resumen, ...sueltos];
}

/** ¿Lo último que se supo de un tema era un rojo, y dejó de llegar? */
const rojoCallado = (ahora) => (f) => {
  const callados = f.lista.filter((i) => i.estado === 'atrasado'), hechos = callados.filter((i) => esEvento(i) && i.familia !== 'agua-nota'); // una nota no lleva color: no dice si había un rojo
  const cuenta = (i) => i.familia === PROPIO[f.id]?.[0] && i.valor > 0 && horasDesde(i.datosHasta, ahora) <= HORAS_MUDA;
  return f.antes?.rango === 3 || (hechos.length ? hechos.some(esRojoPropio) : callados.some(cuenta));
};

/** Las fuentes de los rojos propios. Las oficiales se reconocen por ``daNivel``. */
const DAN_ROJO = new Set(['mtc-vias', 'mtc-tramos', 'sunass-cortes', 'sunass-detalle', 'minem-emergencias', 'minem-emergencia', 'osinergmin-luz', 'osinergmin-cortes']);
const calla = (ahora) => (f) => f.estado === 'error' || f.estado === 'atrasado' || (f.datosHasta && horasDesde(f.datosHasta, ahora) > f.maxAtrasoHoras);
/** ¿Falló o está vencida una fuente que puede dar rojo a este tema? No se sabe entonces si hay uno. Se mira la fuente: un hueco
 * suelto de una que sí está al día, como una estación muda, no cuenta, porque los hay siempre. */
const sinRespuesta = (externo, ahora) => {
  const caidas = new Set(externo.fuentes.filter(calla(ahora)).map((f) => f.id));
  return (f) => f.lista.some((i) => caidas.has(i.fuente) && (daNivel(i) || DAN_ROJO.has(i.fuente)));
};

/** Los temas que solo pinta un aviso oficial: sin su dato no se sabe si hay un rojo, aunque la fuente diga que respondió o no haya dejado ni una fila. */
const DE_AVISO = { lluvia: 'senamhi-avisos', quebradas: 'senamhi-quebradas', rios: 'senamhi-rios' };
const sinAviso = ({ fuentes }) => (f) => f.chip === 'sin_dato' && fuentes.some((x) => x.id === DE_AVISO[f.id]);

/** Qué dice la cinta cuando no lleva ningún rojo. «Sin rojos» solo se afirma si se leyó todo lo que puede darlo. ``falta`` son los
 * temas en los que puede haber uno que no llegó: se dicen también cuando la cinta lleva los de otros temas. */
const TEMAS = ['tema', 'temas'];
export function sinRojos(filas, externo, ahora) {
  if (!externo) return { rotulo: 'Sin dato de avisos ni eventos', texto: 'No llegaron los indicadores de las instituciones.' };
  if (!externo.indicadores.length) return { rotulo: 'Sin dato de avisos ni eventos', texto: 'El documento de las instituciones llegó vacío.' };
  const callados = filas.filter(rojoCallado(ahora)).map((f) => f.titulo), respuesta = sinRespuesta(externo, ahora), muda = sinAviso(externo), caidos = filas.filter((f) => respuesta(f) || muda(f)).map((f) => f.titulo);
  const falta = [...new Set([...callados, ...caidos])];
  if (callados.length) return { falta, rotulo: 'Sin dato nuevo de lo que estaba en rojo', texto: `${enumera(callados, NOMBRADOS, TEMAS)}: su hora va en cada fila.` };
  if (caidos.length) return { falta, rotulo: 'No se sabe si hay rojos', texto: `${enumera(caidos, NOMBRADOS, TEMAS)}: no respondió o está atrasada una fuente que puede darlos.` };
  return { rotulo: 'Sin avisos ni eventos en rojo en los temas del Tablero', texto: 'Ninguno en lo que se pudo leer. Lo que falta se dice en cada fila.' };
}

// --- Frente interno ------------------------------------------------------------------------------------------------------

/** Un bloque interno vence si alguno de sus registros pasó su plazo o nunca llegó. Hora: la del más viejo. */
function vigenciaDe(tipo, interno, ahora) {
  const max = interno.configuracion.maxHoras[tipo] ?? Infinity;
  const suyos = interno.registros.filter((r) => r.tipo === tipo);
  // Uno vencido está en las dos listas: se une por su ámbito, que es su id sin el tipo.
  const quienes = new Map(interno.faltantes.filter((f) => f.tipo === tipo).map((f) => [f.ambito, { ambito: f.ambito, ultimo: f.ultimoCorte, maxHoras: f.maxHoras }]));
  for (const r of suyos) if (horasDesde(r.corte, ahora) > max) { const ambito = r.id.slice(tipo.length + 1); quienes.set(ambito, { ambito, ultimo: r.corte, maxHoras: max }); }
  const cortes = suyos.map((r) => r.corte).sort();
  const nada = suyos.every((r) => horasDesde(r.corte, ahora) > max);
  return { vencidos: quienes.size, quienes: [...quienes.values()], hora: cortes[0] || null, ultimo: cortes.at(-1) || null, hay: suyos.length > 0, nada };
}

const suma = (l, f) => l.reduce((a, x) => a + f(x), 0);
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;

/** Cuántas agencias tienen afuera un nivel naranja o rojo: es lo primero que se pregunta al llegar un aviso. Aquellas cuyo
 * aviso dejó de llegar se dicen aparte: sin eso, la cuenta bajaría sola. */
function bajoAviso(tabla) {
  const suyas = tabla.filter((x) => x.clase === 'agencia'), altas = suyas.filter((x) => x.rango >= 2).length;
  const sinSaber = suyas.filter((x) => x.falta && !(x.rango >= 2)).length;
  const partes = [altas && `${fmtNumber(altas)} en zona naranja o roja`, sinSaber && `${fmtNumber(sinSaber)} con el aviso vencido o sin leer`].filter(Boolean);
  return partes.length ? `${partes.join('; ')}. ` : '';
}

function agencias(interno, ahora, tabla) {
  const max = interno.configuracion.maxHoras.continuidad, registro = porLugar(interno, ahora);
  const estados = sedesActivas(interno).filter((s) => s.clase === 'agencia').map((s) => registro('continuidad', s.sede))
    .map((c) => (c && c.estado && c.horas <= max ? c : null));
  const son = (...e) => estados.filter((c) => c && e.includes(c.estado));
  const cerradas = son('cerrada', 'no_aperturo'), sinDato = estados.filter((c) => !c).length;
  const partes = [cerradas.length && `${n(cerradas.length, 'cerrada', 'cerradas')} por ${enumera(cerradas.flatMap((c) => c.causas.map((x) => CAUSA[x])))}`,
    son('restringida').length && `${n(son('restringida').length, 'con restricciones', 'con restricciones')}`, sinDato && `${fmtNumber(sinDato)} sin dato`];
  return {
    id: 'continuidad', nada: sinDato === estados.length, titulo: 'Agencias que atienden', grande: `${fmtNumber(son('abierta', 'restringida').length)} de ${fmtNumber(estados.length)}`,
    texto: partes.filter(Boolean).join('; ') || 'Ninguna cerrada',
    extra: `${bajoAviso(tabla)}Clientes impactados: ${conteo(estados, 'clientesImpactados')}; cajeros caídos: ${conteo(estados, 'cajerosSinServicio')}`,
  };
}

function infraestructura(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'infraestructura');
  const mal = l.filter((r) => ['moderado', 'severo'].includes(r.dano) && r.avance !== 'terminado');
  const fechas = mal.map((r) => r.terminoEstimado).filter(Boolean).sort(), sinFecha = mal.length - fechas.length;
  const sinEvaluar = l.filter((r) => r.dano === 'no_evaluado').length;
  const plazo = fechas.length ? `la última termina el ${diaSemana(fechas.at(-1))}` : '';
  return {
    id: 'infraestructura', titulo: 'Infraestructura', grande: n(mal.length, 'sede', 'sedes'), texto: 'con daño moderado o severo',
    extra: [plazo, sinFecha && `${fmtNumber(sinFecha)} sin fecha`, sinEvaluar && `${fmtNumber(sinEvaluar)} sin evaluar`].filter(Boolean).join('; '),
  };
}

/** «12», «al menos 12» si alguien no lo dijo, o «sin dato». Un hueco no es un cero. */
function conteo(registros, campo) {
  const dichos = registros.filter((r) => r && r[campo] !== null);
  if (!dichos.length) return 'sin dato';
  return conHuecos(suma(dichos, (r) => r[campo]), registros.length - dichos.length);
}

/** «Al menos 0» no dice nada: con cero, lo que importa es que falta alguien por responder. */
function conHuecos(total, faltan) {
  if (!faltan) return fmtNumber(total);
  return total ? `al menos ${fmtNumber(total)}` : `0 en lo reportado, ${faltan === 1 ? 'falta un dato' : `faltan ${fmtNumber(faltan)} datos`}`;
}

/** Suma de un conteo de personas. Un grupo de 1 a 4 llega suprimido: se lee «menos de 5», nunca cero ni vacío. */
export function personas(registros, campo) {
  const dichos = registros.filter((r) => r[campo] !== null), total = suma(dichos, (r) => r[campo]);
  const suprimidos = registros.filter((r) => r[campo] === null && esSuprimido(r, campo)).length;
  const faltan = registros.length - dichos.length - suprimidos;
  if (!registros.length || faltan === registros.length) return 'sin dato';
  if (suprimidos) return total ? `más de ${fmtNumber(total)}` : suprimidos === 1 ? 'menos de 5' : 'pocos, en grupos de menos de 5';
  return conHuecos(total, faltan);
}

function salud(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'salud_personal');
  return {
    id: 'salud_personal', titulo: 'Salud del personal', grande: personas(l, 'enfermos'), texto: `enfermos; ${personas(l, 'ausentes')} ausentes`,
    extra: `Internados: ${personas(l, 'internados')}. Críticos: ${personas(l, 'criticos')}. Con la vivienda afectada: ${personas(l, 'viviendasAfectadas')}`,
  };
}

export const FUNCION = { monitoreo: 'monitoreo', gestion_riesgo: 'gestión del riesgo', brigada: 'brigada', supervision: 'supervisión', vigilancia: 'vigilancia', analitica: 'analítica' };
export const SISTEMA = { alarmas: 'alarmas', cctv: 'cámaras', radio: 'radio', central: 'central' };

function equipo(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'equipo_seguridad');
  const [peor] = l.filter((r) => r.disponible < r.requerido).sort((a, b) => (b.requerido - b.disponible) - (a.requerido - a.disponible));
  const caidos = [...new Set(l.flatMap((r) => r.sistemasCaidos))].map((s) => SISTEMA[s]);
  return {
    id: 'equipo_seguridad', titulo: 'Equipo de seguridad', grande: `${fmtNumber(suma(l, (r) => Math.min(r.disponible, r.requerido)))} de ${fmtNumber(suma(l, (r) => r.requerido))}`,
    texto: peor ? `puestos cubiertos; falta más en ${FUNCION[peor.funcion]}` : 'puestos cubiertos',
    extra: `${n(suma(l, (r) => r.reserva), 'persona', 'personas')} en reserva${caidos.length ? `; fallan: ${caidos.join(', ')}` : ''}`,
  };
}

const PRIMERO = ['Piura', 'La Libertad']; // donde más pesa: lo pidió el dueño del Tablero (T346)
/** Las carreteras hacia las agencias: vías nacionales cerradas en cada departamento donde hay una. Es de departamento: no dice que a
 * esa agencia no se llegue. */
function carreteras(tabla) {
  const deptos = new Map(tabla.filter((x) => x.clase === 'agencia' && x.departamento).map((x) => [x.departamento, x.cierres]));
  if (!deptos.size) return '';
  if ([...deptos.values()].includes(null)) return 'Vías nacionales cerradas: sin dato';
  const lugar = ([d]) => (PRIMERO.includes(d) ? PRIMERO.indexOf(d) : PRIMERO.length), orden = [...deptos].sort((a, b) => lugar(a) - lugar(b) || b[1] - a[1] || a[0].localeCompare(b[0], 'es'));
  const van = orden.filter(([d, k]) => k > 0 || PRIMERO.includes(d)), resto = orden.length - van.length;
  return `Vías nacionales cerradas (MTC): ${[...van.slice(0, 4).map(([d, k]) => `${d} ${k}`), van.length > 4 && `${van.length - 4} más`, resto && !van.length && 'ninguna donde hay agencias'].filter(Boolean).join(', ')}`;
}

function entorno(interno, ahora, tabla) {
  const max = interno.configuracion.maxHoras.entorno;
  const l = interno.registros.filter((r) => r.tipo === 'entorno' && horasDesde(r.corte, ahora) <= max);
  const con = (a) => l.filter((r) => r.acceso === a).length;
  const revisadas = new Set(l.filter((r) => r.acceso !== 'sin_dato').map((r) => r.sede)).size, sedes = sedesActivas(interno).length;
  const islas = new Set(l.filter((r) => r.acceso === 'isla').map((r) => r.sede)).size, cuantas = n(islas, 'agencia', 'agencias'), parcial = revisadas < sedes;
  return {
    id: 'entorno', nada: !revisadas, titulo: 'Entorno', grande: parcial && islas ? `al menos ${cuantas}` : cuantas,
    texto: parcial && !islas ? `sin poder abrir por el acceso, en ${revisadas === 1 ? 'la única sede revisada' : `las ${fmtNumber(revisadas)} sedes revisadas`}` : `no se ${islas === 1 ? 'puede' : 'pueden'} abrir por inaccesibilidad de la zona`,
    extra: `${n(con('parcial'), 'acceso parcial', 'accesos parciales')}; ${fmtNumber(sedes - revisadas)} de ${fmtNumber(sedes)} sin revisar`, vias: carreteras(tabla),
  };
}

const BLOQUES = { continuidad: agencias, infraestructura, salud_personal: salud, equipo_seguridad: equipo, entorno };
/** Qué era el número grande de un bloque, cuando el número solo no lo dice. */
const ERA = { continuidad: ' agencias atendían', infraestructura: ' con daño', salud_personal: ' enfermos', equipo_seguridad: ' puestos cubiertos', entorno: ' sin poder abrir por el acceso' };

/** Un bloque del que no queda ningún reporte vigente: ni cero ni el número de antes en grande, sino «Sin dato» y, debajo,
 * lo último que se supo con su hora. «0 agencias» con todo vencido se leía como «ya se puede llegar a todas». */
function sinReporte(b, v, interno, ahora, tabla) {
  const extra = b.id === 'continuidad' ? bajoAviso(tabla).trim() : '';
  if (!v.hay) return { grande: 'Sin dato', texto: 'Nadie registró este bloque', extra, nada: true };
  const antes = BLOQUES[b.id](interno, ms(v.ultimo), tabla);
  const texto = antes.nada || antes.grande === 'sin dato' ? 'Ningún reporte vigente' : `Lo último: ${antes.grande}${ERA[b.id]}, ${cuando(v.ultimo, ahora)}`;
  return { grande: 'Sin dato', texto, extra, nada: true };
}

/** Los cinco bloques de «Frente interno». Un bloque sin ningún registro vigente dice «sin dato», no cero. */
export function adentro(interno, ahora, tabla = []) {
  if (!interno) return null;
  return Object.values(BLOQUES).map((arma) => {
    const b = arma(interno, ahora, tabla), v = vigenciaDe(b.id, interno, ahora), nada = Boolean(b.nada || v.nada);
    return { ...b, ...v, nada, ...(nada ? sinReporte(b, v, interno, ahora, tabla) : {}) };
  });
}

/** Agrega a cada bloque cómo estaba ayer. Si a ayer le faltaban reportes se dice: sin eso, «ayer: 60 de 100» parecería una
 * mejora. Sin documento de ayer no se agrega nada. */
export function conAyer(bloques, docAyer) {
  if (!bloques || !docAyer) return bloques;
  const antes = new Map(adentro(docAyer, ms(docAyer.generadoEn)).map((b) => [b.id, b]));
  return bloques.map((b) => ({ ...b, ayer: textoAyer(b, antes.get(b.id)) }));
}

function textoAyer(hoy, antes) {
  if (hoy.nada) return ''; // sin dato de hoy no hay qué comparar: «Ayer: 2 agencias» junto a un hueco parece una mejora
  if (antes.nada) return 'Sin dato de ayer';
  const faltaban = antes.vencidos ? `, con ${n(antes.vencidos, 'reporte vencido', 'reportes vencidos')}` : '';
  return hoy.grande === antes.grande && !faltaban ? 'Igual que ayer' : `Ayer: ${antes.grande}${faltaban}`;
}

// --- Franja y titular ---------------------------------------------------------------------------------------------

/** Si una fuente está al día a la hora de mirar. */
export const alDia = (f, ahora) => f.estado === 'ok' && Boolean(f.datosHasta) && horasDesde(f.datosHasta, ahora) <= f.maxAtrasoHoras;

/** Cuántas fuentes están al día a la hora de mirar. Las manuales no se cuentan: no las lee el robot. */
export function fuentesAlDia(externo, ahora) {
  if (!externo) return null;
  const leidas = externo.fuentes.filter((f) => f.clase !== 'manual');
  return { bien: leidas.filter((f) => alDia(f, ahora)).length, total: leidas.length };
}

const TITULAR = ['lluvia', 'rios', 'quebradas', 'transporte', 'agua', 'lagunas', 'luz'];

const EN_PARTE = / \(\d+ de \d+ provincias\)$/;
/** «Tumbes y partes de Piura»: en el titular no cabe cuántas provincias son. Los que están enteros van antes, que detrás de «partes
 * de» se leería que no lo están. */
export function corta(dicho) {
  const texto = dicho.replace(/( y \d+) \p{L}+ más$/u, '$1 más'); // el titular ya va largo, y la fila dice de qué son
  const resto = / y \d+ más$/.exec(texto)?.[0] || '', nombres = texto.slice(0, texto.length - resto.length).split(/, | y /);
  const enteros = nombres.filter((n) => !EN_PARTE.test(n)), partidos = nombres.filter((n) => EN_PARTE.test(n)).map((n) => n.replace(EN_PARTE, ''));
  if (!partidos.length) return texto;
  const grupo = `partes de ${enumera(partidos, partidos.length)}`;
  if (resto) return `${[...enteros, grupo].join(', ')},${resto}`; // los que no se nombran pueden estar enteros
  return enteros.length ? `${enteros.join(', ')} y ${grupo}` : grupo;
}

/** Las filas que tienen su propia ventana pública: en las tarjetas de «Cómo amaneció» no se nombran ni dan color. Siguen en «Detalle». */
export const CON_VENTANA = new Set(['alimentos']);

export const rangoDe = (f) => (/^r[1-3]$/.test(f.chip) ? Number(f.chip[1]) : 0);

/** Lo que dejó de llegar y estaba igual o peor que lo peor confirmado va primero: si no, un aviso rojo que no se pudo leer
 * bajaría el titular a naranja como si hubiera mejorado. */
function callado(filas, rango) {
  const [f] = filas.filter((x) => x.antes && x.antes.rango >= Math.max(rango, 1) && rangoDe(x) < x.antes.rango).sort((a, b) => b.antes.rango - a.antes.rango);
  return f ? `Sin dato nuevo de ${f.titulo.toLowerCase()}: ${estabaEn({ ...f.antes, donde: corta(f.antes.donde) })} (${f.antes.cuando})` : '';
}

/** Dónde está peor, con lo que falta saber. */
function dondeEstaPeor(filas) {
  const [peor] = filas.filter(rangoDe).sort((a, b) => rangoDe(b) - rangoDe(a));
  const antes = callado(filas, peor ? rangoDe(peor) : 0);
  const huecos = filas.filter((f) => TITULAR.slice(0, 3).includes(f.id) && !/^r/.test(f.chip));
  if (!peor) return antes || (huecos.length ? 'Faltan datos para decir dónde está peor' : 'Ninguna zona con aviso');
  const minuscula = `${PALABRA[rangoDe(peor)].toLowerCase()} en ${corta(peor.donde || peor.texto)} por ${peor.titulo.toLowerCase()}`;
  if (antes) return `${antes}. Confirmado: ${minuscula}`;
  const nivel = peor.nuevo ? `Nuevo: ${minuscula}` : mayuscula(minuscula); // «nuevo»: ayer esos lugares estaban más bajo
  const mudos = huecos.filter((f) => f.chip !== 'conteo').map((f) => f.titulo.toLowerCase());
  // Con un rojo confirmado, lo que falta no puede subir el titular: se dice en su fila.
  return mudos.length && rangoDe(peor) < 3 ? `${nivel}; sin dato de ${mudos.join(', ')}` : nivel;
}

/** Una frase: dónde está peor. El rojo propio no cuenta. Lo que no cuadra se dice en la franja, con su enlace. */
export const titular = (filas) => dondeEstaPeor(filas.filter((f) => TITULAR.includes(f.id)).map((f) => ({ ...f, ...f.oficial })));

export const vencidos = (bloques) => (bloques ? suma(bloques, (b) => b.vencidos) : null);
export const esHoy = (iso, ahora) => Boolean(iso) && diaLima(ms(iso)) === diaLima(ahora);
