// Las tarjetas de los cinco temas, el orden de los departamentos y sus ventanas de detalle. Solo dibuja; qué dice cada número lo
// deciden temas.js y capas.js.
import { botonCauces, pieCauces } from './cauces.js';
import { botonDesvios, listaDesvios, pieDesvios } from './desvios-vista.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { CAPAS, enLugar, n, provinciasDe, ranking, TEMAS_CON_LUGAR } from './capas.js';
import { porZona } from './zonas-pais.js';
import { antesDe, enUno, giro, PALABRA, sinSubir } from './cifras.js';
import { vistaColumnas } from './dos-columnas.js';
import { desglosa, dondeDe, loDelMapa, noSuma, porDepartamento } from './donde.js';
import { cuerpoExplica, textoDe } from './explica.js';
import { delGrupo } from './modelo1.js';
import { filasDe } from './filas-explica.js';
import { explicaCifra, seExplica } from './niveles.js';
import { cuantosMandan, explicaNivel, loTapado, rumboDelTema, sonVarios } from './nivel-tema.js';
import { anchoDe, chip, enlace, hora, luz, sinPartir } from './piezas.js';
import { lineasDe, nombreDe, peorAdentro, RANGO } from './semaforo.js';
import { ficha, mandosDeDistrito } from './zoom-vista.js';
import { botonIconos, cierresDe, leyendaCierres, leyendaIconos } from './senales.js';
import { COMPLETO, conTexto } from './texto-nivel.js';
import { cuandoFue, diaLima, esDe, fechaCorta, sumaDias, turnoDe } from './tiempo.js';
import { CERTEZA, deLejos, seEspera, TEMAS } from './temas.js';
import { esPersonalizado, notaPronostico, vistaPronostico } from './pronostico-vista.js';
import { cifraDelCambio, contraQueCorto } from './tendencia-indicador.js';
import { gradoDe, gradoDelTema } from './umbrales.js';
import { conSigno as enPorciento } from './variacion-vista.js';
import { panelVias } from './vias-panel.js';

const CORTO = Object.fromEntries(TEMAS.map((t) => [t.id, t.corto]));

// --- Las tarjetas ---------------------------------------------------------------------------------------------------------

/** Qué capa explica cada número. */
const EXPLICA = { 'victimas-huaicos': 'victimas', 'victimas-lluvias': 'victimas', rios: 'rios', lluvia: 'lluvia', quebradas: 'quebradas', agua: 'agua', luz: 'luz', transporte: 'transporte', 'huaicos-vias': 'transporte', dengue: 'dengue', leptospirosis: 'leptospirosis', diarreas: 'diarreas', respiratorias: 'respiratorias', neumonias: 'neumonias', medicinas: 'medicinas', camas: 'camas', uviclin: 'uviclin', 'camas-dengue': 'uviclin' };
const claveDeCapa = (x) => (x.elegido ? `mio:${x.id}` : EXPLICA[x.id] ? `${EXPLICA[x.id]}${x.rango ? `:${x.rango}` : ''}` : '');
/** Lo que se explica al pasar por un número: con color del equipo, también cómo se calculó. */
const claveDe = (x) => (x.semaforo ? `numero:${x.id}` : claveDeCapa(x));

/** De cuándo es. Un aviso rige hoy, y su hora es la de lectura; el MTC dice de qué turno es su reporte, y no a qué hora salió. */
const sello = (x, ahora) => (x.turno ? turnoDe(x.hora) : html`${x.leido ? 'leído ' : ''}${hora(x.hora, ahora, x.boletin)}`);
/** Un número grande: primero la cifra, después qué cuenta, si ya pasa, y de cuándo es. */
const fallecidos = ({ grande, texto, anio, resto, largo }) => html`<span class="tb-muertes"><b>${grande}</b> <span class="tb-que">${texto}</span><span class="tb-lejos">muertes</span> <span class="tb-anio">${anio}</span>${largo && resto ? `; ${resto}` : ''}</span>`;
/** «subió 39 % en 2 sem al 12 dic» en la tarjeta es «+39 % en 2 sem al 12 dic»: con la palabra pasaba a otro renglón. */
const conSigno = (dice = '') => dice.replace(/\bsubió (?=\d)/, '+').replace(/\bbajó (?=\d)/, '−');
/** Debajo de la semana de una enfermedad: qué tan rápido va y cuántos murieron. Lo que suma va debajo de su cifra. */
/** « al 12 dic»: en una pantalla baja se lee «al 12», porque el renglón de arriba o el mismo ya dice el mes (tablero.css). */
const alDiaDe = (al) => html`<span class="tb-al">${al.replace(/ \S+$/, '')}<span class="tb-al-mes">${/ \S+$/.exec(al)[0]}</span></span>`;
/** Los dos cambios de una enfermedad en un periodo: su última semana completa contra la anterior y contra la primera de noviembre. En la sala va solo el primero. */
const desdeNov = (v, antes) => (v.noviembre === null ? '' : html`${antes}<b>${enPorciento(v.noviembre)}</b> vs. 1.ª sem. nov`);
const cambios = ({ variacion: v }) => html`<small class="tb-corre-v"><b>${enPorciento(v.semana)}</b> vs. sem. antes${alDiaDe(` al ${fechaCorta(v.hasta)}`)}${desdeNov(v, '; ')}</small><span class="tb-en-sala">${enPorciento(v.semana)}</span>`;
/** En uno que eligió la persona, el de la semana va al lado de la flecha y no se repite. */
const soloNoviembre = ({ variacion: v }) => html`${v.noviembre === null ? '' : html`<small class="tb-corre-v">${desdeNov(v, '')}</small>`}<span class="tb-en-sala">${enPorciento(v.semana)}</span>`;
/** «+39 % vs. 2 sem. antes, al 12 dic»: contra qué se compara y hasta qué día. */
function veloz(antes, x) {
  if (!x.velocidad) return sinPartir(antes || '');
  const dice = une(antes, conSigno(x.velocidad)), [, va, al] = /^(.*2 sem\. antes)(, al .+)$/.exec(dice) || [, dice];
  return html`${sinPartir(va)}${al ? alDiaDe(al) : ''}`;
}
const corre = (x) => (x.boletin && !x.columnas && (x.velocidad || x.tramo || x.enSemana) ? html`<small class="tb-corre-v">${veloz(x.enSemana, x)}${x.tramo ? html` ${peores(x.semaforo)}` : ''}</small>` : '');
function segundo(x) {
  return html`${x.variacion ? (esPersonalizado(x) && x.cambio ? soloNoviembre(x) : cambios(x)) : corre(x)}${x.fallecidos && (x.hay || x.fallecidos.hora) ? fallecidos(x.fallecidos) : ''}`;
}
/** En un periodo, hasta qué día llega, si ya pasaron varios: el selector promete «la última semana» y la fuente puede ir atrás. */
const DIAS_ATRAS = 3;
const hastaCuando = ({ tramo, boletin, ...x }, ahora) => (tramo && !boletin && tramo.hasta <= sumaDias(diaLima(ahora), -DIAS_ATRAS) ? html` <span class="tb-junto">${antesHay(x) ? '· ' : ''}al ${fechaCorta(tramo.hasta)}</span>` : '');
const deCuando = (x, ahora) => (x.tramo ? hastaCuando(x, ahora) : x.hora && !x.deSemana ? html`${x.extra || x.velocidad ? '\u00a0· ' : ''}<span class="tb-junto">${sello(x, ahora)}</span>` : '');
/** «del 13 al 19 dic» en la tarjeta es «13–19 dic»: entero, en su ventana. */
const enCorto = (dice = '') => dice.replace(/^del (\d+) al (\d+)/, '$1–$2');
const claseNumero = (x) => `tb-num tb-num-l${x.hay ? '' : ' tb-num-sd'}${x.viejo ? ' tb-num-viejo' : ''}`;
/** El color de un número, delante de lo que cuenta: el del equipo si tiene un corte; si no, el del aviso oficial. Su palabra y su cálculo, al pasar el puntero. */
function luzDe({ id, semaforo: s, rango }) {
  if (s) return html`<span class="tb-sem" data-explica="semaforo:${id}">${luz(RANGO[s.color], `${nombreDe(s)}${s.mejora ? ', mejora' : ''}, semáforo del equipo.`, true)}</span> `;
  return rango ? html`${luz(rango, `${PALABRA[rango]}, aviso oficial.`)} ` : '';
}
/** Lo que la marca decía con su color, en palabras: solo se ve cuando la marca no (tablero.css). Un lector de pantalla ya lo oye de la marca. */
const enPalabras = (texto) => html`<span class="tb-dice" aria-hidden="true">${texto}</span>`;
const EN_ROJO = enPalabras(' en rojo');
const peores = (s) => { const k = s ? peorAdentro(s) : 0; return k ? html`<strong class="tb-sem-dep">${luz(3, 'En rojo:', true)} ${k} dep.${EN_ROJO}</strong> ` : ''; };
/** «+5 % (vs semana anterior)», al lado de la flecha. */
function cuantoVs({ cambio: c, variacion }, ahora) {
  const hasta = variacion?.hasta || '';
  const cifra = cifraDelCambio(c);
  return cifra && html` <span class="tb-giro-cifra">${cifra} <span class="tb-giro-vs">(${contraQueCorto(c.frente || antesDe(c.i, ahora))}${hasta && `, al ${fechaCorta(hasta)}`})</span></span>`;
}
/** Subió o bajó desde la lectura anterior. La flecha dice hacia dónde va el número y el color, qué tan grande es lo que empeora: gris, ámbar o rojo; verde si mejora (umbrales.js). Va fuera del flujo:
 * con marca o sin ella, nada cambia de sitio. */
