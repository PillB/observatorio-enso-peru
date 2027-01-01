// La historia de un alimento en pocos pasos: de dónde venía, a quién le tocaba, desde cuándo manda menos, quién lo cubrió y qué costó. Cada paso sale de la
// cuenta de esa semana, así que con otros datos se cuenta otra historia, o una más corta. Ninguno dice por qué.
import { soles, toneladas } from '../publico/alimentos-modelo.js';
import { fechaCorta, MES, sumaDias } from '../tiempo.js';
import { aviso, GRAVE, sigueLlegando } from './origen-caminos.js';
import { enDias } from './origen-dice.js';
import { corte, cubierto, falto, primera, racha, salto } from './origen-modelo.js';
import { conArticulo, elKilo, laZona, nombresDe, quienes } from './origen-nombres.js';

const MESES = { ene: 'enero', feb: 'febrero', mar: 'marzo', abr: 'abril', may: 'mayo', jun: 'junio', jul: 'julio', ago: 'agosto', set: 'setiembre', oct: 'octubre', nov: 'noviembre', dic: 'diciembre' };
const enLapso = (n) => (n === 1 ? 'en la última semana' : `en las últimas ${n} semanas`);
const mesDe = (fecha) => MESES[MES[Number(fecha.slice(5, 7)) - 1]];
/** Un lugar «toma la posta» si al empezar suele mandar menos de esta parte de su mejor semana. */
const POCO = 0.5;

function empieza({ origen: o, lista, nombre }, n) {
  const i = primera(n), c = corte(o, lista, i, n), van = c.deptos.filter((d) => d.hay > 0).sort((a, b) => b.hay - a.hay).slice(0, 2);
  return c.hay === null || !van.length ? [] : [{ titulo: 'De dónde venía', texto: `En ${mesDe(o.semanas[i])}, ${conArticulo(nombre)} venía sobre todo de ${nombresDe(van)}.`, i, puesta: van[0].lugar }];
}

/** Cuándo suele entrar el lugar que hoy manda menos. Si manda parejo todo el año no hay relevo que contar. */
function relevo(z) {
  const mejor = Math.max(...z.usual.map((v) => v ?? 0)), i = z.usual.findIndex((v) => v !== null && v >= POCO * mejor);
  return (z.usual[0] ?? mejor) < POCO * mejor ? { i, mejor } : null;
}
function leToca(z, o, n) {
  const r = relevo(z);
  return r ? [{ titulo: 'A quién le tocaba', texto: `Desde ${mesDe(o.semanas[r.i])} suele entrar ${laZona(z)}, con hasta ${toneladas(r.mejor)} en su mejor semana.`, i: Math.max(primera(n), r.i), puesta: z.lugar }] : [];
}
/** Desde cuándo manda menos de la mitad; si no es una racha, cuánto menos mandó en lo que se está mirando. */
function mandaMenos(z, o, c) {
  const r = racha(z, c.i), i = c.i - r + 1, menos = c.bajaron[0];
  if (r > 1) return { titulo: 'Desde cuándo manda menos', texto: `Desde la semana del ${fechaCorta(sumaDias(o.semanas[i], -6))}, ${laZona(z)} manda menos de la mitad de lo usual: esa semana, ${toneladas(z.serie[i])} de ${toneladas(z.usual[i])}.`, i, puesta: z.lugar };
  return { titulo: 'Quién mandó menos', texto: `Lo que más faltó es de ${laZona(z)}: llegaron ${toneladas(menos.hay)} ${enLapso(c.n)}, y suelen llegar ${toneladas(menos.usual)}.`, i: c.i, puesta: z.lugar };
}

/** Las dos sumas van dichas: «5 de cada 10» sin decir de qué se lee contra lo que faltó en total, que es menos. */
function cubren(c) {
  if (!c.subieron.length) return 'Nadie mandó más que de costumbre: el hueco quedó entero.';
  return `Unos dejaron de mandar ${toneladas(c.faltaron)}. ${quienes(c.subieron)} ${c.subieron.length > 1 ? 'pusieron' : 'puso'} ${toneladas(c.demas)} más que de costumbre: ${cubierto(c) || 'menos de 1'} de cada 10.`;
}
function termina(c, hasta) {
  const i = c.i;
  if (falto(c)) return [{ titulo: 'Quién lo cubrió', texto: cubren(c), i, puesta: c.subieron[0]?.lugar ?? '' }];
  return [{ titulo: `Hasta el ${fechaCorta(hasta)}`, texto: `No faltó: ${enLapso(c.n)} llegaron ${toneladas(c.hay)}; en esta época suelen llegar ${toneladas(c.usual)}.`, i, puesta: '' }];
}
/** Los días de después de la última semana, solo si el precio saltó en ellos: si no, no son noticia. */
const siguen = ({ precio, nodo: { sueltos: l } }, i) => (l?.length && salto(precio) ? [{ titulo: 'Los días siguientes', texto: enDias(l), i, puesta: '', dias: l }] : []);
function cuesta({ precio: { reciente: r } }, i) {
  return r ? [{ titulo: 'Y el precio', texto: `E${elKilo(r.variedad).slice(1)} pasó de ${soles(r.antes.valor)} el ${fechaCorta(r.antes.fecha)} a ${soles(r.valor)} el ${fechaCorta(r.fecha)}.`, i, puesta: '' }] : [];
}

const enUno = ({ titulo, donde, otra }, sigue) => [titulo, sigue, donde, otra].filter(Boolean).join(' ');
/** Las vías cortadas cierran la historia, si pesan: deja de ser lo que pasó y pasa a ser dónde mirar. Aquí se cierran las compuertas. */
const vias = ({ cortes: x, nombre, nodo }, i) => (x && x.parte >= GRAVE ? [{ titulo: `Y las vías, al ${fechaCorta(x.fecha)}`, texto: enUno(aviso(x, nombre), sigueLlegando(nodo.sueltos, nombre)), i, puesta: '', hoy: true }] : []);

/** Los pasos, en orden de semanas: cada uno dice qué semana y qué lugar se miran. ``a``: el alimento como lo prepara pantalla.js. */
export function pasos(a, n) {
  const o = a.origen, ultima = o.semanas.length - 1, c = corte(o, a.lista, ultima, n);
  if (c.hay === null) return [];
  const z = falto(c) && o.departamentos.find((d) => d.lugar === c.bajaron[0].lugar);
  const suyos = z ? [...leToca(z, o, n), mandaMenos(z, o, c)].sort((x, y) => x.i - y.i) : [];
  return [...empieza(a, n), ...suyos, ...termina(c, o.semanas[ultima]), ...siguen(a, ultima), ...cuesta(a, ultima), ...vias(a, ultima)];
}
