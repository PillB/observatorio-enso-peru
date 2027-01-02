// La ventana de reportes: escribir uno, enviarlo si el servidor recibe (envio.js), y ver, exportar o importar los de este navegador.
// El contexto se toma al abrir y se muestra entero; lo escrito se guarda solo, y recargar no lo pierde. Ver docs/qa-reportes.md.
import { $, html, raw } from '../lib/dom.js';
import { fmtDateTime } from '../lib/format.js';
import { deArchivo, deLaPantalla, sePuedeCapturar } from './captura.js';
import { comoEnviar, DONDE_ENTRAR, dichoEnviado, dichoFallo, envia, porEnviar, privacidad } from './envio.js';
import { abreGuarda } from './guarda.js';
import { CATEGORIAS, GRAVEDADES, MAX_ARCHIVO, MAX_IMAGENES, NOMBRE_VISTA, TEXTOS, deDireccion, equipoDe, faltas, importa, limpia, limpiaContexto, paquete, partes } from './reporte.js';
import { senala } from './senalar.js';

const CAMPOS = ['categoria', 'gravedad', ...Object.keys(TEXTOS)];
const nombreDe = (lista, v) => lista.find(([k]) => k === v)?.[1] || '';

/** Lo que se ve al abrir. El lugar va aparte: solo entra si la persona lo marca. */
function contextoDe(lee) {
  const { vista, filtros, lugar } = deDireccion(location.hash);
  const c = limpiaContexto({ vista, filtros, ...lee(), equipo: equipoDe(navigator.userAgent), ventana: { ancho: innerWidth, alto: innerHeight } });
  return { contexto: c, lugar };
}
const nuevo = (lee) => ({ campos: {}, ...contextoDe(lee), conLugar: false, sin: [], imagenes: [] });

// --- Lo que se pinta ----------------------------------------------------------------------------------------------------

/** Las filas del contexto: [clave, rótulo, texto]. Las que no tienen clave van siempre. */
function filas({ contexto: c }) {
  const f = Object.entries(c.filtros).map(([k, v]) => `${k}: ${v}`).join(' · ');
  return [
    ['', 'Pestaña', NOMBRE_VISTA[c.vista]], ['filtros', 'Filtros', f], ['', 'Versión del sitio', c.sitio],
    ['', 'Datos publicados', c.publicada && fmtDateTime(c.publicada)], ['', 'Versión del código', c.codigo], ['equipo', 'Navegador', c.equipo],
    ['ventana', 'Tamaño de la ventana', c.ventana.ancho ? `${c.ventana.ancho} × ${c.ventana.alto}` : ''],
  ].filter(([, , t]) => t);
}

const fila = (b) => ([k, rotulo, t]) => html`<li>${k
  ? html`<label><input type="checkbox" data-con="${k}" ${b.sin.includes(k) ? '' : raw('checked')}> <span><strong>${rotulo}:</strong> ${t}</span></label>`
  : html`<span><strong>${rotulo}:</strong> ${t}</span>`}</li>`;

const contexto = (b) => html`<fieldset class="rep-ctx"><legend>Qué se guarda con el reporte</legend>
  <ul>${filas(b).map(fila(b))}
  ${b.lugar ? html`<li><label><input type="checkbox" data-lugar ${b.conLugar ? raw('checked') : ''}> <span><strong>Lugar elegido:</strong> código ${b.lugar}. Márquelo solo si el problema es de ese lugar.</span></label></li>` : ''}</ul>
  <button type="button" class="linkish" data-haz="aqui">Usar la pantalla que se ve ahora</button></fieldset>`;

const opciones = (id, rotulo, lista, v) => html`<div class="rep-campo"><label for="rep-${id}">${rotulo}</label>
  <select class="input" id="rep-${id}" name="${id}" required aria-describedby="rep-${id}-ayuda rep-${id}-falta"><option value="">Elija…</option>${lista.map(([k, n]) => html`<option value="${k}" ${k === v ? raw('selected') : ''}>${n}</option>`)}</select>
  <p class="small muted" id="rep-${id}-ayuda"></p><p class="rep-falta" id="rep-${id}-falta"></p></div>`;

