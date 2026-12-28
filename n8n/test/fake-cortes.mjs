// Sunass, GitHub y Gemini falsos para probar el flujo de cortes de agua sin tocar los de verdad. Los cortes son
// sintéticos: copias de dos filas y fichas reales (con el trabajador inventado) con otro código y otra fecha.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { deflateSync } from 'node:zlib';

const FIX = new URL('fixtures/cortes-agua/', import.meta.url);
const HTML = readFileSync(new URL('registro.html', FIX), 'utf8');
const FICHAS = JSON.parse(readFileSync(new URL('fichas.json', FIX), 'utf8'));
const CP1252 = { '€': 0x80, '…': 0x85, '‘': 0x91, '’': 0x92, '“': 0x93, '”': 0x94, '•': 0x95, '–': 0x96, '—': 0x97 };
const gitSha = (b) => createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');

/** Un PDF mínimo con los mismos trozos de texto, fuentes y posiciones que la ficha. */
function pdf(trozos) {
  const cadena = (s) => [...s.replace(/[\\()]/g, '\\$&')].map((c) => (CP1252[c] ? `\\${CP1252[c].toString(8)}` : c)).join('');
  const paginas = [...new Set(trozos.map((t) => t[0]))].map((p) => trozos.filter((t) => t[0] === p)
    .map(([, fuente, x, y, texto]) => `/${fuente} 9 Tf 1 0 0 1 ${x} ${y} Tm (${cadena(texto)})Tj`).join('\n'));
  const partes = paginas.map((c) => { const z = deflateSync(Buffer.from(c, 'latin1')); return [`<</Filter/FlateDecode/Length ${z.length}>>\nstream\n`, z, '\nendstream\n']; });
  return Buffer.concat(['%PDF-1.4\n', ...partes.flat()].map((x) => Buffer.from(x)));
}

/** Diez cortes, uno por día del 1 al 10 de diciembre. Los pares tienen una causa que dice la ficha; los impares, no. */
export function cortesDePrueba() {
  return Array.from({ length: 10 }, (_, i) => ({ codigo: String(900001 + i), modelo: i % 2 ? '078838' : '078367', dia: String(i + 1).padStart(2, '0'), motivo: 'OTROS' }));
}

function filaDe(c) {
  const original = HTML.match(/<tr\b[\s\S]*?<\/tr>/g).find((tr) => tr.includes(c.modelo));
  return original.replaceAll(c.modelo, c.codigo).replace(/name="int" value="[^"]+"/, `name="int" value="${c.codigo}="`)
    .replace(/0[345](\/12\/26 \d\d:\d\d)(?!:)/g, `${c.dia}$1`).replace(/02:00/, '23:00').replace('> OTROS <', `> ${c.motivo} <`);
}

const registro = (cortes) => `${HTML.slice(0, HTML.search(/<tr\b[^>]*>(?:(?!<\/tr>)[\s\S])*?<td/))}${cortes.map(filaDe).join('')}</table>
  Mostrando 1 - ${cortes.length} de ${cortes.length} registros`;

const respuesta = (part) => ({ candidates: [{ content: { role: 'model', parts: [part] }, finishReason: 'STOP', index: 0 }], usageMetadata: { promptTokenCount: 1, candidatesTokenCount: 1, totalTokenCount: 2 } });

/** Sin herramientas resuelve un solo corte, para que el resto pase al agente. Con herramientas usa una y luego los resuelve todos. */
function gemini(cuerpo) {
  const pedido = JSON.stringify(cuerpo);
  const codigos = [...new Set([...pedido.matchAll(/codigo\\+":\\+"(\d{6})/g)].map((m) => m[1]))].filter((c) => c !== '000000');
  if (cuerpo.tools && !pedido.includes('functionResponse')) return respuesta({ functionCall: { name: 'cortes_cercanos', args: { codigo: codigos[0] } }, thoughtSignature: 'ZmlybWE=' });
  return respuesta({ text: JSON.stringify((cuerpo.tools ? codigos : codigos.slice(0, 1)).map((codigo) => ({ codigo, causa: 'Cambio de válvula' }))) });
}

/** `estado` se cambia entre corridas: `caidas` son las fichas que responden 500 y `conflicto`, un archivo que GitHub rechaza con 409. */
export function servidorFalso() {
  const estado = { cortes: cortesDePrueba(), caidas: new Set(), conflicto: '', archivos: new Map(), fichas: [], modelo: [], tiempos: [] };
  const listar = () => [200, [...estado.archivos].map(([path, b]) => ({ path, sha: gitSha(b) }))];
  const leer = (n) => (estado.archivos.has(n) ? [200, estado.archivos.get(n)] : [404, { message: 'Not Found' }]);
  const escribir = (nombre, c) => {
    const actual = estado.archivos.get(nombre);
    if (estado.conflicto === nombre || (actual && gitSha(actual)) !== c.sha) return [409, { message: 'sha does not match' }];
    estado.archivos.set(nombre, Buffer.from(c.content, 'base64'));
    return [actual ? 200 : 201, { commit: { html_url: 'http://falso/commit' } }];
  };
  const github = (metodo, ruta, crudo) => {
    const nombre = ruta.split('/contents')[1].slice(1);
    if (metodo === 'PUT') return escribir(nombre, JSON.parse(crudo));
    return nombre ? leer(nombre) : listar();
  };
  const ficha = (codigo) => {
    estado.fichas.push(codigo); estado.tiempos.push(Date.now());
    if (estado.caidas.has(codigo)) return [500, { message: 'caída' }];
    const c = estado.cortes.find((x) => x.codigo === codigo);
    return [200, pdf(FICHAS[c.modelo].map((t) => [...t.slice(0, 4), t[4].replaceAll(c.modelo, codigo)]))];
  };
  const sunass = (ruta, crudo) => (ruta.endsWith('/buscarInterrupcion.html') ? [200, Buffer.from(registro(estado.cortes))] : ficha(new URLSearchParams(crudo).get('format')));
  const responder = (metodo, ruta, crudo) => {
    if (ruta.startsWith('/Interrupciones/')) return sunass(ruta, crudo);
    if (ruta.includes('/contents')) return github(metodo, ruta, crudo);
    estado.modelo.push(crudo);
    return [200, gemini(JSON.parse(crudo))];
  };
  const servidor = createServer(async (req, res) => {
    const partes = []; for await (const p of req) partes.push(p);
    const url = new URL(req.url, 'http://x');
    const [codigo, r] = responder(req.method, decodeURIComponent(url.pathname), Buffer.concat(partes).toString('utf8'));
    const cuerpo = Buffer.isBuffer(r) ? r : Buffer.from(JSON.stringify(r));
    const sse = url.searchParams.get('alt') === 'sse';
    res.writeHead(codigo, { 'content-type': sse ? 'text/event-stream' : Buffer.isBuffer(r) ? 'text/plain; charset=utf-8' : 'application/json' });
    res.end(sse ? `data: ${cuerpo}\n\n` : cuerpo);
  });
  return { estado, servidor };
}
