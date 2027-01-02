// 4. El país en bloques: el Perú se arma pieza por pieza y cada ciudad crece lo que cambió su precio.
import { CIUDADES, CORTES, D, GEO, LIMA, PRE, REG, RET, RIOS, de, estado, fecha, hay, la, letras, Letras, lista, mismo, nom, tramo, va } from './datos.js';
import { terreno, camara, BASE } from './relieve.js';
import { prismas } from './prismas.js';
import { N, acomoda, azar, entre, escribe, fondoNoche, mezcla, miles, signo, coma } from './base.js';

const LI = D.periodo?.lima ?? null; const G = 9; const MAX = Math.max(40, ...CIUDADES.map((c) => Math.abs(c.s))); const ALZA = 90 / MAX; let piezas = null;
function arma() {
  if (piezas) return piezas; const t = terreno(); const p = [];
  for (let y = 0; y < t.h; y += G) for (let x = 0; x < t.w; x += G) { let n = 0; let z = 0; const c = [0, 0, 0]; for (let j = y; j < Math.min(t.h, y + G); j++) for (let i = x; i < Math.min(t.w, x + G); i++) { const k = j * t.w + i; if (!t.P[k]) continue; n++; z += t.A[k]; for (let q = 0; q < 3; q++) c[q] += t.C[k * 3 + q]; } if (n > G * G * 0.42) p.push({ x, y, z: z / n, c: c.map((v) => v / n), k: p.length }); }
  const ciudades = CIUDADES.map((c) => { let m = null; let d = 1e9; for (const q of p) { const e = Math.hypot(q.x + G / 2 - c.x, q.y + G / 2 - c.y); if (e < d && !q.ciudad) { d = e; m = q; } } m.ciudad = c; return { ...c, p: m }; });
  piezas = { p, ciudades }; return piezas;
}
/** Rojo si subió, azul si bajó. El signo va siempre escrito. */
const color = (s) => { const t = entre(Math.abs(s) / MAX, 0, 1); return s >= 0 ? [mezcla(255, 232, t), mezcla(220, 50, t), mezcla(130, 54, t)] : [mezcla(170, 40, t), mezcla(214, 110, t), mezcla(240, 214, t)]; };
const n = CIUDADES.length; const UP = CIUDADES.filter((c) => va(c.s) > 0); const DN = CIUDADES.filter((c) => va(c.s) < 0); const alto = CIUDADES[0]; const bajo = CIUDADES.at(-1); const dice = (c) => `${c.s < 0 ? '−' : ''}${Math.abs(c.s)} %`; const rumbo = UP.length >= DN.length ? 1 : -1; const MAY = rumbo > 0 ? UP : DN; const todas = MAY.length === n; const casi = MAY.length >= 0.8 * n;
/** Ciudades que se abastecen por salidas distintas: una por cada entrada de Lima y una sin entrada. */
const via = (u) => CORTES.find((c) => GEO.rutas[u]?.pj.includes(c.id))?.id ?? 'otra'; const firme_ = (c) => (CIUDADES.some((x) => x.v >= 3) ? c.v >= 3 && (c.dias ?? 2) >= 2 : (c.dias ?? 0) >= 4); const LEJOS = (() => { const o = {}; for (const c of [...MAY].sort((a, b) => Math.abs(b.s) - Math.abs(a.s))) if (firme_(c)) o[via(c.u)] ??= c; return Object.values(o).slice(0, 3); })();
/** Firme: tres variedades y más de un día de precio. Si el alimento tiene pocas variedades, cuentan los días: cuatro o más en cada quincena. */
const VARIAS = CIUDADES.some((c) => c.v >= 3); const firme = firme_; const regla = VARIAS ? 'tres variedades o más, con precio de al menos dos días en cada quincena' : 'precio de cuatro días o más en cada quincena'; const SUBEN = CIUDADES.filter((c) => va(c.s) > 0); const DUDA = RET?.ciudades.suyas.map((c) => c.u) ?? []; const LLAMA = SUBEN.filter((c) => firme(c) && !DUDA.includes(c.u)).slice(0, 5); const FLOJAS = CIUDADES.filter((c) => !firme(c) && !DUDA.includes(c.u) && c.s > 0 && LLAMA.length && c.s >= LLAMA.at(-1).s); const P = D.periodo.ciudades;
/** Con precios atrasados no se manda a nadie a llamar. */
const VIEJO = estado('ciudades') === 'tarde'; const TODAS = !!RET?.ciudades.todas;
/** La región que más cambió, si ella sola es más que toda la diferencia y va con el precio. Es la misma cuenta del visor 7. */
const GRANDE = (() => { const r = REG[0]; if (!r || !RIOS?.total || estado('llegadas') !== 'bien') return ''; const v = r.t[1] - r.t[0]; const t = RIOS.total[1] - RIOS.total[0]; return v * t > 0 && Math.abs(v) >= Math.abs(t) && v * rumbo < 0 ? ` Aquí ya sabemos que ${r.n === 'Lima' ? 'la región Lima' : r.n} mandó a la capital mucho ${v < 0 ? 'menos' : 'más'} que hace un año.` : ''; })();
/* Piezas del dibujo. `o` lleva lo de este cuadro: lienzo, medidas, montaje (m), cámara y ciudades en foco. */

