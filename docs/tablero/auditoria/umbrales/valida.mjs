// ¿Cada ficha de la página de umbrales abre con la misma cifra que el Tablero? Abre la página en un navegador, ficha por ficha, y lee su número grande: no depende
// de cómo esté escrita. Lo esperado lo calcula visor.mjs con el código del Tablero.
// Uso: node valida.mjs pagina.html externo.json [salida.json]. En vez del documento se le puede dar la salida de otra corrida (cifras-del-tablero.json). Termina con error si alguna no coincide.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { visorDe } from './visor.mjs';

const limpio = (t) => t.replace(/[\s\u00a0\u202f]/g, '').replace('−', '-').replace(/^S\//, '').replace(/^\+/, '').replace(/%$/, '');
/** El número que se lee, sin moneda ni signo de porcentaje: «S/ 2,54» → 2.54. Un punto con tres cifras detrás separa miles. */
export const numero = (t) => (/\d/.test(t) ? Number(limpio(t).replace(/\.(?=\d{3})/g, '').replace(',', '.').match(/^-?[\d.]+/)?.[0]) : NaN);
const decimales = (t) => (limpio(t).split(',')[1] || '').length;
/** Iguales con los decimales de quien muestra menos. */
export function iguales(uno, otro) {
  const d = Math.min(decimales(uno), decimales(otro)), [a, b] = [uno, otro].map(numero);
  return Math.abs(a - b) <= 0.5 * 10 ** -d + 1e-9;
}
/** Lo que muestra el Tablero al abrir: lo que va desde el 1 de noviembre o, si no se suma, lo último. */
export const alAbrir = (ficha) => ficha.temporada || ficha.hoy;
export function compara(vistas, { fichas }) {
  return Object.entries(fichas).map(([id, f]) => {
    const de = alAbrir(f);
    return de && { id, tablero: de.dicho, pagina: vistas[id] ?? '', igual: iguales(vistas[id] ?? '', de.dicho) };
  }).filter(Boolean);
}

export async function lee(ruta) {
  const { chromium } = createRequire(import.meta.url)('playwright');
  const navegador = await chromium.launch(), p = await navegador.newPage({ viewport: { width: 1366, height: 900 } }), errores = [];
  p.on('pageerror', (e) => errores.push(e.message));
  await p.goto(`${pathToFileURL(resolve(ruta))}`, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('#cifra');
  const ids = await p.evaluate(() => window.DATOS.kpis.map((k) => k.id)), vistas = {};
  for (const id of ids) {
    await p.evaluate((i) => { location.hash = `ficha-${i}`; return new Promise((listo) => { setTimeout(listo, 30); }); }, id);
    vistas[id] = await p.evaluate(() => document.querySelector('#cifra .num')?.textContent ?? '');
  }
  await navegador.close();
  return { ids, vistas, errores };
}

async function principal([pagina, externo, salida]) {
  const { ids, vistas, errores } = await lee(pagina), doc = JSON.parse(readFileSync(externo, 'utf8')), visor = doc.fichas ? doc : visorDe(doc, ids);
  const filas = compara(vistas, visor), mal = filas.filter((f) => !f.igual);
  console.log(`Datos del Tablero: ${visor.leido}. Fichas: ${ids.length}. Con cifra en el Tablero: ${filas.length}. Iguales: ${filas.length - mal.length}. Distintas: ${mal.length}. Errores de la página: ${errores.length}`);
  for (const f of mal) console.log(`- ${f.id}: Tablero ${f.tablero} · página ${f.pagina || 'sin cifra'}`);
  errores.forEach((e) => console.log(`! ${e}`));
  if (salida) writeFileSync(salida, `${JSON.stringify(visor, null, 1)}\n`);
  process.exitCode = mal.length || errores.length ? 1 : 0;
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) await principal(process.argv.slice(2));
