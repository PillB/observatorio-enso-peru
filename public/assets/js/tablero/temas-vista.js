// Las tarjetas de los cinco temas, el orden de los departamentos y sus ventanas de detalle. Solo dibuja; qué dice cada número lo
// deciden temas.js y capas.js.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { CAPAS, enLugar, n, provinciasDe, ranking, TEMAS_CON_LUGAR } from './capas.js';
import { giro, PALABRA, sinSubir } from './cifras.js';
import { enCuenta, desglosa, dondeDe, noSuma, porDepartamento } from './donde.js';
import { cuerpoExplica, textoDe } from './explica.js';
import { delGrupo } from './modelo1.js';
import { chip, enlace, hora } from './piezas.js';
import { esDe, turnoDe } from './tiempo.js';
import { CERTEZA, deLejos, seEspera, TEMAS } from './temas.js';

const CORTO = Object.fromEntries(TEMAS.map((t) => [t.id, t.corto]));

// --- Las tarjetas ---------------------------------------------------------------------------------------------------------

/** Qué capa explica cada número. */
const EXPLICA = { 'victimas-huaicos': 'victimas', 'victimas-lluvias': 'victimas', rios: 'rios', lluvia: 'lluvia', quebradas: 'quebradas', agua: 'agua', luz: 'luz', transporte: 'transporte', 'huaicos-vias': 'transporte', dengue: 'dengue', leptospirosis: 'leptospirosis', diarreas: 'diarreas', respiratorias: 'respiratorias', neumonias: 'neumonias', medicinas: 'medicinas', camas: 'camas', uviclin: 'uviclin', 'camas-dengue': 'uviclin' };
const claveDe = (x) => (EXPLICA[x.id] ? `${EXPLICA[x.id]}${x.rango ? `:${x.rango}` : ''}` : '');

/** De cuándo es. Un aviso rige hoy, y su hora es la de lectura; el MTC dice de qué turno es su reporte, y no a qué hora salió. */
const sello = (x, ahora) => (x.turno ? turnoDe(x.hora) : html`${x.leido ? 'leído ' : ''}${hora(x.hora, ahora, x.boletin)}`);
/** Un número grande: primero la cifra, después qué cuenta, si ya pasa, y de cuándo es. */
const fallecidos = ({ grande, texto, anio, resto, largo }) => html`<span class="tb-muertes"><b>${grande}</b> <span class="tb-que">${texto}</span><span class="tb-lejos">muertes</span> <span class="tb-anio">${anio}</span>${largo && resto ? `; ${resto}` : ''}</span>`;
const deCuando = (x, ahora) => (x.hora && !x.deSemana ? html` · ${sello(x, ahora)}` : '');
const claseNumero = (x) => `tb-num${x.hay ? '' : ' tb-num-sd'}${x.viejo ? ' tb-num-viejo' : ''}`;
/** Subió o bajó desde la lectura anterior. La flecha dice hacia dónde va el número y el color, si eso es peor o mejor. Va fuera del flujo:
 * con marca o sin ella, nada cambia de sitio. */
function marca(x, ahora) {
  const g = x.hay && giro(x.cambio, ahora);
  return g ? html`<span class="tb-giro tb-giro-${g.tono}" role="img" aria-label="${g.dice}" title="${g.dice}">${g.signo}</span>` : '';
}
/** Al tocarlo, el mapa muestra dónde; la «i» abre la lista entera. ``puesto``: el que se está viendo en el mapa. */
const numero = (x, ahora, puesto = '') => html`<div class="tb-kpi${x.fallecidos ? ' tb-kpi-f' : ''}${x.renglon ? ' tb-kpi-r' : ''}" ${claveDe(x) ? html`data-explica="${claveDe(x)}"` : ''}><button type="button" class="${claseNumero(x)}" data-kpi="${x.id}" aria-pressed="${String(x.id === puesto)}"><b${String(x.grande).length > 5 ? html` class="tb-ancho"` : ''}>${x.grande}</b>
  <span>${x.hay ? html`<em class="tb-certeza tb-c-${x.certeza}">${CERTEZA[x.certeza]}</em> ` : ''}<span class="tb-que">${x.que}</span><span class="tb-lejos">${deLejos(x)}</span> <small>${x.extra}${deCuando(x, ahora)}</small>${x.fallecidos && (x.hay || x.fallecidos.hora) ? fallecidos(x.fallecidos) : ''}</span></button><button type="button" class="tb-i" data-lista="${x.id}" aria-label="Lista: ${x.que}, y dónde">i</button>${marca(x, ahora)}</div>`;

