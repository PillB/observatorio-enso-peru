// Los temas de «Frente externo» que no se ven porque la lista se corre por dentro: cuáles son, hacia dónde están y cómo se llega.
// Una sombra dice que hay más; no dice que lo que falta está en rojo. Qué tema es y de qué color lo dibuja pantalla1.js: aquí solo se decide cuál se muestra.

const ROCE = 2; // medio píxel de redondeo no esconde un tema

/** Hacia dónde está lo que no se ve de cada tema. ``temas``: [{id, arriba, abajo}], de su título a su primer número: con eso a la vista ya se sabe
 * qué tema es y cómo va. ``ventana``: la parte de la lista que se ve. */
export const lejos = (temas, { arriba, abajo }) => Object.fromEntries(temas
  .map((t) => [t.id, t.arriba < arriba - ROCE ? 'arriba' : t.abajo > abajo + ROCE ? 'abajo' : ''])
  .filter(([, hacia]) => hacia));

const FLECHA = { arriba: '↑', abajo: '↓' };
const DICE = { arriba: 'más arriba', abajo: 'más abajo' };
const delTema = (li) => li.querySelector('[data-tema]');

/** No, si toda la lista se ve o si es la página la que se corre. */
function seCorre(lista) {
  return lista.scrollHeight - lista.clientHeight > ROCE && getComputedStyle(lista).overflowY === 'auto';
}

/** Hacia dónde está cada tema que no se ve. */
function mide(lista) {
  const { top, bottom } = lista.getBoundingClientRect();
  return lejos([...lista.querySelectorAll('.tb-tema')].map((li) => ({
    id: delTema(li).dataset.tema, arriba: li.querySelector('.tb-tema-cab').getBoundingClientRect().top, abajo: (li.querySelector('.tb-kpi') || li).getBoundingClientRect().bottom,
  })), { arriba: top, abajo: bottom });
}

/** ``raiz``: el contenedor de las pantallas, que no se redibuja. ``mira()`` va después de cada dibujo; lo demás lo oye solo. */
export function fueraDeVista({ raiz, Observador = globalThis.ResizeObserver }) {
  const lista = () => raiz.querySelector('.tb-hoja:not([hidden]) .tb-temas');
  let vista = null, turno = 0;
  // En el cuadro siguiente: ``mira`` cambia el alto del renglón, y con él el de la lista que se observa. Hecho aquí mismo, Safari da un error en la página.
  const alto = new Observador(() => { cancelAnimationFrame(turno); turno = requestAnimationFrame(mira); });
  const partes = () => { const l = lista(); return { l, renglon: l?.parentElement.querySelector('.tb-saltos') }; };
  /** Qué nombra el renglón. No cambia su alto: si lo cambiara al correr la lista, el final de la lista se movería justo al llegar. */
  function nombra({ l, renglon }) {
    if (!renglon || renglon.hidden) return;
    const hacia = mide(l);
    for (const b of renglon.querySelectorAll('[data-salta]')) {
      const va = hacia[b.dataset.salta];
      b.hidden = !va;
      if (!va) continue;
      b.querySelector('.tb-hacia').textContent = FLECHA[va];
      b.title = `Ir a este tema, ${DICE[va]}`;
    }
    // Todos los títulos a la vista y el final del último tapado: se callaba, y ahí puede haber un rojo.
    const nada = !Object.keys(hacia).length, falta = l.scrollHeight - l.clientHeight - l.scrollTop > ROCE;
    renglon.querySelector('.tb-sobra-abajo').hidden = !nada || !falta;
    renglon.classList.toggle('tb-saltos-nada', nada && !falta);
  }
  /** Con otro alto, otro ancho u otro dibujo: si la lista no entra entera, el renglón toma de una vez el alto de todos los nombres. Se mide con el
   * renglón puesto: al esconderlo, la lista crecía, perdía su lugar si estaba al final y el botón enfocado se quedaba sin foco. */
  function mira() {
    const ahora = partes(), { l, renglon } = ahora;
    if (l !== vista) { alto.disconnect(); if (l) alto.observe(l); vista = l; }
    if (!renglon) return;
    const estaba = l.scrollTop;
    l.classList.remove('tb-con-barra'); // se mide sin el lugar de la barra: reservado siempre, un rótulo partía en dos y escondía lo que entraba (T710)
    renglon.style.minHeight = '';
    renglon.hidden = false;
    renglon.querySelector('.tb-sobra-abajo').hidden = true;
    for (const b of renglon.querySelectorAll('[data-salta]')) b.hidden = false;
    const suyo = renglon.offsetHeight;
    if (l.scrollHeight <= l.clientHeight + suyo + ROCE || !seCorre(l)) renglon.hidden = true;
    if (seCorre(l)) renglon.hidden = false; // sin él tampoco entraba
    renglon.style.minHeight = `${suyo}px`;
    l.classList.toggle('tb-con-barra', !renglon.hidden);
    l.scrollTop = estaba; // sin la barra la lista es más corta, y al final perdía su lugar
    nombra(ahora);
  }
  /** Lleva la lista, y no la página, hasta el tema; el foco va a su título, para seguir desde ahí con el teclado. */
  function salta(id) {
    const l = lista(), titulo = l?.querySelector(`[data-tema="${CSS.escape(id)}"]`), li = titulo?.closest('.tb-tema');
    if (!li) return;
    l.scrollTop += li.getBoundingClientRect().top - l.getBoundingClientRect().top;
    titulo.focus({ preventScroll: true });
    nombra(partes());
  }
  raiz.addEventListener('scroll', (ev) => { if (ev.target === lista()) nombra(partes()); }, { capture: true, passive: true }); // un «scroll» no sube: se oye al bajar
  raiz.addEventListener('click', (ev) => { const b = ev.target.closest('[data-salta]'); if (b) salta(b.dataset.salta); });
  return { mira };
}
