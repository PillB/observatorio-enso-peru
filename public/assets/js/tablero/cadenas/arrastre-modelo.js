// «Lo que arrastra El Niño»: la cadena del mar a la gente. Todo sale del documento, de cifras que publicaron otros; aquí solo se decide qué va en cada sitio.
// Una caja puede irse, o quedarse sin su cifra de este año, cuando pasa su fecha: el dibujo se arma con las que haya.

/** De arriba abajo en cada columna: con este orden solo se cruzan dos tubos. «a>b» es por dónde pasa, entre las cajas de una columna, un tubo que sigue de largo. Lo que no está va al final. */
const ORDEN = ['nino', 'mar', 'mar>pesca', 'calor', 'lluvia', 'pesca', 'agroexport', 'comida', 'salud', 'caminos', 'industria', 'empleo', 'pesca>pbi', 'comida>pbi', 'precios', 'combustible', 'pbi', 'pobreza'];
const puesto = (id) => { const i = ORDEN.indexOf(id); return i < 0 ? ORDEN.length : i; };
const enOrden = (a, b) => puesto(a) - puesto(b);

/** Una cifra de este año vale hasta el día en que su fuente publica la siguiente. El documento ya la quita; si la página sigue abierta desde antes, la quita ella. */
const vencida = ({ esperado: x }, hoy) => Boolean(x?.vence && hoy > x.vence.fecha);
const SIN_LO_DE_ESTE_ANO = { esperado: null, otrosEsperado: [], vuelve: [], porDuracion: null };
/** El año en que acaba el medio año cálido que va corriendo, de octubre a marzo: la cuenta vence cuando sale el dato de ese marzo. Desde abril, «si dura hasta marzo» ya no va; y si vence en otra época, habla de otros meses. */
function laDeAhora({ vence: { fecha } }, hoy) { const [ano, mes] = fecha.split('-').map(Number); return mes >= 4 && mes <= 6 && hoy <= `${ano}-03-31` ? ano : null; }
const conHoy = (hoy) => (c) => ({ otrosEsperado: [], otrosAntes: [], vuelve: [], ...c, ultimo: c.ultimo && hoy <= c.ultimo.vence ? c.ultimo : null, otrasVeces: c.otrasVeces && hoy <= c.otrasVeces.vence.fecha ? { ...c.otrasVeces, ahora: laDeAhora(c.otrasVeces, hoy) } : null, ...(vencida(c, hoy) ? { ...SIN_LO_DE_ESTE_ANO, dice: c.diceAntes, partes: c.partes?.filter((p) => !p.esperado) } : {}) });
/** Lo último que se contó va con lo demás solo si está en la misma unidad; si no, aparte. */
const comparable = (c) => (c.ultimo?.unidad === c.unidad ? [c.ultimo] : []);
/** Lo que se produce contra el año antes de cada El Niño va en niveles, y no en caídas: con «−36» y después «−26», tres de tres lectores contaron dos. */
export const DE_CIEN = 'de cada 100 que producía el año antes de El Niño', CIEN = 100;
/** Cómo se llama cada una en la cuenta de la economía. Solo valen al lado de su caja si van en la misma unidad. */
const EN_LA_CUENTA = { pbi: 'total', pesca: 'pesca', industria: 'fabricas' };
/** El otro año del mismo El Niño, si lo trae su propia fuente o la cuenta de la economía: son dos años de un solo golpe, y con uno parecería más chico, o que la otra vez fue peor. */
function conSuOtroAno(l) {
  const pbi = l.find((c) => c.id === 'pbi'), p = pbi?.esperado && pbi.partes?.findLast((x) => x.esperado && x.ano < Number(pbi.esperado.cuando));
  const deLaCuenta = (c) => (p && c.unidad === pbi.unidad && p[EN_LA_CUENTA[c.id]] ? { valor: -p[EN_LA_CUENTA[c.id]], cuando: String(p.ano), quien: pbi.esperado.quien } : null);
  const suyo = ({ esperado: x }) => (x.otroAno ? { ...x.otroAno, quien: x.quien } : null);
  return l.map((c) => conLosDemas(c, c.esperado && (suyo(c) ?? deLaCuenta(c))));
}
/** Lo que otras instituciones calculan de ese otro año va con él, y no con el de ahora. */
function conLosDemas(c, otroAno) {
  if (!otroAno) return c;
  const suyos = c.otrosEsperado.filter((x) => x.cuando === otroAno.cuando);
  return { ...c, otroAno: { ...otroAno, otros: suyos }, otrosEsperado: c.otrosEsperado.filter((x) => !suyos.includes(x)) };
}
/** Las cifras que caben en una caja, dos o tres: los dos años de este El Niño, o el que haya, la última contada y la de la otra vez. */
export const susCifras = (c) => [...(c.otroAno ? [c.otroAno] : []), ...(c.esperado ? [c.esperado] : []), ...comparable(c), ...(c.antes ? [c.antes] : []), ...c.otrosAntes].slice(0, c.otroAno ? 3 : 2);
/** Lo último contado, si no se puede poner en la misma vara: va aparte, como lo que ya pasó. */
export const aparte = (c) => (c.ultimo && (c.soloFrase || c.ultimo.unidad !== c.unidad) ? c.ultimo : null);
/** Una flecha que sale de dos cajas son dos tubos con una sola frase. */
const sueltas = (f) => [f.de].flat().map((de) => ({ ...f, de, una: f }));
/** Con menos cajas que estas con su cifra de este año, lo que queda ya no es lo que se espera, y la vista no se ofrece. */
const VIVAS = 6;
/** Cómo se adaptan. Lo de ahora caduca con la página abierta; lo de otra vez, no, pero solo no dice cómo se adaptan hoy. ``null``: sin firma, o sin nada de ahora. */
function preparaLoQueHacen({ adaptacion }, hoy) {
  const [d] = adaptacion ?? [], l = d?.firma ? d.hechos.filter((h) => !h.vence || hoy <= h.vence.fecha) : [];
  return l.some((h) => h.vence) ? l : null;
}
/** ``null``: no hay cadena que mostrar. */
export function prepara(doc, hoy) {
  const [d] = [doc.arrastre ?? []].flat();
  if (!d) return null;
  const l = conSuOtroAno(d.cajas.map(conHoy(hoy)).filter((c) => c.esperado || c.antes || c.dice)), cajas = new Map(l.map((c) => [c.id, c])), flechas = d.flechas.flatMap(sueltas).filter((f) => cajas.has(f.de) && cajas.has(f.a));
  return l.filter((c) => c.esperado).length < VIVAS ? null : { hacen: preparaLoQueHacen(doc, hoy), quienes: d.quienes ?? '', cajas, flechas, columnas: lasColumnas(cajas, flechas) };
}
/** Las columnas que un tubo cruza sin parar. */
const deLargo = (cajas, { de, a }) => Array.from({ length: Math.max(0, cajas.get(a).columna - cajas.get(de).columna - 1) }, (_, i) => cajas.get(de).columna + 1 + i);
/** Lo que hay en cada columna, de arriba abajo: cajas y, entre ellas, los pasos de los tubos que siguen de largo. */
function lasColumnas(cajas, flechas) {
  const en = new Map();
  const pon = (k, id) => en.set(k, [...(en.get(k) ?? []), id]);
  for (const c of cajas.values()) pon(c.columna, c.id);
  for (const f of flechas) for (const k of deLargo(cajas, f)) pon(k, `${f.de}>${f.a}`);
  return [...en.entries()].sort(([a], [b]) => a - b).map(([k, l]) => ({ k, l: l.sort(enOrden) }));
}

