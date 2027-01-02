// El tablero: ingreso, consulta cada minuto, dos pantallas y el modo sala. Sin sesión no se dibuja ni un dato.
import { abreEn, deCerca, dondeEsta, escuchaA, olvida, ponEstaciones, refresca } from './zoom.js';
import { conMapa, deAvisos, deCasos, deDesvios, deLoQueViene, deNumero, deTema, deTitulares, deTodo, deVencidos, deVias } from './zoom-ventana.js';
import { $, html, raw } from '../lib/dom.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { laQueToca, lasQueVe, noExiste, PANTALLAS, porQueOtra, seQuita, siguiente, sinEnlaces, susBloques, TODO } from './acceso.js';
import { avances } from './avances.js';
import { avisos } from './avisos.js';
import { internoQueCuenta, sinInventado } from './afuera.js';
import { anotadosDe, esAnotado, seccionAnotados } from './anotados.js';
import { deAyer } from './ayer.js';
import { cinta } from './cinta.js';
import { CADA, consultor } from './consulta.js';
import { contrastar } from './contraste.js';
import { cortesDeAgua } from './cortes.js';
import { geografia } from './cortes-geo.js';
import { declaracionesDe } from './declaraciones.js';
import { detalleDichos } from './declaraciones-vista.js';
import { faltantes, nombreAmbito, registros, tablaMedidas, tablaPeligros } from './detalle.js';
import { conDirectos, tablaDirectos } from './directos.js';
import { dondeDe } from './donde.js';
import { efectos } from './efectos-vista.js';
import { conPlazo, Tarda } from './espera.js';
import { atributos, pon } from './estilos.js';
import { detalleFuentes, detalleVencidos, franja } from './fuentes.js';
import { hechosEnCinta, hechosGraves } from './hechos.js';
import { SIN_LEER as RADAR_SIN_LEER } from './ciudades.js';
import { reune } from './indicadores.js';
import { alElegir } from './combustibles.js';
import { lecturas } from './lecturas.js';
import { adentro, afuera, alertasRojas, conAyer, sinRojos, titular } from './modelo1.js';
import { corregida } from './acierto.js';
import { comprobado, corridaDe, diasTabla, lluvia, medidas, modelos, proximo, senales, zonas } from './modelo2.js';
import { agencias, peligros } from './modelo3.js';
import { desvios, enUso, rutasDe, TODOS } from './desvios.js';
import { INDICE, TODAS, visor } from './planos.js';
import { detalleRuta, susCortes, tablaCierres, tablaRutas } from './desvios-vista.js';
import { detalleOficiales, SIN_LEER } from './oficiales.js';
import { detalleElegido } from './elegir.js';
import { explicaPrueba } from './en-prueba.js';
import { explicador } from './explica.js';
import { cauces } from './cauces.js';
import { fueraDeVista } from './fuera-de-vista.js';
import { lectura } from './lectura.js';
import { mapaVivo } from './mapa-vivo.js';
import { menu } from './menu.js';
import { detalleDimension, detalleGrupo, pantalla1 } from './pantalla1.js';
import { AGRAVANTES, detalleTabla, detalleVerificacion, detalleZona, filaMedida, pantalla2, tablaZonas } from './pantalla2.js';
import { IDS, pantalla3, subpestana } from './pantalla3.js';
import { pantalla4 } from './pantalla4.js';
import { personal } from './personalizar.js';
import { capaPrevista, delDepartamento, JUNTOS, leeLoQueViene, temasPrevistos } from './porvenir.js';
import { detalleDepto, detallePrevisto } from './porvenir-vista.js';
import { abrirDetalle, cierraDetalle, dichoEjemplo, ejemplo, verTodo } from './piezas.js';
import { anfitrion } from './publico.js';
import { agravantes } from './reciente.js';
import { pintor } from './redibujo.js';
import { pedido } from './pedido.js';
import { regreso } from './regreso.js';
import { paraSala, sala } from './sala.js';
import { periodoDe } from './periodo.js';
import { enTarjeta, enVentana, proximaSemana } from './proxima-semana.js';
import { conColorEn, conPeriodo } from './periodo-temas.js';
import { conSemaforo } from './semaforo.js';
import { salida } from './salida.js';
import { SUBPESTANAS } from './subpestanas.js';
import { TARJETAS } from './tarjetas.js';
import { textoEnPagina } from './texto-en-pagina.js';
import { DE_BASE_TEXTO } from './texto-nivel.js';
import { cincoTemas, contexto, TEMAS } from './temas.js';
import { detalleLugar, detalleSemaforo, detalleTema, explicaCapaDe, explicaNumero, explicaSemaforo, explicaTema, listaDe, tablaLugares } from './temas-vista.js';
import { detalleTipos } from './a-hoy.js';
import { detalleColumnas } from './dos-columnas.js';
import { detalleUmbrales } from './umbrales-vista.js';
import { detalleVariacion } from './variacion-vista.js';
import { volver } from './volver.js';
import { diaLima, fechaCorta, reloj } from './tiempo.js';
import { conLoUltimo } from './ultimo.js';

const API = '/api/tablero/';
const RUTAS = { '#/viene': 2, '#/indicadores': 4 };
/** Cuánto se espera a saber si hay sesión antes de mostrar el ingreso: sin eso, un servidor colgado deja la página en blanco. */
const LENTO = 2e3;
let vista = null; // lo último dibujado: de aquí sale el detalle
let estaciones = null;
let expira = null;
let cuenta = null; // el usuario que se está mostrando
let ingresando = false;
let enPapel = false; // la hoja lleva todas las filas aunque se imprima desde la sala

const pedida = () => (subpestana(location.hash) ? 3 : RUTAS[location.hash] || 1);
const acceso = () => c.estado().acceso;
const pantallaActual = () => laQueToca(acceso(), pedida());
/** De quién es lo que se ve: si en otra pestaña entró otra cuenta, el servidor lo dice en vez de mezclarlas. */
const deCuenta = () => (cuenta ? { 'X-Tablero-Usuario': cuenta } : {});
const pideJson = (ruta, cuerpo, signal, mas = {}) => fetch(API + ruta, { method: 'POST', signal, headers: { 'Content-Type': 'application/json', ...mas }, credentials: 'same-origin', body: JSON.stringify(cuerpo) });

