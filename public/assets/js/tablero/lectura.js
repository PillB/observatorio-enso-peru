// Cómo se lee: tamaño, contraste, letra, espacio y movimiento. Cada persona lo elige en «Personalizar» y queda en su vista (preferencias.js).
// Aquí se decide qué vale y se ponen atributos en <html>; los colores y las letras están en tablero-lectura.css. Nada de esto cambia un dato.
import { html } from '../lib/dom.js';

/** De la letra, en tanto por ciento. Hasta el doble (WCAG 1.4.4). */
export const TAMANOS = [90, 100, 115, 130, 150, 200];
const NORMAL = 100;
/** Con más espacio entre letras cada renglón ocupa más: las secciones se apilan antes. */
const MAS_ESPACIO = 1.25;

const esObjeto = (x) => Boolean(x) && typeof x === 'object' && !Array.isArray(x);
const VALE = {
  tamano: (x) => x !== NORMAL && TAMANOS.includes(x),
  contraste: (x) => x === 'mas' || x === 'no', // «no»: el equipo pide más contraste y aquí se quitó
  letra: (x) => x === 'legible',
  espacio: (x) => x === 'mas',
  quieto: (x) => x === true,
};
/** Solo lo que se entiende y no es lo de siempre. Lo que no se entiende se deja, y lo demás queda. */
export const revisaLectura = (x) => (esObjeto(x) ? Object.fromEntries(Object.keys(VALE).filter((k) => Object.hasOwn(x, k) && VALE[k](x[k])).map((k) => [k, x[k]])) : {});

/** Pone una opción; ``undefined``, la de siempre. */
export const conLectura = (lectura, que, valor) => revisaLectura({ ...lectura, [que]: valor });
/** El tamaño que sigue, para arriba (1) o para abajo (-1). En el último se queda. */
export function otroTamano({ tamano = NORMAL }, paso) {
  return TAMANOS[Math.min(TAMANOS.length - 1, Math.max(0, TAMANOS.indexOf(tamano) + paso))];
}

// --- Las reglas de la página que dependen de su ancho o de su alto ---------------------------------------------------

/** ``consulta`` como si la ventana fuera ``k`` veces más chica: es lo que hace el navegador al agrandar una página. Un máximo termina justo donde
 * empieza el mínimo que le sigue: 1099 px y 1100 px no pueden dejar un hueco entre los dos. */
export const porEscala = (consulta, k) => (k === 1 ? consulta : consulta.replace(/(min|max)(-(?:width|height):\s*)([\d.]+)px/g, (_, cual, medio, n) => `${cual}${medio}${+(cual === 'min' ? n * k : (Number(n) + 1) * k - 0.02).toFixed(2)}px`));

/** Cuánto se achica la ventana para esas reglas. Con letra más chica no cambian: un teléfono no pasa a tres columnas. */
export const escalaDe = ({ tamano = NORMAL, espacio }) => Math.max(1, tamano / 100) * (espacio ? MAS_ESPACIO : 1);

/** Las reglas @media de una hoja, también las que van dentro de otra. */
function* medias(reglas) {
  for (const r of reglas) {
    if (r.media) yield r;
    if (r.cssRules) yield* medias(r.cssRules);
  }
}

// --- En la página ---------------------------------------------------------------------------------------------------

/** ``ventana``: la del navegador. ``alCambiar``: el equipo cambió lo que pide, o la ventana pasó de un lado al otro de una consulta. */
export function lectura({ ventana = globalThis, alCambiar = () => {} } = {}) {
  const doc = ventana.document, raiz = doc.documentElement, eran = new WeakMap(), oyen = new Set();
  const pideQuieto = ventana.matchMedia('(prefers-reduced-motion: reduce)'), pideContraste = ventana.matchMedia('(prefers-contrast: more)');
  let elegida = {}, escala = 1, estabaQuieto = pideQuieto.matches;

  function estira() {
    for (const hoja of doc.styleSheets) {
      for (const r of medias(hoja.cssRules)) {
        if (!eran.has(r)) eran.set(r, r.media.mediaText);
        const va = porEscala(eran.get(r), escala);
        if (r.media.mediaText !== va) r.media.mediaText = va;
      }
    }
  }

  const pone = (que, valor) => { if (valor) raiz.dataset[que] = valor; else delete raiz.dataset[que]; };
  const enQuieto = () => pideQuieto.matches || Boolean(elegida.quieto);
  const conContraste = () => (elegida.contraste ? elegida.contraste === 'mas' : pideContraste.matches);

  /** Se quita con el mismo gesto de un equipo que lo pide y de una persona que lo elige. */
  function avisa() {
    if (enQuieto() === estabaQuieto) return;
    estabaQuieto = enQuieto();
    for (const f of oyen) f();
  }

  /** ``entera``: si la pantalla es la de una persona. En el Modo sala y en papel, que tienen sus propias medidas, solo quedan el contraste y el movimiento. */
  function aplica(nueva = elegida, entera = true) {
    elegida = nueva;
    const { tamano = NORMAL, letra, espacio } = entera ? elegida : {};
    pone('contraste', conContraste() && 'mas');
    pone('quieto', enQuieto() && 'si');
    pone('letra', letra);
    pone('espacio', espacio);
    pone('tamano', tamano === NORMAL ? '' : String(tamano));
    const va = escalaDe({ tamano, espacio });
    pone('amplia', va > 1 && 'si');
    if (va !== escala) { escala = va; estira(); }
    avisa();
  }

  /** Una hoja que llega después, la de una página pública, también se ajusta. */
  doc.addEventListener('load', (ev) => { if (escala !== 1 && ev.target.rel === 'stylesheet') estira(); }, true);
  for (const pide of [pideQuieto, pideContraste]) pide.addEventListener('change', () => { aplica(); alCambiar(); });

  return {
    aplica,
    /** Como ``matchMedia('(prefers-reduced-motion: reduce)')``, y cuenta también lo elegido aquí. */
    quieto: { get matches() { return enQuieto(); }, addEventListener: (_, f) => oyen.add(f) },
    /** ``consulta`` sobre la ventana, con la letra que se eligió. */
    cumple: (consulta) => ventana.matchMedia(porEscala(consulta, escala)).matches,
    /** Qué pide el equipo, para decirlo en la ventana. */
    pide: () => ({ quieto: pideQuieto.matches, contraste: pideContraste.matches }),
  };
}

