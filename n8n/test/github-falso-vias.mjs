// GitHub falso con ramas, árboles y commits, para probar que las tablas se publican juntas o no se publican. Se comporta como
// el real en lo que importa aquí: se lee por rama o por commit, un árbol parte de otro que existe y la rama solo avanza a un
// commit que desciende del último. La usa e2e-vias-mtc.mjs.
import { createHash } from 'node:crypto';

const sha = (x) => createHash('sha1').update(x).digest('hex');
const NO_ESTA = [404, { message: 'Not Found' }];

export function githubFalso(rama = 'data-vias-mtc') {
  const [arboles, commits] = [new Map(), new Map()];
  const github = { cabeza: '', pedidos: [], antes: () => null };
  const guardarArbol = (archivos) => { const s = sha(JSON.stringify([...archivos])); arboles.set(s, archivos); return s; };
  const guardarCommit = (c) => { const s = sha(JSON.stringify(c) + commits.size); commits.set(s, c); return s; };
  const archivosDe = (ref) => arboles.get(commits.get(ref === rama ? github.cabeza : ref)?.tree);
  const desciende = (hijo, madre) => hijo === madre || (commits.get(hijo)?.parents ?? []).some((p) => desciende(p, madre));

  /** Un commit de otra persona o de otra corrida: cambia esos archivos y mueve la rama. */
  github.empujar = (archivos, message = 'otro cambio') => {
    const todos = new Map([...(archivosDe(rama) ?? []), ...Object.entries(archivos)]);
    github.cabeza = guardarCommit({ message, tree: guardarArbol(todos), parents: github.cabeza ? [github.cabeza] : [] });
  };
  github.vaciar = () => { github.cabeza = ''; github.empujar({}, 'vacía'); };
  github.archivos = (ref = rama) => Object.fromEntries(archivosDe(ref) ?? []);
  /** Los commits de la rama, del más nuevo al más antiguo: todo lo que un lector pudo ver. */
  github.historia = () => { const h = []; for (let c = github.cabeza; c; [c] = commits.get(c).parents) h.push({ sha: c, message: commits.get(c).message }); return h; };

  const contenido = (ruta, url) => {
    const archivos = archivosDe(url.searchParams.get('ref'));
    if (!archivos) return NO_ESTA;
    if (!ruta) return [200, [...archivos].map(([path, texto]) => ({ path, size: texto.length }))];
    return archivos.has(ruta) ? [200, Buffer.from(archivos.get(ruta))] : NO_ESTA;
  };
  const crearArbol = ({ base_tree, tree }) => {
    if (!arboles.has(base_tree)) return [422, { message: 'base_tree is not a valid tree' }];
    return [201, { sha: guardarArbol(new Map([...arboles.get(base_tree), ...tree.map((a) => [a.path, a.content])])) }];
  };
  const crearCommit = ({ message, tree, parents }) => (arboles.has(tree) && parents.every((p) => commits.has(p))
    ? [201, { sha: guardarCommit({ message, tree, parents }) }] : [422, { message: 'Object does not exist' }]);
  const moverRama = ({ sha: nuevo, force }) => {
    if (!commits.has(nuevo)) return [422, { message: 'Object does not exist' }];
    if (!force && !desciende(nuevo, github.cabeza)) return [422, { message: 'Update is not a fast forward' }];
    github.cabeza = nuevo;
    return [200, { object: { sha: nuevo } }];
  };
  const verRama = () => [200, { commit: { sha: github.cabeza, commit: { tree: { sha: commits.get(github.cabeza).tree } } } }];
  const FIJAS = { [`GET branches/${rama}`]: verRama, 'POST git/trees': crearArbol, 'POST git/commits': crearCommit, [`PATCH git/refs/heads/${rama}`]: moverRama };

  /** `antes` permite que una prueba falle un pedido (devuelve [código, cuerpo]) o que cambie la rama justo antes de él. */
  github.atender = (metodo, url, cuerpo) => {
    const ruta = decodeURIComponent(url.pathname).replace(/^\/repos\/[^/]+\/[^/]+\//, '');
    github.pedidos.push(`${metodo} ${ruta}`);
    const forzada = github.antes(metodo, ruta);
    if (forzada) return forzada;
    const fija = FIJAS[`${metodo} ${ruta}`];
    if (fija) return fija(cuerpo);
    return metodo === 'GET' && /^contents(\/|$)/.test(ruta) ? contenido(ruta.slice('contents/'.length), url) : NO_ESTA;
  };
  github.vaciar();
  return github;
}
