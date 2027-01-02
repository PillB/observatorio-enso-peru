// «Ruta de los alimentos»: la pantalla y sus vistas: cuánto calor hace en la chacra (chacra.js), cuánto más gasta un camión si su vía está cerrada (viaje.js), de dónde llega a Lima y cuánto cambió en el puesto (puesto.js). El documento llega revisado de datos.js; aquí se mueven las semanas y se cuenta la historia.
// Se abre con «Todo el camino» (todo.js): los cinco alimentos de la chacra al puesto.
// Qué se cuenta lo deciden origen-modelo.js y origen-historia.js; cómo se ve, origen-vistas.js y origen-tubos.js.
import { $, html } from '../../lib/dom.js';
import { revisaMapa } from '../publico/alimentos-documento.js';
import { pide } from '../publico/dengue-geo.js';
import { pintor } from '../redibujo.js';
import { diaLima, fechaCorta } from '../tiempo.js';
import { alimentos as losDeLaChacra, alMes, aQuieto as mesQuieto, conCalor, elegido as enLaChacra, enElOrigen as calorEnLaChacra, momento as mesDeLaChacra, pagina as paginaDeLaChacra, QUIETO as MES_DE_HOY } from './chacra.js';
import { elegido as enSuMesa, pagina as paginaDeLoBasico } from './basico.js';
import { prepara as preparaBasico } from './basico-modelo.js';
import { mapa as mapaDeLoBasico } from './basico-vistas.js';
import { prepara as preparaChacra } from './chacra-modelo.js';
import { mapa as mapaDeLaChacra } from './chacra-vistas.js';
import { trae, vigila } from './datos.js';
import { alTocar as alTocarDura, aQuieto as duraQuieta, pagina as paginaDeLoQueDura, QUIETO as LO_QUE_SE_ESPERA } from './dura.js';
import { prepara as preparaDura } from './dura-modelo.js';
import { alTocarCaja, pagina as paginaDeLoQueArrastra } from './arrastre.js';
import { prepara as preparaArrastre } from './arrastre-modelo.js';
import { pagina as paginaDeLoQueVuelve, prepara as preparaVuelta } from './vuelta.js';
import { alLugar as alLugarDelCaso, alTocar as alTocarCaso, aQuieto as casoQuieto, elegido as enLosProximos, pagina as paginaDeLosProximos, QUIETO as CASO_AL_ABRIR } from './casos.js';
import { prepara as preparaProximos } from './casos-modelo.js';
import { alTocar as alTocarAnos, aQuieto as anosQuietos, elegido as enLosAnos, pagina as paginaDeLaLluvia, pestana as conLluvia, QUIETO as ANOS_ENTEROS } from './lluvia.js';
import { prepara as preparaLluvia } from './lluvia-modelo.js';
import { pasos } from './origen-historia.js';
import { enPlano, mapa } from './origen-mapa.js';
import { vigente } from './alza.js';
import { aviso, cierres, cortadas, GRAVE, vencido } from './origen-caminos.js';
import { cien, enFrase, loUsual, pregunta, rango, titular } from './origen-dice.js';
import { caso, corte, entre, falto, mayores, primera, salto, tomas, tope, VENTANAS } from './origen-modelo.js';
import { alimentos as losDelViaje, alTocar as alTocarLlave, aQuieto as llavesQuietas, elegido as enElViaje, pagina as paginaDelViaje, QUIETO as LLAVES_DE_HOY, salidas } from './viaje.js';
import { elQueMas, prepara as preparaViaje } from './viaje-modelo.js';
import { semanaDe, tiempo } from './origen-semanas.js';
import { aQuieto, momento as visita, MUEVE as MUEVE_VISITA, pagina as paginaDelPuesto, QUIETO as HOY_EN_EL_PUESTO } from './puesto.js';
import { prepara as preparaPuesto } from './puesto-modelo.js';
import { cuandoMenos } from './menos.js';
import { cuandoCaro } from './caras.js';
import { canal, suCanal } from './canal.js';
import { elegido as enSuLugar, pagina as paginaDeLosSustitutos } from './sustitutos.js';
import { prepara as preparaSustitutos } from './sustitutos-modelo.js';
import { alCuadro, alTocar as alTocarPaseo, aQuieto as paseoQuieto, pagina as paginaDeTodo, QUIETO as PASEO_EN_HOY } from './todo.js';
import { prepara as preparaTodo } from './todo-modelo.js';
import { bajando, cifraEn, echados, guia } from './origen-tubos.js';
import { avisoDe, clave, contado, despues, dicho, filas, fuente, llegada, losCortes, mientras, semanas as porSemanas, SENAL, sueltos, tabla, tubos } from './origen-vistas.js';

/** Desde aquí, como en el resto del tablero, caben el mapa, las filas y los tubos uno al lado del otro. */
const ANCHA = '(min-width: 1100px)', QUIETO = '(prefers-reduced-motion: reduce)';
/** Cuánto dura una semana al moverse y cuánto, a lo más, un tramo de la historia: nada se mueve más de cinco segundos seguidos (efectos.md, regla 2). */
const PASO = 420, TRAMO = 4600;
/** Cuánto mide el tronco lleno: en una pantalla baja, lo que deja ver todo sin desplazarse; en una más alta, crece. */
const GRUESO = 124, CRECE = 0.25, BAJA = 768, EN_TELEFONO = 0.78, TOPE = 170;
/** Lo que separa al tronco de lo que va debajo. */
const AIRE = 24, DIA = 864e5;

// --- Lo de un alimento que no cambia con la semana ------------------------------------------------------------------------

/** De lo que llegó no hay noticia y de lo que puede no llegar, sí: entonces las vías cortadas mandan en la pantalla. */
const sinNoticia = (c) => ['igual', 'otro-origen'].includes(caso(c));
/** El lugar que se mira al abrir: el que tiene la vía cortada, si eso es lo que manda; si no, el que más dejó de mandar. */
function primerLugar(o, cortes) {
  const c = corte(o, [], o.semanas.length - 1, VENTANAS[0]), deLaVia = sinNoticia(c) && cortes?.parte >= GRAVE ? cortes.origenes[0].lugar.slice(0, 2) : '';
  if (o.departamentos.some((d) => d.lugar === deLaVia)) return deLaVia;
  return falto(c) ? c.bajaron[0].lugar : '';
}
/** Un pronóstico sale solo si ganó su prueba: lo dice el documento, y documento.js lo revisa. Si la fuente calla, el último sigue mientras hable de días que
 *  no han pasado, y dice de cuándo son sus precios (``viejo``); con sus semanas ya pasadas no es «lo que viene». */
