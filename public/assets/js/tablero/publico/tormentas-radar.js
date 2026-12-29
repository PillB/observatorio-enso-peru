// La sección «Radar» de la página de tormentas: Piura y Lima, próximas 2 horas. Pide su propio documento, aparte del de satélite: si uno falla,
// el otro sigue. Qué se dice lo decide tormentas/radar.js.
import { html, $ } from '../../lib/dom.js';
import { corta } from '../../lib/lista.js';
import { reloj } from '../tiempo.js';
import { descomprime } from '../tormentas/malla.js';
import { tramo } from '../tormentas/lectura.js';
import { acierta, CIUDADES, cuantosSinSaber, describe, enLugar, listaDeManchas, ningunoConLluvia, NO_VE, porcentajes, sinSaber, vigencia } from '../tormentas/radar.js';
import { leyendaDeRadar, mapaDeRadar } from '../tormentas/radar-mapa.js';

export const API_RADAR = '/api/tablero/radar';
const OFICIAL = 'https://observatorio.senamhi.gob.pe/avisos/aviso-lluvia-muy-corto-plazo/radar';
const PACIENCIA = 20e3, CADA = 5 * 60e3, EN_LISTA = 5;
/** Cuánto ocupa el mapa a lo alto, igual que en `.ra-svg`: el ancho sale de ahí, y con él el tamaño de los nombres. */
const ALTO = 0.6;
const MOTIVO = { TimeoutError: 'el servidor no contesta', TypeError: 'sin conexión', SyntaxError: 'la respuesta no se entiende' };

const MARCO = html`<h2 id="ra-h">Radar: la lluvia de las próximas 2 horas en Piura y Lima</h2><p class="ra-falla tb-nota"></p>
  <div class="ra-dos">${CIUDADES.map(([clave, nombre]) => html`<section class="ra-uno" data-radar="${clave}" aria-label="Radar de ${nombre}"><div class="ra-cab"></div><div class="ra-cuerpo"></div></section>`)}</div>
  <p class="tb-nota">Pronóstico experimental de este observatorio, no oficial: mueve la lluvia que vio el radar, y no sabe de la que nacerá. El oficial a 2 horas es el del
    <a href="${OFICIAL}" rel="noopener" target="_blank">SENAMHI, con radar</a>. <span class="ra-credito"></span></p>`;

/** Cómo volver a encontrar el elemento con el foco cuando se redibuja: un botón de hora o el título de una lista plegada. */
const marca = (e) => (e.dataset.paso ? `[data-paso="${e.dataset.paso}"]` : `#${e.parentElement.id} > summary`);

export class Radar {
  /** `porSatelite(clave)`: lo que dice de esa ciudad el pronóstico de más abajo, para cuando su radar no da ninguno. */
  constructor(caja, base, porSatelite) {
    Object.assign(this, { caja, base, porSatelite, doc: null, leido: false, falla: '', paso: {}, puesto: new Map(), toca: 0, pidiendo: false });
    caja.innerHTML = String(MARCO);
    caja.addEventListener('click', (e) => this.clic(e));
  }

  /** Se llama cada minuto y al volver a la pestaña: vence lo viejo aunque no haya red, y pide si ya toca. */
  minuto() {
    this.dibuja();
    const restan = this.toca - Date.now(); // más de lo que se espera nunca: corrigieron la hora del equipo
    if (this.pidiendo || (restan > 0 && restan <= CADA) || this.caja.ownerDocument.hidden) return null;
    return this.actualiza();
  }

