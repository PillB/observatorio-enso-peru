/* La institución y el enlace de cada ficha, al lado de su nombre. Los datos están en window.FUENTES (fuentes.json). */
(function () {
  const F = window.FUENTES, seguro = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const de = (id) => (F.fichas[id] || []).map((x) => ({ ...F.enlaces[x], ...F.instituciones[F.enlaces[x].institucion] }));
  /** El enlace de «De dónde sale este dato» y el de la tabla, iguales al de arriba. En una regla nuestra vale el dato al que se aplica. */
  for (const k of window.DATOS.kpis) {
    const e = de(k.id).find((x) => x.logo !== 'equipo');
    if (e) k.url = e.url;
  }
  const uno = (e) => `<a class="fte" href="${seguro(e.url)}" target="_blank" rel="noopener" title="${seguro(e.entera)}"><span class="lg lg-${e.logo}"><img src="${F.logos[e.logo]}" alt=""></span><span><b>${seguro(e.nombre)}</b><span>${seguro(e.que)}&nbsp;↗</span>${e.dato ? `<small>Último dato: ${seguro(e.dato)}</small>` : ''}${e.nota ? `<small>${seguro(e.nota)}</small>` : ''}</span></a>`;
  window.fuentesV = (id) => { const son = de(id); return son.length ? `<div class="ftes" role="group" aria-label="Fuente del dato">${son.map(uno).join('')}</div>` : ''; };
}());
