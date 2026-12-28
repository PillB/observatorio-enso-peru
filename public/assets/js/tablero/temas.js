// Los cinco temas de «Afuera» y sus números grandes. Agrupa las filas de modelo1.js, que siguen siendo el modelo: aquí no se
// calcula ningún nivel. Funciones puras, sin HTML.
//
// Cada dato va en un solo tema. El dengue va en «Salud» y las demás enfermedades en «Enfermedades», como lo pidió el dueño.
import { fmtNumber } from '../lib/format.js';
import { frenteA, semanaDe } from './cifras.js';
import { rangoDe } from './modelo1.js';

/** ``filas``: los temas de detalle que lleva cada uno. ``luz`` llega con su propio lector: si no está, no se dibuja. */
export const TEMAS = [
  { id: 'enfermedades', titulo: 'Enfermedades', filas: ['enfermedades'], capas: ['diarreas'] },
  { id: 'inundacion', titulo: 'Inundación', filas: ['lluvia', 'rios'], capas: ['lluvia', 'rios'] },
  { id: 'huaicos', titulo: 'Huaicos', filas: ['quebradas'], capas: ['quebradas'] },
  { id: 'servicios', titulo: 'Servicios', filas: ['agua', 'luz', 'transporte', 'combustible', 'alimentos', 'social'], capas: ['agua', 'transporte', 'combustible'] },
  { id: 'salud', titulo: 'Salud', filas: ['salud', 'medicinas', 'impacto'], capas: ['dengue', 'medicinas'] },
];
const DE_TEMA = new Map(TEMAS.flatMap((t) => t.filas.map((f) => [f, t.id])));
/** El tema de una fila, o ``null``: el ENFEN es el estado del país, y una fila que esta página no conoce se ve aparte. */
export const temaDeFila = (id) => DE_TEMA.get(id) || null;

// --- Lo que cuenta un número ------------------------------------------------------------------------------------------

