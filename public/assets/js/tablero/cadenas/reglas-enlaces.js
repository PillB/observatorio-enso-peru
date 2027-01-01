// K3 a K6, K8 y K9: qué puede decirse de un vínculo, de cuánto puso cada causa, de un «qué pasaría» y de dos que se potencian.
import { CAUSA, enlaceWeb, EPISODIOS, esFecha, exige, firmado, JUNTAS, num, ordenados, PRUEBAS, sinCero, unicos } from './reglas-base.js';
import { NIVELES } from './reglas-pronosticos.js';

const cifra = (e, donde) => exige(ordenados([e?.li95, e?.li80, e?.valor, e?.ls80, e?.ls95]) && e.por && e.unidad, 'K4', `la cifra de ${donde} no trae sus rangos en orden, o no dice por cuánto de qué`);
const visto = (e, donde) => exige(e.episodios >= EPISODIOS[e.evidencia], 'K3', `${donde} se vio en ${e.episodios} episodios y pide ${EPISODIOS[e.evidencia]}`);
function distinto(e, donde) {
  exige(sinCero(e.efecto), 'K4', `${donde} se llama ${e.evidencia} y su rango de 95 % incluye el cero`);
  exige(Math.sign(e.efecto.valor) === e.signo, 'K4', `${donde} dice un signo y su cifra dice otro`);
}

/** Las pruebas que faltan o no pasaron, por su nombre: el error dice cuáles. */
const pendientes = (l = []) => Object.entries(PRUEBAS).filter(([id, sirve]) => {
  const suyas = l.filter((p) => p.id === id);
  return suyas.length !== 1 || !suyas[0].que || !sirve.includes(suyas[0].pasa);
}).map(([id]) => id);

/** Lo que se dice como probado pasó sus pruebas y lo firmó quien no lo hizo. */
function probado(x, regla, donde) {
  exige(pendientes(x.pruebas).length === 0, regla, `${donde} se da por probado y no pasó, o no trae: ${pendientes(x.pruebas).join(', ')}`);
  exige(firmado(x), regla, `${donde} se da por probado sin la firma de quien lo revisó aparte`);
}

/** Qué necesita cada clase de vínculo para poder decirse. */
const PIDE = {
  efecto(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    probado(e, 'K3', donde);
    distinto(e, donde);
  },
  asociacion(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    distinto(e, donde);
    exige(!CAUSA.test(e.frase), 'K5', `${donde} solo va junto y su frase lo cuenta como causa: «${e.frase}»`);
    exige(JUNTAS.test(e.frase), 'K5', `${donde} solo va junto y su frase no lo dice («suele ir con»): «${e.frase}»`);
  },
  'no-se-ve'(e, donde) {
    cifra(e.efecto, donde);
    visto(e, donde);
    exige(!sinCero(e.efecto), 'K4', `${donde} dice que no se ve y su rango de 95 % deja fuera el cero`);
    exige(/no se ve/iu.test(e.frase) && !CAUSA.test(e.frase), 'K5', `${donde} se midió, no se ve, y su frase no lo dice así: «${e.frase}»`);
  },
  estudio(e, donde) {
    exige(e.estudio?.cita && enlaceWeb(e.estudio.url), 'K3', `${donde} viene de un estudio y no dice cuál`);
    exige(/según/iu.test(e.frase), 'K5', `${donde} viene de un estudio y su frase no lo dice`);
  },
  /** Una cuenta con datos publicados: dice un costo y no cuánto se mueve un precio. Por eso no reparte un cambio ni da una curva, aunque lleve firma. */
  cuenta(e, donde) {
    exige(!e.efecto && e.centimos?.por10?.length === 2 && ordenados([0, ...e.centimos.por10]), 'K3', `${donde} es una cuenta y no trae sus céntimos en orden, o trae un efecto`);
    exige(e.fuente?.cita && enlaceWeb(e.fuente.url) && firmado(e), 'K3', `${donde} es una cuenta y no dice con qué datos, o no la firmó quien la repitió`);
    exige(/costo/iu.test(e.frase) && !CAUSA.test(e.frase), 'K5', `${donde} es una cuenta del costo y su frase no lo dice, o promete un cambio: «${e.frase}»`);
  },
  'sin-dato'(e, donde) {
    exige(!e.efecto, 'K3', `${donde} no tiene dato y trae una cifra`);
  },
};
/** Un precio puede subir de una manera y bajar de otra. ``sentido`` dice de cuál de las dos habla el vínculo; sin él, habla de las dos. */
const SENTIDOS = ['alza', 'baja'];
export function sinChoque(enlaces) {
  const choca = (a, b) => a !== b && a.de === b.de && a.a === b.a && (!a.sentido || !b.sentido || a.sentido === b.sentido);
  exige(enlaces.every((e) => e.sentido === undefined || SENTIDOS.includes(e.sentido)), 'K3', 'un vínculo dice un sentido que no es «alza» ni «baja»');
  exige(!enlaces.some((a) => enlaces.some((b) => choca(a, b))), 'K3', 'dos vínculos unen los mismos nodos: no se sabe cuál vale');
}
export function enlace(e, nodos) {
  const donde = `el vínculo «${e.id}»`;
  exige(nodos.has(e.de) && nodos.has(e.a) && e.de !== e.a, 'K3', `${donde} une algo que no está`);
  exige(Object.hasOwn(PIDE, e.evidencia) && [1, -1].includes(e.signo), 'K3', `${donde} no dice qué se sabe de él, o su signo`);
  exige(e.evidencia === 'sin-dato' ? e.motivo && !e.frase : e.frase, 'K3', `${donde} no trae su frase; o no tiene dato y no dice por qué, o trae una frase para mostrar`);
  PIDE[e.evidencia](e, donde);
  exige(e.evidencia === 'sin-dato' || (num(e.rezago?.dias) && e.rezago.dias >= 0), 'K3', `${donde} no dice cuánto tarda`);
}
/** El extra de dos causas que se potencian es una parte más (``de`` y ``con``), y solo si se probó que juntas pesan más. El orden no importa. */
export const clave = (a, b) => (b === undefined ? a : [a, b].sort().join('+'));

