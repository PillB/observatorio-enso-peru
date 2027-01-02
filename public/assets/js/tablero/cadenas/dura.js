// «El Niño en 2027»: la vista. Se abre siempre con lo que se espera; los otros caminos se escogen, y nunca salen sin él al lado.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { comoCuando, cuando, donde, entonces, laTablaDeViva, loSuyo, piso, pregunta, siDurara, suComienzo, titular } from './dura-dice.js';
import { deMas, elegido, suAlimento, suCosecha, suParte } from './dura-modelo.js';
import { laAceituna, lasVaras, otrosAnos, suRenglon, sinSusMeses } from './dura-otros.js';
import { calor, caminos, cinta, cosechas, cuantoDuraria, meses, tubos } from './dura-vistas.js';
import { cuenta, para } from './reloj.js';

/** Lo que tarda en pasar de un camino a otro, y el año entero contado mes a mes: nada se mueve más de cinco segundos (efectos.md, regla 2). */
const PASA = 900, ANO = 4800;
export const QUIETO = Object.freeze({ camino: null, de: null, t: 1, hasta: 12, corre: false });

/** Sale rápido y llega despacio. */
const suave = (t) => 1 - (1 - t) ** 3;
/** Escoge un camino, o cuenta el año en el que está. */
export function alTocar(e, que, pinta, { quieto = false } = {}) {
  const antes = e.dura.camino;
  if (que === 'ano') return e.dura.corre ? alFinal(e, pinta) : cuenta(e, (ms) => { const sigue = ms < ANO; e.dura = { ...e.dura, t: 1, hasta: sigue ? (ms * 12) / ANO : 12, corre: sigue }; return sigue; }, pinta);
  para(e);
  if (quieto) { e.dura = { ...QUIETO, camino: que }; return pinta(); }
  return cuenta(e, (ms) => { const t = Math.min(1, ms / PASA); e.dura = { ...QUIETO, camino: que, de: antes, t: suave(t) }; return t < 1; }, pinta);
}
function alFinal(e, pinta) { aQuieto(e); pinta(); }
/** Al salir de la vista, o si se deja de contar: queda el año entero en el camino que se miraba. */
export function aQuieto(e) { para(e); e.dura = { ...QUIETO, camino: e.dura.camino }; }

