// «El Niño en 2027»: hasta cuándo dura y a qué siembras alcanza. La tabla del ENFEN dice qué tan probable es cada mes; los caminos son años que ya pasaron, puestos en los meses de este.
// Uno es el que se espera, y lo decide la fecha del ENFEN y no un nombre fijo: si el próximo comunicado la mueve, la marca se mueve sola.

const CALIDA = ['extraordinaria', 'fuerte', 'moderada', 'debil'], FUERTE = ['extraordinaria', 'fuerte'];
/** Un camino es «lo que se espera» si termina a lo más a un mes de lo que dice el ENFEN. */
const CERCA = 1;
/** Si en el último mes de la tabla queda esto o menos de que siga fuerte, todo el año ya no se ofrece. */
const YA_NO = 1;
/** De 50 para arriba es más probable que siga a que no. */
const MAS_QUE_NO = 50;

const suma = (m, que) => que.reduce((s, x) => s + m[x], 0);
/** Los meses contados desde el año cero: la resta entre dos son meses. */
const enMeses = (ym) => Number(ym.slice(0, 4)) * 12 + Number(ym.slice(5, 7)) - 1;
const doce = (ano) => Array.from({ length: 12 }, (_, i) => `${ano}-${String(i + 1).padStart(2, '0')}`);
/** Entre qué meses termina: lo que dice el ENFEN o, si su comunicado no pone mes, el último en que es más probable que siga. */
function suFin({ termina }, tabla) {
  if (termina) return termina;
  const ultimo = tabla.filter((m) => m.calida >= MAS_QUE_NO).at(-1)?.mes;
  return ultimo ? [ultimo, ultimo] : null;
}
/** Cuántos meses hay entre el fin de un camino y lo que se espera. */
function lejos({ termina }, [a, b]) {
  const t = enMeses(termina);
  return Math.max(enMeses(a) - t, t - enMeses(b), 0);
}
function losCaminos(d, tabla, fin) {
  const conFecha = d.caminos.filter((c) => c.termina), base = [...conFecha].sort((p, q) => lejos(p, fin) - lejos(q, fin))[0], ultimo = tabla.at(-1);
  return d.caminos
    .map((c, i) => ({ ...c, i, base: c === base, esperado: c === base && lejos(c, fin) <= CERCA }))
    .filter((c) => c.termina || ultimo.fuerte > YA_NO);
}
/** Un alimento sin siembras solo dice lo que se cosechó otros años: de él no se sabe qué meses pasarían calor de más. */
const conMeses = (f) => f.siembras?.length > 0;
/** Lo de un alimento: en cada mes del año, la siembra que se cosecha en él. */
const suyo = (f, { caminos, eje, nombres }) => ({ ...f, nombre: nombres.get(f.alimento), en: new Map(caminos.map((c) => [c.id, f.caminos.indexOf(c.id)])), cosechas: eje.map((ym) => f.siembras.find((s) => s.cosecha === ym) ?? null) });
const vale = (d, hoy) => Boolean(d?.meses.length && d.caminos.length && hoy <= d.vence);
/** A cuánto alcanza un camino, sin contar lo de un año cualquiera. Solo sirve para ordenarlos, del que más al que menos: en la pantalla se leería como lo que va a faltar. */
const suPeso = (f, c) => f.siembras.reduce((s, x) => s + (deMas(x, suParte(f, x, c)) * x.mes) / 100, 0);
const vigente = (l, hoy) => l.find((x) => hoy <= x.vence) ?? null;
/** ``null``: no hay tabla que siga vigente, y la vista no se ofrece. ``nombres``: cómo se llama cada alimento. */
export function prepara({ duracion: [d] = [], calendario = [], siembra = [], aceituna = [] }, nombres, hoy) {
  if (!vale(d, hoy)) return null;
  const ano = d.meses[0].mes.slice(0, 4), tabla = d.meses.filter((m) => m.mes.startsWith(ano)).map((m) => ({ mes: m.mes, calida: suma(m, CALIDA), fuerte: suma(m, FUERTE) })), fin = suFin(d, tabla);
  if (!fin) return null;
  const caminos = losCaminos(d, tabla, fin), eje = doce(ano), los = calendario.filter((f) => nombres.has(f.alimento)), sinMeses = los.filter((f) => !conMeses(f) && f.entonces).map((f) => ({ ...f, nombre: nombres.get(f.alimento) })), l = los.filter(conMeses).map((f) => suyo(f, { caminos, eje, nombres })).sort((p, q) => suPeso(q, caminos.at(-1)) - suPeso(p, caminos.at(-1)));
  return { ...d, ano, eje, hoy: hoy.slice(0, 7), tabla, fin, caminos, sembrado: vigente(siembra, hoy), aceituna: vigente(aceituna, hoy), base: caminos.find((c) => c.base), caro: d.caminos.find((c) => c.caro)?.caro ?? null, l, sinMeses };
}
export const elegido = (m, id) => m.caminos.find((c) => c.id === id) ?? m.base;
/** Lo que costó ese alimento en el año que ya pasó o, si el cuadro no lo trae, lo de todos juntos. ``suyo``: es de él. */
export function loQueCosto({ caro }, f) {
  const l = caro.alimentos?.[f.alimento];
  return { suyo: Boolean(l), meses: l ?? caro.meses };
}
/** Cuánto se cosechó ese año, si el alimento que se mira es el de la cuenta: responde por qué costó tanto. */
export const suCosecha = ({ caro }, f) => (caro?.cosecha && caro.cosecha.alimento === f?.alimento ? caro.cosecha : null);
/** Los meses seguidos que cumplen algo: desde cuál y hasta cuál, sin contar el último. */
export function seguidos(l, si) {
  const r = [];
  l.forEach((x, i) => { if (!si(x, i)) return; if (r.at(-1)?.hasta === i) r.at(-1).hasta = i + 1; else r.push({ desde: i, hasta: i + 1 }); });
  return r;
}
/** El alimento que se mira: el que se escogió o, si no está, el primero. */
export const suAlimento = (m, id) => m.l.find((f) => f.alimento === id) ?? m.l[0] ?? null;
/** Lo que le pasa a una siembra en un camino. ``null``: depende de un verano que no ha pasado, y es lo mismo en los tres. */
export const suParte = (f, s, c) => s.da[f.en.get(c.id)] ?? null;
/** Qué parte de una siembra pasa calor de más, de 0 a 1: ``pasa`` va contra todo lo que llega ese mes, y el tubo es solo lo que viene de los lugares que se miran. */
export const suPasa = (s, x) => (x ? Math.min(1, (x.pasa * s.mes) / (100 * s.parte)) : 0);
/** Cuánto de más, de cada 100 kg, contra un año cualquiera. Lo que pasa todos los años no es noticia. */
export const deMas = (s, x) => (x ? Math.max(0, x.pasa - s.siempre) : 0);
/** Los lugares en que un camino pasa de lo que le conviene, del que más manda al que menos. */
export const quePasan = (f, c) => f.lugares.filter((x) => x.pasa.includes(c.id)).sort((a, b) => b.manda - a.manda);
/** En qué meses se cosecharía lo que pasa calor de más, sin lo que ya se sembró, que es lo mismo en los tres caminos: cada lista son meses seguidos. */
const cosechasCon = (f, si) => seguidos(f.cosechas, (s) => s && !s.decidida && si(s)).map(({ desde, hasta }) => f.cosechas.slice(desde, hasta).map((s) => s.cosecha));
export const susMeses = (f, c) => cosechasCon(f, (s) => deMas(s, suParte(f, s, c)));
/** De qué cosechas se sabe cuánto calor harían: ni las que ya se decidieron ni las que dependen de este verano. */
export const seSabe = (f, c) => cosechasCon(f, (s) => suParte(f, s, c));
/** Si de la mayoría de lo que se cosecha, desde este mes hasta que se espera que termine, no se sabe cuánto calor haría: dos de cada tres casillas. Cuándo se dice lo firmó Validación, con la frase. */
const LA_MAYORIA = 2 / 3;
export function seSabePoco(m) {
  const [desde, hasta] = [Math.max(0, enElEje(m, m.hoy)), enElEje(m, m.fin[1]) + 1], l = m.l.flatMap((f) => f.cosechas.slice(desde, hasta).map((s) => Boolean(s && suParte(f, s, m.base))));
  return l.length > 0 && l.filter((si) => !si).length >= l.length * LA_MAYORIA;
}
/** Lo que cosechó el país en un año como esos. ``hectareas``: cuando se cosechó menos tierra y eso da cuenta de más de la mitad de la baja. Sin decirlo, al lado del calor se lee al revés. */
export const loDeEntonces = ({ entonces }) => (entonces?.anos ?? []).map((x) => ({ ...x, hectareas: x.ha < 0 && x.ha <= Math.min(...x.pct) / 2 ? x.ha : null }));
/** En qué parte del año cae un mes: su comienzo, de 0 a 12. Los del año anterior dan menos de 0. */
export const enElEje = ({ ano }, ym) => enMeses(ym) - enMeses(`${ano}-01`);
/** Hasta dónde llega un camino en el eje: el final de su último mes, o el del año si no termina. */
export const hastaDonde = (m, c) => (c.termina ? Math.min(12, enElEje(m, c.termina) + 1) : 12);