/** Cuántos departamentos nombra cada número en la versión con desglose. */
const TOPES = 3;
/** Debajo de un número, los departamentos que más pesan en él; si no hay reparto, lo dice. */
function subfila(x, filas) {
  if (!filas) return '';
  const { hay, que, lugares } = desglosa(x, filas), quedan = lugares.length - TOPES;
  if (!hay) return html`<p class="tb-desglose tb-falta">Por departamento: sin dato</p>`;
  if (!lugares.length) return x.hay ? html`<p class="tb-desglose">Ningún departamento</p>` : '';
  return html`<p class="tb-desglose">${que ? html`<span>${que}:</span> ` : ''}${lugares.slice(0, TOPES).map((l) => html`<button type="button" data-lugar="${l.codigo}">${l.nombre} <b>${enCuenta(l.valor)}</b></button> `)}${quedan > 0 ? html`<span>y ${fmtNumber(quedan)} más</span>` : ''}</p>`;
}
const conSubfila = (x, ahora, filas, puesto) => (filas ? html`<div class="tb-con-sub">${numero(x, ahora, puesto)}${subfila(x, filas)}</div>` : numero(x, ahora, puesto));

const aparte = (x) => html`<span><span class="tb-junto">${x.rango ? html`${chip(`r${x.rango}`, x.palabra)} ` : ''}<strong>${x.titulo}</strong></span><span class="tb-mas-texto">: ${x.texto}</span></span> `;
/** La etiqueta explica el nivel de la capa que lo dio. */
function etiqueta(t) {
  const { rango, chip: tipo, palabra } = t.nivel, peor = t.filas.find((f) => f.chip === `r${rango}`);
  return rango && CAPAS[peor?.id] ? html`<button type="button" class="tb-chip tb-${tipo}" data-explica="${peor.id}:${rango}">${palabra}<span class="visually-hidden">: qué significa</span></button>` : chip(tipo, palabra);
}

/** El número que tiene su propio renglón (la luz, los fallecidos), si los rojos caben a su lado: cinco, en media tarjeta, harían tres renglones. */
const alLado = (t) => (t.mas.length < 5 && t.numeros.find((x) => x.renglon)?.id) || '';
/** Los rojos que ningún número explica. ``junto``: el número a cuyo lado van, porque en un renglón propio la pantalla pedía bajar. Con la luz
 * van cortos; uno solo junto a los fallecidos dice también dónde. */
const sinNumero = (mas, junto) => html`<p class="tb-tema-mas${junto === 'luz' || mas.length > 1 ? ' tb-mas-corto' : ''}${junto ? ' tb-mas-junto' : ''}">${mas.map(aparte)}</p>`;

/** ``filas``: las de modelo1.js, si la persona pidió ver los departamentos de cada número. */
export function tarjeta(t, ahora, filas = null, puesto = '') {
  const junto = filas ? '' : alLado(t), rojos = t.mas.length ? sinNumero(t.mas, junto) : '';
  return html`<li class="tb-tema" data-nivel="${t.nivel.rango ?? ''}"><div class="tb-tema-cab"><h3><button type="button" data-tema="${t.id}">${t.titulo}</button></h3>${t.nivel.propio ? html`<small class="tb-propio">criterio del tablero</small>` : ''}${etiqueta(t)}</div>
  <div class="tb-nums${t.numeros.length > 3 ? ' tb-nums-4' : ''}">${t.numeros.map((x) => conSubfila(x, ahora, filas, puesto))}${junto ? rojos : ''}</div>${junto ? '' : rojos}</li>`;
}