function marca(x, ahora) {
  const g = x.hay && !x.viejo && !(x.columnas && !esPersonalizado(x)) && giro(x.cambio, ahora);
  if (!g) return '';
  const { grado, dice } = gradoDe(x, g.tono), todo = [g.dice, dice].filter(Boolean).join('; ');
  return html`<span class="tb-giro tb-giro-${g.tono} tb-giro-${grado}" role="img" aria-label="${todo}" title="${todo}">${g.signo}${esPersonalizado(x) ? cuantoVs(x, ahora) : ''}</span>`;
}
/** Una enfermedad que ya lleva la semana y su cambio en un renglón: cuántos departamentos están en rojo va al pie del tema y en su ventana. */
const sinSitio = (x) => Boolean(x.variacion || x.enSemana);
const clasesDe = (x) => ['tb-kpi', x.fallecidos && 'tb-kpi-f', x.renglon && 'tb-kpi-r', x.boletin && 'tb-kpi-b', x.boletin && x.tramo && 'tb-kpi-t', x.desdeNov && 'tb-kpi-h', x.variacion && 'tb-kpi-pct', x.victimas && 'tb-kpi-v', esPersonalizado(x) && 'tb-kpi-elegido'];
const claseKpi = (x) => (x.columnas ? ['tb-kpi', 'tb-kpi-dos', x.boletin && 'tb-kpi-dos-b', esPersonalizado(x) && 'tb-kpi-elegido'] : clasesDe(x)).filter(Boolean).join(' ');
/** «Proy.» delante de lo que todavía no pasa; entero y con quién lo dice, al pasar el puntero, en su ventana y para un lector de pantalla. */
const PROYECTA = { lluvia: 'aviso del SENAMHI', quebradas: 'aviso del SENAMHI' };
const proyeccion = (x) => (x.certeza === 'ocurre' ? '' : `Proyección: ${PROYECTA[x.id] || { aviso: 'un aviso, todavía no pasa', modelo: 'la calcula un modelo' }[x.certeza]}`);
/** «Hoy» delante de lo que no cambia con el periodo elegido: sin decirlo, parecía el total de ese periodo. Va con el nombre corto, para que la tarjeta no pase a otro renglón. */
const NO_CAMBIA = 'Es lo de ahora: no cambia con el periodo';
function rotuloDe(x) {
  const proyecta = x.certeza !== 'ocurre', dice = [CERTEZA[x.certeza], x.deAhora && (proyecta ? 'hoy' : 'Hoy')].filter(Boolean).join(' ');
  return dice && html`<abbr class="tb-certeza tb-c-${x.certeza}${x.deAhora ? ' tb-de-hoy' : ''}" title="${[proyeccion(x), x.deAhora && NO_CAMBIA].filter(Boolean).join('. ')}">${dice}</abbr> `;
}
/** En la sala, «Hoy libres para dengue» pasaba a otro renglón con la letra de GitHub y la pantalla se salía 7 px. Va al lado de «camas libres». */
const enLaSala = (x) => (x.deAhora ? deLejos(x).replace(/^libres para /, 'para ') : deLejos(x));
const queEs = (x) => html`${x.hay ? rotuloDe(x) : ''}${x.formula ? html`<em class="tb-mia">Fórmula propia</em> ` : ''}`;
/** «prom. −439» y «al menos; desde 27 nov». */
const une = (a, b) => [a, b].filter(Boolean).join(/\.$/.test(a || '') ? ' ' : '; ');
/** El renglón de abajo. En las enfermedades, cuántos departamentos van en rojo cabe ahí; en los demás va junto a qué se cuenta. */
/** Lo que falta o pasa ahora: en una pantalla baja no cabe, y queda en su «i». */
/** Lo que va delante en el mismo renglón. Vacío, el punto o el punto y coma que separa quedaba suelto: «; sin dato de Piura». */
const antesHay = (x) => x.sinFalla || x.extra || x.velocidad;
const loAparte = (x) => (x.aparte?.corto ? html`<span class="tb-aparte">${antesHay(x) ? '; ' : ''}${sinPartir(x.aparte.corto)}</span>` : '');
/** En uno que eligió la persona, el cambio de la semana ya va al lado de la flecha. */
const sinRepetir = (x) => (esPersonalizado(x) && x.cambio ? x.extra.replace(/; [^;]*\(vs semana anterior\)/, '') : x.extra);
const debajo = (x, ahora) => (x.boletin ? html`<small>${sinPartir(conSigno(enCorto(sinRepetir(x))))}${deCuando(x, ahora)} ${x.tramo || x.enSemana ? '' : peores(x.semaforo)}</small>`
  : html`${peores(x.semaforo)}<small>${x.sinFalla ? sinPartir(x.sinFalla) : veloz(x.extra, x)}${loAparte(x)}${deCuando(x, ahora)}</small>`);
/** Con dos columnas: la de la derecha y, debajo de todo, desde cuándo es el total y los fallecidos. */
const muertesEn = ({ fallecidos: f, columnas: c }) => (f ? html`<span class="tb-dos-de">; </span><span class="tb-muertes"><b>${f.grande}</b> <span class="tb-que">${f.texto}</span><span class="tb-lejos">muertes</span>${c.de.startsWith(f.anio) ? '' : html` <span class="tb-anio">${f.anio}</span>`}</span>` : '');
const pieColumnas = (x, ahora) => html`${vistaColumnas(x)}<small class="tb-dos-pie">${x.boletin ? html`<span class="tb-dos-de">${sinPartir(x.columnas.de)}</span>${muertesEn(x)}` : html`${sinPartir(x.columnas.pie)}${loAparte(x)}${deCuando(x, ahora)}`}</small>`;
/** La cifra de la izquierda y su nombre: con dos columnas, el total y un nombre que cabe a su lado. */
const conTotal = (x) => (x.columnas ? { ...x, grande: x.columnas.grande, corto: x.columnas.corto, lejos: x.columnas.lejos || x.lejos, fallecidos: x.columnas.fallecidos, acumulado: '' } : x);
/** Al tocarlo, el mapa muestra dónde; la «i» abre la lista entera. ``puesto``: el que se está viendo en el mapa. */
const numero = (de, ahora, puesto = '') => { const x = conTotal(de); return html`<div class="${claseKpi(x)}" ${claveDe(x) ? html`data-explica="${claveDe(x)}"` : ''}><button type="button" class="${claseNumero(x)}" data-kpi="${x.id}" aria-pressed="${String(x.id === puesto)}"><span class="tb-lz">${luzDe(x)}</span><b>${x.grande}</b>${x.acumulado ? html`<small class="tb-suma-n">${sinPartir(x.acumulado)}</small>` : ''}
  <span>${queEs(x)}<span class="tb-que">${enUno(x, x.deAhora ? deLejos(x) : x.corto || x.que)}</span><span class="tb-lejos">${enUno(x, enLaSala(x))}</span> ${x.columnas ? pieColumnas(x, ahora) : html`${debajo(x, ahora)}${segundo(x)}`}</span></button><button type="button" class="tb-i" data-lista="${x.id}" aria-label="${x.semaforo ? 'Semáforo y lista' : 'Lista'}: ${x.que}, y dónde">i</button>${marca(x, ahora)}${vistaPronostico(x, ahora)}${x.alDetalle ? html`<p class="tb-nota-n" data-desde="4">${x.alDetalle}</p>` : ''}</div>`; };

