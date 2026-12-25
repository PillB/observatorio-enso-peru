// El puente entre la herramienta de Python y las reglas de logica.mjs: recibe un pedido en JSON y responde en JSON.
import { arma, enJson, frase, hereda, indice, lee, normaliza, perdidas, resumen } from './logica.mjs';

const partes = [];
for await (const p of process.stdin) partes.push(p);
const { fuente, capturas, texto, antes, hechas, pr } = JSON.parse(Buffer.concat(partes).toString('utf8'));

try {
  const lugares = indice(arma(fuente, capturas)), doc = normaliza(lee(texto), fuente), viejas = normaliza(lee(antes), fuente).marcas;
  doc.marcas = hereda(doc.marcas, viejas);
  const faltan = hechas.filter((id) => !doc.marcas.some((m) => m.id === id));
  if (faltan.length) throw new Error(`No existe la marca ${faltan.join(', ')}.`);
  doc.marcas = doc.marcas.map((m) => (hechas.includes(m.id) ? { ...m, hecha: true, pr } : m));
  const ajenos = doc.marcas.map((m) => m.lugar).filter((id) => !lugares.has(id));
  process.stdout.write(JSON.stringify({ json: enJson(doc), resumen: resumen(doc, fuente, lugares), marcas: doc.marcas.length, ajenos, perdidas: perdidas(doc.marcas, viejas).map((m) => frase(m, fuente, lugares)) }));
} catch (e) {
  process.stdout.write(JSON.stringify({ error: e.message }));
}
