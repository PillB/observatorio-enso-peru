// Lo que la persona eligió en el mapa y los límites que hay que pedir. El dibujo va aparte del resto de la pantalla, que se rehace
// cada minuto: son casi dos mil distritos, y solo se vuelve a dibujar si cambió la capa, el lugar o el dato.
import { deCoinciden, leeCapas, TEMAS_CUENTAN } from './capas.js';
import { enSuPeriodo, porCasos, porHabitante, seCuentaPorCasos } from './capa-casos.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { dibujaCauces } from './cauces.js';
import { conTipo, crucesDe, puntosDe, rutasDe, TODOS } from './desvios.js';
import { dibujaDesvios } from './desvios-vista.js';
import { INDICE } from './planos.js';
import { caja } from './cortes-geo.js';
import { capaDe, dondeDe, pinesDe } from './donde.js';
import { gravedadDe } from './gravedad.js';
import { cierresDe, ponCierres, ponIconos, senalesDe } from './senales.js';
import { dibujaPines, mapaDepto, mapaDetalle, mapaPais } from './mapa.js';
import { dibujaCerca } from './zoom-dibujo.js';
import { aleja, distritoDe, enVista, lee as leeLugar, ubica } from './zoom-niveles.js';
import { conNombre, deVias } from './zoom-ventana.js';

const DEPTOS = Object.keys(DEP_NAMES);
/** «Dónde coinciden» abre por departamento: dengue, ríos y camas solo se saben así, y por provincia la suma sale más baja que en la lista. */
const abrePorDepto = (capa) => capa === 'coinciden';
export const INICIAL = Object.freeze({ capa: 'coinciden', depto: '', distrito: '', ciudad: false, porDepto: true, porGente: false, activos: TEMAS_CUENTAN, kpi: '', cauces: false, desvios: false, iconos: true, tiposRuta: TODOS, verCierres: true });

/** Cambia un tema de los que se cuentan. El último no se apaga: un mapa que no cuenta nada no dice nada. */
export function conTema(estado, id) {
  const quedan = estado.activos.includes(id) ? estado.activos.filter((x) => x !== id) : TEMAS_CUENTAN.filter((x) => x === id || estado.activos.includes(x));
  return quedan.length ? { ...estado, activos: quedan } : estado;
}

/** El país pintado por distrito: solo si el dato baja hasta ahí y ya llegaron los límites de todos. */
const porDistrito = (estado, capa, distritos) => !estado.depto && !estado.porDepto && capa.finos.size && DEPTOS.every((d) => distritos[d]);
const deUnDepto = ({ distrito }, { pais, capitales }) => (distrito && pais && capitales ? 'cerca' : 'depto');
/** Qué se puede dibujar con lo que llegó, de lo más fino a lo más simple. Una capa sin dato no se lleva los desvíos: vienen de otra fuente, y el mapa va sin color. */
export function queDibuja(estado, capa, datos) {
  const { pais, distritos, falla } = datos;
  if (capa.falta && !estado.desvios) return 'sindato';
  if (estado.depto && distritos[estado.depto]) return deUnDepto(estado, datos);
  if (!pais) return falla ? 'falla' : 'espera';
  return porDistrito(estado, capa, distritos) ? 'detalle' : 'pais';
}
const DIBUJA = {
  sindato: (_, capa) => html`<p class="tb-vacio">Sin dato para esta capa: ${capa.motivo}.</p>`,
  falla: () => html`<p class="tb-vacio" role="status" data-desde="1">El mapa no cargó; se vuelve a pedir cada minuto. La lista dice lo mismo.</p>`,
  espera: () => html`<p class="tb-vacio" role="status">Cargando el mapa…</p>`,
  depto: ({ depto }, capa, { distritos, capitales }, pines, agua) => mapaDepto(capa, depto, distritos[depto], pines, agua, capitales ? (c) => distritoDe(capitales, c)?.nombre || c : undefined),
  cerca: (estado, capa, datos, pines) => dibujaCerca(estado, capa, datos, pines || []),
  detalle: (_, capa, { pais, distritos }, pines, agua) => mapaDetalle(capa, pais, distritos, pines, agua),
  pais: (_, capa, { pais }, pines, agua) => mapaPais(capa, pais, pines, agua),
};
export const dibujoDe = (estado, capa, datos, pines, agua) => DIBUJA[queDibuja(estado, capa, datos)](estado, capa, datos, pines, agua);

