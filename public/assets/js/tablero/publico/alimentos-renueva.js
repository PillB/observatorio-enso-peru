// De dónde trae «Alimentos» sus archivos y cómo los renueva con la página abierta: cada 15 minutos, y al volver a la pestaña.
// Lo recién leído llega por data/alimentos/ (functions/_lib/alimentos-datos.js); si no responde, sirve la copia publicada con el sitio.
// Una renovación que falla deja lo que ya se veía. Cada cuánto lee el robot y qué hace si una fuente falla: docs/tablero/alimentos-periodos.md.
import { html } from '../../lib/dom.js';
import { chip } from '../piezas.js';
import { cuandoFue, fechaConAno, hace, HORA, horasDesde } from '../tiempo.js';
import { revisa } from './alimentos-documento.js';
import { revisaGenerales } from './alimentos-indicadores.js';
import { revisaPeriodos } from './alimentos-periodos.js';
import { pide } from './dengue-geo.js';

export const CADA = HORA / 4;
/** GitHub puede tener el turno en espera: recién pasada una hora sin revisar se dice que está atrasado. */
const TARDE = 1;
const ESQUEMA_E = 'tablero-alimentos-estado/1';

/** El estado de las fuentes, o falla: sin él la página sigue y dice que no sabe cuándo se revisó. */
export function revisaEstado(x) {
  const bien = x?.schema === ESQUEMA_E && Number.isFinite(Date.parse(x.revisado)) && Array.isArray(x.fuentes) && x.fuentes.every((f) => f.id && f.nombre && f.publica && (!f.falla || (f.falla.que && Number.isFinite(Date.parse(f.falla.desde)))));
  if (!bien) throw new Error('estado.json no se puede usar: vino con otro formato');
  return x;
}

const deAhora = async (nombre, lee) => lee(await pide(`data/alimentos/${nombre}`));
/** Al abrir: lo recién leído y, si no llega o no se entiende, la copia del sitio. */
const oCopia = (nombre, lee) => deAhora(nombre, lee).catch(async () => lee(await pide(`assets/tablero/alimentos/${nombre}`)));
/** Un archivo que completa la página: si no llega o no se entiende, lo demás sigue y se dice cuál faltó. */
const opcional = (promesa) => promesa.then((es) => ({ es, falla: '' }), (e) => ({ es: null, falla: e.message }));

const losOtros = (de) => [opcional(de('periodos.json', revisaPeriodos)), opcional(de('generales.json', revisaGenerales)), opcional(deAhora('estado.json', revisaEstado))];

/** Para abrir la página: sin los precios no hay página, y falla. */
export async function trae() {
  const [base, per, extra, estado] = await Promise.all([oCopia('precios.json', revisa), ...losOtros(oCopia)]);
  return { base, per, extra, estado };
}
/** Con la página abierta: sin la copia, que puede ser más vieja que lo que se ve. */
async function traeOtra() {
  const [base, per, extra, estado] = await Promise.all([opcional(deAhora('precios.json', revisa)), ...losOtros(deAhora)]);
  return { base: base.es, per, extra, estado };
}

/** Nunca se retrocede: si la rama no responde, el sitio contesta con la copia que se publicó, de un día anterior. */
const sirve = (nuevo, antes, dia) => Boolean(nuevo) && (!antes || dia(nuevo) >= dia(antes));
const extraido = (x) => x.extraido, revisadoEl = (x) => x.revisado;
const mejor = (antes, llega, de) => (sirve(llega.es, antes.es, de) ? llega : antes);
/** Lo que llegó, sin perder lo que ya había de lo que no llegó o vino más viejo. */
export const junta = (antes, llega) => ({ base: sirve(llega.base, antes.base, extraido) ? llega.base : antes.base, per: mejor(antes.per, llega.per, extraido), extra: mejor(antes.extra, llega.extra, extraido), estado: mejor(antes.estado, llega.estado, revisadoEl) });

/** Una pestaña puede quedar abierta días. ``mira`` vuelve a escribir la página, haya llegado algo nuevo o no: una fuente también se atrasa sola. */
export function vigila({ caja, llega, mira }) {
  let ultima = Date.now();
  const renueva = async () => {
    ultima = Date.now();
    llega(await traeOtra()); // no falla: lo que no llegó viene vacío y sigue lo que se veía
    if (caja.isConnected) mira();
  };
  const toca = () => {
    if (!caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', toca); return undefined; }
    if (document.hidden) return undefined;
    return Date.now() - ultima >= CADA ? renueva() : mira();
  };
  const cada = setInterval(toca, CADA);
  document.addEventListener('visibilitychange', toca);
}

// --- Lo que se escribe --------------------------------------------------------------------------------------------------------

const dia = (iso) => iso.slice(0, 10);
const conFalla = (estado) => estado.fuentes.filter((f) => f.falla);

/** «Fuentes revisadas hace 12 min». La nota dice, por fuente, cada cuánto publica y hasta cuándo llega. */
export function revisado({ estado, ahora }) {
  const boton = html`<button type="button" class="tb-i" data-explica="alimentos:revisado" aria-label="Nota: cuándo se revisó cada fuente">i</button>`;
  if (!estado.es) return html`<p class="tb-nota ali-revisado" data-desde="1">No se sabe cuándo se revisaron las fuentes. <span data-desde="2">Cada dato lleva su fecha.</span> ${boton}</p>`;
  const horas = horasDesde(estado.es.revisado, ahora), fallan = conFalla(estado.es);
  return html`<p class="tb-nota ali-revisado" data-desde="1">${horas > TARDE ? html`${chip('atrasado', 'Atrasado')} ` : ''}Fuentes revisadas <time datetime="${estado.es.revisado}">${hace(horas)}</time>.${fallan.length ? html` <strong>${fallan.map((f) => `${f.nombre}: ${f.falla.que.toLowerCase()}`).join('. ')}.</strong> Sigue lo último que se leyó.` : ''} ${boton}</p>`;
}

const deFuente = (f, ahora) => `${f.falla ? `${f.falla.que}, desde ${cuandoFue(f.falla.desde, ahora)}. ` : ''}${f.hasta ? `Llega al ${fechaConAno(dia(f.hasta), ahora)}. ` : ''}Publica ${f.publica}.`;
export function notaDeRevisado({ base, estado, ahora }) {
  const lineas = estado.es ? estado.es.fuentes.map((f) => [f.nombre, deFuente(f, ahora)]) : [['Falta', 'No llegó el registro de la revisión.']];
  return { titulo: 'Cuándo se revisa cada fuente', lineas: [['Cada cuánto', 'Se pregunta a cada fuente cada 15 minutos, y se lee entera si trae algo nuevo. Un dato no cambia más seguido de lo que su fuente publica.'], ...lineas, ['El último mes', `Se calculó el ${fechaConAno(base.extraido, ahora)}. El mes nuevo entra cuando pasaron 10 días y 3 de cada 4 ciudades tienen precio de 3 días; antes se ve el anterior, completo.`]] };
}
