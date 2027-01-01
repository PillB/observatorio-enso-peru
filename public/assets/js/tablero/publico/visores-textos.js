// Lo que la página dice de cada visor: de cuándo es, si llegó tarde, si su precio se está revisando y por qué falta uno.
// Lee los datos ya puestos, así que se carga después de ellos (visores.js).
import { texto } from '../visores/base.js';
import { ABIERTA, D, NOTAS, Nom, RET, SIN_HOY, enRevision, estado, fecha, lista, precioDe, soles } from '../visores/datos.js';
import { V as TODOS } from '../visores/visores.js';

/** Solo quedan las escenas que tienen con qué contarse; un visor sin ninguna no está listo. */
export const quedan = (visores) => visores.map((v) => ({ ...v, escenas: (v.escenas ?? []).filter((s) => s.si === undefined || s.si) })).map((v) => ({ ...v, listo: Boolean(v.listo) && v.escenas.length > 0 }));
export const VISORES = quedan(TODOS);
const DATO = { medido: 'Medido', pasado: 'Lo que ya pasó otras veces', prueba: 'Pruebas propias', supuesto: 'Supuesto, no medido' };
export const AYUDA = {
  motor: 'Toque un tubo para abrirlo o cerrarlo.', rios: 'Arrastre el mapa para girarlo.', capas: 'Cuando haya un alfiler, toque el mapa para moverlo.',
  bloques: 'Arrastre para girar. Toque una ciudad para ver sus precios.', red: 'Toque una pieza para ver con qué se conecta.', tablero: 'Toque una señal para ver qué es.',
  quiebre: 'Arrastre para girar. Toque una columna.', loma: 'Toque un cultivo para ver sus límites.', bifurca: 'Toque un hilo para ver qué alimento fue y cómo terminó.', cascada: '',
};
export const plano = (t) => t.replace(/<[^>]+>/g, '');

const esPrecio = (id) => /^(s_)?precio$/.test(id);
/** De cuándo es lo que se ve. Manda el dato más viejo de los que usa. Un precio en revisión se dice con su nota, no dos veces. */
export function edad(v, s) {
  const b = (s?.usa ?? v.usa ?? []).map((id) => ({ id, ...(D.bloques[id] ?? {}), e: estado(id) }));
  return {
    hasta: v.fecha ?? b.map((x) => x.hasta).filter(Boolean).sort()[0] ?? null,
    tarde: b.filter((x) => x.e === 'tarde' && !(RET?.lima && esPrecio(x.id))),
    falta: b.filter((x) => x.e === 'falta'),
  };
}
export const revision = (v, s) => enRevision(precioDe(v, s));
const cuando = (v, e) => (e.tarde.length ? 'atrasado: último dato del' : v.fecha ? 'revisadas el' : 'datos al');
export function sello(v, s) {
  const e = edad(v, s), que = s?.marca ?? v.dato;
  return {
    texto: [DATO[que] ?? DATO.medido, e.hasta && `${cuando(v, e)} ${fecha(e.hasta)}`, revision(v, s) && 'en revisión'].filter(Boolean).join(' · '),
    clase: e.tarde.length ? 'tarde' : revision(v, s) ? 'rev' : que,
  };
}
/** Con datos atrasados la página no dice «hoy»: dice de qué día es. */
function sinHoy(t, v, s) {
  const e = edad(v, s), r = SIN_HOY(precioDe(v, s));
  if (!e.tarde.length && !r) return t;
  const f = fecha(r ?? e.hasta, false);
  return t.replace(/\bde hoy\b/g, `del ${f}`).replace(/\bHoy\b/g, `Al ${f}`).replace(/\bhoy\b/g, `al ${f}`);
}
/** Un texto del visor con lo que su dibujo muestra en este momento. */
export const T = (v, x, h, s) => sinHoy(texto(x, h) ?? '', v, s);
export const avisos = (v) => edad(v).tarde.map((x) => x.aviso ?? `${x.t}: el último dato es del ${fecha(x.hasta)}.`).join(' ');

/** Por qué un visor no tiene qué mostrar, con el nombre de lo que no llegó. */
export function porque(v) {
  const f = edad(v).falta.map((x) => x.t).filter(Boolean);
  return `${f.length ? `No llegó: ${lista(f)}.` : 'Lo que llegó no alcanza para dibujarlo.'} Volverá solo cuando llegue el dato. Los visores que sí tienen datos siguen abiertos.`;
}

const dias = (n) => `${n} ${n === 1 ? 'día' : 'días'}`;
const semana = () => (ABIERTA ? ` Aparte, semana incompleta: ${soles(ABIERTA.precio)}, ${dias(ABIERTA.dias)} al ${fecha(ABIERTA.a)}.` : '');
function precioHasta(hasta) {
  if (RET?.lima) return `Precio de semanas completas, hasta el ${fecha(hasta)}; el más nuevo se está revisando.`;
  return estado('precio') === 'tarde' ? `Precio atrasado, última semana completa al ${fecha(hasta)}.` : `Precio de semanas completas, hasta el ${fecha(hasta)}.`;
}
/** El renglón de arriba: de qué alimento y de cuándo es su precio; en ``mas``, la semana a medias y por qué se muestra ese. */
export function encabezado() {
  const hasta = D.bloques.precio?.hasta;
  if (!hasta) return { texto: `${Nom} en Lima. Sin dato de precio.`, mas: '', tarde: true };
  const a = D.alimento, elegido = a.elegido === 'auto' && a.pct > 0 ? ` Se muestra ${a.g === 'f' ? 'la' : 'el'} ${a.n} porque, entre lo que más entra a Lima, es el alza que más pesa.` : '';
  return { texto: `${Nom} en Lima. ${precioHasta(hasta)}`, mas: `${semana()}${elegido}`, tarde: estado('precio') !== 'bien' };
}
/** Precios que se están revisando y semanas que no entraron: se dice antes de mirar. */
export function ojo() {
  const o = RET?.otros ?? [], uno = (x) => `${x.n}${x.precio !== null ? `, ${soles(x.precio)}` : ''} (${fecha(x.hasta)})`;
  const revisan = o.length && `En revisión, con su último precio bueno: ${lista([...o.slice(0, 3).map(uno), o.length > 3 && `${o.length - 3} más`])}.`;
  const todo = [revisan, ...NOTAS].filter(Boolean);
  return todo.length ? `Ojo. ${todo.join(' ')}` : '';
}