/** Siempre a la vista, también en la sala y en papel: el color del equipo no puede pasar por el de un aviso oficial. */
export function claveSemaforo(temas) {
  const son = temas.flatMap((t) => [...t.numeros, ...t.despues]).filter((x) => x.semaforo);
  return son.length ? html`<span class="tb-sem-clave"><span class="tb-junto">${luz(3, '')} <span class="tb-de-cerca">aviso</span> oficial</span> <span class="tb-junto">${luz(3, '', true)} <span class="tb-de-cerca">criterio</span> del equipo</span></span>` : '';
}
/** De dónde sale el color, en su explicación y en su ventana. */
export const explicaSemaforo = (x) => (x?.semaforo ? { titulo: `Semáforo del equipo${x.que ? `: ${x.que}` : ''}`, lineas: lineasDe(x.semaforo) } : null);
/** Un número con color del equipo: cómo salió su color y si eso ya pasa. ``base``: lo que explica su capa o su fórmula. De quién es el corte ya lo dice «Corte». */
const YA_DICHO = ['Color', 'Quién lo dice'];
export const explicaNumero = (x, base) => (x?.semaforo ? { titulo: `${x.que[0].toUpperCase()}${x.que.slice(1)}`, lineas: [...lineasDe(x.semaforo), ...(x.largo && !x.boletin ? [['Detalle', `${x.largo}.`]] : []), ...(base?.lineas || []).filter(([que]) => !YA_DICHO.includes(que))] } : base);
/** La explicación de la capa de un número, si tiene una. */
export const explicaCapaDe = (x) => { const clave = claveDeCapa(x); return clave ? textoDe(clave) : null; };
/** Sin color también se dice por qué: «sin bandera» no es «sin peligro». */
const SIN_COLOR = { dato: 'Sin color: falta un dato para compararlo con su corte.', corte: 'Este número no tiene un nivel de alerta.' };
/** El color de una institución, sin corte del equipo: su ventana explica ese aviso. «El equipo no tiene un corte» debajo de una luz roja se leía como un error. */
const deDonde = (l) => html`<dl class="tb-de-donde">${filasDe(l.filter(([, dice]) => dice))}</dl>`;
function oficial(x) {
  if (!x.rango || x.semaforo || x.elegido || !EXPLICA[x.id]) return null;
  const { titulo, lineas } = textoDe(claveDeCapa(x));
  return html`<h3>Aviso oficial</h3>${deDonde([['Color', titulo], ...lineas])}`;
}
export const detalleSemaforo = (x) => oficial(x) || (x.semaforo ? html`<h3>Semáforo del equipo</h3>${deDonde(lineasDe(x.semaforo))}` : x.sinColor ? html`<h3>Semáforo del equipo</h3><p>${SIN_COLOR[x.sinColor]}</p>` : '');

/** Cuántos departamentos nombra cada número en la versión con desglose. */
const TOPES = 3;
/** Debajo de un número, los departamentos que más pesan en él; si no hay reparto, lo dice. */
function subfila(x, filas) {
  if (!filas) return '';
  const { hay, que, lugares, callado } = desglosa(x, filas), quedan = lugares.length - TOPES;
  if (callado) return '';
  if (!hay) return html`<p class="tb-desglose tb-falta">Por departamento: sin dato</p>`;
  if (!lugares.length) return x.hay ? html`<p class="tb-desglose">${x.grande === '0' ? 'Ningún departamento' : 'No se publica por departamento'}</p>` : '';
  return html`<p class="tb-desglose">${que ? html`<span>${que}:</span> ` : ''}${lugares.slice(0, TOPES).map((l) => html`<button type="button" data-lugar="${l.codigo}">${l.nombre} <b>${l.dice}</b></button> `)}${quedan > 0 ? html`<span>y ${fmtNumber(quedan)} más</span>` : ''}</p>`;
}
const conSubfila = (x, ahora, filas, puesto) => (filas ? html`<div class="tb-con-sub">${numero(x, ahora, puesto)}${subfila(x, filas)}</div>` : numero(x, ahora, puesto));

/** «Suministro de gas natural en emergencia: Arequipa…» → «Gas en emergencia: Arequipa…», para donde falta sitio. Otro texto va igual. */
function gasEnBreve({ titulo, texto }, cabe) {
  const [, que, donde] = texto.match(/^Suministro de (\S+).* en emergencia: (.+)$/) || [];
  return que && !cabe ? { titulo: html`<span class="tb-mas-largo">${titulo}</span><span class="tb-mas-breve">${que[0].toUpperCase()}${que.slice(1)} en emergencia</span>`, texto: html`<span class="tb-mas-largo">${texto.slice(0, -donde.length)}</span>${donde}` }
    : { titulo, texto: texto.replace(/^Suministro en emergencia: /, 'en emergencia: ') };
}
const aparte = (cabe) => (x) => html`<span><span class="tb-junto">${x.rango ? html`${luz(x.rango, `${x.palabra}:`, x.propio)} ` : ''}<strong>${gasEnBreve(x, cabe).titulo}</strong></span><span class="tb-mas-texto">: ${gasEnBreve(x, cabe).texto}</span></span> `;
const RUMBO = { peor: ['▲', 'empeora'], mejor: ['▼', 'mejora'] };
/** Qué manda y hacia dónde va: con cinco temas en rojo, es lo que dice por dónde empezar. */
function porQue(c, ahora) {
  if (!c.mandan.length) return '';
  const rumbo = rumboDelTema(c, ahora), [signo, dice] = RUMBO[rumbo] || [], grado = rumbo === 'peor' ? gradoDelTema(c) : 'verde';
  return html`<small class="tb-manda"><span class="tb-manda-que">${c.mandan[0].corto}</span>${signo ? html` <b class="tb-rumbo-${rumbo} tb-giro-${grado}" title="${c.mandan[0].corto}: ${dice}"><span aria-hidden="true">${signo}</span><span class="visually-hidden"> ${dice}</span></b>` : ''}${c.parcial ? html` · <span class="tb-parcial">falta otro dato</span>` : ''}</small>`;
}
/** Donde solo iba la marca, sin ella el botón quedaba vacío: «1 de 1», «0 de 5» o, si nada tiene un color propio, la palabra. */
const sinMarca = (c) => (c.cuentan.length ? cuantosMandan({ ...c, uso: 'peor' }).cuantos : c.palabra.toLowerCase());
/** «2 de 5» y el color: cuántos indicadores están así. Al tocarlo sale el cálculo. Sin color no hay nada que mostrar, y se dice con su palabra. */
function etiqueta({ id, titulo, color: c }, ahora) {
  const como = html`<span class="visually-hidden">${c.equipo ? ', según el equipo' : ''}: cómo se calcula ${titulo}</span>`; // sin el tema, en una lista de botones serían cinco iguales
  if (c.rango === null) return html`<button type="button" class="tb-chip tb-${c.chip}" data-explica="tema:${id}">${c.palabra}${como}</button>`;
  return html`${porQue(c, ahora)}<button type="button" class="tb-tono" data-explica="tema:${id}">${c.mandan.length && sonVarios(c) ? html`<span>${cuantosMandan(c).cuantos}</span> ` : enPalabras(sinMarca(c))}${luz(c.rango, c.palabra, c.equipo)}${como}</button>`;
}
/** El cálculo del color de un tema, para el globo y para su ventana. */
export const explicaTema = (t, ahora) => (t?.color ? explicaNivel(t.titulo, t.color, (x) => (x.turno ? turnoDe(x.hora) : cuandoFue(x.hora, ahora)), ahora) : null);

