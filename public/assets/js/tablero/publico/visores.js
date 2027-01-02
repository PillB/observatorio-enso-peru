// Los diez visores de alimentos (#/publico/visores[/<visor>[/<escena>]]). Trae los datos una vez, los revisa y los pone; recién
// entonces carga los dibujos, que los leen al empezar. Qué enseña cada uno y cómo se renueva, en docs/tablero/visores.md.
import { pon } from '../visores/puesto.js';
import { pide } from './dengue-geo.js';
import { revisa, revisaGeografia } from './visores-documento.js';

const CARPETA = 'assets/tablero/visores/';
let cargada = null;

async function carga() {
  const [datos, geografia] = await Promise.all([pide(`${CARPETA}datos.json`), pide(`${CARPETA}geografia.json`)]);
  revisa(datos);
  pon(datos, revisaGeografia(geografia, datos));
  return import('./visores-pantalla.js');
}
/** Una sola vez por página: los dibujos guardan lo que leyeron. Si falla, la próxima visita vuelve a pedir. */
const unaVez = () => { cargada ??= carga().catch((e) => { cargada = null; throw e; }); return cargada; };

export async function montar(caja, { resto, anota }) {
  const { arma } = await unaVez();
  if (!caja.isConnected) return; // mientras llegaban los datos, la persona abrió otra cosa
  arma(caja, { resto, anota });
}