// --- El mapa y su lista ------------------------------------------------------------------------------------------------------

const elige = (id, texto, puesta, clase = '') => html`<button type="button" class="tb-capa ${clase}" data-capa="${id}" aria-pressed="${String(puesta)}">${texto}</button>`;
/** Los temas con una sola capa se eligen directo; los demás abren la primera suya, y el segundo renglón muestra todas. */
function temasDelMapa(m) {
  const actual = CAPAS[m.capa.id]?.tema;
  return html`<div class="tb-capas" role="group" aria-label="Qué muestra el mapa">${elige('coinciden', 'Dónde coinciden', m.capa.id === 'coinciden')}${elige('grave', 'Lo más grave', m.capa.id === 'grave')}${TEMAS.map((t) => elige(t.capas[0], t.corto, t.id === actual))}</div>`;
}
const casilla = (id, puesta) => html`<button type="button" class="tb-capa tb-suma" data-cuenta="${id}" aria-pressed="${String(puesta)}">${CORTO[id]}</button>`;
const SOLA = { coinciden: '', grave: 'El nivel oficial más alto entre lluvia, posible huaico y ríos.' };
function segundoRenglon(m) {
  const { id } = m.capa;
  if (id === 'coinciden') return html`<div class="tb-capas tb-sub-capas" role="group" aria-label="Qué temas se cuentan"><span>Contar:</span>${TEMAS.filter((t) => TEMAS_CON_LUGAR.includes(t.id)).map((t) => casilla(t.id, m.activos.includes(t.id)))}</div>`;
  const suyas = TEMAS.find((t) => t.id === CAPAS[id]?.tema)?.capas || [];
  if (suyas.length < 2) return html`<p class="tb-capas tb-sub-capas">${SOLA[id] ?? m.capa.unidad ?? ''}</p>`;
  return html`<div class="tb-capas tb-sub-capas" role="group" aria-label="Capas de este tema"><span>Capa:</span>${suyas.map((c) => elige(c, CAPAS[c].titulo, c === id, 'tb-chica'))}</div>`;
}

const POSICION = { temas: (x) => html`<b class="tb-cuenta tb-m-t${x.tramo}">${x.valor}/${x.de}<span class="visually-hidden"> de intensidad</span></b>` };
const enTramo = (x) => html`<i class="tb-cuadro tb-m-t${x.tramo}"></i>`;
const nivel = (capa, x) => (x.rango === undefined ? (POSICION[capa.niveles] || enTramo)(x) : chip(`r${x.rango}`, x.rango ? PALABRA[x.rango] : 'Sin aviso'));
/** «Inundación pluvial, Movimiento en masa»: cuáles son, porque el número solo no dice qué hacer. */
const cuales = (x, yaDicho = []) => {
  if (!x.temas) return x.dice || '';
  const faltan = x.faltan.filter((t) => !yaDicho.includes(t));
  return html`${x.temas.length === TEMAS.length ? 'los cinco temas' : x.temas.map((t) => CORTO[t]).join(', ') || 'ningún tema en alerta'}${x.rojos ? html` · <b>${x.rojos} en rojo</b>` : ''}${faltan.length ? html` <span class="tb-falta">sin dato: ${faltan.map((t) => CORTO[t]).join(', ')}</span>` : ''}`;
};
/** Los temas que no se pudieron leer en ningún departamento: se dicen una vez, y no en cada renglón. */
const enNinguno = (capa) => (capa.niveles === 'temas' ? capa.activos.filter((t) => [...capa.deptos.values()].every((v) => v.faltan.includes(t))) : []);

export const CABEN_LUGARES = 7;
const lugarDepto = (capa, dichos) => (x) => html`<li><button type="button" data-depto="${x.codigo}">${nivel(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x, dichos)}</small></button></li>`;
const lugarProvincia = (capa) => (x) => html`<li><span>${nivel(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x)}</small></span></li>`;

