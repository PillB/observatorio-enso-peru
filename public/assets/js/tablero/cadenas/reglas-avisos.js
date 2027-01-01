// K14: un precio que saltó.
import { CAUSA, dias, enLima, esFecha, exige, firmado, ordenados } from './reglas-base.js';

/** Un precio saltó. La frase cuenta qué pasó otras veces con otras verduras: no puede nombrar al que saltó, porque se leería como una promesa sobre él, y lleva al
 *  lado lo que pasa en una semana cualquiera, sin lo que nadie sabe si 5 de cada 10 es mucho. Vale una semana, que es lo que se contó. */
const UNA_SEMANA = 7, SALTA = 1.5;
const sinTildes = (t) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const deCadaDiez = (x) => x?.length === 3 && ordenados([0, x[1], x[0], x[2], 10]);
const conCasos = (c) => c?.casos > 0 && c.verduras > 0 && [c.desde, c.hasta, c.hecha].every(esFecha) && c.desde < c.hasta && c.hasta < c.hecha;
const conLoUsual = (x) => [x.despues?.baja, x.despues?.sube].every(deCadaDiez) && ordenados([0, x.cualquiera?.baja, 10]) && ordenados([0, x.cualquiera?.sube, 10]);
const esSalto = ({ salto, ahora }) => esFecha(salto?.fecha) && salto.veces >= SALTA && esFecha(ahora?.fecha) && ahora.veces > 0;
const enSuSemana = (x, hoy) => esFecha(x.hasta) && x.salto.fecha < x.desde && dias(x.desde, x.hasta) === UNA_SEMANA && x.desde <= x.ahora.fecha && x.ahora.fecha <= hoy && hoy <= x.hasta;
const deOtras = (x) => x.alimento && x.frase?.includes(`otras ${x.cuenta.verduras} verduras`) && !sinTildes(x.frase).includes(x.alimento) && !CAUSA.test(x.frase);
export function aviso(x, doc) {
  const donde = `el aviso «${x.id}»`, n = doc.nodos.find((m) => m.id === x.nodo);
  exige(x.clase === 'alza' && x.evidencia === 'cuenta' && firmado(x), 'K14', `${donde} no es un alza, no dice que es una cuenta o no trae la firma de quien la revisó aparte`);
  exige(conCasos(x.cuenta) && conLoUsual(x), 'K14', `${donde} no dice cuántos casos, de cuándo a cuándo, o qué pasa en una semana cualquiera`);
  exige(deOtras(x), 'K14', `${donde} no dice que habla de otras verduras, nombra al que saltó o cuenta una causa: «${x.frase}»`);
  exige(esSalto(x) && enSuSemana(x, enLima(doc.generado)), 'K14', `${donde} no saltó, o ya pasó la semana que vale`);
  exige(n?.grupo === 'precio' && n.reciente?.fecha >= x.salto.fecha, 'K14', `${donde} habla de un alza que el precio de la página no muestra`);
}
