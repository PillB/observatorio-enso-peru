// La vista personal de una pantalla aparte: una subpestaña que declara sus secciones. El módulo dice qué va en cada una; aquí se ordenan, se pliegan, se
// ensanchan y se quita lo que la persona no quiere, con las mismas piezas de «Cómo amaneció». Lo guardado es de esa pantalla sola (pantallas-suyas.js).
import { html } from '../lib/dom.js';
import { bordes, conAncho, corrido, junta, partes, ponAnchos, revisaAnchos } from './anchos.js';
import { PALABRA } from './cifras.js';
import { paneles } from './paneles.js';
import { luz } from './piezas.js';
import { conSuya, declara, plegadasDe, porQueQueda, recuerdaRojas, repartosDe, rojasPrimero, seEntiende, suyaDe, VACIA } from './pantallas-suyas.js';
import { enOrden, movido, sinAspecto } from './preferencias.js';
import { pintor } from './redibujo.js';
import { botonVista, cajaAnchos, grupo } from './ventana-piezas.js';
import { mandosSuyos } from './mandos-suyos.js';
import { PERIODOS } from './periodo.js';

export const ARRASTRE = 'Elija una vista, o arrastre en la pantalla el borde entre dos secciones. Doble clic en el borde vuelve al ancho normal.';
const NO_CABE = 'No se cambió: esa lista es demasiado larga para guardar su orden.';

/** Lo que dice una tira angosta, con dos plegadas: su peor color y lo que está en alerta o, si nada lo está, su primer dato. Con una sola, ya lo dice su lista. */
function enAngosta({ rango, resumen }) {
  const son = resumen(), alertas = son.filter(([, , alerta]) => alerta), dice = (alertas.length ? alertas : son.slice(0, 1)).map(([dato, que]) => html` <span class="tb-peor-n">${dato} ${que}</span>`);
  return html`<span class="tb-peor tb-peor-solo">${rango === undefined ? '' : luz(rango, `${PALABRA[rango] || 'Sin dato'}:`)}${dice}</span>`;
}

/**
 * ``sub``: su línea de subpestanas.js. ``caja``: donde dibuja su módulo. ``papel()``: se está imprimiendo, y sale la de siempre. ``cambia(como, dicho)``: guarda la vista
 * nueva y vuelve a dibujar; ``anota(como)``: solo la guarda; ``dice``: lo lee el lector de pantalla; ``abre``: la ventana; ``alDia``: la dibuja otra vez si está abierta.
 */