function listaPais(m, caben) {
  const todos = ranking(m.capa), sinLeer = enNinguno(m.capa), quedan = todos.length - caben;
  return html`<h3>${m.capa.id === 'coinciden' ? 'Lo más crítico' : 'Dónde está peor'}</h3>${todos.length ? html`<ol class="tb-lugares">${todos.slice(0, caben).map(lugarDepto(m.capa, sinLeer))}</ol>${sinLeer.length ? html`<p class="tb-falta">Sin dato en todo el país: ${sinLeer.map((t) => CORTO[t]).join(', ')}</p>` : ''}` : html`<p class="tb-vacio">${m.capa.falta ? 'Sin dato' : 'Ningún departamento con alerta'}</p>`}
    <button type="button" class="tb-link" data-lugares>${quedan > 0 ? `Ver los ${fmtNumber(todos.length)} por tema` : 'Ver todos por tema'}</button>`;
}
function listaDepto(m) {
  const suyas = provinciasDe(m.capa, m.depto), v = enLugar(m.capa, m.depto);
  return html`<h3>${DEP_NAMES[m.depto]}</h3><p class="tb-linea">${v ? cuales(v) : 'Sin dato'}</p>
    ${suyas.length ? html`<ol class="tb-lugares tb-corre" tabindex="0" aria-label="Provincias de ${DEP_NAMES[m.depto]}">${suyas.map(lugarProvincia(m.capa))}</ol>` : html`<p class="tb-nota">Esta capa solo se sabe por departamento.</p>`}
    <button type="button" class="tb-link" data-lugar="${m.depto}">Todo lo de ${DEP_NAMES[m.depto]}</button>`;
}

/** Con un número elegido: en qué departamentos está lo que cuenta. */
function listaNumero({ numero: x, donde }, caben) {
  const deptos = porDepartamento(donde.lugares), van = caben + 2;
  return html`<h3 class="tb-frase">${x.que}</h3>${deptos.length ? html`<ol class="tb-lugares">${deptos.slice(0, van).map((d) => html`<li><button type="button" data-lista="${x.id}:${d.codigo}"><b class="tb-cuenta tb-m-pin">${enCuenta(d.valor)}</b> <strong>${d.nombre}</strong></button></li>`)}</ol>` : html`<p class="tb-vacio">${donde.vacio}</p>`}
    <button type="button" class="tb-link" data-lista="${x.id}">Ver la lista${deptos.length > van ? `: ${fmtNumber(deptos.length)} departamentos` : ''}</button><button type="button" class="tb-link" data-kpi="${x.id}">Quitar del mapa</button>`;
}

/** La hora de una capa; de la que junta varias, cómo se cuenta. */
const deCuandoCapa = (capa, ahora) => (capa.id === 'coinciden' ? html`<button type="button" class="tb-link" data-explica="${capa.solo || 'coinciden'}">Cómo se cuenta</button>` : capa.turno && capa.hora ? turnoDe(capa.hora) : html`${capa.leido ? 'leído ' : ''}${hora(capa.hora, ahora)}`);
/** El panel del mapa. El dibujo entra aparte (mapa-vivo.js). ``leyenda``: la de mapa.js. */
export const panelMapa = (m, leyenda, ahora, caben = CABEN_LUGARES) => html`${temasDelMapa(m)}${segundoRenglon(m)}
  <div class="tb-mapa-y"><div class="tb-mapa-c"><div class="tb-mapa-caja" data-aparte="mapa"></div>
    <div class="tb-mapa-pie">${m.depto ? html`<button type="button" class="tb-btn" data-pais>← Todo el Perú</button>` : ''}${!m.depto && m.capa.finos.size ? html`<button type="button" class="tb-btn" data-corte aria-pressed="${String(m.porDepto)}">Por departamento</button>` : ''}
      <span class="tb-nota">${[m.capa.quien, m.capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')} ${deCuandoCapa(m.capa, ahora)} ${[m.capa.nota, m.falta].filter(Boolean).join(' ')}</span></div>
    ${leyenda}</div>
    <div class="tb-mapa-l">${m.numero && !m.depto ? listaNumero(m, caben) : m.depto ? listaDepto(m) : listaPais(m, caben)}</div></div>`;

