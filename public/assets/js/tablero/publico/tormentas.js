// «Tormentas»: qué llueve ahora, qué probabilidad hay de lluvia fuerte en las próximas 6 horas y qué lugares propios lo
// necesitan saber a tiempo. Aquí se pide, se reparte y se dibuja; qué se dice lo decide tormentas/lectura.js.
//
// Cada parte se dibuja en su propia caja: la actualización de cada pocos minutos no borra lo que alguien está escribiendo.
import { html, $ } from '../../lib/dom.js';
import { DEP_NAMES } from '../../lib/departamentos.js';
import { joinEs } from '../../lib/lista.js';
import { reloj } from '../tiempo.js';
import { descomprime, SIN_DATO, valorEn } from '../tormentas/malla.js';
import { capitales, CON_TIEMPO, decide, dice, distritosDe, dura, enPunto, espera, ESPERA_MAXIMA, falta, faltantes, lluviaEn, MINUTO, titulares, tramo, ventanas, vigencia } from '../tormentas/lectura.js';
import * as L from '../tormentas/lugares.js';
import { acerca, CON_RECORRIDO, describe, deshace, leyenda, mapa, mueve, recuadro } from '../tormentas/mapa.js';
import { aciertos, costo } from '../tormentas/aciertos.js';
import { deptoEn, dibujaCerca, distritoEn, recuadroDe } from '../tormentas/cerca.js';
import { porSatelite } from '../ciudades.js';
import { almacen } from '../zoom-datos.js';
import { aleja, distritoDe, distritosDe as losDistritos, lee as leeLugar } from '../zoom-niveles.js';
import { deLaCiudad } from '../zoom-vista.js';
import { Radar } from './tormentas-radar.js';

const API = '/api/tablero/tormentas';
const BASE = new URL('../../../peru-map.json', import.meta.url);
const LISTAS = new URL('../../../tablero/lugares/', import.meta.url);
/** Un pedido que no contesta en este tiempo se corta: si se quedara esperando, la página no volvería a pedir nunca. */
const PACIENCIA = 20e3;
const PASO = [-1, 0, 1, 2, 3]; // en orden de reloj; abre en la que da tiempo de actuar
const EN_LISTA = 15;

const SENAMHI = html`<a href="https://www.senamhi.gob.pe/?p=aviso-meteorologico" rel="noopener" target="_blank">Avisos del SENAMHI</a>`;
const FLECHAS = [['Oeste', '←', '-1,0'], ['Norte', '↑', '0,-1'], ['Sur', '↓', '0,1'], ['Este', '→', '1,0']];
const ORDENADOS = Object.entries(DEP_NAMES).sort((a, b) => a[1].localeCompare(b[1], 'es'));
const departamentos = (elegido) => ORDENADOS.map(([c, n]) => html`<option value="${c}" ${c === elegido ? html`selected` : ''}>${n}</option>`);

const PARTES = html`<p class="to-que" data-desde="1"><b>Proyección del Observatorio ENSO Perú, no un aviso oficial.</b> ${SENAMHI}</p>
  <section class="ra" aria-labelledby="ra-h"></section>
  <h2>Satélite: lluvia fuerte en las próximas 6 horas, en todo el Perú</h2>
  <p class="to-estado" data-desde="1"></p>
  <div class="to-cuerpo"><section class="to-izq" aria-label="Mapa"><div class="to-pasos" role="group" aria-label="Qué hora se muestra"></div>
    <div class="to-mapa"></div><div class="to-pie"></div></section>
  <div class="to-der"><section class="to-titular" aria-label="En resumen"></section>
    <section class="to-lugares" aria-labelledby="to-h-lugares"><h2 id="to-h-lugares">Mis lugares</h2><div class="to-lista"></div><p class="to-mensaje" role="status"></p><div class="to-agrega"></div></section>
    <section class="to-distritos"></section><section class="to-aciertos"></section></div></div>
  <p class="to-aviso" data-desde="1">Cálculo automático con imágenes de satélite: lluvia, no inundación ni huaico.
    ${SENAMHI} · <a href="https://observatorio.senamhi.gob.pe/investigadores/tiempo/radar" rel="noopener" target="_blank">Radar del SENAMHI, cada 5 minutos</a>
    · Pronóstico del SENAMHI a 2 horas: <a href="https://observatorio.senamhi.gob.pe/avisos/aviso-lluvia-muy-corto-plazo/radar" rel="noopener" target="_blank">con radar, en Piura, Lima e Ica</a>, <a href="https://www.senamhi.gob.pe/?p=reportes-nowcasting" rel="noopener" target="_blank">con satélite</a></p>
  <p class="to-aviso" data-desde="1">Datos: lluvia del satélite GOES-19 y modelo GFS, de la <a href="https://registry.opendata.aws/noaa-goes/" rel="noopener" target="_blank">NOAA</a>; modelo IFS, © <a href="https://www.ecmwf.int/en/forecasts/datasets/open-data" rel="noopener" target="_blank">ECMWF</a> (<a href="https://creativecommons.org/licenses/by/4.0/deed.es" rel="noopener" target="_blank">CC BY 4.0</a>). Este observatorio los transforma; ninguno de los dos respalda el resultado.</p>`;