/** Lo que falta del dibujo pedido, para decirlo debajo. */
export function faltaDe(estado, capa, { pais, distritos, falla }) {
  const quiere = estado.depto ? [estado.depto] : !estado.porDepto && capa.finos.size ? DEPTOS : [];
  if (!pais || quiere.every((d) => distritos[d])) return '';
  return falla ? 'El detalle por provincia no cargó: va por departamento.' : 'Cargando el detalle por provincia…';
}

/** Una huella de lo que pinta una capa: si es la misma, el dibujo también. Con todo lo leído, y no solo el color: una cifra que cambiaba
 * dentro de su tramo se quedaba vieja en el mapa mientras la lista ya decía la nueva. */
const huella = (m) => JSON.stringify([...m]);

/** Los cauces de lo que se ve. Un departamento que todavía va dentro del país no lleva los suyos: se verían como una mancha. */
function caucesDelMapa(estado, capa, datos, rios) {
  const que = queDibuja(estado, capa, datos);
  if (!estado.cauces || !['depto', 'detalle', 'pais'].includes(que)) return ''; // de cerca van siempre, los pone zoom-dibujo.js
  return dibujaCauces(rios[que === 'depto' ? estado.depto : 'pais']);
}

/** Lo que mide el dibujo que se ve, el país o un departamento: con eso las marcas no crecen al acercarse. */
function anchoVisto(depto, { pais, distritos }) {
  const cerca = depto && distritos[depto] ? caja(Object.values(distritos[depto])) : null;
  return cerca ? Math.max(cerca.ancho, cerca.alto) * 1.12 : pais.width;
}

/** Si cambia algo de lo que la capa dibuja, el mapa se dibuja de nuevo. */
const huellaRutas = (r) => r && [r.doc?.leida, r.vistas.map((x) => x.id), r.lineas.length, r.verCierres, r.cierres.map((c) => [c.id, c.codigo, c.punto, c.lugar, c.via])].join();
/** Lo que ocupa una cruz, en partes del ancho: dos más juntas que esto no se pueden tocar por separado. */
const CRUZ = 0.035;
/** Las marcas de los desvíos. Mientras los distritos no llegan se sigue viendo el país, y ahí van las del país. */
function marcasDeRutas(estado, rutas, datos) {
  if (!rutas || !datos.pais) return '';
  const donde = datos.distritos[estado.depto] ? estado.depto : '', ve = donde === rutas.donde ? rutas : { ...rutas, donde };
  const ancho = anchoVisto(donde, datos);
  return dibujaDesvios({ puntos: puntosDe(ve, datos.pais), donde, ancho, lineas: rutas.lineas, cruces: rutas.verCierres ? crucesDe(ve, datos.pais, ancho * CRUZ) : [] });
}

/** Los pines del número elegido, del tamaño de lo que se ve: el país o un departamento. */
function pinesDelNumero({ kpi, depto }, donde, { pais, distritos }, estaciones) {
  if (!kpi || !pais || !donde?.lugares.length) return '';
  const pines = pinesDe({ ...donde, lugares: donde.lugares.filter((x) => !depto || x.depto === depto) }, pais, estaciones);
  return pines.length ? dibujaPines(pines, kpi, anchoVisto(depto, { pais, distritos }), donde.porValor) : '';
}

/** Los íconos van sin nada más encima: con los pines de un número o los desvíos no se leería ninguno. Los de cada departamento, solo en el país por
 * departamento; las vías cerradas, también de cerca y por distrito, cada una en su lugar. */
