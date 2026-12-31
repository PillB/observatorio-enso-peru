// El dibujo de un desvío: sus calles, el paso que se inunda y la línea de cada sentido; o la carretera, si es entre ciudades. Solo
// dibuja; qué plano se mira lo lleva planos.js. Las líneas las arma python/tools/build_trazos_desvios.py con las calles de OpenStreetMap.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { caja, separa } from './cortes-geo.js';
import { enlace } from './piezas.js';

const LETRA = 0.021;
/** Cuántas veces el ancho de la ventana mide el plano en cada paso de acercamiento. Los anchos están en tablero.css (``tb-zoom-``). */
export const PASOS = 4;

const largo = (m) => (m < 1000 ? `${fmtNumber(m)} m` : `${fmtNumber(m / 1000, 1)} km`);
const capas = (calles) => ['chicas', 'medias', 'grandes', 'tunel'].filter((c) => calles[c]).map((c) => html`<path class="tb-c-${c}" d="${calles[c]}"/>`);
const flecha = (r) => ([x, y, g]) => html`<path class="tb-flecha" transform="translate(${x} ${y}) rotate(${g}) scale(${r})" d="M-1 -1L1.2 0L-1 1Z"/>`;
const rotulo = (letra) => ([texto, x, y, fuerte]) => html`<text x="${x}" y="${y}" font-size="${letra}" class="tb-rotulo${fuerte ? ' tb-rotulo-1' : ''}">${texto}</text>`;
const punto = (r) => ([x, y]) => html`<circle class="tb-inunda" cx="${x}" cy="${y}" r="${r}"/>`;
const marco = (ancho, alto, zoom, dice, cuerpo) => html`<div class="tb-plano-caja" tabindex="0" role="region" aria-label="Plano; se corre por dentro al acercarlo"><svg class="tb-plano-svg tb-zoom-${zoom}" viewBox="0 0 ${ancho} ${alto}" role="img" aria-label="${dice}">${cuerpo}</svg></div>`;

const cruz = (x, y, r) => { const d = `M${x - r} ${y - r}L${x + r} ${y + r}M${x + r} ${y - r}L${x - r} ${y + r}`; return html`<g class="tb-cierre"><path class="tb-orla" d="${d}"/><path class="tb-aspa" d="${d}"/></g>`; };
/** De dónde sale y a dónde llega cada sentido. */
const extremos = ({ va }, r) => html`<circle class="tb-sale" cx="${va[0][0]}" cy="${va[0][1]}" r="${r}"/><circle class="tb-llega" cx="${va[1][0]}" cy="${va[1][1]}" r="${r}"/>`;
const sigue = (k, lado) => (lado < 0 || lado === k ? '' : ' tb-atras');
const linea = (doc, lado) => (l, k) => html`<g class="tb-l tb-l${k}${sigue(k, lado)}"><path class="tb-orla" d="${l.d}"/><path class="tb-via" d="${l.d}"/>${l.f.map(flecha(doc.ancho * 0.008))}${extremos(l, doc.ancho * 0.008)}</g>`;

/** Los botones de cada sentido son también la leyenda: su raya lleva el color de la línea. */
const sentidos = ({ lados }, lado) => html`<div class="tb-capas tb-lados" role="group" aria-label="Qué sentido se resalta">${lados.length > 1 ? html`<button type="button" class="tb-capa" data-lado="-1" aria-pressed="${String(lado < 0)}">Todos</button>` : ''}${lados.map((l, k) => html`<button type="button" class="tb-capa" data-lado="${k}" aria-pressed="${String(lado === k)}"><i class="tb-m-l${k}"></i>${l.hacia} <small>${largo(l.m)}</small></button>`)}</div>`;
const acerca = (zoom) => html`<div class="tb-capas tb-acerca" role="group" aria-label="Tamaño del plano"><button type="button" class="tb-capa" data-acerca="1" ${zoom >= PASOS - 1 ? html`aria-disabled="true"` : ''}>Acercar</button><button type="button" class="tb-capa" data-acerca="-1" ${zoom <= 0 ? html`aria-disabled="true"` : ''}>Alejar</button></div>`;

const FUENTE = (osm) => html`Trazado nuestro sobre las calles de © colaboradores de OpenStreetMap (${osm.split('-').reverse().join('/')}). Las autoridades no publican sus coordenadas: siga la señalización y a la Policía de Tránsito.`;
const pie = (osm, nota) => html`${nota ? html`<p class="tb-plano-ojo">${nota}</p>` : ''}<p class="tb-nota">${FUENTE(osm)}</p>`;
const enOsm = ([lon, lat]) => enlace(`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=17/${lat}/${lon}`, 'Ver el punto en OpenStreetMap');
const pasaPor = ({ lados }, lado) => html`<ul class="tb-calles">${lados.map((l, k) => (lado < 0 || lado === k ? html`<li><i class="tb-m-l${k}"></i><strong>${l.hacia}:</strong> ${l.calles.join(' → ')}</li>` : ''))}</ul>`;