function suPronostico({ pronosticos }, nodo, ahora) {
  const p = pronosticos.find((x) => x.nodo === nodo.id && x.publicable && x.semanas.at(-1).fecha > diaLima(ahora));
  return p ? { ...p, viejo: vencido({ fecha: p.corte }, nodo.maxDias, ahora) } : null;
}
/** Sus caminos y lo que tienen cortado. De un reporte vencido queda lo último que dijo, sin alarma y con su fecha: que desaparezca se lee como que se arregló. */
function susVias({ caminos, nodos }, { nodo: abasto, departamentos }, ahora) {
  const camino = caminos.find((x) => x.nodo === abasto) ?? null, { fuente = null, maxDias } = nodos.find((n) => n.id === 'vias') ?? {}, viejo = vencido(camino, maxDias, ahora), x = cortadas(camino, departamentos);
  return { camino, cortes: viejo ? null : x, vencidos: viejo ? x : null, vias: fuente };
}
export function prepara(doc, origen, ahora = Date.now()) {
  const id = origen.nodo.replace(/^abasto-/, ''), de = (x) => doc.nodos.find((n) => n.id === x), nodo = de(origen.nodo), vias = susVias(doc, origen, ahora), precio = de(`precio-${id}`);
  const sinMedida = (e) => ['sin-dato', 'cuenta'].includes(e.evidencia) && [origen.nodo, `precio-${id}`].includes(e.a) && e.de !== origen.nodo;
  return { id, origen, ...vias, nodo, nombre: nodo.nombre.split(' ')[0], diario: de(`consumo-${id}`)?.visitas?.mayor, pasado: vencido(nodo.hoy, nodo.maxDias, ahora), hace: Math.floor((ahora - Date.parse(`${nodo.hoy.fecha}T05:00:00Z`)) / DIA), precio, primero: primerLugar(origen, vias.cortes), abierta: '', lista: tomas(origen),
    enlaces: doc.enlaces.filter(sinMedida).map((e) => ({ ...e, nodo: doc.nodos.find((n) => n.id === e.de) })), pronostico: suPronostico(doc, precio, ahora) };
}
const actual = (e) => e.son.find((a) => a.id === e.alimento);
const corteDe = (a, i, n) => corte(a.origen, a.lista, i, n);
const ultima = (a) => a.origen.semanas.length - 1;
/** Las compuertas son del último reporte: mirando octubre, o contando noviembre, no van. */
const esHoy = (e) => e.i === ultima(actual(e)) && e.meta === null && (e.paso < 0 || Boolean(e.pasos[e.paso].hoy));
/** La cuenta de la semana que se mira y, si es la última, con las vías que hoy están cortadas. */
function vista(e) {
  const a = actual(e), c = corteDe(a, e.i, e.n);
  const x = a.cortes ?? a.vencidos;
  if (!x || !esHoy(e)) return c;
  const pone = (l) => { const van = cierres(a.camino, l); return l.map((y, k) => ({ ...y, cerrada: van[k] })); };
  return { ...c, tomas: pone(c.tomas), deptos: pone(c.deptos), cortes: [...new Set(x.cierres.map((y) => y.lugar))] };
}

// --- La página ------------------------------------------------------------------------------------------------------------

const esGrave = (a) => a.cortes?.parte >= GRAVE;
/** Lo que se sale de lo ordinario resalta; lo demás queda tenue, para que −5 % no grite igual que −14 %. */
const suCambio = (c) => (['falta', 'sobra'].includes(caso(c)) ? html`<small class="cad-fuera">llegó ${cien(c.cambio)}<span class="visually-hidden">, fuera de lo ordinario</span></small>` : html`<small>llegó ${cien(c.cambio)}</small>`);
const pestana = (e) => (a) => html`<button type="button" data-alimento="${a.id}" aria-pressed="${String(a.id === e.alimento)}">${a.nombre} ${suCambio(corteDe(a, ultima(a), e.n))}${esGrave(a) && e.vista !== 'sustitutos' ? html`${SENAL}<span class="visually-hidden"> Con una vía cortada</span>` : ''}</button>`;
const VENTANA = { 4: 'Cuatro semanas', 1: 'Una semana' };
const VISTA = { todo: 'Todo el camino', chacra: 'En la chacra', viaje: 'En el camino', origen: 'De dónde llega', puesto: 'Del mayorista al puesto', basico: 'Comer lo básico', nino: 'El Niño en ' };
/** Las partes del camino que este documento trae, en su orden. Con una sola no se ofrece escoger. */
const suyas = (e) => Object.keys(VISTA).filter((v) => v === 'origen' || e[v] || (v === 'chacra' && e.lluvia));
/** Las de «En la chacra»: arriba hay un solo botón, y adentro se pasa de una a otra. */
const CAMPO = { chacra: 'Calor', proximos: 'Próximos meses', lluvia: 'Lluvia' };
const suyo = (otras, v, id) => otras[v]?.l.find((f) => f.id === id);
/** Con cuál se abre un alimento: con la lluvia si la trae, salvo que hoy tenga más calor del que le conviene. */
export function enElCampo(otras, id, hoy = diaLima(Date.now())) {
  const calor = suyo(otras, 'chacra', id);
  return suyo(otras, 'lluvia', id) && !(calor && conCalor(calor, hoy)) ? 'lluvia' : 'chacra';
}
/** Al pasar a otro alimento, los próximos meses siguen siendo los próximos meses. */
const elMismoCampo = (e, id) => (e.vista === 'proximos' && suyo(e, 'proximos', id) ? 'proximos' : enElCampo(e, id));
function clima(e) {
  const trae = Object.entries(CAMPO).filter(([v]) => suyo(e, v, e.alimento));
  return trae.length > 1 ? html`<div class="tb-periodo" role="group" aria-label="Qué se mira">${trae.map(([v, dice]) => html`<button type="button" data-clima="${v}" aria-pressed="${String(v === e.vista)}">${dice}</button>`)}</div>` : '';
}
/** Lo de «De dónde llega»: lo que llega y, si falta mucho, qué se come en su lugar. */
const dentroDe = (v) => (v in CAMPO ? 'chacra' : ({ sustitutos: 'origen', arrastre: 'nino', vuelta: 'nino' })[v] ?? v);
/** Las partes de «El Niño en 2027»: cuánto dura y a qué siembras alcanza, lo que arrastra hasta la gente, y cuánto tardó en volver cada cosa otras veces. */
const PARTES = [['nino', 'Siembras y cosechas'], ['arrastre', 'Del mar a la gente'], ['vuelta', 'Cuánto tarda en volver']], SUS_PARTES = ['arrastre', 'vuelta'];
const susPartes = (e) => (e.arrastre || e.vuelta ? html`<div class="tb-periodo" role="group" aria-label="Qué se mira">${PARTES.filter(([v]) => e[v]).map(([v, dice]) => html`<button type="button" data-vista="${v}" aria-pressed="${String(v === e.vista)}">${dice}</button>`)}</div>` : '');
const enOtro = (e) => (suyo(e, 'sustitutos', e.alimento) ? html`<div class="tb-periodo" role="group" aria-label="Qué se mira">${[['origen', 'Lo que llega'], ['sustitutos', `En lugar de la ${actual(e).nombre.toLowerCase()}`]].map(([v, dice]) => html`<button type="button" data-vista="${v}" aria-pressed="${String(v === e.vista)}">${dice}</button>`)}</div>` : '');
/** Los alimentos de las dos, cada uno una vez. */
const losDelCampo = (e) => losDeLaChacra(e, diaLima(Date.now()), (e.lluvia?.l ?? []).filter((f) => !suyo(e, 'chacra', f.id)).map(conLluvia(e)));
const vistas = (e) => (suyas(e).length > 1 ? html`<div class="tb-periodo" role="group" aria-label="Qué parte del camino">${suyas(e).map((v) => html`<button type="button" data-vista="${v}" aria-pressed="${String(v === dentroDe(e.vista))}">${VISTA[v]}${siEs(v === 'nino', () => e.nino.ano)}</button>`)}</div>` : '');
const losQueLlegan = (e) => html`${vistas(e)}<div class="tb-periodo" role="group" aria-label="Alimento">${e.son.map(pestana(e))}</div>${enOtro(e)}`;
const mandos = (e) => html`<div class="cad-mandos">${losQueLlegan(e)}<div class="tb-periodo" role="group" aria-label="Cuántas semanas se juntan">${VENTANAS.map((n) => html`<button type="button" data-ventana="${n}" aria-pressed="${String(n === e.n)}">${VENTANA[n]}</button>`)}</div></div>`;