/** Si alguna cosecha del dibujo viene, como todos los años, de donde hace calor de más. */
const algoDeSiempre = (m, c) => m.l.some((f) => f.cosechas.some((s) => { const x = s && suParte(f, s, c); return x?.pasa > 0 && !deMas(s, x); }));
const CLAVE = [['hay', 'viene de otros lugares'], ['pasa', 'viene de donde haría más calor del que le conviene'], ['siempre', 'como siempre', (f, m, c) => algoDeSiempre(m, c)], ['dura', 'lo que duraría El Niño']];
/** Al lado de los tubos y de las casillas, que es donde se busca. */
const clave = (f, m, c) => html`<p class="cad-clave dur-clave" data-desde="1">${CLAVE.filter(([, , si = () => true]) => si(f, m, c)).map(([id, dice]) => html`<span><i class="dur-c-${id}"></i>${dice}</span>`)}</p>`;
/** Todo lo dibujado, en números. */
function tabla(m) {
  const cabeza = m.caminos.map((c) => html`<th scope="col">${siDurara(m, c)}</th>`);
  return html`<p class="dur-de-viva" data-desde="1">${laTablaDeViva(m)} ${m.caminos.filter((c) => !c.base).map((c) => `${siDurara(m, c)}, el calor de cada mes sería ${comoCuando(c)}.`).join(' ')}</p>${m.caro ? html`<p class="dur-de-viva" data-desde="3">Lo usual de los precios de ${m.caro.ano}: ${m.caro.usual}.</p>` : ''}${m.sembrado ? lasVaras(m.sembrado) : ''}${m.aceituna ? html`<p class="dur-de-viva" data-desde="1"><strong>Aceituna.</strong> Lo usual es el promedio de las tres cosechas anteriores.</p>` : ''}<div class="tb-tabla"><table><thead><tr><th scope="col">Siembra</th><th scope="col">Cosecha</th>${cabeza}</tr></thead>${m.l.map((f) => html`<tbody><tr><th scope="rowgroup" colspan="${2 + m.caminos.length}">${f.nombre}: ${f.riesgo}</th></tr>${f.siembras.map((s) => html`<tr>${cuando(m, s).map((x) => html`<td>${x}</td>`)}${m.caminos.map((c) => html`<td>${loSuyo(f, s, c)}</td>`)}</tr>`)}</tbody>`)}</table></div>`;
}
/** El mar de los meses en que este verano le gana a aquellos años va sin cifra, como el campo: con la de 1983, ese camino parecería empezar más frío. */
const elMar = (f, x) => (x.mar ?? []).map((v, i) => (Number.isFinite(f.sobre[f.en.get(x.id)][i]) ? v : null));
/** El alimento que se mira: el calor de cada mes, del mar al campo, y de cada siembra a su cosecha. */
const suCamino = (m, f, c, va, mide) => html`<p class="dur-que-es" data-desde="1">El calor de cada mes, si fuera ${comoCuando(c)}. ${piso(m)}</p>${c.mar ? html`<div class="dur-tramo"><p class="dur-quien" data-desde="1">Mar <small>°C sobre lo usual</small></p><div>${calor(m, (x) => elMar(f, x), c, va, mide)}</div></div>` : ''}
      <div class="dur-tramo"><p class="dur-quien" data-desde="1">Campo <small>°C sobre lo usual</small></p><div>${calor(m, (x) => f.sobre[f.en.get(x.id)], c, va, mide)}</div></div>
      <div class="dur-tramo"><div class="dur-quien dur-suyo"><h3>${f.nombre}</h3></div>${tubos(m, f, va, mide)}</div>${clave(f, m, c)}`;
/** Los alimentos, uno bajo otro, con cada cosecha en su mes. El que se toca es el que se dibuja de la siembra a la cosecha. */
const losAlimentos = (m, f, c, va, mide) => html`${suCamino(m, f, c, va, mide)}
      <div class="dur-tramo"><span class="dur-quien">Se cosecha</span>${meses(m, va, mide)}</div><p class="dur-que-es dur-se-lee" data-desde="1">Lo que llega a Lima ese mes: cuánto vendría de donde haría calor de más${mide.ancha || c.base ? '' : `; arriba, ${siDurara(m, m.base).toLowerCase()}, y abajo, ${siDurara(m, c).toLowerCase()}`}. No es cuánto se pierde.</p><ul class="dur-alimentos">${suRenglon(m)}${m.l.map((x) => cosechas(m, x, c, va, mide, f))}${m.sinMeses.map(sinSusMeses)}</ul>`;
/** En un teléfono la lista está a tres pantallas, y quien leía «de papa» primero cerraba la página. Cada nombre trae lo suyo ahí mismo; la aceituna, que no tiene dibujo, su cuadro. Bajar hasta él dejaba el título a media pantalla, debajo de la papa. */
const cuales = (m, cual) => html`<div class="tb-periodo dur-cuales" role="group" aria-label="Alimento">${[...(m.aceituna ? [{ alimento: 'aceituna', nombre: 'Aceituna' }] : []), ...m.l, ...m.sinMeses].map((x) => html`<button type="button" data-cosecha="${x.alimento}" aria-pressed="${String(x.alimento === cual)}">${x.nombre}</button>`)}</div>`;
/** Lo primero que se lee del que se mira: de dónde vendría con más calor del que le conviene, y en qué meses. En un teléfono queda debajo de los botones: junto a su dibujo caía fuera de la pantalla, y «el toque casi no hizo nada». Cuántos kilos faltarían no se dice: probado con 2023, no alcanzó. */
function loPrimero(m, f, c) {
  const dice = f.siembras ? donde(m, f, c) : entonces(f);
  return dice ? html`<p class="cad-segunda" data-desde="2"><strong>${f.nombre}.</strong> ${dice}</p>` : '';
}
/** Sin el dibujo de un alimento, lo que duraría El Niño lleva su título: debajo de la aceituna, «no entiendo qué tiene que ver». */
const maquina = (m, f, c, va, mide) => html`<div class="dur-maquina">${f ? '' : html`<h3 class="dur-titulo">Cuánto duraría El Niño</h3>`}<div class="dur-tramo"><p class="dur-quien dur-de-100" data-desde="1"><span><i class="dur-c-calida"></i>Que siga, de 100 posibilidades</span><span><i class="dur-c-fuerte"></i>Que siga fuerte</span></p><div>${cinta(m, c, va, mide)}</div></div>
      <div class="dur-tramo"><span class="dur-quien">${f ? suComienzo(f) : ''}</span>${meses(m, va, mide)}</div>${f ? losAlimentos(m, f, c, va, mide) : ''}</div>`;
