// K28: cuánto tardó en volver cada cosa en otros El Niño. Todo ya pasó y lo publicó otro: ninguna frase pone fecha a lo que viene.
import { conFuente, dentro, enLima, escrito, exige, firmado, mismosNumeros, unicos, valeHoy } from './reglas-base.js';

const MAXIMO = 8, LEJOS = 123, LARGO = 120;
/** De lo que volvió a lo que no vuelve; en medio, lo que seguía mal la última vez que alguien miró. Cada uno se cuenta desde algo, y se dice. */
const ESTADOS = ['volvio', 'sigue', 'no-vuelve'], DESDE = ['golpe', 'empieza'], FIN = 'no-vuelve';
const SEGUN = /^Según /u, CLASES = { medido: (t) => !SEGUN.test(t), estudio: (t) => SEGUN.test(t) };
const VENDRA = /(?:^|\P{L})(van? a|(?:volver|tardar|durar|recuperar|subir|bajar|seguir|ser|habr|podr|tendr)(?:á|án|ía|ían))(?!\p{L})/iu;
const ano = (f) => Number(f.slice(0, 4)), yaPaso = (t, hoy) => !VENDRA.test(t) && anos(t).every((a) => a <= ano(hoy));

/** De un golpe a otro año van los que dice la vara: el último de la frase, menos el primero del último El Niño que nombra. Una contó tres de 2017 a 2019, porque el estudio llamaba primero al año de la inundación, y dos de cuatro lectores lo vieron. */
const anos = (t) => (t.match(/\b(?:19|20)\d{2}\b/gu) ?? []).map(Number), golpe = ({ evento }) => anos(evento.split(' y ').at(-1))[0];
const susAnos = (r) => r.desde !== 'golpe' || Math.ceil(r.meses / 12) === Math.max(...anos(r.dice)) - golpe(r);
const conSuTiempo = ({ estado, meses, desde }) => (estado === FIN ? meses === undefined && desde === undefined : Number.isInteger(meses) && dentro(meses, [1, LARGO]) && DESDE.includes(desde));
/** Primero lo que volvió, y de lo que menos tardó a lo que más. */
const turno = ({ estado, meses = 0 }) => ESTADOS.indexOf(estado) * 1000 + meses;

function renglon(r, hoy) {
  const donde = `el renglón «${r.id}»`;
  exige(escrito(r.id, r.que, r.dice, r.evento, r.lugar), 'K28', `${donde} no dice qué es, qué pasó, dónde o en qué El Niño`);
  exige(r.fuentes?.length > 0 && r.fuentes.every(conFuente), 'K28', `${donde} no dice de dónde sale`);
  exige(Object.hasOwn(CLASES, r.clase) && CLASES[r.clase](r.dice), 'K28', `${donde} se presenta como algo que no es: «${r.dice}» va como «${r.clase}»`);
  exige(mismosNumeros(r), 'K28', `${donde}: la frase no dice las cifras de al lado: «${r.dice}»`);
  exige(yaPaso(r.dice, hoy) && yaPaso(r.evento, hoy), 'K28', `${donde} habla de lo que viene: «${r.dice}»`);
  exige(ESTADOS.includes(r.estado) && conSuTiempo(r), 'K28', `${donde} no dice cuántos meses y desde cuándo, o los dice de algo que no vuelve`);
}

export function vuelta(x, doc) {
  const donde = 'cuánto tarda en volver', hoy = enLima(doc.generado), turnos = x.renglones.map(turno);
  exige(doc.vuelta.length === 1 && firmado(x), 'K28', `${donde}: viene más de una vez, o no dice quién lo revisó aparte`);
  exige(valeHoy(x.vence, hoy, LEJOS), 'K28', `${donde}: ya venció, vale por más de cuatro meses, o no dice hasta cuándo vale`);
  exige(dentro(x.renglones.length, [1, MAXIMO]) && unicos(x.renglones.map((r) => r.id)), 'K28', `${donde}: repite un renglón, o no trae de 1 a ${MAXIMO}`);
  x.renglones.forEach((r) => renglon(r, hoy));
  exige(turnos.every((t, i) => i === 0 || turnos[i - 1] <= t), 'K28', `${donde}: no va de lo que vuelve primero a lo que no vuelve`);
  x.renglones.forEach((r) => exige(susAnos(r), 'K28', `el renglón «${r.id}»: sus ${r.meses} meses no son los años que van en su frase: «${r.dice}»`));
}