/** El total de Lima o el lugar elegido, con sus 26 semanas. */
export function mirado(a, e) {
  const x = [...a.lista, ...a.origen.departamentos].find((y) => y.lugar === e.puesta);
  if (x) return x;
  const en = new Map(a.nodo.serie), usual = (i) => a.origen.departamentos.reduce((s, d) => (d.usual[i] === null ? s : (s ?? 0) + d.usual[i]), null);
  return { lugar: '', nombre: 'Todo lo que entra a Lima', serie: a.origen.semanas.map((f) => en.get(f) ?? null), usual: a.origen.semanas.map((_, i) => usual(i)), atras: a.origen.atras };
}

const boton = (que, texto, { clase = '', nombre = '', apagado = false } = {}) => html`<button type="button" class="tb-btn${clase}" data-mueve="${que}" ${nombre ? html`aria-label="${nombre}"` : ''} ${apagado ? html`aria-disabled="true"` : ''}>${texto}</button>`;
const PRIMERO = { clase: ' tb-btn-1' }, FLECHA = { clase: ' cad-flecha' };
function botones(e, a) {
  const semanas = html`${boton('-1', '‹', { ...FLECHA, nombre: 'Semana anterior', apagado: e.i <= primera(e.n) })}${boton('1', '›', { ...FLECHA, nombre: 'Semana siguiente', apagado: e.i === ultima(a) })}`;
  if (e.paso < 0) return html`${e.pasos.length ? boton('historia', '▶ Ver cómo pasó', PRIMERO) : ''}${semanas}`;
  return html`${boton('atras', '‹ Atrás', { apagado: e.paso === 0 })}${e.paso === e.pasos.length - 1 ? boton('fin', 'Terminar', PRIMERO) : boton('sigue', 'Siguiente ›', PRIMERO)}${e.paso === e.pasos.length - 1 ? '' : boton('fin', 'Salir')}`;
}
const CLAVE = [['hay', 'llegó'], ['falta', 'suele llegar y no llegó'], ['demas', 'llegó de más']];
const suPregunta = (a, n) => pregunta(a.nombre, corteDe(a, ultima(a), n), a.precio);
/** Arriba va la respuesta o, si se está contando, el paso. */
export function arriba(e, a, c) {
  if (e.paso >= 0) return contado(e.pasos[e.paso], e.paso, e.pasos.length, suPregunta(a, e.n));
  const alFinal = e.i === ultima(a);
  return html`${dicho(c, a, suPregunta(a, e.n), a.origen.semanas[e.i], alFinal)}${alFinal ? despues(a) : ''}`;
}
/** La noticia de hoy en voz alta: la vía cerrada y el salto del precio. Sin esto, quien no ve la pantalla oía las toneladas de la semana y nada más. */
export function noticia(a, c, fecha) {
  const x = a.cortes ?? a.vencidos, [grande, cifra] = titular(c, a.precio, fecha, true);
  return [x?.parte >= GRAVE ? `${aviso(x, a.nombre, a.cortes ? '' : a.nodo.hoy.fecha).titulo} ` : '', salto(a.precio) ? `${grande}: ${cifra}. ` : ''].join('');
}
/** Lo que oye quien no ve la pantalla: cambia al llegar, no en cada semana del camino. */
function alOido(e, a, c) {
  if (e.meta !== null) return e.oido;
  const fecha = a.origen.semanas[e.i], alFinal = e.i === ultima(a);
  e.oido = e.paso >= 0 ? `${e.pasos[e.paso].titulo}. ${e.pasos[e.paso].texto}` : `${alFinal ? noticia(a, c, fecha) : ''}${semanaDe(a.origen.semanas, e.i, e.n)}: ${enFrase(c, a.precio, fecha, alFinal)}`;
  return e.oido;
}
/** Del aviso al diésel de dar la vuelta, si se sabe cuánto es. */
const alViaje = (e, a) => (e.viaje?.l.some((f) => f.id === a.id && f.origenes.length) ? html`<button type="button" class="cad-ver" data-vista="viaje">Ver cuánto más gasta un camión</button>` : '');
/** Del precio que subió de golpe a lo que pasó con otras verduras, mientras el aviso valga. */
const suAlza = (e, a) => (e.puesto?.l.some((x) => x.id === a.id) ? vigente(e.alzas, a.id, diaLima(Date.now())) : null);
const alAlza = (e, a) => (e.i === ultima(a) && suAlza(e, a) ? html`<button type="button" class="cad-ver cad-al-alza" data-alza="${a.id}">Qué pasó con otras verduras que subieron así</button>` : '');
/** El aviso de las vías, si pesan: el de hoy o, con el reporte vencido, lo último que dijo. */
function suAviso(e, a) {
  const x = a.cortes ?? a.vencidos;
  return x?.parte >= GRAVE && e.paso < 0 ? avisoDe(a, sinNoticia(corteDe(a, ultima(a), e.n)), { mas: alViaje(e, a), bloqueos: e.bloqueos }) : '';
}
/** Lo que suele pasar cuando llega menos. Solo mirando hoy: al volver atrás, «sigue corto» sería el de otra semana. */
const siLlegaMenos = (e, a) => cuandoMenos(e.menos, a.id, [4, 1].map((n) => corteDe(a, ultima(a), n).cambio));
/** Lo que pasó otras veces, con otros alimentos: al final, una cosa al lado de la otra. */
function alPie(e, a) {
  const van = e.i === ultima(a) ? [cuandoCaro(e.caras, a.id, diaLima(Date.now())), siLlegaMenos(e, a)].filter(String) : [];
  return van.length ? html`<div class="cad-otras">${van}</div>` : '';
}
const enPapel = (hoy = diaLima(Date.now())) => `${fechaCorta(hoy)} de ${hoy.slice(0, 4)}`;
/** Un pedazo de la página que solo va si hay con qué. */
const siEs = (hay, dibuja) => (hay ? dibuja() : '');
const papel = (a) => html`<h1 class="cad-papel">Ruta de los alimentos: ${a.nombre.includes('Niño') ? a.nombre : a.nombre.toLowerCase()} <small>Impreso el ${enPapel()}</small></h1>`;
/** Los píxeles de las filas del puesto: en una pantalla ancha caben enteras, con la noticia arriba y las líneas abajo, que miden ``RESTO`` letras, y algo más si al lado de las
 *  líneas va un alza de golpe. */