const cabeza = (m) => html`<div class="cad-dice"><p class="cad-semana" data-desde="1">ENFEN, ${fechaCorta(m.comunicado?.fecha ?? m.fecha)} <span class="dur-proximo">Próximo comunicado: ${fechaCorta(m.proximo)}</span></p><h2 class="cad-pregunta">${pregunta()}</h2><p class="cad-respuesta" data-desde="1" role="status">${titular(m)}</p></div>`;
const escoge = (m, c, { corre }, quieto) => html`<div class="dur-escoge">${caminos(m, c)}${quieto ? '' : html`<button type="button" class="tb-btn tb-btn-1" data-dura="ano">${corre ? 'Ver el año entero' : '▶ Ver el año mes a mes'}</button>`}</div>`;
const porDonde = (x) => [`${x.institucion} ${x.url}`, x];
/** Cada renglón dice cuánto se cosechó otros años, y su fuente va aunque no sea el que se mira. */
const lasFuentes = (m, f) => [...new Map([m.fuente, m.calido?.fuente, f?.sobre && f.fuente, f?.sobre && f.estimada, ...[...m.l, ...m.sinMeses].map((x) => x.entonces?.fuente), m.caro?.fuente, suCosecha(m, f)?.fuente].filter(Boolean).map(porDonde)).values()];
/** De qué se habla arriba y cuál se dibuja. En un teléfono cada uno tiene su botón; la aceituna y el que no tiene siembras en la cuenta no se dibujan: dicen lo suyo debajo. */
function loQueSeMira(m, e, mide, c) {
  const f = suAlimento(m, e.alimento);
  if (!f) return { f, arriba: '' };
  const deOtro = mide.ancha ? null : m.sinMeses.find((x) => x.alimento === e.alimento);
  if (!mide.ancha && e.aceituna && m.aceituna) return { f: null, arriba: html`${cuales(m, 'aceituna')}${laAceituna(m.aceituna)}` };
  return { f: deOtro ? null : f, arriba: html`${mide.ancha ? '' : cuales(m, (deOtro ?? f).alimento)}${loPrimero(m, deOtro ?? f, c)}` };
}
export function pagina(e, mide) {
  const m = e.nino, { camino, de, t, hasta } = e.dura, c = elegido(m, camino), { f, arriba } = loQueSeMira(m, e, mide, c), va = { de: elegido(m, de ?? camino), a: c, t, hasta };
  return html`<section class="tb-panel cad-panel dur-panel">${cabeza(m)}
    ${escoge(m, c, e.dura, mide.quieto)}
    ${cuantoDuraria(m)}${arriba}
    ${maquina(m, f, c, va, mide)}</section>
  ${f ? otrosAnos(m, f, mide) : ''}
  ${m.l.length ? html`<details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(m)}</details>` : ''}
  <p class="tb-nota" data-desde="1">Fuentes: ${lasFuentes(m, f).map((x, i) => html`${i ? '; ' : ''}${enlace(x.url, x.institucion)}`)}.</p>`;
}