  async actualiza() {
    this.pidiendo = true;
    try {
      const r = await fetch(API_RADAR, { signal: AbortSignal.timeout(PACIENCIA) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      this.recibe(await r.json());
      this.falla = '';
    } catch (e) {
      this.falla = `No se pudo leer el pronóstico de radar (${MOTIVO[e.name] ?? e.message}).`;
    } finally {
      this.pidiendo = false;
      this.toca = Date.now() + CADA;
    }
    if (this.caja.isConnected) this.dibuja();
  }

  /** Lo da por bueno si se puede dibujar entero, con todas sus horas. Si no, queda el anterior: si se guardara, la página no volvería a pedir. */
  recibe(doc) {
    const antes = this.doc;
    this.doc = doc;
    try {
      if (doc && !Array.isArray(doc.radares)) throw new Error('sin la lista de radares');
      for (const r of (doc?.radares ?? []).filter((x) => CIUDADES.some(([clave]) => clave === x.clave))) {
        this.uno(r.clave, r.nombre, Date.now());
        for (const datos of [r.ahora, ...r.pasos.map((p) => p.datos)]) descomprime({ ...r.malla, datos });
      }
    } catch (cause) {
      this.doc = antes;
      throw new Error('llegó incompleto', { cause });
    }
    this.leido = true;
  }

  /** Antes de la primera respuesta no se sabe si hay pronóstico: no es lo mismo que «todavía no hay». */
  estado(clave, ahora) {
    if (this.leido) return vigencia(this.doc, clave, ahora);
    return { vale: false, clase: 'sin', texto: this.falla ? 'No se sabe: no se pudo leer el radar. No quiere decir que no llueva.' : 'Cargando el radar…' };
  }

  pon(sel, contenido) {
    const caja = $(sel, this.caja), nuevo = String(html`${contenido}`);
    if (!caja || this.puesto.get(sel) === nuevo) return;
    // Lo que alguien está leyendo sigue abierto, y quien va con teclado no pierde su lugar.
    const activo = caja.ownerDocument.activeElement, foco = caja.contains(activo) ? marca(activo) : null;
    const abiertos = [...caja.querySelectorAll('details[open]')].map((d) => `#${d.id}`);
    caja.innerHTML = nuevo;
    this.puesto.set(sel, nuevo);
    for (const id of abiertos) $(id, caja)?.setAttribute('open', '');
    if (foco) $(foco, caja)?.focus({ preventScroll: true });
  }

  dibuja() {
    const ahora = Date.now();
    this.pon('.ra-falla', this.falla);
    this.pon('.ra-credito', html`${this.doc?.credito ?? ''}${this.doc?.demo ? ' Datos de ejemplo.' : ''}`);
    for (const [clave, nombre] of CIUDADES) {
      const v = this.estado(clave, ahora), cuerpo = this.cuerpo(v, clave, nombre, ahora); // antes que la hora: nunca una hora nueva sobre un cuerpo viejo
      this.pon(`[data-radar=${clave}] .ra-cab`, html`<h3>${nombre}</h3><p class="ra-estado ra-${v.clase}">${v.texto}</p>`);
      this.pon(`[data-radar=${clave}] .ra-cuerpo`, cuerpo);
    }
  }

  cuerpo(v, clave, nombre, ahora) {
    if (v.vale) return this.uno(clave, nombre, ahora);
    return v.sinComprobar ? this.mientras(clave, nombre) : '';
  }

  /** Qué mirar en su lugar. */
  mientras(clave, nombre) {
    return html`<p class="ra-titular"><b>${nombre}, por satélite:</b> ${this.porSatelite(clave)}.</p>
      <p>Con radar, a 2 horas: <a href="${OFICIAL}" rel="noopener" target="_blank">el pronóstico del SENAMHI</a>.</p>
      <p class="tb-nota">Del radar de ${nombre} se publica solo la señal sin filtrar. La sección empieza a dar horas y lugares cuando comprobemos que lo que marca es lluvia.</p>`;
  }

  uno(clave, nombre, ahora) {
    const r = this.doc.radares.find((x) => x.clave === clave), ciudad = enLugar(r, r.ciudad, ahora), pct = porcentajes(r, r.ciudad, this.doc.ventanas, ahora);
    return html`<p class="ra-titular ra-${ciudad.estado}"><b>${nombre}:</b> ${ciudad.texto}.</p>${NO_VE[clave] ? html`<p class="tb-nota ra-no-ve">${NO_VE[clave]}</p>` : ''}
      ${pct.length ? html`<p class="ra-pct">Probabilidad de ${pct[0].que === 'fuerte' ? 'lluvia fuerte' : 'lluvia'} a menos de ${r.radar.cercaKm} km: ${pct.map((x) => html`<span class="to-dato">${tramo(x)} <b>${x.p} %</b></span> `)}</p>` : ''}
      ${this.mapa(r, ahora)}${this.manchas(r)}${this.distritos(r, ahora)}<p class="tb-nota ra-acierta">${acierta(r)}</p>`;
  }

  mapa(r, ahora) {
    const k = Math.min(this.paso[r.clave] ?? 0, r.pasos.length), paso = k ? r.pasos[k - 1] : null;
    const a = (m) => reloj(new Date(Date.parse(r.imagen) + m * 60e3).toISOString()), caja = $(`[data-radar=${r.clave}]`, this.caja);
    const falta = (m) => Math.round((Date.parse(r.imagen) + m * 60e3 - ahora) / 60e3), cuando = (m) => (falta(m) > 0 ? `en ${falta(m)} min` : 'ya pasó');
    const { ownerDocument } = this.caja, ancho = Math.min(caja?.clientWidth || 400, (ALTO * ownerDocument.defaultView.innerHeight * r.malla.columnas) / r.malla.filas);
    const celdas = descomprime({ ...r.malla, datos: paso ? paso.datos : r.ahora });
    return html`<div class="ra-pasos" role="group" aria-label="Qué hora se muestra">${[{ minutos: 0 }, ...r.pasos].map((p, i) => html`<button type="button" class="tb-btn" data-de="${r.clave}" data-paso="${i}" aria-pressed="${String(i === k)}">${a(p.minutos)}<small>${i ? cuando(p.minutos) : 'imagen'}</small></button>`)}</div>
      ${mapaDeRadar(ownerDocument, this.base, r, paso, celdas, ancho)}${leyendaDeRadar(r, paso)}`;
  }

  manchas(r) {
    if (!r.manchas.length) return html`<p>A las ${reloj(r.imagen)} el radar no veía ninguna mancha de lluvia que se pueda seguir.</p>`;
    const { titulo, nota } = listaDeManchas(r);
    return html`<p>La más intensa, a las ${reloj(r.imagen)}: ${describe(r, r.manchas[0])}.</p>${r.manchas.length > 1 ? html`<details id="ra-m-${r.clave}"><summary>${titulo}</summary><ul>${r.manchas.map((m) => html`<li>${describe(r, m)}</li>`)}</ul>${nota ? html`<p class="tb-nota">${nota}</p>` : ''}</details>` : ''}`;
  }

  distritos(r, ahora) {
    const n = cuantosSinSaber(r, this.doc.ventanas, ahora), nose = n ? html`<p>${sinSaber(r, n)}</p>` : '', ninguno = ningunoConLluvia(r, this.doc.ventanas, ahora);
    if (!r.distritos.length) return html`${ninguno ? html`<p>${ninguno}</p>` : ''}${nose}`;
    const fila = (d) => html`<li><b>${d.nombre}</b>: ${enLugar(r, d, ahora).texto}</li>`, { van, faltan } = corta(r.distritos, EN_LISTA);
    return html`<p><b>${r.distritos.length} de ${r.distritosVistos}</b> capitales de distrito con lluvia cerca o por llegar:</p><ul class="ra-lista">${van.map(fila)}</ul>
      ${faltan ? html`<details id="ra-d-${r.clave}"><summary>Ver ${faltan} más</summary><ul class="ra-lista">${r.distritos.slice(van.length).map(fila)}</ul></details>` : ''}${nose}`;
  }

  clic(e) {
    const b = e.target.closest('button[data-paso]');
    if (!b) return;
    this.paso[b.dataset.de] = Number(b.dataset.paso);
    this.dibuja();
  }
}
