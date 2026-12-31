// Qué dice el documento de tormentas a una hora dada. Funciones puras: reciben el documento y la hora, devuelven texto y
// números. Cuatro cosas que nunca se confunden: «no llega a ese porcentaje», «el satélite no vio», «está fuera del Perú»
// y «el dato ya venció».
import { diaLima, diaSemana, ms, reloj } from '../tiempo.js';
import { descomprime, FUERA, SIN_DATO, valorEn } from './malla.js';

export const MINUTO = 60e3;
/** Lo normal es que la imagen tenga de 12 a 40 minutos: sale un cálculo cada 15. Más vieja que esto se avisa; vencida, ya no se
 * proyecta nada. */
const EDAD_NORMAL = 45;
const RELOJ_CORRIDO = 5;

export const OFICIAL = 'Mire los avisos del SENAMHI.';
/** Lo que se pronostica. Va completo donde alguien decide, porque «40 % de lluvia» se lee como «llueve el 40 % del rato». */
export const QUE = 'probabilidad de lluvia fuerte a menos de 10 km';

/** La ventana que avisa con 3 horas o más. */
export const CON_TIEMPO = 4;

/** «jue 24», en Lima. */
export const diaDe = (iso) => diaSemana(diaLima(ms(iso)));

/** Si el documento sirve ahora y cómo se dice. `clase`: normal, demora, vencido o sin. */
export function vigencia(doc, ahora) {
  if (!doc) return { vale: false, clase: 'sin', texto: `Esta página todavía no da pronósticos: el programa que los calcula no ha enviado ninguno. No se sabe si hay tormentas. ${OFICIAL}` };
  const hora = `${reloj(doc.imagen.hora)} del ${diaDe(doc.imagen.hora)}`, edad = Math.floor((ahora - ms(doc.imagen.hora)) / MINUTO);
  if (ahora < ms(doc.generadoEn) - RELOJ_CORRIDO * MINUTO) {
    return { vale: false, clase: 'sin', texto: `La hora de este equipo está atrasada: el cálculo es de las ${reloj(doc.generadoEn)} del ${diaDe(doc.generadoEn)}, hora de Lima. Corríjala para ver la proyección.` };
  }
  if (!(ahora < ms(doc.venceEn))) return { vale: false, clase: 'vencido', texto: `Sin datos desde las ${hora}. No se sabe si hay tormentas ahora: el cálculo corre en una sola computadora, que puede estar apagada. ${OFICIAL}` };
  if (edad > EDAD_NORMAL) return { vale: true, clase: 'demora', texto: `La última imagen es de las ${hora}, hace ${edad} minutos: más vieja de lo normal.` };
  return { vale: true, clase: 'normal', texto: `Imagen de satélite de las ${hora}, hace ${Math.max(0, edad)} minutos.` };
}

/**
 * «18:30 a 21:30». El día va si no es el de la imagen (`base`): una vez si es el mismo para las dos horas, «01:20 a 04:20 del
 * vie 25», y en cada una si no, «22:10 del jue 24 a 01:10 del vie 25». Las 00:00 del final cierran el día que termina.
 */
export function tramo({ desde, hasta, base = desde }) {
  const empieza = diaDe(desde), termina = diaDe(new Date(ms(hasta) - 1).toISOString());
  if (empieza !== termina) return `${reloj(desde)} del ${empieza} a ${reloj(hasta)} del ${termina}`;
  return `${reloj(desde)} a ${reloj(hasta)}${empieza === diaDe(base) ? '' : ` del ${empieza}`}`;
}

/** Las ventanas, cada una con su malla ya descomprimida. */
export const ventanas = (doc) => doc.ventanas.map((v) => ({ ...v, base: doc.imagen.hora, celdas: descomprime(v.malla) }));

const lee = (valor) => (valor === null || valor === FUERA ? 'fuera' : valor === SIN_DATO ? 'sin dato' : valor);

/** Lo de cada ventana en un punto: la probabilidad, 'sin dato' (el satélite no vio) o 'fuera' (no se pronostica ahí). */
export const enPunto = (vs, lat, lon) => vs.map((v) => lee(valorEn(v.malla, v.celdas, lat, lon)));

