// Pone en la página de los expertos las fichas del subtema «Alimentos» (alimentos.mjs), con su fuente, sus capturas y sus umbrales propuestos.
// De las otras fichas solo toca el corte provisional del Chira en Sullana (chira.mjs). Se puede correr otra vez: las que ya están se ponen al día en su sitio. Si falta algo, lo nombra y no escribe nada.
// Uso: node pon-alimentos.mjs entrada.html salida.html  (antes: historia-alimentos.mjs y docs/tablero/umbrales/genera.mjs; después: arreglos.mjs)
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { capturasDeAlimentos, fichasDeAlimentos, imagenes, yaEnTablero } from './alimentos.mjs';
import { conChira } from './chira.mjs';
import { fuentes } from './pon-fuentes.mjs';

const TEMA = 'alimentario', HORA = '3:06 p. m.';
/** [lo que hay antes, los datos, lo que sigue]. En la página los datos van en una línea y sin «<», así que acaban en la primera llave seguida de «;», fin de línea o </script>. */
function partes(html, nombre) {
  const abre = `<script>window.${nombre}=`, i = html.indexOf(abre), desde = i + abre.length, fin = /\}(?=;?\n|;?<\/script>)/g;
  fin.lastIndex = desde;
  const m = i < 0 ? null : fin.exec(html);
  if (!m) throw new Error(`La página no trae window.${nombre}: no se escribió nada`);
  return [html.slice(0, desde), html.slice(desde, m.index + 1), html.slice(m.index + 1)];
}
const lee = (html, nombre) => JSON.parse(partes(html, nombre)[1]);
const pon = (html, nombre, datos) => { const [antes, , sigue] = partes(html, nombre); return `${antes}${JSON.stringify(datos).replaceAll('<', '\\u003c')}${sigue}`; };

/** Las nuevas van después de la última de su tema; las que ya estaban conservan su lugar. */
export function conFichas(kpis, nuevas) {
  const de = Object.fromEntries(nuevas.map((k) => [k.id, k])), choca = kpis.find((k) => de[k.id] && k.tema !== TEMA);
  if (choca) throw new Error(`«${choca.id}» ya es una ficha de otro tema: no se escribió nada`);
  const van = kpis.map((k) => de[k.id] || k), hay = new Set(kpis.map((k) => k.id)), fin = van.findLastIndex((k) => k.tema === TEMA) + 1;
  if (!fin) throw new Error(`La página no trae fichas del tema «${TEMA}»: no se escribió nada`);
  return [...van.slice(0, fin), ...nuevas.filter((k) => !hay.has(k.id)), ...van.slice(fin)];
}
const sinEso = (ids, donde, que) => { const f = ids.filter((id) => !donde(id)); if (f.length) throw new Error(`${que}: ${f.join(', ')}. No se escribió nada`); };
function revisa(kpis, caps, imgs, f, umbrales) {
  const ids = kpis.map((k) => k.id), pide = [...new Set(kpis.flatMap((k) => k.evid?.c || []))];
  sinEso(ids, (id) => f.fichas[id]?.length, 'Fichas sin fuente en fuentes.json');
  sinEso(ids.flatMap((id) => f.fichas[id]), (e) => f.enlaces[e], 'Fuentes sin enlace en fuentes.json');
  sinEso(ids, (id) => umbrales[id], 'Fichas sin umbral en docs/tablero/umbrales/umbrales.json (corra saca-datos.mjs y genera.mjs)');
  sinEso(pide, (c) => caps[c] && imgs[c], 'Capturas citadas que no están');
}
/** Dos fichas de antes que la página de alimentos también muestra: sin esto dirían que el Tablero no las tiene. No cambia ni su dato ni su corte. */
const conTablero = (kpis) => kpis.map((k) => { const visor = yaEnTablero(k); return visor ? { ...k, visor } : k; });
const deDisco = () => JSON.parse(readFileSync(new URL('../../umbrales/umbrales.json', import.meta.url), 'utf8'));
/** Primera pasada, para sacar las series con que se calculan los umbrales: solo pone las fichas. */
export const soloFichas = (html, nuevas = fichasDeAlimentos()) => { const d = lee(html, 'DATOS'); return pon(html, 'DATOS', { ...d, kpis: conFichas(d.kpis, nuevas) }); };
export function conAlimentos(html, { nuevas = fichasDeAlimentos(), caps = capturasDeAlimentos(HORA), imgs = imagenes(), f = fuentes(), umbrales = deDisco() } = {}) {
  const d = lee(html, 'DATOS'), kpis = conTablero(conFichas(d.kpis, nuevas)).map((k) => conChira(k, umbrales)), datos = { ...d, caps: { ...d.caps, ...caps }, kpis }, todas = { ...lee(html, 'CAPS64'), ...imgs };
  revisa(kpis, datos.caps, todas, f, umbrales);
  const { logos } = lee(html, 'FUENTES'), van = Object.fromEntries(kpis.map((k) => [k.id, umbrales[k.id]]));
  return [['DATOS', datos], ['CAPS64', todas], ['FUENTES', { ...f, logos }], ['UMBRALES', van]].reduce((h, [n, x]) => pon(h, n, x), html);
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const [entrada, salida, modo] = process.argv.slice(2), html = readFileSync(entrada, 'utf8');
  writeFileSync(salida, modo === '--solo-fichas' ? soloFichas(html) : conAlimentos(html));
}