/** Lo que dice el mapa plegado. */
/** Los temas que no se pudieron leer en ningún departamento: sin decirlos, un cero se lee como calma. */
function sinLlegar({ deptos, activos }) {
  const son = [...deptos.values()];
  return TEMAS.filter((t) => activos.includes(t.id) && son.every((v) => v.faltan.includes(t.id))).map((t) => t.corto.toLowerCase());
}
export function tiraMapa({ capas: { coinciden } }) {
  if (coinciden.falta) return [['s/d', 'no llegó ninguna capa']];
  const peores = ranking(coinciden).filter((x) => x.temas.length).slice(0, 3), { size } = coinciden.deptos;
  if (peores.length) return peores.map((x) => [x.nombre, x.dice, x.tramo > 2 || x.rojos > 0]);
  const faltan = sinLlegar(coinciden);
  return [['0', `departamentos con un tema en alerta${size < 25 ? `, de ${fmtNumber(size)} con dato` : ''}`], ...(faltan.length ? [['s/d', faltan.join(', ')]] : [])];
}

// --- Las ventanas --------------------------------------------------------------------------------------------------------

const GRUPOS = [['crisis', 'Ya ocurre'], ['riesgo', 'Puede agravarse'], ['calma', 'Sin novedad o sin dato']];
const cifrasDe = (f) => [f.nivelAntes, f.cifra, f.nivelAntes ? '' : f.cambio].filter(Boolean).join(' · ');
const filaDe = (f, ahora) => html`<li><button type="button" class="tb-fila" data-dimension="${f.id}">${chip(f.chip, f.palabra)}<span class="tb-fila-txt"><strong>${f.titulo}</strong> ${f.propio ? html`<small class="tb-propio">criterio del tablero</small> ` : ''}<span class="tb-linea">${f.texto}${f.falta ? `; sin dato: ${f.falta}` : ''}${f.tambien ? `; además: ${f.tambien}` : ''}</span>${cifrasDe(f) ? html`<span class="tb-linea tb-cifra">${cifrasDe(f)}</span>` : ''}</span>${hora(f.hora, ahora, f.boletin)}</button></li>`;

const PALABRAS = { propio: 'criterio del Tablero' };
/** Los departamentos de una capa, con sus provincias al abrirlos: del tema, al departamento y a la provincia. */
function deCapa(capa) {
  const con = ranking(capa);
  const provincias = (x) => provinciasDe(capa, x.codigo).filter((p) => (p.rango ?? p.tramo) > 0);
  const uno = (x) => { const suyas = provincias(x), dice = html`${nivel(capa, x)} <strong>${x.nombre}</strong> <span class="tb-linea">${cuales(x)}</span>`;
    return suyas.length ? html`<li><details><summary>${dice}</summary><ul>${suyas.map((p) => html`<li>${nivel(capa, p)} ${p.nombre}${p.dice ? html` <span class="tb-linea">${p.dice}</span>` : ''}</li>`)}</ul></details></li>` : html`<li>${dice}</li>`; };
  return html`<section class="tb-de-capa"><h3>${capa.titulo} <span class="tb-nota">${[capa.quien, PALABRAS[capa.niveles], capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')}</span></h3>
    ${capa.falta ? html`<p class="tb-falta">Sin dato: ${capa.motivo}.</p>` : con.length ? html`<ul class="tb-deptos">${con.map(uno)}</ul>` : html`<p>Ningún departamento con alerta.</p>`}</section>`;
}

// --- La lista de un número -------------------------------------------------------------------------------------------------