/** Los números de un tema en dos columnas: lo que ya ocurre y lo que puede pasar. Si una está vacía, la otra usa su ancho. */
const LADOS = [['Hoy', (x) => x.certeza === 'ocurre'], ['Proyección', (x) => x.certeza !== 'ocurre']];
const lado = (titulo, numeros, ahora, puesto) => html`<div class="tb-lado-n"><h4>${titulo}</h4>${numeros.map((x) => numero(x, ahora, puesto))}</div>`;
function enDos(t, ahora, puesto) {
  const lados = LADOS.map(([titulo, va]) => [titulo, t.numeros.filter(va)]), [lleno, otro] = [...lados].sort(([, a], [, b]) => b.length - a.length);
  if (otro[1].length) return html`<div class="tb-nums tb-partido ${anchoDe(t.numeros)}">${lados.map(([titulo, suyos]) => lado(titulo, suyos, ahora, puesto))}</div>`;
  return html`<div class="tb-partido tb-un-lado ${anchoDe(t.numeros)}">${lado(lleno[0], lleno[1], ahora, puesto)}</div>`;
}

const NOMBRADOS = 3; // los demás, al abrir el tema
/** Un rojo del equipo en un número que no se ve se nombra igual: el que la persona quitó y el que solo sale al abrir el tema. Si el país no está en rojo y algún departamento sí, se dice cuántos. */
const BREVES = [[/ en una semana$/, ''], [/^camas de hospital/, 'camas'], [/^camas de cuidados intensivos ocupadas/, 'UCI ocupada'], [/^camas solo para dengue/, 'camas para dengue']];
const enBreve = (que) => BREVES.reduce((x, [largo, corto]) => x.replace(largo, corto), que);
const enRojo = (l) => l.filter((x) => x.semaforo).map((x) => [x.semaforo.provisional ? `${deLejos(x)} (corte provisional)` : x.que, x.semaforo.color === 'rojo', peorAdentro(x.semaforo)]).filter(([, todo, k]) => todo || k)
  .map(([que, todo, k]) => (todo ? enBreve(que) : `${enBreve(que)}, ${k} dep.`));
/** En la sala, los rojos que no se ven: los de un número a la vista que solo va en rojo en algunos departamentos, y cuántos hay sin número. */
function rojosDeSala({ numeros, despues }) {
  const son = numeros.map((x) => [deLejos(x), x.semaforo ? peorAdentro(x.semaforo) : 0]).filter(([, k]) => k), nombrados = son.slice(0, NOMBRADOS - 1);
  const mas = son.length - nombrados.length + enRojo(despues).filter((x) => / dep\.$/.test(x)).length; // los del país ya van en la cuenta del tema, «4 de 7»
  return [...nombrados.map(([que, k]) => `${que}, ${k} dep.`), mas && `${mas} más, solo en algunos dep.`].filter(Boolean).join('; ');
}
const DICE_ROJO = enPalabras('En rojo:');
/** Una enfermedad con sus dos cambios ya no tiene sitio para decir cuántos departamentos están en rojo: van al pie del tema. */
const enSusDeptos = (numeros) => numeros.filter((x) => sinSitio(x) && x.semaforo && peorAdentro(x.semaforo)).map((x) => `${deLejos(x)}, ${peorAdentro(x.semaforo)} dep.`);
const rojosAparte = (t) => {
  const l = [...enSusDeptos(t.numeros), ...enRojo(t.despues)], sala = rojosDeSala(t);
  return html`${l.length ? html`<p class="tb-tema-mas tb-de-cerca">${luz(3, 'En rojo:', true)}${DICE_ROJO} ${l.slice(0, NOMBRADOS).join('; ')}${l.length > NOMBRADOS ? ` y ${l.length - NOMBRADOS} más` : ''}</p>` : ''}${sala ? html`<p class="tb-solo-sala tb-cuando">${luz(3, 'En rojo:', true)}${DICE_ROJO} ${sala}</p>` : ''}`;
};

/** Lo que está en alerta y no tiene un número propio. Con dos o más dice cuáles; qué dice cada uno, al abrir el tema. */
const masDe = ({ mas }, cabe = true) => (mas.length ? html`<p class="tb-tema-mas${mas.length > 1 ? ' tb-mas-corto' : ''}">${mas.map(aparte(cabe))}</p>` : '');

/** Con el método o los pesos de la persona, algo puede estar peor que el color del tema: se dice en la tarjeta y no solo al tocar. */
const tapado = (c) => (loTapado(c) ? html`<p class="tb-tema-mas tb-tapado">${luz(c.tapados[0].rango, '', !c.tapados[0].oficial)} ${loTapado(c)} en el color del tema</p>` : '');

/** Un dato que se lee en un renglón, sin cifra grande: «Alimentos: −25 % al mercado mayorista de Lima». También abre su lista. En una portátil van
 * de a dos, con lo breve; lo demás, en su ventana y al pasar por encima. */
/** En un periodo, también cuánto cambió: en una pantalla alta no se decía. */
const enEntero = (x) => (x.tramo ? [(x.corto || '').replace(/,$/, ''), x.extra, conSigno(x.velocidad).replace(/, sin la falla del .*/, ', sin contarla')].filter(Boolean).join('; ') : `${x.hay ? `${x.corto || x.que.replace(/^alimentos que llegan /, '')} ` : ''}${x.extra}`);
/** Lo atrasado lo dice también donde solo cabe la cifra: sin eso pasaba por lo de ahora. */
const seAtraso = (x) => Boolean(x.viejo || x.tramo?.atraso > 1);
const enLinea = (ahora) => (x) => html`<button type="button" data-lista="${x.id}" ${seAtraso(x) ? html`class="tb-atrasada"` : ''} ${claveDe(x) ? html`data-explica="${claveDe(x)}"` : ''}>${luzDe(x)}<strong>${x.linea}</strong><span class="tb-mas-texto">: <b>${x.grande}</b><span class="tb-entero"> ${sinPartir(enEntero(x))}${deCuando(x, ahora)}</span><span class="tb-breve">${x.hay ? ` ${x.breve}` : ''}</span>${x.hay && !seAtraso(x) ? html`<span class="visually-hidden tb-oido"> ${x.breve}</span>` : ''}</span></button>`;
/** Hasta qué día suma cada una: en la sala no se ve otra cosa que lo diga, y una puede ir diez días detrás de otra. */
function hastaDonde(numeros) {
  const sumas = numeros.filter((x) => x.suma), dias = [...new Set(sumas.map((x) => x.suma.hasta))].sort().reverse();
  const [primero, ...otros] = dias, suyas = (dia) => sumas.filter((x) => x.suma.hasta === dia).map(deLejos).join(' y ');
  return primero ? [`casos ${sumas.some((x) => x.suma.sube) ? 'parciales ' : ''}desde el 1 nov, al ${fechaCorta(primero)}`, ...otros.map((dia) => `${suyas(dia)}, al ${fechaCorta(dia)}`)] : [];
}
/** Si a una enfermedad le falta su total, en grande va su última semana: también se nombra aparte. */
const soloSuSemana = (numeros) => numeros.filter((x) => x.deSemana && !x.tramo && !x.suma).map((x) => `${deLejos(x)}, ${x.viejo ? x.hasta : 'solo la última semana'}`);
function queSuman(alDiaVan) {
  const sumas = hastaDonde(alDiaVan);
  return sumas.length ? [...sumas, ...soloSuSemana(alDiaVan)].join('; ') : 'casos de la última semana';
}
/** De cuándo son los casos: «casos de la última semana; dengue, al 14 nov». Con todos atrasados al mismo día, «casos al 14 nov». */
function casosDe(numeros) {
  const viejos = new Map(), hoy = numeros.some((x) => x.deSemana && !x.viejo);
  for (const x of numeros.filter((y) => y.hasta)) viejos.set(x.hasta, [...(viejos.get(x.hasta) || []), deLejos(x)]);
  if (!hoy && viejos.size === 1) return [`casos ${[...viejos.keys()][0]}`];
  return [hoy && queSuman(numeros.filter((x) => x.deSemana && !x.viejo)), ...[...viejos].map(([hasta, l]) => `${l.join(' y ')}, ${hasta}`)];
}
/** En la sala no caben la semana ni el año en cada número: van una vez. Con dos años distintos no se dice ninguno, y si una enfermedad va con lo del
 * año, ya lo dice ella. */
