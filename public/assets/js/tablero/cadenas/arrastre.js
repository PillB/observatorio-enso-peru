// «Lo que arrastra El Niño»: la vista. Se abre con toda la cadena y con lo que le quitaría a la economía; al tocar una caja queda encendido su camino, y abajo, de dónde le llega y a dónde lleva.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { lista } from '../publico/alimentos-modelo.js';
import { loQueHacen } from './adapta.js';
import { CLASES, EN_LA_CLAVE, conArticulo, conSuUnidad, deQuienEs, dosPuntos, enCorto, enLaTabla, enQue, enQueAnos, enSoles, entera, fue, loUltimo, num, pregunta, quienEs, quienesLoCalculan, segun, suAno, titular } from './arrastre-dice.js';
import { aparte, suCadena } from './arrastre-modelo.js';
import { mesDe } from './chacra-dice.js';
import { COLOR, claveDeTomas, columnas, entradas, historia, medidas, tubos, velo } from './arrastre-vistas.js';

/** Tocar la caja que ya está puesta la suelta. */
export const alTocarCaja = (e, id, pinta) => { e.dura = { ...e.dura, caja: e.dura.caja === id ? null : id }; pinta(); };

/** Cómo se sabe. La de «lo dice» ya empieza con «Según…» (K25), y repetirlo entre paréntesis sonaba raro. */
const clase = (f) => (f.clase === 'lo dice' ? '' : html`<small class="arr-clase">(${CLASES[f.clase]})</small>`);
/** Cada frase una vez, con las cajas que nombra: una flecha que sale de dos es una sola frase. */
const frases = (m, l, otra) => [...new Set(l.map((f) => f.una))].map((x) => ({ x, son: lista(l.filter((f) => f.una === x).map((f) => enCorto(m.cajas.get(f[otra])))) }));
const flechas = (m, l, otra, titulo) => (l.length ? html`<div><h3>${titulo}</h3><ul class="arr-flechas">${frases(m, l, otra).map(({ x, son }) => html`<li><b>${son}.</b> <span data-desde="2">${entera(x.texto)}</span> ${clase(x)}</li>`)}</ul></div>` : '');
/** Lo que calcula una misma fuente si dura más. Va su frase entera: a la cifra sola se le cae con qué más cuenta. */
const siDurara = ({ porDuracion: d }) => (d ? html`<p data-desde="2">${entera(d.dice)} Lo calcula ${quienEs(d.central.quien)}.</p>` : '');
const loUltimoDe = (c) => { const x = aparte(c); if (x?.dice) return html`<p data-desde="2">${entera(x.dice)}</p>`; return x ? html`<p data-desde="2">Lo último, ${suAno({ ...x, que: '' })}: <strong>${fue(x)}</strong> ${x.unidad}, ${x.que[0].toLowerCase()}${x.que.slice(1)}.</p>` : ''; };
/** Crece y pierde a la vez: con «produjo 3,0 % más» solo, se leía «entonces no hay crisis». La frase viene hecha, y se va con lo que se espera aunque la página siga abierta desde antes. */
const creceMenos = ({ ultimo: x, esperado }) => (esperado && x?.sinElNino ? html`<p data-desde="2">${entera(x.sinElNino)}</p>` : '');
/** Lo que pasó cada vez que se juntó lo mismo, aparte y con su título: seguido de lo que se espera, «subiría 14,9 %» y «de 15 a 61 de cada 100» chocaban. Tampoco va junto a cuándo mejoraría: son de distinto autor, y una no desmiente a la otra. En negrita, de cuánto a cuánto. */
const DE_CADA_CIEN = /(de \d+ a \d+ de cada 100)/;
/** De qué años son, contados de sus casos, y si esta vez va para otra. Dice por dónde va el mar y no cuánto se pescará. */
const ORDINAL = ['primera', 'segunda', 'tercera', 'cuarta', 'quinta', 'sexta', 'séptima', 'octava', 'novena', 'décima'];
const sexta = ({ casos, ahora: ano }) => html`<p data-desde="2">Pasó ${enQueAnos(casos)}.${ano ? ` Ahora el mar ya estuvo cálido de abril a setiembre de ${ano - 1} y sigue cálido: si dura hasta marzo, sería la ${ORDINAL[casos.length]} vez.` : ''}</p>`;
const lasOtrasVeces = ({ otrasVeces: x }) => (x ? html`<div class="arr-veces" data-desde="2"><h3>Otras veces</h3><p data-desde="2">${entera(x.dice).split(DE_CADA_CIEN).map((t, i) => (i % 2 ? html`<strong>${t}</strong>` : t))}</p>${sexta(x)}</div>` : '');
/** La que entra a la economía con su tubo a la medida y cuenta otra cosa: cuántos puntos son, los mismos de «se espera» en el dibujo de la economía. Era la línea más gruesa y la única sin su cifra. Si su frase ya dice cuántos, no se repite. */
function suTajada(m, c) {
  const pbi = m.cajas.get('pbi'), l = c.unidad === pbi?.unidad || /\d puntos/.test(c.dice) ? [] : (pbi?.partes ?? []).filter((p) => p.esperado && p[COLOR[c.id]]);
  return l.length ? html`<p data-desde="1">Con lo que pierde ${conArticulo(c)}, la economía perdería ${lista(l.map((p, i) => `${num(p[COLOR[c.id]])}${i ? '' : ' puntos'} en ${p.ano}`))}, según ${quienEs(pbi.esperado.quien)}.</p>` : '';
}
/** Cuándo mejoraría. De un precio, eso es que sube menos: «mejoraría» se leía como que iba a costar menos. */
const DE_PRECIOS = /inflación/;
const vuelta = (c) => (v, i) => html`${i ? '; ' : ''}${DE_PRECIOS.test(v.dice) ? html`<strong>Desde ${mesDe(v.desde)}</strong>, todo subiría más despacio` : html`${i ? '' : mejoraria(conArticulo(c))}<strong>${v.dice}</strong>`}${segun(v)}`;
/** Con su sujeto: «Mejoraría en la segunda mitad de 2027» se preguntaba si era la economía o El Niño. */
const mejoraria = (que) => `${que[0].toUpperCase()}${que.slice(1)} mejoraría${/^l[ao]s /.test(que) ? 'n' : ''} `;
const suVuelta = (c) => (c.columna > 0 && c.vuelve.length ? html`<p data-desde="1">${c.vuelve.map(vuelta(c))}.</p>` : '');
/** De quién son las cifras: al lado de su unidad si todas son de uno, y si no, debajo. */
const suUnidad = (c, tomas) => [enQue(c), tomas ? `según ${quienEs((c.esperado ?? c.antes).quien)}` : ''].filter(Boolean).join(', ');
const nota = (dice) => (dice ? html`<p class="tb-nota" data-desde="1">${dice}.</p>` : '');
/** La de la economía lleva varias en una sola barra, y los años de atrás ya dicen de quién son. */
const suyas = (c, tomas) => (!tomas ? html`Las cifras: ${deQuienEs(c)}` : c.esperado ? quienesLoCalculan(c) : '');
/** Lo que dice de sí misma, en dos: si empieza por lo que pesa en la economía, eso va antes de las barras. «−62 %» solo se leía como el tamaño de la pérdida del país. Las palabras no cambian. */
const LO_QUE_PESA = /^[^.]*\d+ de cada 100 soles[^.]*(?:\.|$)/u;
const suDicho = (c) => { const t = c.dice && c.id !== 'pbi' ? entera(c.dice) : '', pesa = t.match(LO_QUE_PESA)?.[0] ?? ''; return [pesa, t.slice(pesa.length).trim()].map((x) => (x ? html`<p data-desde="2">${x}</p>` : '')); };
/** Una caja de cerca: lo que pasó otras veces, de dónde le llega, a dónde lleva y cuándo se recuperaría. */
function deCerca(m, c, mide) {
  const [pesa, dicho] = suDicho(c), tomas = c.partes?.length > 1, dibujo = tomas ? html`${entradas(c.partes, mide)}<p class="cad-clave" data-desde="1">${claveDeTomas()}</p>` : historia(c);
  return html`<div class="arr-cerca" role="status"><div class="arr-otras"><h3>${c.nombre}${dosPuntos(c)} <small>${suUnidad(c, tomas)}</small></h3>${pesa}${dibujo}${nota(suyas(c, tomas))}${dicho}${suTajada(m, c)}${siDurara(c)}${loUltimoDe(c)}${creceMenos(c)}${suVuelta(c)}</div>
    ${flechas(m, m.flechas.filter((f) => f.a === c.id), 'de', 'De dónde le llega')}${flechas(m, m.flechas.filter((f) => f.de === c.id), 'a', 'A dónde lleva')}${lasOtrasVeces(c)}</div>`;
}
/** Solo las clases que el dibujo trae hoy. Lo medido y lo que sale de una cuenta publicada se dibujan igual; lo que entra a la economía va a su medida, y tiene su renglón. */
const COMO = [[['medido', 'cuenta'], 'medido'], [['estudio'], 'estudio'], [['van juntos'], 'van-juntos'], [['lo dice'], 'lo-dice']];
const lasQueHay = (m) => COMO.map(([son, dibujo]) => [dibujo, son.filter((x) => m.flechas.some((f) => f.clase === x && f.a !== 'pbi')).map((x) => EN_LA_CLAVE[x]).join(' o ')]).filter(([, dice]) => dice);
/** Lo que dice cómo está dibujada una caja, si hay alguna así. */
const LAS_CAJAS = [['de-otros-anos', 'solo cifras de otros años', (c) => !c.esperado && !c.afuera], ['afuera', 'no viene de El Niño', (c) => c.afuera]];
const susCajas = (m) => LAS_CAJAS.filter(([, , asi]) => [...m.cajas.values()].some(asi));
/** Una línea de la clave es la misma línea del dibujo. */
const linea = ([id, dice]) => html`<span class="arr-de-linea"><svg viewBox="0 0 34 8" aria-hidden="true"><path class="arr-tubo arr-${id}" d="M0 4H34"/></svg>${dice}</span>`;
const clave = (m) => html`<p class="cad-clave arr-clave" data-desde="1">${lasQueHay(m).map(linea)}<span class="arr-de-linea"><i class="arr-i-medida"></i>más grueso, más le quita a la economía</span>${susCajas(m).map(([id, dice]) => html`<span><i class="arr-i-${id}"></i>${dice}</span>`)}</p>`;