async function pide(url, que) {
  const r = await fetch(url, { signal: AbortSignal.timeout(PACIENCIA) });
  if (!r.ok) throw new Error(`${que}: HTTP ${r.status}`);
  return r.json();
}

export async function montar(caja, { resto, anota }) {
  const base = await pide(BASE, 'el mapa del Perú');
  if (!caja.isConnected) return;
  caja.innerHTML = String(PARTES);
  const p = new Pagina(caja, base, Object.hasOwn(DEP_NAMES, resto) ? resto : '', anota);
  await p.conecta();
}

const NO_GUARDA = 'Este navegador no deja guardar: sus lugares se perderán al cerrar la página.';
const NO_QUITA = 'Este navegador no deja guardar el cambio: lo que quitó volverá al abrir otra vez la página.';
/** El título de la pestaña sin lo que esta página le puso delante: al volver, la anterior puede no haberlo quitado todavía. */
const sinPrefijo = (titulo) => titulo.replace(/^(?:\([^)]*\) )+/, '');

/** Cómo volver a encontrar un botón o un campo después de dibujar otra vez su caja. */
function seniaDe(nodo) {
  if (nodo.id) return `#${nodo.id}`;
  const [dato] = Object.entries(nodo.dataset);
  return dato ? `[data-${dato[0]}="${CSS.escape(dato[1])}"]` : null;
}

/** Los botones que hacen lo mismo en cada fila («Quitar»). */
const serieDe = ({ id, dataset }) => (!id && Object.keys(dataset).length ? `[data-${Object.keys(dataset)[0]}]` : '');

/** El que quedó en el puesto del que ya no está, o el último. Nunca un desplegable: con el foco ahí, las flechas con que alguien baja
 * por la página cambian el umbral de sus avisos sin que lo vea. */
function vecino(caja, serie, puesto) {
  const quedan = serie ? [...caja.querySelectorAll(serie)] : [];
  return quedan[Math.min(puesto, quedan.length - 1)] || $('button, input, summary, [tabindex]', caja);
}

/** Lo que una persona tiene a medias en una parte de la página: el foco, lo escrito y lo abierto. */
function enUso(caja) {
  const activo = caja.ownerDocument.activeElement, estaba = caja.contains(activo), serie = estaba ? serieDe(activo) : '';
  return {
    estaba, senia: estaba ? seniaDe(activo) : null, serie, puesto: serie ? [...caja.querySelectorAll(serie)].indexOf(activo) : -1, abiertos: [...caja.querySelectorAll('details[id][open]')].map((x) => x.id),
    escrito: [...caja.querySelectorAll('input[id]')].filter((x) => x.value !== x.defaultValue).map((x) => [x.id, x.value]),
  };
}

function repone(caja, { estaba, senia, serie, puesto, abiertos, escrito }) {
  for (const [id, valor] of escrito) { const x = $(`#${id}`, caja); if (x) x.value = valor; }
  for (const id of abiertos) $(`#${id}`, caja)?.setAttribute('open', '');
  if (estaba) ((senia && $(senia, caja)) || vecino(caja, serie, puesto))?.focus({ preventScroll: true });
}

const faltaDato = (total, sin) => (sin ? html`<p>${sin >= total ? `De ninguna de las ${total} hay dato del satélite: no se sabe.` : `De ${sin} de las ${total} falta dato del satélite.`}</p>` : '');

const tablaDistritos = (lista, vs, umbral) => html`<div class="to-tabla" id="to-t-distritos" role="region" tabindex="0" aria-label="Probabilidad por distrito"><table class="tb-tabla"><thead><tr><th scope="col">Distrito</th>${vs.map((v) => html`<th scope="col">${tramo(v)}</th>`)}</tr></thead>
        <tbody>${lista.map((d) => html`<tr><th scope="row">${d.nombre} <span class="tb-nota">${DEP_NAMES[d.ubigeo.slice(0, 2)]}</span></th>${d.p.map((x) => html`<td class="${x >= umbral ? 'to-si' : ''}">${dice(x)}</td>`)}</tr>`)}</tbody></table></div>`;

class Pagina {
  constructor(caja, base, dep, anota) {
    Object.assign(this, { caja, base, doc: null, falla: '', dep, anota, k: CON_TIEMPO - 1, propio: L.lee(), leido: L.lee(), sinGuardar: false, elegido: null, lista: null, listaDe: '', busqueda: '', todos: false, avisados: new Map(), puesto: new Map(), seguidas: 0, dicho: '', quitados: [] });
    this.lugar = leeLugar(dep);
    this.geo = almacen({ avisa: () => this.llegaronLimites() });
    this.encuadra();
    this.radar = new Radar(this.$('.ra'), base, (clave) => this.porSatelite(clave));
    this.titulo = sinPrefijo(caja.ownerDocument.title);
  }

  $(sel) { return $(sel, this.caja); }