/** En la sala, hasta qué día llega el cambio de cada enfermedad: [[fecha, [nombres]], …]. La primera va en el título del tema; las demás, abajo. */
function alDia(numeros) {
  const m = new Map();
  for (const x of numeros.filter((y) => y.variacion)) m.set(fechaCorta(x.variacion.hasta), [...(m.get(fechaCorta(x.variacion.hasta)) || []), deLejos(x)]);
  return [...m];
}
const comparado = (numeros) => alDia(numeros.filter((x) => !x.columnas)).slice(0, 1).map(([dia]) => html` <small class="tb-comparado">vs. sem. antes, al ${dia}</small>`);
const parrafoSala = (dice) => (dice ? html`<p class="tb-solo-sala tb-cuando">${dice[0].toUpperCase()}${dice.slice(1)}</p>` : '');
/** Con dos columnas las muertes no caben al lado de cada enfermedad: van juntas, una vez por cada plazo: «Muertes en 2026: dengue 470; neumonía 3218». */
function muertesJuntas(numeros) {
  const m = new Map();
  for (const x of numeros.filter((y) => y.columnas?.fallecidos?.anio)) m.set(x.columnas.fallecidos.anio, [...(m.get(x.columnas.fallecidos.anio) || []), `${deLejos(x).replace('leptospirosis', 'lepto.')} ${x.columnas.fallecidos.grande}`]);
  return [...m].map(([cuando, son]) => `muertes ${cuando.replace(/^en /, '')}: ${son.join(', ')}`).join('; ');
}
/** Lo que sigue siendo del año aunque se mire un periodo: su fuente no lo da por semana. Y los cambios que llegan a otro día que el del título. */
function deTodoElAnio(numeros) {
  if (numeros.some((x) => x.columnas)) return parrafoSala([...soloSuSemana(numeros), muertesJuntas(numeros)].filter(Boolean).join('; '));
  const casos = numeros.filter((x) => x.boletin && !x.tramo && !x.deSemana).map(deLejos), sueltas = soloSuSemana(numeros), muertes = numeros.filter((x) => /^en \d{4}/.test(x.fallecidos?.anio || '')).map(deLejos);
  const dice = [...casos, muertes.length && `muertes por ${muertes.join(' y ')}`].filter(Boolean).join('; ');
  const otros = alDia(numeros).slice(1), [[dia, suyos] = []] = otros;
  if (otros.length === 1 && !casos.length && !sueltas.length && suyos.join() === muertes.join()) return parrafoSala(`${suyos.join(' y ')}: % al ${dia}; muertes, en el año`);
  return parrafoSala([...sueltas, dice && `${dice}: en el año`, ...otros.map(([d, l]) => `${l.join(' y ')}: % al ${d}`)].filter(Boolean).join('; '));
}
export function deQueFecha(numeros) {
  const suyo = numeros.find((x) => x.tramo && x.boletin);
  if (!suyo && numeros.some((x) => x.tramo?.promedio)) return html`<p class="tb-solo-sala tb-cuando">Camas: promedio del periodo</p>`;
  if (suyo) return deTodoElAnio(numeros);
  if (numeros.some((x) => x.extra === 'acumulado')) return parrafoSala(hastaDonde(numeros).join('; ').replace(/^casos/, (c) => `${numeros.filter((x) => x.suma).map(deLejos).join(' y ')}: ${c}`));
  const anios = [...new Set(numeros.filter((x) => x.fallecidos?.hora).map((x) => x.fallecidos.anio.replace(/^por neumonía /, '')))];
  const dice = [...casosDe(numeros), anios.length === 1 && `muertes ${anios[0]}`].filter(Boolean).join('; ');
  return dice ? html`<p class="tb-solo-sala tb-cuando">${dice[0].toUpperCase()}${dice.slice(1)}</p>` : '';
}
const renglones = (l, ahora) => (l.length ? html`<p class="tb-tema-mas tb-en-linea">${l.map(enLinea(ahora))}</p>` : '');
/** Los números grandes de un tema. ``al`` es lo que va en la misma rejilla, después de los fallecidos. */
const rejilla = (grandes, { ahora, filas, puesto, al }) => html`<div class="tb-nums ${anchoDe(grandes)}${grandes.length > 3 ? ' tb-nums-4' : ''}">${grandes.map((x) => conSubfila(x, ahora, filas, puesto))}${al}</div>`;
/** Con un número impar de cifras grandes queda media fila vacía: ahí van los datos de un renglón y lo que está en alerta sin número, y la tarjeta casi no crece. */
const sobraUna = (grandes) => grandes.length % 2 === 1 && grandes.every((x) => !x.renglon);
/** Dónde va lo que no tiene un número: junto a los fallecidos, si cierran la rejilla; en la media fila que deja una cifra sola, o en los renglones de abajo. */
function dondeVaLoDemas(t, { grandes, lineas, suelta }) {
  if (suelta && grandes.at(-1)?.renglon) return { al: masDe(t), abajo: lineas };
  if (suelta && (lineas || t.mas.length) && sobraUna(grandes)) return { al: html`<div class="tb-al-lado">${lineas}${masDe(t, false)}</div>`, abajo: '' };
  return { al: '', abajo: html`${lineas}${masDe(t)}` };
}
/** ``filas``: las de modelo1.js, si la persona pidió ver los departamentos de cada número. ``partido``: en dos columnas. ``texto``: cuánto dice cada número (texto-nivel.js). */
export const tarjeta = (t, ahora, { filas = null, partido = false, puesto = '', texto = COMPLETO } = {}) => {
  const numeros = conTexto(t.numeros, texto, ahora), grandes = numeros.filter((x) => !x.linea), lineas = renglones(numeros.filter((x) => x.linea), ahora);
  const { al, abajo } = dondeVaLoDemas(t, { grandes, lineas, suelta: !filas && !partido });
  return html`<li class="tb-tema" data-nivel="${t.color.rango ?? ''}"><div class="tb-tema-cab"><h3><button type="button" data-tema="${t.id}">${t.titulo}</button>${comparado(t.numeros)}</h3>${etiqueta(t, ahora)}</div>
  ${partido ? enDos({ ...t, numeros: grandes }, ahora, puesto) : rejilla(grandes, { ahora, filas, puesto, al })}${deQueFecha(grandes)}<div class="tb-renglones">${abajo}</div>${rojosAparte({ ...t, numeros })}${tapado(t.color)}</li>`;
};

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

const POSICION = { temas: (x) => html`<b class="tb-cuenta tb-m-t${x.tramo}">${x.valor}<span class="visually-hidden"> de ${x.de} de intensidad</span></b>` };
/** Sin número no es «pocos»: lleva la trama, como en el mapa. */
const enTramo = (x) => html`<i class="tb-cuadro tb-m-${x.aMedias ? 'sd' : `t${x.tramo}`}"></i>`;
const enCasos = (x) => html`<b class="tb-cuenta tb-m-t${x.tramo}">${fmtNumber(x.casos)}</b>`;
/** Un color que no se puede afirmar: el de un reporte de otro día, o el de un pronóstico a medias. */
const noSeSabe = (x) => Boolean(x.aMedias) && x.rango !== undefined;
const nivel = (capa, x) => (noSeSabe(x) ? chip('sin_dato', 'Sin dato') : x.casos !== undefined ? enCasos(x) : x.rango === undefined ? (POSICION[capa.niveles] || enTramo)(x) : chip(`r${x.rango}`, x.rango ? PALABRA[x.rango] : 'Sin aviso'));
/** Al lado del mapa, el color solo; en las ventanas, con su palabra. */
const tono = (capa, x) => (x.rango === undefined ? nivel(capa, x) : luz(x.rango, x.rango ? PALABRA[x.rango] : 'Sin aviso'));
/** «Inundación pluvial, Movimiento en masa»: cuáles son, porque el número solo no dice qué hacer. */
const enPalabrasDe = (x) => x.enLaLista || x.dice || '';
const cuales = (x, yaDicho = []) => {
  if (!x.temas) return enPalabrasDe(x);
  const faltan = x.faltan.filter((t) => !yaDicho.includes(t));
  return html`${x.temas.length === TEMAS.length ? (x.rojos ? '' : 'los cinco temas') : x.temas.map((t) => CORTO[t]).join(', ') || 'ningún tema en alerta'}${x.rojos ? html`${x.temas.length === TEMAS.length ? '' : ' · '}<b>${x.rojos} en rojo</b>` : ''}${faltan.length ? html` <span class="tb-falta">sin dato: ${faltan.map((t) => CORTO[t]).join(', ')}</span>` : ''}`;
};
/** Los temas que no se pudieron leer en ningún departamento: se dicen una vez, y no en cada renglón. */
const enNinguno = (capa) => (capa.niveles === 'temas' ? capa.activos.filter((t) => [...capa.deptos.values()].every((v) => v.faltan.includes(t))) : []);

