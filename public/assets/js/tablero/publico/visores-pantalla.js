// La pantalla de los diez visores: la tira para elegir, el dibujo grande, su texto por escenas y, debajo, de dónde sale.
import { $, $$, html, raw } from '../../lib/dom.js';
import { sinMovimiento } from '../efectos-vista.js';
import { monta } from '../visores/base.js';
import { bajo, cede, libre, medida } from './visores-cabe.js';
import { escenario } from './visores-escenario.js';
import { dibujaTablas, tablas } from './visores-tabla.js';
import { AYUDA, T, VISORES, avisos, encabezado, ojo, plano, porque, revision, sello } from './visores-textos.js';

const ANGOSTA = 620; // por debajo de este ancho se usa el dibujo alto, hecho para el teléfono
const COLUMNA = '(max-width: 900px)'; // la misma medida que visores.css
const CHICA = { W: 400, H: 230, mini: true, densidad: 0.75, quieto: true };
const MEJOR = { motor: 2, rios: 1, capas: 3, bloques: 1, red: 4, tablero: 1, cascada: 2, quiebre: 1, loma: 2, bifurca: 2 }; // la escena que mejor lo muestra en chico
const NO_OFICIAL = 'Análisis propio, no oficial.';
const titulo = (v) => `${v.n}. ${v.nombre}`;

/** «motor/3» → el visor y su escena. Lo que no existe abre el primero, desde el comienzo. */
export function lugar(resto, visores = VISORES) {
  const [id, n] = resto.split('/'), v = visores.find((x) => x.id === id);
  if (!v) return { visor: visores[0], escena: 0 };
  const k = Number.parseInt(n, 10) - 1;
  return { visor: v, escena: k >= 0 && k < v.escenas.length ? k : 0 };
}

const marco = () => html`<p class="vis-al"><span></span><span data-desde="2"></span></p><p class="vis-ojo" data-desde="1" hidden></p>
  <div class="vis-tira" role="group" aria-label="Elija uno de los diez visores">${VISORES.map((v) => html`<button type="button" data-visor="${v.id}"><i></i><span>${titulo(v)}</span></button>`)}</div>
  <div class="vis-salto"><button type="button" class="vis-b" data-salta="-1" aria-label="Visor anterior"><span aria-hidden="true">←</span></button><select aria-label="Elija un visor">${VISORES.map((v) => html`<option value="${v.id}">${titulo(v)}</option>`)}</select><button type="button" class="vis-b" data-salta="1" aria-label="Visor siguiente"><span aria-hidden="true">→</span></button></div>
  <section class="vis-visor" aria-labelledby="vis-nombre">
    <div class="vis-escena"><div class="vis-lienzo"></div></div>
    <div class="vis-dice"><p class="vis-quien"><strong id="vis-nombre"></strong> <span class="vis-marca"></span></p><div aria-live="polite"><h2></h2><p class="vis-bajada" data-desde="2"></p></div><p class="vis-rev" data-desde="1" hidden></p><p class="vis-tarde" data-desde="1" hidden></p></div>
    <div class="vis-falta" hidden><h3>Este visor está sin datos</h3><p></p></div>
    <div class="vis-manos">
      <div class="vis-pasos" role="group" aria-label="Escenas"></div>
      <div class="vis-fila"><button type="button" class="vis-b vis-b1" data-hace="contar">Contar la historia</button><button type="button" class="vis-b" data-hace="pausar">Pausar</button><button type="button" class="vis-b" data-hace="presentar">Presentar</button></div>
      <div class="vis-llaves" hidden><p class="vis-llaves-t"></p><div class="vis-fila"></div><p class="vis-cuenta" data-desde="2"></p></div>
      <p class="vis-ayuda" data-desde="2"></p>
    </div>
  </section>
  <section class="vis-debajo" aria-label="Para qué sirve y de dónde sale"><p>${NO_OFICIAL}</p><p class="vis-sirve" data-desde="2"></p><p class="vis-explica" data-desde="3"></p><p class="vis-fuente" data-desde="2"></p><details class="vis-datos"><summary>Ver los datos en una tabla</summary><div></div></details></section>
  <div class="vis-globo" hidden></div>`;

