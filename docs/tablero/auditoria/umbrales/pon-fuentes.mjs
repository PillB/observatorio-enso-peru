// Pone en la página de umbrales la institución y el enlace de cada ficha, al lado de su nombre. Sirve con cualquier versión de la página: si no encuentra dónde
// ponerlo, o si una ficha no tiene fuente, avisa y no escribe nada. No toca los cortes ni los identificadores con que se guardan las decisiones.
// Uso: node pon-fuentes.mjs entrada.html salida.html
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const aqui = (n, como) => readFileSync(new URL(n, import.meta.url), como);
const LUGARES = [
  ['</style>', (css) => `${css}</style>`],
  ['<div class="cab"><div><h2>${esc(nom(k))}</h2>', () => '<div class="tit"><h2>${esc(nom(k))}</h2>${window.fuentesV(k.id)}</div><div class="cab"><div>'],
];
export const fuentes = () => JSON.parse(aqui('fuentes.json', 'utf8'));
export const fichasDe = (html) => JSON.parse(html.match(/<script>window\.DATOS=(.*?);?<\/script>/s)[1]).kpis.map((k) => k.id);
function cambiaUna(html, busca, pone) {
  if (html.split(busca).length !== 2) throw new Error(`La página cambió: se esperaba una sola vez «${busca.slice(0, 50)}»`);
  return html.replace(busca, () => pone);
}
export function conFuentes(html, f = fuentes()) {
  const sin = fichasDe(html).filter((id) => !f.fichas[id]?.length);
  if (sin.length) throw new Error(`Fichas sin fuente en fuentes.json: ${sin.join(', ')}`);
  const logos = Object.fromEntries([...new Set(Object.values(f.instituciones).map((i) => i.logo))].map((l) => [l, `data:image/png;base64,${aqui(`logos/${l}.png`, 'base64')}`]));
  const datos = JSON.stringify({ ...f, logos }).replaceAll('<', '\\u003c');
  const [estilo, titulo] = LUGARES, con = cambiaUna(cambiaUna(html, estilo[0], estilo[1](aqui('fuentes.css', 'utf8'))), titulo[0], titulo[1]());
  return con.replace(/(<script>window\.DATOS=.*?<\/script>)/s, (todo) => `${todo}\n<script>window.FUENTES=${datos}</script>\n<script>${aqui('fuentes.js', 'utf8')}</script>`);
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) writeFileSync(process.argv[3], conFuentes(readFileSync(process.argv[2], 'utf8')));