const RESTO = 33.5, CON_ALZA = 4;
function medidas(e) {
  const letra = laLetra(), alto = innerHeight - (RESTO + (suAlza(e, actual(e)) ? CON_ALZA : 0)) * letra;
  return ancha() ? { cabe: Math.max(18 * letra, alto), fila: Math.round(2.8 * letra), grueso: Math.max(7 * letra, alto / 3) } : { cabe: 420, fila: 52, grueso: 84 };
}
/** El dibujo del viaje: en una pantalla ancha, lo que queda entre la noticia y la barra del kilo, que miden ``RESTO_DEL_VIAJE`` letras. ``aire``: dos renglones sobre cada tubo. Con la
 *  letra al doble, en un teléfono los letreros del dibujo crecen solo hasta donde caben: lo mismo está en las frases y en la tabla. */
const RESTO_DEL_VIAJE = 24.5, CABE = 0.06;
function delViaje({ caja }) {
  const letra = Math.min(laLetra(), caja.clientWidth * CABE), aire = 2.5 * letra;
  return { alto: ancha() ? Math.max(20 * letra, Math.min(42 * letra, innerHeight - RESTO_DEL_VIAJE * letra)) : 3 * aire + 170, aire, ancha: ancha() };
}
/** La lluvia: en una pantalla ancha los años se reparten lo que queda entre la noticia y el pie, que miden ``RESTO_DE_LA_LLUVIA`` letras. */
const RESTO_DE_LA_LLUVIA = 26;
function deLaLluvia(e) {
  const letra = laLetra(), cuantos = enLosAnos(e).filas.length;
  return { letra: 0.85 * letra, alto: ancha() ? Math.max(4.4 * letra, Math.min(8 * letra, (innerHeight - RESTO_DE_LA_LLUVIA * letra) / cuantos)) : 5.5 * letra };
}
const enLaLluvia = (e) => html`<div class="cad-mandos">${vistas(e)}${losDelCampo(e)}${clima(e)}</div>${paginaDeLaLluvia(e, { ...deLaLluvia(e), quieto: sinMover(), canal: canal(suCanal(e.riego, enLosAnos(e).id, diaLima(Date.now()))) })}${papel(enLosAnos(e))}`;
/** Los próximos meses: los tubos se reparten lo que queda entre la respuesta y la clave, que miden ``RESTO_DE_LOS_PROXIMOS`` letras. */
const RESTO_DE_LOS_PROXIMOS = 35;
function deLosProximos() {
  const letra = laLetra();
  return { alto: ancha() ? Math.max(16 * letra, Math.min(34 * letra, innerHeight - RESTO_DE_LOS_PROXIMOS * letra)) : 26 * letra, aire: (ancha() ? 1.7 : 3) * letra, letra, ancha: ancha() };
}
const enLosMeses = (e) => html`<div class="cad-mandos">${vistas(e)}${losDelCampo(e)}${clima(e)}</div>${paginaDeLosProximos(e, deLosProximos())}${papel(enLosProximos(e))}`;
/** Todo el camino: las cinco filas se reparten lo que queda entre la noticia y las semanas, que miden ``RESTO_DE_TODO`` letras. */
const RESTO_DE_TODO = 34.4;
/** Desde aquí caben dos renglones bajo la cifra, y la fila es más alta (``@container`` en cadenas.css). */
const MEDIANA = 46;
const deTodo = () => { const letra = laLetra(); return ancha() ? Math.max(4.2 * letra, Math.min(7.5 * letra, (innerHeight - RESTO_DE_TODO * letra) / 5)) : (innerWidth < MEDIANA * letra ? 4.6 : 6) * letra; };
const enTodo = (e) => html`<div class="cad-mandos">${vistas(e)}</div>${paginaDeTodo(e, { alto: deTodo(), quieto: sinMover() })}${papel({ nombre: 'los cinco' })}`;
/** En lugar de la papa: los dos tubos se quedan con lo que dejan la noticia y las frases, que miden ``RESTO_DE_LOS_SUSTITUTOS`` letras. */
const RESTO_DE_LOS_SUSTITUTOS = 30;
function deLosSustitutos() {
  const letra = laLetra();
  return { letra, quieto: sinMover(), alto: ancha() ? Math.max(13 * letra, Math.min(24 * letra, innerHeight - RESTO_DE_LOS_SUSTITUTOS * letra)) : 15 * letra };
}
const enLosSustitutos = (e) => html`<div class="cad-mandos">${losQueLlegan(e)}</div>${paginaDeLosSustitutos(e, deLosSustitutos())}${papel(enSuLugar(e).suya)}`;
/** Lo básico: los renglones se reparten lo que queda entre la respuesta y el pie, que miden ``RESTO_DE_LO_BASICO`` letras. */
const RESTO_DE_LO_BASICO = 20.8;
const deLoBasico = () => { const letra = laLetra(); return { letra, alto: (ancha() ? 17 : 13) * letra, quieto: sinMover() }; };
const enLaMesa = (e) => html`<div class="cad-mandos">${vistas(e)}</div>${paginaDeLoBasico(e, deLoBasico())}${papel({ nombre: 'comer lo básico' })}`;
/** En una pantalla más alta que la de una portátil, lo que sobra es para los tubos. */
const sobra = () => (ancha() ? Math.min(360, Math.max(0, innerHeight - BAJA)) : 0);
/** Con la letra a más de una vez y media, los letreros del dibujo van cortos, como en un teléfono. */
const GRANDE = 24;
/** Lo que mide un mes, en puntos: la pantalla sin los bordes ni la columna de los nombres, entre doce. Dice si un letrero cabe en su casilla. */
const BORDES = 3.7, QUIEN = 15.5;
/** Desde qué ancho de mes, en letras, llevan palabras las casillas: con menos, el segundo renglón de alto sobra. */
const CON_LETRERO = 4.6;
const suMes = () => (innerWidth - (BORDES + (ancha() ? QUIEN : 0)) * laLetra()) / 12;
const deLoQueDura = () => { const letra = laLetra() * 0.8; return { letra, mes: suMes(), ancha: ancha(), corta: !ancha() || laLetra() > GRANDE, alto: (ancha() ? 3.2 : 5) * laLetra() + sobra() * 0.3, tubos: (ancha() ? 6 : 6.5) * laLetra() + sobra() * 0.5, fila: 1.1 * laLetra(), doble: (ancha() || suMes() > CON_LETRERO * laLetra() ? 2 : 1.1) * laLetra(), quieto: sinMover() }; };
const enLoQueDura = (e) => html`<div class="cad-mandos">${vistas(e)}${susPartes(e)}</div>${paginaDeLoQueDura(e, deLoQueDura())}${papel({ nombre: `El Niño en ${e.nino.ano}` })}`;
/** La cadena va echada, hacia la derecha, mientras en cada caja quepan sus cifras: con la letra muy grande va de pie, como en un teléfono. */
const ECHADA = 64;
const deLoQueArrastra = () => { const letra = laLetra(); return { letra, ancha: ancha() && innerWidth >= ECHADA * letra, sobra: sobra() * 0.6, quieto: sinMover() }; };
const enLoQueArrastra = (e) => html`<div class="cad-mandos">${vistas(e)}${susPartes(e)}</div>${paginaDeLoQueArrastra(e, deLoQueArrastra())}${papel({ nombre: `El Niño en ${e.nino.ano}` })}`;
const enLoQueVuelve = (e) => html`<div class="cad-mandos">${vistas(e)}${susPartes(e)}</div>${paginaDeLoQueVuelve(e, deLoQueArrastra())}${papel({ nombre: `El Niño en ${e.nino.ano}` })}`;
const enLaChacraHoy = (e) => html`<div class="cad-mandos">${vistas(e)}${losDelCampo(e)}${clima(e)}</div>${paginaDeLaChacra(e, { quieto: sinMover() })}${papel(enLaChacra(e))}`;
const enElCamino = (e) => html`<div class="cad-mandos">${vistas(e)}${losDelViaje(e)}${salidas(e)}</div>${paginaDelViaje(e, { ...delViaje(e), quieto: sinMover() })}${papel(enElViaje(e))}`;
const enElPuesto = (e) => html`<div class="cad-mandos">${vistas(e)}</div>${paginaDelPuesto(e, { ...medidas(e), quieto: sinMover() })}${papel(actual(e))}`;
export function pagina(e) {
  const a = actual(e), c = vista(e), semanas = a.origen.semanas, x = a.cortes ?? a.vencidos;
  return html`${mandos(e)}${suAviso(e, a)}
  <section class="tb-panel cad-panel${e.paso < 0 ? '' : ' cad-contando'}"><div class="cad-dice"><p class="cad-semana" data-desde="1">${semanaDe(semanas, e.i, e.n)}${siEs(a.pasado, () => html` <span class="cad-hace">hace ${a.hace} días</span>`)}</p>${arriba(e, a, c)}</div><p class="visually-hidden" role="status" data-desde="1">${alOido(e, a, c)}</p>
    <div class="cad-maquina${siEs(a.vencidos, () => ' cad-vencida')}"><div class="cad-mapa" data-aparte></div>${filas(c, e.puesta)}<div class="cad-tubos" data-aparte></div><div class="cad-lima">${llegada(c, a.precio, semanas[e.i], alAlza(e, a))}</div></div>
    <p class="cad-clave" data-desde="1">${CLAVE.map(([id, dice]) => html`<span><i class="cad-c-${id}"></i>${dice}</span>`)}${siEs(c.cortes, () => clave(x))}<span class="cad-toque" data-desde="2">Toque un lugar para ver sus semanas; otra vez, para abrirlo por provincias.</span></p>
    ${tiempo(mirado(a, e), a, { i: e.i, n: e.n, desde: primera(e.n), botones: botones(e, a) })}
    ${e.i === ultima(a) ? mientras(a.enlaces, null, calorEnLaChacra(e, diaLima(Date.now()))) : mientras(a.enlaces, semanas[e.i])}${alPie(e, a)}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(c)}${siEs(!salto(a.precio), () => sueltos(a.nodo))}${siEs(x, () => losCortes(x, a.vias))}
    <p data-desde="3">${loUsual(a.nodo, a.precio)} El lugar es desde donde se despachó la carga. «Lo ordinario» es hasta donde se aparta de lo usual en épocas tranquilas: 8 de cada 10 semanas quedan ahí dentro. El precio es el de la última semana que se mira.${siEs(a.pronostico, () => ` ${rango()}`)}</p>${porSemanas(mirado(a, e), a)}</details>
  <p class="tb-nota" data-desde="1">${fuente(a.nodo)}. Semanas de lunes a domingo, hasta el ${semanaDe(semanas, ultima(a), 1).split('–').at(-1)}.</p>${papel(a)}`;
}

