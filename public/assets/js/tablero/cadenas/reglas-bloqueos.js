// K19: qué pasó con la comida de la ciudad que queda detrás de un cierre por protesta.
import { CAUSA, dentro, enLima, enlaceWeb, EPISODIOS, exige, firmado, num, ordenados, unicos } from './reglas-base.js';

/** El cierre de pocos días y el de semanas van siempre juntos: con uno solo, se creería que los cierres no importan, o que todos encarecen. Por eso no se acepta ni una
 *  clave de menos ni una de más. */
const DIAS = ['frase', 'evidencia', 'valor', 'rango', 'episodios', 'ciudades', 'desde', 'hasta'];
const SEMANAS = ['frase', 'evidencia', 'bloqueadas', 'ciudades', 'precioQuieto', 'sinInformar', 'desde', 'hasta'];
const trae = (x, claves) => x !== null && typeof x === 'object' && Object.keys(x).toSorted().join() === claves.toSorted().join();
const MES = /^\d{4}-(0[1-9]|1[0-2])$/;
const unTramo = (x, hoy) => [x.desde, x.hasta].every((m) => MES.test(m)) && x.desde < x.hasta && x.hasta <= hoy.slice(0, 7);
const noSeVe = ({ evidencia, rango: [de, a], valor }) => evidencia === 'no-se-ve' && ordenados([de, valor, a]) && dentro(0, [de, a]);
/** Todas las ciudades bloqueadas, también las que no subieron, las que repetían el precio de semanas atrás y las que dejaron de informar. */
const estanTodas = ({ bloqueadas, ciudades, precioQuieto, sinInformar }) => ciudades.every((c) => c.nombre && Number.isInteger(c.valor)) && ordenados(ciudades.map((c) => -c.valor))
  && unicos([...ciudades.map((c) => c.nombre), ...precioQuieto, ...sinInformar]) && ciudades.length + precioQuieto.length + sinInformar.length === bloqueadas;
/** La frase cuenta las ciudades que pasaron de tanto y las nombra a todas, y dice entre qué cifras quedaron las demás. Con un ejemplo de cada lado, los lectores preguntaban cuántas; «3 de cada 10» se leería como lo que
 *  pasaría en la próxima. La que repetía su precio oficial va aparte, sin cifra: entre «las demás» se leería que ahí no subió. */
const LETRAS = ['ninguna', 'una', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez', 'once', 'doce'],
  CUENTA = /el precio oficial .*?subió más de (\d+) % .* en (\p{L}+) de (\p{L}+) ciudades: ([^.]+)\.(.*) En las otras (\p{L}+), el precio oficial quedó de (\S+) a (\S+) %\./u;
const lista = (l) => l.map((c) => c.nombre ?? c).join(', ').replace(/, ([^,]+)$/, ' y $1'), signo = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}`;
const quieto = (l) => (l.length > 0 ? ` En ${lista(l)} ese precio casi no se actualizó, pero lo que pagaron las familias sí subió más que en el norte y el centro.` : '');
function suCuenta({ frase, ciudades, precioQuieto }) {
  const [, corte, ...dice] = CUENTA.exec(frase) ?? [], pasan = ciudades.filter((c) => c.valor > Number(corte)), demas = ciudades.slice(pasan.length);
  return demas.length > 0 && dice.join('|') === [LETRAS[pasan.length], LETRAS[ciudades.length + precioQuieto.length], lista(pasan), quieto(precioQuieto), LETRAS[demas.length], signo(demas.at(-1).valor), signo(demas[0].valor)].join('|');
}
const lasQueCallaron = ({ frase, sinInformar: l }) => l.length === 0 || frase.endsWith(` ${lista(l)} ${l.length > 1 ? 'dejaron' : 'dejó'} de informar.`);
function pocosDias(dias, donde) {
  exige(noSeVe(dias) && dias.episodios >= EPISODIOS['no-se-ve'] && num(dias.ciudades), 'K19', `${donde}: con pocos días no se ve nada, y su rango deja fuera el cero o no dice de cuántos casos sale`);
  exige(/no se ve/iu.test(dias.frase) && !CAUSA.test(dias.frase) && !/\d/u.test(dias.frase), 'K5', `${donde}: con pocos días no se ve, y su frase no lo dice así: «${dias.frase}»`);
}
function variasSemanas(semanas, donde) {
  exige(semanas.evidencia === 'cuenta' && estanTodas(semanas), 'K19', `${donde}: con semanas es un solo caso, con todas las ciudades bloqueadas, de la que más subió a la que menos`);
  exige(suCuenta(semanas) && lasQueCallaron(semanas), 'K19', `${donde}: la frase no cuenta cuántas ciudades subieron, cuáles, entre qué cifras quedaron las demás o cuáles dejaron de informar: «${semanas.frase}»`);
}
export function bloqueos(x, doc) {
  const donde = `lo que pasa detrás de un cierre, «${x.id}»`, hoy = enLima(doc.generado), { dias, semanas } = x;
  exige(doc.bloqueos.length === 1 && trae(x, ['id', 'firma', 'fuentes', 'dias', 'semanas']) && trae(dias, DIAS) && trae(semanas, SEMANAS), 'K19', `${donde}: los días y las semanas van juntos, una sola vez y sin nada más`);
  exige(firmado(x) && x.fuentes.length > 0 && x.fuentes.every((f) => f.institucion && enlaceWeb(f.url)), 'K19', `${donde}: no dice de quién son sus datos o quién lo revisó aparte`);
  exige(unTramo(dias, hoy) && unTramo(semanas, hoy), 'K19', `${donde}: no dice de qué mes a qué mes, o todavía no termina`);
  pocosDias(dias, donde);
  variasSemanas(semanas, donde);
}