const area = (id, rotulo, v, req) => html`<div class="rep-campo"><label for="rep-${id}">${rotulo}</label>
  <textarea class="input" id="rep-${id}" name="${id}" rows="${req ? 4 : 2}" maxlength="${TEXTOS[id]}" ${req ? raw('required') : ''} aria-describedby="rep-${id}-falta">${v}</textarea><p class="rep-falta" id="rep-${id}-falta"></p></div>`;

const imagen = (url, i, quita) => html`<li><img src="${url}" alt="Imagen ${i + 1} del reporte">${quita ? html`<button type="button" class="btn ghost" data-quita="${i}">Quitar la imagen ${i + 1}</button>` : ''}</li>`;
const imagenes = (l, quita = false) => (l.length ? html`<ul class="rep-imgs">${l.map((u, i) => imagen(u, i, quita))}</ul>` : '');

const elemento = (b) => (b.contexto.elemento ? html`<p class="small">Elemento señalado: <code>${b.contexto.elemento}</code> <button type="button" class="linkish" data-haz="sinElemento">Quitar</button></p>` : '');

/** Del público no se reciben imágenes: no se ofrecen. Las de un borrador de antes se quedan aquí, y se dice. */
const adjuntosPublico = (b) => html`<fieldset class="rep-adj"><legend>Dónde está (opcional)</legend>
  <div class="rep-fila"><button type="button" class="btn ghost" data-haz="senala">Señalar el elemento</button></div>
  ${elemento(b)}${b.imagenes.length ? html`<p class="small muted">Sin una cuenta solo se envía el texto. Estas imágenes se quedan en este navegador.</p>${imagenes(b.imagenes, true)}` : ''}</fieldset>`;

const adjuntosTodo = (b) => html`<fieldset class="rep-adj"><legend>Dónde está y cómo se ve (opcional)</legend>
  <div class="rep-fila"><button type="button" class="btn ghost" data-haz="senala">Señalar el elemento</button>
  ${sePuedeCapturar() ? html`<button type="button" class="btn ghost" data-haz="captura">Capturar la pantalla</button>` : ''}
  <label class="btn ghost rep-archivo">Adjuntar una imagen<input type="file" id="rep-imagen" accept="image/png,image/jpeg,image/webp"></label></div>
  ${elemento(b)}
  <p class="small muted">Revise la imagen antes de guardar: no debe mostrar datos de otras personas ni de otras páginas.</p>
  ${imagenes(b.imagenes, true)}</fieldset>`;

const adjuntos = (b, como) => (como?.publico ? adjuntosPublico(b) : adjuntosTodo(b));

/** Qué pasa con lo que se escribe, y para el público un campo que nadie ve: si llega lleno, lo llenó un programa. */
const privado = (como) => (como ? html`<div class="rep-privado small">${privacidad(como).map((t) => html`<p>${t}</p>`)}</div>` : '');
const trampa = (como) => (como?.publico ? html`<div class="visually-hidden" aria-hidden="true"><label>No llene este campo<input id="rep-sitio" name="sitio_web" tabindex="-1" autocomplete="off"></label></div>` : '');
const rotuloGuardar = (como) => (como ? 'Enviar el reporte' : 'Guardar el reporte');

const formulario = (b, como) => html`<form id="rep-form" novalidate>
  <div class="rep-campo"><label for="rep-titulo">Título</label><input class="input" id="rep-titulo" name="titulo" maxlength="${TEXTOS.titulo}" required autocomplete="off" value="${b.campos.titulo || ''}" aria-describedby="rep-titulo-falta"><p class="rep-falta" id="rep-titulo-falta"></p></div>
  ${area('paso', 'Qué pasó', b.campos.paso, true)}
  <div class="rep-dos">${opciones('categoria', 'Tipo de problema', CATEGORIAS, b.campos.categoria)}${opciones('gravedad', 'Qué tan grave es', GRAVEDADES, b.campos.gravedad)}</div>
  <p class="rep-dano" id="rep-dano" role="status"></p>
  ${area('esperado', 'Qué esperaba ver (opcional)', b.campos.esperado)}${area('pasos', 'Cómo repetirlo (opcional)', b.campos.pasos)}
  <div id="rep-adj">${adjuntos(b, como)}</div><div id="rep-ctx">${contexto(b)}</div><div id="rep-privado">${privado(como)}${trampa(como)}</div>
  <div class="rep-fila"><button type="submit" class="btn">${rotuloGuardar(como)}</button><button type="button" class="linkish" data-haz="descarta">Borrar lo escrito</button></div></form>`;