  /** Dibuja una parte (o una lista de partes) si cambió. Quien estaba leyendo, en un botón o escribiendo ahí sigue donde estaba. */
  pon(sel, contenido) {
    const caja = this.$(sel), nuevo = String(html`${contenido}`);
    if (this.puesto.get(sel) === nuevo) return;
    const uso = enUso(caja);
    caja.innerHTML = nuevo;
    this.puesto.set(sel, nuevo);
    repone(caja, uso);
  }

  // --- Datos -------------------------------------------------------------------------------------------------------

  /** Lo que dice el satélite de una ciudad. Sin respuesta todavía, o con una falla, no se sabe si alguien envió un pronóstico. */
  porSatelite(clave) {
    if (!this.doc && this.falla) return 'no se pudo leer el pronóstico';
    return this.contesto ? porSatelite(this.doc, clave, Date.now()) : 'se está cargando el pronóstico';
  }

  async actualiza() {
    const habia = this.doc?.generadoEn;
    try {
      const doc = await pide(API, 'el servidor del observatorio');
      if (doc) Object.assign(this, { vs: ventanas(doc), lluvia: descomprime(doc.lluvia) }); // antes de darlo por bueno: si no se lee, queda el anterior
      Object.assign(this, { doc, falla: '', contesto: true });
    } catch (e) {
      this.falla = `No se pudo leer el cálculo (${e.name === 'TimeoutError' ? 'el servidor no contesta' : e.message}). `; // lo ya recibido vale hasta que venza
    }
    this.seguidas = this.doc?.generadoEn === habia ? this.seguidas + 1 : 0;
    if (!this.caja.isConnected) return;
    this.dibuja();
    this.radar.dibuja(); // donde el radar no da predicción, va lo que dice el satélite
  }

  /** Cada minuto mira el reloj, sin red: así vence lo viejo aunque no haya internet. Pide cuando toca el cálculo siguiente, si
   * la página está a la vista o hay lugares guardados; y de inmediato al volver de otra pestaña, si ya tocaba. */
  conecta() {
    const doc = this.caja.ownerDocument;
    this.caja.addEventListener('click', (e) => this.clic(e));
    this.caja.addEventListener('change', (e) => this.cambio(e));
    this.caja.addEventListener('input', (e) => { if (e.target.id === 'to-busca') this.buscar(e.target.value); });
    this.caja.addEventListener('submit', (e) => { e.preventDefault(); if (e.target.matches('.to-coordenadas')) this.guardaCoordenadas(); else this.guardaElegido(); });
    let pidiendo = false, toca = 0;
    const siToca = async (primera = false) => {
      const restan = toca - Date.now(); // más de lo que se espera nunca: corrigieron la hora del equipo
      if (pidiendo || (restan > 0 && restan <= ESPERA_MAXIMA) || (doc.hidden && !this.propio.lugares.length && !primera)) return;
      pidiendo = true;
      try { await this.actualiza(); } finally {
        pidiendo = false;
        const cuanto = espera(this.doc, Date.now(), this.seguidas) * (1 + 0.1 * Math.random()); // para que no pidan todos a la vez
        toca = Date.now() + Math.min(ESPERA_MAXIMA, cuanto); // con el reloj del equipo atrasado saldría más larga
      }
    };
    const alGuardarOtra = (e) => { if (this.caja.isConnected && [L.CLAVE, null].includes(e.key)) this.relee(); };
    const minuto = setInterval(() => {
      if (!this.caja.isConnected) {
        clearInterval(minuto);
        doc.removeEventListener('visibilitychange', alVolver);
        doc.defaultView.removeEventListener('storage', alGuardarOtra);
        return;
      }
      this.dibuja();
      siToca();
      this.radar.minuto();
    }, MINUTO);
    const alVolver = () => { if (!doc.hidden && this.caja.isConnected) { this.relee(); siToca(); this.radar.minuto(); } };
    doc.addEventListener('visibilitychange', alVolver);
    doc.defaultView.addEventListener('storage', alGuardarOtra); // solo avisa de lo que guardan las otras pestañas
    doc.defaultView.addEventListener('hashchange', () => { doc.title = this.titulo; }, { once: true }); // al irse, sin esperar al minuto
    this.radar.minuto();
    return siToca(true);
  }

  // --- Dibujo ------------------------------------------------------------------------------------------------------

  dibuja() {
    const v = vigencia(this.doc, Date.now());
    this.vale = v.vale;
    // Para el lector de pantalla va todo junto al final. Los minutos cambian siempre; que venció se dice una vez.
    const decir = this.caja.dataset.clase !== v.clase && ('clase' in this.caja.dataset || v.clase !== 'normal') ? v.texto : '';
    this.caja.dataset.clase = v.clase;
    this.$('.to-estado').className = `to-estado to-${v.clase}`;
    this.pon('.to-estado', html`${this.doc?.demo ? html`<span class="tb-ejemplo">Datos de ejemplo</span> ` : ''}${this.falla}${v.texto}${v.vale ? html` ${faltantes(this.doc)}` : ''}`);
    this.dibujaPasos();
    this.dibujaMapa();
    this.pon('.to-titular', v.vale ? titulares(this.doc, this.propio.umbral).map((t) => html`<p class="${t.cuantos ? 'to-hay' : ''}">${t.texto}</p>`) : '');
    this.dibujaLugares(decir);
    if (!this.$('#to-busca')) this.dibujaAgrega();
    this.dibujaDistritos();
    this.pon('.to-aciertos', this.doc ? aciertos(this.doc, this.propio.umbral) : '');
  }

