// K15: años en que pasó lo mismo.
import { CAUSA, enlaceWeb, enLima, EPISODIOS, esFecha, exige, firmado, JUNTAS, num, ordenados } from './reglas-base.js';

/** Años en que pasó lo mismo, y cómo va este. Los elige la lluvia y no una persona: cada uno pasa la raya, y la frase los nombra a todos y a ninguno más.
 *  ``lluvia`` va de noviembre del año anterior a diciembre; ``semanas``, sumando desde enero. */
const CATORCE = 14, DOCE = 12, MAS_SEMANAS = 18;
const conHuecos = (l, n) => l?.length === n && l.every((v) => v === null || (num(v) && v >= 0));
const esAnio = (a) => Number.isInteger(a?.ano) && conHuecos(a.lluvia, CATORCE) && conHuecos(a.cosecha, DOCE) && conHuecos(a.usual, DOCE) && a.semanas?.length <= MAS_SEMANAS && conHuecos(a.semanas, a.semanas.length);
const loMasQueSumo = (a) => Math.max(0, ...a.semanas.filter(num));
/** Lo que suma por semanas es lo que suma por meses: dos cifras de la misma lluvia que no coinciden no se dibujan. Cada mes viene redondeado a una décima. */
const cuadra = (a, [de, hasta]) => { const meses = a.lluvia.slice(de + 1, hasta + 2); return meses.includes(null) || Math.abs(meses.reduce((s, v) => s + v, 0) - loMasQueSumo(a)) < 0.5; };
const losNombra = (r) => (r.frase.split(':').at(-1).match(/\b(19|20)\d\d\b/gu) ?? []).join() === r.anos.map((a) => a.ano).join();
/** Desde qué año se miró. Un año de antes que no se dibuja no cabe en «las seis veces». */
const desdeCuando = (r) => Number.isInteger(r.desde) && r.frase.includes(` desde ${r.desde}: `) && r.anos[0].ano >= r.desde;
/** Un mes que no ha empezado es un hueco: un cero diría que no llovió. */
const sinAdelantar = ({ ano, lluvia, hasta }) => lluvia.every((v, i) => v === null || new Date(Date.UTC(ano - 1, 10 + i, 1)).toISOString().slice(0, 10) <= hasta);
const esDeAhora = (a, r, hoy) => esAnio(a) && cuadra(a, r.mesesDeLluvia) && esFecha(a.hasta) && a.hasta <= hoy && sinAdelantar(a) && r.anos.every((x) => x.ano < a.ano);
const loQueSalio = (p) => p === null || (num(p?.pide) && num(p.sale) && p.cumple === (p.sale <= p.pide));
/** La apuesta corre solo si este año pasó la raya, y entonces va siempre: callarla sería esconder que falló. */
const loQueCosto = (p) => p === null || (p?.pide > 0 && p.sale > 0 && p.cumple === (p.sale >= p.pide));
const conApuesta = (a, umbral) => (loMasQueSumo(a) >= umbral ? [a.apuesta?.primera, a.apuesta?.segunda].every(loQueSalio) && loQueCosto(a.apuesta.precio) : a.apuesta === null);
/** Cuánto costó cada año, en soles de un mismo mes. La raya separa a los años de lluvia de los demás: si no los separa, la frase no dice lo que pasó. */
const susPrecios = ({ precio: p, anos, umbral, ahora }) => {
  const mojados = [...anos.map((a) => a.ano), ...(loMasQueSumo(ahora) >= umbral ? [ahora.ano] : [])];
  return /^\d{4}-\d{2}$/u.test(p.soles) && p.fuente?.institucion && enlaceWeb(p.fuente.url) && p.anos?.length > 0 && p.anos.every((x, i) => x.soles > 0 && (i === 0 || p.anos[i - 1].ano < x.ano) && mojados.includes(x.ano) === (x.soles >= p.pide));
};
/** «Desde 1998, esos dos meses no habían pasado de 30 mm»: lo desmentiría cualquier año de los dibujados que sí, y este tiene que haber pasado. Sin la frase no hay nada que mirar. */
const NUMEROS = /\d+/gu, dosMeses = (a) => a.lluvia[0] + a.lluvia[1];
const esLaRaya = ({ desde, mayor, frase }, [ano, mm]) => ano === desde && mayor <= mm && frase.endsWith(` ${mm} mm.`) && !CAUSA.test(frase);
function loDeAntes({ ahora, anos }) {
  if (!ahora.antes?.frase) return true;
  const numeros = (ahora.antes.frase.match(NUMEROS) ?? []).map(Number), [ano, mm] = numeros;
  return esLaRaya(ahora.antes, numeros) && dosMeses(ahora) > mm && anos.every((a) => a.ano <= ano || Math.round(dosMeses(a)) <= ahora.antes.mayor);
}
const conFirmaYFuentes = (r) => firmado(r) && r.alimento && r.nombre && [r.fuenteLluvia, r.fuenteCosecha].every((f) => f?.institucion && enlaceWeb(f.url));
const pasoLaRaya = (a, r) => esAnio(a) && cuadra(a, r.mesesDeLluvia) && loMasQueSumo(a) >= r.umbral;
const sonSusAnos = (r) => r.anos?.length >= EPISODIOS.asociacion && r.anos.every((a, i) => pasoLaRaya(a, r) && (i === 0 || r.anos[i - 1].ano < a.ano));
const sonSecos = ({ secos, umbral }) => secos?.anos > 0 && secos.semanas?.length === MAS_SEMANAS && ordenados(secos.semanas) && secos.semanas.at(-1) < umbral;
export function repeticion(r, doc) {
  const donde = `lo que se repite en «${r.id}»`, hoy = enLima(doc.generado);
  exige(r.evidencia === 'asociacion' && conFirmaYFuentes(r), 'K15', `${donde} no dice que solo va junto, de quién son sus datos o quién lo revisó aparte`);
  exige(r.frase && JUNTAS.test(r.frase) && !CAUSA.test(r.frase), 'K5', `${donde} solo va junto y su frase no lo dice así: «${r.frase}»`);
  exige(sonSusAnos(r), 'K15', `${donde} trae menos de ${EPISODIOS.asociacion} años, uno que no pasó la raya, o uno sin sus meses`);
  exige(losNombra(r) && desdeCuando(r), 'K15', `${donde}: la frase no nombra los mismos años que se dibujan, o no dice desde cuándo se miró`);
  exige(sonSecos(r), 'K15', `${donde}: lo más que llovió en un año seco pasa la raya, o no va sumando`);
  exige(esDeAhora(r.ahora, r, hoy), 'K15', `${donde}: el año que corre no trae sus meses, o dice lluvia de un día que no ha llegado`);
  exige(loDeAntes(r), 'K15', `${donde}: lo que llovió antes de enero no es lo que dice su frase, o un año dibujado la desmiente`);
  exige(!r.precio || (susPrecios(r) && r.precio.frase && !CAUSA.test(r.precio.frase)), 'K15', `${donde}: los precios no separan los años de lluvia de los demás, no dicen de qué mes son los soles, o su frase cuenta una causa`);
  exige(conApuesta(r.ahora, r.umbral), 'K15', `${donde}: este año pasó la raya y no dice cómo salió lo que se escribió antes, o no la pasó y lo dice`);
}
