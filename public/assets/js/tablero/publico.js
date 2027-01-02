// Quien aloja las subpestañas públicas (#/publico/<id>[/<resto>]): datos públicos, sin cuenta. Cada una vive en su propio
// contenedor, que la consulta de cada minuto no toca, y se pide al abrirla: si una falla, lo dice y lo demás sigue.
import { html } from '../lib/dom.js';
import { menu } from './menu.js';
import { miniTexto } from './texto-en-pagina.js';
import { DE_BASE_TEXTO } from './texto-nivel.js';

export const TARDA = 15e3;

/** Qué subpestaña pide la dirección: null si no pide ninguna; con un id que no existe, {id, sub: undefined}. */
export function pedida(hash, lista) {
  const m = /^#\/publico(?:\/([^/?]*)(?:\/(.*))?)?$/.exec(hash);
  if (!m || !lista.length) return null;
  const id = m[1] || lista[0].id;
  return { id, resto: m[2] || '', sub: lista.find((s) => s.id === id) };
}

const enlace = (actual) => (s) => html`<a href="#/publico/${s.id}" ${s.id === actual ? html`aria-current="page"` : ''}>${s.nombre}</a>`;

/** Sin sesión no se sabe qué pantallas ve la cuenta: se ofrecen las dos entre las que va. */
const SIN_SESION = () => [1, 2];

/** Una subpestaña con lugar en el menú de pantallas lleva ese menú, y no el de los datos públicos: se llega desde ahí y se vuelve ahí. La que se abre
 * ``desde`` otra lleva el de esa, que queda marcada: tocarla es volver. */
function navega(p, lista, ve) {
  const suya = lista.find((s) => s.id === p.sub?.desde) ?? p.sub;
  if (suya?.antesDe) return menu(ve, lista, suya.id);
  return html`<nav class="tb-nav tb-nav-pub" aria-label="Datos públicos">${lista.filter((s) => !s.desde).map(enlace(suya?.id))}<a href="#/">Pantallas (con cuenta)</a></nav>`;
}

const marco = (p, lista, ve, texto) => html`<header class="tb-cab"><div class="tb-cab-1"><h1>${p.sub ? p.sub.nombre : 'Datos públicos'}</h1></div>
  <div class="tb-cab-2">${navega(p, lista, ve)}${p.sub?.pantalla ? html`${p.sub.pantalla.periodo ? html`<div class="tb-periodo" role="group" aria-label="Qué periodo se mira" data-periodos></div>` : ''}<div class="tb-botones"><span data-vista-suya></span><button type="button" class="tb-btn" data-personalizar="boton">Personalizar</button><button type="button" class="tb-btn" data-imprimir>Imprimir</button></div>` : p.sub ? miniTexto(texto()) : ''}</div></header>
  <div class="tb-avisos" role="status"></div><div class="tb-publica" data-subpestana="${p.id}"></div>`;

/** Un paso con nombre: si falla, el error dice cuál fue. */
async function paso(que, hace) {
  try {
    return await hace();
  } catch (e) {
    throw new Error(`${que}: ${e?.message || e}`, { cause: e });
  }
}

/** Pide la hoja de estilo una sola vez y espera a que llegue: sin ella la subpestaña se vería a medio armar. */
function pideEstilo(doc, archivo) {
  const href = new URL(`../../css/tablero/${archivo}`, import.meta.url).href;
  if ([...doc.head.querySelectorAll('link')].some((l) => l.href === href)) return null;
  return new Promise((ok, mal) => {
    const l = Object.assign(doc.createElement('link'), { rel: 'stylesheet', href, onload: ok });
    l.onerror = () => { l.remove(); mal(new Error(`no llegó ${archivo}`)); };
    doc.head.append(l);
  });
}

async function monta({ sub, resto }, caja, anota, empieza) {
  if (sub.estilo) await paso('no cargó su hoja de estilo', () => pideEstilo(caja.ownerDocument, sub.estilo));
  const modulo = await paso('no cargó su módulo', sub.carga);
  if (typeof modulo.montar !== 'function') throw new Error('su módulo no exporta «montar(caja, { resto, anota })»');
  if (caja.isConnected) await paso('falló al dibujarse', () => modulo.montar(caja, { resto, anota, ...(sub.pantalla && { vista: empieza(sub, caja) }) }));
}

/** abre(hash) dibuja la subpestaña que pide la dirección y dice si pedía alguna. Repetir la misma dirección no la rehace.
 * ``empieza(sub, caja)`` y ``termina()``: la vista personal de una que declara sus secciones (pantalla-suya.js). */
export function anfitrion({ raiz, lista, pantallas = SIN_SESION, reloj = globalThis, direccion = globalThis.location, historia = globalThis.history, registra = console.error, empieza = () => null, termina = () => {}, texto = () => DE_BASE_TEXTO }) {
  let abierta = null, puesto = '', cargando = Promise.resolve();

  /** Para la subpestaña que cambia lo que muestra sin rehacerse: deja ``resto`` en la dirección, y así se guarda o se envía.
   *  Solo escribe si la dirección sigue siendo la que se abrió (E26): entre un cambio de dirección y su «hashchange» la caja
   *  vieja sigue en el documento, y devolvería a la persona a donde ya no está. */
  const anotador = (p, caja) => (resto) => {
    if (!caja.isConnected || direccion.hash !== abierta) return;
    historia.replaceState(historia.state ?? null, '', `#/publico/${p.id}${resto && `/${resto}`}`);
    abierta = direccion.hash; // como la dejó el navegador, que codifica tildes y espacios
  };

  function cierra() {
    if (abierta) termina();
    abierta = null;
    cargando = Promise.resolve();
    raiz.replaceChildren();
    return false;
  }

  async function llena(p) {
    const aviso = raiz.querySelector('.tb-avisos'), caja = raiz.querySelector('.tb-publica');
    const dice = (texto) => { aviso.innerHTML = String(texto && html`<p>${texto}</p>`); };
    if (!p.sub) { dice(`No existe la subpestaña «${p.id}». Elija una de la lista.`); return; }
    dice(`Cargando «${p.sub.nombre}»…`);
    const lento = reloj.setTimeout(() => dice(`«${p.sub.nombre}» sigue cargando después de ${TARDA / 1e3} segundos. Revise la conexión o recargue la página.`), TARDA);
    try {
      await monta(p, caja, anotador(p, caja), empieza);
      dice('');
    } catch (e) {
      registra(`Tablero, subpestaña «${p.id}»:`, e);
      caja.replaceChildren();
      dice(`No se pudo abrir «${p.sub.nombre}»: ${e.message}. Recargue la página para reintentar; el resto del tablero sigue funcionando.`);
    } finally {
      reloj.clearTimeout(lento);
    }
  }

  /** La sesión llega después que la página: solo cambia el menú, no la caja. */
  function alDia(p) {
    const nuevo = String(navega(p, lista, pantallas())), nav = raiz.querySelector('nav');
    if (nav && nuevo !== puesto) nav.outerHTML = nuevo;
    puesto = nuevo;
    return true;
  }

  function abre(hash) {
    const p = pedida(hash, lista);
    if (!p) return cierra();
    if (abierta === hash) return alDia(p);
    termina();
    abierta = hash;
    raiz.innerHTML = String(marco(p, lista, pantallas(), texto));
    puesto = String(navega(p, lista, pantallas()));
    cargando = llena(p);
    return true;
  }

  /** ``listo()``: una promesa que se cumple cuando lo abierto terminó de dibujarse, o falló. */
  return { abre, listo: () => cargando };
}