// --- Los tubos: se dibujan después de que la página puso las filas ---------------------------------------------------------

const ancha = () => matchMedia(ANCHA).matches;
/** El mapa, la lista, los tubos y Lima caben de costado en 68 letras. Con la letra más grande, «De dónde llega» va como en un teléfono: el precio quedaba fuera de la pantalla. */
const DE_COSTADO = 68;
const echada = (e) => ancha() && (e.vista !== 'origen' || innerWidth >= DE_COSTADO * laLetra());
/** Lo que decide cómo se arma una vista: si la pantalla es ancha, el tamaño de la letra y si la cadena cabe echada. */
const suForma = () => `${ancha()} ${laLetra()} ${deLoQueArrastra().ancha}`;
const laLetra = () => parseFloat(getComputedStyle(document.documentElement).fontSize);
/** Con la letra al doble, en un teléfono entran menos de 17 letras: las filas del puesto van en una sola columna. */
const ANGOSTA = 17;
function ponAncho(e) {
  const { caja } = e;
  e.forma = suForma();
  caja.toggleAttribute('data-ancha', echada(e));
  caja.toggleAttribute('data-angosta', caja.clientWidth < ANGOSTA * laLetra());
}
/** Del punto de cada lugar en el mapa a su fila, en los píxeles de los tubos. */
function guias(e, c, marco, en) {
  const pais = $('.cad-pais', e.caja)?.getBoundingClientRect(), izquierda = $('.cad-tomas', e.caja).getBoundingClientRect().left - marco.left - 2;
  if (!pais?.width) return [];
  const z = Math.min(pais.width / e.pais.width, pais.height / e.pais.height), x0 = pais.left + (pais.width - z * e.pais.width) / 2 - marco.left, y0 = pais.top + (pais.height - z * e.pais.height) / 2 - marco.top;
  const punto = (x) => { const [px, py] = enPlano(e.pais.lonLat, x); return [x0 + z * px, y0 + z * py]; };
  return c.tomas.flatMap((x, k) => (x.lat === undefined || x.resto ? [] : [guia(punto(x), [izquierda, en[k]])]));
}
function ponTubos(e, c) {
  const a = actual(e), lugar = $('.cad-tubos', e.caja), maquina = $('.cad-maquina', e.caja), marco = lugar.getBoundingClientRect(), deCostado = echada(e);
  const en = [...e.caja.querySelectorAll('.cad-toma')].map((x) => { const r = x.getBoundingClientRect(); return r.top + r.height / 2 - marco.top; });
  const medidas = { ancho: Math.round(marco.width), alto: Math.round(marco.height), en, k: e.k };
  const d = deCostado ? echados(c, { ...medidas, boca: marco.width * 0.56 }) : bajando(c, { ...medidas, baja: 34 });
  if (e.pais) $('.cad-mapa', e.caja).innerHTML = String(mapa(e.pais, c.tomas, Math.max(...a.altas), e.puesta, c.cortes));
  lugar.innerHTML = String(tubos(d, c.tomas, e.puesta, deCostado && e.pais ? guias(e, c, marco, en) : []));
  for (const [que, v] of Object.entries(d.entra ?? {})) maquina.style.setProperty(`--${que}`, `${Math.round(v)}px`);
  maquina.dataset.cifra = d.entra ? cifraEn(d.entra['tronco-alto']) : '';
}
const grueso = (e) => (echada(e) ? GRUESO + Math.max(0, innerHeight - BAJA) * CRECE : Math.min(TOPE, $('.cad-tubos', e.caja).clientWidth * EN_TELEFONO));
/** La escala es una por alimento y no cambia con la semana. Cada fila reserva el sitio de su tubo más ancho. */
function escala(e) {
  const a = actual(e), semanas = a.origen.semanas.length;
  a.altas = mayores(a.lista, semanas, e.n);
  e.k = grueso(e) / tope(a.lista, semanas, e.n);
  e.caja.style.setProperty('--desde', primera(e.n));
  $('.cad-maquina', e.caja).style.setProperty('min-height', echada(e) ? `${grueso(e) + AIRE}px` : '');
  e.caja.querySelectorAll('.cad-toma').forEach((x, i) => x.style.setProperty('min-height', `${Math.round(a.altas[i] * e.k + 4)}px`));
}
const PAGINA = { todo: enTodo, chacra: enLaChacraHoy, proximos: enLosMeses, lluvia: enLaLluvia, viaje: enElCamino, origen: pagina, sustitutos: enLosSustitutos, puesto: enElPuesto, basico: enLaMesa, nino: enLoQueDura, arrastre: enLoQueArrastra, vuelta: enLoQueVuelve };
/** Lo que va después de escribir la página, porque mide o porque lo llena otro. */
const DESPUES = {
  todo: ({ caja }) => { // la política de la página no deja escribir estilos en el documento
    caja.querySelectorAll('[data-cuadros]').forEach((x) => x.style.setProperty('--cuadros', x.dataset.cuadros));
    caja.querySelectorAll('[data-sitio-de]').forEach((x) => { x.style.gridColumn = x.dataset.sitioDe; });
    caja.querySelectorAll('.tod-quien').forEach((x) => { x.style.margin = x.dataset.lado === 'der' ? `0 ${x.dataset.en}% 0 0` : `0 0 0 ${x.dataset.en}%`; });
  },
  origen: (e) => { escala(e); ponTubos(e, vista(e)); },
  chacra: (e) => { if (e.pais) { const v = mesDeLaChacra(e, diaLima(Date.now())); $('.cha-mapa', e.caja).innerHTML = String(mapaDeLaChacra(e.pais, v.m, v.puesto)); } },
  lluvia: () => {},
  proximos: () => {},
  sustitutos: () => {},
  puesto: () => {},
  viaje: () => {},
  nino: () => {},
  vuelta: () => {},
  arrastre: ({ caja }) => { const x = $('.arr-maquina', caja); x.style.setProperty('--alto', `${x.dataset.alto}px`); },
  basico: (e) => {
    const lista = $('.bas-lista', e.caja), letra = laLetra();
    for (const c of ['ya', 'va']) lista.style.setProperty(`--${c}`, `${lista.dataset[c]}fr`);
    lista.style.setProperty('--renglon', ancha() ? `${Math.max(24, Math.min(2.4 * letra, (innerHeight - RESTO_DE_LO_BASICO * letra) / e.basico.l.length))}px` : '');
    if (e.pais) $('.bas-mapa', e.caja).innerHTML = String(mapaDeLoBasico(e.pais, e.basico, enSuMesa(e).id));
  },
};
/** Las vistas que pueden no estar. Si su parte del documento viene con una forma que no se sabe dibujar, se va solo esa, y las demás se abren igual. */
const SUELTAS = ['nino', 'arrastre', 'vuelta', 'basico'];
const seFue = (vista, x) => { console.warn(`Ruta de los alimentos: va sin «${vista}». ${x.message}`); return null; };
function suPagina(e) {
  try { return String(PAGINA[e.vista](e)); } catch (x) {
    if (!SUELTAS.includes(e.vista)) throw x;
    const quedan = { ...e, [e.vista]: seFue(e.vista, x) };
    Object.assign(e, quedan, sinSuMitad(quedan), { vista: laQueHay(e.vista, { ...quedan, ...sinSuMitad(quedan) }, e.alimento) });
    return suPagina(e);
  }
}
function pinta(e) {
  const escrita = suPagina(e); // puede cambiar de vista, y el ancho va con la que queda
  ponAncho(e);
  e.pintor.pinta(escrita);
  DESPUES[e.vista](e);
}

