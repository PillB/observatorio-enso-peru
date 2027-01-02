// «Personalizar»: la ventana donde cada persona ordena, pliega y quita, y el estado de su vista mientras dura la visita.
// Cada cambio se ve al momento detrás de la ventana y se guarda solo; qué se puede quitar lo decide disposicion.js.
import { html } from '../lib/dom.js';
import { aligera, esAlta, esFijo, gravedad, personaliza, porQueSigue, porQueSigueBloque, recuerda } from './disposicion.js';
import { conHecho, conPendiente, deshace, mismaVista } from './deshacer.js';
import { conLectura, contrasteDe, grupoLectura, NOMBRE_LECTURA, otroTamano } from './lectura.js';
import { abreUna, conAnchos, conCintaDe, conDiseno, conEfecto, conEstilo, conFormula, conLecturaDe, conMarcas, conMetodo, conModo, conNumerosDe, conOculto, conOrden, conPeriodoDe, conPeso, conPliegue, conReparto, conTextoDe, conTodos, DE_SIEMPRE, enOrden, esLaUltima, esMia, guarda, lee, movido, original, renglones, SE_PLIEGAN, SECCION, SECCIONES, seVeDeSiempre, sinFormula } from './preferencias.js';
import { vencidos } from './paneles.js';
import { DE_BASE, disenoDe, renglonesDe, vecino } from './disenos.js';
import { bordes, conAncho, corrido, junta, partes, ponAnchos, REPARTOS, repartoDe } from './anchos.js';
import { ESTILOS, estiloDe, modoDe, MODOS } from './estilos.js';
import { EFECTOS } from './efectos.js';
import { grupoEfectos, muestra as muestraEfecto, sinMovimiento } from './efectos-vista.js';
import { grupoNivel } from './elegir-nivel.js';
import { loTapado, METODOS } from './nivel-tema.js';
import { cabenEn, conNiveles, conNumeros, enSuLugar, idsDe, numeroPor, opciones } from './elegidos.js';
import { conCampo, conLugar, deBorrador, explicaElegido, grupoDiseno, grupoNumeros, nuevoBorrador, QUEDA_UNO, queFalta } from './elegir.js';
import { calcula, tituloDe } from './formulas.js';
import { chip } from './piezas.js';
import { periodoDe, PERIODOS } from './periodo.js';
import { miniTexto } from './texto-en-pagina.js';
import { grupoTexto, textoDe } from './texto-nivel.js';
import { ARRASTRE, pantallaSuya } from './pantalla-suya.js';
import { pintor } from './redibujo.js';
import { botonVista, cajaAnchos, grupo } from './ventana-piezas.js';

const PANTALLA = { 1: 'amanecio', 2: 'viene' };
/** La vista sin lo que es solo de «Lo que viene»: plegar algo allá no cambia cómo se ve «Cómo amaneció». */
const deAmanecio = (pref) => ({ ...pref, plegadas: pref.plegadas.filter((id) => SECCIONES.amanecio.includes(id)), orden: { ...pref.orden, viene: [] } });
const NOMBRE = { amanecio: 'Cómo amaneció', viene: 'Lo que viene' };
/** Lo que se espera antes de decir un cambio: antes, la voz que lee el botón lo tapa, y cinco toques seguidos serían cinco avisos. */
const CALLA = 500;
/** Las listas que se ordenan en cada pantalla. */
const DE_CADA = { amanecio: ['amanecio', 'tarjetas', 'bloques'], viene: ['viene'] };

// --- La ventana ----------------------------------------------------------------------------------------------------

const seccionesDe = (pref, pantalla, faltan) => renglones(pref, pantalla).flat().filter((id) => !faltan.includes(id)).map((id) => ({
  lista: pantalla, id, nombre: SECCION[id],
  nota: SE_PLIEGAN.includes(id) ? html`<label class="tb-plegar"><input type="checkbox" data-casilla="plegadas:${id}" aria-label="Plegada: ${SECCION[id]}" ${pref.plegadas.includes(id) ? html`checked` : ''} ${esLaUltima(pref.plegadas, id) ? html`disabled title="Es la única abierta"` : ''}> Plegada</label>` : '',
}));

/** Los elementos de una lista en el orden de la persona, con su casilla y lo que hay que saber antes de quitarlos. */
function elementos(lista, cosas, ids, pref, nota) {
  const ocultos = pref.ocultos[lista] || {}, por = new Map(cosas.map((x) => [x.id, x]));
  return enOrden(ids, pref.orden[lista]).filter((id) => por.has(id)).map((id) => ({ lista, id, nombre: por.get(id).titulo, casilla: { puesta: !(id in ocultos) }, nota: nota(por.get(id), id in ocultos, ocultos[id]) }));
}

const nota = (id, oculto, porque) => (esFijo(id) ? html`<span class="tb-porque">se ve siempre</span>` : oculto && porque ? html`<span class="tb-porque">se ve igual: ${porque}</span>` : '');
const notaTema = (altos) => (f, oculto, peso) => html`${nota(f.id, oculto, porQueSigue(f, altos, peso))}${chip(f.chip, f.palabra)}`;
const notaBloque = (b, oculto, peso) => html`${nota(b.id, oculto, porQueSigueBloque(b, peso))}${b.vencidos ? chip('vencido', vencidos(b.vencidos)) : ''}`;