export const CABEN_LUGARES = 7;
const lugarDepto = (capa, dichos) => (x) => html`<li><button type="button" data-depto="${x.codigo}">${tono(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x, dichos)}</small></button></li>`;
const lugarProvincia = (capa) => (x) => html`<li><span>${tono(capa, x)} <strong>${x.nombre}</strong> <small>${cuales(x)}</small></span></li>`;

/** Las tres zonas que se siguen aparte. Solo en la capa que las junta todas: en las demás, la lista ya va del peor al mejor. */
const enZona = (capa) => ({ nombre, peor, faltan }) => html`<li>${peor ? html`<button type="button" data-depto="${peor.codigo}">${tono(capa, peor)} <strong>${nombre}</strong> <small>${[peor.valor > 0 && peor.nombre, faltan && `${faltan} sin dato`].filter(Boolean).join('; ')}</small></button>` : html`<span><strong>${nombre}</strong> <small>sin dato</small></span>`}</li>`;
const zonas = (capa) => (capa.id === 'coinciden' && !capa.falta ? html`<div class="tb-zonas"><h3>Por zona <small>el más alto</small></h3><ol class="tb-lugares">${porZona(capa).map(enZona(capa))}</ol></div>` : '');
function listaPais(m, caben) {
  const todos = ranking(m.capa), sinLeer = enNinguno(m.capa), quedan = todos.length - caben;
  return html`<h3>${m.capa.id === 'coinciden' ? html`Lo más crítico${m.capa.maximo ? html` <small>de ${m.capa.maximo}</small>` : ''}` : m.capa.porCasos ? 'Dónde hay más casos' : 'Dónde está peor'}</h3>${todos.length ? html`<ol class="tb-lugares">${todos.slice(0, caben).map(lugarDepto(m.capa, sinLeer))}</ol>${sinLeer.length ? html`<p class="tb-falta">Sin dato en todo el país: ${sinLeer.map((t) => CORTO[t]).join(', ')}</p>` : ''}` : html`<p class="tb-vacio">${m.capa.falta ? 'Sin dato' : 'Ningún departamento con alerta'}</p>`}${zonas(m.capa)}
    <button type="button" class="tb-link" data-lugares>${quedan > 0 ? `Ver los ${fmtNumber(todos.length)} por tema` : 'Ver todos por tema'}</button>`;
}
/** Tocado, no lleva al lado el cuadro con su cantidad: la dice la frase. */
const enElLugar = (v) => (v.casos === undefined ? cuales(v) : v.dice);
const pieDepto = ({ depto }) => html`<button type="button" class="tb-link" data-lugar="${depto}">Todo lo de ${DEP_NAMES[depto]}</button>`;
function listaDepto(m) {
  if (m.distrito) return html`<div class="tb-zoom-ficha tb-corre" tabindex="0" role="region" aria-label="El lugar que muestra el mapa">${ficha(m, m, m.cerca.datos, m.cerca.lugares)}</div>${pieDepto(m)}`;
  const suyas = provinciasDe(m.capa, m.depto), v = enLugar(m.capa, m.depto);
  return html`<h3>${DEP_NAMES[m.depto]}</h3><p class="tb-linea">${v ? enElLugar(v) : 'Sin dato'}</p>
    ${suyas.length ? html`<ol class="tb-lugares tb-corre" tabindex="0" aria-label="Provincias de ${DEP_NAMES[m.depto]}">${suyas.map(lugarProvincia(m.capa))}</ol>` : html`<p class="tb-nota" data-desde="1">Esta capa solo se sabe por departamento.</p>`}
    ${pieDepto(m)}`;
}

/** Con un número elegido: en qué departamentos está lo que cuenta. */
const pieNumero = (x, texto = 'Ver la lista') => html`<button type="button" class="tb-link" data-lista="${x.id}">${texto}</button><button type="button" class="tb-link" data-kpi="${x.id}">Quitar del mapa</button>`;
function listaNumero({ numero: x, donde }, caben) {
  const deptos = porDepartamento(donde.lugares), van = caben + 2;
  return html`<h3 class="tb-frase">${loDelMapa(x)}</h3>${deptos.length ? html`<ol class="tb-lugares">${deptos.slice(0, van).map((d) => html`<li><button type="button" data-lista="${x.id}:${d.codigo}"><b class="tb-cuenta tb-m-pin">${d.dice}</b> <strong>${d.nombre}</strong></button></li>`)}</ol>` : html`<p class="tb-vacio">${donde.vacio}</p>`}
    ${pieNumero(x, `Ver la lista${deptos.length > van ? `: ${fmtNumber(deptos.length)} departamentos` : ''}`)}`;
}

/** Lo que va al lado del mapa cuando se ve todo el país: ``peores``, la ``tabla`` de todos o nada. */
const AL_LADO = {
  peores: (m, caben) => html`<div class="tb-mapa-l">${listaPais(m, caben)}</div>`,
  tabla: (m) => html`<div class="tb-mapa-l tb-mapa-t" tabindex="0" role="region" aria-label="Departamentos por tema">${tablaLugares(m.capas)}</div>`,
  no: () => '',
};
/** Las vías llevan su propio panel, salvo con un número de otra cosa puesto sobre su capa. */
const conVias = ({ capa, numero }) => capa.id === 'transporte' && (!numero || numero.id === 'transporte');
const pieVias = (m) => (m.depto ? pieDepto(m) : m.numero ? pieNumero(m.numero) : html`<button type="button" class="tb-link" data-lugares>Ver todos por tema</button>`);
/** Los desvíos, un departamento o un número elegidos ganan a la lista del diseño: es lo que la persona acaba de pedir. */
function alLado(m, caben, lista, ahora) {
  if (m.distrito) return html`<div class="tb-mapa-l">${listaDepto(m)}</div>`;
  if (m.desvios) return html`<div class="tb-mapa-l">${listaDesvios(m, ahora)}</div>`;
  if (conVias(m) && (m.depto || m.numero || lista === 'peores')) return html`<div class="tb-mapa-l">${panelVias(m, ahora, pieVias(m))}</div>`;
  if (!m.depto && !m.numero) return AL_LADO[lista](m, caben);
  return html`<div class="tb-mapa-l">${m.depto ? listaDepto(m) : listaNumero(m, caben)}</div>`;
}
/** La hora de una capa; de la que junta varias, cómo se cuenta. */
const deCuandoCapa = (capa, ahora) => (capa.id === 'coinciden' ? html`<button type="button" class="tb-link" data-explica="${capa.solo || 'coinciden'}">Cómo se cuenta</button>` : capa.turno && capa.hora ? turnoDe(capa.hora) : html`${capa.leido ? 'leído ' : ''}${hora(capa.hora, ahora)}`);
const boton = (dato, texto, puesto) => html`<button type="button" class="tb-btn" ${dato} ${puesto === undefined ? '' : html`aria-pressed="${String(puesto)}"`}>${texto}</button>`;
/** Los botones bajo el mapa: volver al país, por departamento o por lugar y, en una enfermedad, por habitante o por casos. */
const botonesMapa = (m) => [
  m.depto && boton('data-pais', '← Todo el Perú'), m.depto && mandosDeDistrito(m, m.cerca?.datos.capitales), !m.depto && m.capa.finos.size > 0 && boton('data-corte', 'Por departamento', m.porDepto),
  m.eligeForma && boton('data-gente', 'Por habitante', m.porGente),
].filter(Boolean);
/** En «Con detalle», debajo del mapa: qué quiere decir su capa. En los demás niveles sigue al tocar un nivel de la leyenda. */
const queMuestra = (id) => (seExplica(id) ? html`<p class="tb-nota tb-que-muestra" data-desde="4">${explicaCifra(id).lineas.map(([que, dice]) => html`<b>${que}</b> ${dice} `)}</p>` : '');
/** ``nota``: lo que falta, lo atrasado o lo que no tiene lugar; se lee en todos los niveles de texto. ``explica``: desde «Breve». */
const notaMapa = (m, ahora) => html`<span class="tb-nota">${[m.capa.quien, m.capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')} ${deCuandoCapa(m.capa, ahora)} ${m.falta || ''} ${m.capa.explica ? html`<span data-desde="2">${m.capa.explica}</span> ` : ''}${m.capa.nota || ''}</span>${queMuestra(m.capa.id)}`;
/** Los íconos van en el país por departamento; de cerca y por distrito, solo las vías cerradas, cada una en su lugar (mapa-vivo.js). */
const enElPaisEntero = (m) => !m.depto && (m.porDepto || !m.capa.finos.size);
const hayIconos = (m) => !m.kpi && !m.desvios && !m.capa.falta && (enElPaisEntero(m) || cierresDe(m.capas, m.depto).length > 0);
/** El panel del mapa. El dibujo entra aparte (mapa-vivo.js). ``leyenda``: la de mapa.js. */
export const panelMapa = (m, leyenda, ahora, { caben = CABEN_LUGARES, lista = 'peores' } = {}) => html`${temasDelMapa(m)}${segundoRenglon(m)}
  <div class="tb-mapa-y${m.capa.niveles === 'temas' ? ' tb-de-5' : ''}"><div class="tb-mapa-c"><div class="tb-mapa-caja" data-aparte="mapa"></div>
    <div class="tb-mapa-pie">${botonesMapa(m)}${botonDesvios(m)}${botonCauces(m)}${hayIconos(m) ? botonIconos(m) : ''}${notaMapa(m, ahora)}</div>
    ${pieDesvios(m)}${pieCauces(m)}${leyenda}${hayIconos(m) && m.iconos ? (enElPaisEntero(m) ? leyendaIconos(m.capas) : leyendaCierres(m.capas, m.depto)) : ''}</div>
    ${alLado(m, caben, lista, ahora)}</div>`;

