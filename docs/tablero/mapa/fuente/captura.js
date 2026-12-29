// Corre dentro de cada pantalla del Tablero (page.evaluate, desde tools/tablero_mapa_capturas.py): le pone nombre a cada
// lugar, saca una copia quieta de lo que se ve y dice qué reglas de estilo usa. No es parte del sitio.
(() => {
  const SOBRA = '[hidden], noscript, script, .tb-papel';
  const FALSO = /(^|[\s,>+~(])?::?(?:before|after|backdrop|marker|placeholder)\b/g; // «*, ::before» pasa a ser «*, *»

  const texto = (el) => (el?.textContent || '').replace(/\s+/g, ' ').trim();
  const visibles = (raiz, sel) => [...raiz.querySelectorAll(sel)].filter((el) => !el.closest(SOBRA) && el.getClientRects().length);

  /** Los de una lista llevan su nombre en la pantalla («Agua») y su id en un atributo (data-dimension="agua"). */
  function ponLista(el, l, puestos) {
    for (const cada of visibles(el, l.lista.sel)) {
      const id = `${l.id}/${cada.getAttribute(l.lista.attr)}`;
      (cada.closest('.tb-tema') || cada).dataset.lugar = id; // de una tarjeta se toca toda, no solo su título
      puestos.push({ id, de: l.id, nombre: texto(cada.querySelector('strong') || cada), clave: cada.getAttribute(l.lista.attr) });
    }
  }

  function pon(raiz, lugares, puestos) {
    for (const l of lugares) {
      const els = visibles(raiz, l.sel);
      if (els.length) puestos.push({ id: l.id });
      for (const el of els) {
        el.dataset.lugar = l.id;
        if (l.lista) ponLista(el, l, puestos);
      }
      pon(raiz, l.lugares || [], puestos);
    }
    return puestos;
  }

  function copia(el) {
    const c = el.cloneNode(true);
    c.querySelectorAll(SOBRA).forEach((x) => x.remove());
    return c.outerHTML.replace(/>\s+</g, '> <').replace(/<!--.*?-->/gs, '');
  }

  function congela({ lugares }) {
    const ventana = document.querySelector('dialog[open]');
    const puestos = pon(document.body, lugares, []);
    const alto = ventana ? ventana.querySelector('.tb-dialogo-cuerpo').scrollHeight + 100 : document.documentElement.scrollHeight;
    return { html: copia(document.querySelector('#tablero')) + (ventana ? copia(ventana) : ''), ventana: Boolean(ventana), alto, puestos };
  }

  /** ¿El selector toca algo de esta página? Lo del ratón y el foco no toca nada ahora, y la copia no lo necesita: está quieta. */
  const toca = (selector) => /:root/.test(selector) || Boolean(document.querySelector(selector.replace(FALSO, (_, antes) => (antes === undefined ? '' : `${antes}*`))));
  // El mapa pone siempre data-theme, así que la variante por preferencia del sistema sobra; y nada se imprime desde la copia.
  const sirve = (medio) => !/print|prefers-/.test(medio) || /screen/.test(medio);

  /** Las reglas de un texto CSS, una por una y tal como se escribieron. No se usa cssText: al navegador se le pierde un
   *  «font: 16px var(--font)» si después viene un font-variant, y la copia saldría con otra letra. */
  function trozos(css) {
    const salida = [];
    let nivel = 0, desde = 0;
    for (const m of css.matchAll(/"(?:\\.|[^"])*"|'(?:\\.|[^'])*'|[{};]/g)) {
      nivel += { '{': 1, '}': -1 }[m[0]] || 0;
      if (nivel || !/[};]/.test(m[0])) continue;
      salida.push(css.slice(desde, m.index + 1).trim());
      desde = m.index + 1;
    }
    return salida;
  }

  function recorre(reglas, css, orden, dentro, salida) {
    const textos = trozos(css);
    if (textos.length !== reglas.length) throw new Error(`Regla ${orden}: el navegador leyó ${reglas.length} y el texto trae ${textos.length}.`);
    [...reglas].forEach((r, i) => {
      const donde = [...orden, i], texto = textos[i];
      if (r instanceof CSSStyleRule && toca(r.selectorText)) salida.push([donde, dentro, texto]);
      const grupo = r instanceof CSSSupportsRule || (r instanceof CSSMediaRule && sirve(r.conditionText));
      if (grupo) recorre(r.cssRules, texto.slice(texto.indexOf('{') + 1, -1), donde, [...dentro, texto.slice(0, texto.indexOf('{')).trim()], salida);
    });
    return salida;
  }

  const cssDe = async (hoja) => (await (await fetch(hoja.href)).text()).replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ');
  async function reglas() {
    const hojas = [...document.styleSheets], textos = await Promise.all(hojas.map(cssDe));
    return hojas.flatMap((hoja, i) => recorre(hoja.cssRules, textos[i], [i], [], []));
  }
  return { congela, reglas };
})()