const vivo = (i) => i.estado === 'vigente';
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const dePais = (lista, familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE');
const vieja = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;

/** Qué tan seguro es lo que dice un número. Es lo primero que se pregunta: si ya pasa o si puede pasar. */
export const CERTEZA = { ocurre: 'Ya ocurre', aviso: 'Pronóstico', modelo: 'Modelo' };

/** Un número que no se puede dar: qué falta. Nunca un cero. */
/** Lo que falló va corto en la tarjeta y entero en ``motivo``: «no respondió (omitido: se agotó el tiempo…)» llenaba tres renglones. */
const corto = (x) => x.split(/ \(|: hay |; /)[0];
const falta = (base, i) => { const motivo = i?.motivo || 'No llegó su fuente'; return { ...base, grande: 's/d', hay: false, extra: corto(motivo), motivo, rango: null, hora: i?.datosHasta || null }; };
/** Lo último de un boletín que se atrasó. Se da con su fecha y su trama: a diferencia de un aviso, una cifra semanal sigue sirviendo. */
const viejo = (base, grande, i) => ({ ...base, grande, hay: true, viejo: true, extra: i.motivo || 'Dato atrasado', rango: null, hora: i.datosHasta, quien: i.institucion });
const dado = (base, grande, extra, i, mas = {}) => ({ ...base, grande, hay: true, extra, rango: null, hora: i.datosHasta, quien: i.institucion, ...mas });

/** Siempre cuenta lo mismo, naranja y rojo juntos, y dice cuántos son rojos: si contara solo el peor nivel del día, bajar de
 * rojo a naranja se leería como que hay más. */
function porNivel(lista) {
  const altos = lista.filter((i) => i.rango >= 2), rojos = altos.filter((i) => i.rango === 3).length;
  return { altos: altos.length, rojos, rango: rojos ? 3 : altos.length ? 2 : 0, dice: rojos ? `${fmtNumber(rojos)} en rojo` : 'ninguno en rojo' };
}

const CAMBIO = { diarreas: 'episodios de diarrea', respiratorias: 'infecciones respiratorias en menores de 5' };
const conSigno = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmtNumber(Math.abs(v), 1)} %`;
function cambioAnual(id, { lista }) {
  const base = { id, que: CAMBIO[id], certeza: 'ocurre', boletin: true }, i = dePais(lista, `${id}-cambio`) || lista.find((x) => x.familia === `cdc-${id}`);
  if (!i || i.valor === null) return falta(base, i);
  if (!vivo(i)) return viejo(base, conSigno(i.valor), i);
  return dado(base, conSigno(i.valor), 'frente al mismo periodo del año pasado', i);
}

/** Provincias con aviso de lluvia. Sin provincias, los departamentos: es lo que llega cuando no hay ningún aviso. */
function enLluvia({ lista }) {
  const suyos = lista.filter((i) => i.familia === 'aviso-lluvia'), vivos = suyos.filter(vivo);
  const provincias = vivos.filter((i) => i.ambito.nivel === 'provincia'), son = provincias.length ? provincias : vivos.filter((i) => i.ambito.nivel === 'departamento');
  const base = { id: 'lluvia', que: `${provincias.length || !son.length ? 'provincias' : 'departamentos'} con aviso de lluvia naranja o rojo`, certeza: 'aviso' };
  if (!son.length) return falta(base, suyos[0] || lista.find((i) => i.fuente === 'senamhi-avisos'));
  const { altos, dice, rango } = porNivel(son);
  return dado(base, fmtNumber(altos), altos ? dice : 'ninguna zona', son[0], { rango });
}

/** Una estación que calló estando alta no baja la cuenta sin decirlo: una crecida es justo lo que las deja mudas. */
function enRios({ lista }) {
  const suyas = lista.filter((i) => i.familia === 'rio-estacion'), vivas = suyas.filter(vivo), mudas = suyas.filter((i) => !vivo(i) && i.rango >= 2).length;
  const base = { id: 'rios', que: 'ríos sobre su umbral naranja o rojo', certeza: 'ocurre' };
  if (!vivas.length) return falta(base, suyas[0] || lista.find((i) => i.fuente === 'senamhi-rios'));
  const { altos, dice, rango } = porNivel(vivas);
  return dado(base, fmtNumber(altos), [`${altos ? `${dice}, ` : ''}de ${n(vivas.length, 'estación', 'estaciones')}`, mudas && `${n(mudas, 'dejó', 'dejaron')} de medir estando así`].filter(Boolean).join('; '), { ...vivas[0], datosHasta: vieja(vivas) }, { rango });
}

/** ¿Llegaron casi todos los distritos que dice el total? Si el documento pesa de más, el robot los recorta. */
const CASI = 0.95;
/** Los distritos en aviso o, si llegaron recortados, los departamentos. */
function distritosDe(lista) {
  const vivos = lista.filter(vivo), pais = dePais(vivos, 'quebradas-distritos'), distritos = vivos.filter((i) => i.familia === 'aviso-quebradas');
  if (pais && distritos.length >= CASI * pais.valor) return { son: distritos, que: 'distritos' };
  return { son: vivos.filter((i) => i.familia === 'quebradas-distritos' && i.ambito.nivel === 'departamento'), que: 'departamentos' };
}
function enQuebradas({ lista }) {
  const { son, que } = distritosDe(lista), pais = dePais(lista, 'quebradas-distritos');
  const base = { id: 'quebradas', que: `${que} con aviso naranja o rojo de posible huaico`, certeza: 'aviso' };
  if (!pais || !vivo(pais)) return falta(base, pais || lista[0]);
  const { altos, dice, rango } = porNivel(son);
  return dado(base, fmtNumber(altos), altos ? dice : 'ninguna zona', pais, { rango });
}

/** Lo que el MTC escribe cuando un huaico dañó una vía. Un derrumbe o una erosión no son un huaico. */
const POR_HUAICO = /\bhua[iy]cos?\b|activaci[oó]n de quebrada|flujos? de (?:lodo|detritos)/i;
const VIAS = ['tramo', 'via-limitada', 'via-demora'];
export const danadaPorHuaico = (i) => VIAS.includes(i.familia) && POR_HUAICO.test(i.nombre);
/** Ninguna institución lista los huaicos ocurridos. Lo que sí se sabe es qué vías nacionales dañaron. Es una muestra, no el total. */
function huaicosOcurridos({ lista }, filas) {
  const vias = filas.find((f) => f.id === 'transporte')?.lista || [], pais = dePais(vias, 'vias'), aMano = lista.filter((i) => i.clase === 'manual' && vivo(i) && i.rango !== 0).length;
  const base = { id: 'huaicos-vias', que: 'tramos de vía nacional dañados por huaico', certeza: 'ocurre' };
  if (!pais || !vivo(pais)) return falta(base, pais);
  return dado(base, fmtNumber(vias.filter((i) => vivo(i) && danadaPorHuaico(i)).length), aMano ? `y ${n(aMano, 'registrado', 'registrados')} a mano` : 'no hay lista oficial de huaicos', pais);
}

function enAgua({ lista }) {
  const i = dePais(lista, 'agua-cortes'), imprevistos = dePais(lista, 'agua-imprevistos');
  const base = { id: 'agua', que: 'cortes de agua en curso', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i || lista.find((x) => x.fuente === 'sunass-cortes'));
  return dado(base, fmtNumber(i.valor), imprevistos && vivo(imprevistos) ? `${n(imprevistos.valor, 'imprevisto', 'imprevistos')}` : 'no se sabe cuántos son imprevistos', i);
}

function enVias({ lista }) {
  const i = dePais(lista, 'vias'), base = { id: 'transporte', que: 'vías nacionales cerradas', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i);
  const con = lista.filter((x) => vivo(x) && ['via-limitada', 'via-demora'].includes(x.familia)).length;
  return dado(base, fmtNumber(i.valor), con ? `y ${fmtNumber(con)} con paso restringido` : 'del reporte del MTC', i);
}

function enDengue({ lista }) {
  const i = dePais(lista, 'dengue-se'), cambia = dePais(lista, 'dengue-cambio'), base = { id: 'dengue', que: 'casos de dengue en una semana', certeza: 'ocurre', boletin: true };
  if (!i || i.valor === null) return falta(base, i || lista.find((x) => x.fuente === 'cdc-dengue'));
  if (!vivo(i)) return viejo(base, fmtNumber(i.valor), i);
  return dado(base, fmtNumber(i.valor), cambia && vivo(cambia) && cambia.valor !== null ? frenteA(cambia.valor, 'la anterior') : semanaDe(i.nombre), i);
}

/** Las muertes por las lluvias se anotan a mano. Mientras nadie las anote, se dice que faltan: no hay otra cifra que las reemplace. */
function fallecidos(_f, filas) {
  const lista = filas.find((f) => f.id === 'impacto')?.lista || [], base = { id: 'impacto', que: 'fallecidos por las lluvias', certeza: 'ocurre' };
  const l = lista.filter((i) => i.valor !== null && vivo(i) && (i.familia === 'impacto-fallecidos' || (i.clase === 'manual' && /fallecid|muert/i.test(i.nombre))));
  const [i] = l.sort((a, b) => b.datosHasta.localeCompare(a.datosHasta));
  return i ? dado(base, fmtNumber(i.valor), i.institucion, i) : { ...falta(base, null), extra: 'el INDECI se anota a mano, y hoy nadie lo anotó' };
}

const NUMEROS = {
  enfermedades: [['enfermedades', (f) => cambioAnual('diarreas', f)], ['enfermedades', (f) => cambioAnual('respiratorias', f)]],
  inundacion: [['rios', enRios], ['lluvia', enLluvia]],
  huaicos: [['quebradas', huaicosOcurridos], ['quebradas', enQuebradas]],
  servicios: [['agua', enAgua], ['transporte', enVias]],
  salud: [['salud', enDengue], ['impacto', fallecidos]],
};

// --- Los cinco temas ---------------------------------------------------------------------------------------------------

/** El peor nivel de un tema y de quién es. El de un modelo o el del tablero no pasa por un nivel oficial. */
function peorDe(filas) {
  const [f] = [...filas].sort((a, b) => rangoDe(b) - rangoDe(a) || Boolean(a.propio) - Boolean(b.propio));
  return f && rangoDe(f) ? { rango: rangoDe(f), chip: f.chip, palabra: f.palabra, propio: Boolean(f.propio), modelo: Boolean(f.modelo) } : null;
}

const sinLeer = (f) => ['sin_dato', 'atrasado'].includes(f.chip);
/** Lo que se dice de un tema sin ningún nivel: «Sin aviso» solo si se leyó todo lo que puede darlo. */
function sinNivel(filas) {
  if (filas.some(sinLeer)) return { rango: null, chip: 'sin_dato', palabra: filas.every(sinLeer) ? 'Sin dato' : 'Incompleto' };
  if (filas.some((f) => f.chip === 'r0')) return { rango: 0, chip: 'r0', palabra: 'Sin aviso' };
  return { rango: null, chip: 'conteo', palabra: 'Sin escala' };
}

/** Los cinco temas con sus filas, su nivel y sus dos números. ``visibles``: las filas que la persona dejó, en su orden; el nivel y
 * los números salen siempre de ``todas``, para que quitar una fila no baje la alerta. */
export function cincoTemas(visibles, todas = visibles) {
  return TEMAS.map(({ id, titulo, filas, capas }) => {
    const suyas = todas.filter((f) => filas.includes(f.id));
    const numeros = NUMEROS[id].map(([de, cuenta]) => { const f = todas.find((x) => x.id === de); return { de, ...(f ? cuenta(f, todas) : falta({ id: de, que: titulo, certeza: 'ocurre' }, null)) }; });
    return { id, titulo, capas, filas: visibles.filter((f) => filas.includes(f.id)), nivel: peorDe(suyas) || sinNivel(suyas), numeros, falta: suyas.filter((f) => sinLeer(f) || f.falta).map((f) => f.titulo) };
  });
}

/** Lo que no es de ninguno de los cinco: el estado del ENFEN y cualquier fila nueva que esta página todavía no conoce. */
export const contexto = (filas) => filas.filter((f) => !temaDeFila(f.id));
