// De 1 a 4 personas no se da el número (T76), y tampoco se tiene que poder deducir. Las cifras de una enfermedad son variables unidas
// por sumas: cada una se busca en todas las tablas donde sale, y se tapa en todas o en ninguna. Usa salud-tablas.js.
const PERSONAS_MINIMO = 5;
const esChico = (v) => v > 0 && v < PERSONAS_MINIMO;
const PRIMO = 67108859;

/** Qué cuenta cada columna de personas: medida y parte (t, el total; c, confirmados o atribuidos; p, probables o en investigación). */
const DE_LUGAR = { casos: ['casos', 't'], confirmados: ['casos', 'c'], probables: ['casos', 'p'], hospitalizados: ['hospitalizados', 't'], fallecidos: ['fallecidos', 't'],
  fallecidos_atribuidos: ['fallecidos', 'c'], fallecidos_en_investigacion: ['fallecidos', 'p'], fallecidos_total: ['fallecidos', 't'] };
const DE_EDAD = { confirmados: 'c', probables: 'p', total: 't' };
const deLugar = (f) => Object.entries(DE_LUGAR).filter(([c]) => c in f).map(([c, [medida, parte]]) => [c, medida, parte, '']);
const deEdad = (f) => Object.entries(DE_EDAD).map(([c, parte]) => [c, f.medida, parte, `${f.dimension}/${f.categoria}`]);
const deSemana = (f) => [['valor', f.medida, 't', `Semana/${f.semana}`]];
const CELDAS = { cdc_departamento: deLugar, cdc_provincia: deLugar, cdc_distrito: deLugar, cdc_semana: deSemana, cdc_provincia_semana: deSemana,
  cdc_edad_sexo: deEdad, cdc_provincia_edad_sexo: deEdad, cdc_provincia_cobertura: (f) => [['esperado', f.medida, 't', '']] };
const lugarDe = (f) => [f.departamento, f.provincia, f.distrito].filter(Boolean).join('|');
const nombreDe = (lugar, medida, parte, corte) => [lugar, medida, parte, corte].join(';');

/** Las variables de una enfermedad: nombre → {valor, publicada, oculta, cuida, sumas}. Un total que no se publica no se sabe, pero solo se
 * ``cuida`` si es de 1 a 4: que alguien lo saque sumando no importa. */
function reunir(tablas, enfermedad) {
  const vars = new Map();
  for (const [tabla, filas] of Object.entries(tablas)) {
    for (const f of filas.filter((x) => x.enfermedad === enfermedad)) {
      for (const [columna, medida, parte, corte] of CELDAS[tabla](f)) {
        const valor = f[columna];
        if (valor !== null && valor !== undefined && valor !== '') agregar(vars, { lugar: lugarDe(f), medida, parte, corte }, valor, true);
      }
    }
  }
  return vars;
}
function agregar(vars, campos, valor, publicada) {
  const nombre = nombreDe(campos.lugar, campos.medida, campos.parte, campos.corte);
  if (!vars.has(nombre)) vars.set(nombre, { ...campos, nombre, valor, publicada, oculta: publicada ? esChico(valor) : valor > 0, cuida: publicada || esChico(valor), sumas: [] });
  return vars.get(nombre);
}

function agrupar(vars, clave) {
  const grupos = new Map();
  for (const v of [...vars.values()]) {
    const k = clave(v);
    if (k !== null) grupos.set(k, [...(grupos.get(k) ?? []), v]);
  }
  return grupos;
}

/** Todas las sumas que alguien puede hacer con las tablas: el total y sus partes. Lo que no se publica pero sale de sumar también entra. */
function sumasDe(vars) {
  const sumas = [];
  const unir = (total, partes) => {
    const resto = total.valor - partes.reduce((a, v) => a + v.valor, 0);
    // Falta una parte, porque esa tabla no se pudo leer o se rechazó: quien reste la obtiene, así que cuenta como una más.
    const todas = resto > 0 ? [...partes, agregar(vars, { ...total, lugar: `resto ${sumas.length}`, corte: `resto de ${total.nombre}` }, resto, false)] : partes;
    if (resto < 0) return;
    const s = { total, partes: todas };
    sumas.push(s);
    for (const v of [total, ...todas]) v.sumas.push(s);
  };
  const totalDe = (campos, partes) => vars.get(nombreDe(campos.lugar, campos.medida, campos.parte, campos.corte)) ?? agregar(vars, campos, partes.reduce((a, v) => a + v.valor, 0), false);
  for (const partes of agrupar(vars, (v) => (v.corte ? [v.lugar, v.medida, v.parte, v.corte.split('/')[0]].join(';') : null)).values()) unir(totalDe({ ...partes[0], corte: '' }, partes), partes);
  for (const partes of agrupar(vars, (v) => (v.parte === 't' ? null : [v.lugar, v.medida, v.corte].join(';'))).values()) unir(totalDe({ ...partes[0], parte: 't' }, partes), partes);
  for (const partes of agrupar(vars, (v) => (v.lugar === 'NACIONAL' || v.lugar.startsWith('resto') ? null : [arriba(v.lugar), v.medida, v.parte, v.corte].join(';'))).values()) unir(totalDe({ ...partes[0], lugar: arriba(partes[0].lugar) }, partes), partes);
  return sumas;
}
const arriba = (lugar) => (lugar.includes('|') ? lugar.slice(0, lugar.lastIndexOf('|')) : 'NACIONAL');