// --- La tabla y las fuentes -------------------------------------------------------------------------------------------------

const SD = 's/d';
const con = (x, cifra) => (x ? html`${cifra} ${enlace(x.url, x.quien)}` : SD);
/** Qué se contó las otras veces y contra qué: «toneladas usuales» no se encontraba en ningún sitio. */
const SE_CONTO = { pesca: ['Anchoveta', 'Lo usual es lo que se pescaba en esos mismos meses cuando el mar no estuvo cálido. '] };
const conMayuscula = (t) => `${t[0].toUpperCase()}${t.slice(1)}`;
function susVeces({ id, nombre, otrasVeces: x }) {
  const [que, usual] = SE_CONTO[id] ?? [nombre, ''];
  return html`<div class="tb-tabla"><table><thead><tr><th scope="col">${que}, otras veces</th><th scope="col">${conMayuscula(x.unidad)}</th></tr></thead><tbody>${x.casos.map((k) => html`<tr><th scope="row">${conMayuscula(k.cuando)}</th><td>${k.valor}</td></tr>`)}</tbody></table></div><p class="tb-nota" data-desde="1">${usual}${x.fuentes.map((q, i) => html`${i ? '; ' : ''}${enlace(q.url, q.quien)}`)}.</p>`;
}
const tabla = (m) => html`<div class="tb-tabla"><table><thead><tr><th scope="col">Qué</th><th scope="col">Lo que se espera</th><th scope="col">Lo que pasó otra vez</th></tr></thead><tbody>${[...m.cajas.values()].map((c) => html`<tr><th scope="row">${conSuUnidad(c)}</th><td>${con(c.esperado, c.esperado ? enLaTabla(c) : '')}${c.otrosEsperado.map((x) => html` ${enlace(x.url, x.quien)}`)}</td><td>${con(c.antes, c.antes ? `${suAno(c.antes)}: ${fue(c.antes)}.` : '')}</td></tr>`)}</tbody></table></div>
  <div class="tb-tabla"><table><thead><tr><th scope="col">De</th><th scope="col">A</th><th scope="col">Qué pasa</th><th scope="col">Cómo se sabe</th></tr></thead><tbody>${frases(m, m.flechas, 'de').map(({ x, son }) => html`<tr><td>${son}</td><td>${enCorto(m.cajas.get(x.a))}</td><td>${x.texto}</td><td>${CLASES[x.clase]}: ${enlace(x.url, x.quien)}</td></tr>`)}</tbody></table></div>${[...m.cajas.values()].filter((c) => c.otrasVeces).map(susVeces)}`;