export function pantallaSuya({ sub, caja, papel, apilada, pref, aviso, cambia, anota, dice, abre, alDia, dialogo }) {
  const de = declara(sub.pantalla), listas = sub.pantalla.listas || [], cosas = new Map(), rojas = new Map();
  const fuera = caja.closest('#publica'), oye = new AbortController();
  let donde = null, arma = null, pinta = null, mandos = null;

  const suya = (p = pref()) => suyaDe(p, sub.id);
  const periodo = () => suya().periodo || sub.pantalla.periodo;
  /** En papel sale la vista de siempre, con el periodo que se está mirando: la hoja dice cuál. */
  const deHoy = () => (papel() ? { ...VACIA, periodo: suya().periodo } : suya());
  const conCambio = (hace) => (p) => conSuya(p, sub.id, { ...suya(p), ...hace(suya(p)) });
  /** Guarda un cambio. Si al recargar no se entendería, no lo guarda y lo dice. ``dicho()``: qué decir después. */
  function pon(hace, dicho = () => '') {
    let cabe = true;
    cambia((p) => { cabe = seEntiende({ ...suya(p), ...hace(suya(p)) }); return cabe ? conCambio(hace)(p) : p; });
    const texto = cabe ? dicho() : NO_CABE;
    if (texto) dice(texto);
  }
  const secciones = (s) => enOrden(de.ids, s.orden.secciones);
  const abiertas = (s) => secciones(s).filter((id) => !plegadasDe(de, s).includes(id));
  const anchosDe = (s) => revisaAnchos(s.anchos, de.normal);
  const partesDe = (s, ids = abiertas(s)) => partes(ids, anchosDe(s), de.normal, de.minimo);

  /** ¿La quitó y de verdad no se ve? */
  const quitada = (ocultos = {}) => (x) => x.id in ocultos && !porQueQueda(x, ocultos[x.id]);
  /** Las cosas de una lista como las ve la persona, y el pie que nombra lo que quitó. ``todas``: [{id, titulo, gravedad, fijo}]; ``gravedad``: 0, 1, 2 (rojo) o null (sin dato). */
  function visibles(lista, todas) {
    cosas.set(lista, todas);
    rojas.set(lista, recuerdaRojas(todas, rojas.get(lista)));
    const s = deHoy(), ocultos = s.ocultos[lista] || {}, por = new Map(todas.map((x) => [x.id, x])), propio = s.orden[lista];
    const enSuOrden = enOrden(todas.map((x) => x.id), propio).map((id) => por.get(id)), son = propio?.length ? rojasPrimero(enSuOrden, rojas.get(lista)) : enSuOrden, sinVer = son.filter(quitada(ocultos));
    return {
      son: son.filter((x) => !sinVer.includes(x)),
      pie: sinVer.length ? html`<p class="tb-otros">Fuera de su vista: ${sinVer.map((x) => x.titulo).join(', ')}. <button type="button" class="tb-link" data-muestra="${lista}">Mostrar todo</button></p>` : '',
    };
  }

  /** Lo que se quitó pesando algo y hoy pesa menos se anota: así vuelve si empeora otra vez. */
  function calma() {
    const menos = (s) => Object.fromEntries(Object.entries(s.ocultos).map(([lista, o]) => [lista, Object.fromEntries(Object.entries(o).map(([id, peso]) => [id, Math.min(peso, cosas.get(lista)?.find((x) => x.id === id)?.gravedad ?? peso)]))]));
    anota(conCambio((s) => ({ ocultos: menos(s) })));
  }

  /** Qué tiene de propio, para que una captura enviada a otro lleve el aviso. */
  function propio(s) {
    const n = plegadasDe(de, s).length, q = [...cosas].reduce((t, [lista, todas]) => t + todas.filter(quitada(s.ocultos[lista])).length, 0);
    return [n && `${n} ${n === 1 ? 'plegada' : 'plegadas'}`, q && `${q} ${q === 1 ? 'quitado' : 'quitados'}`, Object.keys(anchosDe(s)).length && 'anchos propios', Object.values(s.orden).some((l) => l.length) && 'orden propio', Object.keys(s.numeros).length && 'indicadores propios', Object.keys(s.opciones).length && 'otra forma de comparar'].filter(Boolean);
  }
  function ponMarca(s) {
    const lugar = fuera.querySelector('[data-vista-suya]'), que = propio(s);
    if (lugar) lugar.innerHTML = String(html`${aviso() ? html`<span class="tb-aviso">${aviso()}</span> ` : ''}${que.length ? botonVista(que) : ''}`);
  }

  /** Los cuatro periodos, como los de «Cómo amaneció». Se escriben una vez y después solo cambia cuál está puesto: así el foco no se pierde. */
  function ponPeriodos() {
    const lugar = fuera.querySelector('[data-periodos]');
    if (!lugar) return;
    if (!lugar.children.length) lugar.innerHTML = String(html`${PERIODOS.map((p) => html`<button type="button" data-periodo="${p.id}">${p.nombre}</button>`)}`);
    for (const b of lugar.children) b.setAttribute('aria-pressed', String(b.dataset.periodo === periodo()));
  }

  function dibuja() {
    ponPeriodos();
    if (!pinta || !caja.isConnected) return;
    cosas.clear(); // una lista que el módulo ya no entrega deja de estar en la ventana
    const s = deHoy(), plegadas = plegadasDe(de, s), son = arma({ visibles, plegadas, numeros: s.numeros, formulas: s.formulas, opciones: s.opciones, periodo: periodo() });
    const conTira = Object.fromEntries(Object.entries(son).map(([id, x]) => [id, { demo: {}, resumen: () => [], ...x, peor: enAngosta({ resumen: () => [], ...x }) }]));
    pinta.pinta(String(html`<div class="tb-p1 tb-anchos tb-cabe tb-suya">${paneles(conTira, { suya: [secciones(s)], plegadas, pliega: !papel(), anchos: anchosDe(s), normal: de.normal }, 'suya', de)}</div>`));
    // El ancho de cada una sale de su variable: arrastrar solo cambia la variable, y la página no admite estilos en el HTML.
    for (const el of donde.querySelectorAll('.tb-cols > [data-seccion]')) el.style.setProperty('--ancho', `var(--ancho-${el.dataset.seccion}, ${de.normal[el.dataset.seccion]})`);
    ponAnchos(fuera, partesDe(s), de.minimo);
    if (!papel()) calma();
    ponMarca(s);
  }

  /** Cambiaron los datos del módulo: también lo que la ventana abierta nombra. */
  function otraVez() { dibuja(); alDia(); }

  // --- Lo que la persona cambia ---

  const pliega = (id, si) => pon((s) => { const demas = plegadasDe(de, s).filter((x) => x !== id); return { plegadas: si && !de.ultima(demas, id) ? [...demas, id] : demas }; });
  const ids = (lista, s) => (lista === 'secciones' ? secciones(s) : enOrden((cosas.get(lista) || []).map((x) => x.id), s.orden[lista]));
  const nombreDe = (lista, id) => (lista === 'secciones' ? de.nombre[id] : cosas.get(lista).find((x) => x.id === id).titulo);

  function mueve(cual) {
    const [lista, id, paso] = cual.split(':'), original = ids(lista, VACIA);
    if (!original.includes(id)) { alDia(); return; }
    pon((s) => { const es = movido(ids(lista, s), id, Number(paso)); return { orden: { ...s.orden, [lista]: es.join() === original.join() ? [] : es } }; },
      () => `${nombreDe(lista, id)}: ahora ${ids(lista, suya()).indexOf(id) + 1} de ${original.length}.`);
  }
  function casilla(cual, puesta) {
    const [lista, id] = cual.split(':');
    if (lista === 'plegadas') { pliega(id, puesta); return; }
    const x = cosas.get(lista)?.find((y) => y.id === id);
    if (!x) { alDia(); return; } // ya no está en la lista
    const peso = Math.min(2, x.gravedad ?? 0);
    pon((s) => { const { [id]: _, ...demas } = s.ocultos[lista] || {}; return { ocultos: { ...s.ocultos, [lista]: puesta ? demas : { ...demas, [id]: peso } } }; },
      () => (!puesta && porQueQueda(x, peso) ? `${x.titulo} se ve igual: ${porQueQueda(x, peso)}.` : ''));
  }
  /** ``paso``: qué borde se movió y cuánto; null, vuelve al ancho normal. */
  const mueveBorde = (paso) => pon((s) => {
    const nuevos = paso ? corrido(partesDe(s), paso, de.minimo) : {};
    return nuevos ? { anchos: junta(anchosDe(s), nuevos, de.normal, de.minimo) } : {};
  });
  function ensancha(cual) {
    const [id, paso] = cual.split(':'), hay = (s) => abiertas(s).length > 1 && abiertas(s).includes(id);
    pon((s) => {
      if (!hay(s)) return {}; // otra pestaña la plegó
      const van = abiertas(s), k = van.indexOf(id), son = partesDe(s);
      return { anchos: junta(anchosDe(s), conAncho(son, id, van[k + 1] ?? van[k - 1], son[id] + Number(paso), de.minimo), de.normal, de.minimo) };
    }, () => (hay(suya()) ? `${de.nombre[id]}: ${Math.round(partesDe(suya())[id])} de 100.` : ''));
  }
  function reparto(cual) {
    const r = repartosDe(de).find((x) => x.id === cual);
    cambia(conCambio(() => ({ plegadas: r.plegadas, anchos: {} })), `${r.nombre}.`);
  }
  function muestra(lista) {
    cambia(conCambio((s) => ({ ocultos: { ...s.ocultos, [lista]: {} } })), 'Se ve todo.');
    fuera.querySelector('[data-personalizar="boton"]')?.focus({ preventScroll: true }); // el botón que se tocó ya no está
  }

  // --- La ventana ---

  const notaDe = (x, peso) => { const porque = peso === undefined ? '' : porQueQueda(x, peso); return porque ? html`<span class="tb-porque">se ve igual: ${porque}</span>` : ''; };
  const deLista = (s) => ({ id: lista, nombre, nota }) => {
    const todas = cosas.get(lista) || [], por = new Map(todas.map((x) => [x.id, x])), ocultos = s.ocultos[lista] || {};
    return todas.length ? grupo(nombre, nota || 'Lo que está en rojo va primero y no se quita. Lo que no tiene dato tampoco se quita. Lo demás, como usted lo ponga.', ids(lista, s).map((id) => ({ lista, id, nombre: por.get(id).titulo, casilla: { puesta: !(id in ocultos) }, nota: notaDe(por.get(id), ocultos[id]) }))) : '';
  };
  const plegar = (s) => (id) => {
    const son = plegadasDe(de, s);
    return { lista: 'secciones', id, nombre: de.nombre[id], nota: html`<label class="tb-plegar"><input type="checkbox" data-casilla="plegadas:${id}" aria-label="Plegada: ${de.nombre[id]}" ${son.includes(id) ? html`checked` : ''} ${de.ultima(son, id) ? html`disabled title="Es la única abierta"` : ''}> Plegada</label>` };
  };
  const mismas = (a, b) => [...a].sort().join() === [...b].sort().join();
  function anchos(s) {
    if (apilada()) return '';
    const van = abiertas(s), son = van.length > 1 ? Object.entries(partesDe(s)) : [], propios = Object.keys(anchosDe(s)).length > 0;
    return cajaAnchos({ nota: ARRASTRE, repartos: repartosDe(de), va: propios ? '' : repartosDe(de).find((r) => mismas(r.plegadas, plegadasDe(de, s)))?.id, son, nombre: de.nombre });
  }
  /** Las fórmulas que armó no se borran, y el periodo no es parte de la vista: igual que en «Cómo amaneció». */
  const original = (p) => { const { formulas, periodo: cual } = suya(p); return sinAspecto(conSuya(p, sub.id, { ...VACIA, formulas, periodo: cual })); };
  /** ``aspecto``: los grupos que valen para todo el Tablero; ``nada``: no hay cambios que deshacer. */
  function ventana({ aspecto, nada, aviso: dicho }) {
    const s = suya(), p = pref(), deSiempre = JSON.stringify(original(p)) === JSON.stringify(p);
    return html`<header class="tb-dialogo-cab"><h2 id="personalizar-titulo" tabindex="-1">Personalizar «${sub.nombre}»</h2><button type="button" class="tb-btn" data-listo>Listo</button></header>
    <div class="tb-dialogo-cuerpo">
      <p data-desde="3">Cada cambio se ve al momento y se guarda solo en este navegador: quien lo use después encontrará esta vista. Las secciones, sus anchos y sus listas son solo de esta pantalla; el aspecto y la lectura, de todo el Tablero. La hoja impresa no la sigue.</p>
      ${dicho ? html`<p class="tb-aviso">${dicho}</p>` : ''}
      ${aspecto}
      ${mandos ? mandos.html(s) : ''}
      ${anchos(s)}
      ${grupo('Secciones', apilada() ? 'De arriba abajo.' : 'De izquierda a derecha. Una sección plegada deja su ancho a las demás.', secciones(s).map(plegar(s)))}
      ${listas.map(deLista(s))}
    </div>
    <footer class="tb-dialogo-pie"><button type="button" class="tb-btn" data-deshacer ${nada ? html`aria-disabled="true"` : ''}>Deshacer estos cambios</button><button type="button" class="tb-btn" data-siempre ${deSiempre ? html`aria-disabled="true"` : ''}>Volver a la vista original</button></footer>`;
  }

  // --- Lo que se toca en la página. app.js no oye lo público: varios botones de adentro se llaman igual ---

  const ponPeriodo = (id) => pon(() => ({ periodo: id === sub.pantalla.periodo ? '' : id }), () => `Se mira: ${PERIODOS.find((p) => p.id === id).nombre.toLowerCase()}.`);
  const TOCA = { pliega: (id) => pliega(id, !plegadasDe(de, suya()).includes(id)), personalizar: abre, muestra, periodo: ponPeriodo };
  fuera.addEventListener('click', (ev) => {
    const el = ev.target.closest('[data-pliega], [data-personalizar], [data-muestra], button[data-periodo]'), [que, valor] = el ? Object.entries(el.dataset)[0] : [];
    if (Object.hasOwn(TOCA, que ?? '')) TOCA[que](valor);
  }, { signal: oye.signal });
  bordes({ raiz: fuera, senal: oye.signal, lee: (van) => partesDe(suya(), van), guarda: mueveBorde, pliega: (id) => { pliega(id, true); fuera.querySelector(`[data-pliega="${id}"]`)?.focus(); }, // el borde que tenía el foco ya no está
     minimo: () => de.minimo });
  ponMarca(suya());

  return {
    /** Lo que usa su módulo. ``dibuja(lugar, arma)``: ``arma({visibles, plegadas})`` devuelve {id de sección: {junto, cuerpo, resumen, rango}}, y se llama otra vez con cada
     * cambio de la vista; también recibe {numeros, formulas, opciones, periodo}. ``ofrece``: los indicadores y fórmulas que se pueden elegir (mandos-suyos.js). ``otraVez()``: cambiaron los datos del módulo. */
    vista: {
      dibuja: (lugar, como, ofrece = null) => { donde = lugar; arma = como; pinta = pintor(lugar); mandos = ofrece && mandosSuyos({ mandos: ofrece, suya, pon, dice, alDia, dialogo }); otraVez(); },
      otraVez, periodo, suya: deHoy,
    },
    /** Lo que se toca en su ventana, por el nombre de su atributo; sin indicadores propios, nada. */
    mando: (cual, x) => mandos?.[cual](x),
    cierra: () => mandos?.cierra(),
    dibuja,
    ventana,
    original,
    mueve,
    casilla,
    ensancha,
    reparto,
    suelta() { oye.abort(); ponAnchos(fuera, {}, de.minimo); fuera.classList.remove('tb-arrastra'); },
  };
}