/** Una probabilidad como se escribe. En la lista de distritos «sin dato» llega como null. */
export const dice = (p) => (typeof p === 'number' ? `${p} %` : p ?? 'sin dato');

/** «2 h 40 min». */
export function dura(minutos) {
  const h = Math.floor(minutos / 60), m = Math.round(minutos % 60);
  return [h && `${h} h`, (m || !h) && `${m} min`].filter(Boolean).join(' ');
}

/** Cuánto falta para que empiece una ventana, o hasta cuándo dura si ya empezó. */
export function falta(v, ahora) {
  const minutos = Math.floor((ms(v.desde) - ahora) / MINUTO);
  return minutos > 0 ? `empieza en ${dura(minutos)}` : 'ya empezó';
}

/** Lo que llueve ahora en un punto según el satélite, en palabras. */
export function lluviaEn(lluvia, celdas, lat, lon) {
  const clase = valorEn(lluvia, celdas, lat, lon), c = lluvia.clases;
  if (clase === null || clase === SIN_DATO) return 'el satélite no da dato ahí';
  if (!clase) return `menos de ${c[0]} mm/h`;
  return clase === c.length ? `${c.at(-1)} mm/h o más` : `de ${c[clase - 1]} a ${c[clase]} mm/h`;
}

/**
 * Qué se sabe de un lugar: la primera ventana que llega al umbral y si alcanza el tiempo que se necesita. No dice qué hacer.
 * `estado`: 'fuera', 'sin' (falta dato y nada de lo que se ve llega), 'tranquilo', 'a_tiempo' o 'ya'.
 */
export function decide(vs, p, { umbral, minutos }, ahora) {
  if (p.includes('fuera')) return { estado: 'fuera', texto: 'Fuera del Perú: ahí no se calcula.' };
  const k = p.findIndex((x) => x >= umbral);
  if (k < 0) return sinLlegar(vs, p, umbral);
  const v = vs[k], quedan = Math.floor((ms(v.desde) - ahora) / MINUTO), base = { ventana: k, p: p[k] };
  if (quedan <= 0) return { ...base, estado: 'ya', texto: `${p[k]} % de ${QUE}, desde ahora hasta las ${reloj(v.hasta)}.` };
  const que = `${p[k]} % de ${QUE}, de ${tramo(v)}. Faltan ${dura(quedan)}`;
  if (quedan < minutos) return { ...base, estado: 'ya', texto: `${que} y usted necesita ${dura(minutos)}.` };
  return { ...base, estado: 'a_tiempo', texto: `${que}: para tener ${dura(minutos)}, hay que decidir antes de las ${reloj(new Date(ms(v.desde) - minutos * MINUTO).toISOString())}.` };
}

function sinLlegar(vs, p, umbral) {
  const hasta = reloj(vs.at(-1).hasta);
  if (p.includes('sin dato')) return { estado: 'sin', texto: `Falta dato del satélite: no se sabe si llega a ${umbral} % antes de las ${hasta}.` };
  return { estado: 'tranquilo', texto: `No llega a ${umbral} % hasta las ${hasta}. No descarta lluvia fuerte.` };
}

const mayor = (d, ks) => Math.max(...ks.map((k) => d.p[k] ?? -1));

/** Los distritos que llegan al umbral en alguna de esas ventanas, del más al menos probable. */
export function distritosDe(doc, ks, umbral) {
  return doc.distritos.map((d) => ({ ...d, mayor: mayor(d, ks) })).filter((d) => d.mayor >= umbral)
    .sort((a, b) => b.mayor - a.mayor || a.ubigeo.localeCompare(b.ubigeo));
}

/** Las ventanas de cada titular: la que da tiempo de actuar y, juntas, las tres horas de antes. */
export const PLAZOS = [[CON_TIEMPO - 1], [0, 1, 2]];

/**
 * Cuántas capitales de distrito se miran en esas ventanas, a cuántas les falta dato en alguna de ellas (`sin`) y cuántas no se
 * vieron en ninguna (`ciegas`). De un departamento o de todo el Perú.
 */