  dibujaPasos() {
    const nombre = (k) => (k < 0 ? html`Lluvia de las ${reloj(this.doc.imagen.hora)}<small>lo que vio el satélite</small>` : html`${tramo(this.vs[k])}<small>${falta(this.vs[k], Date.now())}</small>`);
    this.pon('.to-pasos', this.vale ? PASO.map((k) => html`<button type="button" class="tb-btn" data-k="${k}" aria-pressed="${String(k === this.k)}">${nombre(k)}</button>`) : '');
  }

  /** Cómo quedaría el recuadro con un botón: «0.6» acerca y «-1,0» corre. */
  otraVista(cuanto) {
    const son = String(cuanto).split(',').map(Number);
    return son.length > 1 ? mueve(this.vista, son, this.base) : acerca(this.vista, son[0], this.base);
  }

  /** Un botón que no cambiaría nada, como las flechas con todo el Perú a la vista, se ve apagado. Sigue recibiendo el foco: apagarlo de verdad lo soltaría. */
  quieto(cuanto) { return this.otraVista(cuanto).every((v, i) => Math.abs(v - this.vista[i]) < 0.01) ? html` aria-disabled="true"` : ''; }

  /** Lleva el recuadro al lugar elegido. Mientras no llegan sus límites se ve el departamento, y `debe` lo deja pendiente. */
  encuadra() {
    if (this.lugar.depto) this.geo.pide(this.lugar);
    this.ajusta();
  }

  ajusta() {
    const justo = recuadroDe(this.lugar, this.geo.datos);
    this.debe = Boolean(this.lugar.depto && !justo);
    this.vista = justo || recuadro(this.base, this.dep);
  }

  llegaronLimites() {
    if (!this.caja.isConnected || !this.doc) return;
    if (this.debe) this.ajusta();
    this.dibujaMapa();
  }

  /** Del país al departamento, a un distrito y a su ciudad, o de vuelta. */
  va(lugar) {
    const otro = lugar.depto !== this.dep;
    Object.assign(this, { lugar, dep: lugar.depto });
    if (otro) this.anota(this.dep);
    this.encuadra();
    this.dibujaMapa();
    if (otro) this.dibujaDistritos();
  }

  /** Las listas y el botón que hacen lo mismo que tocar el mapa. */
  mandosDeCerca() {
    const { lugar, geo: { datos } } = this, d = distritoDe(datos.capitales, lugar.distrito);
    if (!lugar.depto) return '';
    const atras = aleja(lugar), a = atras.distrito ? d?.nombre : atras.depto ? DEP_NAMES[atras.depto] : 'todo el Perú';
    return html`<label>Distrito <select id="to-distrito"><option value="${lugar.depto}">Todos</option>${losDistritos(datos.capitales, lugar.depto).map((x) => html`<option value="${x.codigo}" ${x.codigo === lugar.distrito ? html`selected` : ''}>${x.nombre} (${x.provincia})</option>`)}</select></label>
      ${d ? html`<button type="button" class="tb-btn" data-ciudad aria-pressed="${String(lugar.ciudad)}">Ciudad: ${d.capital || d.nombre}</button>` : ''}<button type="button" class="tb-btn" data-atras>← Volver a ${a || 'todo el distrito'}</button>`;
  }

  dibujaMapa() {
    if (!this.vale) { this.pon('.to-mapa', html`<p class="tb-vacio">Sin proyección para mostrar.</p>`); this.pon('.to-pie', ''); return; }
    const { doc } = this, { umbral } = this.propio, datos = { hora: doc.imagen.hora, lluvia: doc.lluvia, celdas: this.lluvia, ventanas: this.vs, tormentas: doc.tormentas };
    this.pon('.to-mapa', mapa(this.caja.ownerDocument, this.base, datos, { caja: this.vista, k: this.k, px: this.pixel() }, { lugares: this.propio.lugares, elegido: this.elegido, umbral, cerca: dibujaCerca(this.lugar, this.geo.datos, this.pixel()) }));
    const hueco = (this.k < 0 ? this.lluvia : this.vs[this.k].celdas).includes(SIN_DATO);
    this.pon('.to-pie', html`${leyenda(this.k, doc.lluvia.clases, hueco, umbral)}
      <div class="to-zoom"><label>Ver <select id="to-dep"><option value="">Todo el Perú</option>${departamentos(this.dep)}</select></label>${this.mandosDeCerca()}
        <button type="button" class="tb-btn" data-zoom="0.6" aria-label="Acercar"${this.quieto(0.6)}>+</button><button type="button" class="tb-btn" data-zoom="1.67" aria-label="Alejar"${this.quieto(1.67)}>−</button>
        ${FLECHAS.map(([hacia, flecha, cuanto]) => html`<button type="button" class="tb-btn" data-mueve="${cuanto}" aria-label="Mover al ${hacia.toLowerCase()}"${this.quieto(cuanto)}>${flecha}</button>`)}</div>
      <p class="to-punto">${this.elegido ? this.textoElegido() : 'Toque el mapa para ver la probabilidad de un punto y acercarse a su departamento, y luego a su distrito.'}</p>${this.lugar.distrito ? html`<p class="tb-nota" data-desde="1">Cada cuadro de color es una celda del cálculo: acercarse no lo hace más fino.</p>` : ''}${this.lugar.ciudad ? deLaCiudad(this.lugar, this.geo.datos) : ''}${this.k < 0 ? this.textoTormentas() : ''}`);
  }