const vanCierres = (estado, capa, datos) => estado.iconos && !estado.kpi && !estado.desvios && Boolean(datos.pais) && ['pais', 'detalle', 'depto'].includes(queDibuja(estado, capa, datos));
function iconosDe(estado, capa, capas, datos) {
  if (!vanCierres(estado, capa, datos)) return '';
  const { pais } = datos, que = queDibuja(estado, capa, datos), cerca = que === 'depto' ? estado.depto : '';
  return html`${que === 'pais' ? ponIconos(pais, (codigo) => senalesDe(capas, codigo)) : ''}${ponCierres(pais, cierresDe(capas, cerca), anchoVisto(cerca, datos))}`;
}
/** De cerca, todo lo que tiene lugar va igual: lo del número elegido o, sin él, los desvíos o las vías cerradas. */
const deRutas = ({ vistas }) => vistas.filter((r) => r.codigo).map((r) => ({ codigo: r.codigo, depto: r.codigo.slice(0, 2), nombre: r.lugar, que: 'desvío o ruta alterna', ...(r.punto && { punto: r.punto }) }));
function lugaresCerca(estado, { donde, capas, rutas, datos, estaciones }) {
  if (!estado.distrito || !datos.pais) return [];
  const son = estado.kpi ? (donde?.lugares || []).map(conNombre) : [...(rutas ? deRutas(rutas) : []), ...(estado.iconos || rutas ? deVias(capas.transporte.cerradas) : [])];
  return son.filter((x) => x.depto === estado.depto).map((x) => ubica(x, datos, estaciones)).filter(Boolean);
}
const PAIS = { depto: '', distrito: '', ciudad: false };
/** Otra vez el mismo número lo quita. ``capa``: la suya; si no tiene, queda la que se miraba. */
function conNumero(estado, id, capa) {
  if (estado.kpi === id) return { ...estado, kpi: '' };
  return { ...estado, kpi: id, desvios: false, capa: capa || estado.capa, porDepto: !capa && estado.porDepto, ...PAIS };
}

/** Qué llegó de lo que solo se ve de cerca. */
const huellaCerca = ({ rios = {}, finos = {}, manzanas, sitios = {} }, depto) => [rios[depto], finos[depto], manzanas, sitios[depto]].map(Boolean).join();