const situacion = (e) => (!e ? 'Sin enviar' : e.faltan.length ? `Enviado con el N.º ${e.n}, faltan imágenes` : `Enviado, N.º ${e.n}`);

const reporte = (r, e, como) => html`<li><details><summary><strong>${r.titulo}</strong> <span class="small muted">${situacion(e)} · ${nombreDe(CATEGORIAS, r.categoria)} · ${nombreDe(GRAVEDADES, r.gravedad)} · ${fmtDateTime(r.creado)}</span></summary>
  ${[['', r.paso], ['Esperaba: ', r.esperado], ['Cómo repetirlo: ', r.pasos]].filter(([, t]) => t).map(([n, t]) => html`<p class="rep-texto">${n}${t}</p>`)}
  <ul class="small">${filas(r).map(([, n, t]) => html`<li>${n}: ${t}</li>`)}${r.contexto.lugar ? html`<li>Lugar: código ${r.contexto.lugar}</li>` : ''}${r.contexto.elemento ? html`<li>Elemento: <code>${r.contexto.elemento}</code></li>` : ''}</ul>
  ${imagenes(r.imagenes)}<div class="rep-fila">${porEnviar(e, como) ? html`<button type="button" class="btn" data-envia="${r.id}">${e ? 'Enviar lo que falta' : 'Enviar este reporte'}</button>` : ''}
  <button type="button" class="btn ghost" data-borra="${r.id}">Borrar de este navegador</button></div></details></li>`;

/** Un botón por archivo: los que no caben en uno salen en varios, y todos se pueden importar. */
const exportar = (l, p = partes(l)) => (p.length < 2
  ? html`<button type="button" class="btn" data-haz="exporta" data-i="0" ${l.length ? '' : raw('disabled')}>Exportar ${l.length === 1 ? 'el reporte' : `los ${l.length} reportes`}</button>`
  : p.map((x, i) => html`<button type="button" class="btn" data-haz="exporta" data-i="${i}">Exportar la parte ${i + 1} de ${p.length} (${x.length === 1 ? '1 reporte' : `${x.length} reportes`})</button>`));

const DONDE = {
  no: 'Los reportes están solo en este navegador. Para que alguien los vea, exporte el archivo y mándelo usted. El archivo lleva las imágenes.',
  si: 'Esta lista es la copia de este navegador: borrar aquí no borra lo que ya se envió. El archivo exportado lleva las imágenes.',
};

const misReportes = (l, envios, como) => html`<div class="rep-fila">${exportar(l)}
  <label class="btn ghost rep-archivo">Importar un archivo<input type="file" id="rep-importa" accept=".json,application/json"></label></div>
  <p class="small muted">${DONDE[como || envios.size ? 'si' : 'no']}</p>
  ${l.length ? html`<ul class="rep-lista">${l.map((r) => reporte(r, envios.get(r.id), como))}</ul>` : html`<p>Todavía no hay reportes guardados.</p>`}`;

const marco = html`<div class="dlg-head"><h2 id="rep-h">Reportar un problema</h2><button type="button" class="icon-btn" data-haz="cierra">Cerrar</button></div>
  <div class="dlg-body"><p class="rep-urg"><strong>Esto no es para emergencias.</strong> Si está en peligro, llame al 116 (Bomberos) o al 115 (Defensa Civil).</p>
  <p class="rep-aviso" id="rep-sin-guardar" hidden>Este navegador no deja guardar. Si cierra o recarga la página, se pierde lo escrito: exporte el archivo antes de salir.</p>
  <p class="rep-aviso" id="rep-entrar" hidden>Para enviar reportes, <a href="${DONDE_ENTRAR}" target="_blank" rel="noopener">entre con su cuenta (se abre en otra pestaña)</a> y vuelva aquí. Mientras tanto, lo que escriba se guarda solo en este navegador.</p>
  <div class="seg rep-seg" role="group" aria-label="Qué ver"><button type="button" data-parte="escribe">Escribir un reporte</button><button type="button" data-parte="lista">Mis reportes</button></div>
  <p id="rep-dice" role="status" tabindex="-1"></p><div id="rep-cuerpo"></div>
  <p class="small" id="rep-apaga"><button type="button" class="linkish" data-haz="apaga">Quitar el botón de este navegador</button></p></div>`;

// --- La ventana ---------------------------------------------------------------------------------------------------------

