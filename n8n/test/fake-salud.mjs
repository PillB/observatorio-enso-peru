// CDC, gob.pe, DIGEMID y GitHub falsos para probar el flujo de datos sanitarios. Las respuestas del CDC son reales
// (fixtures/datos-sanitarios/sala.json.gz dice de dónde salen); aquí solo se repite el diálogo de la sala.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { gunzipSync } from 'node:zlib';

const FIX = (f) => new URL(`fixtures/datos-sanitarios/${f}`, import.meta.url);
export const RAMA = 'data-sanitario';
export const muestra = () => JSON.parse(gunzipSync(readFileSync(FIX('sala.json.gz'))));
export const pagina = (f) => readFileSync(FIX(f), 'utf8');

/** La sala: guarda lo que cada sesión eligió y contesta con lo grabado. ``sala.cae(lugar)`` corta la sesión en ese lugar; ``sala.caeEdad(lugar)``, a mitad de él. */
export function salaFalsa(datos = muestra()) {
  const sesiones = new Map();
  const sala = { datos, pedidos: 0, cae: () => false, caeEdad: () => false };
  const elegir = {
    'tab-sel_enf': (s, v) => { s.enf ??= v.toLowerCase(); },
    'tab-sel_dep': (s, v) => Object.assign(s, { dep: v, prov: 'TODAS' }),
    'tab-sel_prov': (s, v) => { s.prov = v; },
    'tab-edad_tipo': (s, v) => { s.tipo = v; },
  };
  const aplicar = (s, { method, data }) => {
    for (const [k, poner] of Object.entries(elegir)) if (k in data) poner(s, data[k]);
    const lugar = s.dep === 'TODOS' ? 'Perú' : [s.dep, s.prov].filter((x) => x !== 'TODAS').join(' - ');
    const fuente = sala.datos[s.enf];
    if (method === 'init' || 'tab-run:shiny.action' in data) s.cola.push(sala.cae(lugar, s.enf) ? null : fuente.lugares[lugar]);
    else if (Object.keys(data).length === 1 && 'tab-edad_tipo' in data) s.cola.push(sala.caeEdad(lugar, s.enf) ? null : fuente.edades[`${lugar}|${s.tipo}`]);
  };
  sala.pedir = async (url, cuerpo) => {
    sala.pedidos += 1;
    const [, id, accion] = /__sockjs__\/\d{3}\/(\w+)\/(xhr\w*)$/.exec(url);
    if (!sesiones.has(id)) { sesiones.set(id, { cola: [] }); return { estado: 200, texto: 'o\n' }; }
    const s = sesiones.get(id);
    if (accion === 'xhr_send') {
      for (const m of JSON.parse(cuerpo)) if (m.startsWith('0|m|')) aplicar(s, JSON.parse(m.slice(4)));
      return { estado: 204, texto: '' };
    }
    if (!s.cola.length) return { estado: 200, texto: 'h\n' };
    const m = s.cola.shift();
    return { estado: 200, texto: m ? `a${JSON.stringify([`1#0|m|${JSON.stringify(m)}`])}\n` : 'c[3000,"Go away!"]\n' };
  };
  return sala;
}

/** Un repositorio con árboles, commits y, cuando el flujo la crea, la rama de datos. */
function repositorio(estado) {
  const arboles = new Map(); const commits = new Map(); let cabeza;
  const guardar = (mapa, valor) => { const sha = createHash('sha1').update(`${mapa === arboles}${mapa.size}`).digest('hex'); mapa.set(sha, valor); return sha; };
  const avanzar = (sha) => { cabeza = sha; estado.archivos = arboles.get(commits.get(sha).tree); return { object: { sha } }; };
  const arbol = ({ base_tree, tree }) => [201, { sha: guardar(arboles, new Map([...(arboles.get(base_tree) ?? []), ...tree.map((a) => [a.path, a.content])])) }];
  const crear = ({ ref, sha }) => (cabeza || ref !== `refs/heads/${RAMA}` ? [422, { message: 'Reference already exists' }] : [201, avanzar(sha)]);
  const mover = ({ sha, force }) => (force || commits.get(sha).parents.includes(cabeza) ? [200, avanzar(sha)] : [422, { message: 'Update is not a fast forward' }]);
  const rama = () => (cabeza ? [200, { commit: { sha: cabeza, commit: { tree: { sha: commits.get(cabeza).tree } } } }] : [404, { message: 'Branch not found' }]);
  const lista = (sha) => (arboles.has(sha) ? [200, { tree: [...arboles.get(sha).keys()].map((path) => ({ path, type: 'blob', mode: '100644', sha: path })) }] : [404, {}]);
  const leer = (archivo, ref) => { const c = arboles.get(commits.get(ref)?.tree)?.get(archivo); return c === undefined ? [404, { message: 'Not Found' }] : [200, c]; };
  return (metodo, ruta, cuerpo, ref) => {
    const [, que, resto] = /^(contents|git\/trees)\/(.+)$/.exec(ruta) ?? [];
    if (metodo === 'GET' && que) return que === 'contents' ? leer(resto, ref) : lista(resto);
    const fijas = { [`GET branches/${RAMA}`]: rama, 'POST git/trees': arbol, 'POST git/commits': (c) => [201, { sha: guardar(commits, c) }], 'POST git/refs': crear, [`PATCH git/refs/heads/${RAMA}`]: mover };
    return fijas[`${metodo} ${ruta}`]?.(cuerpo) ?? [404, { message: 'Not Found' }];
  };
}

/** `estado` se cambia entre corridas: `sala`, lo que dan los índices, y `rechaza`, un pedido a GitHub que falla. */
export function servidorFalso() {
  const estado = { sala: salaFalsa(), indices: { contraloria: [200, pagina('contraloria.html')], susalud: [200, pagina('susalud.html')], digemid: [403, 'Forbidden'] }, rechaza: '', archivos: new Map() };
  const repo = repositorio(estado);
  async function responder(metodo, url, crudo) {
    const ruta = decodeURIComponent(url.pathname);
    if (ruta.includes('__sockjs__')) { const r = await estado.sala.pedir(url.href, crudo); return [r.estado, r.texto]; }
    if (ruta.includes('shiny_sala_diaria_web')) { const [a, m, d] = estado.sala.datos[url.searchParams.get('enf')].corte.split('-'); return [200, `<p>Corte diario: ${d}-${m}-${a}</p>`]; }
    const indice = Object.keys(estado.indices).find((i) => ruta.includes(`/${i}/`) || (i === 'digemid' && ruta.includes('/webDigemid/')));
    if (indice) return estado.indices[indice];
    const pedido = ruta.split('/observatorio-enso-peru/')[1] ?? '';
    return estado.rechaza === `${metodo} ${pedido}` ? [503, { message: 'no disponible' }] : repo(metodo, pedido, crudo ? JSON.parse(crudo) : {}, url.searchParams.get('ref'));
  }
  const servidor = createServer(async (req, res) => {
    const partes = []; for await (const p of req) partes.push(p);
    const [codigo, r] = await responder(req.method, new URL(req.url, 'http://x'), Buffer.concat(partes).toString('utf8'));
    res.writeHead(codigo, { 'content-type': typeof r === 'string' ? 'text/plain; charset=utf-8' : 'application/json; charset=utf-8' });
    res.end(codigo === 204 ? undefined : typeof r === 'string' ? r : JSON.stringify(r));
  });
  return { estado, servidor };
}
