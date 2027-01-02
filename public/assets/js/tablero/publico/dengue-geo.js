// De dónde salen los mapas de la página de dengue: el contorno de los departamentos, con el punto de cada distrito, y los
// límites de los distritos, que se piden por departamento. La lista no depende de nada de esto.
const SITIO = new URL('../../../../', import.meta.url);

/** Un servidor que acepta el pedido y no contesta se da por perdido: sin esto, «Cargando» no se acabaría nunca. Con un reloj
 * propio y no con AbortSignal.timeout, que no existe en los teléfonos de antes de 2022. */
const ESPERA = 20;

async function trae(ruta, control) {
  const r = await fetch(new URL(ruta, SITIO), { signal: control.signal });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export async function pide(ruta) {
  const control = new AbortController(), reloj = setTimeout(() => control.abort(), ESPERA * 1000);
  try {
    return await trae(ruta, control);
  } catch (e) {
    const porque = control.signal.aborted ? `no respondió en ${ESPERA} segundos` : e.name === 'TypeError' ? 'sin conexión' : e.message;
    throw new Error(`${ruta}: ${porque}`);
  } finally {
    clearTimeout(reloj);
  }
}

export const LIMA_CALLAO = /^(1501|0701)/;
/** Con estos dos se dibuja el recuadro de Lima y Callao. */
const DEL_RECUADRO = ['15', '07'];

export class Geografia {
  constructor(trae = pide) {
    this.trae = trae;
    this.pais = null;
    /** Por qué no hay mapa, si no llegó el del país. */
    this.falla = '';
    this.bordes = {};
    /** Los departamentos cuyos límites no llegaron: su mapa sale igual, solo con el contorno. */
    this.sinBordes = new Set();
  }

  async abre(depto) {
    const limites = [...DEL_RECUADRO, depto].map((d) => this.acerca(d));
    try {
      const pais = await this.trae('assets/peru-map.json');
      if (!pais?.departments || !pais.points) throw new Error('assets/peru-map.json: llegó incompleto');
      this.pais = pais;
    } catch (e) {
      this.falla = e.message;
    }
    await Promise.all(limites);
    return this;
  }

  /** Trae los límites de los distritos de un departamento, una sola vez. Si no llegan, se vuelven a pedir la próxima. */
  async acerca(depto) {
    if (!depto || this.bordes[depto]) return;
    try {
      const { districts } = await this.trae(`assets/distritos/${depto}.json`);
      if (!districts) throw new Error('llegó incompleto');
      this.bordes[depto] = districts;
      this.sinBordes.delete(depto);
    } catch {
      this.sinBordes.add(depto);
    }
  }

  /** Los distritos que cumplen ``prueba``, entre los que ya llegaron. */
  distritos(prueba) {
    return Object.values(this.bordes).flatMap((x) => Object.entries(x)).filter(([c]) => prueba(c)).map(([c, d]) => ({ d, clase: 'den-distrito', depto: c.slice(0, 2), distrito: c }));
  }

  departamentos() {
    return this.pais.departments.map((d) => ({ d: d.d, clase: 'den-tierra', depto: d.code }));
  }

  puntos(prueba) {
    return Object.entries(this.pais.points).filter(([c]) => c.length === 6 && prueba(c)).map(([, p]) => p);
  }
}
