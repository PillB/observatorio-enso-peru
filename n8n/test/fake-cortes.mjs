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

/** Una rama de GitHub con sus árboles y commits. `archivos` es lo que se ve en la rama. */
function ramaFalsa(estado) {
  const arboles = new Map(); const commits = new Map(); let cabeza;
  const guardar = (mapa, valor) => { const sha = createHash('sha1').update(`${mapa === arboles}${mapa.size}`).digest('hex'); mapa.set(sha, valor); return sha; };
  const avanzar = (sha) => { cabeza = sha; estado.archivos = arboles.get(commits.get(sha).tree); };
  avanzar(guardar(commits, { tree: guardar(arboles, new Map([['README.md', Buffer.from('nota')]])), parents: [] }));
  const desciende = (sha) => sha === cabeza || (commits.get(sha)?.parents ?? []).some(desciende);
  const crearArbol = ({ base_tree, tree }) => (arboles.has(base_tree)
    ? [201, { sha: guardar(arboles, new Map([...arboles.get(base_tree), ...tree.map((a) => [a.path, Buffer.from(a.content)])])) }]
    : [422, { message: 'base_tree is not a valid tree' }]);
  const crearCommit = (c) => {
    const sha = guardar(commits, c);
    // Otra corrida publica justo entre este commit y el avance de la rama.
    if (estado.intruso) { const [, { sha: tree }] = crearArbol({ base_tree: commits.get(cabeza).tree, tree: [{ path: 'cortes_sunass.csv', content: estado.intruso }] }); avanzar(guardar(commits, { tree, parents: [cabeza] })); }
    return [201, { sha }];
  };
  const mover = ({ sha, force }) => {
    if (!force && !desciende(sha)) return [422, { message: 'Update is not a fast forward' }];
    avanzar(sha);
    return [200, { object: { sha } }];
  };
  const leer = (ruta, ref) => {
    const b = arboles.get(commits.get(ref)?.tree)?.get(ruta.split('contents/')[1]);
    return b ? [200, b] : [404, { message: 'Not Found' }];
  };
  const rutas = { 'GET branches/data-cortes-agua': () => [200, { commit: { sha: cabeza, commit: { tree: { sha: commits.get(cabeza).tree } } } }],
    'POST git/trees': crearArbol, 'POST git/commits': crearCommit, 'PATCH git/refs/heads/data-cortes-agua': mover };
  return (metodo, url, crudo) => {
    const ruta = decodeURIComponent(url.pathname).split('/observatorio-enso-peru/')[1];
    const pedido = `${metodo} ${ruta}`;
    if (estado.rechaza === pedido) return [503, { message: 'no disponible' }];
    if (rutas[pedido]) return rutas[pedido](crudo ? JSON.parse(crudo) : {});
    return metodo === 'GET' ? leer(ruta, url.searchParams.get('ref')) : [404, { message: 'Not Found' }];
  };
}

/** `estado` se cambia entre corridas: `caidas` son las fichas que responden 500, `rechaza`, un pedido a GitHub que falla, e `intruso`, el CSV que otra corrida publica a la vez. */
export function servidorFalso() {
  const estado = { cortes: cortesDePrueba(), caidas: new Set(), rechaza: '', intruso: '', archivos: new Map(), fichas: [], modelo: [], tiempos: [], agentes: new Set() };
  const github = ramaFalsa(estado);
  const ficha = (codigo) => {
    estado.fichas.push(codigo); estado.tiempos.push(Date.now());
    if (estado.caidas.has(codigo)) return [500, { message: 'caída' }];
    const c = estado.cortes.find((x) => x.codigo === codigo);
    return [200, pdf(FICHAS[c.modelo].map((t) => [...t.slice(0, 4), t[4].replaceAll(c.modelo, codigo)]))];
  };
  const sunass = (ruta, crudo) => (ruta.endsWith('/buscarInterrupcion.html') ? [200, Buffer.from(registro(estado.cortes))] : ficha(new URLSearchParams(crudo).get('format')));
  const responder = (metodo, url, crudo, agente) => {
    const ruta = decodeURIComponent(url.pathname);
    if (ruta.startsWith('/Interrupciones/')) { estado.agentes.add(agente); return sunass(ruta, crudo); }
    if (ruta.startsWith('/repos/')) return github(metodo, url, crudo);
    estado.modelo.push(crudo);
    return [200, gemini(JSON.parse(crudo))];
  };
  const servidor = createServer(async (req, res) => {
    const partes = []; for await (const p of req) partes.push(p);
    const url = new URL(req.url, 'http://x');
    const [codigo, r] = responder(req.method, url, Buffer.concat(partes).toString('utf8'), req.headers['user-agent']);
    const cuerpo = Buffer.isBuffer(r) ? r : Buffer.from(JSON.stringify(r));
    const sse = url.searchParams.get('alt') === 'sse';
    res.writeHead(codigo, { 'content-type': sse ? 'text/event-stream' : Buffer.isBuffer(r) ? 'text/plain; charset=utf-8' : 'application/json' });
    res.end(sse ? `data: ${cuerpo}\n\n` : cuerpo);
  });
  return { estado, servidor };
}