// --- Las semanas ----------------------------------------------------------------------------------------------------------

const sinMover = () => matchMedia(QUIETO).matches || document.documentElement.dataset.quieto === 'si';
const dentro = (e, i) => Math.max(primera(e.n), Math.min(ultima(actual(e)), i));
function para(e) { cancelAnimationFrame(e.cuadro); e.meta = null; }
function ponSemana(e, i) { para(e); e.i = dentro(e, i); pinta(e); }

/** Entre semana y semana solo se mueven los tubos; las cifras cambian de una vez al llegar. */
function cuadro(e, hora) {
  if (!e.caja.isConnected || e.meta === null) return;
  const a = actual(e), sentido = Math.sign(e.meta - e.i), parte = (hora - e.desde) / e.cada;
  if (parte < 1) ponTubos(e, entre(corteDe(a, e.i, e.n), corteDe(a, e.i + sentido, e.n), Math.max(0, parte)));
  else {
    e.i += sentido;
    e.desde = hora;
    if (e.i === e.meta) e.meta = null;
    pinta(e);
  }
  if (e.meta !== null) e.cuadro = requestAnimationFrame((h) => cuadro(e, h));
}
/** Lleva a una semana pasando por todas las del medio. Sin movimiento, va directo. */
function lleva(e, hasta) {
  para(e);
  const meta = dentro(e, hasta), faltan = Math.abs(meta - e.i);
  if (!faltan || sinMover()) { ponSemana(e, meta); return; }
  Object.assign(e, { meta, cada: Math.min(PASO, TRAMO / faltan) });
  pinta(e);
  e.cuadro = requestAnimationFrame((h) => { e.desde = h; cuadro(e, h); });
}

// --- Lo que se toca -------------------------------------------------------------------------------------------------------

