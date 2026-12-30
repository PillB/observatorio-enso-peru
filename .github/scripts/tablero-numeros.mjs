// Los números grandes de «Cómo amaneció», calculados con el documento recién armado y con el mismo código de la página. Una fuente puede
// llegar «ok» y su número salir «s/d» porque cambió un nombre o una familia: ninguna otra revisión lo ve, porque todas miran las fuentes.
// Uso: node tablero-numeros.mjs externo.json [reporte.json]. Con el reporte, los que faltan van a la incidencia (tablero-fuentes.cjs).
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const JS = new URL('../../public/assets/js/tablero/', import.meta.url);
const [{ afuera }, { cincoTemas }, { completo }] = await Promise.all(['modelo1.js', 'temas.js', 'completo.js'].map((f) => import(new URL(f, JS))));

/** Los que no se pueden dar a la hora del documento: [{id, tema, que, motivo}]. */
export function sinDato(doc) {
  const externo = completo(doc), filas = afuera({ externo, interno: null, prospectiva: null, hechos: null }, Date.parse(externo.generadoEn));
  return cincoTemas(filas).flatMap((t) => [...t.numeros, ...t.despues].filter((x) => !x.hay)
    .map((x) => ({ id: x.id, tema: t.titulo, que: x.linea || x.que, motivo: x.motivo || 'No llegó su fuente' })));
}

function principal([ruta, reporte]) {
  const faltan = sinDato(JSON.parse(readFileSync(ruta, 'utf8')));
  console.log(faltan.length ? `Números grandes sin dato: ${faltan.length}` : 'Números grandes: todos con dato');
  for (const x of faltan) console.log(`- ${x.tema}: ${x.que} (${x.id}). ${x.motivo}`);
  if (reporte) writeFileSync(reporte, JSON.stringify({ ...JSON.parse(readFileSync(reporte, 'utf8')), numeros: faltan }));
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) principal(process.argv.slice(2));