/** Un desvío dentro de la ciudad. */
export function planoCiudad(doc, { lado, zoom }, osm) {
  const { ancho, alto } = doc, letra = ancho * LETRA;
  return html`<div class="tb-plano-mando">${sentidos(doc, lado)}${acerca(zoom)}</div>
    ${marco(ancho, alto, zoom, `Plano de ${doc.titulo} con el desvío de cada sentido. Las calles están escritas debajo.`, html`${capas(doc.calles)}${doc.inunda.map(punto(ancho * 0.016))}${doc.lados.map(linea(doc, lado))}${doc.rotulos.map(rotulo(letra))}`)}
    <p class="tb-nota tb-clave"><i class="tb-m-inunda"></i>Punto que se puede inundar <i class="tb-m-sale"></i>Empieza el desvío <i class="tb-m-llega"></i>Vuelve a su ruta ${doc.calles.tunel ? html`<i class="tb-m-tunel"></i>Paso a desnivel: no va por ahí el desvío ` : ''}${enOsm(doc.donde)}</p>
    ${pasaPor(doc, lado)}${pie(osm, doc.nota)}`;
}

/** Una ruta entre departamentos, sobre el contorno del país. ``pais``: assets/peru-map.json. ``clase``: cómo va su línea (claseVia). Si la línea se trazó
 * sobre un mapa de otro día, lo trae ella (``osm``). */
export function planoCarretera(ruta, pais, { zoom }, osm, { clase, cortes }) {
  const c = caja([ruta.d]), lado = Math.max(c.ancho, c.alto * 1.3), borde = lado * 0.1, ancho = lado + 2 * borde, alto = Math.max(c.alto, lado * 0.6) + 2 * borde;
  const x = c.x + c.ancho / 2 - ancho / 2, y = c.y + c.alto / 2 - alto / 2, letra = ancho * LETRA, r = ancho * 0.006;
  const corre = ([n, a, b]) => [n, a - x, b - y], pueblos = ruta.por.map(corre);
  const nombres = separa(pueblos.map(([texto, a, b]) => ({ texto, x: a, y: b - letra })), letra, { x: 0, ancho });
  return html`<div class="tb-plano-mando"><span class="tb-nota">${fmtNumber(ruta.km)} km</span>${acerca(zoom)}</div>
    ${marco(ancho, alto, zoom, `Mapa de la ruta por ${ruta.por.map(([n]) => n).join(', ')}.`, html`<g transform="translate(${-x} ${-y})">${pais.departments.map((d) => html`<path class="tb-depto" d="${d.d}"/>`)}<g class="tb-l tb-l0${clase}"><path class="tb-orla" d="${ruta.d}"/><path class="tb-via" d="${ruta.d}"/></g></g>
      ${pueblos.map(([, a, b]) => html`<circle class="tb-pueblo" cx="${a}" cy="${b}" r="${r}"/>`)}${cortes.map((k) => pais.points[k.codigo]).filter(Boolean).map(([a, b]) => cruz(a - x, b - y, r * 1.6))}${nombres.map((n) => html`<text x="${n.x}" y="${n.y}" font-size="${letra}" class="tb-rotulo tb-rotulo-1">${n.texto}</text>`)}`)}
    ${pie(ruta.osm || osm, ruta.nota)}`;
}

/** Todos los desvíos de Lima y Callao en un plano. Cada punto y su nombre en la lista abren el suyo. */
export function planoTodas(doc, { zoom }, osm) {
  const r = doc.ancho * 0.009;
  return html`<div class="tb-plano-mando"><span class="tb-nota">Toque un punto, o su nombre en la lista, para ver sus calles.</span>${acerca(zoom)}</div>
    ${marco(doc.ancho, doc.alto, zoom, `Plano de Lima y Callao con ${doc.rutas.length} desvíos. La lista de abajo dice lo mismo.`, html`${capas(doc.calles)}<g class="tb-l tb-l0">${doc.rutas.map((x) => html`<path class="tb-orla" d="${x.d}"/><path class="tb-via" d="${x.d}"/>`)}</g><g class="tb-plano-rutas">${doc.rutas.map((x) => html`<g data-ruta="${x.id}"><title>${x.titulo}</title>${x.xy.map(punto(r))}</g>`)}</g>`)}
    <ul class="tb-plano-lista">${doc.rutas.map((x) => html`<li><button type="button" class="tb-link" data-ruta="${x.id}">${x.titulo}</button></li>`)}</ul>${pie(osm)}`;
}

/** Mientras el plano llega, o si no llegó. */
export const sinPlano = (falla) => html`<p class="tb-vacio" role="status">${falla ? html`El plano no cargó. <button type="button" class="tb-link" data-otravez>Volver a pedirlo</button>` : 'Cargando el plano…'}</p>`;
/** La ruta que no tiene línea lo dice, para que nadie la espere. */
export const sinLinea = () => html`<p class="tb-nota">Aquí no se dibuja su recorrido. Siga la señalización y a la Policía de Tránsito.</p>`;