function listas(v, pref, altos, ids) {
  return html`${grupo('Los cinco temas', 'Lo rojo y lo naranja va arriba y no se quita, y un peligro sin dato tampoco. Lo demás, como usted lo ponga.', elementos('tarjetas', v.temas, ids, pref, notaTema(altos)))}
    ${v.bloques ? grupo('Bloques de «Frente interno»', 'Un bloque que quitó vuelve solo cuando sus datos vencen.', elementos('bloques', v.bloques, v.bloques.map((b) => b.id), pref, notaBloque)) : ''}`;
}

/** Las secciones abiertas de cada renglón del diseño: solo las que van juntas se reparten el ancho. */
const deVecinas = (pref, diseno = pref.diseno) => renglonesDe(disenoDe(diseno), renglones(pref, 'amanecio')).map((ids) => ids.filter((id) => !pref.plegadas.includes(id)));
const partesDe = (pref, ids, diseno = pref.diseno) => partes(ids, pref.anchos, disenoDe(diseno).normal);

function grupoAnchos(pref, apilada, faltan) {
  if (apilada) return '';
  const va = repartoDe(pref.plegadas, pref.anchos), { fijo } = disenoDe(pref.diseno), son = fijo ? [] : deVecinas(pref).filter((x) => x.length > 1).flatMap((x) => Object.entries(partesDe(pref, x)));
  return cajaAnchos({
    nota: fijo ? 'Elija una vista. En este diseño los bordes no se arrastran: la tabla necesita todo su ancho.' : ARRASTRE,
    repartos: REPARTOS.filter((r) => faltan.every((id) => r.plegadas.includes(id))), va, son, nombre: SECCION,
  });
}

/** El cuadrado, el rombo, la barra y el círculo. De siempre no se ven: el color de cada número sale al pasar por él y en su «i». */
const grupoMarcas = (pref) => html`<section class="tb-grupo-p"><h3>Marcas de color</h3>
    <label class="tb-ver"><input type="checkbox" data-marcas ${pref.marcas ? html`checked` : ''}> <span>Mostrar una marca de color junto a cada número</span></label>
    <p class="tb-nota" data-desde="3">Cuadrado rojo, rombo ámbar o naranja, barra amarilla y círculo verde. Rellena, la pone un aviso oficial; en contorno, el equipo. Sin marcas, el color de un número y quién lo pone salen al pasar por él y en su «i». Esta elección también vale en el Modo sala. En papel salen siempre.</p></section>`;

/** La cinta del pie. Oculta, la cabecera sigue diciendo cuántos rojos hay. */
const grupoCinta = (pref) => html`<section class="tb-grupo-p"><h3>Cinta de avisos</h3>
    <label class="tb-ver"><input type="checkbox" data-vecinta aria-describedby="ve-cinta" ${pref.cinta ? html`checked` : ''}> <span>Mostrar abajo la cinta de avisos y eventos en rojo</span></label>
    <p class="tb-nota" id="ve-cinta" data-desde="3">Sin ella, arriba queda cuántos hay en rojo; al tocar ese número, vuelve. En el Modo sala se ve siempre. Para detenerla sin ocultarla está su botón «Detener».</p></section>`;

const elige = (clase, x, es) => html`<label class="tb-diseno"><input type="radio" name="${clase}" data-${clase}="${x.id}" ${x.id === es ? html`checked` : ''}> <span><strong>${x.nombre}</strong>${x.nota ? html` <small data-desde="2">${x.nota}</small>` : ''}</span></label>`;
/** El estilo y el modo. ``sitio``: el modo elegido en el resto del sitio. */
const grupoAspecto = (pref, sitio) => html`<section class="tb-grupo-p"><h3>Aspecto</h3><p class="tb-nota" data-desde="3">Cambia los colores de fondo, las letras y las formas de todo el Tablero, también en el Modo sala. Los números, el semáforo y lo que significa no cambian. En papel sale siempre el de siempre.</p>
    <div class="tb-disenos" role="radiogroup" aria-label="Estilo">${ESTILOS.map((e) => elige('estilo', e, pref.estilo))}</div>
    <div class="tb-disenos tb-modos" role="radiogroup" aria-label="Claro u oscuro">${MODOS.map((m) => elige('modo', m, modoDe(pref.modo, sitio)))}</div></section>`;

