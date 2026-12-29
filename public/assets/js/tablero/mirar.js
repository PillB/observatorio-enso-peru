// «Para mirar»: las páginas que un especialista abre además del dato que ya leyó el robot. Son enlaces: el tablero no las
// lee, porque solo dan imágenes o no permiten la lectura automática. Un pronóstico comercial no es un aviso oficial.
import { html } from '../lib/dom.js';
import { enlace } from './piezas.js';

const SENAMHI = ['https://observatorio.senamhi.gob.pe/', 'Observatorio del SENAMHI', 'radares de Piura e Ica, satélite, viento y estaciones'];

const PAGINAS = {
  lluvia: [SENAMHI,
    ['https://ecrmm.udep.edu.pe/Radar/lluvia.html', 'Radar de la UDEP', 'lluvia de ahora en Piura y alrededores'],
    ['https://www.windy.com/-5.19/-80.63?rain', 'Windy', 'pronóstico por hora; segunda opinión, no es un aviso oficial'],
    ['https://www.ventusky.com/?p=-5.2;-80.6;7&l=rain-3h', 'Ventusky', 'pronóstico por hora; segunda opinión, no es un aviso oficial']],
  rios: [SENAMHI, ['https://servicios.regionpiura.gob.pe/datosh', 'Chira Piura', 'informe diario de los ríos Chira y Piura y de Poechos, desde 2015'], ['https://global-flood.emergency.copernicus.eu/', 'Copernicus GFM', 'mapa mundial de inundaciones que ve el radar de Sentinel-1']],
  quebradas: [SENAMHI],
  lagunas: [['https://cenmgem.inaigem.gob.pe/monitoreo-tiempo-real', 'INAIGEM', 'visor en tiempo real de las lagunas, con cámaras y niveles']],
  agua: [['https://www.gob.pe/sunass', 'SUNASS', 'regulador del agua en todo el país'], ['https://www.sedapal.com.pe/', 'SEDAPAL', 'cortes, solo de Lima y Callao']],
  transporte: [['https://www.gob.pe/institucion/sutran/campa%C3%B1as/95494-mapa-interactivo-de-alertas', 'SUTRAN', 'mapa de vías interrumpidas y restringidas'],
    ['https://www.gob.pe/institucion/mtc/colecciones/673-reportes-de-emergencias-y-alertas-en-las-vias-nacionales', 'MTC', 'reportes de emergencias en vías nacionales']],
  luz: [['https://gisem.osinergmin.gob.pe/InterrupcionesxSE/', 'OSINERGMIN', 'cortes de luz de los últimos 30 días, en mapa']],
  combustible: [['https://www.facilito.gob.pe/', 'Facilito, OSINERGMIN', 'qué grifos venden y a qué precio'], ['https://www.gob.pe/institucion/osinergmin/noticias', 'OSINERGMIN', 'notas sobre abastecimiento']],
  medicinas: [['https://www.gob.pe/institucion/contraloria/noticias', 'Contraloría', 'visitas a establecimientos de salud'], ['https://www.digemid.minsa.gob.pe/webDigemid/publicaciones/disponibilidad-de-productos-farmaceuticos/', 'DIGEMID', 'existencias por establecimiento, de cada mes'], ['https://www.gob.pe/institucion/minsa/noticias', 'MINSA', 'notas y comunicados']],
  salud: [['https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue', 'CDC Perú', 'sala diaria de dengue, con mapa y distritos']],
  enfermedades: [['https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis', 'CDC Perú', 'sala diaria de leptospirosis, con mapa y distritos']],
  impacto: [['https://www.gob.pe/indeci', 'INDECI y COEN', 'reportes de emergencias, con fallecidos y damnificados']],
  social: [['https://www.gob.pe/defensoria', 'Defensoría del Pueblo', 'reporte mensual de conflictos y alertas']],
  alimentos: [['https://siea.midagri.gob.pe/portal/', 'MIDAGRI', 'precios y abastecimiento'], ['https://www.gob.pe/institucion/pae/noticias', 'PAE', 'entrega de canastas de alimentos en los distritos afectados']],
  enfen: [['https://enfen.imarpe.gob.pe/', 'ENFEN', 'comunicados y sistema de alerta']],
};

const pagina = ([url, nombre, que]) => html`<li>${enlace(url, nombre)}: ${que}</li>`;

export const mirar = (id) => (PAGINAS[id] ? html`<aside class="tb-mirar"><h3>Para mirar</h3><ul>${PAGINAS[id].map(pagina)}</ul></aside>` : '');
