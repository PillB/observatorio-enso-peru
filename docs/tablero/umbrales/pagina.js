/* Umbrales de nivel (bajo, medio, alto) y de cambio (flecha gris, ámbar o roja). La propuesta va en gris dentro de cada casilla: lo que se escribe encima se guarda aparte de «Los cortes», sin tocarlos. Los datos están en window.UMBRALES (umbrales.json). */
(function () {
  const U = window.UMBRALES, LS = 'umbrales-nivel-1', seguro = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const cifra = (x) => { const [e, f] = String(Math.abs(x)).split('.'); return `${x < 0 ? '−' : ''}${e.length > 4 ? e.replace(/\B(?=(\d{3})+$)/g, '\u00a0') : e}${f ? `,${f}` : ''}`; };
  const PLAZO = { dia: 'En un día', semana: 'En una semana', mes: 'En un mes', ano: 'En un año' };
  const lee = () => { try { return JSON.parse(localStorage.getItem(LS)) || {}; } catch { return {}; } };
  let suyos = lee(), db = null, act = null;
  const guardaAqui = () => { try { localStorage.setItem(LS, JSON.stringify(suyos)); return true; } catch { return false; } };
  /** «nivel» o un plazo, y si es el medio (0) o el alto (1). */
  const propuesto = (id, que) => (que === 'nivel' ? U[id].nivel : U[id].cambio[que]), escrito = (id, que) => (suyos[id] || {})[que] || [null, null];
  const casilla = (id, que, k, dice) => `<input type="number" step="any" data-um="${que},${k}" aria-label="${seguro(dice)}" placeholder="${seguro(cifra(propuesto(id, que)[k]))}" value="${escrito(id, que)[k] ?? ''}">`;
  const unidadNivel = (u) => (u.mira === 'valor' ? u.unidad : u.mira === 'tasa' ? `${u.unidad} por 100 000 habitantes` : '%');
  function plazos(id, u) {
    if (!u.cambio) return '<p class="nota">Es una regla del Tablero, no una medida: su cambio no se marca.</p>';
    const en = u.puntos ? 'puntos' : '%', dir = u.peor === 'sube' ? 'sube' : 'baja', f = u.peor === 'sube' ? '▲' : '▼';
    return `<p class="nota">Desde cuánto ${dir}, en ${en}. Si mejora o cambia menos que el medio, la flecha queda gris <span class="fl gris" aria-hidden="true">${f}</span>.</p><div class="umf tres"><span></span><span class="umt"><span class="fl ambar" aria-hidden="true">${f}</span>Medio</span><span class="umt"><span class="fl roja" aria-hidden="true">${f}</span>Alto</span>${Object.keys(u.cambio).map((p) => `<span>${PLAZO[p]}</span>${casilla(id, p, 0, `Cambio medio ${PLAZO[p].toLowerCase()}, en ${en}`)}${casilla(id, p, 1, `Cambio alto ${PLAZO[p].toLowerCase()}, en ${en}`)}`).join('')}</div>`;
  }
  window.umbralesV = (id) => {
    const u = U[id]; act = id; if (!u) return '';
    return `<section class="um" id="umbrales" aria-label="Umbrales de nivel y de cambio"><h3>Bajo, medio y alto</h3><p class="nota">En gris va nuestra sugerencia: escriba encima para cambiarla. Una casilla vacía deja la sugerencia.</p>
      <h4>Nivel, ${seguro(u.periodo)}<sup><a href="#pie-nivel" data-pie="nivel" aria-label="1, sustento del nivel">1</a></sup></h4><div class="umf"><label>Medio ${u.peor === 'sube' ? 'desde' : 'cuando baja a'}${casilla(id, 'nivel', 0, `Nivel medio, en ${unidadNivel(u)}`)}</label><label>Alto ${u.peor === 'sube' ? 'desde' : 'cuando baja a'}${casilla(id, 'nivel', 1, `Nivel alto, en ${unidadNivel(u)}`)}</label></div><p class="nota" style="margin-top:6px">En ${seguro(unidadNivel(u))}. Bajo es todo lo ${u.peor === 'sube' ? 'menor' : 'mayor'} que el medio.</p>
      <h4>Cambio<sup><a href="#pie-cambio" data-pie="cambio" aria-label="2, sustento del cambio">2</a></sup></h4>${plazos(id, u)}
      <div class="acc"><button type="button" data-umacc="acepta">Aceptar las sugerencias</button><button type="button" class="plano" data-umacc="borra">Borrar lo escrito</button></div><p role="status" id="umdice">${dice(id)}</p></section>`;
  };
  /** «[nombre](https://…)» como enlace; lo demás, escapado. */
  const conEnlaces = (t) => t.split(/(\[[^\]]+\]\(https:\/\/[^)\s]+\))/).map((x) => { const m = x.match(/^\[([^\]]+)\]\((.+)\)$/); return m ? `<a href="${seguro(m[2])}" target="_blank" rel="noopener">${seguro(m[1])}</a>` : seguro(x); }).join('');
  window.umbralesPie = (id) => (U[id] ? `<section class="umpie" aria-label="Sustento de los umbrales"><h3>Cómo se calcularon las sugerencias</h3><p id="pie-nivel" tabindex="-1"><b>1. Nivel.</b> ${conEnlaces(U[id].pieNivel)}</p><p id="pie-cambio" tabindex="-1"><b>2. Cambio.</b> ${conEnlaces(U[id].pieCambio)}</p></section>` : '');

  // --- Lo que se escribe
  const vale = (id, que) => escrito(id, que).map((v, k) => v ?? propuesto(id, que)[k]);
  /** El alto tiene que ser peor que el medio; un cambio se escribe siempre en positivo. */
  function malo(id, que) {
    const [m, a] = vale(id, que), nivel = que === 'nivel', baja = nivel && U[id].peor === 'baja', donde = nivel ? 'el nivel' : `el cambio ${PLAZO[que].toLowerCase()}`;
    if (!nivel && Math.min(m, a) <= 0) return `En ${donde}, escriba números mayores que cero.`;
    return (baja ? a < m : a > m) ? '' : `En ${donde}, el alto (${cifra(a)}) tiene que ser ${baja ? 'menor' : 'mayor'} que el medio (${cifra(m)}).`;
  }
  const mal = (id) => ['nivel', ...Object.keys(U[id].cambio || {})].map((que) => malo(id, que)).find(Boolean) || '';
  const DONDE = () => (db ? 'en esta página' : 'en este navegador');
  function dice(id, extra) {
    if (!suyos[id]) return extra || '';
    const m = mal(id); return m ? `<span class="mal">${seguro(m)}</span> Todavía no se comparte.` : extra || `Guardado ${DONDE()}.`;
  }
  const avisa = (id, extra) => { const e = document.getElementById('umdice'); if (e && act === id) e.innerHTML = dice(id, extra); };
  const llenos = (x) => Object.entries(x || {}).some(([k, v]) => k !== 'guardado' && v.some((y) => y !== null));
  function guarda(id, x) {
    suyos = { ...suyos, [id]: { ...x, guardado: new Date().toISOString() } };
    const aqui = guardaAqui(); if (!aqui && !db) return avisa(id, '<span class="mal">No se pudo guardar. Anote estos números antes de cerrar.</span>');
    avisa(id); if (db && !mal(id)) db.doc(`niveles/${id}`).set({ medida: id, ...suyos[id] }).then(() => avisa(id), () => avisa(id, 'Guardado solo en este navegador: use «Exportar o importar» para compartirlo.'));
  }
  /** Otra pestaña pudo escribir: lo suyo entra antes de guardar, para no borrarlo. */
  const deOtras = () => recibe(Object.entries(lee()));
  window.addEventListener('storage', (e) => { if (e.key === LS) deOtras(); });
  function escribe(t) {
    deOtras();
    const [que, k] = t.dataset.um.split(','), v = t.value.trim() === '' ? null : t.valueAsNumber; if (Number.isNaN(v)) return;
    const par = [...escrito(act, que)]; par[k] = v; const { guardado, ...x } = suyos[act] || {}; guarda(act, { ...x, [que]: par });
  }
  const repinta = () => { const e = document.getElementById('umbrales'); if (e) e.outerHTML = window.umbralesV(act); };
  document.addEventListener('input', (e) => { if (e.target.dataset && e.target.dataset.um) escribe(e.target); });
  document.addEventListener('click', (e) => {
    const p = e.target.closest('[data-pie]'), b = e.target.closest('[data-umacc]');
    if (p) { e.preventDefault(); const d = document.getElementById(`pie-${p.dataset.pie}`); d.scrollIntoView({ block: 'center' }); d.focus({ preventScroll: true }); }
    if (!b) return; deOtras(); const u = U[act], todo = ['nivel', ...Object.keys(u.cambio || {})];
    guarda(act, Object.fromEntries(todo.map((q) => [q, b.dataset.umacc === 'acepta' ? [...vale(act, q)] : [null, null]]))); repinta(); const s = document.querySelector(`[data-umacc=${b.dataset.umacc}]`); if (s) s.focus();
  });

  // --- Compartir: con la base de la página si la hay, y siempre con «Exportar o importar»
  const par = (v) => Array.isArray(v) && v.length === 2 && v.every((x) => x === null || Number.isFinite(x));
  const valido = (id, x) => Boolean(U[id] && x && typeof x === 'object' && Object.entries(x).every(([k, v]) => k === 'guardado' || k === 'medida' || ((k === 'nivel' || k in (U[id].cambio || {})) && par(v))));
  const masNuevo = (id, x) => !suyos[id] || String(x.guardado || '') > String(suyos[id].guardado || '');
  /** Lo de otra persona entra si es más nuevo; si es de la ficha abierta y nadie está escribiendo en ella, se vuelve a dibujar. */
  function entra(id, { medida, ...x }) { if (!valido(id, x) || !masNuevo(id, x)) return false; suyos = { ...suyos, [id]: x }; return true; }
  function recibe(son) { const van = son.filter(([id, x]) => entra(id, x)); if (!van.length) return 0; guardaAqui(); const f = document.activeElement; if (van.some(([id]) => id === act) && !(f && f.dataset && f.dataset.um)) repinta(); return van.length; }
  window.umbralesDb = (x) => { try { x.collection('niveles').onSnapshot((s) => { db = x; recibe(s.docs.map((d) => [d.id, d.data()])); avisa(act); }, () => { db = null; avisa(act); }); } catch { db = null; } };
  window.umbralesPaquete = () => Object.entries(suyos).filter(([id, x]) => U[id] && llenos(x)).map(([medida, x]) => ({ medida, ...x }));
  window.umbralesCarga = (l) => (Array.isArray(l) ? recibe(l.filter((x) => x && x.medida).map((x) => [x.medida, x])) : 0);
}());
