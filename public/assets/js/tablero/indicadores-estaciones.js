// Las dos filas de «Indicadores» sobre la red de medición: pluviómetros que marcan cero donde debió llover y ríos que ya se
// desbordaron antes de llegar al rojo. Los documentos los escribe estaciones.yml cada noche (docs/estaciones-y-rios.md) y los
// copia al sitio observatory.yml. Ninguna es un aviso: la primera es una duda sobre el aparato; la segunda, historia.
import { html } from '../lib/dom.js';
import { fmtDate, fmtNumber } from '../lib/format.js';
import { estado, falta, tabla } from './indicadores-sitio.js';
import { enlace, hora } from './piezas.js';
import { fechaCorta, horasDesde } from './tiempo.js';

/** La revisión corre cada noche: pasados dos días, se detuvo. */
const PLAZO = 48;
const CERO = 'Pluviómetros que marcan cero donde debió llover', RIOS = 'Ríos que ya se desbordaron por debajo del rojo';
const DUDA = { cero_dudoso: 'Cero dudoso', en_observacion: 'En observación' };

const nombre = (e) => (e.nombre === 'NN' ? 'Sin nombre en la fuente' : e.nombre);
const lugar = (e) => [e.distrito, e.provincia, e.departamento].filter((x) => x && x !== 'NN').join(', ');

export function dePluviometros(doc, ahora) {
  if (!doc) return [falta(doc, 'pluviometros', 'desempeno', CERO)];
  const de = (k) => doc.resumen[k] || 0, sinJuicio = de('sin_datos') + de('sin_prueba');
  const dudosos = Object.keys(DUDA).flatMap((k) => doc.estaciones.filter((e) => e.estado === k));
  return [{
    id: 'pluviometros', clase: 'desempeno', titulo: CERO, chip: estado(!(horasDesde(doc.generadoEn, ahora) <= PLAZO), 'Conteo'), hora: doc.generadoEn, origen: 'SENAMHI y satélite de la NOAA',
    texto: `${fmtNumber(de('cero_dudoso'))} con cero dudoso y ${fmtNumber(de('en_observacion'))} en observación, de ${fmtNumber(doc.estaciones.length)}. De ${fmtNumber(sinJuicio)} no se puede saber`,
    ir: { href: '#/detalle/lluvia', texto: 'Detalle' },
    cuerpo: () => html`<p>Marcan cero en días en que, por el satélite y las estaciones vecinas, lo más probable era que lloviera. Es una duda sobre la medida, no una falla comprobada. Mientras dure, su cero no prueba que no llovió.</p>
      ${dudosos.length ? tabla(['Estación', 'Por qué se duda'], dudosos.map((e) => html`<tr><th scope="row">${nombre(e)}<br><span class="tb-fuente">${lugar(e)}</span></th><td><b>${DUDA[e.estado]}.</b> ${e.texto}</td></tr>`)) : html`<p>Ninguno en esta revisión.</p>`}
      <p>De ${fmtNumber(sinJuicio)} no se puede saber: ${fmtNumber(de('sin_datos'))} sin datos y ${fmtNumber(de('sin_prueba'))} donde no hubo días de lluvia para comprobarlo. Los otros ${fmtNumber(de('mide_lluvia'))} registran lluvia.</p>
      <p class="tb-fuente">Lluvia publicada hasta el ${fechaCorta(doc.hasta)}; revisión: ${hora(doc.generadoEn, ahora)}. Fuentes: ${doc.fuentes.join('; ')}.</p>`,
  }];
}

const caudal = (valor, unidad) => `${fmtNumber(valor, Number.isInteger(valor) ? 0 : 2)} ${unidad}`;

/** Lo que propone este observatorio (null: no propone). Va después del rojo oficial y dice de quién es. */
const propone = ({ propuesta: p, unidad }) => (p ? html` Nivel de aviso sugerido por este observatorio, no oficial: desde ${caudal(p.valor, unidad)} (confianza ${p.confianza}).` : '');

/** Qué se sabe del agua en ese momento. La medida casi nunca es la del instante en que el río salió: `salida` dice si ya
 * estaba afuera. */
const DESBORDE = { antes: 'Ya se había desbordado cuando se midieron', con_menos: 'Ya se había desbordado, con menos agua, cuando se midieron', despues: 'Se desbordó después de medirse' };
const alMedir = (caso) => DESBORDE[caso.salida] || 'Hubo desborde en la crecida en que se midieron';

function rio(e) {
  const caso = e.casos.find((c) => c.id === e.desbordeDesde);
  return html`<tr><th scope="row">${e.rio}<br><span class="tb-fuente">${e.nombre}, ${e.departamento}</span></th>
    <td>${caso ? html`<b>${alMedir(caso)} ${caudal(caso.valor, caso.unidad)}</b> (${enlace(caso.fuenteDesborde, fmtDate(caso.fecha))}). ` : ''}<b>Rojo oficial: ${caudal(e.rojo.valor, e.unidad)}</b> (${enlace(e.rojo.fuente, e.rojo.emisor || 'fuente')}).${propone(e)}<br>${e.texto}</td></tr>`;
}

export function deDesbordes(doc) {
  if (!doc) return [falta(doc, 'desbordes', 'riesgo', RIOS)];
  const de = (k) => doc.resumen[k] || 0, bajo = doc.estaciones.filter((e) => e.lectura === 'bajo_el_rojo');
  return [{
    id: 'desbordes', clase: 'riesgo', titulo: RIOS, chip: ['conteo', 'Historia'], hora: `${doc.casosHasta}T17:00:00Z`, boletin: true, origen: 'Prensa, SENAMHI y ANA',
    texto: `${fmtNumber(de('bajo_el_rojo'))} de ${fmtNumber(doc.estaciones.length)} estaciones revisadas. En ${fmtNumber(de('sin_desborde_confirmado'))} no se halló un desborde confirmado, que no es lo mismo que ninguno`,
    ir: { href: '#/detalle/rios', texto: 'Detalle' },
    cuerpo: () => html`<p><b>Son desbordes pasados, no lo que pasa hoy.</b> ${doc.aviso}</p>
      ${tabla(['Río y estación', 'Qué se sabe'], bajo.map(rio))}
      <p class="tb-fuente">Casos revisados hasta el ${fmtDate(doc.casosHasta)}. ${doc.fuentes.join(' ')}</p>`,
  }];
}