const abre = (a, id) => { a.abierta = id; a.lista = tomas(a.origen, id); };
/** El primer paso sale de una vez. En un teléfono el botón está abajo, y el texto y los tubos, arriba. */
function alComienzo(e) {
  ponSemana(e, e.pasos[0].i);
  $('[data-mueve=sigue]', e.caja)?.focus({ preventScroll: true });
  if (!ancha()) $('.cad-panel', e.caja).scrollIntoView({ block: 'start' });
}
function cuenta(e, k) {
  const primero = e.paso < 0;
  e.paso = k;
  abre(actual(e), '');
  e.puesta = e.pasos[k].puesta;
  if (primero) alComienzo(e); else lleva(e, e.pasos[k].i);
  if (k === e.pasos.length - 1) $('[data-mueve=fin]', e.caja)?.focus({ preventScroll: true }); // «Siguiente» ya no está: el foco no se pierde
}
function termina(e) {
  e.paso = -1;
  e.puesta = actual(e).primero;
  ponSemana(e, ultima(actual(e)));
  $('[data-mueve=historia]', e.caja)?.focus({ preventScroll: true });
}
function empieza(e, id) {
  Object.assign(e, { alimento: id, paso: -1, pasos: pasos(e.son.find((a) => a.id === id), e.n) });
  abre(actual(e), '');
  e.puesta = actual(e).primero;
  e.i = ultima(actual(e));
}
/** «limon» o «limon/puesto»: con esto se guarda o se envía lo que se está mirando. */
const direccion = (e) => (e.vista === 'todo' ? '' : e.vista === 'basico' ? `basico/${enSuMesa(e).id}` : e.vista === 'nino' ? e.vista : SUS_PARTES.includes(e.vista) ? `nino/${e.vista}` : `${e.alimento}${e.vista === 'origen' ? '' : `/${e.vista}`}`);
const MUEVE = { historia: (e) => cuenta(e, 0), sigue: (e) => cuenta(e, e.paso + 1), atras: (e) => cuenta(e, Math.max(0, e.paso - 1)), fin: termina, 1: (e) => ponSemana(e, e.i + 1), '-1': (e) => ponSemana(e, e.i - 1) };
/** A dónde lleva cada estación de «Todo el camino». El precio al por mayor está en «De dónde llega»: la del puesto abre con el precio del puesto. Si de ese alimento no hay, a de dónde llega. */
const LLEVA = { chacra: 'chacra', camino: 'viaje', llego: 'origen', mayor: 'origen', puesto: 'puesto' };
const tiene = (e, v, id) => Boolean(suyo(e, v, id) ?? (v === 'chacra' && suyo(e, 'lluvia', id)));
/** La chacra se abre en la provincia y la cosecha de las que habla la estación. */
function elMismoLugar(e) {
  const x = e.todo?.l.find((a) => a.id === e.alimento)?.cuadros.at(-1).chacra;
  if (e.vista === 'chacra' && x?.de) { e.mes = { ...e.mes, k: x.k, lugar: x.de.lugar }; pinta(e); }
}
/** Al pasar a otro alimento se queda en la misma vista, si la trae. */
const alPasar = (e, id) => (e.vista in CAMPO ? elMismoCampo(e, id) : e.vista === 'sustitutos' && !suyo(e, 'sustitutos', id) ? 'origen' : e.vista);
const HACE = {
  estacion: (e, cual) => { const [id, que] = cual.split(':'), v = LLEVA[que]; Object.assign(e, { alimento: id, escogio: true }); HACE.vista(e, tiene(e, v, id) ? v : 'origen'); if (que === 'chacra') elMismoLugar(e); },
  paseo: (e) => alTocarPaseo(e, () => pinta(e)),
  pico: (e, k) => alCuadro(e, Number(k), () => pinta(e)),
  vista: (e, id) => { para(e); paseoQuieto(e); aQuieto(e); casoQuieto(e); mesQuieto(e); llavesQuietas(e); anosQuietos(e); duraQuieta(e); e.aceituna = false; empieza(e, id === 'viaje' && !e.escogio ? elQueMas(e.viaje) : e.alimento); e.vista = id === 'chacra' ? enElCampo(e, e.alimento) : id; e.anota(direccion(e)); pinta(e); if (!e.caja.contains(document.activeElement)) $('[data-vista][aria-pressed=true]', e.caja)?.focus(); }, // desde «Ver la chacra», que ya no está
  visita: (e, que) => MUEVE_VISITA[que](e, () => pinta(e)),
  alza: (e) => { HACE.vista(e, 'puesto'); const x = $('.alz', e.caja); x?.focus({ preventScroll: true }); x?.scrollIntoView({ block: 'nearest' }); },
  baja: (e, id) => { if (!$(`.dur-${id}`, e.caja)) HACE.cosecha(e, id); const x = $(`.dur-${id} h3`, e.caja); x?.focus({ preventScroll: true }); x?.scrollIntoView({ block: 'start' }); },
  caso: (e, que) => alTocarCaso(e, que, () => pinta(e), { quieto: sinMover() }),
  cosecha: (e, id) => { e.aceituna = id === 'aceituna'; if (!e.aceituna) Object.assign(e, { alimento: id, escogio: true }); pinta(e); }, // la aceituna solo está aquí: en las otras vistas sigue el alimento que se miraba
  sitioCaso: (e, id) => alLugarDelCaso(e, id, () => pinta(e)),
  clima: (e, id) => { casoQuieto(e); mesQuieto(e); anosQuietos(e); e.vista = id; e.anota(direccion(e)); pinta(e); },
  anos: (e) => alTocarAnos(e, () => pinta(e)),
  caja: (e, id) => alTocarCaja(e, id, () => pinta(e)),
  dura: (e, que) => alTocarDura(e, que, () => pinta(e), { quieto: sinMover() }),
  mes: (e, que) => alMes(e, que, () => pinta(e)),
  junta: (e, que) => alTocarLlave(e, que, () => pinta(e)),
  llave: (e, que) => alTocarLlave(e, que, () => pinta(e), { quieto: sinMover() }),
  salida: (e, id) => { llavesQuietas(e); e.llaves = { ...e.llaves, origen: id }; pinta(e); },
  depto: (e, id) => { e.depto = id; e.anota(direccion(e)); pinta(e); },
  lugar: (e, id) => { e.mes = { ...e.mes, lugar: id }; pinta(e); },
  alimento: (e, id) => { e.escogio = true; para(e); casoQuieto(e); mesQuieto(e); llavesQuietas(e); anosQuietos(e); empieza(e, id); e.vista = alPasar(e, id); e.anota(direccion(e)); pinta(e); },
  ventana: (e, n) => { para(e); e.n = Number(n); empieza(e, e.alimento); pinta(e); },
  toma: (e, id) => { const a = actual(e); if (id.length === 2) abre(a, a.abierta === id || e.puesta !== id ? '' : id); e.puesta = id; pinta(e); },
  sitio: (e, id) => HACE.toma(e, id),
  mueve: (e, que) => MUEVE[que](e),
};
function alTocar(e, ev) {
  const el = ev.target.closest('[data-estacion], [data-depto], [data-paseo], [data-pico], [data-vista], [data-alza], [data-baja], [data-clima], [data-caso], [data-sitio-caso], [data-anos], [data-dura], [data-caja], [data-cosecha], [data-visita], [data-mes], [data-lugar], [data-junta], [data-llave], [data-salida], [data-alimento], [data-ventana], [data-toma], [data-sitio], [data-mueve]');
  if (!el || el.getAttribute('aria-disabled') === 'true') return;
  const [que, valor] = Object.entries(el.dataset)[0];
  HACE[que](e, valor);
}

/** En papel todo queda del tamaño de la pantalla, y el navegador lo achica entero: los tubos están medidos en píxeles, y al cambiar de ancho no darían con sus
 *  filas. La fecha de la hoja es la de cuando se imprime, no la de cuando se abrió. */