export function mapaVivo({ raiz, limites, avisa, estaciones = () => null, numero = (id) => ({ id }), rios = { datos: {}, falla: () => false, trae() {} }, rutas = { doc: null, falla: false, trae() {} }, planos = { datos: {}, trae() {} }, cerca = { datos: {}, pide() {} } }) {
  let estado = INICIAL, antes = '', periodoDe = 'semana', filasDe = null, capas = null, leidas = null, activosDe = null, donde = null, suyas = null;
  const datos = () => ({ ...cerca.datos, ...limites.datos });
  const pone = (nuevo) => { estado = nuevo; pide(); avisa(); };
  const suya = () => (estado.capa === 'coinciden' ? deCoinciden(capas, estado.activos) : capas[estado.capa]);
  /** Una enfermedad abre por cuántos casos hay; por habitante, si se pide. */
  const capa = () => (estado.porGente ? porHabitante : porCasos)(suya(), filasDe, periodoDe);
  /** ¿Cambiaron los datos, los temas que se cuentan o el periodo? */
  const cambio = (filas, periodo) => filas !== filasDe || activosDe !== estado.activos || periodo !== periodoDe;
  function lee(filas, periodo) {
    capas = leeCapas(filas, estado.activos, (medida, codigo) => gravedadDe(medida, codigo, filas)?.color);
    leidas = enSuPeriodo(capas, filas, periodo);
    filasDe = filas; activosDe = estado.activos; periodoDe = periodo;
  }
  function pide() {
    if (!capas) return;
    if (estado.depto) cerca.pide(estado);
    limites.trae(estado.depto ? [estado.depto] : !estado.porDepto && capa().finos.size ? DEPTOS : []);
    if (estado.desvios) { rutas.trae(); planos.trae(INDICE); }
    if (estado.cauces) pideCauces();
  }
  const pideCauces = () => { for (const c of new Set([estado.depto || 'pais', dondeCauces() || 'pais'])) rios.trae(c); };
  const susRutas = (filas) => (estado.desvios ? { ...rutasDe(rutas, filas, estado.tiposRuta, estado.depto, planos.datos[INDICE]), verCierres: estado.verCierres } : null);
  /** El departamento cuyos cauces se dibujan; vacío mientras sus distritos no llegan, porque se sigue viendo el país. */
  const dondeCauces = () => (queDibuja(estado, capa(), datos()) === 'depto' ? estado.depto : '');
  const suyosCerca = () => lugaresCerca(estado, { donde, capas, rutas: suyas, datos: datos(), estaciones: estaciones() });
  const susCauces = () => (estado.cauces ? { depto: dondeCauces(), doc: rios.datos[dondeCauces() || 'pais'], falla: rios.falla(dondeCauces() || 'pais') } : null);
  /** Todo lo que cambia el dibujo: si no cambió, no se dibuja otra vez. */
  const huellaTodo = (c) => [estado.capa, Boolean(c.porCasos), estado.depto, estado.distrito, estado.ciudad, estado.distrito && huellaCerca(datos(), estado.depto), Boolean(datos().capitales), queDibuja(estado, c, datos()), huella(c.deptos), huella(c.finos), estado.kpi, donde?.lugares.map((x) => `${x.codigo}${x.valor}`).join(), Boolean(estaciones()), Boolean(susCauces()?.doc), huellaRutas(suyas), vanCierres(estado, c, datos()) && [...DEPTOS.map((d) => senalesDe(capas, d).join()), ...cierresDe(capas).map((x) => [x.id, x.punto, x.que])].join(';')].join('|');
  const trazado = (c) => (queDibuja(estado, c, datos()) === 'cerca' ? dibujoDe(estado, c, datos(), enVista(suyosCerca(), estado))
    : dibujoDe(estado, c, datos(), marcasDeRutas(estado, suyas, datos()) || pinesDelNumero(estado, donde, datos(), estaciones()), html`${caucesDelMapa(estado, c, datos(), rios.datos)}${iconosDe(estado, c, capas, datos())}`));
  return {
    /** Lo que dibuja la pantalla: el estado, las capas y qué falta. ``enPeriodo``: el número elegido con lo que lleva en el periodo que se mira; sus lugares son los de ese periodo. */
    sigue(filas, periodo = 'semana', enPeriodo = numero) {
      if (cambio(filas, periodo)) lee(filas, periodo);
      // La tarjeta de una enfermedad abre su mapa por casos, sin círculos encima: decían otra semana. Sus muertes o sus hospitalizados, si alguien los eligió, sí llevan los suyos.
      const x = estado.kpi ? enPeriodo(estado.kpi, filas) || { id: estado.kpi } : null, eligeForma = seCuentaPorCasos(estado.capa) && Boolean(porCasos(suya(), filas, periodo).porCasos);
      donde = x && !(eligeForma && x.id === estado.capa) ? dondeDe(x, filas) : null;
      suyas = susRutas(filas);
      return { ...estado, cauces: susCauces(), desvios: suyas, donde, periodo, capas: leidas, capa: capa(), eligeForma, falta: faltaDe(estado, capa(), datos()), cerca: { datos: datos(), lugares: suyosCerca() } };
    },
    pide,
    acercado: () => Boolean(estado.depto),
    /** Lo que se pidió con las listas de debajo del mapa: un lugar o «atras». */
    va(donde) { pone({ ...estado, ...(donde === 'atras' ? aleja(estado) : leeLugar(donde)) }); },
    /** Quita del mapa el número que ya no está en la pantalla: sus pines quedarían sin nadie que diga qué son. */
    deja(ids) { if (estado.kpi && !ids.includes(estado.kpi)) { estado = { ...estado, kpi: '' }; donde = null; } },
    /** Entró otra persona: empieza con el mapa de siempre. */
    olvida() { estado = INICIAL; donde = null; },
    /** Pone el dibujo en su lugar, si está a la vista y cambió. */
    pinta() {
      const sitio = raiz();
      if (!sitio || !capas) return;
      const c = capa(), clave = huellaTodo(c);
      if (clave === antes && sitio.childElementCount) return;
      antes = clave;
      sitio.innerHTML = trazado(c).toString();
    },
    acciones: {
      capa: (id) => pone({ ...estado, capa: id, porDepto: abrePorDepto(id), kpi: '' }),
      kpi: (id) => pone(conNumero(estado, id, capaDe(numero(id, filasDe)))),
      cuenta: (id) => pone(conTema(estado, id)),
      depto: (codigo) => pone({ ...estado, ...PAIS, depto: codigo }),
      pais: () => pone({ ...estado, ...PAIS }),
      /** Un distrito del departamento que se mira, o su ciudad: «200104» o «200104+». */
      distrito: (clave) => pone({ ...estado, ...leeLugar(clave) }),
      cauces: () => pone({ ...estado, cauces: !estado.cauces }),
      iconos: () => pone({ ...estado, iconos: !estado.iconos }),
      desvios: () => pone({ ...estado, desvios: !estado.desvios, kpi: '' }), // sus marcas y su lista ocupan el lugar de las de un número
      vercierres: () => pone({ ...estado, verCierres: !estado.verCierres }),
      tiporuta: (id) => pone({ ...estado, tiposRuta: conTipo(estado.tiposRuta, id) }),
      gente: () => pone({ ...estado, porGente: !estado.porGente }),
      corte: () => pone({ ...estado, porDepto: !estado.porDepto }),
    },
  };
}