const celdaLugar = (texto) => (texto ? html`<td class="tb-lugar">${texto}</td>` : html`<td class="tb-lugar tb-nada">—</td>`);
const filaLugar = (x, ahora, boletin) => html`<tr><th scope="row">${DEP_NAMES[x.depto] || 'Sin precisar'}</th>${celdaLugar(x.provincia)}${celdaLugar(x.lugar)}<td>${x.rango ? html`${chip(`r${x.rango}`, PALABRA[x.rango])} ` : ''}${x.que}${x.nivel && !x.rango ? `. ${x.nivel}` : ''}</td><td>${hora(x.hora, ahora, boletin)}</td><td>${enlace(x.enlace, x.quien) || x.quien}</td></tr>`;
/** Todo lo que cuenta un número y dónde está. ``solo``: el código de un departamento, si se pidió desde su renglón o su pin. */
export function listaDe(numero, filas, ahora, solo = '') {
  const donde = dondeDe(numero.id, filas), deptos = porDepartamento(donde.lugares), van = donde.lugares.filter((x) => !solo || x.depto === solo);
  if (!donde.lugares.length) return html`<p class="tb-vacio">${numero.hay || !numero.motivo ? donde.vacio : `Sin dato: ${numero.motivo}.`}</p>`;
  const elige = (codigo, texto) => html`<button type="button" class="tb-capa" data-lista="${numero.id}${codigo ? `:${codigo}` : ''}" aria-pressed="${String(codigo === solo)}">${texto}</button>`;
  return html`<div class="tb-capas" role="group" aria-label="Qué departamento">${elige('', 'Todos')}${deptos.map((x) => elige(x.codigo, `${x.nombre} ${enCuenta(x.valor)}`))}</div>
    <p class="tb-nota">${[giro(numero.cambio, ahora)?.dice.concat('.'), noSuma(numero, donde), donde.nota, numero.fallecidos?.hora ? `Fallecidos: lo que va del año, corte ${esDe(numero.fallecidos.hora, ahora)}.` : ''].filter(Boolean).join(' ')}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Departamento</th><th scope="col">Provincia</th><th scope="col">Distrito o lugar</th><th scope="col">Qué dice la fuente</th><th scope="col">Desde o corte</th><th scope="col">Fuente</th></tr></thead><tbody>${van.map((x) => filaLugar(x, ahora, Boolean(numero.boletin)))}</tbody></table></div>`;
}
/** Un número dentro de su tema: cuánto es y en qué departamentos. */
function enDeptos(x, ahora, filas) {
  const { que, lugares } = desglosa(x, filas);
  return html`<section class="tb-en-deptos">${numero(x.largo ? { ...x, extra: x.largo, fallecidos: { ...x.fallecidos, largo: true } } : x, ahora)}${lugares.length ? html`<div class="tb-capas">${que ? html`<span class="tb-nota">${que}:</span>` : ''}${lugares.map((d) => html`<button type="button" class="tb-capa" data-lista="${x.id}:${d.codigo}">${d.nombre} <b>${enCuenta(d.valor)}</b></button>`)}</div>` : html`<p class="tb-falta">${x.hay || !x.motivo ? dondeDe(x.id, filas).vacio : `Sin dato: ${x.motivo}.`}</p>`}</section>`;
}

/** Un tema: en qué departamentos está cada número, qué significa, de qué se compone y sus capas. */
export function detalleTema(t, capas, ahora, filas = []) {
  const sinLuz = t.filas.some((f) => f.id === 'luz' && !seEspera(f)), nombra = (id) => id !== 'luz' || !sinLuz;
  const todos = [...t.numeros, ...t.despues], claves = [...new Set(todos.map(claveDe).filter(Boolean))];
  return html`<div class="tb-tema tb-tema-solo">${todos.map((x) => enDeptos(x, ahora, filas))}${t.mas.length ? html`<p class="tb-tema-mas">${t.mas.map(aparte)}</p>` : ''}</div>
    <h3>Qué significa</h3><div class="tb-que-es">${claves.map((c) => html`<section>${cuerpoExplica(textoDe(c))}</section>`)}</div>
    ${GRUPOS.map(([id, titulo]) => { const suyas = delGrupo(t.filas.filter((f) => nombra(f.id)), id); return suyas.length ? html`<h3>${titulo}</h3><ul class="tb-filas">${suyas.map((f) => filaDe(f, ahora))}</ul>` : ''; })}
    <h3>Dónde</h3><div class="tb-de-capas">${t.capas.filter(nombra).map((c) => deCapa(capas[c]))}</div>`;
}

