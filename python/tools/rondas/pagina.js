// Lo que las rondas (tools/rondas) ponen dentro de la página: anota errores y cambios, lista los controles que una
// persona podría usar y juzga lo que se ve. No toca nada: solo mira. Se inyecta antes que el sitio.
(() => {
  if (window.__ronda || !location.protocol.startsWith('http')) return;
  const R = { errs: [], mut: 0, ult: 0, impreso: 0, listo: false };
  window.__ronda = R;
  window.print = () => { R.impreso += 1; };
  // El sitio avisa «view:ready» cuando una pestaña terminó de cargar; al cambiar de dirección se vuelve a esperar.
  addEventListener('hashchange', () => { R.listo = false; });
  document.addEventListener('view:ready', () => { R.listo = true; });
  // «ResizeObserver loop…» no es una falla: el navegador avisa que deja un cambio de tamaño para el cuadro siguiente.
  addEventListener('error', (e) => { if (e.message && !/^ResizeObserver loop/.test(e.message)) R.errs.push(String(e.message)); });
  addEventListener('unhandledrejection', (e) => R.errs.push(`promesa: ${(e.reason && e.reason.message) || e.reason}`));
  new MutationObserver((l) => {
    const n = l.filter((m) => m.attributeName !== 'data-ronda').length; // la marca que pone R.apunta no es del sitio
    if (n) { R.mut += n; R.ult = performance.now(); }
  }).observe(document, { subtree: true, childList: true, attributes: true, characterData: true });

  const norm = (s, n = 60) => String(s || '').trim().replace(/\s+/g, ' ').replace(/\d+/g, '#').slice(0, n);
  const visible = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const quien = (el) => (!el ? 'nada' : el.tagName.toLowerCase() + (el.id ? `#${el.id.replace(/\d+/g, '#')}` : '') + [...el.classList].slice(0, 2).map((c) => `.${c}`).join(''));

  const zona = (el) => { const s = el?.closest('[id]:not(main):not(body):not(html)') || el?.closest('[class]'); return s ? quien(s) : 'la página'; };

  // --- Controles --------------------------------------------------------------------------------------------------
  const CONTROL = 'a[href], button, select, input:not([type=hidden]), textarea, summary, [role=button], [role=tab], [role=switch], [role=option], [tabindex="0"]';
  const nombre = (el) => norm(el.getAttribute('aria-label') || el.innerText || el.value || el.title || el.textContent);
  const lugar = (el) => { const s = el.closest('section[id], [id]:not(main):not(body):not(html), header, footer'); return s && s !== el ? s.id || s.tagName.toLowerCase() : ''; };
  const destino = (el) => (el.getAttribute('href') || '').replace(/\?.*$/, '').replace(/\d{3,}/g, '#');
  const clave = (el) => [el.tagName.toLowerCase(), el.id, nombre(el), destino(el), lugar(el)].join('|');

  function usable(el) {
    if (!visible(el) || el.closest('[inert], [aria-hidden=true]') || el.disabled) return false;
    if (el.closest('.folded') && !el.matches('.fold-btn')) return false; // plegado en la versión B
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom + scrollY >= 0 && r.right + scrollX >= 0;
  }

  R.controles = () => {
    const veces = {};
    return [...document.querySelectorAll(CONTROL)].filter(usable).map((el) => {
      const k = clave(el);
      veces[k] = (veces[k] || 0) + 1;
      return { k, n: veces[k] - 1, tag: el.tagName.toLowerCase(), tipo: el.type || el.getAttribute('role') || '', texto: nombre(el), href: el.getAttribute('href') || '' };
    });
  };

  /** Deja a mano (data-ronda) el control de esa clave, lo lleva al centro y dice si algo ajeno lo tapa. */
  R.apunta = (k, n) => {
    document.querySelectorAll('[data-ronda]').forEach((e) => e.removeAttribute('data-ronda'));
    const el = [...document.querySelectorAll(CONTROL)].filter(usable).filter((e) => clave(e) === k)[n];
    if (!el) return null;
    el.setAttribute('data-ronda', '1');
    const p = buscaPunto(el);
    return { punto: p, tapa: p ? '' : tapa(el), actual: actual(el), encima: encima() };
  };
  const ENCIMA = 'dialog[open], #ver-pop:not([hidden]), .tour-pop, .nav-menu:not([hidden]), [popover]:popover-open, details[open] > .menu, details[open] > .bol-more-list';
  const encima = () => Boolean(R.abierto());
  R.abierto = () => { const e = [...document.querySelectorAll(ENCIMA)].find(visible); return e ? quien(e) : ''; };
  // --- Lo que se abre --------------------------------------------------------------------------------------------
  /** Los controles que abren algo: un menú, un panel, una lista plegada. ``donde``: 'main' o 'header'. */
  R.abridores = (donde) => {
    const de = new Set([...document.querySelectorAll('summary, [aria-expanded=false], [aria-haspopup], [popovertarget]')].filter((e) => usable(e) && (Boolean(e.closest('main')) === (donde === 'main'))).map((e) => clave(e)));
    return R.controles().filter((c) => de.has(c.k)).map((c) => ({ k: c.k, n: c.n }));
  };
  /** El panel que abrió el control marcado: el que dice controlar, el contenido de su <details> o lo que quedó encima. */
  function panelDe(b) {
    const d = b.closest('details');
    if (b.matches('summary')) return d?.open ? [...d.children].filter((e) => e !== b && visible(e))[0] : null;
    if (b.getAttribute('aria-expanded') === 'true' && b.hasAttribute('aria-controls')) return document.getElementById(b.getAttribute('aria-controls'));
    return [...document.querySelectorAll(ENCIMA)].find(visible) || null;
  }
  const flota = (e) => ['absolute', 'fixed'].includes(getComputedStyle(e).position) || e.matches('dialog, [popover]');
  let panel = null;
  R.panel = () => {
    const b = document.querySelector('[data-ronda]');
    panel = b ? panelDe(b) : null;
    if (!panel) return null;
    const r = panel.getBoundingClientRect();
    const x = Math.max(0, r.x), y = Math.max(0, r.y), w = Math.min(innerWidth, r.right) - x, h = Math.min(innerHeight, r.bottom) - y;
    return { quien: quien(panel), flota: flota(panel), clip: w > 4 && h > 4 ? { x, y, width: w, height: h } : null, vacio: !/\S/.test(panel.innerText || '') };
  };
  R.panelAbierto = () => Boolean(panel && panel.isConnected && visible(panel));
  /** Sin el panel por un momento: si los píxeles no cambian, nadie lo veía (una máscara, algo encima, sin color). */
  // Con opacidad y no con «visibility»: así no pierde el foco, y Escape le sigue llegando.
  R.esconde = (si) => { if (panel) panel.style.setProperty('opacity', si ? '0' : '', 'important'); };
  /** Lo que hay en el panel y no se puede tocar ni desplazando la página o el propio panel. */
  R.inalcanzables = () => [...(panel ? panel.querySelectorAll(CONTROL) : [])].filter(usable).filter((e) => !buscaPunto(e)).slice(0, 3).map((e) => `«${nombre(e) || quien(e)}»`);
  /** Un punto vacío de la página: ni control ni panel. */
  R.afuera = () => {
    for (let y = innerHeight - 6; y > 60; y -= 24) for (const x of [6, innerWidth / 2, innerWidth - 20]) { const e = debajo([x, y]); if (e && !e.closest(CONTROL) && !panel?.contains(e) && !e.closest('label, details, [role=img], svg')) return [x, y]; }
    return null;
  };
  /** Lo que está elegido: el título, y cada pestaña, botón u opción marcada. */
  R.elegidos = () => [document.querySelector('main h1')?.innerText || '', ...[...document.querySelectorAll('main [aria-selected=true], main [aria-pressed=true], main [aria-current=true], main [aria-current=page], main input[type=radio]:checked')].filter(visible).map((e) => norm(nombre(e) || e.labels?.[0]?.innerText))];
  R.textos = () => [...document.querySelectorAll('#banner, main')].flatMap((r) => textos(r, 6000)).map((t) => t.data.trim().replace(/\s+/g, ' '));
  R.trazos = () => [...document.querySelectorAll('main svg :is(path, circle, rect, polyline, line), main canvas')].filter(visible).length;
  const debajo = ([x, y]) => document.elementFromPoint(x, y);
  const mio = (el, t) => Boolean(t) && (t === el || el.contains(t) || (el.closest('label') || el).contains(t));
  /** La persona desplaza la página hasta verlo: al centro, a un borde, o arriba del todo (la cabecera se pega con un
   * «top» negativo y su primera fila solo se ve ahí). */
  function buscaPunto(el) {
    const modos = [() => el.scrollIntoView({ block: 'center', inline: 'nearest' }), () => scrollTo(0, 0), () => el.scrollIntoView({ block: 'end' }), () => el.scrollIntoView({ block: 'start' })];
    for (const m of modos) { m(); const p = punto(el); if (p) return p; }
    modos[0]();
    return null;
  }
  /** Un punto donde el toque le llega de verdad: el centro de alguna de sus cajas o, si no, una cuadrícula de 9 × 9 (el
   * centro de la caja de un departamento puede caer en el vecino). ``null``: no hay dónde tocarlo. */
  function punto(el) {
    const cajas = [...el.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
    const centros = cajas.map((r) => [r.x + r.width / 2, r.y + r.height / 2]);
    const malla = cajas.flatMap((r) => Array.from({ length: 81 }, (_, i) => [r.x + r.width * ((i % 9) + 0.5) / 9, r.y + r.height * (Math.floor(i / 9) + 0.5) / 9]));
    return [...centros, ...malla].find((p) => mio(el, debajo(p))) || null;
  }
  function tapa(el) {
    const r = el.getBoundingClientRect();
    return quien(debajo([r.x + r.width / 2, r.y + r.height / 2]));
  }
  const actual = (el) => ['aria-current', 'aria-pressed', 'aria-selected'].some((a) => ['page', 'true'].includes(el.getAttribute(a)))
    || (el.hasAttribute('href') && el.href === location.href);

  R.estado = () => {
    const a = document.activeElement;
    return { url: location.href, origen: performance.timeOrigin, mut: R.mut, impreso: R.impreso, errs: R.errs.length, dialogos: document.querySelectorAll('dialog[open]').length,
      y: Math.round(scrollY), listo: R.listo, foco: !a || a === document.body ? 'body' : a.hasAttribute('data-ronda') ? 'propio' : clave(a) };
  };
  R.quieta = (ms) => R.listo && performance.now() - R.ult > ms;

  // --- Jueces -----------------------------------------------------------------------------------------------------
  /** Texto a la vista, por nodo, con su caja ya recortada por los contenedores que se desplazan. El que va suelto en un <details>
   * cerrado no se ve, aunque su padre sí. */
  function textos(raiz, tope) {
    const out = [];
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    for (let t = w.nextNode(); t && out.length < tope; t = w.nextNode()) if (/\S/.test(t.data) && visible(t.parentElement) && !t.parentElement.matches('details:not([open])')) out.push(t);
    return out;
  }
  const FIJO = new Set(['fixed', 'sticky']);
  function recorte(el, memo) {
    if (!el || el === document.documentElement) return { l: -1e9, t: -1e9, r: 1e9, b: 1e9, fijo: false };
    if (memo.has(el)) return memo.get(el);
    const p = recorte(el.parentElement, memo);
    const cs = getComputedStyle(el);
    let c = { ...p, fijo: p.fijo || FIJO.has(cs.position) };
    if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible' || cs.clipPath !== 'none') {
      const b = el.getBoundingClientRect();
      c = { l: Math.max(c.l, b.left), t: Math.max(c.t, b.top), r: Math.min(c.r, b.right), b: Math.min(c.b, b.bottom), fijo: c.fijo };
    }
    memo.set(el, c);
    return c;
  }
  function cajas(nodos) {
    const memo = new Map(), rango = document.createRange(), out = [];
    for (const n of nodos) {
      const c = recorte(n.parentElement, memo);
      if (c.fijo) continue;
      rango.selectNodeContents(n);
      for (const r of rango.getClientRects()) {
        const x = { l: Math.max(r.left, c.l), t: Math.max(r.top, c.t), r: Math.min(r.right, c.r), b: Math.min(r.bottom, c.b), n };
        if (x.r - x.l > 3 && x.b - x.t > 5) out.push(x);
      }
    }
    return out;
  }
  const area = (a) => (a.r - a.l) * (a.b - a.t);
  /** El botón «Mostrar toda la sección» de la versión B va encima del texto plegado a propósito, con un velo. */
  const velo = (n) => Boolean(n.parentElement.closest('.fold-btn'));
  function pisa(a, b) {
    if (a.n === b.n || velo(a.n) || velo(b.n)) return false;
    const w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
    return w > 4 && h > 5 && w * h > 0.2 * Math.min(area(a), area(b));
  }
  function encimados(raiz) {
    const c = cajas(textos(raiz, 4000)).sort((a, b) => a.t - b.t), out = [];
    for (let i = 0; i < c.length && out.length < 5; i += 1) {
      for (let j = i + 1; j < c.length && c[j].t < c[i].b; j += 1) if (pisa(c[i], c[j])) out.push([zona(c[i].n.parentElement), [c[i], c[j]].map((x) => `«${norm(x.n.data, 40)}»`).sort().join(' y ')]);
    }
    // Una alarma por zona de la página: veinte etiquetas encimadas en el mismo mapa son una sola cosa que arreglar.
    return [...new Map(out.reverse())].map(([z, x]) => `letras encimadas en ${z} · por ejemplo ${x}`);
  }

  const ROTO = /\bundefined\b|\bNaN\b|\[object |\bInfinity\b|Invalid Date|\$\{|\bnull\b|&(lt|gt|amp|quot|#39);/;
  // «Los 1 datos», «1 avisos»: un número uno con el sustantivo en plural.
  const UNO = /(^|[^\d.,/:+−-])1 (datos|avisos|cambios|departamentos|distritos|provincias|noticias|notas|fuentes|registros|eventos|alertas|estaciones|lugares|días|horas|minutos|semanas|meses|años|personas|casos|archivos|resultados|ciudades|sedes|agencias|reportes|medidas|señales|cuencas|puntos)\b/;
  const AJENO = '.feed, .cluster, .clusters, blockquote, code, pre, textarea, input, [data-ajeno]';
  function propios(raiz) { return textos(raiz, 6000).filter((t) => !t.parentElement.closest(AJENO)); }
  function busca(nodos, re) { const n = nodos.find((t) => re.test(t.data)); return n ? norm(n.data, 90) : ''; }
  /** El renglón entero, porque «1» y «datos» pueden ir en etiquetas distintas. */
  function renglones(raiz) {
    return [...raiz.querySelectorAll('p, li, td, th, h1, h2, h3, h4, summary, button, label, dt, dd, figcaption, text')]
      .filter((e) => visible(e) && !e.closest(AJENO) && !e.querySelector('p, li, td')).map((e) => ({ data: e.textContent.replace(/\s+/g, ' ') }));
  }

  /** Nombre accesible, sin repetir toda la norma: lo que diría un lector de pantalla del control. */
  function anuncia(el) {
    const por = (el.getAttribute('aria-labelledby') || '').split(' ').map((i) => document.getElementById(i)?.textContent || '').join(' ');
    const img = [...el.querySelectorAll('img[alt], svg title')].map((e) => e.getAttribute('alt') || e.textContent).join(' ');
    return [el.getAttribute('aria-label'), por, el.labels && [...el.labels].map((l) => l.textContent).join(' '), textoLeido(el), img, el.title, el.placeholder].some((t) => /\S/.test(t || ''));
  }
  /** El texto sin lo que está escondido con «display: none» (en el teléfono, un botón puede quedar en solo un icono). */
  function textoLeido(el) {
    return textos(el, 20).filter((t) => !t.parentElement.closest('[aria-hidden=true]')).map((t) => t.data).join(' ');
  }
  const sinNombre = () => [...document.querySelectorAll(CONTROL)].filter(usable).filter((e) => !anuncia(e)).slice(0, 3).map((e) => `${quien(e)} en ${lugar(e) || 'la página'}`);

  /** Lo que dice estar abierto tiene que verse: un botón con aria-expanded="true" cuyo panel no se ve o quedó donde
   * nadie puede llegar (fuera de la pantalla y sin desplazamiento que lo traiga). */
  function abiertoSinVerse() {
    return [...document.querySelectorAll('[aria-expanded=true][aria-controls]')].filter(visible).flatMap((b) => {
      const p = document.getElementById(b.getAttribute('aria-controls'));
      if (!p) return [`${quien(b)} dice que abrió #${b.getAttribute('aria-controls')}, que no existe`];
      if (!visible(p) || !seVe(p)) return [`${quien(b)} dice que abrió ${quien(p)} y no se ve`];
      return [];
    });
  }
  function seVe(p) {
    const r = p.getBoundingClientRect(), c = recorte(p.parentElement, new Map());
    const w = Math.min(r.right, c.r, innerWidth) - Math.max(r.left, c.l, 0);
    const h = Math.min(r.bottom, c.b) - Math.max(r.top, c.t, -scrollY);
    return w > Math.min(r.width, innerWidth) * 0.5 && h > r.height * 0.5;
  }

  /** Un icono suelto (decorativo) del tamaño de una ilustración: le faltó su regla de tamaño. */
  const iconoGigante = (m) => [...m.querySelectorAll('svg[aria-hidden=true]')].filter(visible)
    .filter((e) => { const r = e.getBoundingClientRect(); return Math.min(r.width, r.height) > 5 * parseFloat(getComputedStyle(e.parentElement).fontSize) && !e.closest('[role=img], figure') && e.querySelectorAll('*').length < 8; })
    .slice(0, 2).map((e) => `${quien(e.parentElement)} › svg de ${Math.round(e.getBoundingClientRect().width)} px`);

  /** La misma línea dos veces en la misma lista. De una tabla, la fila entera, también lo plegado: en la Memoria, dos emergencias
   * del mismo día y lugar se ven iguales hasta abrir su descripción, que trae el código de cada una. */
  function duplicado(m) {
    for (const l of m.querySelectorAll('ul, ol, tbody')) {
      const v = new Set();
      for (const e of l.children) {
        const t = (e.matches('tr') ? e.textContent : e.innerText)?.replace(/\s+/g, ' ').trim() || '';
        if (t.length > 40 && v.has(t) && visible(e)) return `una línea sale dos veces en ${zona(l)} · por ejemplo «${norm(t, 80)}»`;
        v.add(t);
      }
    }
    return '';
  }

  const J = {
    'sin-nombre': () => sinNombre(),
    'abierto-sin-verse': () => abiertoSinVerse(),
    'icono-gigante': (m) => iconoGigante(m),
    duplicado: (m) => [duplicado(m)],
    'error-js': () => R.errs.splice(0),
    'texto-roto': (m) => [busca(propios(m), ROTO)],
    'uno-plural': (m) => [busca(renglones(m), UNO)],
    desborde: () => { const d = document.documentElement; return d.scrollWidth > d.clientWidth + 1 ? [`la página mide ${d.scrollWidth} px en ${d.clientWidth} (${ancho(d.clientWidth)})`] : []; },
    encimado: (m) => (R.panelAbierto() && flota(panel) ? [] : encimados(m)), // un menú abierto tapa la página a propósito
    vacia: (m) => [m.innerText.trim().length < 40 ? `«main» casi vacío: «${norm(m.innerText)}»` : ''],
    titular: (m) => { const n = m.querySelectorAll('h1').length; return [n === 1 ? '' : `${n} títulos h1`]; },
    pestana: () => [pestana()],
    'id-repetido': () => [repetido()],
  };
  function ancho(w) {
    const el = [...document.querySelectorAll('main *, header *, footer *')].find((e) => visible(e) && e.getBoundingClientRect().right > w + 1 && recorte(e.parentElement, new Map()).r > w + 1);
    return quien(el);
  }
  const RUTA = (h) => String(h || '').replace(/^#\/?/, '').split('?')[0];
  function pestana() {
    const act = [...document.querySelectorAll('#nav a[aria-current=page]')];
    if (!document.querySelector('#nav')) return '';
    if (act.length !== 1) return `${act.length} pestañas marcadas como actuales`;
    const [a, b] = [RUTA(act[0].hash), RUTA(location.hash)];
    const existe = [...document.querySelectorAll('#nav a')].some((x) => RUTA(x.hash) === b);
    return !existe || a === b ? '' : `la dirección es «${b}» y la pestaña marcada, «${a}»`;
  }
  function repetido() {
    const v = {};
    for (const e of document.querySelectorAll('[id]')) v[e.id] = (v[e.id] || 0) + 1;
    return Object.keys(v).filter((k) => v[k] > 1).slice(0, 3).join(', ');
  }

  /** Estos solo se preguntan con la pestaña terminada: a medio cargar es normal que falte el título. */
  const TERMINADA = new Set(['vacia', 'titular', 'pestana', 'gemela']);
  R.juzga = (cuales) => {
    const m = document.querySelector('main') || document.body, out = [];
    for (const j of cuales) if (R.listo || !TERMINADA.has(j)) for (const d of J[j](m)) if (d) out.push({ juez: j, detalle: String(d).slice(0, 300) });
    return out;
  };

  /** Lo que se ve, elemento por elemento, para comparar esta página con otra abierta de nuevo en la misma dirección. */
  R.foto = () => {
    const out = [];
    for (const e of document.querySelectorAll('header *, nav *, main *')) {
      if (!visible(e) || e.closest('defs, clipPath') || out.length > 6000) continue;
      const s = getComputedStyle(e), r = e.getBoundingClientRect();
      const propio = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data.trim()).join(' ').trim();
      out.push([quien(e), propio.slice(0, 80), s.maskImage === 'none' ? '' : s.maskImage.slice(0, 40), s.pointerEvents, s.opacity, Math.round(r.width / 8), e.getAttribute('aria-expanded') || ''].join('¦'));
    }
    return out;
  };
})();