/** Ciudades que resalta la escena; null si no resalta ninguna. */
function focoDe(esc) {
  if (esc === 2) return (casi && LEJOS.length > 1 ? LEJOS : [alto, bajo]).map((c) => c.u);
  if (esc === 3) return LLAMA.map((c) => c.u);
  return null;
}
/** Cuánto de la pieza ya está en su lugar, de 0 a 1: se arma desde Lima hacia afuera. */
function avanceDe(q, arma) {
  const d = Math.hypot(q.x - 142, q.y - 387) / 420;
  return entre(arma * 2.1 - d - azar(q.k) * 0.25, 0, 1);
}
/** Bloque de suelo de una pieza, `cae` por encima de su lugar. */
function bloqueSuelo(q, a, cae) {
  const s = 0.35;
  const apaga = q.ciudad ? 1 : 0.86;
  return {
    x0: q.x + s, y0: q.y + s, x1: q.x + G - s, y1: q.y + G - s, z0: -BASE + cae, z1: q.z + cae,
    color: q.c.map((v) => v * apaga), alfa: a,
  };
}
/** Torre de una ciudad: crece lo que cambió el precio. Fuera del foco va gris. */
function torre(q, cae, m, foco) {
  const c = q.ciudad;
  const viva = !m.brilla || !foco || foco.includes(c.u);
  const tinte = viva ? color(c.s) : [112, 124, 136];
  return {
    x0: q.x - 1, y0: q.y - 1, x1: q.x + G + 1, y1: q.y + G + 1,
    z0: q.z + cae, z1: q.z + cae + Math.max(1.5, Math.abs(c.s) * ALZA * m.sube),
    color: m.sube < 0.3 ? [255, 196, 77] : tinte, alfa: viva ? 1 : 0.55, orden: 1,
  };
}
/** Suelo y torres que se ven en este momento del armado. */
function levanta(p, m, foco) {
  const suelo = [];
  const torres = [];
  for (const q of p) {
    const a = avanceDe(q, m.arma);
    if (a <= 0) continue;
    const cae = (1 - a) ** 2 * 130;
    suelo.push(bloqueSuelo(q, a, cae));
    if (q.ciudad && m.arma > 0.9) torres.push(torre(q, cae, m, foco));
  }
  return { suelo, torres };
}
/** Foto del suelo en un lienzo aparte, a la misma escala que `g`. */
function fotoSuelo({ g, W, H, cam }, suelo) {
  const T_ = g.getTransform();
  const foto = document.createElement('canvas');
  foto.width = Math.round(W * T_.a);
  foto.height = Math.round(H * T_.a);
  const f = foto.getContext('2d');
  f.setTransform(T_.a, 0, 0, T_.a, 0, 0);
  prismas(f, cam.punto, suelo);
  return foto;
}

