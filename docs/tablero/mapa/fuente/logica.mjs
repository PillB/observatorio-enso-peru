// Lo que el mapa sabe hacer sin pantalla: armar la lista de lugares, revisar marcas, leerlas de donde vengan y resumirlas.
// Lo usan la página (mapa.js), la herramienta (python -m tools.tablero_mapa) y las pruebas: hay una sola versión de cada regla.

export const TOPE = { marcas: 300, texto: 4000 };
const ESQUEMA = 'mapa-tablero/1';

// --- HTML con el texto siempre escapado -----------------------------------------------------------------------------

class Limpio { constructor(s) { this.s = s; } toString() { return this.s; } }
const SIGNOS = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const pasa = (v) => {
  if (v instanceof Limpio) return v.s;
  if (Array.isArray(v)) return v.map(pasa).join('');
  return v === null || v === undefined || v === false ? '' : String(v).replace(/[&<>"']/g, (c) => SIGNOS[c]);
};
export const html = (partes, ...valores) => new Limpio(partes.reduce((s, p, i) => s + pasa(valores[i - 1]) + p));

// --- Los lugares ----------------------------------------------------------------------------------------------------

const PROPIOS = ['nombre', 'corto', 'que', 'cabe', 'toca', 'lleva', 'archivo', 'funcion'];
const solo = (o, claves) => Object.fromEntries(claves.filter((k) => o[k] !== undefined).map((k) => [k, o[k]]));

function aplana(lugares, padre, salida = new Map()) {
  for (const l of lugares) {
    salida.set(l.id, { ...solo(l, PROPIOS), id: l.id, padre, lista: l.lista });
    aplana(l.lugares || [], l.id, salida);
  }
  return salida;
}

/** Uno de una lista («Agua», en «Frente externo») hereda de ella quién lo dibuja y dice qué es él. */
const deLista = (puesto, lista) => ({
  ...solo(lista, ['archivo', 'funcion']), ...solo(lista.lista, ['que', 'cabe']), id: puesto.id, padre: lista.id, nombre: puesto.nombre,
  toca: 'Abre su ventana.', lleva: lista.lista.lleva.endsWith('/') ? lista.lista.lleva + puesto.clave : lista.lista.lleva, // cada uno a lo suyo, o todos a la misma ventana
});

const deDetalle = (d, clave, seccion, nombre) => ({
  ...solo(d, ['cabe', 'archivo', 'funcion']), id: `detalle/${clave}`, nombre, seccion, grupo: 'detalle', ruta: `#/detalle/${clave}`, cuenta: true, que: `${d.que} ${d.grupos[seccion]}`,
  lugares: d.lugares.map((l) => ({ ...l, id: `detalle/${clave}/${l.id}` })),
});

const dePublica = (modelo, [id, nombre]) => ({
  ...modelo, id: `publico/${id}`, nombre, ruta: `#/publico/${id}`, maqueta: false, que: 'Una vista que se entiende sola y se abre sin cuenta.',
  lugares: modelo.lugares.map((l) => ({ ...l, id: l.id.replace('publico/', `publico/${id}/`) })),
});

const dePropuesta = (f) => ({
  id: 'propuesta', nombre: `Vista del PR ${f.propuesta.pr}`, grupo: 'propuesta', ruta: 'sin lugar todavía', cuenta: null, propuesta: true,
  que: 'Es una propuesta: todavía no tiene lugar en el Tablero.', cabe: 'Toca un bloque para decir dónde va. Se puede repartir.',
  lugares: f.bloques.map((b) => ({ id: `propuesta/${b.id}`, nombre: b.nombre, bloque: b.id, que: 'Un bloque de la propuesta.' })),
});

function definidas(f, temas) {
  const publico = f.pantallas.find((p) => p.id === 'publico');
  const detalle = ['Frente externo', 'Frente interno', 'Decidir'].flatMap((s) => temas[s].map(([id, nombre]) => deDetalle(f.detalle, id, s, nombre)));
  return [...f.pantallas, ...detalle, ...temas.publicas.map((s) => dePublica(publico, s)), dePropuesta(f)];
}

/** Las pantallas del mapa, cada una con los lugares que de verdad aparecieron en su copia. */
export function arma(fuente, capturas) {
  const copias = { ...capturas.pantallas, propuesta: capturas.propuesta };
  return definidas(fuente, capturas.temas).filter((p) => copias[p.id]).map((p) => {
    const def = aplana([...fuente.comunes.lugares, ...p.lugares], p.id);
    const bloque = new Map(p.lugares.map((l) => [l.id, l.bloque]));
    const lugares = copias[p.id].puestos.map((x) => (x.de ? deLista(x, def.get(x.de)) : { ...def.get(x.id), bloque: bloque.get(x.id) }));
    return { ...solo(p, [...PROPIOS, 'id', 'grupo', 'seccion', 'ruta', 'cuenta', 'maqueta', 'propuesta']), lugares };
  });
}

/** Todo lugar por su id, también cada pantalla entera, con el camino de nombres para llegar. */
export function indice(pantallas) {
  const mapa = new Map();
  for (const p of pantallas) {
    const camino = p.grupo === 'detalle' ? ['Detalle', p.nombre] : [p.nombre];
    mapa.set(p.id, { ...p, pantalla: p.id, camino });
    for (const l of p.lugares) {
      const comun = l.id.startsWith('cabecera');
      if (mapa.has(l.id)) continue;
      const antes = l.padre === p.id && comun ? ['Las tres pantallas con cuenta'] : mapa.get(l.padre)?.camino || camino;
      mapa.set(l.id, { ...l, pantalla: p.id, camino: [...antes, l.nombre] });
    }
  }
  return mapa;
}

// --- Las marcas -----------------------------------------------------------------------------------------------------

export const VACIO = { schema: ESQUEMA, guardado: null, marcas: [], respuestas: {} };

const corta = (v) => (typeof v === 'string' ? v.slice(0, TOPE.texto).trim() : '');
const entre = (v, lista) => (lista.some((x) => x.id === v) ? v : null);
const entero = (v) => (Number.isFinite(v) ? Math.max(0, Math.round(v)) : null);

function recuadro(r) {
  const n = r && ['x', 'y', 'ancho', 'alto'].map((k) => entero(r[k]));
  return n && n.every((v) => v !== null) && n[2] > 0 && n[3] > 0 ? { x: n[0], y: n[1], ancho: n[2], alto: n[3] } : null;
}

function marca(m, i, fuente) {
  const accion = entre(m.accion, fuente.acciones);
  return {
    id: /^m\d{1,4}$/.test(m.id) ? m.id : `m${i + 1}`, lugar: String(m.lugar).slice(0, 120), accion: accion || 'preguntar',
    bloques: (Array.isArray(m.bloques) ? m.bloques : []).filter((b) => entre(b, fuente.bloques)),
    posicion: accion === 'poner' ? entre(m.posicion, fuente.posiciones) || 'dentro' : null, nota: corta(m.nota),
    vista: m.vista === 'telefono' ? 'telefono' : 'escritorio', recuadro: recuadro(m.recuadro),
    hecha: m.hecha === true, pr: entero(m.pr) || null,
  };
}

function sinRepetir(marcas) {
  const usados = new Set();
  let n = 0;
  return marcas.map((m) => {
    let id = m.id;
    while (usados.has(id)) id = `m${(n += 1)}`;
    usados.add(id);
    return { ...m, id };
  });
}

/** Deja un documento de marcas en su forma única, venga de donde venga. Lanza un error si no es un documento de marcas. */
export function normaliza(doc, fuente) {
  if (!doc || typeof doc !== 'object' || !Array.isArray(doc.marcas)) throw new Error('No es un documento de marcas del mapa: falta la lista «marcas».');
  const marcas = doc.marcas.filter((m) => m && typeof m.lugar === 'string').slice(0, TOPE.marcas).map((m, i) => marca(m, i, fuente));
  const dichas = fuente.preguntas.map((p) => [p.id, corta(doc.respuestas?.[p.id])]).filter(([, r]) => r);
  const guardado = typeof doc.guardado === 'string' && !Number.isNaN(Date.parse(doc.guardado)) ? doc.guardado : null;
  return { schema: ESQUEMA, guardado, marcas: sinRepetir(marcas), respuestas: Object.fromEntries(dichas) };
}

const IGUAL = ['lugar', 'accion', 'posicion', 'nota', 'bloques', 'vista', 'recuadro'];
const misma = (a, b) => IGUAL.every((k) => JSON.stringify(a[k]) === JSON.stringify(b[k]));
/** Quien devuelve una copia de hace dos rondas no sabe qué se hizo desde entonces: una marca igual conserva su «hecha». */
export const hereda = (nuevas, viejas) => nuevas.map((m) => ({ ...m, ...solo(viejas.find((v) => v.hecha && !m.hecha && misma(v, m)) || {}, ['hecha', 'pr']) }));
/** Si la persona cambió lo que pide, el PR de antes ya no lo resuelve: vuelve a estar pendiente. */
export const reabre = (nueva, vieja) => (vieja && !misma(nueva, vieja) ? { ...nueva, hecha: false, pr: null } : nueva);
/** Las que estaban y no vuelven: o las borró la persona, o entregó una copia anterior. Eso lo tiene que preguntar el agente. */
export const perdidas = (nuevas, viejas) => viejas.filter((v) => !nuevas.some((m) => misma(v, m)));

export const siguiente = (marcas) => `m${1 + Math.max(0, ...marcas.map((m) => Number(m.id.slice(1))))}`;

const EN_HTML = /(<script type="application\/json" id="marcas">)([\s\S]*?)(<\/script>)/;
const EN_TEXTO = /```(?:json)?\s*(\{[\s\S]*?\})\s*```/g;

/** Las marcas que hay en un texto: el HTML guardado, el JSON solo, o lo que copia el botón (con su bloque ```json). */
export function lee(texto) {
  const intentos = [EN_HTML.exec(texto)?.[2], ...[...texto.matchAll(EN_TEXTO)].map((m) => m[1]), texto];
  for (const t of intentos) {
    try {
      const doc = JSON.parse(t);
      if (Array.isArray(doc.marcas)) return doc;
    } catch { /* se prueba el siguiente */ }
  }
  throw new Error('No encontré marcas. Hace falta el HTML guardado con el botón, o el texto que copia el botón, completo.');
}

export const enJson = (doc) => JSON.stringify(doc, null, 1).replace(/[<`]/g, (c) => (c === '<' ? '\\u003c' : '\\u0060'));
/** El mismo archivo con otras marcas. El reemplazo va en una función para que un «$&» en una nota no se interprete. */
export function mete(pagina, doc) {
  if (!EN_HTML.test(pagina)) throw new Error('El archivo no tiene el hueco de las marcas.');
  return pagina.replace(EN_HTML, (_, a, __, c) => `${a}\n${enJson(doc)}\n${c}`);
}

/** ¿Vale más el borrador del navegador que lo que trae el archivo? Solo si se guardó después. */
export const masNuevo = (borrador, archivo) => Boolean(borrador?.guardado) && borrador.guardado > (archivo.guardado || '');

export const pendientes = (marcas) => marcas.filter((m) => !m.hecha);
/** Cuántas marcas hay en un lugar o dentro de él. */
export const cuenta = (marcas, id) => marcas.filter((m) => m.lugar === id || m.lugar.startsWith(`${id}/`)).length;
const COLOCA = ['poner', 'reemplazar'];
/** En cuántos lugares va cada bloque de la propuesta; 0 es que todavía no tiene. */
export const colocados = (marcas, bloques) => bloques.map((b) => ({ ...b, veces: marcas.filter((m) => COLOCA.includes(m.accion) && m.bloques.includes(b.id)).length }));

// --- El resumen para el agente y para el PR --------------------------------------------------------------------------

const nombreDe = (lista, id) => lista.find((x) => x.id === id)?.nombre || id || '';
const enLinea = (s) => s.replace(/\s*\n\s*/g, ' / ');
export const ANCHOS = { escritorio: 1366, telefono: 390 };

export function donde(lugares, id) {
  const l = lugares.get(id);
  return l ? l.camino.join(' › ') : `${id} (ya no está en el mapa)`;
}

const frases = {
  poner: (que, sitio, pos) => `poner ${que} en ${sitio}, ${pos}`,
  cambiar: (que, sitio) => `cambiar ${sitio}`,
  reemplazar: (que, sitio) => `reemplazar ${sitio} por ${que}`,
  quitar: (que, sitio) => `quitar ${sitio}`,
  preguntar: (que, sitio) => `pregunta sobre ${sitio}`,
};

export function frase(m, fuente, lugares) {
  const que = m.bloques.map((b) => `«${nombreDe(fuente.bloques, b)}»`).join(' y ') || 'lo que dice la nota';
  const f = frases[m.accion](que, donde(lugares, m.lugar), nombreDe(fuente.posiciones, m.posicion).toLowerCase());
  return f[0].toUpperCase() + f.slice(1);
}

function renglon(m, fuente, lugares) {
  const l = lugares.get(m.lugar), r = m.recuadro;
  const estado = m.hecha ? ` Hecha${m.pr ? ` en el #${m.pr}` : ''}.` : '';
  return [
    `- **${m.id}.** ${frase(m, fuente, lugares)} (\`${m.lugar}\`).${estado}`,
    m.nota && `  - Nota: ${enLinea(m.nota)}`,
    r && `  - Recuadro dibujado: ${r.ancho} × ${r.alto} px, a ${r.x} px del borde izquierdo y ${r.y} px de arriba, en una pantalla de ${ANCHOS[m.vista]} px de ancho.`,
    l?.archivo && `  - Hoy lo dibuja \`${l.archivo}\`${l.funcion ? `, \`${l.funcion}\`` : ''}.`,
  ].filter(Boolean);
}

/** Lo que se pega en la conversación con el agente o en la descripción del PR. */
export function resumen(doc, fuente, lugares) {
  const faltan = colocados(doc.marcas, fuente.bloques).filter((b) => !b.veces).map((b) => b.nombre);
  const dichas = fuente.preguntas.filter((p) => doc.respuestas[p.id]), calladas = fuente.preguntas.filter((p) => !doc.respuestas[p.id]);
  return [
    '## Dónde va cada cosa en el Tablero', '',
    ...(doc.marcas.length ? doc.marcas.flatMap((m) => renglon(m, fuente, lugares)) : ['Todavía no hay marcas.']), '',
    `**Bloques del PR ${fuente.propuesta.pr} sin lugar:** ${faltan.join(', ') || 'ninguno'}.`,
    ...(dichas.length ? ['', '**Respuestas**', '', ...dichas.map((p) => `- ${p.texto} ${enLinea(doc.respuestas[p.id])}`)] : []),
    ...(calladas.length ? ['', '**Sin responder**', '', ...calladas.map((p) => `- ${p.texto}`)] : []), '',
  ].join('\n');
}

/** Lo que copia el botón: el resumen para leer y el JSON para que el agente lo pase a docs/. */
export const paraAgente = (doc, fuente, lugares) => `${resumen(doc, fuente, lugares)}
Para tu agente: guarda este texto en un archivo y corre \`cd python && python -m tools.tablero_mapa --marcas <archivo>\`.

\`\`\`json
${enJson(doc)}
\`\`\`
`;
