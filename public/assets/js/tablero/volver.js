// Atrás, Adelante y recargar devuelven a donde la persona estaba, como en el resto del sitio (lib/ruta.js y lib/lugar.js). Un enlace nuevo
// empieza arriba. Solo vuelven la altura, lo que estaba abierto y el foco: los filtros, el mapa y lo escrito los guarda cada pantalla.
import { sostiene, sueltaTodo, tomaLugar } from '../lib/lugar.js';
import * as RUTA from '../lib/ruta.js';

export function volver(raiz) {
  let mio = null;
  const toma = () => { const { y, alto, ancla, foco, abiertos } = tomaLugar(raiz); return { y, alto, ancla, foco, abiertos }; };

  function suelta() {
    mio?.descarta();
    mio = null;
    sueltaTodo();
  }

  return {
    /** Al abrir la página: dónde estaba, si recargó o volvió de otro sitio. */
    empieza: () => RUTA.empieza(toma),
    /** Cambió la dirección: guarda dónde estaba y dice dónde estuvo en la que llega, o null. Va antes de dibujar. */
    llega: () => RUTA.llega(toma),
    suelta,
    /** ``llegara``: lo que se ve aún se está pidiendo, y mientras tanto la página conserva su alto. Con lo ya dibujado no: estiraba las columnas, que
     * toman el alto de la página.
     * Lleva a ``lugar`` y lo sostiene hasta que ``listo`` se cumpla y se acomode lo que llegue, o hasta que la persona haga algo. */
    a(lugar, listo, llegara) {
      suelta();
      const este = mio = sostiene(raiz, lugar);
      if (!llegara || !lugar.y) raiz.style.minHeight = ''; // ni «0px»: taparía el alto de la hoja de estilo
      listo.then(() => { if (mio === este) { mio = null; este.termina(); } });
    },
  };
}