  textoTormentas() {
    const { tormentas, tormentasVistas, modelo } = this.doc;
    if (!tormentas.length) return html`<p class="tb-nota" data-desde="1">${this.lluvia.includes(SIN_DATO) ? 'El satélite no ve ninguna tormenta donde hay dato. Hay zonas sin dato.' : 'El satélite no ve ninguna tormenta.'}</p>`;
    const enMapa = tormentas.length > CON_RECORRIDO ? `El mapa marca las ${CON_RECORRIDO} con más lluvia de ${tormentasVistas}. ` : '';
    return html`<p class="tb-nota" data-desde="2">${enMapa}Línea azul: por dónde vino. Línea magenta: por dónde iría hasta la hora escrita si nada cambia; el círculo contuvo a 9 de cada 10 de las que siguieron. Más allá no se dibuja recorrido: una hora después solo ${Math.round(modelo.siguenPct)} de cada 100 siguen siendo la misma tormenta.</p>
      <details id="to-texto"><summary id="to-texto-abre">Las tormentas en texto (${tormentas.length} de ${tormentasVistas})</summary><ul>${tormentas.map((t) => html`<li>${describe(t)}. Está en ${t.centro.join(', ')}.</li>`)}</ul></details>`;
  }

  /** Unidades del mapa por píxel de pantalla. El alto máximo es el de tormentas.css (74 % de la ventana). */
  pixel() {
    const ancho = this.$('.to-mapa').clientWidth || 600, alto = this.caja.ownerDocument.defaultView.innerHeight * 0.74;
    return Math.max(this.vista[2] / ancho, this.vista[3] / alto);
  }

  textoElegido() {
    const e = this.elegido, p = enPunto(this.vs, e.lat, e.lon);
    if (p.includes('fuera')) return 'Ese punto está fuera del Perú: ahí no se calcula.';
    return html`<b>${e.nombre}</b> <span class="tb-nota">${e.lat.toFixed(3)}, ${e.lon.toFixed(3)}</span>: ${this.vs.map((v, i) => html`<span class="to-dato">${tramo(v)} <b>${dice(p[i])}</b></span> `)}<span class="to-dato">Última imagen: ${lluviaEn(this.doc.lluvia, this.lluvia, e.lat, e.lon)}</span>
      <form class="to-guarda"><label>Nombre <input id="to-nombre" value="${e.nombre === 'Punto elegido' ? '' : e.nombre}" maxlength="80" required></label><button class="tb-btn">Guardar en mis lugares</button></form>`;
  }

  /** `antes`: lo que hay que decirle al lector de pantalla antes de lo de los lugares. */
  dibujaLugares(antes = '') {
    const { umbral, minutos, lugares } = this.propio, ahora = Date.now();
    const opciones = (lista, v, texto) => lista.map((x) => html`<option value="${x}" ${x === v ? html`selected` : ''}>${texto(x)}</option>`);
    const filas = lugares.map((l) => {
      const p = this.vale ? enPunto(this.vs, l.lat, l.lon) : [];
      return { l, p, d: this.vale ? decide(this.vs, p, this.propio, ahora) : null };
    });
    const orden = { ya: 0, a_tiempo: 1, sin: 2, fuera: 3, tranquilo: 4 };
    if (this.vale) filas.sort((a, b) => orden[a.d.estado] - orden[b.d.estado] || (b.d.p ?? 0) - (a.d.p ?? 0));
    const enRiesgo = filas.filter((f) => ['ya', 'a_tiempo'].includes(f.d?.estado)), ciegos = filas.filter((f) => f.d?.estado === 'sin');
    const fuera = filas.filter((f) => f.d?.estado === 'fuera').length;
    this.pon('.to-lista', html`<p class="to-ajuste"><label>Marcar desde <select id="to-umbral">${opciones(L.UMBRALES, umbral, (x) => `${x} %`)}</select></label>
        <label>Necesito <select id="to-minutos">${opciones(L.MINUTOS, minutos, (x) => dura(x))}</select> para actuar</label></p>
      ${this.doc ? html`<p class="tb-nota" data-desde="2">${costo(this.doc, umbral)}</p>` : ''}
      ${!lugares.length ? html`<p class="tb-nota" data-desde="2">Agregue sus locales, casas o rutas para ver cuáles pueden recibir lluvia fuerte y con cuánto tiempo. Se guardan solo en este navegador: no se envían a ninguna parte.</p>`
    : html`<p><b>${this.vale ? `${enRiesgo.length} de ${lugares.length} con ${umbral} % o más${ciegos.length ? `; de ${ciegos.length} no se sabe` : ''}${fuera ? `; ${fuera} fuera del Perú, sin cálculo` : ''}` : 'Sin dato para sus lugares'}</b></p>
      <p class="tb-nota" data-desde="2">No envía avisos: se actualiza solo mientras esta página esté abierta.</p>
        <ul class="to-mios">${filas.map(({ l, p, d }) => html`<li class="to-e-${d?.estado || 'sin'}"><b>${l.nombre}</b> <span>${d ? d.texto : 'Sin dato vigente.'}</span>${this.horas(l, p)}<button type="button" class="tb-link" data-quita="${L.id(l)}" aria-label="Quitar ${l.nombre}">Quitar</button></li>`)}</ul>`}`);
    this.di([antes, this.novedades(enRiesgo, ciegos)].filter(Boolean).join(' '));
  }