export function capitales(doc, ks, dep = '') {
  const suyas = Object.entries(doc.capitales).filter(([c]) => !dep || c === dep).map(([, x]) => x);
  const suma = (lista) => lista.reduce((n, x) => n + x, 0);
  const sinDato = (faltan) => suma(suyas.flatMap((x) => Object.entries(x.sinDato)).filter(([en]) => faltan((k) => en.includes(k + 1))).map(([, n]) => n));
  return { total: suma(suyas.map((x) => x.total)), sin: sinDato((en) => ks.some(en)), ciegas: sinDato((en) => ks.every(en)) };
}

/** Lo que se dice cuando ninguna llega. «Ninguna» solo cuenta las que se vieron: de las otras no se sabe. */
export function ningunaLlega({ total, sin, ciegas }, umbral) {
  if (ciegas >= total) return 'no se sabe. El satélite no dio dato de ninguna capital de distrito.';
  if (sin >= total) return `no se sabe. A todas las capitales de distrito les falta dato del satélite en alguna hora; en lo que sí se vio, ninguna llega a ${umbral} %.`;
  if (!sin) return `ninguna capital de distrito llega a ${umbral} % de probabilidad. No descarta lluvia fuerte.`;
  return `ninguna de las ${total - sin} capitales de distrito con dato llega a ${umbral} % de probabilidad. De ${sin} no se sabe.`;
}

/** Una frase por plazo: primero lo que da tiempo de actuar. */
export function titulares(doc, umbral) {
  return PLAZOS.map((ks) => {
    const suyos = distritosDe(doc, ks, umbral), cuentas = capitales(doc, ks), cuando = `De ${tramo({ desde: doc.ventanas[ks[0]].desde, hasta: doc.ventanas[ks.at(-1)].hasta, base: doc.imagen.hora })}`;
    if (!suyos.length) return { cuantos: 0, texto: `${cuando}: ${ningunaLlega(cuentas, umbral)}` };
    const sin = cuentas.sin ? ` De ${cuentas.sin} falta dato del satélite.` : '';
    const [alto] = suyos, cuantas = suyos.length === 1 ? 'capital de distrito' : 'capitales de distrito';
    return { cuantos: suyos.length, texto: `${cuando}: ${suyos.length} ${cuantas} con ${umbral} % o más de ${QUE}. La más alta, ${alto.nombre}, ${alto.mayor} %.${sin}` };
  });
}

const deLas = (iso) => `de las ${reloj(iso)} del ${diaDe(iso)}`;

/**
 * Los modelos del tiempo que no llegaron y los que van con un pronóstico más viejo que el que tocaba. Sin ellos la ventana de 3 a 6 horas es la
 * que más pierde. `tocaba` va solo si no llegó de ninguna copia; un documento sin ese dato es de cuando se pedía a una sola.
 */
export function faltantes(doc) {
  const sin = doc.ambiente.filter((a) => !a.corrida), viejos = doc.ambiente.filter((a) => a.corrida && a.tocaba);
  const copias = sin.length && sin.every((a) => a.tocaba) ? ' de ninguna copia' : '';
  return [
    sin.length && `No llegó ${sin.map((a) => a.fuente).join(' ni ')}${copias}: a 3 horas o más acierta menos que lo que dice la tabla.`,
    ...viejos.map((a) => `De ${a.fuente} se usa un pronóstico más viejo, el ${deLas(a.corrida)}: el ${deLas(a.tocaba)} no llegó de ninguna copia.`),
  ].filter(Boolean).join(' ');
}

/** Lo mínimo entre dos pedidos y lo que suele tardar un cálculo en salir después del anterior. */
const ENTRE = 2 * MINUTO, SALE_CADA = 14 * MINUTO, MAXIMO_ENTRE = 10 * MINUTO;
/** Ninguna espera es más larga que esta. Si falta más para pedir, es que corrigieron la hora del equipo: se pide ya. */
export const ESPERA_MAXIMA = SALE_CADA * 1.2;

/**
 * Cuánto esperar para volver a pedir: hasta que toque el cálculo siguiente, no antes. `seguidas`: cuántas veces seguidas no
 * llegó nada nuevo; cada una alarga la espera, para que una falla larga no gaste la cuota diaria del sitio.
 */
export function espera(doc, ahora, seguidas) {
  const toca = doc ? ms(doc.generadoEn) + SALE_CADA - ahora : 0;
  return Math.max(toca, Math.min(MAXIMO_ENTRE, ENTRE * 2 ** Math.min(seguidas, 3)));
}