/** Todas las cifras de una caja, de la más vieja a la más nueva: lo que pasó y, al final, lo que se espera. */
export const suHistoria = (c) => (c.soloFrase ? [] : [...[...c.otrosAntes, ...(c.antes ? [c.antes] : [])].sort((a, b) => a.evento.localeCompare(b.evento)), ...comparable(c), ...(c.otroAno ? [c.otroAno] : []), ...(c.esperado ? [c.esperado] : [])]);
/** Entre qué valores va una cifra: con lo que dicen otras instituciones y con el rango de la propia. */
export function entreCuanto(x, otros = []) {
  if (x.rango) return [...x.rango];
  const l = [x.valor, x.hasta ?? x.valor, ...otros.map((o) => o.valor)];
  return [Math.min(...l), Math.max(...l)].sort((a, b) => Math.abs(a) - Math.abs(b));
}
export const suRango = (c) => entreCuanto(c.esperado, c.otrosEsperado);
export const loSuyo = (c, x) => (x === c.esperado ? suRango(c) : entreCuanto(x, x.otros));
const ladoDe = (flechas, desde, hacia) => (id) => {
  const van = new Set([id]), cola = [id];
  while (cola.length) { const x = cola.pop(); for (const f of flechas) if (f[desde] === x && !van.has(f[hacia])) { van.add(f[hacia]); cola.push(f[hacia]); } }
  return van;
};
/** De dónde le llega a una caja y a dónde lleva, hasta los dos extremos. */
export function suCadena({ flechas }, id) {
  const antes = ladoDe(flechas, 'a', 'de')(id), luego = ladoDe(flechas, 'de', 'a')(id);
  return { cajas: new Set([...antes, ...luego]), flechas: new Set(flechas.filter((f) => (antes.has(f.a) && antes.has(f.de)) || (luego.has(f.de) && luego.has(f.a)))) };
}

