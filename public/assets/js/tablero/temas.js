// Los cinco temas de «Frente externo» y sus números grandes. Agrupa las filas de modelo1.js, que siguen siendo el modelo: aquí no se
// calcula ningún nivel. Funciones puras, sin HTML.
//
// Cada dato va en un solo tema. «Enfermedades» abre con dengue y leptospirosis, cada una con sus casos de
// la semana y sus fallecidos del año, como lo pidió el dueño. En «Sistema sanitario» va lo que dice si alcanza la atención.
import { fmtNumber } from '../lib/format.js';
import { aHoyDe, deSalud, loQueVa, porQueNoSuma, anioDe, muertesAHoy, parteDelAnio, semanaCorta, tiposDe } from './a-hoy.js';
import { explicaOcupacion, losMasLlenos } from './camas-ocupadas.js';
import { camasOcupadas, cifra, deCamas, frenteA, leFaltan, mismoDia, ocupadas, rangoAntes, semanaDe, sinSubir, todaviaSube } from './cifras.js';
import { colorDe } from './color-tema.js';
import { deptosSinLluvia, rangoDe } from './modelo1.js';
import { diaLima, fechaCorta, rangoDeDias } from './tiempo.js';

/** ``filas``: los temas de detalle que lleva cada uno; ``capas``: las suyas en el mapa; ``corto``: su nombre donde no cabe el
 * entero. */