const sumaDe = (lista, f) => lista.reduce((a, x) => a + f(x), 0);
const limites = (v) => (v.oculta ? v : { min: v.valor, max: v.valor });

/** Lo que una suma deja saber de sus partes tapadas, sabiendo que ninguna es cero. Devuelve las que cambiaron. */
function estrechar({ total, partes }) {
  const cambian = [];
  const poner = (v, min, max) => {
    if (!v.oculta || (min <= v.min && max >= v.max)) return;
    Object.assign(v, { min: Math.max(v.min, min), max: Math.min(v.max, max) });
    cambian.push(v);
  };
  const ocultas = partes.filter((v) => v.oculta);
  const sabido = sumaDe(partes, (v) => (v.oculta ? 0 : v.valor));
  const minimos = sabido + sumaDe(ocultas, (v) => v.min);
  const maximos = sabido + sumaDe(ocultas, (v) => v.max);
  const infinitos = ocultas.filter((v) => v.max === Infinity).length;
  poner(total, minimos, maximos);
  const t = limites(total);
  for (const v of ocultas) {
    const otros = infinitos - (v.max === Infinity ? 1 : 0) > 0 ? Infinity : sabido + sumaDe(ocultas, (x) => (x === v ? 0 : x.max));
    poner(v, t.min - otros, t.max - (minimos - v.min));
  }
  return cambian;
}

const sabida = (v) => v.oculta && v.cuida && v.min === v.max;
/** Una pasada por las sumas de ``turno``: las que delatan una cifra y las que hay que volver a mirar. */
function pasada(turno) {
  const malas = [];
  const siguen = new Set();
  for (const s of turno) {
    // Lo que ya se sabe en esta vuelta se arregla primero: si se sigue tirando del hilo, la culpa cae en sumas que no la tienen.
    if (malas.length && [s.total, ...s.partes].some(sabida)) continue;
    const cambian = estrechar(s);
    if (cambian.some(sabida)) malas.push(s);
    for (const x of cambian.flatMap((v) => v.sumas)) siguen.add(x);
  }
  return { malas, siguen };
}
/** Estrecha hasta que nada cambie o hasta la primera vuelta en que alguna queda con un solo valor posible. Devuelve las sumas que la delatan. */
function delatadas(vars, sumas) {
  for (const v of vars.values()) Object.assign(v, { min: 1, max: Infinity });
  let turno = new Set(sumas);
  for (let vuelta = 0; turno.size && vuelta < 500; vuelta += 1) {
    const { malas, siguen } = pasada(turno);
    if (malas.length) return malas;
    turno = siguen;
  }
  return [];
}

/** Cuánto se pierde al tapar una cifra: primero va el detalle (semana, edad, distrito) y al final los totales de un departamento y del país. */
const NIVEL = { distrito: 0, provincia: 2, departamento: 4, pais: 6 };
const nivelDe = (lugar) => (lugar === 'NACIONAL' ? 'pais' : ['departamento', 'provincia', 'distrito'][lugar.split('|').length - 1]);
const pesoDe = (v) => NIVEL[nivelDe(v.lugar)] + (v.corte ? 0 : 1) + (v.parte === 't' && !v.corte ? 1.5 : 0);
const antes = (a, b) => pesoDe(a) - pesoDe(b) || a.valor - b.valor || (a.nombre < b.nombre ? -1 : 1);
const menor = (lista) => lista.reduce((a, v) => (!a || antes(v, a) < 0 ? v : a), null);
const visibles = (sumas) => sumas.flatMap((s) => [s.total, ...s.partes]).filter((v) => !v.oculta && v.publicada && v.valor > 0);
/** Tapa la cifra visible más chica de esas sumas. Si no queda ninguna, sigue por las tapadas hasta la suma más cercana que tenga una. Sin nada que tapar devuelve null. */
function taparOtra(sumas) {
  const vistas = new Set(sumas);
  for (let borde = sumas; borde.length;) {
    const cerca = menor(visibles(borde));
    if (cerca) return Object.assign(cerca, { oculta: true });
    borde = [...new Set(borde.flatMap((s) => [s.total, ...s.partes]).filter((v) => v.oculta).flatMap((v) => v.sumas))].filter((s) => !vistas.has(s));
    for (const s of borde) vistas.add(s);
  }
  return null;
}

