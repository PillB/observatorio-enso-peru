// Los datos de los diez visores, listos para dibujar. Todo sale de dos archivos: la geografía (fija) y los datos (se reemplazan en cada corrida).
// Aquí no hay ninguna cifra escrita.
import { coma, miles } from './base.js';
import { lee } from './puesto.js';
export const D = lee('datos'); export const GEO = lee('geografia');
export const RELIEVE = GEO.RELIEVE; export const LIMA = GEO.LIMA;

// ---------- fechas ----------
const MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'];
const parte = (f) => { const [a, m, d] = f.split('-').map(Number); return { a, m, d }; }; const num = (f) => Date.UTC(...Object.values(parte(f)).map((x, i) => (i === 1 ? x - 1 : x))) / 864e5;
export const mas = (f, dias) => new Date((num(f) + dias) * 864e5).toISOString().slice(0, 10);
export const fecha = (f, anio = true) => { if (!f) return 'sin fecha'; const { a, m, d } = parte(f); return `${d} ${MES[m - 1].slice(0, 3)}${anio ? ` ${a}` : ''}`; };
export const fechaL = (f) => { const { a, m, d } = parte(f); return `${d} de ${MES[m - 1]} de ${a}`; };
export const mesL = (f, anio = true) => { const { a, m } = parte(f); return `${MES[m - 1]}${anio ? ` de ${a}` : ''}`; };
export const tramo = (x, y) => (parte(x).a === parte(y).a ? `${fecha(x, false)} al ${fecha(y)}` : `${fecha(x)} al ${fecha(y)}`);
export const anio = (f) => parte(f).a;
/** El día en que se mira la página. Nunca antes del día de los datos. */
const real = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
export const MIRA = [lee('dia') ?? real(), D.hoy].sort()[1];
/** Estado de un bloque visto hoy: bien, tarde o falta. */
export const estado = (id) => { const b = D.bloques[id]; if (!b || !b.hasta) return 'falta'; return b.estado === 'tarde' || num(MIRA) - num(b.hasta) > b.tope ? 'tarde' : 'bien'; };
export const hay = (...ids) => ids.every((id) => estado(id) !== 'falta');

