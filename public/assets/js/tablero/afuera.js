// Lo de afuera visto desde un lugar: qué indicadores tocan a una sede y qué nivel le dan.
//
// La vigencia se calcula aquí, con la hora de la consulta y el atraso máximo de cada fuente: «vigente» en el documento
// quiere decir vigente cuando se armó, y un robot detenido lo dejaría «vigente» para siempre.
import { esDeclaracion } from './declaraciones.js';
import { todaviaSube } from './cifras.js';
import { queEntran } from './entrada.js';
import { esNotaMtc } from './notas-mtc.js';
import { esEvento } from './reciente.js';
import { horasDesde, ms } from './tiempo.js';

/** Dimensiones cuyo nivel puede cerrar una agencia o su acceso. ENFEN es un estado del clima del país, no del lugar. */
export const FISICAS = ['lluvia', 'rios', 'quebradas', 'agua', 'transporte'];
/** Un río o una quebrada en rojo es de un lugar: el máximo de su departamento no dice nada de una sede en otro valle. */
const LOCALES = ['rios', 'quebradas'];
const RADIO_KM = 10;
const PREFIJO = { departamento: 2, provincia: 4, distrito: 6 };

/** Distancia en km sobre la esfera (haversine). */
export function distanciaKm(a, b) {
  const rad = Math.PI / 180;
  const h = Math.sin((b.lat - a.lat) * rad / 2) ** 2
    + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin((b.lon - a.lon) * rad / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

/** Un hecho sigue en curso mientras el robot lo siga listando: su plazo corre desde el documento, no desde el hecho. */
export const HORAS_SIN_ROBOT = 24;
function estadoAhora(i, fuente, ahora, generadoEn) {
  if (i.estado !== 'vigente') return i.estado;
  if (esEvento(i)) return horasDesde(generadoEn, ahora) <= HORAS_SIN_ROBOT ? 'vigente' : 'atrasado';
  return fuente && horasDesde(i.datosHasta, ahora) <= fuente.maxAtrasoHoras ? 'vigente' : 'atrasado';
}

function delRobot(i, fuentes, ahora, generadoEn) {
  const fuente = fuentes.get(i.fuente), familia = i.id.split(':')[0];
  const estado = estadoAhora({ ...i, familia }, fuente, ahora, generadoEn);
  const motivo = i.motivo || (estado === 'atrasado' ? 'No llegó un dato más nuevo' : null);
  return {
    ...i, estado, motivo, familia, rango: i.nivel ? i.nivel.rango : null,
    institucion: fuente ? fuente.institucion : i.fuente, producto: fuente ? fuente.producto : '',
    clase: fuente ? fuente.clase : 'reporte', enlace: i.enlace || (fuente ? fuente.url : null),
  };
}

/** Lo que solo tiene un hecho anotado por el equipo: lo dibuja anotados.js. */
const DE_ANOTADO = ['dimension', 'ambito', 'detalle', 'inicio', 'danos', 'fuenteClase', 'referencia', 'vigenteHasta'];
/** Un hecho registrado a mano (``registro_externo``) con la misma forma que un indicador del robot. Lo que ya terminó no tiene color: lo tuvo. */
function aMano(r, ahora) {
  const vivo = ms(r.vigenteHasta) >= ahora, terminado = r.situacion === 'termino', rango = terminado ? null : r.rango;
  return {
    id: r.id, familia: r.id, dimension: r.dimension, nombre: r.hecho, unidad: r.unidad || '', ambito: r.ambito,
    valor: r.valor, denominador: null, anterior: null, rango, datosHasta: r.corte, enlace: r.enlace,
    nivel: rango === null ? null : { rango, texto: 'Nivel registrado a mano' }, institucion: r.fuente,
    producto: 'Registro manual', clase: 'manual', estado: vivo ? 'vigente' : 'atrasado', motivo: vivo ? null : 'Venció el registro manual',
    terminado, porConfirmar: r.confirmacion === 'por_confirmar', temaElegido: r.situacion !== undefined, anotado: Object.fromEntries(DE_ANOTADO.map((k) => [k, r[k] ?? null])),
  };
}

/** ¿Lo interno es inventado y lo de afuera no? Sin nada de afuera, también: un hecho inventado no llena ese hueco. */
export const soloInternoDeEjemplo = ({ externo, interno }) => Boolean(interno?.demo && !externo?.demo);

/** Lo interno que puede entrar, ordenar o contar entre lo de afuera: lo inventado, no. */
export const internoQueCuenta = (docs) => (soloInternoDeEjemplo(docs) ? null : docs.interno);

/** Los documentos sin lo interno inventado. Donde el servidor ya manda los indicadores de verdad, lo de ejemplo no se dibuja al lado: queda vacío, y cada parte
 * dice que no tiene datos. Si lo de afuera también es de ejemplo, la página entera es una muestra y se queda como está. */
export const sinInventado = (docs) => (docs.indicadores && soloInternoDeEjemplo(docs) ? { ...docs, interno: { ...docs.interno, demo: false, registros: [], faltantes: [] } } : docs);

/** Lo que anotó el equipo: lo de verdad (``hechos``) y lo de ejemplo, que viene con lo interno. Nunca los dos: entre avisos de ejemplo no va un hecho de
 * verdad, ni al revés. Si lo oficial no llegó, lo anotado de verdad queda: es cuando más falta hace. */
export function anotados(docs) {
  const verdad = docs.externo?.demo ? [] : docs.hechos?.hechos || [];
  return [...(internoQueCuenta(docs)?.registros || []).filter((r) => r.tipo === 'registro_externo'), ...verdad];
}

/** El cambio de una semana a otra, y la semana que mira. Mientras a esa semana le lleguen casos, el cambio dice que bajó lo que todavía sube: el 29 de
 * diciembre de 2026, leptospirosis salía −23 % junto a un rojo. La fila queda y dice por qué no da la cifra (``cifra``, en cifras.js). */
const DE_SEMANA = { 'dengue-cambio': 'dengue-se', 'leptospirosis-se-cambio': 'leptospirosis-se' };
function sinCompletar(lista) {
  const semana = new Map(lista.filter((i) => Object.values(DE_SEMANA).includes(i.familia)).map((i) => [`${i.familia}:${i.ambito.codigo}`, i]));
  const suya = (i) => semana.get(`${DE_SEMANA[i.familia]}:${i.ambito.codigo}`) || semana.get(`${DE_SEMANA[i.familia]}:PE`);
  return lista.map((i) => { const de = DE_SEMANA[i.familia] && suya(i); return de && todaviaSube(de.nombre, de.datosHasta) ? { ...i, porCompletar: true } : i; });
}

/** Todos los indicadores, del robot y a mano, con su vigencia a la hora ``ahora``. Lo que dijo una autoridad no es un indicador: sale por
 * ``declaracionesDe`` y, si es una nota del MTC sobre un tramo cerrado, por ``notasMtcDe``. */
export function indicadores(docs, ahora) {
  const { externo } = docs;
  const fuentes = new Map((externo?.fuentes || []).map((f) => [f.id, f]));
  return sinCompletar([...(externo ? queEntran(externo) : []).filter((i) => !esDeclaracion(i) && !esNotaMtc(i)).map((i) => delRobot(i, fuentes, ahora, externo.generadoEn)), ...anotados(docs).map((r) => aMano(r, ahora))]);
}

// --- Qué toca a una sede ------------------------------------------------------------------------------------------

/** Qué tan fino es el dato para esta sede: 6 distrito, 4 provincia, 2 departamento; 7 estación propia o cercana;
 * 0 si no la toca (otro lugar, una cuenca o todo el país). */
function cercania(i, sede, estaciones, radio, amplio) {
  const { nivel, codigo } = i.ambito;
  const n = PREFIJO[nivel];
  if (n) return codigo === sede.ubigeo.slice(0, n) && (n > 2 || amplio || !LOCALES.includes(i.dimension)) ? n : 0;
  return ['estacion', 'punto'].includes(nivel) ? aEstacion(codigo, sede, estaciones, radio) : 0;
}

function aEstacion(codigo, sede, estaciones, radio) {
  if (sede.umbralRio?.estacion === codigo) return 7;
  const lugar = estaciones[codigo];
  return lugar && distanciaKm(sede, { lat: lugar[0], lon: lugar[1] }) <= radio ? 7 : 0;
}

/** De cada familia queda lo más fino que toque a la sede: el aviso de la provincia manda sobre el máximo del
 * departamento. Las estaciones cercanas quedan todas. ``amplio`` admite también ríos y quebradas de todo el departamento. */
export function tocan(sede, lista, { estaciones = {}, radio = RADIO_KM, amplio = false } = {}) {
  const mejor = new Map();
  const conPeso = lista.map((i) => ({ i, peso: cercania(i, sede, estaciones, radio, amplio) })).filter((x) => x.peso);
  for (const { i, peso } of conPeso) mejor.set(i.familia, Math.max(mejor.get(i.familia) || 0, peso));
  return conPeso.filter(({ i, peso }) => peso === mejor.get(i.familia)).map(({ i }) => i);
}

/** Del mismo punto y en la misma unidad, pero no es lo que lleva el río ahora: el máximo del día pasado y lo que entró a la represa. */
const OTRO_CAUDAL = ['caudal-maximo', 'caudal-entrada'];

/** ¿Es el caudal que se compara con el umbral acordado para la sede? Solo si alguien lo confirmó. */
const delAcuerdo = ({ umbralRio: u }, i) => Boolean(u?.confirmadoPor) && i.ambito.codigo === u.estacion && i.unidad === u.unidad && !OTRO_CAUDAL.includes(i.familia);

/** El umbral de caudal acordado para la sede: es un cálculo propio y así se rotula. */
function porCaudal(sede, i) {
  if (!delAcuerdo(sede, i) || i.valor === null) return i;
  const u = sede.umbralRio;
  const propio = i.valor >= u.caudalDesborde ? 3 : i.valor >= u.caudalAlerta ? 2 : 0;
  if (propio <= (i.rango ?? -1)) return i;
  return { ...i, rango: propio, nivel: { rango: propio, texto: `${propio ? 'Sobre' : 'Bajo'} el umbral de la sede (cálculo propio)` } };
}

/** Un aviso que llegó a su término no es una fuente que calla: se dice que venció. El motivo lo pone el robot. */
export const termino = (i) => /ya venció$/.test(i.motivo || '');

/** El informe del PECHP da el caudal de los ríos sin ningún umbral: si falta, no falta un nivel, salvo a la sede que acordó uno. */
const SIN_UMBRAL = 'pechp-chira-piura';

/** Fuentes que normalmente dan nivel: si una de estas falta, un nivel bajo de las demás no alcanza para decir nada. Lo
 * escrito a mano que venció no falta: tenía su propio término. */
export const daNivel = (i) => i.clase !== 'manual' && (i.clase === 'aviso' || (i.dimension === 'rios' && i.fuente !== SIN_UMBRAL));

/** Si no se pudo leer ningún aviso de quebradas, no se sabe en qué distritos rige: le falta a toda sede, no solo a las del aviso
 * anterior. El 24-12-2026 había uno nuevo sin leer, y 19 de 92 capitales de provincia salían «Sin aviso». */
const sinQuebradas = (lista) => lista.filter((i) => i.familia === 'quebradas-distritos' && i.ambito.codigo === 'PE' && i.estado === 'sin_dato')
  .map((i) => ({ ...i, nombre: 'Aviso de quebradas' }));

/** Primero lo que calla y no se sabe por qué; después lo que se sabe que venció. */
const queFalta = (a, b) => termino(a) - termino(b) || (b.rango ?? -1) - (a.rango ?? -1);

/** Lo de afuera para una sede: el indicador más alto y, si falta alguno de los que dan nivel, el que estaba más alto. Un
 * modelo no enciende nada. */
export function afueraDe(sede, lista, opciones) {
  const suyos = tocan(sede, lista.filter((i) => FISICAS.includes(i.dimension) && i.clase !== 'modelo'), opciones).map((i) => porCaudal(sede, i));
  const vivos = suyos.filter((i) => i.estado === 'vigente' && i.rango !== null).sort((a, b) => b.rango - a.rango);
  const [falta = null] = [...suyos.filter((i) => i.estado !== 'vigente' && (daNivel(i) || delAcuerdo(sede, i))), ...sinQuebradas(lista)].sort(queFalta);
  return { peor: vivos[0] || null, falta };
}

/** El rango que se puede afirmar: el más alto si ya alcanza ``decide``; si no, y falta una fuente que da nivel, no se sabe. */
export function rangoPara({ peor, falta }, decide) {
  if (!peor) return null;
  return peor.rango >= decide || !falta ? peor.rango : null;
}