/** Las tapadas que salen de combinar sumas. Se busca al azar un cambio que respete todas las sumas: la que no puede moverse está fija. */
function fijas(vars, sumas) {
  const filas = sumas.map((s) => new Map([s.total, ...s.partes].filter((v) => v.oculta).map((v) => [v, v === s.total ? PRIMO - 1 : 1]))).filter((f) => f.size);
  const pasos = eliminar(filas);
  const mueve = new Map();
  const azar = (v) => { if (!mueve.has(v)) mueve.set(v, 1 + Math.floor(Math.random() * (PRIMO - 1))); return mueve.get(v); };
  for (const [v, fila] of pasos.reverse()) {
    let s = 0;
    for (const [x, c] of fila) if (x !== v) s = (s + c * azar(x)) % PRIMO;
    mueve.set(v, (((PRIMO - s) % PRIMO) * inverso(fila.get(v))) % PRIMO);
  }
  return [...vars.values()].filter((v) => v.oculta && v.cuida && mueve.get(v) === 0);
}
function inverso(a) {
  let [r0, r1, t0, t1] = [PRIMO, a, 0, 1];
  while (r1) { const q = Math.floor(r0 / r1); [r0, r1, t0, t1] = [r1, r0 - q * r1, t1, t0 - q * t1]; }
  return ((t0 % PRIMO) + PRIMO) % PRIMO;
}
/** Eliminación de Gauss con filas ralas: primero la variable que sale en menos sumas. */
function eliminar(filas) {
  const donde = new Map();
  for (const f of filas) for (const v of f.keys()) donde.set(v, (donde.get(v) ?? new Set()).add(f));
  const pasos = [];
  const vivas = new Set(filas);
  const solas = [...donde.keys()].filter((v) => donde.get(v).size === 1);
  while (vivas.size) {
    const v = solas.pop() ?? pivote(vivas, donde);
    const [fila, ...otras] = [...donde.get(v)].sort((a, b) => a.size - b.size);
    if (!fila) continue;
    pasos.push([v, fila]);
    vivas.delete(fila);
    const factor = inverso(fila.get(v));
    for (const o of otras) restar(o, fila, (o.get(v) * factor) % PRIMO, donde);
    solas.push(...soltar(fila, donde));
    for (const o of otras.filter((x) => !x.size)) vivas.delete(o);
  }
  return pasos;
}
/** Quita una fila ya usada. Devuelve las variables que quedaron en una sola. */
function soltar(fila, donde) {
  for (const x of fila.keys()) donde.get(x).delete(fila);
  return [...fila.keys()].filter((x) => donde.get(x).size === 1);
}
function pivote(vivas, donde) {
  let corta = null;
  for (const f of vivas) if (!corta || f.size < corta.size) corta = f;
  return [...corta.keys()].reduce((a, v) => (donde.get(v).size < donde.get(a).size ? v : a));
}
function restar(o, fila, k, donde) {
  for (const [x, c] of fila) {
    const n = ((o.get(x) ?? 0) + PRIMO - ((c * k) % PRIMO)) % PRIMO;
    if (n) { o.set(x, n); donde.get(x).add(o); } else { o.delete(x); donde.get(x).delete(o); }
  }
}

/** Decide qué se tapa: lo de 1 a 4 y, de a poco, lo que haga falta para que no se deduzca. */
function decidir(vars) {
  const sumas = sumasDe(vars);
  for (;;) {
    const malas = delatadas(vars, sumas);
    const casos = malas.length ? malas.map((s) => [s]) : fijas(vars, sumas).map((v) => v.sumas);
    if (!casos.length) return vars;
    taparTodas(casos);
  }
}
/** Una por suma y por vuelta: tapar una suele arreglar a sus vecinas, y la vuelta siguiente mira lo que quede. */
function taparTodas(casos) {
  const tocadas = new Set();
  for (const sumas of casos) {
    if (sumas.some((s) => tocadas.has(s))) continue;
    const tapada = taparOtra(sumas);
    for (const s of [...sumas, ...(tapada?.sumas ?? [])]) if (tapada) tocadas.add(s);
  }
  if (!tocadas.size) throw new Error('una cifra de 1 a 4 personas se puede deducir y no queda qué tapar; no se publica nada');
}

/** Las mismas tablas, listas para publicar: lo tapado va vacío y ``suprimido`` dice qué columnas. Las que entran no se tocan. */
function tapar(tablas) {
  const enfermedades = new Set(Object.values(tablas).flat().map((f) => f.enfermedad));
  const vars = new Map([...enfermedades].map((e) => [e, decidir(reunir(tablas, e))]));
  const oculta = (f, [, medida, parte, corte]) => vars.get(f.enfermedad).get(nombreDe(lugarDe(f), medida, parte, corte))?.oculta;
  return Object.fromEntries(Object.entries(tablas).map(([t, filas]) => [t, filas.map((f) => {
    const tapadas = CELDAS[t](f).filter((c) => oculta(f, c)).map(([c]) => c);
    return { ...f, ...Object.fromEntries(tapadas.map((c) => [c, ''])), suprimido: tapadas.join(';') };
  })]));
}

// @export
if (typeof module !== 'undefined') module.exports = { tapar, reunir, sumasDe, delatadas, fijas, esChico };
