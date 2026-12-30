// Saca de la página de los expertos solo lo que piden las cuentas, para no guardar aquí la página entera (casi 9 MB con sus capturas).
// Uso: node saca-datos.mjs pagina.html. Escribe datos.json; después corra genera.mjs.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export const datosDe = (html) => JSON.parse(html.match(/<script>window\.DATOS=(.*?);?<\/script>/s)[1]).kpis;
export const loQuePide = ({ id, nombre, unidad, cada, modo, peor, incompletos, suma, puntos, poblacion, corte }) => ({ id, nombre, unidad, cada, modo, peor, incompletos, suma, puntos, ...(poblacion?.PE && { poblacion: { PE: poblacion.PE } }), corte: { minimo: corte?.minimo || 0 } });
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) writeFileSync(new URL('datos.json', import.meta.url), `[\n${datosDe(readFileSync(process.argv[2], 'utf8')).map((k) => JSON.stringify(loQuePide(k))).join(',\n')}\n]\n`);