/** Lima, medida igual que las ciudades: punto blanco con su cifra. */
function dibujaLima({ g, cam, tel }) {
  const q = cam.punto(LIMA[0], LIMA[1], 4);
  g.fillStyle = '#fff';
  g.beginPath();
  g.arc(q[0], q[1], 4.5, 0, 7);
  g.fill();
  escribe(g, `Lima ${signo(LI)} %`, q[0] - 9, q[1] + 4, { tam: tel ? 11.5 : 13, peso: 700, ancla: 'right' });
}
/** Ciudades con rótulo: la que se tocó, las del foco o las de los dos extremos. */
function conRotulo({ m, tel, mira, foco }) {
  if (m.sube < 0.3) return [];
  if (mira) return [mira.u];
  if (foco) return foco;
  const extremos = [...CIUDADES.slice(0, tel ? 2 : 5), ...CIUDADES.slice(tel ? -2 : -5)];
  return [...new Set(extremos.map((c) => c.u))];
}
/** Caja del rótulo de una ciudad, encima de la punta de su torre (q). */
function cajaRotulo({ cam, m, T }, c) {
  const q = cam.punto(c.p.x + G / 2, c.p.y + G / 2, c.p.z + Math.abs(c.s) * ALZA * m.sube);
  const w = Math.max(c.n.length, 6) * T * 0.7 + 4; // ancho de la letra más ancha que usan los equipos
  return { x: q[0] - w / 2, y: q[1] - 40, w, h: 31, q, c };
}
/** Nombre y cambio de una ciudad. Si el rótulo quedó lejos de su torre, una línea los une. */
function dibujaRotulo({ g, T }, r) {
  const x = r.x + r.w / 2;
  if (Math.abs(r.y + 31 - r.q[1]) > 14) {
    g.strokeStyle = N.suave;
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(r.q[0], r.q[1]);
    g.lineTo(x, r.y + 31);
    g.stroke();
  }
  escribe(g, r.c.n, x, r.y + 11, { tam: T, peso: 600, ancla: 'center' });
  escribe(g, `${signo(r.c.s)} %`, x, r.y + 27, { tam: T + 2, peso: 800, ancla: 'center', color: N.oro });
}
function dibujaRotulos(o, ciudades) {
  const quienes = conRotulo(o);
  const cajas = ciudades.filter((c) => quienes.includes(c.u)).map((c) => cajaRotulo(o, c)).sort((a, b) => b.c.s - a.c.s);
  for (const r of acomoda(cajas, o.W, o.H)) dibujaRotulo(o, r);
}

