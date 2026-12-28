// Lo que la persona eligió en el mapa y los límites que hay que pedir. El dibujo va aparte del resto de la pantalla, que se rehace
// cada minuto: son casi dos mil distritos, y solo se vuelve a dibujar si cambió la capa, el lugar o el dato.
import { leeCapas, TEMAS_CUENTAN } from './capas.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { mapaDepto, mapaDetalle, mapaPais } from './mapa.js';

const DEPTOS = Object.keys(DEP_NAMES);
export const INICIAL = Object.freeze({ capa: 'coinciden', depto: '', porDepto: false, activos: TEMAS_CUENTAN });

/** Cambia un tema de los que se cuentan. El último no se apaga: un mapa que no cuenta nada no dice nada. */
export function conTema(estado, id) {
  const quedan = estado.activos.includes(id) ? estado.activos.filter((x) => x !== id) : TEMAS_CUENTAN.filter((x) => x === id || estado.activos.includes(x));
  return quedan.length ? { ...estado, activos: quedan } : estado;
}

/** Qué se puede dibujar con lo que llegó, de lo más fino a lo más simple. */
export function queDibuja(estado, capa, { pais, distritos, falla }) {
  if (capa.falta) return 'sindato';
  if (estado.depto && distritos[estado.depto]) return 'depto';
  if (!pais) return falla ? 'falla' : 'espera';
  return !estado.depto && !estado.porDepto && capa.finos.size && DEPTOS.every((d) => distritos[d]) ? 'detalle' : 'pais';
}
const DIBUJA = {
  sindato: (_, capa) => html`<p class="tb-vacio">Sin dato para esta capa: ${capa.motivo}.</p>`,
  falla: () => html`<p class="tb-vacio" role="status">El mapa no cargó; se vuelve a pedir cada minuto. La lista dice lo mismo.</p>`,
  espera: () => html`<p class="tb-vacio" role="status">Cargando el mapa…</p>`,
  depto: ({ depto }, capa, { distritos }) => mapaDepto(capa, depto, distritos[depto]),
  detalle: (_, capa, { pais, distritos }) => mapaDetalle(capa, pais, distritos),
  pais: (_, capa, { pais }) => mapaPais(capa, pais),
};
export const dibujoDe = (estado, capa, datos) => DIBUJA[queDibuja(estado, capa, datos)](estado, capa, datos);

/** Lo que falta del dibujo pedido, para decirlo debajo. */
export function faltaDe(estado, capa, { pais, distritos, falla }) {
  const quiere = estado.depto ? [estado.depto] : !estado.porDepto && capa.finos.size ? DEPTOS : [];
  if (!pais || quiere.every((d) => distritos[d])) return '';
  return falla ? 'El detalle por provincia no cargó: va por departamento.' : 'Cargando el detalle por provincia…';
}

/** Una huella de lo que pinta una capa: si es la misma, el dibujo también. */
const huella = (m) => [...m].map(([k, v]) => `${k}${v.rango ?? ''}${v.tramo ?? ''}`).join();

export function mapaVivo({ raiz, limites, avisa }) {
  let estado = INICIAL, antes = '', filasDe = null, capas = null, activosDe = null;
  const pone = (nuevo) => { estado = nuevo; pide(); avisa(); };
  const capa = () => capas[estado.capa];
  function pide() {
    if (!capas) return;
    limites.trae(estado.depto ? [estado.depto] : !estado.porDepto && capa().finos.size ? DEPTOS : []);
  }
  return {
    /** Lo que dibuja la pantalla: el estado, las capas y qué falta. */
    sigue(filas) {
      if (filas !== filasDe || activosDe !== estado.activos) { capas = leeCapas(filas, estado.activos); filasDe = filas; activosDe = estado.activos; }
      return { ...estado, capas, capa: capa(), falta: faltaDe(estado, capa(), limites.datos) };
    },
    pide,
    /** Pone el dibujo en su lugar, si está a la vista y cambió. */
    pinta() {
      const caja = raiz();
      if (!caja || !capas) return;
      const c = capa(), clave = [estado.capa, estado.depto, queDibuja(estado, c, limites.datos), huella(c.deptos), huella(c.finos)].join('|');
      if (clave === antes && caja.childElementCount) return;
      antes = clave;
      caja.innerHTML = dibujoDe(estado, c, limites.datos).toString();
    },
    acciones: {
      capa: (id) => pone({ ...estado, capa: id }),
      cuenta: (id) => pone(conTema(estado, id)),
      depto: (codigo) => pone({ ...estado, depto: codigo }),
      pais: () => pone({ ...estado, depto: '' }),
      corte: () => pone({ ...estado, porDepto: !estado.porDepto }),
    },
  };
}
