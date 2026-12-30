// Señalar el elemento del problema, con el puntero, el dedo o el teclado. Se guarda dónde está en la página, nunca lo que dice.
import { esSelector } from './reporte.js';

const NUESTRO = '.rep-barra, .rep-marco, #rep-boton, #rep-dialogo';
const CANDIDATOS = ':is(header, nav, main, footer) :is(h1, h2, h3, h4, a, button, input, select, summary, table, figure, svg, p, li)';

/** Un id con cifras puede ser el código de un distrito o de un aviso: no se usa. */
const idSirve = (id) => /^[a-zA-Z][a-zA-Z_-]*$/.test(id);

function paso(el) {
  const tipo = el.localName, iguales = [...(el.parentElement?.children || [])].filter((h) => h.localName === tipo);
  return iguales.length > 1 ? `${tipo}:nth-of-type(${iguales.indexOf(el) + 1})` : tipo;
}

const idUnico = (el, raiz) => idSirve(el.id || '') && raiz.querySelectorAll(`#${el.id}`).length === 1;
const soloA = (s, el, raiz) => { const dan = raiz.querySelectorAll(s); return dan.length === 1 && dan[0] === el; };

/** «#theme-btn» o «#main > section:nth-of-type(2) > h2». «» si no hay uno que lleve solo a ese elemento. */
export function selectorDe(el, raiz = document) {
  const pasos = [];
  for (let n = el; n && n.localName !== 'html'; n = n.parentElement) {
    if (idUnico(n, raiz)) { pasos.unshift(`#${n.id}`); break; }
    pasos.unshift(paso(n));
  }
  const s = pasos.join(' > ');
  return esSelector(s) && soloA(s, el, raiz) ? s : '';
}

const seVe = (el) => { const r = el.getBoundingClientRect(); return r.width > 4 && r.height > 4 && el.checkVisibility?.() !== false; };

/** El ícono de un botón es el botón. Dentro de un dibujo hay miles de trazos: se señala el dibujo. */
const util = (el) => el?.closest('a, button, summary') || el?.closest('svg') || el;
const debajo = (x, y) => util(document.elementsFromPoint(x, y).find((el) => !el.closest(NUESTRO) && !['html', 'body'].includes(el.localName)));

const TIPO = { a: 'Enlace', button: 'Botón', input: 'Campo', select: 'Lista', table: 'Tabla', figure: 'Figura', svg: 'Gráfico', summary: 'Desplegable', p: 'Párrafo', li: 'Elemento de lista' };
const dice = (el) => `${TIPO[el.localName] || (/^h\d$/.test(el.localName) ? 'Título' : 'Parte')}: ${(el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 80)}`;

/** Resuelve con el selector del elemento elegido, o null si se cancela. */
export function senala() {
  return new Promise((ok) => {
    const barra = document.createElement('div'), marco = document.createElement('div'), ctl = new AbortController();
    barra.className = 'rep-barra';
    marco.className = 'rep-marco';
    barra.tabIndex = -1;
    barra.setAttribute('role', 'group');
    barra.setAttribute('aria-label', 'Señalar un elemento');
    barra.innerHTML = '<p>Toque lo que tiene el problema. Con el teclado: Tab para moverse, Enter para elegir, Escape para salir.</p><p class="rep-cual" role="status"></p><button type="button" class="btn ghost">Cancelar</button>';
    document.body.append(marco, barra);
    barra.focus({ preventScroll: true });
    let cual = null;
    const lista = () => [...document.querySelectorAll(CANDIDATOS)].filter((el) => !el.closest(NUESTRO) && seVe(el));
    const marca = (el, conVoz) => {
      cual = el;
      const r = el?.getBoundingClientRect();
      marco.hidden = !r;
      if (r) Object.assign(marco.style, { left: `${r.left - 3}px`, top: `${r.top - 3}px`, width: `${r.width + 6}px`, height: `${r.height + 6}px` });
      if (conVoz && el) barra.querySelector('.rep-cual').textContent = dice(el);
    };
    const fin = (el) => { ctl.abort(); barra.remove(); marco.remove(); ok(el ? selectorDe(el) : null); };
    const mueve = (d) => {
      const l = lista();
      const i = l.indexOf(cual);
      const el = l[i < 0 ? (d > 0 ? 0 : l.length - 1) : (i + d + l.length) % l.length];
      el?.scrollIntoView({ block: 'center' });
      marca(el, true);
    };
    const TECLAS = {
      Escape: () => fin(null), Enter: () => { if (cual) fin(cual); }, Tab: (e) => mueve(e.shiftKey ? -1 : 1),
      ArrowDown: () => mueve(1), ArrowUp: () => mueve(-1),
    };
    const enBarra = (e) => Boolean(e.target.closest?.('.rep-barra button'));
    const op = { capture: true, signal: ctl.signal };
    addEventListener('keydown', (e) => {
      if (!TECLAS[e.key] || (e.key === 'Enter' && enBarra(e))) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      TECLAS[e.key](e);
    }, op);
    addEventListener('pointermove', (e) => { if (!e.target.closest?.('.rep-barra')) marca(debajo(e.clientX, e.clientY)); }, op);
    addEventListener('scroll', () => marca(cual), op);
    // Nada de la página responde mientras se señala: ni un enlace ni un mapa.
    for (const t of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'touchend', 'dblclick']) addEventListener(t, (e) => { if (!enBarra(e)) e.stopImmediatePropagation(); }, op);
    addEventListener('click', (e) => {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (enBarra(e)) { fin(null); return; }
      const el = debajo(e.clientX, e.clientY);
      if (el) fin(el);
    }, op);
  });
}