// --- En «Personalizar» -----------------------------------------------------------------------------------------------

/** ``pide`` y ``elegido`` del contraste a lo que se guarda: lo que ya da el equipo no se guarda. */
export const contrasteDe = (puesta, pide) => (puesta === pide ? undefined : puesta ? 'mas' : 'no');
export const NOMBRE_LECTURA = {
  contraste: ['Más contraste', 'Texto casi negro sobre blanco, o casi blanco sobre negro. Los colores del semáforo siguen siendo los mismos; el rojo de los rótulos es más oscuro.'],
  letra: ['Letra que distingue mejor I, l y 1', 'Atkinson Hyperlegible, hecha con el Braille Institute para personas con baja visión.'],
  espacio: ['Más espacio entre letras y renglones', 'Puede ayudar a algunas personas con dislexia; a otras las hace leer más lento. Pruebe y quédese con lo que le sirva.'],
  quieto: ['Sin movimiento', 'La cinta de avisos no corre y nada se desliza.'],
};
const puesta = { contraste: (l, pide) => (l.contraste ? l.contraste === 'mas' : pide.contraste), quieto: (l, pide) => Boolean(l.quieto) || pide.quieto, letra: (l) => Boolean(l.letra), espacio: (l) => Boolean(l.espacio) };

function casilla(que, lec, pide) {
  const [nombre, nota] = NOMBRE_LECTURA[que], fijo = que === 'quieto' && pide.quieto;
  return html`<label class="tb-ver tb-lee"><input type="checkbox" data-lectura="${que}" aria-describedby="lee-${que}" ${puesta[que](lec, pide) ? html`checked` : ''} ${fijo ? html`disabled` : ''}> <span>${nombre}</span></label>
    <p class="tb-nota" id="lee-${que}" data-desde="2">${nota}${pide[que] ? ' Su equipo lo pide.' : ''}</p>`;
}

/** El grupo de la ventana. Los botones no se apagan con ``disabled`` en el extremo: perderían el foco de quien los aprieta. */
export function grupoLectura(lec, pide) {
  const { tamano = NORMAL } = lec, va = TAMANOS.indexOf(tamano);
  const boton = (paso, signo, dice, borde) => html`<button type="button" class="tb-btn tb-mueve" data-agranda="${paso}" aria-label="${signo}: ${dice}" title="${dice}" ${borde ? html`aria-disabled="true"` : ''}><span aria-hidden="true">${signo}</span></button>`;
  return html`<section class="tb-grupo-p tb-lectura"><h3>Lectura</h3>
    <div class="tb-tamano"><span>Tamaño de la letra: <b>${tamano} %</b></span><span class="tb-mueven">${boton(-1, 'A−', 'Letra más chica', !va)}${boton(1, 'A+', 'Letra más grande', va === TAMANOS.length - 1)}</span></div>
    <p class="tb-nota" data-desde="3">Si lo agrandado no entra, la página se desliza y las secciones van una debajo de otra.</p>
    ${Object.keys(NOMBRE_LECTURA).map((que) => casilla(que, lec, pide))}
    <p class="tb-nota" data-desde="3">La letra nunca baja del tamaño que todavía se lee: en una pantalla chica, 90 % puede verse casi igual. «Volver a la vista original» no cambia estas opciones. En el Modo sala valen el contraste y el movimiento. En papel, ninguna.</p></section>`;
}