/** Lo que dice el mapa plegado. */
/** Los temas que no se pudieron leer en ningún departamento: sin decirlos, un cero se lee como calma. */
function sinLlegar({ deptos, activos }) {
  const son = [...deptos.values()];
  return TEMAS.filter((t) => activos.includes(t.id) && son.every((v) => v.faltan.includes(t.id))).map((t) => t.corto.toLowerCase());
}
/** Lo mismo en lo que cabe con dos secciones plegadas: cuántos departamentos en rojo o en alerta, y si falta una capa. */
export function resumenMapa({ capas: { coinciden } }) {
  if (coinciden.falta) return [{ texto: 's/d: no llegó ninguna capa' }];
  const son = ranking(coinciden), rojos = son.filter((x) => x.rojos > 0).length, alerta = son.filter((x) => x.temas.length).length, faltan = sinLlegar(coinciden);
  const { size } = coinciden.deptos;
  return [rojos ? { rango: 3, texto: `${rojos} dep.` } : { texto: `${alerta} dep. en alerta` }, ...(size < 25 ? [{ texto: `${size} de 25 dep. con dato` }] : []), ...(faltan.length ? [{ texto: `s/d: ${faltan.join(', ')}` }] : [])];
}
export function tiraMapa({ capas: { coinciden } }) {
  if (coinciden.falta) return [['s/d', 'no llegó ninguna capa']];
  const peores = ranking(coinciden).filter((x) => x.temas.length).slice(0, 3), { size } = coinciden.deptos;
  if (peores.length) return peores.map((x) => [x.nombre, x.dice, x.tramo > 2 || x.rojos > 0]);
  const faltan = sinLlegar(coinciden);
  return [['0', `departamentos con un tema en alerta${size < 25 ? `, de ${fmtNumber(size)} con dato` : ''}`], ...(faltan.length ? [['s/d', faltan.join(', ')]] : [])];
}

// --- Las ventanas --------------------------------------------------------------------------------------------------------

const GRUPOS = [['crisis', 'Hoy'], ['riesgo', 'Puede agravarse'], ['calma', 'Sin novedad o sin dato']];
const cifrasDe = (f) => [f.nivelAntes, f.cifra, f.nivelAntes ? '' : f.cambio].filter(Boolean).join(' · ');
const filaDe = (f, ahora) => html`<li><button type="button" class="tb-fila" data-dimension="${f.id}">${chip(f.chip, f.palabra)}<span class="tb-fila-txt"><strong>${f.titulo}</strong> ${f.propio ? html`<small class="tb-propio">criterio del tablero</small> ` : ''}<span class="tb-linea">${f.texto}${f.falta ? `; sin dato: ${f.falta}` : ''}${f.tambien ? `; además: ${f.tambien}` : ''}</span>${cifrasDe(f) ? html`<span class="tb-linea tb-cifra">${cifrasDe(f)}</span>` : ''}</span>${hora(f.hora, ahora, f.boletin)}</button></li>`;

const PALABRAS = { propio: 'criterio del Tablero' };
/** Los departamentos de una capa, con sus provincias al abrirlos: del tema, al departamento y a la provincia. */
function deCapa(capa) {
  const con = ranking(capa);
  const provincias = (x) => provinciasDe(capa, x.codigo).filter((p) => (p.rango ?? p.tramo) > 0);
  const uno = (x) => { const suyas = provincias(x), dice = html`${nivel(capa, x)} <strong>${x.nombre}</strong> <span class="tb-linea">${cuales(x)}</span>`;
    return suyas.length ? html`<li data-cae="${x.codigo}"><details><summary>${dice}</summary><ul>${suyas.map((p) => html`<li data-cae="${p.codigo}">${nivel(capa, p)} ${p.nombre}${p.dice ? html` <span class="tb-linea">${p.dice}</span>` : ''}</li>`)}</ul></details></li>` : html`<li data-cae="${x.codigo}">${dice}</li>`; };
  return html`<section class="tb-de-capa"><h3>${capa.titulo} <span class="tb-nota">${[capa.quien, PALABRAS[capa.niveles], capa.atrasada && 'dato atrasado'].filter(Boolean).join(', ')}</span></h3>
    ${capa.falta ? html`<p class="tb-falta">Sin dato: ${capa.motivo}.</p>` : con.length ? html`<ul class="tb-deptos">${con.map(uno)}</ul>` : html`<p>Ningún departamento con alerta.</p>`}</section>`;
}

// --- La lista de un número -------------------------------------------------------------------------------------------------