  /** Las cuatro ventanas de un lugar: la frase de arriba habla de la primera que llega al umbral, y la peor puede ser otra. */
  horas(l, p) {
    if (!p.length || p.includes('fuera')) return '';
    return html`<span class="to-horas">${p.map((x, k) => html`<span class="${x >= this.propio.umbral ? 'to-si' : ''}">${tramo(this.vs[k])} <b>${dice(x)}</b></span> `)}<span>Última imagen: ${lluviaEn(this.doc.lluvia, this.lluvia, l.lat, l.lon)}</span></span>`;
  }

  /** Un lugar que entra en riesgo, o que deja de verse, se dice una vez: en el título de la pestaña y para el lector de pantalla. */
  novedades(enRiesgo, ciegos) {
    const clave = (f) => L.id(f.l), como = (f) => String(f.d.ventana ?? 'sin'), antes = this.avisados;
    const nuevos = (filas) => filas.filter((f) => antes.get(clave(f)) !== como(f));
    const dicen = [[nuevos(enRiesgo), 'en riesgo'], [nuevos(ciegos), 'sin dato']].filter(([filas]) => filas.length);
    this.avisados = new Map([...enRiesgo, ...ciegos].map((f) => [clave(f), como(f)]));
    this.caja.ownerDocument.title = `${this.prefijo(enRiesgo.length, ciegos.length)}${this.titulo}`;
    return dicen.map(([filas, que]) => `${filas.length} de sus lugares ${que}: ${filas.slice(0, 3).map((f) => `${f.l.nombre}, ${f.d.texto}`).join(' ')}${filas.length > 3 ? ` Y ${filas.length - 3} más en la lista.` : ''}`).join(' ');
  }

  prefijo(enRiesgo, ciegos) {
    if (!this.propio.lugares.length) return '';
    if (!this.vale) return '(sin datos) ';
    const partes = [enRiesgo && `${enRiesgo} en riesgo`, ciegos && `${ciegos} sin dato`].filter(Boolean);
    return partes.length ? `(${partes.join(', ')}) ` : '';
  }

  /** Para el lector de pantalla. */
  di(texto) { const voz = this.caja.ownerDocument.getElementById('anuncio'); if (voz && texto) voz.textContent = texto; }

  dibujaAgrega() {
    this.pon('.to-agrega', html`<details ${this.propio.lugares.length ? '' : html`open data-abierto`}><summary>Agregar un lugar</summary>
      <p class="to-ajuste"><label>Departamento <select id="to-lista-dep"><option value="">Elija…</option>${departamentos(this.dep)}</select></label>
        <label>Negocio, colegio, pueblo… <input id="to-busca" type="search" autocomplete="off" placeholder="p. ej. mercado Sullana"></label></p>
      <div class="to-hallados" aria-live="polite"></div>
      <form class="to-coordenadas to-ajuste"><label>O escriba el nombre <input id="to-c-nombre" maxlength="80" required></label><label>y su latitud y longitud <input id="to-c-punto" placeholder="-5.19, -80.63" autocomplete="off" required></label><button class="tb-btn">Guardar</button></form>
      <p class="tb-nota" data-desde="1">También puede tocar el mapa y guardar ese punto, o <label class="to-archivo">cargar un CSV <input id="to-csv" type="file" accept=".csv,text/csv,text/plain"></label> con nombre, latitud y longitud. <button type="button" class="tb-link" data-baja>Descargar mis lugares</button> · <button type="button" class="tb-link" data-borra>Borrar todos</button></p>
      <p class="tb-nota" data-desde="1">Lugares: © colaboradores de <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">OpenStreetMap</a> (ODbL). <span data-desde="3">La búsqueda ocurre en su navegador.</span></p></details>`);
  }