/** Las miniaturas se dibujan de a una, para que la pantalla abra rápido, y una sola vez por página. */
const chicas = new Map();
function miniatura(v) {
  if (!chicas.has(v.id)) {
    const api = monta(v, { ...CHICA, escena: Math.min(MEJOR[v.id], v.escenas.length - 1) });
    api.nodo.setAttribute('aria-hidden', 'true');
    chicas.set(v.id, { nodo: api.nodo, claro: !api.hace.lienzo });
  }
  return chicas.get(v.id);
}
function tira(caja, k = 0) {
  const v = VISORES[k], i = v && $(`[data-visor=${v.id}] i`, caja);
  if (!i || !caja.isConnected || i.offsetParent === null) return;
  if (v.listo) {
    const { nodo, claro } = miniatura(v);
    i.classList.toggle('vis-claro', claro);
    i.replaceChildren(nodo);
  } else i.textContent = 'Sin datos';
  setTimeout(tira, 40, caja, k + 1);
}

const pone = (caja, cual, t) => { const n = $(cual, caja); n.textContent = t; n.hidden = !t; };
const minus = (t) => t.charAt(0).toLowerCase() + t.slice(1);

class Pantalla {
  constructor(caja, { resto, anota }) {
    Object.assign(this, { caja, anota, quieto: sinMovimiento(), historia: null, ...lugar(resto) });
    caja.innerHTML = String(marco());
    this.escenario = escenario($('.vis-lienzo', caja), { nodoGlobo: $('.vis-globo', caja), pasa: (dt) => this.pasa(dt), alTocar: () => this.textos() });
    const a = encabezado();
    pone(caja, '.vis-al span', a.texto);
    pone(caja, '.vis-al [data-desde]', a.mas);
    $('.vis-al', caja).classList.toggle('vis-atrasado', a.tarde);
    pone(caja, '.vis-ojo', ojo());
    this.rotulos();
    caja.addEventListener('click', (ev) => this.alTocar(ev));
    $('.vis-salto select', caja).addEventListener('change', (ev) => this.elige(ev.target.value));
    this.abre(this.escena);
    tira(caja);
    this.alCambiarDeAncho();
  }

  get h() { return this.escenario.api.hace; }
  get angosta() { return this.caja.clientWidth <= ANGOSTA; }

  // ---------- elegir ----------
  alTocar({ target }) {
    const b = target.closest('button');
    if (!b) return;
    const { visor, salta, paso, llave, hace } = b.dataset;
    if (visor) this.elige(visor);
    else if (salta) this.elige(VISORES[(VISORES.indexOf(this.visor) + Number(salta) + VISORES.length) % VISORES.length].id);
    else if (paso) { this.para(); this.va(Number(paso)); $(`[data-paso="${paso}"]`, this.caja)?.focus(); }
    else if (llave) this.abreLlave(Number(llave));
    else if (hace) this[hace]();
  }
  elige(id) {
    this.visor = VISORES.find((v) => v.id === id);
    this.abre(0);
  }
  abre(escena) {
    const v = this.visor, { caja } = this;
    this.para();
    this.marca();
    $('.vis-falta', caja).hidden = v.listo;
    $('.vis-escena', caja).hidden = $('.vis-manos', caja).hidden = $('.vis-debajo', caja).hidden = !v.listo;
    pone(caja, '#vis-nombre', titulo(v));
    pone(caja, '.vis-tarde', v.listo ? avisos(v) : '');
    this.tel = this.angosta;
    if (v.listo) this.dibuja(escena);
    else this.vacio();
    this.anota(this.direccion());
  }
  direccion() {
    const k = this.visor.listo ? this.escenario.api.escena : 0;
    return k ? `${this.visor.id}/${k + 1}` : this.visor.id;
  }
  marca() {
    for (const b of $$('.vis-tira button', this.caja)) {
      const es = b.dataset.visor === this.visor.id;
      if (es) b.setAttribute('aria-current', 'true');
      else b.removeAttribute('aria-current');
    }
    $('.vis-salto select', this.caja).value = this.visor.id;
  }
  dibuja(escena) {
    const v = this.visor, { caja } = this;
    this.monta(escena);
    pone(caja, '.vis-ayuda', AYUDA[v.id] ?? '');
    $('.vis-sirve', caja).innerHTML = String(html`<b>Sirve para</b> ${minus(v.sirve)}`);
    pone(caja, '.vis-explica', T(v, v.debajo, this.h));
    pone(caja, '.vis-fuente', `Fuente: ${T(v, v.fuente, this.h)}`);
    this.tablas();
    this.textos();
    this.cabe();
  }
  monta(escena) {
    this.medida = medida({ tel: this.tel, ancho: this.caja.clientWidth, queda: this.queda ?? Infinity });
    this.escenario.pone(this.visor, { tel: this.tel, escena, quieto: this.quieto, medida: this.medida });
    this.ancho = $('.vis-lienzo', this.caja).clientWidth;
  }