// --- El sitio de cada cosa ------------------------------------------------------------------------------------------------

/** Reparte una columna con el mismo aire arriba, abajo y entre una cosa y otra (``space-evenly``, como la hoja de estilo). Devuelve el medio de cada una. */
function reparte(l, todo, mide) {
  const aire = (todo - l.reduce((s, id) => s + mide(id), 0)) / (l.length + 1), en = new Map();
  let y = aire;
  for (const id of l) { en.set(id, y + mide(id) / 2); y += mide(id) + aire; }
  return en;
}
export const esPaso = (id) => id.includes('>');
/** ``largo``: hacia dónde avanza la cadena, en partes de cien; ``ancho``: a lo que se reparten las cajas de una columna. ``cajaDe``: lo que mide a lo ancho una caja de esa columna; ``paso``, un paso. */
export function sitios({ columnas, flechas, cajas }, { todo, cajaDe, paso, fondo }) {
  const hueco = columnas.length > 1 ? (100 - fondo * columnas.length) / (columnas.length - 1) : 0, medio = new Map(), borde = new Map(), mide = new Map();
  columnas.forEach(({ k, l }, i) => { const caja = cajaDe(l); borde.set(k, [i * (fondo + hueco), i * (fondo + hueco) + fondo]); for (const [id, y] of reparte(l, todo, (x) => (esPaso(x) ? paso : caja))) { medio.set(id, y); mide.set(id, caja); } });
  const mismos = (f) => cajas.get(f.de).columna === cajas.get(f.a).columna, l = flechas.filter((f) => !mismos(f));
  const primero = (f) => (medio.has(`${f.de}>${f.a}`) ? medio.get(`${f.de}>${f.a}`) : medio.get(f.a)), ultimo = (f) => medio.get(`${f.de}>${f.a}`) ?? medio.get(f.de);
  /** Por dónde sale o entra cada tubo de una caja: en el orden de su otra punta, para que no se crucen al pie. */
  const boca = (id, suyas, otra, f) => { const o = [...suyas].sort((p, q) => otra(p) - otra(q)); return medio.get(id) + ((o.indexOf(f) + 0.5) / o.length - 0.5) * mide.get(id) * 0.7; };
  const sale = (f) => boca(f.de, l.filter((x) => x.de === f.de), primero, f), entra = (f) => boca(f.a, l.filter((x) => x.a === f.a), ultimo, f);
  const tubo = (f) => { const a = cajas.get(f.de).columna, b = cajas.get(f.a).columna, y = medio.get(`${f.de}>${f.a}`); return { f, l: [[borde.get(a)[1], sale(f)], ...(y === undefined ? [] : deLargo(cajas, f).flatMap((k) => borde.get(k).map((x) => [x, y]))), [borde.get(b)[0], entra(f)]] }; };
  const parado = (f) => { const [x0, x1] = borde.get(cajas.get(f.de).columna), [p, q] = [medio.get(f.de), medio.get(f.a)], s = Math.sign(q - p); return { f, parado: true, l: [[(x0 + x1) / 2, p + (s * mide.get(f.de)) / 2], [(x0 + x1) / 2, q - (s * mide.get(f.a)) / 2]] }; };
  const donde = (id) => ({ avance: borde.get(cajas.get(id).columna), medio: medio.get(id), mide: mide.get(id) });
  return { tubos: flechas.map((f) => (mismos(f) ? parado(f) : tubo(f))), donde };
}