/** Las instituciones de la caja que se mira, y cuántas más hay en la tabla. */
function fuentes(m, c) {
  const de = (l) => new Map(l.filter(Boolean).map((x) => [x.url, x.quien])), suyas = de([...c.fuentes, ...(c.otrasVeces?.fuentes ?? [])]), mas = [...de([...m.cajas.values()].flatMap((x) => [...x.fuentes, ...(x.otrasVeces?.fuentes ?? [])]).concat(m.flechas)).keys()].filter((url) => !suyas.has(url)).length;
  return html`<p class="tb-nota" data-desde="1">Fuentes: ${[...suyas].map(([url, quien], i) => html`${i ? '; ' : ''}${enlace(url, quien)}`)}${mas ? `, y ${mas} más en la tabla` : ''}.</p>`;
}
/** Debajo del titular, lo mismo en soles. Sin lo que se espera, quiénes publicaron lo demás. */
const debajo = (m) => { const c = m.cajas.get('pbi'), soles = enSoles(c); return soles ? html`<p class="cad-segunda arr-soles" data-desde="1">${soles}</p>` : !c?.esperado && m.quienes ? html`<p class="arr-quienes" data-desde="1">${m.quienes}.</p>` : ''; };
const elBoton = ({ corre }, quieto) => (quieto ? '' : html`<button type="button" class="tb-btn tb-btn-1" data-dura="ano">${corre ? 'Ver la cadena entera' : '▶ Ver paso a paso'}</button>`);
export function pagina(e, mide) {
  const m = e.arrastre, puesta = m.cajas.has(e.dura.caja) ? e.dura.caja : null, c = m.cajas.get(puesta ?? 'pbi') ?? [...m.cajas.values()].at(-1), va = puesta ? suCadena(m, puesta) : null, k = { ...mide, ...medidas(m, mide) };
  return html`<section class="tb-panel cad-panel arr-panel${mide.ancha ? ' arr-echada' : ''}"><div class="cad-dice"><h2 class="cad-pregunta">${pregunta()}</h2><p class="cad-respuesta" data-desde="1">${titular(m)}</p>${debajo(m)}<p class="cad-segunda" data-desde="1">${loUltimo(m)}</p></div>
    ${clave(m)}<div class="arr-maquina" data-alto="${Math.round(k.alto)}">${tubos(m, k, va)}${columnas(m, k, puesta, va)}${velo(e.dura, m.columnas.length, k)}${elBoton(e.dura, mide.quieto)}</div>
    ${deCerca(m, c, k)}</section>${m.hacen ? loQueHacen(m.hacen, puesta && c) : ''}<details class="cad-datos"><summary>La tabla y sus fuentes</summary>${tabla(m)}</details>${fuentes(m, c)}`;
}