  // ---------- que entre en la ventana ----------
  /** Dónde empieza un pedazo, contado desde arriba de la página y no de lo que se ve ahora. */
  tope(cual) { return $(cual, this.caja).getBoundingClientRect().top + (this.presenta ? this.caja.scrollTop : this.ventana.scrollY); }
  /** La primera pantalla entra entera: primero se aprieta lo que rodea al dibujo, y después el dibujo toma el alto que queda. */
  cabe() {
    const { caja } = this, alto = this.ventana.innerHeight;
    caja.classList.remove('vis-apretado');
    this.mide(alto);
    if (this.noEntra(alto)) { caja.classList.add('vis-apretado'); this.mide(alto); }
    const nueva = medida({ tel: this.tel, ancho: caja.clientWidth, queda: this.queda });
    if (nueva.H !== this.medida.H) { this.monta(this.escenario.api.escena); this.textos(); this.ajusta(); } // otra forma: se vuelve a montar en la misma escena
    const falta = this.enColumna || $('.vis-datos', caja).open ? 0 : cede({ alto, desde: this.tope('.vis-debajo'), mide: $('.vis-debajo', caja).offsetHeight });
    if (falta) { this.queda -= falta; this.ajusta(); }
  }
  mide(alto) {
    this.reserva();
    this.desde = this.tope('.vis-escena');
    this.queda = libre({ alto, tope: this.desde });
    this.ajusta();
  }
  /** En una columna, el dibujo saldría más angosto que la pantalla. En dos, el texto y los botones pasarían del borde. */
  noEntra(alto) {
    if (this.enColumna) return this.queda < bajo({ tel: this.tel, ancho: this.caja.clientWidth });
    return this.tope('.vis-manos') + $('.vis-manos', this.caja).offsetHeight > alto;
  }
  ajusta() {
    this.caja.style.setProperty('--queda', `${this.queda}px`);
    this.caja.style.setProperty('--forma', this.medida.W / this.medida.H);
  }
  /** En una columna, el título guarda el alto del más largo del visor: al pasar de escena, ni los números ni el dibujo se mueven. */
  reserva() {
    const v = this.visor, h2 = $('.vis-dice h2', this.caja), copia = h2.cloneNode();
    h2.style.minHeight = '';
    if (!this.enColumna) return;
    Object.assign(copia.style, { minHeight: '', position: 'absolute', visibility: 'hidden', width: `${h2.offsetWidth}px` });
    $('.vis-dice', this.caja).append(copia);
    h2.style.minHeight = `${Math.max(...v.escenas.map((s) => { copia.innerHTML = T(v, s.l, this.h, s); return copia.offsetHeight; }))}px`;
    copia.remove();
  }
  get ventana() { return this.caja.ownerDocument.defaultView; }
  get enColumna() { return this.ventana.matchMedia(COLUMNA).matches; }
  vacio() {
    const { caja, visor: v } = this;
    this.escenario.quita();
    for (const c of ['.vis-pasos', '.vis-llaves .vis-fila', '.vis-datos div']) $(c, caja).replaceChildren();
    $('.vis-falta p', caja).textContent = porque(v);
    this.sello({ texto: 'Sin datos', clase: 'tarde' });
    $('.vis-dice h2', caja).textContent = v.pregunta ?? '';
    for (const c of ['.vis-bajada', '.vis-rev']) pone(caja, c, '');
  }
  sello({ texto, clase }) {
    const m = $('.vis-marca', this.caja);
    m.textContent = texto;
    m.dataset.que = clase;
  }