export const TEMAS = [
  { id: 'enfermedades', titulo: 'Enfermedades', corto: 'Enfermedades', filas: ['enfermedades', 'salud'], capas: ['dengue', 'dengue-pico', 'leptospirosis', 'muertes', 'respiratorias', 'diarreas'] },
  { id: 'inundacion', titulo: 'Inundación pluvial', corto: 'Inundación', filas: ['lluvia', 'rios', 'impacto'], capas: ['lluvia-gente', 'lluvia', 'lluvia-medida', 'rios'] },
  { id: 'huaicos', titulo: 'Movimiento en masa (huaicos)', corto: 'Huaicos', filas: ['quebradas', 'lagunas'], capas: ['quebradas-gente', 'quebradas', 'lagunas'] },
  { id: 'servicios', titulo: 'Servicios esenciales', corto: 'Servicios', filas: ['agua', 'luz', 'transporte', 'combustible', 'alimentos', 'social'], capas: ['agua-gente', 'agua', 'luz', 'transporte', 'combustible'] },
  { id: 'sanitario', titulo: 'Sistema sanitario', corto: 'Sanitario', filas: ['medicinas'], capas: ['camas', 'uviclin', 'uci', 'medicinas'] },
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
export const CERTEZA = { ocurre: '', aviso: 'Proy.', modelo: 'Proy.' };

/** Un número que no se puede dar: qué falta. Nunca un cero. */
/** Lo que falló va corto en la tarjeta y entero en ``motivo``: «no respondió (omitido: se agotó el tiempo…)» llenaba tres renglones. */
const corto = (x) => x.split(/ \(|: hay |; /)[0];
const falta = (base, i) => { const motivo = i?.motivo || 'No llegó su fuente'; return { ...base, grande: 's/d', hay: false, extra: corto(motivo), motivo, rango: null, hora: i?.datosHasta || null }; };
/** Lo último de un boletín que se atrasó. Se da con su fecha y su trama: a diferencia de un aviso, una cifra semanal sigue sirviendo. */
const viejo = (base, grande, i) => ({ ...base, ...(base.linea && { breve: `(${i.datosHasta ? `atrasado, ${fechaCorta(diaLima(Date.parse(i.datosHasta)))}` : 'dato atrasado'})` }), grande, hay: true, viejo: true, extra: i.motivo || 'Dato atrasado', rango: null, hora: i.datosHasta, quien: i.institucion });
const dado = (base, grande, extra, i, mas = {}) => ({ ...base, grande, hay: true, extra, rango: null, hora: i.datosHasta, quien: i.institucion, ...mas });

/** Siempre cuenta lo mismo, naranja y rojo juntos, y dice cuántos son rojos: si contara solo el peor nivel del día, bajar de
 * rojo a naranja se leería como que hay más. */
function porNivel(lista) {
  const altos = lista.filter((i) => i.rango >= 2), rojos = altos.filter((i) => i.rango === 3).length;
  return { altos: altos.length, rojos, rango: rojos ? 3 : altos.length ? 2 : 0, dice: [rojos && `${fmtNumber(rojos)} en rojo`, altos.length > rojos && `${fmtNumber(altos.length - rojos)} en naranja`].filter(Boolean).join(', ') };
}

/** En la tarjeta «naranja o rojo» sobra si el renglón de abajo ya dice cuántos de cada uno. Con cero no: puede haber avisos amarillos. */
const enCorto = ({ que }, altos, largo) => (altos ? { corto: que.replace(' naranja o rojo', ''), largo } : {});

/** ¿Llegaron casi todos los lugares que se comparan? Con menos, la diferencia puede ser de quién informó y no de lo que pasó. */
const CASI = 0.95;
/** Lo que cambió una cifra frente al corte de la mañana anterior. ``subirEsPeor``: las camas libres son lo único que mejora al subir. */
export const desdeAntes = (i, subirEsPeor = true) => (deCamas(i) ? mismoDia(i, subirEsPeor) : i.anterior ? { delta: i.valor - i.anterior.valor, i, subirEsPeor } : null);
/** Lo mismo para una cuenta de lugares en naranja o rojo: los mismos lugares, antes y ahora. */
function cuentaAntes(lista) {
  const con = lista.map((i) => ({ i, antes: rangoAntes(i) })).filter((x) => x.antes !== null);
  if (!con.length || con.length < CASI * lista.length) return null;
  const altos = (de) => con.filter((x) => de(x) >= 2).length;
  const antes = altos((x) => x.antes);
  return { delta: altos((x) => x.i.rango) - antes, antes, i: con[0].i, subirEsPeor: true };
}

/** Lo mismo en pocas palabras, para el televisor. */
const DE_LEJOS = { diarreas: 'diarrea', respiratorias: 'respiratorias, menores de 5', neumonias: 'neumonía', rios: 'estaciones de río', 'huaicos-vias': 'vías dañadas', agua: 'cortes de agua', transporte: 'vías cerradas', dengue: 'dengue', leptospirosis: 'leptospirosis', camas: 'camas ocupadas', uviclin: 'libres para dengue', 'camas-dengue': 'camas con dengue', medicinas: 'sitios con falta de medicinas' };
/** Un aviso se cuenta en provincias o en distritos y, si no llegan, en departamentos: la palabra es la de hoy. */
export const deLejos = ({ id, que, lejos }) => lejos || (['lluvia', 'quebradas'].includes(id) ? `${que.split(' ')[0]} con aviso` : DE_LEJOS[id] || que);
const masAlto = (l) => Math.max(-1, ...l.map((i) => i.rango ?? -1));
/** Las provincias o, si no llegaron o su departamento dice algo peor que todas ellas, los departamentos: con la lista cortada, la tarjeta decía «0» y el tema estaba en rojo. */
function dondeLlueve(vivos) {
  const de = (nivel) => vivos.filter((i) => i.ambito.nivel === nivel), provincias = de('provincia'), deptos = de('departamento');
  return provincias.length && masAlto(provincias) >= masAlto(deptos) ? provincias : deptos.length ? deptos : provincias;
}
/** Provincias con aviso de lluvia. Sin provincias, los departamentos: es lo que llega cuando no hay ningún aviso. */
function enLluvia({ lista }) {
  const suyos = lista.filter((i) => i.familia === 'aviso-lluvia'), vivos = suyos.filter(vivo);
  const son = dondeLlueve(vivos), calladas = suyos.length > vivos.length || deptosSinLluvia(lista) > 0;
  const base = { id: 'lluvia', que: `${son[0]?.ambito.nivel === 'departamento' ? 'departamentos' : 'provincias'} con aviso de lluvia naranja o rojo`, certeza: 'aviso', leido: true };
  if (!son.length) return falta(base, suyos[0] || lista.find((i) => i.fuente === 'senamhi-avisos'));
  const { altos, dice, rango } = porNivel(son);
  return dado(base, fmtNumber(altos), altos ? dice : calladas ? 'ninguna de las que llegaron' : 'ninguna zona', son[0], { rango, cambio: cuentaAntes(son), ...enCorto(base, altos, dice) });
}

/** Una estación que calló estando alta no baja la cuenta sin decirlo: una crecida es justo lo que las deja mudas. */
function enRios({ lista }) {
  const suyas = lista.filter((i) => i.familia === 'rio-estacion'), vivas = suyas.filter(vivo), mudas = suyas.filter((i) => !vivo(i) && i.rango >= 2).length;
  const base = { id: 'rios', que: 'estaciones de río en naranja o rojo', certeza: 'ocurre' };
  if (!vivas.length) return falta(base, suyas[0] || lista.find((i) => i.fuente === 'senamhi-rios'));
  const { altos, dice, rango } = porNivel(vivas);
  const con = (de) => juntos(`${altos ? `${dice}, ` : ''}de ${de}`, mudas && `${n(mudas, 'dejó', 'dejaron')} de medir estando así`);
  return dado(base, fmtNumber(altos), con(fmtNumber(vivas.length)), { ...vivas[0], datosHasta: vieja(vivas) }, { rango, largo: con(n(vivas.length, 'estación', 'estaciones')), cambio: cuentaAntes(vivas) });
}

/** Los distritos en aviso o, si llegaron recortados porque el documento pesaba de más, los departamentos. */
export function distritosDe(lista) {
  const vivos = lista.filter(vivo), pais = dePais(vivos, 'quebradas-distritos'), distritos = vivos.filter((i) => i.familia === 'aviso-quebradas');
  if (pais && distritos.length >= CASI * pais.valor) return { son: distritos, que: 'distritos' };
  return { son: vivos.filter((i) => i.familia === 'quebradas-distritos' && i.ambito.nivel === 'departamento'), que: 'departamentos' };
}
/** Un distrito que ayer tenía aviso y hoy no, ya no llega: no se sabe si estaba en naranja. Solo se compara si no falta ninguno. */
function quebradasAntes(pais, son) {
  if (!pais.anterior || son.some((i) => i.familia !== 'aviso-quebradas') || son.filter((i) => i.anterior).length !== pais.anterior.valor) return null;
  const antes = son.filter((i) => rangoAntes(i) >= 2).length;
  return { delta: porNivel(son).altos - antes, antes, i: pais, subirEsPeor: true };
}
function enQuebradas({ lista }) {
  const { son, que } = distritosDe(lista), pais = dePais(lista, 'quebradas-distritos');
  const base = { id: 'quebradas', que: `${que} con aviso de huaico naranja o rojo`, certeza: 'aviso' };
  if (!pais || !vivo(pais)) return falta(base, pais || lista[0]);
  // Hay distritos en aviso y no llegó en qué nivel están todos: ni cero ni «ninguna». El rojo que sí se conoce sigue a la vista.
  if (!son.length && pais.valor > 0) return { ...falta(base, { ...pais, motivo: 'Falta el nivel de cada distrito' }), rango: porNivel(lista.filter((i) => i.familia === 'aviso-quebradas' && vivo(i))).rango || null };
  const { altos, dice, rango } = porNivel(son);
  return dado(base, fmtNumber(altos), altos ? dice : 'ninguna zona', pais, { rango, cambio: quebradasAntes(pais, son), ...enCorto(base, altos, dice) });
}

/** Lo que el MTC escribe cuando un huaico dañó una vía. Un derrumbe o una erosión no son un huaico. */
const POR_HUAICO = /\bhua[iy]cos?\b|activaci[oó]n de quebrada|flujos? de (?:lodo|detritos)/i;
const VIAS = ['tramo', 'via-limitada', 'via-demora'];
export const danadaPorHuaico = (i) => VIAS.includes(i.familia) && POR_HUAICO.test(i.nombre);
/** Ninguna institución lista los huaicos ocurridos. Lo que sí se sabe es qué vías nacionales dañaron. Es una muestra, no el total. */
/** ¿Llegó la lista de tramos que resume el total del MTC? Trae todos los cerrados; si falta alguno, no se sabe cuáles dañó un huaico. */
const faltanTramos = (vias, pais) => vias.filter((i) => i.familia === 'tramo' && vivo(i)).length < pais.valor || (pais.denominador > 0 && !vias.some((i) => VIAS.includes(i.familia) && vivo(i)));
/** [en la tarjeta, al pasar]: los que además están en «tramos de vía cerrados». Sin decirlo se suman dos veces. */
function yaCerrados(vias) {
  const k = vias.filter((i) => i.familia === 'tramo' && vivo(i) && danadaPorHuaico(i)).length;
  return k ? [n(k, 'cerrado', 'cerrados'), `${fmtNumber(k)} también ${k === 1 ? 'cuenta' : 'cuentan'} en «tramos de vía cerrados»`] : ['', ''];
}
function huaicosOcurridos({ lista }, filas) {
  const vias = filas.find((f) => f.id === 'transporte')?.lista || [], pais = dePais(vias, 'vias'), aMano = lista.filter((i) => i.clase === 'manual' && vivo(i) && !i.porConfirmar && i.rango !== 0).length;
  const base = { id: 'huaicos-vias', que: 'tramos dañados por huaico', certeza: 'ocurre' };
  if (!pais || !vivo(pais)) return falta(base, pais);
  const son = vias.filter((i) => vivo(i) && danadaPorHuaico(i)).length, parte = faltanTramos(vias, pais);
  if (parte && !son) return falta(base, { ...pais, motivo: 'No llegó la lista de tramos' });
  if (parte) Object.assign(base, { que: 'tramos dañados por huaico, al menos', lejos: 'vías dañadas, al menos' });
  const [corto, repetidos] = yaCerrados(vias), mano = aMano > 0 && `${n(aMano, 'registrado', 'registrados')} a mano`;
  return dado(base, fmtNumber(son), juntos(corto, mano), pais, { turno: true, largo: juntos('de esta semana o aún cerrados', repetidos, mano) });
}

/** «en 6 departamentos»: un total sin decir en cuántos lugares no se puede situar. */
const enCuantos = (lista, familia) => { const k = lista.filter((i) => i.familia === familia && i.ambito.nivel === 'departamento' && vivo(i) && i.valor > 0).length; return k ? `en ${fmtNumber(k)} dep.` : ''; };
const juntos = (...x) => x.filter(Boolean).join('; ');

/** Los departamentos cuya empresa dejó de anotar: [{nombre, motivo}]. Sin nombrarlos, el total parece de todo el país. */
const callados = (lista) => lista.filter((i) => i.familia === 'agua-cortes' && i.ambito.nivel === 'departamento' && !vivo(i) && / no anota/.test(i.motivo || ''))
  .map((i) => ({ nombre: i.ambito.nombre, motivo: i.motivo.split(':')[0] }));
/** «Piura, Tacna y Tumbes». */
const enLista = (son) => (son.length < 2 ? son.join('') : `${son.slice(0, -1).join(', ')} ${/^I/.test(son.at(-1)) ? 'e' : 'y'} ${son.at(-1)}`);
/** Hasta dos lugares caben por su nombre; de ahí, cuántos son. */
const lugares = (son) => (son.length > 2 ? `${fmtNumber(son.length)} dep.` : enLista(son));
/** Dónde hay notas oficiales sobre el agua. Solo se buscan donde la empresa calla (``ext_agua_notas.py``), y no dicen cuántos cortes son. */
const conNotas = (lista) => [...new Set(lista.filter((i) => i.familia === 'agua-nota' && vivo(i)).map((i) => i.ambito.nombre))];
/** Lo que el total no cuenta: quién no anota y dónde lo dice una nota. */
function sinContar(lista) {
  const sin = callados(lista), notas = conNotas(lista), hay = sin.some((x) => notas.includes(x.nombre)) ? ' (hay notas oficiales)' : '';
  return { corto: sin.length ? `sin dato de ${lugares(sin.map((x) => x.nombre))}${hay}` : '', largo: juntos(...sin.map((x) => `${x.nombre}: ${x.motivo}`), notas.length ? `notas oficiales sobre el agua en ${enLista(notas)}` : '') };
}
function enAgua({ lista }) {
  const i = dePais(lista, 'agua-cortes'), imprevistos = dePais(lista, 'agua-imprevistos');
  const base = { id: 'agua', que: 'cortes de agua', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i || lista.find((x) => x.fuente === 'sunass-cortes'));
  const que = juntos(enCuantos(lista, 'agua-cortes'), imprevistos && vivo(imprevistos) ? n(imprevistos.valor, 'imprevisto', 'imprevistos') : ''), aparte = sinContar(lista);
  return dado(base, fmtNumber(i.valor), que, i, { largo: aparte.largo && juntos(que, aparte.largo), cambio: desdeAntes(i), aparte });
}

const TARDE = 'las empresas registran tarde: puede haber más';
/** Una copia se llama copia; un dato que solo venció dice su motivo. */
const porQueNoEsDeHoy = (motivo) => (/^Copia/.test(motivo) ? 'es una copia' : corto(motivo || 'Dato atrasado'));
/** Cuenta también los de días anteriores que siguen sin volver: con cero cortes nuevos, igual se dicen. */
const sinRetorno = (abiertos) => (abiertos?.valor ? `en total, ${fmtNumber(abiertos.valor)} aún sin retorno` : '');
/** Las empresas registran tarde: cero es «ninguno registrado», y no que no hubo. Los de una copia van como atrasados, con su hora. */
function enLuz({ lista }) {
  const i = dePais(lista, 'luz-cortes'), abiertos = dePais(lista, 'luz-abiertos');
  const base = { id: 'luz', que: 'cortes de luz en 24 horas', lejos: 'cortes de luz', corto: 'cortes de luz en 24 h', certeza: 'ocurre' };
  if (!lista.length) return null; // un documento de antes de esta fuente no la nombra
  if (!i || i.valor === null) return falta(base, i || lista[0]);
  const cifra = fmtNumber(i.valor);
  if (!vivo(i)) return { ...viejo(base, cifra, i), extra: porQueNoEsDeHoy(i.motivo), largo: i.motivo, conDetalle: true };
  const abiertosDice = sinRetorno(abiertos), corto = i.valor ? `${base.corto}, al menos` : 'cortes de luz registrados en 24 h';
  return dado({ ...base, corto }, cifra, abiertosDice || (i.valor ? '' : 'las empresas registran tarde'), i, { largo: [abiertosDice, TARDE].filter(Boolean).join('; '), conDetalle: true, cambio: desdeAntes(i) });
}

function enVias({ lista }) {
  const i = dePais(lista, 'vias'), base = { id: 'transporte', que: 'tramos de vía cerrados', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i);
  const con = (i.denominador ?? 0) - i.valor; // el total del reporte: una por una solo llegan las restringidas de la última semana
  return dado(base, fmtNumber(i.valor), enCuantos(lista, 'vias'), i, { turno: true, largo: juntos('de la red nacional', enCuantos(lista, 'vias'), con > 0 && n(con, 'restringido', 'restringidos')), cambio: desdeAntes(i) });
}

/** De qué familia salen los fallecidos de cada enfermedad. En las respiratorias, el CDC cuenta los de neumonía. */
const MUERTES = { dengue: ['dengue-muertes', 'fallecidos'], leptospirosis: ['leptospirosis-muertes', 'fallecidos'], neumonias: ['neumonias-muertes', 'fallecidos'], respiratorias: ['neumonias-5-muertes', 'fallecidos', 'neumonía '], diarreas: ['diarreas-muertes', 'fallecidos'] };
/** «en 2026»: el año que dice el boletín, y no el de su fecha, porque la semana 52 de 2026 termina el 2 de enero. Si no dice año, va hasta cuándo
 * cuenta, sin atribuirle uno. */
function delAnioDe({ nombre, datosHasta }) {
  const anio = /\bde (20\d\d), hasta\b/.exec(nombre)?.[1];
  if (anio) return `en ${anio}`;
  return datosHasta ? `hasta el ${fechaCorta(diaLima(Date.parse(datosHasta)))}` : 'en el año';
}
/** Los fallecidos de una enfermedad en lo que va del año, y cuántos siguen en estudio. No se suman con los de otra: cada una se confirma
 * a su manera. */
function fallecidosDe(lista, id) {
  const [familia, dice, por = ''] = MUERTES[id], i = dePais(lista, familia), firmes = dePais(lista, `${familia}-confirmadas`);
  if (!i || i.valor === null) return { grande: 's/d', texto: dice, anio: '', resto: '', hora: null };
  const resto = firmes && firmes.valor !== null && firmes.datosHasta === i.datosHasta ? i.valor - firmes.valor : 0; // de cortes distintos, la resta no es nada
  return { grande: fmtNumber(i.valor), texto: dice, anio: `${por && 'por '}${por}${delAnioDe(i)}`, resto: resto > 0 ? `${fmtNumber(resto)} por confirmar` : /investigan/.test(i.nombre) ? 'incluye los que se investigan' : '', hora: i.datosHasta };
}
/** Sin la semana, lo acumulado del año: dice menos, pero no es un hueco. */
function delAnio(base, id, lista) {
  const i = dePais(lista, `${id}-casos`);
  if (!i || i.valor === null) return null;
  const [grande, de] = enMillones(i.valor), va = { ...base, que: `${de}${CASOS[id]} ${delAnioDe(i)}`, lejos: `${de.replace(' de ', ', ')}${DE_LEJOS[id]} ${delAnioDe(i)}` };
  return { ...(vivo(i) ? dado(va, grande, '', i) : viejo(va, grande, i)), extra: 'acumulado' };
}
/** [cifra, lo que va delante de qué se cuenta]. Siete cifras no caben en la tarjeta: «1,4» y «millones de episodios». */
const enMillones = (v) => (v < 1e6 ? [fmtNumber(v), ''] : [fmtNumber(v / 1e6, 1), 'millones de ']);
/** «casos» o, en las diarreas, «episodios»: una persona puede tener varios en el año. */
const CASOS = { dengue: 'casos de dengue', leptospirosis: 'casos de leptospirosis', diarreas: 'episodios de diarrea', neumonias: 'casos de neumonía', respiratorias: 'infecciones respiratorias en menores de 5' };
const frenteALaAnterior = (v) => (v === 0 ? 'sin cambio' : `${v > 0 ? 'subió' : 'bajó'} ${fmtNumber(Math.abs(v))} %`);
/** El cambio de una semana a la otra. En el dengue se llama distinto; en las demás, «…-cambio» es contra el año pasado y no sirve aquí. */
const DE_SEMANA = { dengue: 'dengue-cambio' };
function cambioDe(lista, id) { const i = dePais(lista, DE_SEMANA[id] || `${id}-se-cambio`); return i && vivo(i) ? i.valor : null; }
const frenteAlPico = (valor, pico, sube) => (pico?.valor ? `equivale ${sube ? 'al menos ' : ''}al ${sinSubir(valor / pico.valor * 100, 0)} % de la peor semana de 2023 a 2025` : '');
/** Las que se notifican caso por caso, y cuya última semana sigue creciendo cuando ya terminó. Mientras crece no se compara con la anterior,
 * que ya está completa: en diciembre de 2026 daba «sin cambio» con una semana que subió 39 % en cinco días. */
const CASO_POR_CASO = ['dengue', 'leptospirosis'];
const SUBE = 'puede subir';
/** El cambio en %, ``SUBE`` si la semana se está completando (en las demás enfermedades lo dice su historia, ``incompletos``: la misma semana que el color no cuenta), o ``null`` si no se sabe. */
const cambioDeSemana = (lista, id, i) => (i.serie?.incompletos > 0 || (CASO_POR_CASO.includes(id) && todaviaSube(i.nombre, i.datosHasta)) ? SUBE : cambioDe(lista, id));
/** «al 14 nov»: hasta qué día llega un número atrasado. La sala lo dice al pie del tema, porque ahí el renglón con la semana no se ve. */
const hastaCuando = (semana, i) => /\bal .+$/.exec(semana)?.[0] || `al ${fechaCorta(diaLima(Date.parse(i.datosHasta)))}`;
/** El número pasa de la suma a una sola semana: sin decirlo, parecería que los casos cayeron. */
const sinElTotal = (x, falta) => (falta ? { ...x, sinTotal: true, extra: juntos(x.extra, 'sin total desde nov'), largo: juntos(x.largo, `no se da el total desde noviembre. ${falta}`) } : x);
/** El dengue tiene al lado otro número igual de grande con lo del año: este dice desde cuándo cuenta, y sus fallecidos son los de los mismos días. */
export const DENGUE_DESDE_NOV = { corto: 'casos de dengue', lejos: 'dengue desde nov' };
const muertesDesdeNov = (fallecidos, id, lista) => { const van = muertesAHoy(id, lista); return van ? { ...fallecidos, grande: fmtNumber(van.valor), anio: 'desde nov', resto: 'incluye los que se investigan', hora: van.hora, deSusDias: true } : fallecidos; };
const desdeNoviembre = (x, id, lista) => (id === 'dengue' ? { ...DENGUE_DESDE_NOV, conCorte: true, parteDe: parteDelAnio(id, lista), fallecidos: muertesDesdeNov(x.fallecidos, id, lista) } : {});
/** Lo que va hasta hoy en grande y la última semana completa debajo: con la semana sola, la tarjeta iba siempre una atrás. Sin flecha: junto a una suma, que solo sube, la de la semana diría que baja. */
function conLoDeHoy(x, id, i, lista) {
  const hoy = x.deSemana && aHoyDe(id, lista);
  if (!hoy) return sinElTotal(x, x.deSemana && porQueNoSuma(id, lista));
  const van = `${x.largo.includes(SUBE) ? 'van ' : ''}${fmtNumber(i.valor)}`;
  return { ...x, grande: fmtNumber(hoy.valor), extra: '', cambio: null, suma: hoy, tipos: tiposDe(id, lista, hoy.valor), ...desdeNoviembre(x, id, lista), desdeNov: loQueVa(hoy, hoy.sube), hora: hoy.hora, enSemana: `${semanaCorta(i.nombre)}: ${van}`, largo: juntos(rangoDeDias(hoy), hoy.sube && SUBE, `${van} ${x.largo}`) };
}
/** Los infectados desde noviembre, los de la última semana cerrada y los fallecidos del año. */
const semanal = (id) => (_, filas) => {
  const lista = deSalud(filas), i = dePais(lista, `${id}-se`), base = { id, que: CASOS[id], certeza: 'ocurre', boletin: true, fallecidos: fallecidosDe(lista, id) };
  if (!i || i.valor === null) return delAnio(base, id, lista) || falta(base, i || lista.find((x) => x.fuente === `cdc-${id}`));
  // El boletín llega hasta una semana que todavía se completa, y los casos son de la anterior: sus días van en vez de la fecha del boletín.
  const semana = semanaDe(i.nombre), deSemana = Boolean(semana);
  if (!vivo(i)) return { ...viejo(base, fmtNumber(i.valor), i), extra: juntos(semana, i.motivo), deSemana, hasta: hastaCuando(semana, i) };
  const v = cambioDeSemana(lista, id, i), hubo = typeof v === 'number', pico = frenteAlPico(i.valor, dePais(lista, `${id}-pico`), v === SUBE);
  const x = dado(base, fmtNumber(i.valor), juntos(semana, hubo ? frenteALaAnterior(v) : CASO_POR_CASO.includes(id) ? v : ''), i, { deSemana, cambio: hubo ? { delta: v, unidad: ' %', frente: 'la semana anterior', subirEsPeor: true } : null, largo: juntos(semana, hubo ? frenteA(v, 'la semana anterior') : v, pico) });
  return conLoDeHoy(x, id, i, lista);
};

/** Los casos de dengue de todo el año, como los pone arriba la sala del CDC. Lo de noviembre es una parte: se dice en su ventana, para que nadie los sume. */
function dengueDelAnio(_, filas) {
  const lista = deSalud(filas), i = dePais(lista, 'dengue-casos'), base = { id: 'dengue-anio', enfermedad: 'dengue', que: 'casos de dengue en el año', certeza: 'ocurre', boletin: true, delAnio: true, deSemana: true };
  if (!i || i.valor === null) return falta(base, i);
  const anio = anioDe(i), va = { ...base, que: `casos de dengue en ${anio || 'el año'}`, corto: 'casos de dengue', lejos: `dengue ${anio}`.trim(), linea1: `acumulado ${anio}`.trim(), conCorte: true, fallecidos: fallecidosDe(lista, 'dengue') };
  const largo = `Confirmados y probables, corte ${fechaCorta(diaLima(Date.parse(i.datosHasta)))}. ${parteDelAnio('dengue', lista) ? 'Los casos desde el 1 de noviembre son parte de estos: no se suman' : 'Los casos desde el 1 de noviembre empiezan el año anterior: no se suman'}`;
  return { ...(vivo(i) ? dado(va, fmtNumber(i.valor), '', i) : { ...viejo(va, fmtNumber(i.valor), i), linea1: '' }), tipos: tiposDe('dengue', lista, i.valor), largo };
}

/** ``aparte``: {corto, largo}, lo que hay que saber de un número en cualquier periodo: quién no informó, o lo que pasa ahora. Lo corto va en la tarjeta si la pantalla no es baja. */
/** «27 % de 13.873»: 3781 camas libres son muchas o pocas según cuántas hay. Sin redondear hacia arriba: nunca promete una cama de más. */
function deCuantas({ valor, denominador }) {
  if (!denominador) return { corto: '', largo: '' };
  const parte = sinSubir(valor / denominador * 100), de = `de ${fmtNumber(denominador)}`;
  return { corto: `${parte} % ${de}`, largo: `${parte} % libre, ${de}` };
}
/** Las camas que informan los hospitales del MINSA y de las regiones: EsSalud y los privados no están, y se dice. */
const enCamas = (id, familia, que, resto, subirEsPeor = false) => (_, filas) => {
  const i = dePais(filas.find((f) => f.id === 'salud')?.lista || [], familia), base = { id, que, certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i);
  const { corto, largo } = deCuantas(i);
  return dado(base, fmtNumber(i.valor), corto, i, { largo: juntos(largo, resto), cambio: desdeAntes(i, subirEsPeor) });
};
/** Qué parte de las camas del país está ocupada: las mismas camas y el mismo corte que el departamento y la región con más. */
function enCamasDelPais(_, filas) {
  const lista = filas.find((f) => f.id === 'salud')?.lista || [], pais = dePais(lista, 'camas-disponibles'), base = { id: 'camas-pais', que: 'camas ocupadas en todo el país', lejos: 'camas, país', certeza: 'ocurre', deAhora: true };
  const pct = pais && vivo(pais) ? camasOcupadas(pais.valor, pais.denominador) : null;
  if (pct === null) return falta(base, pais && !vivo(pais) ? pais : null);
  const largo = `${fmtNumber(pais.denominador - pais.valor)} de ${fmtNumber(pais.denominador)} camas de hospitalización del MINSA y de los gobiernos regionales, por cualquier enfermedad; EsSalud y las clínicas no están`;
  return dado(base, ocupadas(pct), '', pais, { largo });
}
/** Los departamentos sin una sola cama de UCI libre: el total del país puede ir en verde y esconderlos. Los que no tienen UCI (0 de 0) no cuentan. */
const sinUci = (lista) => lista.filter((i) => i.familia === 'camas-uci-disponibles' && i.ambito.nivel === 'departamento' && vivo(i) && i.valor === 0 && i.denominador > 0).map((i) => i.ambito.nombre).sort((a, b) => a.localeCompare(b, 'es'));
function enCamasOcupadas(_, filas) {
  const lista = filas.find((f) => f.id === 'salud')?.lista || [], pais = dePais(lista, 'camas-disponibles'), base = { id: 'camas', que: 'camas ocupadas', certeza: 'ocurre', deAhora: true }, van = losMasLlenos(lista);
  if (!pais || !vivo(pais) || pais.valor === null || !van) return falta(base, pais && !vivo(pais) ? pais : null);
  const son = sinUci(lista), largo = [explicaOcupacion(van.son, pais), son.length && `Ahora, sin UCI libre en esos hospitales: ${enLista(son)}`].filter(Boolean).join('. ');
  return dado({ ...base, que: `camas ocupadas en ${van.depto.nombre}, el departamento con más`, corto: `camas ocupadas en ${van.depto.nombre}`, lejos: `camas, ${van.depto.nombre}`, colorDe: van.depto.codigo, linea1: 'el departamento con más' }, van.depto.grande, '', pais,
    { largo, otro: { grande: van.region.grande, corto: `camas ocupadas en la ${van.region.nombre}`, lejos: `camas, ${van.region.nombre}`, linea: 'La región natural con más' } });
}
/** Las ocupadas por dengue están en cualquier servicio: las libres de sus unidades no son toda la capacidad en uso. Solo si las dos cifras son del mismo corte. */
function enCamasDengue(f, filas) {
  const x = enCamas('camas-dengue', 'camas-dengue-ocupadas', 'camas con dengue', '', true)(f, filas), lista = filas.find((y) => y.id === 'salud')?.lista || [];
  const [todas, libres] = ['camas-dengue-ocupadas', 'camas-uviclin-libres'].map((id) => dePais(lista, id)), suyas = libres && vivo(libres) && libres.denominador ? libres.denominador - libres.valor : null;
  if (!x.hay || suyas === null || libres.datosHasta !== todas.datosHasta || suyas > todas.valor) return x;
  const largo = `${fmtNumber(suyas)} en las unidades solo para dengue y ${fmtNumber(todas.valor - suyas)} en otros servicios`;
  return { ...x, largo, aparte: { corto: '', largo: `ahora, ${largo}` } };
}
/** «Hospital de Barranca»: de quién es la nota. */
const ESTABLECIMIENTO = /(?:hospital|red de salud|(?:centro|puesto|establecimiento) de salud|essalud)[^:;,.]*/i;
/** Cuántos lugares distintos hay en las notas: dos del mismo hospital son un lugar. Si no llegó una por una, lo que dice el total. */
function lugaresDe(notas, total) {
  if (notas.length !== total) return total;
  return new Set(notas.map((x) => `${x.ambito.codigo}:${(ESTABLECIMIENTO.exec(x.nombre)?.[0] || x.id).trim().toLowerCase()}`)).size;
}
function enMedicinas({ lista }) {
  const i = dePais(lista, 'medicinas'), base = { id: 'medicinas', que: 'lugares con falta de medicinas', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i || lista[0]);
  return dado(base, fmtNumber(lugaresDe(lista.filter((x) => x.familia === 'medicina-falta' && vivo(x)), i.valor)), 'Contraloría, 30 días', i, { largo: 'en notas de la Contraloría de los últimos 30 días; la visita suele ser anterior', cambio: desdeAntes(i) });
}

/** Cuánta comida llega al mercado mayorista de Lima frente a los mismos días de las cuatro semanas anteriores: lo único diario que se publica de abastecimiento. */
function enAlimentos({ lista }) {
  const de = (familia) => lista.find((i) => i.familia === familia), i = de('mercado-total-cambio'), total = de('mercado-total');
  const base = { id: 'alimentos', que: 'alimentos que llegan al mercado mayorista de Lima', lejos: 'alimentos que llegan a Lima', linea: 'Alimentos', breve: 'en Lima', certeza: 'ocurre' };
  if (!i || !vivo(i) || i.valor === null) return falta(base, i);
  return dado(base, `${i.valor > 0 ? '+' : i.valor < 0 ? '−' : ''}${fmtNumber(Math.abs(i.valor))} %`, i.nombre.replace(/^.*?(?=frente a)/, ''), i, { largo: juntos(total && vivo(total) && `${fmtNumber(total.valor)} toneladas`, i.nombre.replace(/^.*?(?=frente a)/, '')) });
}

/** Lo que cuesta la papa al por mayor en Lima. Si su boletín se atrasa, sigue con su fecha. */
function enPapa({ lista }) {
  const de = (familia) => lista.find((i) => i.familia === familia), i = de('precio-papa'), antes = de('precio-papa-cambio');
  const base = { id: 'papa', que: 'el kilo de papa al por mayor en Lima', corto: 'el kilo al por mayor en Lima,', lejos: 'el kilo de papa en Lima', linea: 'Papa', breve: '', certeza: 'ocurre' };
  if (!i || i.valor === null) return falta(base, i);
  if (!vivo(i)) return viejo(base, cifra(i), i);
  if (!antes || !vivo(antes) || antes.valor === null) return dado(base, cifra(i), '', i);
  const v = Math.round(antes.valor);
  return dado({ ...base, breve: `el kilo, ${v ? `${v > 0 ? '+' : '−'}${fmtNumber(Math.abs(v))} %` : 'igual'} en 4 sem` }, cifra(i), frenteA(v, 'hace 4 semanas'), i);
}

/** Los fallecidos de los reportes del COEN, por peligro. Es un mínimo: suma los reportes leídos desde una fecha, y su nombre la trae. Sin
 * reporte no hay número: el dueño pidió no llenar la tarjeta con lo que falta. Si el último quedó viejo, sigue a la vista con su fecha: nadie
 * deja de haber muerto porque una fuente calle. */
const TAMBIEN = [['desaparecidos', 'desaparecido', 'desaparecidos'], ['viviendas-destruidas', 'vivienda destruida', 'viviendas destruidas'], ['damnificados', 'damnificado', 'damnificados'], ['afectados', 'afectado', 'afectados']];
/** «44 desaparecidos, 110 viviendas destruidas, 494 damnificados, 896 afectados, al menos»: también son un mínimo, y solo van los del mismo reporte que los fallecidos. */
function tambienDe(lista, peligro, i) {
  const son = TAMBIEN.map(([familia, uno, varios]) => [dePais(lista, `${familia}-${peligro}`), uno, varios]).filter(([v]) => v?.valor && v.datosHasta === i.datosHasta && v.estado === i.estado);
  return son.length ? `${son.map(([v, uno, varios]) => n(v.valor, uno, varios)).join(', ')}, al menos` : '';
}
const desdeCuando = ({ nombre }) => { const [, desde] = /desde el (\d\d\/\d\d)/.exec(nombre) || []; return desde && `COEN, desde el ${desde}`; };
/** ``cuando``: de qué días es la cuenta. */
export const enVictimas = (peligro, cuando = desdeCuando) => (_, filas) => {
  const lista = filas.flatMap((f) => f.lista), i = dePais(lista, `fallecidos-${peligro}`);
  if (!i || i.valor === null) return null;
  const que = i.valor === 1 ? 'fallecido' : 'fallecidos', base = { id: `victimas-${peligro}`, que: `${que}, al menos`, lejos: `${que}, al menos`, certeza: 'ocurre', renglon: true, victimas: true };
  const tambien = tambienDe(lista, peligro, i), extra = juntos(leFaltan(i), tambien, cuando(i));
  if (tambien) base.corto = `${que},`; // un solo «al menos», al final, para todos
  return vivo(i) ? dado(base, fmtNumber(i.valor), extra, i, { cambio: desdeAntes(i) }) : { ...viejo(base, fmtNumber(i.valor), i), extra };
};

export const NUMEROS = {
  enfermedades: [['salud', dengueDelAnio], ['salud', semanal('dengue')]],
  inundacion: [['rios', enRios], ['lluvia', enLluvia], ['impacto', enVictimas('lluvias')]],
  huaicos: [['quebradas', huaicosOcurridos], ['quebradas', enQuebradas], ['impacto', enVictimas('huaicos')]],
  servicios: [['agua', enAgua], ['transporte', enVias], ['luz', enLuz], ['alimentos', enAlimentos], ['alimentos', enPapa]],
  sanitario: [['salud', enCamasDelPais], ['salud', enCamasOcupadas], ['medicinas', enMedicinas]],
};

/** Lo que se ve al abrir el tema. La leptospirosis, la neumonía y la diarrea estuvieron en la primera vista hasta el 30 de diciembre de 2026: nuestro equipo pidió dejar ahí
 * solo el dengue. El CDC cuenta todas las infecciones respiratorias solo en menores de 5. */
const DESPUES = { enfermedades: [['salud', semanal('leptospirosis')], ...['neumonias', 'diarreas', 'respiratorias'].map((id) => ['enfermedades', semanal(id)])],
  sanitario: [['salud', enCamas('uviclin', 'camas-uviclin-libres', 'camas libres para dengue')], ['salud', enCamasDengue]] };
/** Si su fila no llegó, el número igual se nombra: «casos de dengue, sin dato» dice más que un hueco con el nombre del tema. */
const cuentan = (lista = [], todas) => lista.map(([de, cuenta]) => { const x = cuenta(todas.find((f) => f.id === de) || { lista: [] }, todas); return x && { de, ...x }; }).filter(Boolean);

// --- Lo que no cabe en un número -----------------------------------------------------------------------

/** ¿Ese número dice por qué la fila está alta? Uno que falta o que eligió la persona, no; uno sin nivel, solo si el nivel lo puso el Tablero contando. */
const explica = (x, f) => !x.elegido && x.de === f.id && x.hay && ((x.rango ?? 0) >= rangoDe(f) || Boolean(f.propio));
/** Desde qué nivel se nombra un tema en su tarjeta. Una laguna, desde amarillo: lo pidió el equipo. */
const DESDE = { lagunas: 1 };
/** Los hechos altos o en crisis de un tema que ninguno de sus dos números explica: un rojo no puede quedar solo en el detalle. */
const otrosAltos = (filas, numeros) => filas.filter((f) => !numeros.some((x) => explica(x, f)) && (rangoDe(f) >= (DESDE[f.id] ?? 2) || f.grupo === 'crisis'))
  .map((f) => ({ de: f.id, titulo: f.titulo, texto: f.texto, rango: rangoDe(f), palabra: f.palabra, propio: Boolean(f.propio) }));

// --- Los cinco temas ---------------------------------------------------------------------------------------------------

/** El peor nivel de un tema y de quién es. El de un modelo o el del tablero no pasa por un nivel oficial. */
function peorDe(filas) {
  const [f] = [...filas].sort((a, b) => rangoDe(b) - rangoDe(a) || Boolean(a.propio) - Boolean(b.propio));
  return f && rangoDe(f) ? { rango: rangoDe(f), chip: f.chip, palabra: f.palabra, propio: Boolean(f.propio), modelo: Boolean(f.modelo) } : null;
}

const sinLeer = (f) => ['sin_dato', 'atrasado'].includes(f.chip);
/** Lo que se dice de un tema sin ningún nivel: «Sin aviso» solo si se leyó todo lo que puede darlo. */
function sinNivel(filas, numeros) {
  if (filas.every(sinLeer) && (numeros.some((x) => x.viejo) || filas.some((f) => f.chip === 'atrasado'))) return { rango: null, chip: 'atrasado', palabra: 'Atrasado' };
  if (filas.some(sinLeer)) return { rango: null, chip: 'sin_dato', palabra: filas.every(sinLeer) && !numeros.some((x) => x.hay) ? 'Sin dato' : 'Incompleto' };
  if (filas.some((f) => f.chip === 'r0')) return { rango: 0, chip: 'r0', palabra: 'Sin aviso' };
  return { rango: null, chip: 'conteo', palabra: 'Sin escala' };
}

/** Los fallecidos por huaicos tienen su número en Huaicos: no se repiten en Inundación, donde están las filas del impacto humano. */
const deOtroTema = (f, tema, todas) => tema === 'inundacion' && f.id === 'impacto' && f.lista.length > 0 && f.lista.every((i) => i.familia?.endsWith('-huaicos')) && Boolean(enVictimas('huaicos')(f, todas));
/** El impacto humano lo anota una persona, y casi nunca hay: que falte no deja incompleta a la lluvia, que sí se leyó. Y un documento de antes
 * de que llegaran la electricidad y las lagunas no las nombra. */
export const seEspera = (f) => !['impacto', 'luz', 'lagunas'].includes(f.id) || f.lista.length > 0;
const CHIP = { true: 'crisis', false: 'riesgo' };
/** Los cinco temas con sus filas, su nivel, sus dos números y lo que no cabe en ellos. ``chip``, ``lista`` y ``grupo`` son los que leen
 * las reglas de la vista de cada persona (disposicion.js). ``numerosDe``: los que ella eligió (elegidos.js), con la misma forma. */
export function cincoTemas(todas, numerosDe = NUMEROS) {
  return TEMAS.map(({ id, titulo, filas, capas }) => {
    const suyas = todas.filter((f) => filas.includes(f.id)), leidas = suyas.filter(seEspera);
    const numeros = cuentan(numerosDe[id], todas);
    const nivel = peorDe(leidas) || sinNivel(leidas, numeros);
    const t = {
      id, titulo, capas, filas: suyas, nivel, numeros, mas: otrosAltos(suyas.filter((f) => !deOtroTema(f, id, todas)), numeros), despues: cuentan(DESPUES[id], todas),
      chip: nivel.chip, palabra: nivel.palabra, lista: suyas.flatMap((f) => f.lista), grupo: suyas.length && suyas.every((f) => f.grupo === 'calma') ? 'calma' : CHIP[suyas.some((f) => f.grupo === 'crisis')],
      texto: numeros.filter((x) => x.hay).map((x) => `${x.grande} ${x.que}`).join('; '),
      falta: leidas.filter((f) => sinLeer(f) || f.falta).map((f) => f.titulo).join(', '),
    };
    return { ...t, color: colorDe(t, deLejos) }; // con las banderas del equipo, lo vuelve a dar semaforo.js
  });
}

/** Lo que no es de ninguno de los cinco: el estado del ENFEN y cualquier fila nueva que esta página todavía no conoce. */
export const contexto = (filas) => filas.filter((f) => !temaDeFila(f.id));