function alImprimir(e) {
  const mide = () => {
    if (!e.caja.isConnected) { removeEventListener('beforeprint', mide); return; }
    const raiz = document.documentElement;
    raiz.style.setProperty('--cad-letra', getComputedStyle(raiz).fontSize);
    raiz.style.setProperty('--cad-hoja', `${e.caja.clientWidth}px`);
    pinta(e);
  };
  addEventListener('beforeprint', mide);
}
async function pideMapa(e) {
  try {
    e.pais = revisaMapa(await pide('assets/peru-map.json'));
    if (e.caja.isConnected) pinta(e);
  } catch (x) { console.warn(`Ruta de los alimentos: va sin el mapa. ${x.message}`); } // las cifras no dependen de él
}
/** Otra semana sigue siendo esa, aunque ahora haya más; la última pasa a ser la nueva. */
function suSemana(antes, a, { i, n }) {
  const k = antes && i < ultima(antes) ? a.origen.semanas.indexOf(antes.origen.semanas[i]) : -1;
  return k < primera(n) ? ultima(a) : k;
}
/** «Todo» ('') es una elección. Un lugar que ya no está, no. */
const sePuede = (a, puesta) => ['', a.abierta, ...a.lista.map((x) => x.lugar)].includes(puesta);
const intenta = (vista, f) => { try { return f(); } catch (x) { return seFue(vista, x); } };
/** «Del mar a la gente» y «Cuánto tarda en volver» son partes de «El Niño en 2027»: sin la primera no se abren. */
const sinSuMitad = ({ nino, arrastre, vuelta }) => ({ nino, arrastre: nino && arrastre, vuelta: nino && vuelta });
/** Las otras vistas del mismo documento, y de dónde salen el diésel y las vías. */
function lasOtras(doc, son, ahora) {
  const diesel = doc.nodos.find((n) => n.id === 'diesel'), campo = { chacra: preparaChacra(doc, son), lluvia: preparaLluvia(doc, son) };
  return {
    ...campo, todo: preparaTodo(doc, son, campo, { ahora }), proximos: preparaProximos(doc, son), viaje: preparaViaje(son, diesel), puesto: preparaPuesto(doc, son, (nodo) => suPronostico(doc, nodo, ahora)), alzas: doc.avisos, riego: doc.riego ?? [], caras: doc.caras ?? [], bloqueos: doc.bloqueos ?? [], menos: doc.menosLlega ?? null, sustitutos: preparaSustitutos(doc), basico: intenta('basico', () => preparaBasico(doc)),
    ...sinSuMitad({ nino: intenta('nino', () => preparaDura(doc, new Map(son.map((a) => [a.id, a.nombre])), diaLima(ahora))), arrastre: intenta('arrastre', () => preparaArrastre(doc, diaLima(ahora))), vuelta: intenta('vuelta', () => preparaVuelta(doc, diaLima(ahora))) }),
    fuentes: { diesel: diesel?.fuente, vias: son[0]?.vias, puesto: doc.nodos.find((n) => n.id.startsWith('consumo-'))?.fuente },
  };
}
/** La parte que ya no está lleva a la primera. */
const laQueHay = (vista, otras, id) => laQueQueda(SUS_PARTES.includes(vista) && !otras[vista] ? 'nino' : vista, otras, id);
/** Una vista que este documento ya no trae (se abrió la vía, se acabó el calor) lleva a la de los orígenes. */
function laQueQueda(vista = 'origen', otras, id) {
  if (vista in CAMPO && !suyo(otras, vista, id)) return otras.chacra || suyo(otras, 'lluvia', id) ? enElCampo(otras, id) : 'origen';
  return (vista in otras && !otras[vista]) || (vista === 'sustitutos' && !suyo(otras, vista, id)) ? 'origen' : vista;
}
/** El estado con otro documento, o con el mismo un rato después: lo que se estaba mirando no se mueve. */
export function conDocumento(e, doc, ahora = Date.now()) {
  const elDe = (l) => l?.find((a) => a.id === e.alimento), antes = elDe(e.son), son = doc.origenes.map((o) => prepara(doc, o, ahora)), a = elDe(son) ?? son[0];
  if (antes?.abierta) abre(a, antes.abierta);
  const otras = lasOtras(doc, son, ahora);
  return Object.assign(e, { son, ...otras, vista: laQueHay(e.vista, otras, a.id), paseo: PASEO_EN_HOY, va: HOY_EN_EL_PUESTO, mes: MES_DE_HOY, llaves: LLAVES_DE_HOY, anos: ANOS_ENTEROS, caso: CASO_AL_ABRIR, dura: { ...LO_QUE_SE_ESPERA, camino: e.dura?.camino ?? null }, turno: null, alimento: a.id, i: suSemana(antes, a, e), puesta: antes && sePuede(a, e.puesta) ? e.puesta : a.primero, pasos: pasos(a, e.n), paso: -1 });
}
/** Nadie está mirando otra fecha ni se está contando nada: se puede cambiar el documento. */
const LIBRE = { todo: (e) => e.paseo === PASEO_EN_HOY, origen: (e) => e.paso < 0 && e.meta === null, chacra: (e) => e.mes === MES_DE_HOY, lluvia: (e) => !e.anos.corre, proximos: (e) => e.caso === CASO_AL_ABRIR, sustitutos: () => true, basico: () => true, nino: (e) => !e.dura.corre, arrastre: (e) => !e.dura.corre, vuelta: (e) => !e.dura.corre, viaje: (e) => e.llaves === LLAVES_DE_HOY, puesto: (e) => visita(e).alFinal && !e.va.corre };
/** Cambió el ancho: los tubos del origen se vuelven a medir; las otras vistas se estiran solas, y solo cambian al pasar de teléfono a pantalla ancha o con otra letra. */
function alMedir(e) {
  if (!e.caja.isConnected || e.meta !== null) return;
  if (e.vista !== 'origen') { if (e.forma !== suForma()) pinta(e); else ponAncho(e); return; }
  ponAncho(e);
  escala(e);
  ponTubos(e, vista(e));
}
/** «limon/puesto», o «basico/20»: esa vista es de todos los alimentos juntos, y lo que se escoge es un departamento. */
function deLaDireccion(resto) {
  const [uno, dos] = resto.split('/'), vista = dos ?? (uno ? 'origen' : 'todo');
  if (uno === 'nino') return { vista: SUS_PARTES.includes(dos) ? dos : uno };
  return uno === 'basico' ? { vista: uno, depto: dos } : { vista: vista in PAGINA ? vista : 'origen', alimento: uno, escogio: Boolean(uno) };
}
export async function montar(caja, { resto = '', anota = () => {} } = {}) {
  const doc = await trae();
  if (!caja.isConnected) return;
  const e = conDocumento({ caja, anota, ...deLaDireccion(resto), n: VENTANAS[0], meta: null, oido: '', pintor: pintor(caja), pais: null, k: 0 }, doc);
  pinta(e);
  caja.addEventListener('click', (ev) => alTocar(e, ev));
  caja.addEventListener('input', ({ target: { name, value } }) => {
    if (name === 'semana') { e.paso = -1; ponSemana(e, Number(value)); }
    if (name === 'paseo') alCuadro(e, Number(value), () => pinta(e));
  });
  new ResizeObserver(() => { alMedir(e); }).observe(caja);
  alImprimir(e);
  vigila({ caja, doc, libre: () => LIBRE[e.vista](e), mira: (otro) => { conDocumento(e, otro); pinta(e); } });
  pideMapa(e);
}