// ---------- el alimento, dicho en palabras ----------
const A = D.alimento; export const ID = A.id; export const nom = A.n; export const fem = A.g === 'f';
export const la = `${fem ? 'la' : 'el'} ${nom}`; export const de = `${fem ? 'de la' : 'del'} ${nom}`; export const La = la[0].toUpperCase() + la.slice(1); export const Nom = nom[0].toUpperCase() + nom.slice(1);
export const caro = fem ? 'cara' : 'caro'; export const mismo = fem ? 'la misma' : 'el mismo';
export const PRE = { ...A, hay: A.antes !== null && A.ahora !== null };
/** 1 sube, −1 baja, 0 casi igual. Un solo umbral para toda la página. */
export const va = (p, u = 5) => (p === null || p === undefined ? null : p >= u ? 1 : p <= -u ? -1 : 0);
export const cambio = (p, u = 5) => { const v = va(p, u); return v === null ? 'sin dato' : v > 0 ? `subió ${miles(p)} %` : v < 0 ? `bajó ${miles(-p)} %` : 'casi no cambió'; };
/** Si el alimento de hoy ya viene de un salto grande, los visores 1 y 8 mandan al 10, que es el que cuenta esos casos. */
export const VEA = PRE.hay && PRE.pct >= 30 && D.historia?.parecidas ? ' Tras saltos como este, vea <a href="#/publico/visores/bifurca">La bifurcación</a>.' : '';
export const masmenos = (p) => (p > 0 ? `${miles(p)} % más` : p < 0 ? `${miles(-p)} % menos` : 'lo mismo'); export const dir = va(PRE.pct);
export const soles = (x) => `S/ ${coma(x)}`; export const pct = (a, b) => (a ? 100 * (b / a - 1) : null);
export const mil = (t) => (t >= 9950 ? `${miles(t / 1000)} mil t` : t >= 950 ? `${coma(t / 1000, 1)} mil t` : `${miles(t)} t`);
export const lista = (x, y = 'y') => { const q = x.filter(Boolean); return q.length < 2 ? q.join('') : `${q.slice(0, -1).join(', ')} ${y === 'y' && /^(i|hi)/i.test(q.at(-1)) ? 'e' : y} ${q.at(-1)}`; };
const LETRAS = ['cero', 'una', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez', 'once', 'doce', 'trece', 'catorce', 'quince', 'dieciséis', 'diecisiete', 'dieciocho', 'diecinueve', 'veinte']; export const letras = (n) => LETRAS[n] ?? miles(n); export const Letras = (n) => { const t = letras(n); return t[0].toUpperCase() + t.slice(1); };
export const cuando = (ids) => { const f = ids.filter((x) => hay(x)).map((x) => D.bloques[x].hasta).sort(); return f.at(-1) ?? null; };

// ---------- lo que usan los dibujos ----------
export const RIOS = D.rios ? { ...D.rios, r: D.rios.r.map((x) => ({ ...x, p: GEO.rutas[x.u].p })) } : null;
export const CORTES = D.cortes ?? []; export const CIUDADES = (D.ciudades ?? []).filter((c) => c.x !== null && c.x !== undefined); export const CAPAS = D.capas ?? {}; export const SENALES = D.senales ?? []; export const S = Object.fromEntries(SENALES.map((s) => [s.id, s]));
export const HIS = D.historia ?? {}; export const VARI = D.variedades ?? []; export const REG = D.regiones ?? []; export const LIMITES = D.limites?.cultivos?.length ? D.limites : null; export const RED = D.red; export const PRUEBAS = D.pruebas ?? {}; export const LISTA = D.lista;
/** Precios en revisión: la corrida no deja entrar un salto hasta que una persona lo revise, y aquí sigue el último precio bueno. */
export const RET = D.retenidos ?? null;
const cuales = (x) => (x.length > 3 ? `${x.slice(0, 3).join(', ')} y ${letras(x.length - 3)} más` : lista(x));
/** Unas ciudades siguen en el dibujo con su último precio bueno; otras ya no alcanzan y no salen. Son cosas distintas y se dicen aparte. */
const ciudadesR = (c) => { const si = c.filter((x) => x.sale); const no = c.filter((x) => !x.sale); const r = []; if (si.length) r.push(si.length > 2 ? `${cuales(si.map((x) => x.n))} van con precio de antes: del ${fecha(si.map((x) => x.hasta).sort()[0])} en adelante.` : `${lista(si.map((x) => `${x.n} va con precio del ${fecha(x.hasta)}`))}.`); if (no.length) r.push(no.length > 1 ? `No aparecen ${cuales(no.map((x) => x.n))}.` : `No aparece ${no[0].n}: su último precio bueno es del ${fecha(no[0].hasta)}.`); return `${r.join(' ')} El más nuevo se está revisando.`; };
/** Lo que se dice junto a un precio que no es el más nuevo. `que`: lima, ciudades, otros. Vacío si no hay nada en revisión. */
const revisaLima = (L) => `Precio de la semana al ${fecha(L.semana ?? L.hasta)}. El más nuevo se está revisando.`;
const revisaCiudades = (C) => {
  if (C.todas) return `Precios de ciudades hasta el ${fecha(D.periodo.ciudades?.[3] ?? C.todas.hasta)}. Los más nuevos se están revisando.`;
  return C.suyas.length ? ciudadesR(C.suyas) : '';
};
const revisaOtros = () => {
  const f = HIS.malla?.fuera ?? [];
  return f.length ? `No ${f.length > 1 ? 'aparecen' : 'aparece'} ${cuales(f)}: su precio más nuevo se está revisando.` : '';
};
export const enRevision = (que) => {
  if (!RET) return '';
  const partes = [
    RET.lima && que.includes('lima') && revisaLima(RET.lima),
    que.includes('ciudades') && revisaCiudades(RET.ciudades),
    que.includes('otros') && revisaOtros(),
  ];
  return partes.filter(Boolean).join(' ');
};
/** Qué precios enseña una escena. Si no lo dice, sale de los datos que usa. */
export const precioDe = (v, s) => s?.precio ?? v.precio ?? [...new Set((s?.usa ?? v.usa ?? []).map((x) => ({ precio: 'lima', s_precio: 'lima', ciudades: 'ciudades' })[x]).filter(Boolean))];
/** Con el precio en revisión, «hoy» no se dice: se dice de qué semana es. */
export const SIN_HOY = (que) => (RET?.lima && que.includes('lima') ? RET.lima.semana ?? RET.lima.hasta : RET?.ciudades.todas && que.includes('ciudades') ? D.periodo.ciudades?.[3] ?? RET.ciudades.todas.hasta : null);
/** «hoy» en un dibujo, o la fecha si el precio no es de hoy. */
export const HOY_T = SIN_HOY(['lima']) || estado('precio') === 'tarde' ? `al ${fecha(SIN_HOY(['lima']) ?? D.bloques.precio?.hasta, false)}` : 'hoy';
/** La semana que todavía no cierra: se enseña aparte, nunca en una comparación. */
export const ABIERTA = D.periodo?.abierta ?? null;
export const sinAnio = (f) => fecha(f).replace(/ \d{4}$/, '');
export const abiertaT = () => (ABIERTA ? `La semana incompleta va en ${soles(ABIERTA.precio)}, con ${ABIERTA.dias} ${ABIERTA.dias === 1 ? 'día' : 'días'}: no entra en la cuenta.` : '');
/** Lo que hay que saber antes de creer la cuenta: semanas que faltan, precios por revisar. */
export const NOTAS = D.notas ?? [];
/** Hubo un feriado en estas cuatro semanas y no en las cuatro de antes. */
export const feriadoT = () => (HIS.malla?.feriado ? ' Ojo: hubo feriado en estas semanas, y eso puede mover lo que llega.' : '');
/** Nivel de prueba de una señal. Si no se conoce, está por probar. */
export const nivelDe = (s) => PRUEBAS.senales?.[s.prueba] ?? 'probar';
/** Señal fuera de lo usual: 1 arriba, −1 abajo, 0 dentro, null sin cómo saberlo. Un dato atrasado no se enciende. */
export const fuera = (s) => (!s?.v || estado(`s_${s.id}`) !== 'bien' ? null : s.usual?.fuera ?? null);
/** Cómo empieza la unidad de una señal y cómo se escribe su número. */
const ESCRITURAS = [['S/', (e) => `S/ ${e}`], ['US$', (e) => `US$ ${e}`], ['%', (e) => `${e} %`], ['miles de t', (e) => `${e} mil t`]];
const grados = (x, dec) => `${x > 0 ? '+' : ''}${coma(x, dec)} °C`;
const conUnidad = (s, x) => {
  if (s.u.startsWith('°C')) return grados(x, s.dec);
  const e = s.dec ? coma(x, s.dec) : miles(x);
  const suya = ESCRITURAS.find(([u]) => s.u.startsWith(u));
  return suya ? suya[1](e) : e;
};
export const valor = (s, x = s.modo === 'cambio' ? s.cambio : s.ult) => {
  if (x === null || x === undefined) return 'sin dato';
  return s.modo === 'cambio' ? `${x > 0 ? '+' : ''}${coma(x, 0)} % en un año` : conUnidad(s, x);
};
export const unidad = (s) => s.u.replace(/^(S\/|US\$|%|°C|miles de t)\s*/, '').replace(/^al mes/, 'al mes');
/** Dónde cae hoy un alimento en el cerro del visor 8. */
const masCerca = (L, v) => L.reduce((b, q, i) => (Math.abs(q - v) < Math.abs(L[b] - v) ? i : b), 0);
const pasaDe = (L, v, holgura) => v < L[0] - holgura || v > L.at(-1) + holgura;
export const CERRO = (x, z) => {
  const Q = { x: [], z: [], m: [], n: [], ...HIS.malla }; const XS = Q.x; const ZS = Q.z;
  const i = masCerca(XS, x); const j = masCerca(ZS, z);
  return { i, j, v: Q.m[j]?.[i] ?? null, n: Q.n[j]?.[i] ?? 0, fuera: pasaDe(XS, x, 4) || pasaDe(ZS, z, 7) };
};
/** Los tres suman 100: el redondeo que falta va al que más perdió. */
export function cien({ baja, igual, sube }) { const o = { baja, igual, sube }; const k = Object.keys(o).sort((x, y) => o[y] - o[x])[0]; o[k] += 100 - baja - igual - sube; return o; }
/** Los visores 1, 8 y 10 dan tres cuentas del mismo alimento. Se dice, con sus números de hoy, qué cuenta cada una. Vacío si falta alguna. */
const MEZCLAS = {
  dos: ['juntas', 'con esas dos señales'], barato: ['barato', 'con el precio barato para su año'],
  menos: ['bajan', 'en que llegaba menos'], nada: ['nada', 'sin precio barato ni llegada que baja'],
};
const mezclaDe = (h) => { if (h.barato) return h.bajan ? 'dos' : 'barato'; return h.bajan ? 'menos' : 'nada'; };
const suColumna = () => {
  const h = (HIS.malla?.hoy ?? []).find((q) => q.id === D.alimento.id); if (!h) return null;
  const c = CERRO(h.x, h.z); return c.v === null || c.fuera ? null : { h, v: c.v };
};
const tresCuentas = () => {
  const J = HIS.junta; const P = HIS.parecidas; if (!J || !P || !PRE.hay) return '';
  const suya = suColumna(); if (!suya) return '';
  const [cual, q] = MEZCLAS[mezclaDe(suya.h)];
  return `Los números de alza de los visores 1, 8 y 10 (${J[cual]}, ${suya.v} y ${cien(P).sube} de cada 100) son tres cuentas distintas, no se contradicen. `
    + `La primera junta todas las semanas ${q}; la segunda, solo las más parecidas a hoy; la tercera sigue ocho semanas, no cuatro, a alimentos que ya habían `
    + `${PRE.pct < 0 ? 'bajado' : 'subido'} tanto como hoy. Ninguna es un pronóstico.`;
};
export const TRES = tresCuentas();