function ventana({ v, pref, guardada, faltan, altos, ids, pantalla, apilada, deshecho, aviso, borrador, sitio, pide }) {
  const amanecio = pantalla === 'amanecio';
  return html`<header class="tb-dialogo-cab"><h2 id="personalizar-titulo" tabindex="-1">Personalizar «${NOMBRE[pantalla]}»</h2><button type="button" class="tb-btn" data-listo>Listo</button></header>
    <div class="tb-dialogo-cuerpo">
      <p data-desde="3">Cada cambio se ve al momento y se guarda solo en este navegador, también después de salir: quien lo use después encontrará esta vista. No cambia los datos ni lo que se ve en otros equipos. La hoja impresa y el Modo sala no la siguen, salvo las marcas de color y, en la sala, el aspecto, los efectos y, de «Lectura», el contraste y el movimiento.</p>
      ${aviso ? html`<p class="tb-aviso">${aviso}</p>` : ''}
      ${grupoTexto(pref)}
      ${grupoAspecto(pref, sitio)}
      ${grupoLectura(pref.lectura, pide)}
      ${amanecio ? html`${grupoDiseno(pref)}${grupoNumeros(v.temas, { filas: v.filas, ahora: v.t, pref, borrador })}${grupoNivel(conNumeros(v.temas, v.filas, pref), pref)}` : ''}
      ${grupoCinta(pref)}
      ${grupoMarcas(pref)}
      ${amanecio ? grupoEfectos(pref, sinMovimiento()) : ''}
      ${amanecio ? grupoAnchos(pref, apilada, faltan) : ''}
      ${grupo('Secciones', apilada ? 'De arriba abajo.' : 'De izquierda a derecha y de arriba abajo. Una sección plegada deja su ancho a las demás.', seccionesDe(pref, pantalla, faltan))}
      ${amanecio ? listas(v, pref, altos, ids) : ''}
    </div>
    <footer class="tb-dialogo-pie"><button type="button" class="tb-btn" data-deshacer ${mismaVista(guardada, deshecho) ? html`aria-disabled="true"` : ''}>Deshacer estos cambios</button><button type="button" class="tb-btn" data-siempre ${seVeDeSiempre(guardada) && !aviso ? html`aria-disabled="true"` : ''}>Volver a la vista original</button></footer>`;
}

/** Qué diseño y cuántos temas con números propios lleva la vista de «Cómo amaneció». */
function suyos({ diseno, numeros, niveles, anchos, texto }) {
  const n = Object.keys(numeros).length, c = Object.keys(niveles).length;
  return [diseno !== DE_BASE && `diseño «${disenoDe(diseno).nombre}»`, texto !== DE_SIEMPRE.texto && `texto «${textoDe(texto).nombre}»`, n && `números propios en ${n} ${n === 1 ? 'tema' : 'temas'}`, c && `color propio en ${c} ${c === 1 ? 'tema' : 'temas'}`, Object.keys(anchos).length > 0 && 'anchos propios'].filter(Boolean);
}

/** El valor que acaba de dibujarse en una lista o en el control de texto. */
const elValor = (x) => (x.type === 'range' ? x.getAttribute('value') : x.querySelector('[selected]')?.value ?? '');

// --- El estado de la vista ------------------------------------------------------------------------------------------

/**
 * ``dialogo``: la ventana, con ``.tb-pinta`` y ``[role=status]`` adentro: con ella abierta, el lector de pantalla no oye lo de
 * afuera. ``ids``: los temas de «Frente externo», en el orden de siempre. ``pantalla``: la que se mira. ``apilada``: si las secciones
 * van una debajo de otra.
 */
