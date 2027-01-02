// Lo que piden los mapas que se acercan: los límites, la capital de cada distrito, los ríos, las manzanas en riesgo y los sitios de
// OpenStreetMap. Cada archivo se pide una vez y solo en el paso que lo usa: el de sitios de Lima pesa 2,6 MB y va recién en la ciudad.
import { cauces } from './cauces.js';
import { geografia, pideJson } from './cortes-geo.js';
import { sitiosDe } from './zoom-dibujo.js';

const SOLOS = { capitales: ['assets/capitales.json', (x) => x.districts], manzanas: ['assets/capas/manzanas-riesgo.json', (x) => x] };

export function almacen({ avisa, pide = pideJson }) {
  const limites = geografia({ avisa, pide }), rios = cauces({ avisa, pide }), pedidos = new Set();
  const datos = { get pais() { return limites.datos.pais; }, distritos: limites.datos.distritos, rios: rios.datos, capitales: null, manzanas: null, finos: {}, sitios: {}, fechaSitios: '', faltan: new Set() };
  /** Lo que no llega se vuelve a pedir la próxima vez que haga falta; mientras, el mapa dice qué le falta. */
  async function trae(cual, ruta, guarda) {
    if (pedidos.has(cual)) return;
    pedidos.add(cual);
    try { guarda(await pide(ruta)); datos.faltan.delete(cual); } catch { pedidos.delete(cual); datos.faltan.add(cual); }
    avisa();
  }
  const solo = (cual) => trae(cual, SOLOS[cual][0], (x) => { datos[cual] = SOLOS[cual][1](x); });
  /** Los límites de cerca, a 55 m. Mientras no llegan se ven los otros, a 440 m. */
  const deFinos = (depto) => trae(`finos-${depto}`, `assets/distritos-cerca/${depto}.json`, (x) => { datos.finos[depto] = x.districts; });
  const deSitios = (depto) => trae(`sitios-${depto}`, `assets/tablero/lugares/${depto}.json`, (x) => { datos.sitios[depto] = sitiosDe(x); datos.fechaSitios = x.fecha; });
  return {
    datos,
    falla: () => limites.datos.falla,
    /** Lo que hace falta para ver ese lugar. */
    pide({ depto, distrito, ciudad }) {
      limites.trae(depto ? [depto] : []);
      if (!depto) return;
      solo('capitales');
      rios.trae(depto);
      if (distrito) { solo('manzanas'); deFinos(depto); }
      if (ciudad) deSitios(depto);
    },
  };
}