  dibujaDistritos() {
    if (!this.vale) { this.pon('.to-distritos', ''); return; }
    const k = Math.max(0, this.k), todos = distritosDe(this.doc, [k], 10).filter((d) => !this.dep || d.ubigeo.startsWith(this.dep));
    const lista = this.todos ? todos : todos.slice(0, EN_LISTA), donde = this.dep ? ` en ${DEP_NAMES[this.dep]}` : '', { total, sin } = capitales(this.doc, [k], this.dep);
    const nadie = sin >= total ? '' : `Ninguna${sin ? ' de las otras' : ''} llega a 10 %. No descarta lluvia fuerte.`;
    this.pon('.to-distritos', html`<h2>Capitales de distrito${donde}, de ${tramo(this.vs[k])}</h2>
      ${faltaDato(total, sin)}
      ${!todos.length ? html`<p>${nadie}</p>` : html`<p class="tb-nota" data-desde="2">Llegan a 10 % o más ${todos.length} de ${total}. Las demás no están en la tabla.</p>${tablaDistritos(lista, this.vs, this.propio.umbral)}
        ${todos.length > EN_LISTA ? html`<button type="button" class="tb-link" data-todos>${this.todos ? 'Ver menos' : `Ver los ${todos.length}`}</button>` : ''}`}`);
  }

  // --- Lo que hace la persona --------------------------------------------------------------------------------------

  clic(e) {
    const b = e.target.closest('button'), { dataset } = b || { dataset: {} };
    const acciones = {
      k: () => { this.k = Number(dataset.k); this.dibujaPasos(); this.dibujaMapa(); this.dibujaDistritos(); },
      zoom: () => { this.debe = false; this.vista = this.otraVista(dataset.zoom); this.dibujaMapa(); },
      mueve: () => { this.debe = false; this.vista = this.otraVista(dataset.mueve); this.dibujaMapa(); },
      ciudad: () => this.va({ ...this.lugar, ciudad: !this.lugar.ciudad }),
      atras: () => this.va(aleja(this.lugar)),
      quita: () => { const l = this.propio.lugares.find((x) => L.id(x) === dataset.quita); this.quita([l], `Se quitó ${l.nombre}.`); },
      agrega: () => { const l = this.hallados[Number(dataset.agrega)]; this.suma([L.lugar({ ...l, nombre: `${l.nombre} (${l.distrito})` })]); },
      todos: () => { this.todos = !this.todos; this.dibujaDistritos(); },
      baja: () => this.baja(),
      borra: () => this.borraTodos(),
      deshaz: () => this.suma(this.quitados, 'Volvieron a la lista.'),
    };
    const cual = Object.keys(dataset).find((x) => acciones[x]);
    if (cual) acciones[cual]();
    else if (e.target.closest('.to-mapa svg')) this.tocaMapa(e);
  }

  tocaMapa(e) {
    const svg = this.$('.to-mapa svg'), q = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    const [lat, lon] = deshace(this.base, q.x, q.y);
    if (valorEn(this.vs[0].malla, this.vs[0].celdas, lat, lon) === null) return;
    this.elegido = { nombre: 'Punto elegido', lat, lon };
    this.va(this.pasoHacia([q.x, q.y]));
  }

  /** Un paso más cerca del punto tocado. Ya en su distrito o en la ciudad, el mapa no se mueve. */
  pasoHacia(xy) {
    if (this.lugar.ciudad) return this.lugar;
    const depto = deptoEn(this.base, xy), distrito = depto === this.dep ? distritoEn(this.geo.datos, depto, xy) : '';
    return depto ? leeLugar(distrito || depto) : this.lugar;
  }

  /** Un distrito elegido en la lista se consulta en su capital. */
  vaADistrito(codigo) {
    const d = distritoDe(this.geo.datos.capitales, codigo);
    if (d) { const [lat, lon] = deshace(this.base, ...d.xy); this.elegido = { nombre: d.capital || d.nombre, lat, lon }; }
    this.va(leeLugar(codigo));
  }

  cambio(e) {
    const { id, value } = e.target;
    const acciones = {
      'to-dep': () => this.va(leeLugar(value)),
      'to-distrito': () => this.vaADistrito(value),
      'to-umbral': () => this.cambia((p) => { p.umbral = Number(value); }),
      'to-minutos': () => this.cambia((p) => { p.minutos = Number(value); }),
      'to-lista-dep': () => this.buscar(this.$('#to-busca').value),
      'to-csv': () => this.carga(e.target.files[0]),
    };
    acciones[id]?.();
  }

  mensaje(texto) { this.dicho = texto; this.pon('.to-mensaje', texto); }

  /** Trae lo guardado ahora, que otra pestaña pudo cambiar, y le suma lo que esta no pudo guardar. */
  junta() {
    const hay = L.lee();
    Object.assign(this, { propio: L.junta(this.leido, this.propio, hay), leido: hay });
  }

  relee() {
    this.junta();
    this.dibuja();
  }