export default {
  id: 'bloques', n: 4, nombre: 'El país en bloques', dato: 'medido', dura: 1500, entra: { arma: 0 }, usa: ['ciudades'], listo: n > 0,
  pregunta: '¿El precio cambió solo en Lima o en todo el país?',
  escenas: [
    { l: `${Letras(n)} ${n === 1 ? 'ciudad mira' : 'ciudades miran'} el precio ${de.replace(nom, `<b class="oro">${nom}</b>`)}.`, s: () => `Son mercados mayoristas que dieron precio de las mismas variedades del ${tramo(P[0], P[1])} y del ${tramo(P[2], P[3])}.`, d: () => `Armemos el país pieza por pieza. Cada bloque dorado es una ciudad donde se puede comparar el precio ${`de ${mismo}`.replace(/^de el /, 'del ')} ${nom} hace ocho semanas y ahora.`, m: { arma: 1, sube: 0.06, brilla: 0 } },
    { l: !MAY.length ? 'El precio casi no cambió en <b class="oro">ninguna</b>.' : todas ? `${rumbo > 0 ? 'Subió' : 'Bajó'} en <b class="${rumbo > 0 ? 'rojo' : 'azul'}">todas</b>.` : `${rumbo > 0 ? 'Subió' : 'Bajó'} en <b class="${rumbo > 0 ? 'rojo' : 'azul'}">${MAY.length} de ${n}</b> ciudades.`, s: () => `${n > 1 ? `El cambio en ocho semanas va de ${dice(bajo)} en ${bajo.n} a ${dice(alto)} en ${alto.n}. ` : `${alto.n}: ${dice(alto)}. `}Rojo es que subió; azul, que bajó.${LI !== null ? ` Lima, medida igual: ${signo(LI)} %.` : ''}`, d: () => `${!MAY.length ? 'En ocho semanas casi no se movió en ninguna.' : `En ocho semanas ${rumbo > 0 ? 'subió' : 'bajó'} en ${todas ? 'todas' : `${MAY.length} de las ${n}`}.`} ${alto.n} está arriba, con ${miles(alto.s)} por ciento. ${n > 1 ? `${bajo.n}, abajo, con ${miles(bajo.s)}.` : ''} ${casi ? 'No es un problema de una sola ciudad: es de casi todo el país.' : 'No pasa lo mismo en todas partes: conviene mirar ciudad por ciudad.'}`, m: { sube: 1, brilla: 0 } },
    { si: n > 3, r: 2, l: casi && LEJOS.length > 1 ? 'No parece cosa de <b class="rojo">una sola vía</b>.' : 'No pasa <b class="oro">lo mismo</b> en todo el país.', s: () => (casi && LEJOS.length > 1 ? `${lista(LEJOS.map((c) => c.n))} se conectan con Lima por caminos distintos y cambiaron ${lista(LEJOS.map((c) => dice(c)))}.` : `En ${alto.n} cambió ${dice(alto)} y en ${bajo.n}, ${dice(bajo)}.`), d: () => (casi && LEJOS.length > 1 ? `${lista(LEJOS.map((c) => c.n))} usan caminos distintos. Con un solo bloqueo habría cambiado de un lado y no del otro. Cuando ${rumbo > 0 ? 'sube' : 'baja'} en casi todas partes a la vez, puede ser algo de todo el país, o ${rumbo > 0 ? 'que falte una región grande' : 'que una región grande mande mucho más'}: los mercados se jalan entre sí.${GRANDE}` : `Aquí ${alto.n} y ${bajo.n} van por caminos distintos. Cuando no se mueve igual en todas partes, hay que preguntar qué pasó en cada lugar antes de buscar una sola causa.`), m: { sube: 1, brilla: 1 } },
    { si: VIEJO && !TODAS, r: 3, l: 'Primero, pida <b class="rojo">datos nuevos</b>.', s: () => `Estos precios son del ${fecha(D.bloques.ciudades.hasta)}. Con ellos no conviene decidir a quién llamar.`, d: () => `Aquí diríamos a quién llamar primero. Pero estos precios son del ${fecha(D.bloques.ciudades.hasta)}, y ya pasó demasiado tiempo. Lo primero es conseguir el dato nuevo.`, m: { sube: 1, brilla: 0 } },
    { si: TODAS, r: 3, l: 'Primero, confirme <b class="rojo">el precio nuevo</b>.', s: 'Los precios que acaban de llegar cambiaron de golpe y nadie los ha confirmado. Hasta entonces no conviene decidir a quién llamar.', d: () => `Aquí diríamos a quién llamar primero. Pero los precios nuevos cambiaron de golpe y se están revisando. Lo primero es confirmarlos. Lo que se ve es del ${tramo(P[2], P[3])}.`, m: { sube: 1, brilla: 0 } },
    { si: !VIEJO && !TODAS, r: 3, l: LLAMA.length ? 'Llame primero donde más <b class="rojo">subió</b>.' : SUBEN.length ? 'Sube, pero con <b class="oro">pocos datos</b>: confirme antes.' : 'Hoy <b class="azul">ninguna</b> ciudad sube.', s: () => (LLAMA.length ? `${lista(LLAMA.map((c) => c.n))}. Pregunte cuánto entró esta semana y de dónde vino.${FLOJAS.length ? ` ${lista(FLOJAS.map((c) => c.n))} ${FLOJAS.length > 1 ? 'quedan' : 'queda'} fuera: ahí hay pocos precios.` : ''}` : SUBEN.length ? `Sube en ${lista(SUBEN.slice(0, 3).map((c) => c.n))}. Para decidir pedimos ${regla}.` : 'No hay a quién llamar con urgencia. Toca seguir mirando.'), d: () => (LLAMA.length ? `Para decidir a quién llamar hoy, empiece por los bloques más altos: ${lista(LLAMA.map((c) => c.n))}. La pregunta es simple: cuánto entró esta semana, de dónde vino y qué dejó de venir. Solo entran ciudades con ${regla}.` : SUBEN.length ? `El precio sube en ${letras(SUBEN.length)} ${SUBEN.length === 1 ? 'ciudad' : 'ciudades'}, pero con pocos datos en cada una. Antes de mover a alguien, pida el precio de esta semana y confirme.` : 'Hoy ninguna ciudad está subiendo. No hay a quién llamar con urgencia; lo que toca es seguir mirando.'), m: { sube: 1, brilla: 1 } },
  ],
  debajo: () => `Es una medición, no un modelo. En cada ciudad se compara la misma variedad en dos quincenas separadas por ocho semanas y se saca el promedio del cambio. Así, si un día llegó producto más fino, no parece que todo subió. ${LI !== null ? `Lima va con un punto blanco y la misma cuenta: ${signo(LI)} %.${PRE.hay && Math.abs(PRE.pct - LI) >= 10 ? ` En otros visores ${la} de Lima sale ${signo(PRE.pct)} %: ahí cada variedad pesa por lo que entra, y las que más se venden cambiaron ${Math.abs(PRE.pct) > Math.abs(LI) ? 'más' : 'menos'}. Las dos cifras son correctas; aquí se usa la que se puede comparar entre ciudades.` : ''}` : ''}`,
  sirve: 'Ver de un vistazo si un cambio es local o de todo el país, y a qué ciudad llamar primero.',
  variables: [[`Precio en ${n} ciudades`, 'contexto'], ['Variedades iguales', 'contexto'], ['Carreteras en común', 'probar'], ['Relieve', 'contexto']],
  fuente: () => `Precio mayorista ${de}: MIDAGRI, ${tramo(P[0], P[1])} contra ${tramo(P[2], P[3])}. Relieve: Mapzen (SRTM, GMTED y otras), altura agrandada.`,
  hace({ W, H, tel, mini }) {
    const t = terreno(); const { p, ciudades } = arma(); let gira = 0; let mira = null; let esc = 0; let tela = null; let clave = '';
    const camaraDe = () => camara(t, { W, H, yaw: (tel ? -14 : -38) + gira, pitch: tel ? 60 : 50, margen: tel ? [74, 10, 10, 10] : mini ? [34, 10, 6, 10] : [70, 20, 4, 20], hondo: 0.0004 }); let cam = camaraDe();
    /** El suelo ya armado se guarda como una foto: solo se vuelven a dibujar las torres. */
    const ponSuelo = (o, suelo) => {
      const k = `${gira}`;
      if (k !== clave || !tela) {
        clave = k;
        tela = fotoSuelo(o, suelo);
      }
      o.g.drawImage(tela, 0, 0, W, H);
    };
    const yo = {
      lienzo: true, corre: false, escena(i, s) { esc = s.r ?? 0; }, mueve(dx) { gira += dx * 0.25; cam = camaraDe(); yo.api.ensucia(); },
      toca(x, y) { let d = 26; let m = null; for (const c of ciudades) for (const z of [0, 0.5, 1]) { const q = cam.punto(c.p.x + G / 2, c.p.y + G / 2, c.p.z + Math.abs(c.s) * ALZA * z); const e = Math.hypot(q[0] - x, q[1] - y); if (e < d) { d = e; m = c; } } if (m !== mira) { mira = m; yo.api.ensucia(); } return m && `${m.n}: ${signo(m.s)} %, de S/ ${coma(m.a)} a S/ ${coma(m.b)} por kilo`; },
      dibuja(g, m) {
        fondoNoche(g, W, H);
        const foco = focoDe(esc);
        const o = { g, m, W, H, tel, cam, mira, foco, T: tel ? 12 : 13.5 };
        const { suelo, torres } = levanta(p, m, foco);
        if (m.arma > 0.999 && !mini) {
          ponSuelo(o, suelo);
          prismas(g, cam.punto, torres);
        } else prismas(g, cam.punto, [...suelo, ...torres]);
        if (mini || m.arma < 0.98) return;
        if (LI !== null && m.sube > 0.3) dibujaLima(o);
        dibujaRotulos(o, ciudades);
      },
    };
    return yo;
  },
};
