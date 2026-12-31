"""Qué textos se pisan en la primera pantalla, y qué tapa un recuadro que se abre. Mide las letras, y no las cajas: dos cajas pueden tocarse sin que nada se pise."""

#: Cada renglón de texto a la vista, con su caja recortada a la altura de sus letras.
TEXTOS = """(raiz) => {
  const son = [], camina = document.createTreeWalker(document.querySelector(raiz), NodeFilter.SHOW_TEXT);
  while (camina.nextNode()) {
    const t = camina.currentNode, e = t.parentElement;
    if (!t.data.trim() || e.closest('.visually-hidden, [hidden], svg') || !e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const r = document.createRange(); r.selectNodeContents(t);
    const alto = parseFloat(getComputedStyle(e).fontSize);
    for (const c of r.getClientRects()) if (c.width > 1) { const medio = (c.top + c.bottom) / 2; son.push({ dice: t.data.trim().slice(0, 50), x: c.left, X: c.right, y: medio - alto * 0.36, Y: medio + alto * 0.36 }); }
  }
  return son;
}"""
SE_PISAN = """(raiz) => {
  const son = (%s)(raiz), malos = [];
  for (let i = 0; i < son.length; i += 1) for (let j = i + 1; j < son.length; j += 1) {
    const a = son[i], b = son[j], ancho = Math.min(a.X, b.X) - Math.max(a.x, b.x), alto = Math.min(a.Y, b.Y) - Math.max(a.y, b.y);
    if (ancho > 1 && alto > 1) malos.push([a.dice, b.dice, Math.round(ancho), Math.round(alto)]);
  }
  return malos;
}""" % TEXTOS
#: Los títulos y las cifras de las tarjetas que quedan debajo del recuadro abierto.
TAPADOS = """() => {
  const g = document.querySelector('#explica'); if (!g || g.hidden) return ['no se abrió'];
  const r = g.getBoundingClientRect();
  return [...document.querySelectorAll('.tb-tema h3, .tb-tema .tb-num > b')].filter((e) => { const c = e.getBoundingClientRect(); return c.width && Math.min(c.right, r.right) - Math.max(c.left, r.left) > 1 && Math.min(c.bottom, r.bottom) - Math.max(c.top, r.top) > 1; }).map((e) => e.textContent.slice(0, 40));
}"""