  /** Cada cambio se hace sobre lo guardado ahora, no sobre lo que esta pestaña leyó al abrir: si no, la última en guardar borra lo
   * que agregó la otra. `hace` cambia lo propio y devuelve qué decir. Si el navegador no deja guardar, se dice después: en lo ya
   * dicho puede estar el botón de deshacer. `aviso`: qué falta decir si no quedó guardado. */
  cambia(hace, aviso = () => NO_GUARDA) {
    this.junta();
    this.dicho = hace(this.propio) || this.dicho;
    this.sinGuardar = !L.guarda(this.propio);
    this.leido = L.lee();
    this.pon('.to-mensaje', this.sinGuardar ? html`${this.dicho} ${aviso(this.leido.lugares)}` : this.dicho);
    this.dibuja();
  }

  /** Quitar se puede deshacer hasta el mensaje siguiente. */
  quita(fuera, texto) {
    this.quitados = fuera;
    this.cambia((p) => {
      p.lugares = L.quita(p.lugares, fuera);
      return html`${texto} <button type="button" class="tb-link" data-deshaz>Deshacer</button>`;
    }, (guardados) => (L.quita(guardados, fuera).length < guardados.length ? NO_QUITA : ''));
    // Solo si el foco se perdió: quien pulsa Enter dos veces en «Borrar todos» no debe caer en «Deshacer» y traerlos de vuelta.
    const { body, activeElement } = this.caja.ownerDocument;
    if (activeElement === body) this.$('[data-deshaz]')?.focus({ preventScroll: true });
  }

  borraTodos() {
    this.relee(); // también los que otra pestaña acaba de agregar: así «Deshacer» los devuelve
    if (!this.propio.lugares.length) return;
    this.quita(this.propio.lugares, 'Se borraron todos los lugares de este navegador.');
    if (this.leido.lugares.length) this.mensaje('Este navegador no deja borrar lo guardado: sus lugares volverán al abrir otra vez la página. Bórrelos desde los ajustes del navegador, en los datos de este sitio.');
  }

  /** `bien`: qué decir si entraron todos. */
  suma(nuevos, bien = '') {
    const van = nuevos.filter(Boolean);
    this.cambia((p) => {
      const r = L.agrega(p.lugares, van);
      p.lugares = r.lugares;
      return bien && r.entraron === van.length ? bien : L.resumen(r);
    });
  }

  guardaElegido() {
    this.suma([L.lugar({ ...this.elegido, nombre: this.$('#to-nombre').value })]);
    this.elegido = null;
    this.dibujaMapa();
  }

  guardaCoordenadas() {
    const l = L.lugar({ ...L.coordenadas(this.$('#to-c-punto').value), nombre: this.$('#to-c-nombre').value });
    if (!l) { this.mensaje('Ese punto no se entiende o no cae en el Perú. Escriba primero la latitud, por ejemplo -5.19, -80.63.'); return; }
    this.suma([l]);
    this.$('.to-coordenadas').reset();
  }

  async buscar(texto) {
    this.busqueda = texto;
    const dep = this.$('#to-lista-dep').value, dice = (t) => this.pon('.to-hallados', html`<p>${t}</p>`);
    if (!dep) { dice('Elija primero el departamento.'); return; }
    if (this.listaDe !== dep) {
      dice('Cargando la lista de lugares…');
      try {
        this.lista = L.prepara(await pide(new URL(`${dep}.json`, LISTAS), 'la lista de lugares'));
        this.listaDe = dep;
      } catch (e) { dice(`No se pudo cargar: ${e.message}. Puede tocar el mapa y guardar el punto.`); return; }
    }
    if (this.busqueda !== texto || this.$('#to-lista-dep').value !== dep) return; // ya se escribió otra cosa
    const { total, lugares } = L.busca(this.lista, texto);
    this.hallados = lugares;
    if (!lugares.length) { dice(texto.trim().length < 3 ? 'Escriba al menos 3 letras.' : 'No está en OpenStreetMap con ese nombre. Puede tocar el mapa y guardar el punto.'); return; }
    this.pon('.to-hallados', html`<ul>${lugares.map((l, i) => html`<li><button type="button" class="tb-link" data-agrega="${i}">${l.nombre}</button> <span class="tb-nota">${l.tipo}, ${l.distrito}</span></li>`)}</ul>${total > lugares.length ? html`<p class="tb-nota" data-desde="1">Hay ${total}: agregue otra palabra, por ejemplo el distrito.</p>` : ''}`);
  }

  async carga(archivo) {
    if (!archivo) return;
    const { buenos, malas } = L.deCsv(await archivo.text());
    this.suma(buenos);
    if (malas.length) this.mensaje(`${this.$('.to-mensaje').textContent} ${malas.length === 1 ? 'Una fila' : `${malas.length} filas`} sin usar (falta el nombre o el punto no cae en el Perú): ${joinEs(malas, 10)}.`);
  }

  baja() {
    const doc = this.caja.ownerDocument, url = URL.createObjectURL(new Blob([L.aCsv(this.propio.lugares)], { type: 'text/csv' }));
    Object.assign(doc.createElement('a'), { href: url, download: 'mis-lugares.csv' }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
