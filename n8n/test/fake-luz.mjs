// Osinergmin y GitHub falsos para probar el flujo de cortes de luz sin tocar los de verdad. Los cortes son un extracto
// real con las fechas movidas a hoy.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';

const FIX = new URL('fixtures/cortes-luz/consulta-alerta.json', import.meta.url);
const RAMA = 'data-cortes-luz';

/** Mueve las fechas de la respuesta para que el último registro sea de hace una hora. */
export function cortesDeHoy() {
  const { d } = JSON.parse(readFileSync(FIX, 'utf8'));
  const ms = (f) => { const [, dia, mes, resto] = /^(\d\d)\/(\d\d)\/(.*)$/.exec(f); return Date.parse(`${resto.slice(0, 4)}-${mes}-${dia}T${resto.slice(5)}-05:00`); };
  const salto = Date.now() - 3600000 - Math.max(...d.map((f) => ms(f.Reg_fecha)));
  const mover = (f) => { const [a, m, dia, h] = new Date(ms(f) + salto - 5 * 3600000).toISOString().slice(0, 19).split(/[-T]/); return `${dia}/${m}/${a} ${h}`; };
  return d.map((f) => ({ ...f, Reg_fecha: mover(f.Reg_fecha), Fec_ini: mover(f.Fec_ini), Fec_fin: f.Fec_fin.trim() ? mover(f.Fec_fin) : f.Fec_fin }));
}

/** Un repositorio con árboles, commits y, cuando el flujo la crea, la rama de datos. */
function repositorio(estado) {
  const arboles = new Map(); const commits = new Map(); let cabeza;
  const guardar = (mapa, valor) => { const sha = createHash('sha1').update(`${mapa === arboles}${mapa.size}`).digest('hex'); mapa.set(sha, valor); return sha; };
  const avanzar = (sha) => { cabeza = sha; estado.archivos = arboles.get(commits.get(sha).tree); return { object: { sha } }; };
  const arbol = ({ base_tree, tree }) => [201, { sha: guardar(arboles, new Map([...(arboles.get(base_tree) ?? []), ...tree.map((a) => [a.path, a.content])])) }];
  const commit = (c) => {
    const sha = guardar(commits, c);
    // Otra corrida publica justo entre este commit y el avance de la rama.
    if (estado.intruso) avanzar(guardar(commits, { tree: arbol({ base_tree: commits.get(cabeza).tree, tree: [{ path: 'cortes_luz.csv', content: estado.intruso }] })[1].sha, parents: [cabeza] }));
    return [201, { sha }];
  };
  const crear = ({ ref, sha }) => (cabeza || ref !== `refs/heads/${RAMA}` ? [422, { message: 'Reference already exists' }] : [201, avanzar(sha)]);
  const mover = ({ sha, force }) => (force || commits.get(sha).parents.includes(cabeza) ? [200, avanzar(sha)] : [422, { message: 'Update is not a fast forward' }]);
  const rama = () => (cabeza ? [200, { commit: { sha: cabeza, commit: { tree: { sha: commits.get(cabeza).tree } } } }] : [404, { message: 'Branch not found' }]);
  const leer = (ref) => { const c = arboles.get(commits.get(ref)?.tree)?.get('cortes_luz.csv'); return c === undefined ? [404, { message: 'Not Found' }] : [200, c]; };
  return { [`GET branches/${RAMA}`]: rama, 'GET contents/cortes_luz.csv': (_, ref) => leer(ref), 'POST git/trees': arbol, 'POST git/commits': commit,
    'POST git/refs': crear, [`PATCH git/refs/heads/${RAMA}`]: mover };
}

/** `estado` se cambia entre corridas: `respuesta` es lo que da Osinergmin; `rechaza`, un pedido a GitHub que falla. */
export function servidorFalso() {
  const estado = { respuesta: { d: cortesDeHoy() }, rechaza: '', intruso: '', archivos: new Map(), pedidos: [] };
  const rutas = repositorio(estado);
  const responder = (metodo, url, crudo) => {
    if (url.pathname.endsWith('/ConsultaAlerta')) { estado.pedidos.push(crudo); return [200, estado.respuesta]; }
    const pedido = `${metodo} ${decodeURIComponent(url.pathname).split('/observatorio-enso-peru/')[1]}`;
    if (estado.rechaza === pedido) return [503, { message: 'no disponible' }];
    return rutas[pedido] ? rutas[pedido](crudo ? JSON.parse(crudo) : {}, url.searchParams.get('ref')) : [404, { message: 'Not Found' }];
  };
  const servidor = createServer(async (req, res) => {
    const partes = []; for await (const p of req) partes.push(p);
    const [codigo, r] = responder(req.method, new URL(req.url, 'http://x'), Buffer.concat(partes).toString('utf8'));
    res.writeHead(codigo, { 'content-type': typeof r === 'string' ? 'text/plain; charset=utf-8' : 'application/json; charset=utf-8' });
    res.end(typeof r === 'string' ? r : JSON.stringify(r));
  });
  return { estado, servidor };
}