const c = consultor({
  pide: (etag, signal) => fetch(`${API}estado`, { signal, headers: { ...(etag ? { 'If-None-Match': etag } : {}), ...deCuenta() }, credentials: 'same-origin', cache: 'no-store' }),
  visible: () => !document.hidden,
  expira: () => expira,
  avisa: (e) => { vigia.sigue(e); dibuja(e); pideMapa(); if (vista) mapa.pide(); },
});
const ayer = deAyer({
  pide: (signal) => fetch(`${API}ayer`, { signal, credentials: 'same-origin' }),
  avisa: () => dibuja(c.estado()),
});
const propios = avances({
  lista: TARJETAS,
  pide: (documento, signal) => fetch(new URL(documento, new URL('../../../tablero/', import.meta.url)), { signal, cache: 'no-cache' }),
  avisa: () => dibuja(c.estado()),
});
const sitio = lecturas({
  pide: (documento, signal) => fetch(new URL(documento, new URL('../../../tablero/', import.meta.url)), { signal, cache: 'no-cache' }),
  avisa: () => dibuja(c.estado()),
});
/** «Pedir datos»: solo sale si la cuenta lo tiene. La cuenta va con el pedido, para no gastar el turno de otra que entró en otra pestaña. */
const datos = pedido({
  pide: (method, signal) => fetch(`${API}actualizacion`, { method, signal, cache: 'no-store', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', ...deCuenta() }, ...(method === 'POST' ? { body: '{}' } : {}) }),
  dialogo: $('#detalle'), abre: (titulo, cuerpo) => abre(titulo, cuerpo, {}), hora: () => ahora(), avisa: () => alDia(), enPantalla: () => c.estado().docs.externo?.generadoEn,
});
let lector = null; // avisos-oficiales.js, que llega aparte: trae consigo el mapa de alertas del sitio
/** Tamaño, contraste, letra, espacio y movimiento, como los eligió cada persona. */
const leer = lectura({ alCambiar: () => alDia() });
const banda = cinta({ raiz: $('#cinta'), quieto: leer.quieto });
/** Los temas con dos pestañas: cuál se mira en cada uno y los límites de sus mapas. */
const pestanas = { agua: 'resumen', transporte: 'resumen' };
const limites = geografia({ avisa: () => Object.keys(pestanas).filter((id) => pestanas[id] === 'mapa').forEach(repinta) });
/** El mapa de «Cómo amaneció». Sus límites van aparte de los de las ventanas: aquí se piden al entrar y son los de todo el país. */
const bordes = geografia({ avisa: () => { plano.llego(); alDia(); } });
const rios = cauces({ avisa: () => alDia() });
const rutas = desvios({ avisa: () => alDia() });
/** Los planos de los desvíos, y el que se mira en la ventana abierta. */
const planos = cauces({ carpeta: 'desvios', avisa: () => { ponCortes(); plano.llego(); alDia(); } });
const plano = visor({ planos, limites: bordes, sitio: () => $('#detalle[open] [data-plano]') });
const mapa = mapaVivo({ rios, rutas, planos, raiz: () => $('#pantallas [data-aparte="mapa"]'), limites: bordes, cerca: deCerca(() => { if (mapa.acercado()) alDia(); }), avisa: () => alDia(), estaciones: () => estaciones, numero: (id, filas) => propia.numero(id, filas) || { id } });
/** Qué capa y qué días muestra el mapa de «Lo que viene». */
const PREVISTO = { capa: 'lluvia-viene', dia: JUNTOS };
let previsto = PREVISTO;
const prevee = (cambio) => { previsto = { ...previsto, ...cambio }; alDia(); };
const lugares = volver($('#tablero'));
const publico = anfitrion({ raiz: $('#publica'), lista: SUBPESTANAS, pantallas: () => (c.estado().sesion ? lasQueVe(acceso()) : [1, 2]), empieza: (sub, caja) => propia.empiezaOtra(sub, caja), termina: () => propia.terminaOtra(), texto: () => propia.texto() });
const textos = textoEnPagina({ cambia: (nivel) => propia.ponTexto(nivel) });
const pantallas = pintor($('#pantallas')), temasLejos = fueraDeVista({ raiz: $('#pantallas') });
/** Las secciones van una debajo de otra: la misma regla con que tablero.css las apila. */
const APILADAS = '(max-width: 1099px), (max-height: 539px)';
/** El modo elegido en el resto del sitio; nulo si nadie eligió o el navegador no deja leerlo. */
function delSitio() {
  try { return localStorage.getItem('enso-theme'); } catch { return null; }
}
const noche = window.matchMedia('(prefers-color-scheme: dark)');
let conAspecto = ''; // lo último que se puso: solo se escribe si cambia
function aspecto(pref) {
  const son = atributos(pref, { sitio: delSitio(), noche: noche.matches, papel: enPapel }), clave = JSON.stringify(son);
  if (clave !== conAspecto) pon(document.documentElement, son);
  conAspecto = clave;
}
const propia = personal({ aspecto, sitio: delSitio, dialogo: $('#personalizar'), redibuja: () => alDia(), pantalla: pantallaActual, apilada: () => leer.cumple(APILADAS), pide: leer.pide, papel: () => enPapel, ids: TEMAS.map((t) => t.id), raiz: $('#pantallas') });
const atencion = efectos({ raiz: $('#pantallas'), voz: $('#anuncio'), puestos: () => (lasQueVe(c.estado().acceso).includes(1) ? propia.efectos() : []) }); // quien no abre «Cómo amaneció» tampoco oye sus cambios
const ahora = () => Date.now() + c.estado().desfase;

// --- Armar y dibujar ----------------------------------------------------------------------------------------------

/** Las partes que se rotulan. Lo que anotó el equipo no es una: de verdad no se dibuja junto a lo de ejemplo, y lo de ejemplo viene con lo interno. */
const esDemo = ({ externo, interno, prospectiva }) => Object.fromEntries(Object.entries({ externo, interno, prospectiva }).map(([k, d]) => [k, Boolean(d && d.demo)]));

/** Los cinco temas; al número que venció, lo último que dijo. */
const losTemas = (docs, filas) => conLoUltimo(cincoTemas(filas), () => cincoTemas(afuera(docs, Date.parse(docs.externo?.generadoEn) || ahora())));

function calcula(e) {
  const t = ahora(), docs = sinInventado(e.docs);
  const contraste = contrastar(docs, t, { estaciones: estaciones || {} });
  const tablaSedes = agencias(docs, t, estaciones || {});
  const filas = afuera(docs, t), bloques = susBloques(conDirectos(conAyer(adentro(docs.interno, t, tablaSedes), ayer.doc()), docs.indicadores), e.acceso);
  for (const x of contraste.lineas) x.zona = nombreZona(docs, x.lugar);
  const temas = conPeriodo(conSemaforo(losTemas(docs, filas), filas), filas, propia.periodo()), delMapa = mapa.sigue(filas, propia.periodo(), (id) => numeroEntre(id, filas, temas));
  return {
    viene: loQueViene(docs, filas, delMapa.capas, t, temas), geo: bordes.datos,
    t, docs, contraste, filas, periodo: propia.periodo(), temas, sueltas: contexto(filas), mapa: delMapa, bloques, agencias: tablaSedes, demo: esDemo(docs), proximo: proximo(docs, t), tabla: lluvia(docs, t), dias: diasTabla(t),
    graves: hechosGraves(filas, t), zonas: zonas(docs, t), modelos: modelos(docs.prospectiva, t), medidas: medidas(docs.interno, t), senales: senales(docs, t), agravantes: agravantes(filas, AGRAVANTES), dichos: declaracionesDe(docs, t), avances: propios.lineas(internoQueCuenta(docs), t), corrida: corridaDe(docs.prospectiva, 'ecmwf-ens', t),
    comprobado: comprobado(docs.prospectiva), hayInterno: Boolean(docs.interno), sinInterno: !e.acceso.interno, sinProyeccion: !lasQueVe(e.acceso).includes(2), oficiales: leeOficiales(t), tormentas: propios.doc('tormentas') || null,
  };
}

/** «Lo que viene»: sus temas, la capa y el día que se miran. */
function loQueViene(docs, filas, capas, t, temas) {
  const leido = leeLoQueViene(docs, propios.doc('dengue'), t), semana = proximaSemana(temas, filas, t);
  return { leido, semana, temas: temasPrevistos(leido, { camas: capas?.uviclin, filas }).map((x) => ({ ...x, mas: [...enTarjeta(semana.get(x.id)), ...x.mas] })), capa: capaPrevista(previsto.capa, previsto.dia, leido) };
}

/** Los avisos de todos los peligros. Null mientras no llegan el lector y el documento. */
function leeOficiales(t) {
  const doc = sitio.doc('avisos');
  if (!lector || doc === undefined) return null;
  try {
    return lector.lee(doc, t);
  } catch (x) { // un documento con otra forma no puede dejar sin pantallas a nadie
    console.error('Tablero, avisos oficiales:', x);
    return SIN_LEER;
  }
}

/** Las filas de «Indicadores». */
const indicadores = () => reune(vista, { boletin: sitio.doc('boletin'), series: sitio.doc('series'), memoria: sitio.doc('memoria'), pluviometros: sitio.doc('pluviometros'), desbordes: sitio.doc('desbordes'), precios: sitio.doc('precios'), radar: sitio.fallo('radar') ? RADAR_SIN_LEER : sitio.doc('radar') });

function nombreZona(docs, codigo) {
  const lugares = [...(docs.externo?.indicadores || []), ...(docs.prospectiva?.pronosticos || [])].map((x) => x.ambito);
  return lugares.find((a) => a.codigo === codigo)?.nombre || DEP_NAMES[codigo] || `la zona ${codigo}`;
}

const datoFranja = ({ que, cuanto, abre: accion, oido = 'ver cuáles' }) => html`<li>${que} ${accion ? html`<button type="button" class="tb-link" data-${accion}>${cuanto}<span class="visually-hidden">: ${oido}</span></button>` : html`<b>${cuanto}</b>`}</li>`;

/** La página se llama siempre igual. Con la noticia del día ahí, parecía una clasificación; lo grave va primero en la cinta. */
const NOMBRE = 'Tablero estratégico El Niño';
/** Lo que encabeza el papel, que no lleva la cinta. Lo que ya pasó manda sobre lo que se avisa; sin nada grave, abre el aviso. */
const queAbre = (v) => (v.graves ? v.graves.texto : titular(v.filas));
const FRASE = {
  1: queAbre,
  2: (v) => (v.proximo ? v.proximo.titular : 'Sin proyección de lluvia vigente'),
  3: queAbre,
  4: queAbre,
};

/** Los rojos de hoy: lo grave que ya pasó y, detrás, los avisos y eventos. */
const rojosDe = (v) => [...hechosEnCinta(v.graves, v.filas), ...alertasRojas(v.filas)];
/** Quien ocultó la cinta sigue viendo cuántos rojos hay, y con un toque vuelve. En la sala se ve siempre. */
const conCinta = () => modo.activo() || propia.cinta();
function enRojo(v) {
  const n = new Set(rojosDe(v).map((a) => a.tema)).size, sabe = v.docs.externo?.indicadores.length && !sinRojos(v.filas, v.docs.externo, v.t).falta;
  return `${n || sabe ? n : 's/d'}${n && !sabe ? ' o más' : ''}`;
}
const sinCinta = (v) => (conCinta() ? [] : [{ que: 'Temas en rojo', cuanto: enRojo(v), abre: 'muestracinta', oido: 'mostrar la cinta de avisos' }]);
/** Qué periodo se mira. En «Cómo amaneció» va en el panel de afuera, que es lo que cambia; plegado, arriba. En la sala el panel solo lo dice, y se cambia con un botón de los de abajo. */
const enSuPanel = (v) => pantallaActual() === 1 && !modo.activo() && !v.disposicion?.plegadas.includes('afuera');
const elPeriodo = (enPanel) => (modo.activo() ? propia.periodoDicho() : elSelector(enPanel));
const deSala = () => (modo.activo() ? html`<button type="button" class="tb-btn" data-pausa>${modo.pausado() ? 'Seguir' : 'Pausar'}</button>${pantallaActual() === 1 ? propia.otroPeriodo() : ''}` : '');
const elSelector = (va) => (va ? propia.periodos() : '');
/** Por qué se ve esta pantalla y no la que pide la dirección. */
function porQueEsta(e) {
  const mala = noExiste(location.hash, IDS, pantallaActual());
  return mala.length ? mala : porQueOtra(e.acceso, pedida(), location.hash);
}
function cabecera(v, e, enPanel) {
  return html`<header class="tb-cab"><div class="tb-cab-1"><h1>${NOMBRE}</h1>${modo.activo() ? '' : propia.marca()}${ejemplo(v.demo, 'tb-ejemplo-g')}</div>
    <div class="tb-cab-2">${elSelector([1, 4].includes(pantallaActual()) && !enPanel && !modo.activo())}<ul class="tb-franja">${[...sinCinta(v), ...franja(v)].map(datoFranja)}</ul>${menu(lasQueVe(e.acceso), SUBPESTANAS, pantallaActual())}
    <div class="tb-botones">${modo.activo() ? '' : html`${propia.boton()}${datos.boton(e)}`}<button type="button" class="tb-btn" data-sala>${modo.activo() ? 'Salir de sala' : 'Modo sala'}</button>${deSala()}<button type="button" class="tb-btn" data-imprimir>Imprimir</button><button type="button" class="tb-btn" data-salir>${e.sesion ? 'Salir' : 'Ingresar'}</button></div></div>
    <div class="tb-avisos" role="status">${[...porQueEsta(e), ...avisos(e, v.docs, v.t), ...modo.avisos(ahora()), ...(modo.activo() ? [] : [...propia.avisos(), ...datos.avisos(e)])].map((a) => html`<p>${a}</p>`)}</div></header>`;
}

/** La subpestaña de detalle que pide la dirección. Se arma solo si se mira. */
function hojaDetalle(e) {
  const id = subpestana(location.hash) || subpestana('#/detalle');
  return pantallaActual() === 3 ? hoja(3, pantalla3(id, tema(id), e.acceso.interno), e) : '';
}

/** «Indicadores» también se arma solo si se mira. */
const hojaIndicadores = (e) => (pantallaActual() === 4 ? hoja(4, pantalla4(indicadores(), vista.t), e) : '');

let caido = null, reintento = ''; // `caido`: no se sabe si hay sesión porque el servidor no contesta. `reintento`: lo último que se dijo de volver a intentar
/** «Se vuelve a intentar», mientras sea cierto: en cuanto el servidor contesta se quita, sin tocar lo que respondió a quien ingresa. */
function diceReintento(fallo) {
  const en = $('#ingreso-error'), que = fallo || caido;
  if (!que && en.textContent !== reintento) return;
  reintento = que ? `${que}. Se vuelve a intentar cada minuto.` : '';
  en.textContent = reintento;
}

/** Nada que mostrar todavía: solo el ingreso, con lo que falló si algo falló. */
function dibujaIngreso(e) {
  pantallas.borra();
  if (vista) atencion.borra(); // sin nada dibujado no hay qué borrar, y se llevaría lo que una página pública ya anunció
  propia.cierra(); // sus listas también son datos
  vista = null;
  diceReintento(e.fallo);
}

const SIN_PERMISO = html`Su cuenta carga datos, pero no ve el tablero. Para cargar, abra <a href="../admin/tablero.html">la consola de carga</a>.`;

/** Lo que encabeza cada hoja impresa: sin la fecha entera, un papel de ayer pasa por el de hoy. */
function paraPapel(n, v, e) {
  const t = new Date(v.t).toISOString();
  return html`<div class="tb-papel"><b>${FRASE[n](v)}</b><span>${PANTALLAS[n].nombre}${n === 1 ? ` · ${periodoDe(v.periodo).nombre}` : ''} · Impreso el ${fechaCorta(diaLima(v.t))} de ${diaLima(v.t).slice(0, 4)} a las ${reloj(t)}${dichoEjemplo(v.demo) ? ` · ${dichoEjemplo(v.demo).toUpperCase()}` : ''} · ${franja(v, true).map((x) => `${x.que} ${x.cuanto}`).join(' · ')}</span>
    ${avisos(e, v.docs, v.t).map((a) => html`<span>${a}</span>`)}</div>`;
}

const hoja = (n, contenido, e) => html`<div class="tb-hoja" data-pantalla="${n}" ${pantallaActual() === n ? '' : html`hidden`}>${paraPapel(n, vista, e)}${contenido}</div>`;

/** Qué se ve: la subpestaña pública que pide la dirección o, si no pide ninguna, las pantallas o el ingreso. */
function reparte(nadie) {
  const abierta = publico.abre(location.hash);
  $('#publica').hidden = !abierta;
  $('#ingreso').hidden = abierta || !nadie;
  $('#pantallas').hidden = abierta || nadie;
  modo.sigue(!abierta && !nadie);
}

let apilada = false; // cómo se dibujó la última vez: con las secciones una debajo de otra o en columnas
/** Las opciones de lectura, en lo que se ve ahora: también en el ingreso y en una página pública, que no tienen vista, y aunque la sala espere detrás. */
function seLee() {
  leer.aplica(propia.lectura(), !enPapel && !(modo.activo() && !$('#pantallas').hidden));
  apilada = leer.cumple(APILADAS);
  textos.pone(enPapel || (modo.activo() && !$('#pantallas').hidden) ? DE_BASE_TEXTO : propia.texto());
}

/** En papel va todo, en su orden de siempre; en la sala, lo que decide sala.js; y si no, la vista de cada persona. */
function paraDibujar() {
  if (enPapel) return vista;
  return modo.activo() ? paraSala(vista) : propia.vista(vista);
}

let conAcceso = TODO; // con el que se dibujó la última vez
/** El detalle abierto es una copia de los datos: se cierra al vencer la sesión y al perder un permiso. */
function cierraLoQuitado(e) {
  if ((!e.sesion && vista?.hayInterno) || seQuita(conAcceso, e.acceso)) cierraDetalle($('#detalle'));
  conAcceso = e.acceso;
}

/** El mapa deja el número que la persona quitó. En el papel y en la sala van los de siempre, y lo elegido espera: imprimir no puede cambiar lo que se mira. */
function sueltaElNumero(temas) {
  if (!enPapel && !modo.activo()) mapa.deja(temas.flatMap((x) => [...x.numeros, ...x.despues].map((y) => y.id)));
}

function dibuja(e) {
  ayer.sigue(e.sesion && e.acceso.interno);
  propios.sigue(e.sesion);
  sitio.sigue(e.sesion);
  const nadie = !e.sesion && !e.docs.externo && !e.docs.prospectiva;
  reparte(nadie);
  seLee();
  cierraLoQuitado(e);
  if (nadie) { dibujaIngreso(e); banda.pone(null); return; }
  vista = calcula(e);
  banda.pone($('#pantallas').hidden || !conCinta() ? null : rojosDe(vista), vista.t, sinRojos(vista.filas, vista.docs.externo, vista.t));
  propia.sigue(vista, e.ultima);
  const v = paraDibujar(), enPanel = enSuPanel(v); // el detalle siempre sale de la vista entera
  atencion.sigue({ ...vista, bloques: estaciones && vista.bloques }, v.temas); // sin saber dónde queda cada agencia, sus cuentas todavía cambian solas
  const novedades = enPapel ? '' : atencion.barra(vista, modo.activo());
  sueltaElNumero(v.temas);
  // Las dos primeras van siempre, para el papel; solo las que la cuenta incluye.
  const siempre = { 1: () => pantalla1({ ...v, selector: elPeriodo(enPanel), novedades }, v.t), 2: () => pantalla2(v, v.t) };
  pantallas.pinta(sinEnlaces(html`${cabecera(vista, e, enPanel)}
    ${[1, 2].filter((n) => lasQueVe(e.acceso).includes(n)).map((n) => hoja(n, siempre[n](), e))}
    ${hojaDetalle(e)}${hojaIndicadores(e)}`.toString(), e.acceso));
  temasLejos.mira(); // antes que nadie mida la página: recién dibujado, el renglón nombra todos
  mapa.pinta();
  atencion.pinta(vista, e.ultima);
}

// --- Detalle, sesión y botones ------------------------------------------------------------------------------------

const abre = (titulo, cuerpo, demo = vista.demo) => { abrirDetalle($('#detalle'), titulo, raw(sinEnlaces(html`${cuerpo}`.toString(), acceso())), demo); refresca(); };
/** Una ventana con su mapa arriba: ``capas``, las que pinta; ``donde``, el lugar en que abre. Lo que se acercó la persona se olvida al cerrarla. */
function abreConMapa(id, titulo, capas, cuerpo, demo, donde = '') {
  if (donde) abreEn(`v:${id}`, donde);
  abre(titulo, conMapa(`v:${id}`, capas, cuerpo), demo);
}
/** Solo las partes que se nombran, para rotular lo que las muestra. */
const partes = (...ids) => Object.fromEntries(ids.map((k) => [k, vista.demo[k]]));
const zona = (codigo) => nombreZona(vista.docs, codigo);

const BLOQUE = {
  continuidad: ['R1', 'R2', 'R3', 'R4', 'R7'], infraestructura: ['R6'], salud_personal: ['R5'], equipo_seguridad: [], entorno: ['R1', 'R3'], inspeccion: ['R6'],
};

/** Lo que se lista entero y no resume ningún bloque de la primera pantalla. */
const LISTAS = {
  verificar: () => ({ titulo: 'Por verificar: frente externo contra frente interno', cuerpo: detalleGrupo(vista.contraste.lineas.flatMap((x) => x.incluye), vista.t) }),
  peligros: () => ({ titulo: 'Peligros, en orden de prioridad', cuerpo: tablaPeligros(peligros(vista)) }),
  medida: () => ({ titulo: 'Medidas de corto, mediano y largo plazo', cuerpo: tablaMedidas(vista) }),
  inspeccion: () => ({ titulo: 'Inspecciones y pendientes', cuerpo: detalleBloque('inspeccion') }),
};

/** El detalle de un tema, para la ventana y para su subpestaña: {titulo, cuerpo, demo}. */
function tema(id, mapa = `d:${id}`) {
  const afuera = vista.filas.some((x) => x.id === id);
  return { ...cuerpoDe(id, mapa), demo: afuera ? partes('externo') : partes('externo', 'interno') };
}

/** Con qué se compara lo que anotó el equipo, y cuántos hechos no mandó el servidor. */
const contraLoOficial = () => ({ deAfuera: vista.filas.flatMap((f) => [...f.lista, ...f.antiguos]).filter((i) => !esAnotado(i)), faltan: (vista.docs.hechos?.total ?? 0) - (vista.docs.hechos?.hechos.length ?? 0) });

function cuerpoDe(id, mapa) {
  const f = vista.filas.find((x) => x.id === id);
  if (f) return { titulo: f.titulo, cuerpo: detalleDimension(f, vista.t, { mapa, pestana: pestanas[id], geo: limites.datos, precios: sitio.doc('precios'), glp: sitio.doc('glp'), ...contraLoOficial() }) };
  if (!vista.hayInterno) return { titulo: 'Sin datos internos', cuerpo: html`<p>${vista.sinInterno ? 'Su cuenta no incluye la información interna. Si la necesita, pídala a quien administra el tablero.' : 'Ingrese para verlos.'}</p>` };
  if (LISTAS[id]) return LISTAS[id]();
  const b = vista.bloques.find((x) => x.id === id);
  return { titulo: b.titulo, cuerpo: conMapa(mapa, casos(delBloque(id)), detalleBloque(id, b)) };
}

const delBloque = (id) => todosLosCasos().filter((x) => BLOQUE[id].includes(x.regla));
function detalleBloque(id, b) {
  if (b?.directos) return tablaDirectos(b.directos, vista.t);
  const suyas = delBloque(id);
  return html`${b ? html`<p><b>${b.grande}</b>: ${b.texto}. ${b.extra}</p>` : ''}
    ${registros(id, vista, zona)}
    ${faltantes(id, vista, zona)}
    ${suyas.length ? html`<h3>Por verificar</h3>${detalleGrupo(suyas, vista.t)}` : html`<p>Nada por verificar en este bloque.</p>`}`;
}

/** Un tema como se ve ahora: en la sala no se siguen los números ni el cálculo de nadie, y su explicación tampoco. */
function temaDe(id) {
  const t = vista.temas.find((x) => x.id === id);
  return modo.activo() ? t : propia.conSuyos(t, vista.filas);
}
/** Uno de los cinco temas: sus números, qué significan y dónde. */
function abreUnTema(id) {
  const t = temaDe(id);
  abreConMapa(`tema:${id}`, t.titulo, deTema(t, vista.filas, vista.mapa.capas), detalleTema(t, vista.mapa.capas, vista.t, vista.filas), partes('externo'));
}
/** Un número con lo que lleva en el periodo: uno de los de siempre o el que eligió la persona. En ese orden, porque «medicinas» es a la vez un número y una medida: al revés,
 * su ventana decía el total de notas y que no se sabía en qué departamentos. */
function numeroEntre(id, filas, temas) {
  const suyo = temas.flatMap((t) => [...t.numeros, ...t.despues]).find((x) => x.id === id), elegido = suyo ? null : propia.numero(id, filas);
  return elegido ? conColorEn(elegido, filas, propia.periodo()) : suyo;
}
const numeroDe = (id) => numeroEntre(id, vista.filas, vista.temas);
/** Lo que sale al pasar por un número: su color y qué cuenta. */
function explicaUno(id) {
  const x = numeroDe(id);
  return x ? explicaNumero(x, x.elegido ? propia.explica(id) : explicaCapaDe(x)) : null;
}
/** Lo anotado por el equipo que va con la lista de un número. */
function deLaLista(id, depto) {
  const { deAfuera, faltan } = contraLoOficial();
  return seccionAnotados(anotadosDe(id, vista.filas, depto), vista.t, deAfuera, faltan);
}
/** ¿Su ventana empieza con todo lo que se sabe de la cuenta? ``conDetalle``: la tarjeta dejó algo afuera, como por qué es una copia. */
const diceMas = (x) => Boolean(x.largo && (x.tramo || x.desdeNov || x.sinTotal || x.conDetalle));
const comoFrase = (texto) => html`<p>${texto[0].toUpperCase()}${texto.slice(1)}${texto.endsWith('.') ? '' : '.'}</p>`;
/** Lo que va debajo del mapa en la ventana de un número; las tablas del país, solo con la lista entera. */
const cuerpoDeLista = (x, id, depto) => html`${diceMas(x) ? comoFrase(x.largo) : ''}${depto ? '' : html`${detalleColumnas(x)}${detalleTipos(x, vista.filas)}${detalleVariacion(x, vista.filas)}`}${detalleSemaforo(x)}${x.elegido ? detalleElegido(x, vista.t) : ''}${listaDe(x, vista.filas, vista.t, depto)}${deLaLista(id, depto)}${detalleUmbrales(x, vista.filas)}`;
/** «agua» o «agua:15»: la lista de un número, entera o de un departamento; con uno elegido, sin las tablas del país, que lo dejaban fuera de la vista. */
function abreLista(clave) {
  const [id, depto = ''] = clave.split(':'), x = numeroDe(id);
  if (!x) return;
  if (!depto || !dondeEsta(`v:lista:${id}`).startsWith(depto)) abreEn(`v:lista:${id}`, depto);
  abreConMapa(`lista:${id}`, `${x.hay ? `${x.columnas?.grande ?? x.grande} ` : ''}${x.que}`, [deNumero(x, vista.filas, vista.mapa.capas)], cuerpoDeLista(x, id, depto), partes('externo'));
}
/** Al acercar el mapa de una lista a otro departamento, la ventana pasa a la lista de ese departamento, como con sus botones. */
function sigueAlMapa({ detail: { id, donde, antes } }) {
  const de = (x) => (x === 'pais' ? '' : x.slice(0, 2));
  if (!id.startsWith('v:lista:') || de(donde) === de(antes)) return;
  abreLista([id.slice('v:lista:'.length), de(donde)].filter(Boolean).join(':'));
  $('#detalle [name=zoom-depto]')?.focus({ preventScroll: true });
}
/** El mapa donde van los números. El de «Lo que viene» está siempre en la página, escondido para el papel, y no es este. */
const elMapa = () => $('#pantallas .tb-hoja:not([hidden]) [data-aparte="mapa"]');
/** El número elegido va al mapa. Si no tiene lugares, o la persona quitó o plegó el mapa, se abre su lista. */
function llevaAlMapa(id) {
  if (!dondeDe(numeroDe(id), vista.filas).lugares.length || !elMapa()) { abreLista(id); return; }
  if ($('#detalle').open) cierraDetalle($('#detalle'));
  mapa.acciones.kpi(id);
  const caja = elMapa(), { top, bottom } = caja.getBoundingClientRect();
  if (top < 0 || bottom > window.innerHeight) caja.scrollIntoView({ block: 'center' }); // en un teléfono el mapa queda más abajo
}
/** Las rutas que muestra el mapa, o las de todo el país si la ventana queda abierta y la capa se apagó. */
const lasRutas = () => vista.mapa.desvios || rutasDe(rutas, vista.filas, TODOS, '', planos.datos[INDICE]);
const rutaAhora = (id) => rutasDe(rutas, vista.filas, TODOS, '', planos.datos[INDICE]).todas.find((x) => x.id === id);
/** El recorrido puede llegar con la ventana ya abierta: recién entonces se sabe si la ruta tiene un cierre. */
function ponCortes() {
  const sitio = $('#detalle[open] [data-cortes]'), r = sitio && rutaAhora(sitio.dataset.cortes);
  if (!r) return;
  sitio.innerHTML = susCortes(r, vista.t).toString();
  plano.cortes(r.cortes);
}
function abreRuta(id) {
  const r = lasRutas().todas.find((x) => x.id === id);
  if (!r) return;
  abre(r.lugar, detalleRuta(r, rutas.doc, vista.t), r.delDia ? partes('externo') : {});
  plano.abre(id, { planeada: !enUso(r, vista.t), cortes: r.cortes });
}
function abrePlanoLima() {
  abre('Desvíos de Lima y Callao', html`<div class="tb-plano" data-plano="${TODAS}"></div><button type="button" class="tb-link" data-rutas="15">Ver las rutas de Lima en una lista</button>`, {});
  plano.abre(TODAS);
}
const abreRutas = (codigo) => abreConMapa(`rutas:${codigo}`, `Desvíos y rutas alternas${codigo ? `: ${nombreDepto(codigo.slice(0, 2))}` : ''}`, deDesvios('Desvíos y rutas alternas', lasRutas().todas, () => 'desvío o ruta alterna'), tablaRutas(lasRutas(), codigo, vista.t), partes('externo'), codigo);
const abreCierres = (codigo) => abreConMapa(`cierres:${codigo}`, `Vías cerradas y por dónde ir${codigo ? `: ${nombreDepto(codigo.slice(0, 2))}` : ''}`, [{ capa: vista.mapa.capas.transporte, lugares: deVias(lasRutas().cerradas) }], tablaCierres(lasRutas(), codigo, vista.t), partes('externo'), codigo);
const abreTema = (id) => { const t = tema(id, `v:${id}`); abre(t.titulo, t.cuerpo, t.demo); };

function abreIndicador(id) {
  const f = indicadores().find((x) => x.id === id);
  if (f) abreConMapa(`indicador:${id}`, f.ciudad ? `${f.ciudad} · ${f.titulo}` : f.titulo, f.mapa?.() || [], f.cuerpo(), f.ejemplo ? vista.demo : {}, f.zona);
}

/** Vuelve a dibujar un tema donde se esté mirando, la ventana o su subpestaña, sin mover el foco de su botón. */
function repinta(id) {
  if (!vista) return;
  const ventana = $('#detalle');
  if (!ventana.open) { dibuja(c.estado()); return; }
  if (!ventana.querySelector(`[data-${id}]`)) return;
  const marca = document.activeElement?.dataset[id];
  abreTema(id);
  if (marca) ventana.querySelector(`[data-${id}="${marca}"]`)?.focus();
}

/** Los límites del mapa se piden al abrir su pestaña y, si no llegaron, otra vez en cada vuelta. */
function pideMapa() {
  if (!vista) return;
  const cortes = pestanas.agua === 'mapa' && cortesDeAgua(vista.filas.find((f) => f.id === 'agua').lista, vista.t);
  if (cortes) limites.para(cortes.curso);
  if (pestanas.transporte === 'mapa') limites.para([]);
}

const cambia = (id) => (pestana) => {
  pestanas[id] = pestana;
  repinta(id);
  pideMapa();
};

const zonaDe = (codigo) => vista.tabla.find((z) => z.codigo === codigo || z.codigo.slice(0, 2) === codigo);

function detalleDeZona(codigo) {
  const z = zonaDe(codigo);
  if (z) abreConMapa(`zona:${codigo}`, z.nombre, deLoQueViene(vista.viene.leido), detalleZona(z, vista.dias), partes('prospectiva'), z.codigo.length === 6 ? z.codigo : z.codigo.slice(0, 2));
  else abre('Sin proyección de lluvia', html`<p>El modelo de lluvia no trae esta zona hoy.</p>`, partes('prospectiva'));
}

/** Lo que viene en un departamento, con lo que hay expuesto y la capacidad de sus agencias. */
function abreDepto(codigo) {
  abreConMapa(`viene:${codigo}`, nombreDepto(codigo), deLoQueViene(vista.viene.leido, previsto.dia), detalleDepto(codigo, delDepartamento(codigo, vista.viene.leido, previsto.dia), vista.zonas.find((z) => z.codigo === codigo), (ciudades) => detalleTabla(ciudades, vista.dias)), partes('prospectiva', 'interno'), codigo);
}

const ACCESO = 'Acceso solo para personas autorizadas.';
const motivo = (texto) => { $('#ingreso-motivo').textContent = texto; };

const DICE_SALIDA = {
  cerrando: 'Cerrando la sesión…',
  cerrada: `Sesión cerrada. ${ACCESO}`,
  otra: 'Su sesión está cerrada, pero en este navegador sigue abierta la de otra cuenta. Si nadie más la usa, recargue la página y ciérrela.',
  pendiente: 'No se pudo cerrar la sesión en el servidor: aquí ya no se ve nada, pero quien use este equipo podría volver a entrar. Se vuelve a intentar cada minuto. No lo deje hasta leer «Sesión cerrada».',
};
const cierre = salida({
  // La cuenta va con el pedido: si en este navegador ya entró otra, esa sesión no se cierra.
  pide: (signal) => pideJson('logout', {}, signal, deCuenta()),
  dice: (como) => motivo(DICE_SALIDA[como]),
  ocupado: () => ingresando,
});

function salir() {
  const { sesion, porque } = c.estado();
  c.olvida(); // primero se oculta; el servidor puede tardar
  datos.olvida();
  vigia.sigue(c.estado()); // quien sale no quiere que la página vuelva sola
  expira = null;
  dibuja(c.estado());
  $('#ingreso-error').textContent = '';
  if (sesion || porque === 'permiso') cierre.sale();
  else motivo(ACCESO);
  $('#usuario').focus();
}

/** Qué pronósticos usa un tema, para su mapa. */
const capasDe = (t) => [...new Set(t.numeros.map((x) => x.capa))].filter(Boolean);
const todosLosCasos = () => vista.contraste.lineas.flatMap((x) => x.incluye);
const casos = (lineas) => deCasos(lineas, vista.docs.interno?.sedes);
/** Cada botón de las pantallas, por su atributo data-. */
const ACCIONES = {
  todoElTexto: () => verTodo($('#detalle')),
  ...mapa.acciones,
  depto: (codigo) => (pantallaActual() === 2 ? abreDepto(codigo) : mapa.acciones.depto(codigo)),
  previsto: (capa) => prevee({ capa }),
  dia: (dia) => prevee({ dia }),
  previstos: (id) => { const t = vista.viene.temas.find((x) => x.id === id); abreConMapa(`previstos:${id}`, t.titulo, deLoQueViene(vista.viene.leido, previsto.dia, capasDe(t)), html`${enVentana(vista.viene.semana.get(id))}${detallePrevisto(t, vista.viene.leido)}`, partes('prospectiva')); },
  tema: abreUnTema,
  lista: abreLista,
  ruta: abreRuta,
  rutas: abreRutas,
  cierres: abreCierres,
  planolima: abrePlanoLima,
  ...plano.acciones,
  kpi: llevaAlMapa,
  lugares: () => abreConMapa('lugares', 'Los departamentos, por tema', deTodo(TEMAS, vista.mapa.capas), tablaLugares(vista.mapa.capas), partes('externo')),
  lugar: (codigo) => abreConMapa(`lugar:${codigo}`, nombreDepto(codigo), deTodo(TEMAS, vista.mapa.capas), detalleLugar(codigo, vista.mapa.capas), partes('externo'), codigo),
  dimension: abreTema,
  agua: cambia('agua'),
  transporte: cambia('transporte'),
  alerta: abreTema,
  bloque: abreTema,
  grupo: (k) => abreConMapa(`grupo:${k}`, 'Casos iguales', casos(vista.contraste.lineas[Number(k)].incluye), detalleGrupo(vista.contraste.lineas[Number(k)].incluye, vista.t)),
  todas: () => abreConMapa('todas', 'Todo lo que hay que verificar', casos(todosLosCasos()), detalleGrupo(todosLosCasos(), vista.t)),
  dichos: () => abreConMapa('dichos', 'Dicho por autoridades, según la prensa', deTitulares(vista.dichos), detalleDichos(vista.dichos, vista.t), partes('externo')),
  zona: detalleDeZona,
  indicador: abreIndicador,
  oficiales: () => abreConMapa('oficiales', 'Avisos oficiales, todos los peligros', deAvisos(vista.oficiales?.filas || []), detalleOficiales(vista.oficiales, vista.t), {}),
  zonas: () => abreConMapa('zonas', 'Todas las zonas', deLoQueViene(vista.viene.leido), tablaZonas(vista.zonas, vista.modelos), partes('prospectiva', 'interno')),
  tabla: () => abreConMapa('tabla', 'Probabilidad de más de 20 mm, todas las zonas', deLoQueViene(vista.viene.leido, previsto.dia, ['lluvia-viene']), detalleTabla(vista.tabla, vista.dias), partes('prospectiva')),
  medidas: () => abre('Todas las medidas', html`<ul class="tb-medidas">${vista.medidas.map(filaMedida)}</ul>`, partes('interno')),
  verificacion: () => abre('Qué significa la probabilidad', detalleVerificacion(vista.docs.prospectiva?.verificacion || [], corregida(vista.docs.prospectiva)), partes('prospectiva')),
  fuentes: () => abre('Fuentes del frente externo', detalleFuentes(vista.docs.externo, vista.t), partes('externo')),
  vencidos: () => abreConMapa('vencidos', 'Datos internos vencidos', deVencidos(vista.bloques, vista.docs.interno?.sedes, (tipo, ambito) => nombreAmbito(tipo, ambito, vista.docs.interno, zona)), detalleVencidos(vista.bloques, vista.t, (tipo, ambito) => nombreAmbito(tipo, ambito, vista.docs.interno, zona)), partes('interno')),
  sala: () => modo.cambia(),
  pausa: () => modo.pausa(),
  detiene: () => banda.pausa(),
  muestracinta: () => { propia.ponCinta(true); $('#cinta [data-detiene], #cinta .tb-cinta-via[tabindex]')?.focus(); },
  novedad: pasaNovedad,
  visto: () => { atencion.visto(); alDia(); $('#pantallas .tb-banda')?.focus({ preventScroll: true }); },
  abre: abreNovedad,
  imprimir: () => window.print(),
  ...datos.acciones,
  ...propia.acciones,
  salir,
  cerrar: () => cierraDetalle($('#detalle')),
};

/** Lo que hay detrás de una novedad: «numero:agua», «tema:servicios» o «bloque:continuidad». */
function abreNovedad(clave) {
  const [tipo, id] = clave.split(':');
  ({ numero: abreLista, tema: abreUnTema, bloque: abreTema })[tipo](id);
}
/** ¿Queda fuera de la ventana, o de la lista que se corre por dentro en una vista propia? */
function noSeVe(el) {
  const { top, bottom } = el.getBoundingClientRect(), lista = el.closest('.tb-temas, .tb-bloques')?.getBoundingClientRect();
  return [{ top: 0, bottom: window.innerHeight }, lista].some((caja) => caja && (top < caja.top - 1 || bottom > caja.bottom + 1));
}
/** Pasa a otra novedad y, si su lugar no está a la vista, lleva hasta él la página o la lista. */
function pasaNovedad(paso) {
  const el = atencion.pasa(paso);
  alDia();
  if (el && noSeVe(el)) el.scrollIntoView({ block: 'center' });
}

const nombreDepto = (codigo) => DEP_NAMES[codigo] || codigo;

function alTocar(ev) {
  const el = ev.target.closest('button, :is(path, polygon)[data-depto], g[data-lista], .tb-desvios > g, .tb-plano-rutas > g, path[data-distrito]');
  const [accion, valor] = el ? Object.entries(el.dataset)[0] || [] : [];
  if (ev.composedPath().some((x) => x.id === 'publica')) return; // por dónde pasó y no dónde está: al redibujar, el botón ya salió de la página. Lo público escucha lo suyo, y varios se llaman igual: «Borrar» de Tormentas, o un departamento del mapa del dengue
  if (ACCIONES[accion]) ACCIONES[accion](valor);
}

/** Entró otra persona sin recargar la página: lo que miraba la anterior no es su punto de partida. */
function desdeCero() {
  mapa.olvida();
  previsto = PREVISTO;
  for (const id of Object.keys(pestanas)) pestanas[id] = 'resumen';
  datos.olvida();
}
/** Con la cuenta ya reconocida: a los datos, o por qué no los ve. */
async function entra(perfil) {
  const era = cuenta;
  caido = null;
  cuenta = perfil.usuario || null;
  if (era && era !== cuenta) desdeCero();
  if (perfil.veTablero === false) { $('#ingreso-error').innerHTML = SIN_PERMISO.toString(); return; }
  expira = Date.parse(perfil.expiresAt || '') || null;
  await c.consulta();
}

/** El botón mientras se ingresa: sin esto, quien no ve respuesta lo aprieta tres veces. */
function ocupa(si) {
  const boton = $('#ingreso-form button');
  ingresando = si;
  boton.disabled = si;
  boton.textContent = si ? 'Ingresando…' : 'Ingresar';
  if (!si && document.activeElement === document.body) boton.focus();
}

const pideIngreso = (datos) => conPlazo(async (signal) => {
  const r = await pideJson('login', datos, signal);
  return { ok: r.ok, status: r.status, cuerpo: await r.json().catch(() => ({})) };
});

async function ingresar(ev) {
  ev.preventDefault();
  if (ingresando) return;
  const error = $('#ingreso-error');
  error.textContent = '';
  ocupa(true);
  cierre.suelta(); // un cierre en camino podría llegar después y llevarse la sesión que se abre ahora
  try {
    const { ok, status, cuerpo } = await pideIngreso({ username: $('#usuario').value.trim(), password: $('#clave').value });
    if (!ok) { error.textContent = cuerpo.error || `No se pudo ingresar (${status}).`; return; }
    cierre.entro();
    motivo(ACCESO);
    $('#clave').value = '';
    await vigia.vuelve(cuerpo);
  } catch (x) {
    error.textContent = x instanceof Tarda ? 'El servidor no responde. Vuelva a intentar en un minuto.' : 'Sin conexión con el servidor. Vuelva a intentar.';
  } finally {
    ocupa(false);
  }
}

const modo = sala({ redibuja: () => alDia(), expira: () => expira, pantalla: pantallaActual, siguiente: () => siguiente(acceso(), pantallaActual()), hora: ahora });

const alDia = () => { if (vista) dibuja(c.estado()); else seLee(); };

/** En papel siempre va el estilo de siempre en claro: con el oscuro saldrían letras blancas sobre blanco. Y con la hora de ahora: una
 * pantalla sin señal desde anoche no puede salir impresa como de hoy. */
function alImprimir() {
  const papel = (es) => () => { enPapel = es; alDia(); propia.aspecto(); };
  window.addEventListener('beforeprint', papel(true));
  window.addEventListener('afterprint', papel(false));
}

/** En un teléfono el tema elegido queda debajo de la cabecera y parece que no pasó nada: se baja hasta el menú de temas. */
function muestraTema() {
  const menu = $('#pantallas .tb-sub');
  if (!menu) return;
  menu.querySelector('[aria-current]').scrollIntoView({ block: 'nearest', inline: 'center' });
  if ($('#t-detalle').getBoundingClientRect().bottom > window.innerHeight / 2) menu.scrollIntoView();
}

/** A donde estaba, si volvió con Atrás, Adelante o al recargar. En la sala no: cada pantalla empieza arriba. */
function vuelveA(lugar) {
  if (!lugar || modo.activo()) return false;
  lugares.a(lugar, publico.listo(), !$('#publica').hidden);
  return true;
}

function alNavegar() {
  cierraDetalle($('#detalle')); // un enlace del detalle lleva a otra página
  const lugar = lugares.llega(); // antes de dibujar: después ya no está lo que se veía
  dibuja(c.estado());
  if (vuelveA(lugar)) return;
  lugares.suelta();
  window.scrollTo(0, 0);
  muestraTema();
}

function escucha() {
  alImprimir();
  document.addEventListener('click', alTocar);
  document.addEventListener('change', (ev) => { if (!ev.target.closest('#publica')) alElegir(ev, sitio.doc('precios')); });
  $('#detalle').addEventListener('close', () => { $('#detalle').replaceChildren(); olvida('v:'); });
  document.addEventListener('zoom-mapa', sigueAlMapa);
  escuchaA('principal', mapa.va);
  $('#ingreso-form').addEventListener('submit', ingresar);
  document.addEventListener('visibilitychange', () => { c.vuelve(); vigia.pregunta(); });
  window.addEventListener('hashchange', alNavegar);
  window.addEventListener('resize', () => { if (leer.cumple(APILADAS) !== apilada) alDia(); });
}

const pideCuenta = () => conPlazo(async (signal) => {
  const r = await fetch(`${API}me`, { signal, credentials: 'same-origin', cache: 'no-store' });
  if (!r.ok && r.status !== 401) throw new Error(String(r.status));
  return r.ok ? r.json() : null;
});

/** Alguien ingresó o salió mientras se preguntaba. */
const sobra = () => ingresando || c.estado().sesion || cierre.pendiente();
const vigia = regreso({ pide: pideCuenta, sobra, entra, recarga: () => location.reload(), visible: () => !document.hidden, conserva: () => Boolean(document.fullscreenElement) });

/** Si ya hay sesión, va directo a los datos. Si no, el ingreso: antes de eso no se pide ni se dibuja nada. */
async function retoma() {
  if (sobra()) return;
  try {
    const perfil = await pideCuenta();
    caido = null;
    if (sobra()) return;
    diceReintento();
    motivo(ACCESO);
    if (perfil) await entra(perfil);
  } catch {
    if (sobra()) return;
    motivo(ACCESO);
    caido = 'El servidor del tablero no responde';
    diceReintento();
    setTimeout(retoma, CADA); // un televisor que arranca durante un corte tiene que volver solo
  }
}

/** Dónde queda cada estación. Es un archivo del sitio: si falta, las pantallas salen igual y se completa al llegar. */
async function traeEstaciones() {
  try {
    const url = new URL('estaciones.json', import.meta.url);
    estaciones = (await conPlazo(async (signal) => (await fetch(url, { signal })).json())).estaciones;
    ponEstaciones(estaciones);
    alDia();
  } catch {
    setTimeout(traeEstaciones, CADA);
  }
}

/** Una salida que el servidor no confirmó se cierra antes de preguntar por la sesión: si no, recargar la devolvería. */
const primero = () => (cierre.pendiente() ? cierre.sale() : retoma());

/** Si no llega, la cabecera y la pestaña lo dicen y se vuelve a pedir; las pantallas no lo esperan. */
async function traeLector() {
  try {
    lector = await conPlazo(() => import('./avisos-oficiales.js'));
  } catch (x) {
    console.error('Tablero, avisos oficiales:', x);
    lector = { lee: () => SIN_LEER };
    setTimeout(traeLector, CADA);
  }
  alDia();
}

function siTarda() {
  if (vista || cierre.pendiente()) return;
  motivo('El servidor tarda en responder. Si ya había ingresado, espere un momento.');
  dibuja(c.estado());
}

async function empieza() {
  explicador({ propias: { mio: propia.explica, semaforo: (id) => explicaSemaforo(numeroDe(id)), numero: explicaUno, tema: (id) => explicaTema(temaDe(id), vista.t), prueba: explicaPrueba } });
  seLee();
  noche.addEventListener('change', () => propia.aspecto());
  escucha();
  $('#ingreso-publico').hidden = !SUBPESTANAS.length;
  const estaba = lugares.empieza(), esPublica = publico.abre(location.hash);
  $('#publica').hidden = !esPublica; // lo público no espera a la sesión ni a la API
  if (esPublica) vuelveA(estaba);
  if (cierre.pendiente()) dibuja(c.estado());
  c.empieza();
  traeEstaciones();
  traeLector();
  const lento = setTimeout(siTarda, LENTO);
  await primero();
  clearTimeout(lento);
  if (!vista) dibuja(c.estado());
  else if (!esPublica && !vuelveA(estaba)) muestraTema();
}

empieza();
