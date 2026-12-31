// Pone en la página de los expertos los umbrales de nivel y de cambio: la sugerencia en gris dentro de cada casilla y, al pie de cada ficha, con qué se calculó. Sirve con cualquier
// versión de la página: si no encuentra dónde ponerlos, si ya los tiene o si falta un indicador, avisa y no escribe nada. No toca los cortes, los identificadores ni lo que ya se guardó.
// Uso: node pon-umbrales.mjs entrada.html salida.html
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const aqui = (n) => readFileSync(new URL(n, import.meta.url), 'utf8');
/** [lo que busca, lo que pone]. Cada uno tiene que estar una sola vez. */
const LUGARES = () => [
  ['</style>', `${aqui('pagina.css')}</style>`],
  ['<section aria-label="Cortes" id="editor"></section></div>', '<div>${window.umbralesV(k.id)}<section aria-label="Cortes" id="editor"></section></div></div>'],
  ['<section id="deps" style="margin-top:26px"></section></article></div>', '<section id="deps" style="margin-top:26px"></section>${window.umbralesPie(k.id)}</article></div>'],
  ["db = x; sinDb = false; db.collection('cortes')", "db = x; sinDb = false; window.umbralesDb(x); db.collection('cortes')"],
  ["const paquete = () => ({ esquema: 'cortes-gravedad/1', hecho: new Date().toISOString(),", "const paquete = () => ({ esquema: 'cortes-gravedad/1', hecho: new Date().toISOString(), niveles: window.umbralesPaquete(),"],
  ['  pinta(); return `${ok} cortes cargados', '  const niv = window.umbralesCarga(d.niveles); pinta(); return `${niv ? `${niv} con umbrales de nivel o de cambio. ` : \'\'}${ok} cortes cargados'],
];
export const fichasDe = (html) => JSON.parse(html.match(/<script>window\.DATOS=(.*?);?<\/script>/s)[1]).kpis.map((k) => k.id);
export function conUmbrales(html, umbrales = JSON.parse(aqui('umbrales.json'))) {
  if (html.includes('window.UMBRALES=')) throw new Error('La página ya tiene los umbrales: parta de la versión sin ellos');
  const sin = fichasDe(html).filter((id) => !umbrales[id]);
  if (sin.length) throw new Error(`Fichas sin umbral en umbrales.json: ${sin.join(', ')}`);
  let con = html;
  for (const [busca, pone] of LUGARES()) {
    if (con.split(busca).length !== 2) throw new Error(`La página cambió: se esperaba una sola vez «${busca.slice(0, 60)}»`);
    con = con.replace(busca, () => pone);
  }
  const datos = JSON.stringify(umbrales).replaceAll('<', '\\u003c');
  return con.replace(/(<script>window\.DATOS=.*?<\/script>)/s, (todo) => `${todo}\n<script>window.UMBRALES=${datos}</script>\n<script>${aqui('pagina.js')}</script>`);
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) writeFileSync(process.argv[3], conUmbrales(readFileSync(process.argv[2], 'utf8')));