export function personal({ dialogo, redibuja, pantalla, apilada, ids, almacen = () => localStorage, reloj = globalThis, ventanaDe = globalThis, raiz = null, aspecto = () => {}, sitio = () => null, pide = () => ({}), papel = () => false }) {
  let { valor: pref, aviso } = lee(almacen);
  let guardada = pref, pendiente = false; // lo último que se supo guardado, y si lo de aquí tiene algo que el navegador no dejó guardar
  let hechos = []; // lo que se cambió con la ventana abierta, para deshacerlo
  let altos = new Map(), entera = null, fuera = { temas: [], bloques: [] }, espera = null, desde = null, porDecir = '';
  let prueba = null, borrador = null; // el diseño que se está comparando y la fórmula a medio armar: ninguno se guarda
  let otra = null; // la pantalla aparte que se está viendo, si declara sus secciones (pantalla-suya.js): entonces la ventana es la suya
  let llegada = null, vieja; // la hora del último dato, y la del que había cuando otra pestaña cambió la vista
  /** Las secciones que su cuenta no incluye. El permiso manda sobre la vista guardada: cuentan como plegadas y no se nombran en ninguna parte.
   * Lo guardado no se toca: en este navegador puede entrar después una cuenta que sí las tiene. */
  const faltan = () => (entera?.sinInterno ? ['adentro'] : []);
  const enUso = (p = pref) => (faltan().length ? { ...p, plegadas: [...abreUna([...new Set([...p.plegadas, ...faltan()])])] } : p);
  const cuerpo = pintor(dialogo.querySelector('.tb-pinta')), voz = dialogo.querySelector('[role=status]');

  function pinta() {
    if (!dialogo.open) return;
    const cual = PANTALLA[pantalla()];
    if (!otra && (!entera || !cual)) { dialogo.close(); return; }
    cuerpo.pinta((otra ? otra.ventana({ aviso, aspecto: html`${grupoAspecto(pref, sitio())}${grupoTexto(pref)}${grupoLectura(pref.lectura, pide())}`, nada: mismaVista(pref, deshace(pref, hechos)) }) : ventana({ v: entera, pref: enUso(), guardada: pref, faltan: faltan(), altos, ids, pantalla: cual, apilada: apilada(), deshecho: deshace(pref, hechos), aviso, borrador, sitio: sitio(), pide: pide() })).toString());
    // La casilla que alguien tocó ya no mira su atributo: sin esto, «Deshacer» no la devuelve. El control de texto, igual.
    for (const x of dialogo.querySelectorAll('input')) x.checked = x.hasAttribute('checked');
    for (const x of dialogo.querySelectorAll('input[type=range], select')) x.value = elValor(x);
  }

  /** Todo cambio parte de lo guardado: otra pestaña pudo cambiarlo y su aviso venir en camino. Si lo cambió, el dato de aquí es viejo. */
  function relee() {
    const era = JSON.stringify(pref), dijo = aviso, leido = lee(almacen);
    if (leido.sinAcceso) return; // vale lo último que se supo
    pref = pendiente ? conPendiente(leido.valor, guardada, pref) : leido.valor;
    guardada = leido.valor;
    aviso = pendiente ? aviso : leido.aviso;
    if (JSON.stringify(pref) !== era) vieja = llegada;
    if (aviso && aviso !== dijo) porDecir = aviso;
  }

  /** La pantalla aparte se dibuja sola. El aspecto también: sin sesión o sin datos, ``redibuja`` no llega a ponerlo. */
  function alOtra() {
    if (!otra) return;
    aspecto(pref);
    otra.dibuja();
    pinta();
  }

  /** Guarda la vista y devuelve qué decir si no se pudo. */
  function escribe() {
    const falla = guarda(almacen, pref);
    pendiente = Boolean(falla);
    if (!falla) guardada = pref;
    return falla;
  }

  /** ``como``: de la vista de ahora a la nueva. */
  function cambia(como, dicho = '') {
    const era = aviso;
    relee();
    const de = pref;
    pref = como(de);
    if (dialogo.open) hechos = conHecho(hechos, de, pref);
    aviso = escribe();
    redibuja();
    alOtra();
    if (aviso && aviso !== era) porDecir = aviso;
    if (dicho || porDecir) dice(dicho);
  }

  /** Dice un cambio cuando la persona deja de tocar: solo el último, para no leer cinco lugares seguidos. Si además no se pudo
   * guardar, también. */
  function dice(texto) {
    voz.textContent = '';
    reloj.clearTimeout(espera);
    espera = reloj.setTimeout(() => { voz.textContent = [texto, porDecir].filter(Boolean).join(' '); desde = null; porDecir = ''; }, CALLA);
  }

  /** El orden de una lista en la vista ``p``. Un tema y una sección pueden llamarse igual por dentro: ``lluvia`` es de las dos. */
  const orden = (lista, p = pref) => (lista === 'tarjetas' ? enOrden(ids, p.orden.tarjetas)
    : lista === 'bloques' ? enOrden((entera.bloques || []).map((b) => b.id), p.orden.bloques) : renglones(p, lista).flat().filter((id) => !faltan().includes(id)));
  const suyo = (lista, id) => (lista === 'tarjetas' ? entera.temas : entera.bloques).find((x) => x.id === id);
  const nombreDe = (lista, id) => (SECCIONES[lista] ? SECCION[id] : suyo(lista, id).titulo);

  function mueve(cual) {
    const [lista, id, pasos] = cual.split(':'), paso = Number(pasos);
    relee();
    const era = orden(lista);
    const es = movido(era, id, paso);
    if (es.join() === era.join()) return;
    if (desde?.id !== id) desde = { id, lugar: era.indexOf(id) + 1 };
    const { lugar } = desde;
    cambia((p) => conOrden(p, lista, es, orden(lista, DE_SIEMPRE)));
    dialogo.querySelector(`[data-mueve="${cual}"]`)?.closest('li').scrollIntoView({ block: 'nearest' });
    dice(`${nombreDe(lista, id)}: ahora ${orden(lista).indexOf(id) + 1} de ${es.length}, antes ${lugar}.`);
  }

  /** Con cuánto pesa hoy se quita: así se sabe si después empeora. */
  function pesoDe(lista, id) {
    const x = suyo(lista, id);
    return lista === 'tarjetas' && esAlta(x) ? 2 : gravedad(x);
  }
  const porQue = (lista, id, peso) => (lista === 'tarjetas' ? porQueSigue(suyo(lista, id), altos, peso) : porQueSigueBloque(suyo(lista, id), peso));

  function casilla({ dataset, checked }) {
    if (otra) { otra.casilla(dataset.casilla, checked); return; }
    const [lista, id] = dataset.casilla.split(':');
    if (lista === 'plegadas') { cambia((p) => conPliegue(p, id, checked)); return; }
    const peso = checked ? null : pesoDe(lista, id), porque = checked ? '' : porQue(lista, id, peso);
    cambia((p) => conOculto(p, lista, id, peso));
    if (porque) dice(`${nombreDe(lista, id)} se ve igual: ${porque}.`); // la casilla quedó vacía y el tema sigue ahí
  }

  // --- Los números y las fórmulas ---

  const temaDe = (id) => entera.temas.find((t) => t.id === id);
  const deSiempre = (id) => temaDe(id).numeros.map((x) => x.id);
  const puestos = (id, p = pref) => idsDe(temaDe(id), opciones(temaDe(id), entera.filas, p.formulas), p.numeros[id]).ids;

  /** Pone un número en un lugar del tema; vacío, lo quita. */
  function eligeNumero({ dataset, value }) {
    const [tema, k] = dataset.numero.split(':'), era = puestos(tema)[Number(k)];
    let puso = false;
    cambia((p) => { const ids = enSuLugar(puestos(tema, p), era, value, cabenEn(temaDe(tema))); puso = Boolean(ids); return ids ? conNumerosDe(p, tema, ids, deSiempre(tema)) : p; });
    dice(`${puso ? '' : 'No se cambió: esa lista ya es otra en otra pestaña. '}${temaDe(tema).titulo}: ${puestos(tema).length} ${puestos(tema).length === 1 ? 'número' : 'números'}.`);
  }
  /** Quita un número, por su nombre y no por su lugar. El botón se va con él: el teclado sigue en el que quedó en su sitio. */
  function saca(cual) {
    const [tema, id] = cual.split(':'), { titulo } = temaDe(tema), k = puestos(tema).indexOf(id);
    let quedan = null;
    cambia((p) => { const son = puestos(tema, p); quedan = son.length > 1 ? enSuLugar(son, id, '', cabenEn(temaDe(tema))) : null; return quedan ? conNumerosDe(p, tema, quedan, deSiempre(tema)) : p; });
    const botones = [...dialogo.querySelectorAll(`[data-saca^="${tema}:"]`)];
    (botones[k] || botones.at(-1))?.focus();
    const son = puestos(tema).length;
    dice(quedan ? `${titulo}: se quitó. ${son === 1 ? 'Queda 1 número' : `Quedan ${son} números`}.` : `${titulo}: ${puestos(tema).includes(id) ? `no se quitó. ${QUEDA_UNO}` : 'ese número ya no estaba: lo cambió otra pestaña'}.`);
  }
  /** Cuánto texto llevan las tarjetas. Al arrastrar avisa por cada píxel: solo cuenta un nivel distinto. */
  function cuantoTexto({ value }) {
    const { nivel, nombre } = textoDe(Number(value));
    if (nivel !== pref.texto) cambia((p) => conTextoDe(p, nivel), `Texto: ${nombre.toLowerCase()}.`);
  }
  /** Cómo queda el color de un tema después de tocar su cálculo: cambia detrás de la ventana. */
  function diceColor(tema, antes) {
    const { color } = conNiveles(conNumeros([temaDe(tema)], entera.filas, pref), pref)[0];
    dice(`${temaDe(tema).titulo}: ${antes} Su color: ${color.palabra.toLowerCase()}.${loTapado(color) ? ` Ojo: ${loTapado(color)}.` : ''}`);
  }
  function metodo({ dataset, value }) {
    cambia((p) => conMetodo(p, dataset.metodo, value));
    diceColor(dataset.metodo, `${METODOS[value].nombre}.`);
  }
  function peso({ dataset, value }) {
    const [tema, id] = dataset.peso.split(':');
    cambia((p) => conPeso(p, tema, id, Number(value)));
    diceColor(tema, Number(value) ? 'cuenta.' : 'no cuenta.');
  }
  function campo({ dataset, value }) {
    borrador = dataset.campo === 'nivel' ? conCampo(borrador, 'limite', value) : conCampo(borrador, dataset.campo, value);
    alArmar();
  }
  /** El resultado se dice cuando la persona deja de tocar: cambia en la ventana, lejos de donde está el teclado. */
  function alArmar() {
    pinta();
    const f = deBorrador(borrador), x = f && calcula(f, entera.filas);
    dice(x ? `Resultado: ${x.grande} ${x.que}.` : 'Todavía falta algo para calcularlo.');
  }
  function arma(tema) {
    borrador = borrador?.tema === tema ? null : nuevoBorrador(tema);
    pinta();
    if (borrador) dialogo.querySelector('[data-campo]').focus();
  }
  /** La fórmula armada se guarda y se pone en su tema: en el primer lugar libre o, si no hay, en el último. */
  function agrega(tema) {
    const f = deBorrador(borrador);
    if (!f) { dice(`No se agregó. ${queFalta(borrador)}`); return; }
    let id = '';
    cambia((p) => {
      const con = conFormula(p, f);
      ({ id } = con);
      return id ? conNumerosDe(con.pref, tema, [...puestos(tema, p).slice(0, cabenEn(temaDe(tema)) - 1), id], deSiempre(tema)) : p;
    });
    if (!id) { dice(`Ya armó ${pref.formulas.length} indicadores: borre uno para agregar otro.`); return; }
    borrador = null;
    pinta();
    dialogo.querySelector(`[data-arma="${tema}"]`).focus();
    dice(`Agregado a ${temaDe(tema).titulo}: ${tituloDe(f)}.`);
  }
  function borra(id) {
    const { medida, ...f } = pref.formulas.find((x) => x.id === id);
    cambia((p) => sinFormula(p, id));
    dialogo.querySelector('h2').focus();
    dice(`Borrado: ${tituloDe({ medida, ...f })}. Su lugar quedó libre. Con «Deshacer estos cambios» vuelve, mientras no cierre esta ventana.`);
  }

  /** Le da a una sección lo que le quita a la de al lado: la que sigue o, si es la última, la anterior. */
  function ensancha(cual) {
    const [id, paso] = cual.split(':');
    const suyas = (p) => deVecinas(enUso(p)).find((x) => x.length > 1 && x.includes(id));
    cambia((p) => {
      const van = suyas(p);
      if (!van) return p; // otra pestaña la plegó
      const k = van.indexOf(id), son = partesDe(p, van);
      return conAnchos(p, junta(p.anchos, conAncho(son, id, van[k + 1] ?? van[k - 1], son[id] + Number(paso)), disenoDe(p.diseno).normal));
    });
    if (suyas(pref)) dice(`${SECCION[id]}: ${Math.round(partesDe(pref, suyas(pref))[id])} de 100.`);
  }
  /** ``paso``: qué borde se movió y cuánto; null, vuelve al ancho normal. */
  function mueveBorde(paso) {
    cambia((p) => {
      const diseno = prueba || p.diseno, van = paso && deVecinas(enUso(p), diseno).find((x) => x.includes(paso.id)), nuevos = paso ? corrido(partesDe(p, van || [], diseno), paso) : {};
      return nuevos ? conAnchos(p, junta(p.anchos, nuevos, disenoDe(diseno).normal)) : p;
    });
  }
  if (raiz) {
    bordes({ raiz, lee: (ids) => partesDe(pref, ids, prueba || pref.diseno), guarda: mueveBorde, pliega: (id) => { cambia((p) => conPliegue(p, id, true)); raiz.querySelector(`[data-pliega="${id}"]`)?.focus(); } });
  }

  /** Comparar cambia lo que se ve y nada más: se guarda solo al decir «Quedarme con este». */
  function compara(id) {
    prueba = id;
    redibuja();
  }
  const alBoton = () => { redibuja(); conFoco(); };

  /** Una opción de lectura, por su casilla. */
  function lee1({ dataset, checked }) {
    const que = dataset.lectura, valor = { contraste: () => contrasteDe(checked, Boolean(pide().contraste)), letra: () => checked && 'legible', espacio: () => checked && 'mas', quieto: () => checked }[que]();
    cambia((p) => conLecturaDe(p, conLectura(p.lectura, que, valor)), `${NOMBRE_LECTURA[que][0]}: ${checked ? 'sí' : 'no'}.`);
  }
  function agranda(paso) {
    cambia((p) => conLecturaDe(p, conLectura(p.lectura, 'tamano', otroTamano(p.lectura, Number(paso)))));
    dialogo.querySelector(`[data-agranda="${paso}"]`)?.scrollIntoView({ block: 'nearest' }); // con otra letra, la ventana se acomoda
    dice(`Letra al ${pref.lectura.tamano || 100} %.`);
  }
  /** Prender uno lo muestra en el ejemplo: en la pantalla puede no cambiar nada en horas. */
  function efecto({ dataset, checked }) {
    const { nombre } = EFECTOS.find((x) => x.id === dataset.efecto);
    cambia((p) => conEfecto(p, dataset.efecto, checked), `${nombre}: ${checked ? 'prendido' : 'apagado'}.`);
    if (checked) muestraEfecto(dialogo, dataset.efecto === 'fuerte' ? pref.efectos : [dataset.efecto, ...pref.efectos.filter((x) => x === 'fuerte')]);
  }

  const ponCinta = (si) => cambia((p) => conCintaDe(p, si), si ? 'Se ve la cinta de avisos.' : 'Cinta de avisos oculta.');
  const tocaCampo = (el) => (otra ? otra.mando('campo', el) : campo(el));
  /** Qué hace cada control de la ventana al cambiar, por su atributo. */
  const AL_CAMBIAR = {
    casilla,
    marcas: ({ checked }) => cambia((p) => conMarcas(p, checked), checked ? 'Se ven las marcas de color.' : 'Ya no se ven las marcas de color.'),
    vecinta: ({ checked }) => ponCinta(checked),
    estilo: ({ dataset }) => cambia((p) => conEstilo(p, dataset.estilo), `Estilo: ${estiloDe(dataset.estilo).nombre}.`),
    modo: ({ dataset }) => cambia((p) => conModo(p, dataset.modo), `${MODOS.find((m) => m.id === dataset.modo).nombre}.`),
    efecto,
    numero: (el) => (otra ? otra.mando('numero', el) : eligeNumero(el)),
    lectura: lee1,
    campo: tocaCampo,
    metodo: (el) => (otra ? otra.mando('metodo', el) : metodo(el)),
    peso,
    reparto: ({ dataset }) => { if (otra) { otra.reparto(dataset.reparto); return; } const r = REPARTOS.find((x) => x.id === dataset.reparto); cambia((p) => conReparto(p, { ...r, plegadas: [...r.plegadas.filter((id) => !faltan().includes(id)), ...faltan().filter((id) => p.plegadas.includes(id))] }), `${r.nombre}.`); },
    diseno: ({ dataset }) => cambia((p) => conDiseno(p, dataset.diseno), `Diseño: ${disenoDe(dataset.diseno).nombre}.`),
    donde: (el) => { if (otra) { otra.mando('donde', el); return; } const { dataset, checked } = el; borrador = conLugar(borrador, dataset.donde, checked); alArmar(); },
  };

  /** El botón que la persona acaba de usar ya no está: el teclado sigue desde «Personalizar» y no desde el principio. */
  function conFoco() {
    const doc = dialogo.ownerDocument;
    if (!doc.activeElement || doc.activeElement === doc.body) doc.querySelector(`${otra ? '#publica ' : ''}[data-personalizar="boton"]`)?.focus();
  }

  /** Devuelve lo que se quitó de una lista y sigue desde lo primero que volvió. Si nada volvió porque todo estaba a la vista, desde lo
   * último: el botón está al pie, y en un teléfono ir a la cabecera, o a un tema que nunca se fue, sube toda la página. */
  function muestra(lista) {
    const volvieron = fuera[lista === 'tarjetas' ? 'temas' : lista];
    cambia((p) => conTodos(p, lista));
    const filas = [...dialogo.ownerDocument.querySelectorAll(lista === 'tarjetas' ? '[data-tema]' : '[data-bloque]')];
    (filas.find((x) => volvieron.includes(x.dataset.tema || x.dataset.bloque)) || filas.at(-1)).focus();
  }

  /** Lo que se quitó pesando algo y hoy no pesa se anota, también en lo que «Deshacer» devuelve. Solo con un dato que llegó después de
   * que otra pestaña cambiara la vista: la que quedó atrás no pide datos, y con su verde de hace horas deshacía lo que en la otra se
   * acababa de quitar en amarillo. */
  function calma(v) {
    const menos = (p) => aligera(p, v, altos);
    if (llegada === vieja) return;
    hechos = hechos.map((par) => par.map(menos));
    if (menos(pref) === pref) return;
    relee();
    if (llegada === vieja) return; // la cambió otra pestaña y su aviso viene en camino
    pref = menos(pref);
    const leido = pendiente ? '' : aviso; // nadie tocó nada: lo que no se pudo leer se sigue diciendo
    aviso = escribe() || leido;
  }

  /** También en la sala, donde nadie puede pasar por un número para ver su color. Lo que se ve o no lo decide tablero.css. */
  const ponMarcas = () => { raiz?.classList.toggle('tb-marcas', pref.marcas); aspecto(pref); };

  function abre() {
    if (prueba) compara(null); // la ventana marca y cambia lo guardado: con otro diseño a la vista, elegir uno no se veía
    hechos = [];
    borrador = null;
    voz.textContent = '';
    dialogo.showModal();
    pinta();
    dialogo.querySelector('h2').focus();
  }

  dialogo.addEventListener('close', () => { if (!dialogo.open) { otra?.cierra(); cuerpo.borra(); conFoco(); } }); // nombra temas y bloques con su nivel: cerrada no queda nada
  dialogo.addEventListener('change', (ev) => { const [que] = Object.keys(ev.target.dataset); AL_CAMBIAR[que]?.(ev.target); });
  dialogo.addEventListener('input', (ev) => { if (ev.target.type === 'number' && ev.target.dataset.campo) tocaCampo(ev.target); if ('texto' in ev.target.dataset) cuantoTexto(ev.target); }); // el resultado sigue lo que se escribe
  ventanaDe.addEventListener('storage', (ev) => { if (esMia(ev)) { relee(); vieja = llegada; redibuja(); alOtra(); } }); // lo cambió otra pestaña

  /** Qué tienen de propio las secciones de una pantalla. */
  function deSecciones(cual) {
    const n = cual === 'amanecio' ? fuera.temas.length + fuera.bloques.length : 0, p = pref.plegadas.filter((id) => SECCIONES[cual]?.includes(id) && !faltan().includes(id) && !DE_SIEMPRE.plegadas.includes(id)).length;
    return [p && `${p}\u00a0${p === 1 ? 'plegada' : 'plegadas'}`, n && `${n}\u00a0${n === 1 ? 'quitado' : 'quitados'}`, (DE_CADA[cual] || []).some((l) => pref.orden[l]?.length) && 'orden propio'].filter(Boolean);
  }

  /** Lo que baja solo, sin que nadie toque nada: se anota y no se dice. */
  function anota(como) {
    hechos = hechos.map((par) => par.map(como)); // si no, «Deshacer» creería que lo cambió otra pestaña
    if (mismaVista(como(pref), pref)) return;
    relee();
    pref = como(pref);
    aviso = escribe() || aviso;
  }
  /** Empieza la pantalla aparte ``sub`` en ``caja``. Devuelve lo que su módulo usa para dibujar (docs/tablero/subpestanas.md). */
  function empiezaOtra(sub, caja) {
    otra = pantallaSuya({ sub, caja, papel, apilada, pref: () => pref, aviso: () => aviso, cambia, anota, dice, abre, alDia: pinta, dialogo });
    return otra.vista;
  }
  function terminaOtra() {
    if (!otra) return;
    otra.suelta();
    otra = null;
    if (dialogo.open) dialogo.close();
  }

  aspecto(pref); // antes de ingresar ya se ve con su estilo

  return {
    /** El estilo y el modo de ahora. */
    aspecto: () => { aspecto(pref); otra?.dibuja(); },
    empiezaOtra,
    terminaOtra,
    /** Cómo eligió leer: se aplica también en el ingreso, antes de que haya una vista. */
    lectura: () => pref.lectura,
    /** Cada dibujo, también en la sala: qué estuvo en alerta y qué dejó de estarlo. En la sala nadie ve esta vista, pero lo que pasa
     * mientras tanto cuenta al volver. ``cuando``: la hora del último dato que llegó. */
    sigue(v, cuando) {
      entera = v;
      llegada = cuando;
      altos = recuerda(v.temas, altos);
      calma(v);
      ponMarcas();
    },
    /** La vista que se dibuja, a partir de la completa. */
    vista(v) {
      const suya = personaliza(v, enUso(), { altos, ids });
      // Solo los nombres: lo de adentro no puede quedar en la memoria de la página después de salir.
      fuera = Object.fromEntries(Object.entries(suya.quitado).map(([lista, x]) => [lista, x.fuera.map((y) => y.id)]));
      pinta();
      ponMarcas();
      const diseno = disenoDe(prueba || pref.diseno), { disposicion } = suya;
      if (raiz && !raiz.classList.contains('tb-arrastra')) ponAnchos(raiz, Object.assign({}, ...deVecinas(enUso(), diseno.id).map((ids) => partesDe(pref, ids, diseno.id)))); // a medio arrastrar no se mueve
      return {
        ...suya, texto: pref.texto, suyos: Object.keys(pref.numeros).length > 0, temas: conNiveles(conNumeros(suya.temas, v.filas, pref), pref), diseno, compara: prueba, desglose: diseno.desglose ? v.filas : null,
        disposicion: { ...disposicion, propia: !seVeDeSiempre(deAmanecio(pref)), amanecio: renglonesDe(diseno, disposicion.amanecio), normal: diseno.normal, quieta: Boolean(prueba), ...(diseno.fijo && { anchos: null }) },
      };
    },
    /** Lo que dice la cabecera si la vista no es la de siempre: una captura enviada a otro lleva el aviso. El estilo no va: no cambia qué se ve ni qué dice. */
    marca() {
      const cual = PANTALLA[pantalla()], que = [...(cual === 'amanecio' ? suyos(pref) : []), pref.marcas && 'marcas de color', !pref.cinta && 'sin la cinta de avisos', ...deSecciones(cual)].filter(Boolean);
      return que.length ? botonVista(que) : '';
    },
    efectos: () => pref.efectos,
    /** ¿Se ve la cinta de avisos? */
    cinta: () => pref.cinta,
    ponCinta,
    /** Qué periodo se mira. */
    periodo: () => pref.periodo,
    /** Los cuatro periodos, para la cabecera. */
    periodos: () => html`<div class="tb-periodo" role="group" aria-label="Qué periodo se mira">${PERIODOS.map((p) => html`<button type="button" data-periodo="${p.id}" aria-pressed="${String(p.id === pref.periodo)}">${p.nombre}</button>`)}</div>`,
    /** En la sala: cuál se mira, en palabras, y el botón que pasa al siguiente. */
    periodoDicho: () => html`<span class="tb-nota tb-clave">${periodoDe(pref.periodo).nombre}</span>`,
    otroPeriodo() {
      const { id, nombre } = PERIODOS[(PERIODOS.findIndex((p) => p.id === pref.periodo) + 1) % PERIODOS.length];
      return html`<button type="button" class="tb-btn" data-periodo="${id}">Ver ${nombre.toLowerCase()}</button>`;
    },
    /** El botón de la ventana; en una pantalla sin ella, el control de texto. */
    boton: () => (PANTALLA[pantalla()] ? html`<button type="button" class="tb-btn" data-personalizar="boton">Personalizar</button>` : miniTexto(pref.texto)),
    texto: () => pref.texto,
    /** Lo eligió en el control de una página. */
    ponTexto: (nivel) => { cuantoTexto({ value: nivel }); },
    avisos: () => (aviso ? [aviso] : []),
    /** Qué quiere decir el número elegido ``id``, para la explicación que sale al tocarlo; null si ya no está. */
    explica(id) {
      const x = entera && numeroPor(id, entera.filas, pref.formulas);
      return x ? explicaElegido(x, entera.t) : null;
    },
    /** El número elegido o armado por la persona con ese id, calculado con ``filas``; null si es uno de los de siempre. */
    numero: (id, filas) => numeroPor(id, filas, pref.formulas),
    /** Un tema para su ventana: primero los números de la persona y después los que no se ven en la tarjeta. */
    conSuyos: (t, filas) => conNiveles(conNumeros([t], filas, pref), pref)[0],
    cierra() { entera = null; prueba = null; pinta(); },
    acciones: {
      personalizar: abre,
      listo: () => dialogo.close(),
      deshacer: () => { const son = hechos; cambia((p) => deshace(p, son), 'Deshecho: se quitó lo que cambió en esta ventana.'); hechos = []; pinta(); },
      siempre: () => cambia(otra ? otra.original : original, 'Volvió la vista original.'),
      periodo: (id) => cambia((p) => conPeriodoDe(p, id), `Se mira: ${PERIODOS.find((p) => p.id === id).nombre.toLowerCase()}.`),
      ejemplo: () => muestraEfecto(dialogo, pref.efectos),
      ensancha: (x) => (otra ? otra.ensancha(x) : ensancha(x)),
      agranda,
      arma: (x) => (otra ? otra.mando('arma', x) : arma(x)),
      agrega: (x) => (otra ? otra.mando('agrega', x) : agrega(x)),
      borra: (x) => (otra ? otra.mando('borra', x) : borra(x)),
      desglose: () => { const id = pref.diseno === 'desglose' ? DE_BASE : 'desglose'; cambia((p) => conDiseno(p, id)); },
      compara() {
        dialogo.close(); compara(pref.diseno);
        const doc = dialogo.ownerDocument;
        doc.querySelector('[data-prueba="1"]')?.focus({ preventScroll: true });
        doc.querySelector('.tb-cab')?.scrollIntoView?.({ block: 'start' }); // la barra sigue a la vista; lo que cambia está arriba
      },
      prueba: (paso) => compara(vecino(prueba, Number(paso))),
      quedase: () => { const id = prueba; prueba = null; cambia((p) => conDiseno(p, id)); conFoco(); },
      vuelve: () => { prueba = null; alBoton(); },
      pliega: (id) => { const plegada = !enUso().plegadas.includes(id); cambia((p) => conPliegue(p, id, plegada)); },
      saca: (x) => (otra ? otra.mando('saca', x) : saca(x)),
      muestra,
      mueve: (x) => (otra ? otra.mueve(x) : mueve(x)),
    },
  };
}
