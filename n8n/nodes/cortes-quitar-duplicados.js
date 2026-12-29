// Las mismas reglas de cortes-quitar-duplicados.py, para un n8n sin ejecutor de Python (el de npm en Windows no lo trae).
// Solo corre si el nodo de Python falla, y el resumen dice cuál de los dos actuó. Las pruebas comparan los dos.
const UMBRAL_LUGAR = 0.6;
const MISMOS = ['empresa', 'inicio', 'retorno_previsto', 'tipo', 'distrito', 'conexiones'];
const palabras = (t) => new Set(t.replace(/[^\p{L}\p{N}]/gu, ' ').split(/\s+/).filter((p) => p.length > 1));
const mayorPrimero = (a, b) => (a < b) - (a > b);

function parecido(a, b) {
  const [pa, pb] = [palabras(a), palabras(b)];
  const menor = Math.min(pa.size, pb.size);
  return menor ? [...pa].filter((p) => pb.has(p)).length / menor : 0;
}

function agrupar(filas) {
  const grupos = new Map();
  for (const f of filas.filter((x) => x.conexiones && x._lugar)) {
    const k = MISMOS.map((c) => f[c]).join('|');
    grupos.set(k, [...(grupos.get(k) || []), f]);
  }
  return [...grupos.values()].filter((g) => g.length > 1);
}

function repetidosDe(grupo) {
  const quedan = [], salen = [];
  const completo = (f) => +(f.estado_registro === 'completo');
  for (const f of [...grupo].sort((a, b) => completo(b) - completo(a) || mayorPrimero(a.codigo, b.codigo))) {
    const igual = quedan.find((q) => parecido(q._lugar, f._lugar) >= UMBRAL_LUGAR);
    if (igual) salen.push({ sale: f.codigo, queda: igual.codigo });
    else quedan.push(f);
  }
  return salen;
}

function quitarDuplicados({ previas, leidas, anulados }) {
  const porCodigo = new Map([...previas, ...leidas].map((f) => [f.codigo, f]));
  const actualizados = previas.length + leidas.length - porCodigo.size;
  const retirados = anulados.filter((c) => porCodigo.delete(c)).sort();
  const mismos = agrupar([...porCodigo.values()]).flatMap(repetidosDe);
  mismos.forEach((p) => porCodigo.delete(p.sale));
  const filas = [...porCodigo.values()].sort((a, b) => mayorPrimero(a.inicio, b.inicio) || mayorPrimero(a.codigo, b.codigo))
    .map((f) => Object.fromEntries(Object.entries(f).filter(([k]) => !k.startsWith('_'))));
  return { filas, actualizados, anulados: retirados, mismo_corte: mismos, reglas: 'respaldo en JavaScript' };
}

// ---- nodo ----
return [{ json: quitarDuplicados($('Reunir filas').first().json) }];