const celdaLugar = (texto) => (texto ? html`<td class="tb-lugar">${texto}</td>` : html`<td class="tb-lugar tb-nada">—</td>`);
const filaLugar = (x, ahora, boletin) => html`<tr data-cae="${/^\d+$/.test(x.codigo) ? x.codigo : x.depto}"><th scope="row">${DEP_NAMES[x.depto] || 'Sin precisar'}</th>${celdaLugar(x.provincia)}${celdaLugar(x.lugar)}<td>${x.rango ? html`${chip(`r${x.rango}`, PALABRA[x.rango])} ` : ''}${x.que}${x.nivel && !x.rango ? `. ${x.nivel}` : ''}</td><td>${hora(x.hora, ahora, boletin)}</td><td>${enlace(x.enlace, x.quien) || x.quien}</td></tr>`;
/** Con un total desde noviembre arriba, de cuándo son las cifras de los departamentos. */
function deCuandoSon(numero, filas) {
  const que = numero.suma && desglosa(numero, filas).que;
  return que ? html`<span class="tb-nota">${que}:</span>` : '';
}
/** Todo lo que cuenta un número y dónde está. ``solo``: el código de un departamento, si se pidió desde su renglón o su pin. */
export function listaDe(numero, filas, ahora, solo = '') {
  const donde = dondeDe(numero, filas), deptos = porDepartamento(donde.lugares), van = donde.lugares.filter((x) => !solo || x.depto === solo);
  if (!donde.lugares.length) return html`${notaPronostico(numero, ahora)}<p class="tb-vacio">${numero.hay || !numero.motivo ? donde.vacio : `Sin dato: ${numero.motivo}.`}</p>`;
  const elige = (codigo, texto) => html`<button type="button" class="tb-capa" data-lista="${numero.id}${codigo ? `:${codigo}` : ''}" aria-pressed="${String(codigo === solo)}">${texto}</button>`;
  return html`${notaPronostico(numero, ahora)}<div class="tb-capas" role="group" aria-label="Qué departamento">${deCuandoSon(numero, filas)}${elige('', 'Todos')}${deptos.map((x) => elige(x.codigo, `${x.nombre} ${x.dice}`))}</div>
    <p class="tb-nota" data-desde="2">${[proyeccion(numero) && `${proyeccion(numero)}.`, numero.deAhora && `${NO_CAMBIA}.`, giro(numero.cambio, ahora)?.dice.concat('.'), noSuma(numero, donde), donde.nota, numero.fallecidos?.hora ? `Fallecidos: lo que va del año, corte ${esDe(numero.fallecidos.hora, ahora)}.` : ''].filter(Boolean).join(' ')}</p>
    <div class="tb-corre-x"><table class="tb-tabla tb-donde"><thead><tr><th scope="col">Departamento</th><th scope="col">Provincia</th><th scope="col">Distrito o lugar</th><th scope="col">Qué dice la fuente</th><th scope="col">Desde o corte</th><th scope="col">Fuente</th></tr></thead><tbody>${van.map((x) => filaLugar(x, ahora, Boolean(numero.boletin)))}</tbody></table></div>`;
}
/** Un número dentro de su tema: cuánto es, en cuántos departamentos está en rojo, si su tarjeta no lo dice, y en cuáles hay. */
function enDeptos(x, ahora, filas) {
  const { que, lugares } = desglosa(x, filas);
  return html`<section class="tb-en-deptos">${numero(x.largo ? { ...x, corto: '', sinFalla: '', ...(x.tramo && { velocidad: '' }), extra: x.largo, fallecidos: { ...x.fallecidos, largo: true } } : x, ahora)}${sinSitio(x) ? peores(x.semaforo) : ''}${lugares.length ? html`<div class="tb-capas">${que ? html`<span class="tb-nota">${que}:</span>` : ''}${lugares.map((d) => html`<button type="button" class="tb-capa" data-lista="${x.id}:${d.codigo}">${d.nombre} <b>${d.dice}</b></button>`)}</div>` : html`<p class="tb-falta">${x.hay || !x.motivo ? dondeDe(x, filas).vacio : `Sin dato: ${x.motivo}.`}</p>`}</section>`;
}

/** Un tema: en qué departamentos está cada número, qué significa, de qué se compone y sus capas. */
export function detalleTema(t, capas, ahora, filas = []) {
  const sinLuz = t.filas.some((f) => f.id === 'luz' && !seEspera(f)), nombra = (id) => id !== 'luz' || !sinLuz;
  const todos = [...t.numeros, ...t.despues], claves = [...new Set(todos.filter((x) => !x.elegido).map(claveDeCapa).filter(Boolean))];
  return html`<section class="tb-calculo">${cuerpoExplica(explicaTema(t, ahora))}</section><div class="tb-tema tb-tema-solo ${anchoDe(todos)}">${todos.map((x) => enDeptos(x, ahora, filas))}${t.mas.length ? html`<p class="tb-tema-mas">${t.mas.map(aparte(true))}</p>` : ''}</div>
    <h3>Qué significa</h3><div class="tb-que-es">${claves.map((c) => html`<section>${cuerpoExplica(textoDe(c))}</section>`)}</div>
    ${GRUPOS.map(([id, titulo]) => { const suyas = delGrupo(t.filas.filter((f) => nombra(f.id)), id); return suyas.length ? html`<h3>${titulo}</h3><ul class="tb-filas">${suyas.map((f) => filaDe(f, ahora))}</ul>` : ''; })}
    <h3>Dónde</h3><div class="tb-de-capas">${t.capas.filter(nombra).map((c) => deCapa(capas[c]))}</div>`;
}

/** Una nota no mide cuánto: con su tramo fijo tapaba a las camas, y Lima decía «2 notas» en vez de su 80 % de camas ocupadas. Va si no hay otra. */
const esNota = (x) => Number(x.capa.niveles === 'nota');
const peorCapa = (t, capas, codigo) => t.capas.filter((c) => !CAPAS[c].aparte).map((c) => ({ capa: capas[c], v: capas[c].deptos.get(codigo) })).filter((x) => x.v)
  .sort((a, b) => esNota(a) - esNota(b) || (b.v.rango ?? b.v.tramo) - (a.v.rango ?? a.v.tramo))[0];
function celda(t, capas, codigo) {
  const x = peorCapa(t, capas, codigo);
  if (!x) return html`<td class="tb-sin_dato">sin dato</td>`;
  if (noSeSabe(x.v)) return html`<td class="tb-sin_dato">sin dato</td>`;
  if (x.v.rango === undefined) return html`<td class="${x.v.aMedias ? 'tb-sin_dato' : `tb-m-t${x.v.tramo}`}">${x.capa.niveles === 'nota' ? x.v.dice : html`${x.capa.titulo} ${x.v.pocos ? x.v.dice : sinSubir(x.v.valor)}`}<span class="visually-hidden"> ${x.capa.unidad || ''}</span></td>`;
  return x.v.rango ? html`<td class="tb-r${x.v.rango}">${PALABRA[x.v.rango]}</td>` : html`<td>—</td>`;
}
/** Todos los departamentos con algún dato, en el mismo orden que «Lo más crítico»; al final, los que no tienen ninguno en alerta. */
function todosEnOrden(coinciden) {
  const con = ranking(coinciden), ya = new Set(con.map((x) => x.codigo));
  return [...con, ...[...coinciden.deptos].filter(([c]) => !ya.has(c)).map(([codigo, v]) => ({ codigo, ...v })).sort((a, b) => DEP_NAMES[a.codigo].localeCompare(DEP_NAMES[b.codigo], 'es'))];
}
/** Los departamentos por tema, los que más temas juntan primero. */
const porQueFalta = (coinciden) => enNinguno(coinciden).map((t) => `${CORTO[t]}: ${coinciden.porQue[t] || 'no llegó su fuente'}`).join('. ');
export const tablaLugares = (capas) => html`${enNinguno(capas.coinciden).length ? html`<p class="tb-falta">Sin dato en todo el país. ${porQueFalta(capas.coinciden)}.</p>` : ''}<p class="tb-nota" data-desde="2">El color es el del mapa: gris, normal; amarillo, ámbar y rojo, de menos a más. En «Enfermedades», ${(capas.dengue.unidad || CAPAS.dengue.unidad).replace(/^./, (l) => l.toLowerCase())}. Toque un departamento para ver sus provincias.</p>
  <table class="tb-tabla tb-cruce"><thead><tr><th scope="col">Departamento</th><th scope="col">Intensidad</th><th scope="col">Temas en alerta</th>${TEMAS.map((t) => html`<th scope="col">${t.titulo}</th>`)}</tr></thead>
  <tbody>${todosEnOrden(capas.coinciden).map((x) => html`<tr data-cae="${x.codigo}"><th scope="row"><button type="button" class="tb-link" data-lugar="${x.codigo}">${DEP_NAMES[x.codigo]}</button></th><td class="tb-de-5 tb-m-t${x.tramo}"><b>${x.valor}</b></td><td><b>${x.temas.length}</b></td>${TEMAS.map((t) => celda(t, capas, x.codigo))}</tr>`)}</tbody></table>`;

/** Un departamento: qué pasa en cada tema y en qué provincias. */
export function detalleLugar(codigo, capas) {
  const deTema = (t) => html`<section class="tb-de-capa"><h3>${t.titulo}</h3>${t.capas.map((c) => {
    const capa = capas[c], v = enLugar(capa, codigo), suyas = provinciasDe(capa, codigo).filter((p) => (p.rango ?? p.tramo) > 0);
    return html`<p>${v ? nivel(capa, v) : chip('sin_dato', 'Sin dato')} <strong>${capa.titulo}</strong> <span class="tb-linea">${v ? v.dice || 'Sin aviso' : capa.motivo}</span></p>${suyas.length ? html`<ul class="tb-provincias">${suyas.map((p) => html`<li>${nivel(capa, p)} ${p.nombre}</li>`)}</ul>` : ''}`;
  })}</section>`;
  const v = capas.coinciden.deptos.get(codigo);
  return html`${v ? html`<p><b>${v.dice}</b>${v.temas.length ? html`: ${v.temas.map((t) => CORTO[t]).join(', ')}` : ''}.</p>` : ''}<div class="tb-de-capas">${TEMAS.map(deTema)}</div>`;
}