/** El borrador que quedó de antes, reducido a lo que se admite; null si no sirve. */
function recupera(b) {
  if (!b || typeof b !== 'object' || !b.contexto) return null;
  return { campos: b.campos || {}, contexto: limpiaContexto(b.contexto), lugar: b.lugar || '', conLugar: Boolean(b.conLugar), sin: b.sin || [], imagenes: b.imagenes || [] };
}
const vacio = (b) => !Object.values(b.campos).some(Boolean) && !b.imagenes.length && !b.contexto.elemento;

const DANO = {
  no: 'Este reporte no avisa a nadie por sí solo. Escríbale ahora a quien administra el sitio.',
  si: 'Al enviarlo se pide un correo de alerta para quienes revisan los reportes. Después le diremos si salió.',
};

/** Del borrador al reporte: sin lo que la persona desmarcó. */
function arma(b, id, ahora) {
  const c = { ...b.contexto, lugar: b.conLugar ? b.lugar : '' };
  for (const k of b.sin) delete c[k];
  return { id, creado: ahora, ...b.campos, contexto: c, imagenes: b.imagenes };
}

class Ventana {
  constructor(op, guarda, borrador, reportes, envios) {
    Object.assign(this, op, { guarda, reportes, envios, como: null, guardando: false, leyendo: null, parte: 'escribe', b: borrador || nuevo(op.lee), cola: Promise.resolve(), ocupada: false });
    this.d = document.createElement('dialog');
    this.d.id = 'rep-dialogo';
    this.d.setAttribute('aria-labelledby', 'rep-h');
    this.d.innerHTML = String(marco);
    document.body.append(this.d);
    this.$ = (s) => $(s, this.d);
    this.$('#rep-sin-guardar').hidden = guarda.seguro;
    this.$('#rep-apaga').hidden = !op.apaga;
    this.escucha();
    this.pinta();
    if (borrador) this.dice('Se recuperó lo que había escrito antes, con la pantalla de ese momento.');
  }

  abre() {
    this.d.showModal();
    this.preguntaComo();
  }

  async mira() {
    const { como, entrar } = await comoEnviar();
    this.como = como;
    this.$('#rep-entrar').hidden = !entrar;
  }

  /** Volvió de entrar en otra pestaña: se pregunta otra vez, sin recargar. También si antes no hubo respuesta. */
  vuelve() { if (this.d.open && !document.hidden && !this.como) this.preguntaComo(); }

  /** La ventana no espera al servidor para abrir. Cuando contesta, cambia solo lo que depende de eso: lo escrito y el foco quedan. */
  async preguntaComo() {
    const antes = this.como;
    await this.mira();
    if (!antes && !this.como) return; // nada cambió: ya está pintado así
    if (this.guardando) return; // lo que se guarda en este momento termina como empezó, y después se pinta entero
    if (this.parte === 'lista') { this.pinta(); return; }
    const foco = document.activeElement?.dataset?.haz;
    this.pintaAdjuntos();
    this.$('#rep-privado').innerHTML = String(html`${privado(this.como)}${trampa(this.como)}`);
    this.$('#rep-form [type="submit"]').textContent = rotuloGuardar(this.como);
    this.ayudas();
    if (foco) this.$(`[data-haz="${foco}"]`)?.focus();
  }
  dice(t) { this.$('#rep-dice').textContent = t; }

