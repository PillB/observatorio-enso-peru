// Agua, vías, combustible, medicinas, precios y protestas, sin cuenta. Una sola página para los seis: el resumen que sale en
// «Cómo amaneció», su detalle entero y de cuándo es cada fuente. Dice lo mismo que las pantallas porque usa sus mismas piezas;
// lo que puede mostrar lo decide el servidor (functions/_lib/tablero-publico.js), que solo entrega fuentes públicas.
import { html } from '../../lib/dom.js';
import { cortesDeAgua } from '../cortes.js';
import { geografia } from '../cortes-geo.js';
import { afuera } from '../modelo1.js';
import { detalleDimension } from '../pantalla1.js';
import { chip, enlace, hora } from '../piezas.js';

const API = '/api/tablero/publico';
const PACIENCIA = 20e3;
/** El robot escribe cada hora: con cinco minutos se ve lo nuevo sin gastar. */
const CADA = 5 * 60e3;

/** Id en la dirección → tema del tablero y de qué instituciones sale. */
export const TEMAS = {
  agua: { tema: 'agua', fuentes: /^sunass/, nota: 'El retorno es el que anuncia la empresa: no confirma que el agua ya volvió.' },
  vias: { tema: 'transporte', fuentes: /^mtc/, nota: 'Solo la red vial nacional. Antes de viajar, confirme con el MTC o la SUTRAN.' },
  combustible: { tema: 'combustible', fuentes: /^minem/, nota: 'Solo las emergencias que declara el MINEM. Un grifo sin combustible no figura aquí.' },
  medicinas: { tema: 'medicinas', fuentes: /^contraloria/, nota: 'Son los hospitales que visitó la Contraloría, no todos los que tienen faltantes. Cada nota lleva su enlace.' },
  precios: { tema: 'alimentos', fuentes: /^(?:inei|midagri)/, nota: 'El alza por ciudad es de todos los precios, no solo de los alimentos. El ingreso es el del Gran Mercado Mayorista de Lima.' },
  protestas: { tema: 'social', fuentes: /^defensoria/, nota: 'Conflictos y protestas que registra la Defensoría del Pueblo. El conteo por departamento es mensual.' },
};
const PESTANAS = ['resumen', 'mapa'];
const ESTADO = { ok: ['conteo', 'Al día'], atrasado: ['atrasado', 'Atrasado'], sin_dato: ['sin_dato', 'Sin dato'], error: ['sin_dato', 'No respondió'] };

const fuente = (ahora) => (f) => html`<li>${chip(...ESTADO[f.estado])} ${enlace(f.url, f.institucion)}: ${f.producto}. ${f.datosHasta ? html`Datos hasta: ${hora(f.datosHasta, ahora)}` : 'Sin fecha'}</li>`;

/** Una página entera. ``vista``: la pestaña abierta y los límites del mapa, si el tema los usa. */
export function pagina(id, doc, ahora, vista = {}) {
  const { tema, fuentes, nota } = TEMAS[id];
  const suyas = doc?.fuentes.filter((f) => fuentes.test(f.id)) ?? [];
  if (!suyas.length) return html`<p>Sin dato: todavía no llegó la lectura de este tema.</p>`;
  const f = afuera({ externo: doc, interno: null, prospectiva: null }, ahora).find((x) => x.id === tema);
  return html`${doc.demo ? html`<p class="tb-demo">Datos de ejemplo: no describen la situación real.</p>` : ''}
    <h2 class="te-dice">${chip(f.chip, f.palabra)} ${f.texto}</h2>${f.propio ? html`<p class="tb-nota">El color es criterio del tablero, no un nivel oficial.</p>` : ''}
    <p class="tb-nota">${nota}</p>
    <div class="te-detalle">${detalleDimension(f, ahora, vista)}</div>
    <section class="te-fuentes" aria-labelledby="te-h-fuentes"><h3 id="te-h-fuentes">De cuándo son los datos</h3><ul>${suyas.map(fuente(ahora))}</ul></section>`;
}

async function pide() {
  const r = await fetch(API, { signal: AbortSignal.timeout(PACIENCIA) });
  if (!r.ok) throw new Error(`los datos públicos: HTTP ${r.status}`);
  return r.json();
}

/** Lo que la persona tiene abierto y dónde está su foco: se repone al dibujar otra vez. */
function enUso(caja) {
  const activo = caja.ownerDocument.activeElement, boton = caja.contains(activo) ? Object.entries(activo.dataset)[0] : null;
  return { boton, abiertos: [...caja.querySelectorAll('details')].map((d) => d.open) };
}

function repone(caja, { boton, abiertos }) {
  const ahora = [...caja.querySelectorAll('details')];
  if (ahora.length === abiertos.length) ahora.forEach((d, k) => { d.open = abiertos[k]; });
  if (boton) caja.querySelector(`[data-${boton[0]}="${CSS.escape(boton[1])}"]`)?.focus({ preventScroll: true });
}

export async function montar(caja, { resto, anota }) {
  const id = caja.dataset.subpestana, { tema } = TEMAS[id];
  let doc = await pide(), pestana = PESTANAS.includes(resto) ? resto : 'resumen', falla = false;
  const limites = geografia({ avisa: () => dibuja() });

  function dibuja() {
    if (!caja.isConnected) return;
    const antes = enUso(caja);
    caja.innerHTML = String(html`${falla ? html`<p class="tb-nota" role="status">No llegó la última actualización. Se muestra lo anterior, con su hora.</p>` : ''}${pagina(id, doc, Date.now(), { pestana, geo: limites.datos })}`);
    repone(caja, antes);
  }

  function pideMapa() {
    if (pestana !== 'mapa' || !doc) return;
    const agua = afuera({ externo: doc, interno: null, prospectiva: null }, Date.now()).find((x) => x.id === 'agua');
    limites.para(tema === 'agua' ? cortesDeAgua(agua.lista, Date.now())?.curso ?? [] : []);
  }

  async function actualiza() {
    if (!caja.isConnected) { clearInterval(reloj); return; }
    try { doc = await pide(); falla = false; } catch { falla = true; }
    dibuja();
    pideMapa();
  }

  caja.addEventListener('click', (e) => {
    const boton = e.target.closest('button[data-agua], button[data-transporte]');
    if (!boton) return;
    e.stopPropagation(); // las pantallas con cuenta tienen los mismos botones y no deben moverse
    pestana = boton.dataset.agua ?? boton.dataset.transporte;
    anota(pestana === 'resumen' ? '' : pestana);
    dibuja();
    pideMapa();
  });
  dibuja();
  pideMapa();
  const reloj = setInterval(actualiza, CADA);
}
