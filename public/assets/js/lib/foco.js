// El foco del teclado y lo que estaba desplegado, a salvo de un redibujo.
//
// Una vista que se pinta de nuevo entera (innerHTML) borra el control que la persona acaba de pulsar: el foco cae en
// <body>, el lector de pantalla pierde su lugar y la siguiente tecla Tab empieza en otra parte. El mapa de alertas
// guardaba una lista de los controles que sabía devolver, y cada botón nuevo (las vistas, las capas, «Quitar filtros»,
// las cuencas) quedaba fuera (25-12-2026). Aquí la seña sale del control mismo, así que uno nuevo entra solo.

import { $, $$ } from './dom.js';

const dentroDe = (el) => (el.contains(document.activeElement) && document.activeElement !== el ? document.activeElement : null);

/** Cómo encontrar un control después de redibujar: su id, o su etiqueta con sus datos (``data-*``). Los textos de los
 * cuadros (``data-tip``) cambian con la hora y no cuentan. */
export function senal(c) {
  if (c.id) return `#${CSS.escape(c.id)}`;
  const datos = [...c.attributes].filter((a) => a.name.startsWith('data-') && a.name !== 'data-tip')
    .map((a) => `[${a.name}="${CSS.escape(a.value)}"]`).join('');
  return `${c.localName}${c.classList.length ? `.${CSS.escape(c.classList[0])}` : ''}${datos}`;
}

/** Recuerda el control con foco dentro de ``el``. Devuelve una función que, ya redibujado, dice cuál es ahora: el que
 * tiene la misma seña (entre varios, el del mismo texto), o null si ya no está. */
function recuerdaFoco(el) {
  const c = dentroDe(el);
  if (!c) return () => null;
  const sena = senal(c), texto = c.textContent.trim(), conDatos = sena.includes('[') || sena.startsWith('#');
  return () => {
    const varios = $$(sena, el);
    return varios.find((x) => x.textContent.trim() === texto) || (conDatos && varios[0]) || null;
  };
}

/** La clave de lo que se despliega: su ``data-abre`` o, en «Cómo leer esto» (leer.js), su ``data-leer``. */
const clave = (d) => d.dataset.abre || d.dataset.leer;
const plegables = (el) => $$('details[data-abre], details[data-leer]', el);
const abiertos = (el) => plegables(el).filter((d) => d.open).map(clave);

function reabre(el, claves) {
  for (const d of plegables(el)) if (claves.includes(clave(d))) d.open = true;
}

/** Pone el foco en ``c``; un título lo recibe sin entrar en el orden de Tab. */
export function enfoca(c, opciones) {
  if (!c.matches('a[href], button, input, select, summary, [tabindex]')) c.tabIndex = -1;
  c.focus(opciones);
}

/**
 * Redibuja ``el`` con ``pinta()`` y deja a la persona donde estaba: el foco en el mismo control y lo desplegado,
 * desplegado. Si el control ya no existe, el foco va al primero de ``caidas`` (selectores) que haya. ``alEnfocar(fn)``
 * envuelve el movimiento del foco (para que no abra un cuadro).
 */
export function redibuja(el, pinta, { caidas = [], alEnfocar = (fn) => fn() } = {}) {
  const tenia = dentroDe(el), busca = recuerdaFoco(el), claves = abiertos(el);
  const alto = tenia?.getBoundingClientRect().top;
  pinta();
  reabre(el, claves);
  if (!tenia) return;
  const mismo = busca();
  const c = mismo || caidas.map((s) => $(s, el)).find(Boolean);
  // Si el foco va a otra parte, se lleva a la persona allí.
  if (c) alEnfocar(() => enfoca(c, { preventScroll: Boolean(mismo) }));
  if (mismo) quieto(mismo, alto);
}

/** Deja el control a la altura de la pantalla que tenía: si lo de arriba creció o se achicó, un segundo toque caía en
 * otro botón (hasta 111 px más arriba al pulsar «Rojo» en un teléfono). Si no se veía, no se mueve nada. */
function quieto(c, alto) {
  const corrido = c.getBoundingClientRect().top - alto;
  if (corrido && alto >= 0 && alto < innerHeight) window.scrollBy({ top: corrido, behavior: 'instant' });
}
