// Prueba la página de umbrales entera en un navegador, antes de publicarla. Compara la nueva con la que está publicada y dice qué falla y en qué ficha.
// Uso: node prueba-pagina.mjs publicada.html nueva.html [ficha-que-cambia=motivo ...]
// Una ficha cuya cifra cambia a propósito se nombra con su motivo; cualquier otra diferencia es una falla.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const [vieja, nueva, ...cambian] = process.argv.slice(2), aProposito = Object.fromEntries(cambian.map((c) => c.split('=')));
const url = (f, id = '') => pathToFileURL(resolve(f)).href + (id && `#ficha-${id}`), espera = (p, ms = 350) => p.waitForTimeout(ms);
const fallas = [], falla = (que, donde) => fallas.push(`${que}: ${[donde].flat().join(', ')}`);

const enFicha = () => {
  const h = document.querySelector('.tit h2')?.getBoundingClientRect(), t = document.querySelector('.ftes')?.getBoundingClientRect(), v = (s) => document.querySelector(s)?.textContent ?? '';
  return { cifra: v('#cifra') + v('#razon'), cortes: [...document.querySelectorAll('#editor input,#editor select,#editor textarea')].map((x) => x.value).join('|'),
    enlaces: document.querySelectorAll('.tit .fte').length, desborda: document.documentElement.scrollWidth > innerWidth, derecha: !h || !t || t.left >= h.right };
};
async function lee(b, f, width) {
  const p = await b.newPage({ viewport: { width, height: 800 } }), errores = [], fichas = {};
  p.on('pageerror', (e) => errores.push(e.message));
  await p.goto(url(f)); await espera(p);
  for (const id of await p.evaluate(() => window.DATOS.kpis.map((k) => k.id))) {
    await p.evaluate((i) => { location.hash = `ficha-${i}`; return new Promise((r) => setTimeout(r, 20)); }, id);
    fichas[id] = await p.evaluate(enFicha);
  }
  const rotas = await p.evaluate(async () => {
    const faltan = new Set(Object.entries(window.DATOS.kpis).flatMap(([, k]) => k.evid?.c || []).filter((c) => window.CAPS64 && !window.CAPS64[c] && !window.CAPS64[`${c}-z`]));
    return window.CAPS64 ? [...faltan] : ['la página no trae las capturas adentro'];
  });
  await p.close();
  return { errores, fichas, rotas };
}
const donde = (o, f) => Object.keys(o).filter((id) => f(o[id], id));
function compara(a, n, tel) {
  const revisa = [['Ficha que se perdió', donde(a.fichas, (_, i) => !n.fichas[i])], ['Cifra o color distinto', donde(n.fichas, (x, i) => a.fichas[i] && a.fichas[i].cifra !== x.cifra && !aProposito[i])],
    ['Cortes distintos', donde(n.fichas, (x, i) => a.fichas[i] && a.fichas[i].cortes !== x.cortes)], ['Sin enlace a su fuente', donde(n.fichas, (x) => !x.enlaces)],
    ['La fuente no está a la derecha del nombre', donde(n.fichas, (x) => !x.derecha)], ['Se desborda en computadora', donde(n.fichas, (x) => x.desborda)], ['Se desborda en teléfono', donde(tel.fichas, (x) => x.desborda)],
    ['Capturas que faltan', n.rotas], ['Errores de la página', [...n.errores, ...tel.errores]]];
  for (const [que, l] of revisa) if (l.length) falla(que, l);
}
const guardado = (p) => p.evaluate(() => JSON.parse(localStorage.getItem('umbrales-semaforo-1') || '{}'));
async function guarda(p, n) { await p.fill('#minimo', n); await p.fill('#de', 'Prueba'); await p.click('#guardar'); await espera(p); }
async function dosPestañas(b) {
  const c = await b.newContext(); c.setDefaultTimeout(5000); const a = await c.newPage(), z = await c.newPage();
  await a.goto(url(nueva, 'dengue-se')); await z.goto(url(nueva, 'leptospirosis-se')); await espera(a);
  await guarda(a, '71'); await guarda(z, '72');
  const { guard = {} } = await guardado(a);
  if (guard['dengue-se']?.minimo !== 71 || guard['leptospirosis-se']?.minimo !== 72) falla('Dos pestañas: se perdió lo guardado', JSON.stringify(Object.keys(guard)));
  await z.goto(url(nueva, 'dengue-se')); await espera(z); await z.fill('#minimo', '80'); await guarda(a, '90');
  if (await z.inputValue('#minimo') !== '80') falla('Dos pestañas: otra borró lo que se estaba escribiendo', 'dengue-se');
  if (!/Otra persona/.test(await z.locator('#aviso').innerText())) falla('Dos pestañas: no avisa que otra guardó el mismo corte', 'dengue-se');
  await a.click('#pasar'); const texto = await a.inputValue('#todo'); await c.close();
  return texto;
}
async function pasaAOtra(b, texto) {
  const p = await (await b.newContext()).newPage(); p.setDefaultTimeout(5000); await p.goto(url(nueva, 'dengue-se')); await p.click('#pasar');
  await p.setInputFiles('#abrir', { name: 'cortes.json', mimeType: 'application/json', buffer: Buffer.from(texto) }); await espera(p, 700);
  if ((await guardado(p)).guard?.['dengue-se']?.minimo !== 90) falla('El archivo exportado no se abre en otro navegador', await p.locator('#dlgr').innerText());
  await p.setInputFiles('#abrir', { name: 'roto.json', mimeType: 'application/json', buffer: Buffer.from(texto.slice(0, 200)) }); await espera(p);
  if (!/no es un archivo de cortes/.test(await p.locator('#dlgr').innerText())) falla('Un archivo cortado no se explica', await p.locator('#dlgr').innerText());
}
const b = await chromium.launch();
const [a, n, tel] = await Promise.all([lee(b, vieja, 1366), lee(b, nueva, 1366), lee(b, nueva, 390)]);
compara(a, n, tel);
/** Una prueba que se corta es una falla más: no tapa las que ya se hallaron. */
const intenta = (que, f) => f().catch((e) => falla(`${que}: no se pudo terminar`, e.message.split('\n').slice(0, 3).join(' ')));
const texto = await intenta('Dos pestañas', () => dosPestañas(b));
if (texto) await intenta('Abrir el archivo exportado', () => pasaAOtra(b, texto));
await b.close();
for (const [id, motivo] of Object.entries(aProposito)) console.log(`Cambia a propósito: ${id}, ${motivo}`);
console.log(fallas.length ? `${fallas.length} fallas:\n- ${fallas.join('\n- ')}` : `Bien: ${Object.keys(n.fichas).length} fichas, en computadora y en teléfono, con dos pestañas y pasando el archivo a otro navegador.`);
process.exitCode = fallas.length ? 1 : 0;