const peorCapa = (t, capas, codigo) => t.capas.filter((c) => !CAPAS[c].aparte).map((c) => ({ capa: capas[c], v: capas[c].deptos.get(codigo) })).filter((x) => x.v)
  .sort((a, b) => (b.v.rango ?? b.v.tramo) - (a.v.rango ?? a.v.tramo))[0];
function celda(t, capas, codigo) {
  const x = peorCapa(t, capas, codigo);
  if (!x) return html`<td class="tb-sin_dato">sin dato</td>`;
  if (x.v.rango === undefined) return html`<td class="tb-m-t${x.v.tramo}">${x.capa.niveles === 'nota' ? x.v.dice : html`${x.capa.titulo} ${x.v.pocos ? x.v.dice : sinSubir(x.v.valor)}`}<span class="visually-hidden"> ${x.capa.unidad || ''}</span></td>`;
  return x.v.rango ? html`<td class="tb-r${x.v.rango}">${PALABRA[x.v.rango]}</td>` : html`<td>—</td>`;
}
/** Todos los departamentos con algún dato, en el mismo orden que «Lo más crítico»; al final, los que no tienen ninguno en alerta. */
function todosEnOrden(coinciden) {
  const con = ranking(coinciden), ya = new Set(con.map((x) => x.codigo));
  return [...con, ...[...coinciden.deptos].filter(([c]) => !ya.has(c)).map(([codigo, v]) => ({ codigo, ...v })).sort((a, b) => DEP_NAMES[a.codigo].localeCompare(DEP_NAMES[b.codigo], 'es'))];
}
/** Los departamentos por tema, los que más temas juntan primero. */
const porQueFalta = (coinciden) => enNinguno(coinciden).map((t) => `${CORTO[t]}: ${coinciden.porQue[t] || 'no llegó su fuente'}`).join('. ');
export const tablaLugares = (capas) => html`${enNinguno(capas.coinciden).length ? html`<p class="tb-falta">Sin dato en todo el país. ${porQueFalta(capas.coinciden)}.</p>` : ''}<p class="tb-nota">En color, el nivel más alto de cada tema. En azul, ${CAPAS.dengue.unidad.toLowerCase()}. Toque un departamento para ver sus provincias.</p>
  <table class="tb-tabla tb-cruce"><thead><tr><th scope="col">Departamento</th><th scope="col">Intensidad</th><th scope="col">Temas en alerta</th>${TEMAS.map((t) => html`<th scope="col">${t.titulo}</th>`)}</tr></thead>
  <tbody>${todosEnOrden(capas.coinciden).map((x) => html`<tr><th scope="row"><button type="button" class="tb-link" data-lugar="${x.codigo}">${DEP_NAMES[x.codigo]}</button></th><td class="tb-m-t${x.tramo}"><b>${x.valor}</b></td><td><b>${x.temas.length}</b></td>${TEMAS.map((t) => celda(t, capas, x.codigo))}</tr>`)}</tbody></table>`;

/** Un departamento: qué pasa en cada tema y en qué provincias. */
export function detalleLugar(codigo, capas) {
  const deTema = (t) => html`<section class="tb-de-capa"><h3>${t.titulo}</h3>${t.capas.map((c) => {
    const capa = capas[c], v = enLugar(capa, codigo), suyas = provinciasDe(capa, codigo).filter((p) => (p.rango ?? p.tramo) > 0);
    return html`<p>${v ? nivel(capa, v) : chip('sin_dato', 'Sin dato')} <strong>${capa.titulo}</strong> <span class="tb-linea">${v ? v.dice || 'Sin aviso' : capa.motivo}</span></p>${suyas.length ? html`<ul class="tb-provincias">${suyas.map((p) => html`<li>${nivel(capa, p)} ${p.nombre}</li>`)}</ul>` : ''}`;
  })}</section>`;
  const v = capas.coinciden.deptos.get(codigo);
  return html`${v ? html`<p><b>${v.dice}</b>${v.temas.length ? html`: ${v.temas.map((t) => CORTO[t]).join(', ')}` : ''}.</p>` : ''}<div class="tb-de-capas">${TEMAS.map(deTema)}</div>`;
}
