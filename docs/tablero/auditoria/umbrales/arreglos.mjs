// Corrige lo que se halló al tratar de romper la página de umbrales (docs/rondas/2026-12-30-umbrales-equipo-rojo.md), sobre cualquier versión de la página.
// Cada arreglo busca su sitio exacto: si la página cambió de forma, dice cuál no encontró y no escribe nada. Se puede correr otra vez: lo que ya está, se deja.
// Uso: node arreglos.mjs entrada.html salida.html
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const aqui = (n) => readFileSync(new URL(n, import.meta.url), 'utf8');
const enScript = (x) => JSON.stringify(x).replaceAll('<', '\\u003c');

const MEMORIA = `let sabido = copiaL({ borr, guard, base }), mios = new Set(); function copiaL(x) { return JSON.parse(JSON.stringify(x)); }
const memoria = () => { const j = window.UnionTresVias(sabido, { borr, guard, base }, lee(), mios); mios = j.mios; delete j.mios; ({ borr, guard, base } = j); const t = JSON.stringify(j); try { if (t !== localStorage.getItem(LS)) localStorage.setItem(LS, t); sabido = copiaL(j); return true; } catch { return false; } };
addEventListener('storage', (e) => { if (e.key !== LS) return; const g = lee().guard || {}; recibe({ metadata: { fromCache: true }, docs: Object.entries(g).map(([id, x]) => ({ id, data: () => x })) }); });`;
const ABRIR = `<label class="abrir">Abrir un archivo guardado<input type="file" id="abrir" accept=".json,application/json"></label>`;
const ABRIR_JS = `document.addEventListener('change', async e => { if (e.target.id !== 'abrir' || !e.target.files[0]) return; const f = e.target.files[0]; e.target.value = ''; try { $('#todo').value = await f.text(); } catch { $('#dlgr').textContent = 'No se pudo leer ' + f.name + '. No se cambió nada.'; return; } $('#dlgr').textContent = 'Cargando…'; $('#dlgr').textContent = f.name + ': ' + await carga($('#todo').value); });`;

/** [nombre, señal de que ya está, lo que se busca, lo que se pone]. */
export const ARREGLOS = [
  ['dos pestañas', 'window.UnionTresVias(sabido', 'const memoria = () => { try { localStorage.setItem(LS, JSON.stringify({ borr, guard, base })); return true; } catch { return false; } };', () => MEMORIA],
  ['unión de tres vías', 'window.UnionTresVias = (', '<script>window.FUENTES=', (b) => `<script>${aqui('memoria.js')}</script>\n${b}`],
  ['fecha que no ha llegado', 'r.hasta > k.leido', ": tramoT(r) + ({ promedio:", () => ': tramoT(k.leido && r.hasta > k.leido ? { ...r, hasta: k.leido } : r) + ({ promedio:'],
  ['aviso al guardar', 'antes de abrir una versión nueva', 'Guardado en este navegador. Al terminar, use «Exportar o importar».', () => 'Guardado en este navegador. Al terminar, y antes de abrir una versión nueva de esta página, use «Exportar o importar»: el archivo nuevo puede abrir sin lo que guardó aquí.'],
  ['abrir un archivo', 'id="abrir"', '<button id="cargar">', (b) => `${ABRIR}${b}`],
  ['abrir un archivo: lectura', "e.target.id !== 'abrir'", 'let arr = null;', (b) => `${ABRIR_JS}\n${b}`],
  // El nombre que oye un lector de pantalla debe incluir lo que se ve (WCAG 2.5.3): se veía «1» y se oía «Sustento del nivel».
  ['nombre de la nota 1', 'aria-label="1, sustento', 'aria-label="Sustento del nivel">1<', () => 'aria-label="1, sustento del nivel">1<'],
  ['nombre de la nota 2', 'aria-label="2, sustento', 'aria-label="Sustento del cambio">2<', () => 'aria-label="2, sustento del cambio">2<'],
  ['estilo de abrir', '.abrir{', '</style>', (b) => `.abrir{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border:1px solid var(--borde);border-radius:8px;cursor:pointer}.abrir input{position:absolute;opacity:0;width:1px;height:1px}.abrir:focus-within{outline:3px solid currentColor;outline-offset:2px}\n${b}`],
];
function uno(html, [nombre, ya, busca, pone]) {
  if (html.includes(ya)) return html;
  const veces = html.split(busca).length - 1;
  if (veces !== 1) throw new Error(`Arreglo «${nombre}»: su sitio aparece ${veces} veces y debía aparecer una. La página cambió; no se escribió nada. Se buscaba: ${busca.slice(0, 90)}`);
  return html.replace(busca, () => pone(busca));
}

/** Lo que dice el reporte enlazado, junto a él: la cifra grande puede juntar varios días y no coincidir. */
const DICE = /<script>\/\*que-dice\*\/.*?<\/script>\n?/s;
export function conDice(html, d = JSON.parse(aqui('que-dice.json'))) {
  const ids = new Set(fichas(html)), sobran = Object.keys(d.fichas).filter((id) => !ids.has(id));
  if (sobran.length) throw new Error(`que-dice.json nombra fichas que la página no tiene: ${sobran.join(', ')}`);
  const guion = `<script>/*que-dice*/(function(){const D=${enScript(textos(d))},v=window.fuentesV;window.fuentesV=(id)=>{const h=v(id);return D[id]&&h?h.replace(/<\\/div>$/,'<p class="fnota dice">'+D[id]+'</p></div>'):h}}());</script>\n`;
  const sin = html.replace(DICE, ''), ancla = '<script>{\nconst M = window.Motor';
  if (sin.split(ancla).length !== 2) throw new Error('«Qué dice el reporte»: no se halló dónde empieza el programa de la página. No se escribió nada.');
  return sin.replace(ancla, () => guion + ancla);
}
const seguro = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
export const textos = (d) => Object.fromEntries(Object.entries(d.fichas).map(([id, x]) => [id, seguro(x.dice || d.comunes[x.comun])]));
export function fichas(html) {
  const i = html.indexOf('window.DATOS='), fin = html.indexOf('</script>', i);
  if (i < 0) throw new Error('La página no trae window.DATOS');
  return JSON.parse(html.slice(i + 13, fin).replace(/;?\s*$/, '')).kpis.map((k) => k.id);
}
export const arregla = (html) => conDice(ARREGLOS.reduce(uno, html));

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) writeFileSync(process.argv[3], arregla(readFileSync(process.argv[2], 'utf8')));