  pinta() {
    this.$('#rep-cuerpo').innerHTML = String(this.parte === 'escribe' ? formulario(this.b, this.como) : misReportes(this.reportes, this.envios, this.como));
    this.d.querySelectorAll('[data-parte]').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.parte === this.parte)));
    this.$('[data-parte="lista"]').textContent = `Mis reportes (${this.reportes.length})`;
    if (this.parte === 'escribe') this.ayudas();
  }

  /** Solo la parte que cambió: volver a pintar todo sacaría el foco de donde la persona escribe. */
  pintaAdjuntos() { this.$('#rep-adj').innerHTML = String(adjuntos(this.b, this.como)); }

  ayudas() {
    for (const [k, lista] of [['categoria', CATEGORIAS], ['gravedad', GRAVEDADES]]) this.$(`#rep-${k}-ayuda`).textContent = lista.find(([v]) => v === this.b.campos[k])?.[2] || '';
    this.$('#rep-dano').textContent = this.b.campos.gravedad === 'dano' ? DANO[this.como ? 'si' : 'no'] : '';
  }

  // --- guardar ----------------------------------------------------------------------------------------------------------
  /** Una escritura detrás de otra: la última que se pidió es la que queda. */
  enCola(haz) {
    const p = this.cola.then(haz);
    this.cola = p.catch(() => {});
    return p;
  }

  guardaBorrador(conImagenes = true) {
    const b = vacio(this.b) ? null : structuredClone(this.b);
    return this.enCola(() => this.guarda.ponBorrador(b, conImagenes)).catch((e) => { console.warn(e); this.$('#rep-sin-guardar').hidden = false; });
  }

  /** Un doble clic, o Enter dos veces, es un solo reporte: el segundo pedido llega antes de que el primero termine. */
  async guardaReporte() {
    if (this.guardando) return;
    this.guardando = true;
    try { await this.guardaUno(); } finally { this.guardando = false; }
  }

  async guardaUno() {
    const { como } = this; // lo que decía el botón al apretarlo: si el servidor contesta mientras se guarda, no cambia lo que la persona pidió
    const armado = () => arma(this.b, crypto.randomUUID(), new Date().toISOString());
    if (this.marcaFaltas(faltas(armado())) || !(await this.esperaImagen())) return;
    const r = armado();
    const listo = limpia(r);
    if (!listo) { this.dice('No se pudo guardar: una imagen no es válida. Quítela y vuelva a intentar.'); return; }
    // Mientras se guarda no se puede escribir: lo escrito entonces no iría en el reporte y volvería después como borrador.
    this.$('#rep-cuerpo').inert = true;
    const relleno = this.$('#rep-sitio')?.value || '';
    try { await this.enCola(() => this.guarda.agrega([listo], true)); } catch (e) {
      console.warn(e);
      this.$('#rep-cuerpo').inert = false;
      this.parte = 'escribe'; // pudo pasar a «Mis reportes» mientras tanto
      this.pinta();
      this.$('#rep-form [type="submit"]').focus();
      this.dice('No se pudo guardar en este navegador. Lo escrito sigue aquí: libere espacio o quite una imagen, y vuelva a intentar.');
      return;
    }
    this.reportes = [...this.reportes, listo];
    this.b = nuevo(this.lee);
    this.parte = 'lista';
    const dicho = await this.manda(listo, como, relleno);
    this.$('#rep-cuerpo').inert = false;
    this.pinta();
    this.dice(dicho || 'Guardado en este navegador. Todavía no lo ve nadie más: exporte el archivo para compartirlo.');
    this.$('#rep-dice').focus();
  }

  /** Envía lo que falte de un reporte ya guardado aquí, como decía el botón (`como`). → qué decir, o '' si el botón era solo guardar. */
  async manda(r, como, relleno = '') {
    if (!como) return '';
    this.dice('Enviando…');
    const anota = async (e) => {
      this.envios.set(e.id, e);
      await this.enCola(() => this.guarda.anotaEnvio(structuredClone(e))).catch((x) => console.warn(x)); // sin la nota solo se podría enviar otra vez, y eso no duplica
    };
    try { return dichoEnviado(await envia(r, como, { antes: this.envios.get(r.id), trampa: relleno, anota }), como); } catch (e) {
      if (e.status === 401) await this.mira(); // la sesión venció: lo que se ofrece ahora puede ser otra cosa
      return dichoFallo(e, this.envios.get(r.id));
    }
  }

  async reintenta(id) {
    if (this.guardando) return;
    this.guardando = true;
    this.$('#rep-cuerpo').inert = true;
    const dicho = await this.manda(this.reportes.find((r) => r.id === id), this.como);
    this.$('#rep-cuerpo').inert = false;
    this.guardando = false;
    this.pinta();
    this.dice(dicho);
    this.$('#rep-dice').focus();
  }

  /** Una imagen que todavía se lee es de este reporte: se la espera. Si no se pudo leer no se guarda sin ella, porque la persona cree que va. */
  async esperaImagen() {
    if (!this.leyendo) return true;
    this.$('#rep-cuerpo').inert = true;
    const entro = await this.leyendo;
    this.$('#rep-cuerpo').inert = false;
    if (entro) return true;
    if (this.parte !== 'escribe') { this.parte = 'escribe'; this.pinta(); }
    this.$('#rep-imagen')?.focus();
    return false;
  }

  marcaFaltas(l) {
    const por = new Map(l);
    for (const k of CAMPOS) {
      const el = this.$(`#rep-${k}`);
      this.$(`#rep-${k}-falta`).textContent = por.get(k) || '';
      if (por.has(k)) el.setAttribute('aria-invalid', 'true'); else el.removeAttribute('aria-invalid');
    }
    this.d.querySelector('[aria-invalid]')?.focus();
    return l.length > 0;
  }

  // --- salir un momento a la página -------------------------------------------------------------------------------------
  /** Cierra la ventana, hace algo sobre la página y la vuelve a abrir en el mismo sitio, pase lo que pase. */
  async afuera(haz, foco) {
    const alto = this.d.scrollTop;
    this.ocupada = true;
    this.d.close();
    this.boton.hidden = true;
    try { await haz(); } catch (e) { this.dice(e.message); } finally {
      this.ocupada = false;
      this.boton.hidden = false;
      this.d.showModal();
      this.pintaAdjuntos();
      this.$(foco)?.focus({ preventScroll: true });
      this.d.scrollTop = alto;
    }
  }

  senala() {
    return this.afuera(async () => {
      const s = await senala();
      if (s) this.b.contexto.elemento = s;
      this.dice({ '': 'Ese elemento no se pudo identificar. Señale uno cercano.' }[s] ?? (s ? 'Elemento señalado.' : 'No se señaló nada.'));
      this.guardaBorrador();
    }, '[data-haz="senala"]');
  }

  captura() {
    if (this.lleno()) return null;
    return this.afuera(async () => {
      const url = await deLaPantalla();
      if (url) this.suma(url); else this.dice('No se capturó nada.');
    }, '[data-haz="captura"]');
  }

  lleno() {
    const si = this.b.imagenes.length >= MAX_IMAGENES;
    if (si) this.dice(`Caben ${MAX_IMAGENES} imágenes. Quite una para poner otra.`);
    return si;
  }

  suma(url) {
    this.b.imagenes = [...this.b.imagenes, url];
    this.dice('Imagen agregada. Revísela antes de guardar.');
    this.guardaBorrador();
  }

  /** → ¿quedó en el reporte para el que se eligió? Si mientras se leía se borró lo escrito, no pasa al siguiente. */
  async lee1(archivo, b) {
    if (this.lleno()) return false;
    try {
      const url = await deArchivo(archivo);
      if (this.b === b) this.suma(url);
      return true;
    } catch (e) { this.dice(e.message); return false; }
  }

  /** Lo que se elige se lee de a uno, y `leyendo` dice si todo entró. */
  async adjunta(archivo) {
    const { b, leyendo } = this;
    const este = this.leyendo = (async () => { const antes = await leyendo; return (await this.lee1(archivo, b)) && antes !== false; })();
    await este;
    if (this.leyendo === este) this.leyendo = null;
    if (this.parte !== 'escribe') return;
    this.pintaAdjuntos();
    this.$('#rep-imagen').focus();
  }

  // --- el archivo -------------------------------------------------------------------------------------------------------
  exporta(i) {
    const ahora = new Date().toISOString();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([paquete(partes(this.reportes)[i], ahora)], { type: 'application/json' }));
    a.download = `reportes-observatorio-${ahora.slice(0, 16).replace(/[:T]/g, '-')}${i ? `-parte-${i + 1}` : ''}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    this.dice('Se descargó el archivo con los reportes.');
  }

  async importa(archivo) {
    try {
      if (archivo.size > MAX_ARCHIVO) throw new Error('El archivo pesa más de 30 MB.');
      const { nuevos, repetidos, malos } = importa(await archivo.text(), this.reportes);
      if (nuevos.length) await this.enCola(() => this.guarda.agrega(nuevos));
      this.reportes = [...this.reportes, ...nuevos];
      this.pinta();
      this.dice(`Se agregaron ${nuevos.length}. Ya estaban: ${repetidos}. No se pudieron leer: ${malos}.`);
    } catch (e) { this.dice(e.message || 'No se pudo guardar lo importado.'); }
    this.$('#rep-dice').focus();
  }

  async borra(id) {
    try { await this.enCola(() => this.guarda.borra(id)); } catch (e) { console.warn(e); this.dice('No se pudo borrar.'); return; }
    this.reportes = this.reportes.filter((r) => r.id !== id);
    const enviado = this.envios.delete(id);
    this.pinta();
    this.dice(`Reporte borrado de este navegador.${enviado ? ' Lo que ya se envió sigue en el servidor.' : ''}`);
    this.$('#rep-dice').focus();
  }

  // --- los controles ----------------------------------------------------------------------------------------------------
  haz(que, i) {
    const HACE = {
      cierra: () => this.d.close(), senala: () => this.senala(), captura: () => this.captura(), exporta: () => this.exporta(i),
      sinElemento: () => { this.b.contexto.elemento = ''; this.guardaBorrador(); this.pintaAdjuntos(); this.$('[data-haz="senala"]').focus(); },
      aqui: () => { Object.assign(this.b, contextoDe(this.lee), { conLugar: false, sin: [] }); this.guardaBorrador(); this.pinta(); this.$('[data-haz="aqui"]').focus(); this.dice('Se tomó la pantalla que se ve ahora.'); },
      descarta: () => this.descarta(),
      apaga: () => { this.d.close(); this.apaga(); },
    };
    HACE[que]?.();
  }

  /** Dos toques: el primero avisa. Lo escrito no vuelve. */
  descarta() {
    const x = this.$('[data-haz="descarta"]');
    if (!x.dataset.seguro) { x.dataset.seguro = '1'; x.textContent = 'Toque otra vez para borrar lo escrito'; return; }
    this.b = nuevo(this.lee);
    this.guardaBorrador();
    this.pinta();
    this.dice('Se borró lo escrito.');
    this.$('#rep-titulo').focus();
  }

  toca(e) {
    const x = e.target.closest('button');
    if (!x) return;
    if (x.dataset.parte) { this.parte = x.dataset.parte; this.dice(''); this.pinta(); } else if (x.dataset.envia) this.reintenta(x.dataset.envia);
    else if (x.dataset.borra) this.borra(x.dataset.borra);
    else if (x.dataset.quita) { this.b.imagenes = this.b.imagenes.filter((_, i) => i !== Number(x.dataset.quita)); this.guardaBorrador(); this.pintaAdjuntos(); this.dice('Imagen quitada.'); this.$('#rep-imagen').focus(); } else this.haz(x.dataset.haz, Number(x.dataset.i));
  }

  cambia({ target: t }) {
    if (t.type === 'file') { this.archivo(t); return; }
    if (t.dataset.con) this.b.sin = t.checked ? this.b.sin.filter((k) => k !== t.dataset.con) : [...this.b.sin, t.dataset.con];
    else if ('lugar' in t.dataset) this.b.conLugar = t.checked;
    else if (CAMPOS.includes(t.name)) { this.b.campos[t.name] = t.value; this.ayudas(); }
    this.guardaBorrador(false);
  }

  archivo(t) {
    const f = t.files[0];
    if (!f) return;
    if (t.id === 'rep-imagen') this.adjunta(f); else this.importa(f);
    t.value = '';
  }

  escucha() {
    const fin = new AbortController(), vuelve = () => this.vuelve();
    document.addEventListener('visibilitychange', vuelve, { signal: fin.signal });
    window.addEventListener('focus', vuelve, { signal: fin.signal }); // si entró en otra ventana, la página no dejó de verse
    this.d.addEventListener('click', (e) => this.toca(e));
    this.d.addEventListener('input', (e) => { if (e.target.type !== 'file') this.cambia(e); });
    this.d.addEventListener('change', (e) => { if (e.target.type === 'file') this.cambia(e); });
    this.d.addEventListener('submit', (e) => { e.preventDefault(); this.guardaReporte(); });
    // El aviso de cierre llega después: si la ventana ya se volvió a abrir (una captura cancelada al instante), no se quita.
    this.d.addEventListener('close', () => { if (!this.ocupada && !this.d.open) { fin.abort(); this.d.remove(); this.boton.focus(); } });
  }
}

let guardada = null; // una sola por página: la de memoria no se puede volver a abrir sin perder lo que tiene
export async function abreVentana(op) {
  guardada ||= abreGuarda();
  const guarda = await guardada;
  const [borrador, reportes, envios] = await Promise.all([guarda.borrador(), guarda.lista(), guarda.envios()]);
  new Ventana(op, guarda, recupera(borrador), reportes.map(limpia).filter(Boolean), new Map(envios.map((e) => [e.id, e]))).abre();
}