  // ---------- contar ----------
  va(k) {
    this.escenario.va(k, this.quieto);
    this.textos();
    this.anota(this.direccion());
  }
  /** Mientras se cuenta, el texto es el que se dice en voz alta; si no, el corto. Los dos salen del mismo visor. */
  textos() {
    const v = this.visor, { caja, h } = this, i = this.escenario.api.escena, s = v.escenas[i], corto = T(v, s.s, h, s);
    $('.vis-dice h2', caja).innerHTML = T(v, s.l, h, s);
    const bajada = $('.vis-bajada', caja);
    bajada.hidden = false;
    bajada.dataset.desde = this.historia ? 1 : 2; // pedir la historia ya es pedir su texto
    if (this.historia) bajada.textContent = T(v, s.d, h, s);
    else bajada.innerHTML = corto;
    pone(caja, '.vis-rev', revision(v, s));
    this.sello(sello(v, s));
    this.escenario.api.nodo.setAttribute('aria-label', `${v.nombre}. ${plano(T(v, s.l, h, s))} ${plano(corto)}`);
    $('.vis-pasos', caja).innerHTML = String(html`${v.escenas.map((e, k) => html`<button type="button" data-paso="${k}" ${k === i ? raw('aria-current="step"') : ''} aria-label="Escena ${k + 1}: ${plano(T(v, e.l, h, e))}">${k + 1}</button>`)}`);
    this.llaves();
  }
  contar() {
    if (this.historia) { this.para(); return; }
    this.historia = { t: 0, hasta: 0 };
    if (this.escenario.api.escena) this.va(0);
    else this.textos();
    this.dura();
    this.rotulos();
    if (this.enColumna) $('.vis-quien', this.caja).scrollIntoView({ block: 'start', behavior: this.quieto ? 'auto' : 'smooth' }); // el dibujo y lo que se cuenta, a la vez
    this.escenario.corre();
  }
  /** Cada escena queda lo que toma decir su texto en voz alta. */
  dura() {
    const s = this.visor.escenas[this.escenario.api.escena];
    this.historia = { t: 0, hasta: 1500 + T(this.visor, s.d, this.h, s).length * 62 };
  }
  pasa(dt) {
    if (!this.historia) return false;
    this.historia.t += dt;
    if (this.historia.t <= this.historia.hasta) return true;
    const k = this.escenario.api.escena + 1;
    if (k >= this.visor.escenas.length) { this.para(); return false; }
    this.va(k);
    this.dura();
    return true;
  }
  para() {
    if (!this.historia) return;
    this.historia = null;
    if (this.escenario.api) this.textos();
    this.rotulos();
  }
  pausar() {
    this.quieto = !this.quieto;
    if (this.quieto) this.para();
    this.rotulos();
    this.escenario.calla(this.quieto);
  }
  rotulos() {
    const dice = { contar: this.historia ? 'Dejar de contar' : 'Contar la historia', pausar: this.quieto ? 'Mover' : 'Pausar', presentar: this.presenta ? 'Salir' : 'Presentar' };
    for (const [k, t] of Object.entries(dice)) $(`[data-hace=${k}]`, this.caja).textContent = t;
  }