/** Lo que empujó más lo que no se explica da el cambio que hubo. Solo entra lo que se probó como efecto. */
export function aporte(a, probados, nodos) {
  const donde = `los aportes a «${a.nodo}»`;
  exige(nodos.has(a.nodo) && num(a.total) && num(a.sinExplicar) && esFecha(a.desde) && esFecha(a.hasta), 'K6', `${donde} vinieron incompletos`);
  for (const p of a.partes) {
    exige(ordenados([p.li80, p.valor, p.ls80]), 'K6', `${donde}: el rango de «${p.de}» no está en orden`);
    exige(probados.has(`${clave(p.de, p.con)}>${a.nodo}`), 'K6', `${donde} cuentan «${clave(p.de, p.con)}», y eso no está probado como efecto`);
  }
  const suma = a.partes.reduce((s, p) => s + p.valor, a.sinExplicar);
  exige(Math.abs(suma - a.total) <= 0.05 + 0.05 * a.partes.length, 'K6', `${donde} suman ${suma.toFixed(2)} y el cambio fue ${a.total}`);
}
const curva = (c, n) => ['li95', 'valor', 'ls95'].every((k) => Array.isArray(c[k]) && c[k].length === n) && c.valor.every((v, i) => ordenados([c.li95[i], v, c.ls95[i]]));

/** Un «qué pasaría» solo sale de un vínculo probado o publicado, y dentro de lo que ya se vio. */
export function respuesta(r, conCurva) {
  const donde = `la respuesta de «${r.a}» a «${r.de}»`;
  exige(conCurva.has(`${r.de}>${r.a} ${r.evidencia}`), 'K8', `${donde} no sale de un vínculo probado aquí (efecto) o publicado (estudio), o no dice de cuál de los dos`);
  exige(ordenados(r.visto ?? [NaN]) && r.visto.length === 2, 'K8', `${donde} no dice entre qué valores se vio`);
  exige(r.niveles?.length >= NIVELES && r.niveles.every((n) => n.nivel >= r.visto[0] && n.nivel <= r.visto[1]), 'K8', `${donde} trae menos de ${NIVELES} niveles o uno fuera de lo visto`);
  exige(r.semanas?.[0] === 0 && ordenados(r.semanas) && unicos(r.semanas), 'K8', `${donde} no empieza en la semana 0`);
  exige(r.niveles.every((n) => curva(n, r.semanas.length)), 'K8', `${donde} trae una curva incompleta o con sus rangos en desorden`);
}

/** «Se potencian» solo si el extra se distingue de cero en unidades y también en porcentaje: dos cosas que se suman en una escala parecen
 *  multiplicarse en la otra. Si el rango lo distingue y aun así no se da por claro (pocos casos, una prueba que no pasó), se dice por qué. */
export function junto(j, nodos) {
  const donde = `«${j.a}» con «${j.b}»`, escalas = [j.extra, j.extraPct];
  exige([j.a, j.b, j.sobre].every((x) => nodos.has(x)) && escalas.every((x) => ordenados([x?.li95, x?.valor, x?.ls95])) && typeof j.claro === 'boolean', 'K9', `${donde} vino incompleto`);
  const seVe = escalas.every(sinCero) && Math.sign(j.extra.valor) === Math.sign(j.extraPct.valor);
  if (!j.claro) return exige(!seVe || j.motivo, 'K9', `${donde} se distingue de cero, no se da por claro y no dice por qué`);
  exige(seVe, 'K9', `${donde} se da por claro y su rango incluye el cero en unidades o en porcentaje`);
  exige(j.episodios >= EPISODIOS.efecto, 'K9', `${donde} se da por claro con ${j.episodios} episodios`);
  return probado(j, 'K9', donde);
}