  // ---------- las llaves de un dibujo ----------
  /** Unos dibujos tienen llaves que solo valen en una escena: ``r`` dice en cuáles. */
  llaveros() {
    const b = this.h.botones?.(), de = (i) => this.visor.escenas[i].r ?? i, roles = b?.r === undefined ? null : [].concat(b.r);
    return { b, aca: !roles || roles.includes(de(this.escenario.api.escena)), va: () => Math.max(0, this.visor.escenas.findIndex((_, i) => roles.includes(de(i)))) };
  }
  llaves() {
    const { b, aca } = this.llaveros(), c = $('.vis-llaves', this.caja);
    c.hidden = !b;
    if (!b) { $('.vis-fila', c).replaceChildren(); return; }
    $('.vis-llaves-t', c).textContent = b.titulo;
    pone(c, '.vis-cuenta', aca ? this.h.cuenta?.() ?? '' : '');
    $('.vis-fila', c).innerHTML = String(html`${b.lista.map((x, k) => html`<button type="button" class="vis-b" data-llave="${k}" aria-pressed="${String(Boolean(aca && x.on))}">${x.t}</button>`)}`);
  }
  abreLlave(k) {
    const { aca, va } = this.llaveros();
    this.para();
    if (!aca) this.va(va());
    const x = this.h.botones().lista[k];
    if (aca || !x.on) x.f();
    this.textos();
    this.escenario.corre();
    $(`[data-llave="${k}"]`, this.caja)?.focus();
  }

  // ---------- debajo ----------
  tablas() {
    const d = $('.vis-datos', this.caja);
    d.hidden = !this.visor.listo || !tablas(this.visor.id).length;
    $('div', d).innerHTML = d.hidden ? '' : String(dibujaTablas(this.visor.id));
  }

  // ---------- presentar y cambiar de ancho ----------
  presentar() { this.pantallaCompleta(!this.presenta); }
  pantallaCompleta(si) {
    const { caja } = this, doc = caja.ownerDocument;
    this.presenta = si;
    caja.classList.toggle('vis-presenta', si);
    this.rotulos();
    if (si) {
      this.escucha = new AbortController();
      const { signal } = this.escucha;
      doc.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') this.pantallaCompleta(false); }, { signal });
      doc.addEventListener('fullscreenchange', () => { if (!doc.fullscreenElement) this.pantallaCompleta(false); }, { signal });
      caja.requestFullscreen?.().catch(() => { /* sin permiso, queda ocupando la ventana */ });
    } else {
      this.escucha?.abort();
      if (doc.fullscreenElement) doc.exitFullscreen().catch(() => {});
    }
    if (this.visor.listo) this.cabe();
  }
  /** Al girar el teléfono o abrir la ventana, el dibujo pasa a su otra medida sin perder la escena. */
  alCambiarDeAncho() {
    new ResizeObserver(() => {
      const ancho = $('.vis-lienzo', this.caja).clientWidth, igual = Math.abs(ancho / (this.ancho || ancho) - 1) < 0.25;
      if (!this.caja.isConnected || !this.visor.listo) return;
      if (this.angosta === this.tel && igual) { if (Math.abs(this.tope('.vis-escena') - this.desde) > 1) this.cabe(); return; } // cambió lo de arriba, por ejemplo «Cuánto texto»
      this.tel = this.angosta;
      this.dibuja(this.escenario.api.escena);
      if (!this.tel) tira(this.caja);
    }).observe(this.caja);
    // La barra de un teléfono sube y baja al desplazarse: ahí el alto solo cuenta al abrir o al girarlo.
    const { ventana } = this, alMedir = () => {
      if (!this.caja.isConnected) ventana.removeEventListener('resize', alMedir);
      else if (this.visor.listo && !this.enColumna) { this.cabe(); tira(this.caja); }
    };
    ventana.addEventListener('resize', alMedir);
  }
}

export const arma = (caja, pedido) => new Pantalla(caja, pedido);
