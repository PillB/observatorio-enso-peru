// 8. El punto de quiebre: un cerro hecho con semanas que ya pasaron. Enseña en qué situaciones el precio se disparó más veces.
import { CERRO as celda, D, HIS, HOY_T, TRES, VEA, La, cuando, fecha, feriadoT, lista, mesL, nom } from './datos.js';
import { prismas } from './prismas.js';
import { N, coma, entre, escribe, fondoNoche, mezcla, miles, signo } from './base.js';

const Q = HIS.malla ?? null; const XS = Q?.x ?? []; const ZS = Q?.z ?? []; const M = Q?.m ?? []; const NN = Q?.n ?? []; const US = Q?.usual ?? 0; const cerca = (L, v) => L.reduce((b, q, i) => (Math.abs(q - v) < Math.abs(L[b] - v) ? i : b), 0);
let MX = { v: -1 }; let MN = { v: 1e9 }; M.forEach((f, j) => f.forEach((v, i) => { if (v === null || NN[j][i] < 100) return; if (v > MX.v) MX = { i, j, v }; if (v < MN.v) MN = { i, j, v }; })); const TOPE = Math.max(US * 1.6, ...M.flat().filter((v) => v !== null)); const A = 42 / TOPE;
const YO = (Q?.hoy ?? []).find((h) => h.id === D.alimento.id); const AQUI = YO ? { ...celda(YO.x, YO.z), ...YO } : null; const ALTOS = (Q?.hoy ?? []).map((h) => ({ ...celda(h.x, h.z), ...h })).filter((h) => h.id !== D.alimento.id && h.v !== null && !h.fuera && h.v > Math.max(US, AQUI?.v ?? 0)).sort((a, b) => b.v - a.v).slice(0, 3);
const r0 = (v) => Math.abs(Math.round(v)); const lleg = (x) => (Math.abs(x) < 4 ? 'llega casi lo mismo' : `llega ${r0(x)} % ${x < 0 ? 'menos' : 'más'}`); const llegaHoy = (x) => (Math.abs(x) < 0.05 ? 'en estas cuatro semanas llega lo mismo que en las cuatro de antes' : `en estas cuatro semanas llega ${coma(Math.abs(x), 1).replace(',0', '')} % ${x < 0 ? 'menos' : 'más'} que en las cuatro de antes`); const preci = (z) => (Math.abs(z) < 4 ? 'cuesta casi lo de siempre' : `cuesta ${r0(z)} % ${z < 0 ? 'menos' : 'más'} que su promedio del año`); /** Si varias columnas pegadas empatan, se dice el tramo entero, no una sola. */
const tramo_ = (o) => { const v = new Set([`${o.i},${o.j}`]); const c = [[o.i, o.j]]; while (c.length) { const [i, j] = c.pop(); for (const [a, b] of [[i + 1, j], [i - 1, j], [i, j + 1], [i, j - 1]]) { const k = `${a},${b}`; if (!v.has(k) && M[b]?.[a] === o.v && NN[b][a] >= 100) { v.add(k); c.push([a, b]); } } } const q = [...v].map((k) => k.split(',').map(Number)); const I = q.map((x) => x[0]); const J = q.map((x) => x[1]); return [Math.min(...I), Math.max(...I), Math.min(...J), Math.max(...J)]; };
const sitR = (o) => { const [a, b, c, d] = tramo_(o); const une = (u, w, f) => { const p = [r0(u), r0(w)].sort((x, y) => x - y); return p[0] === p[1] || Math.sign(u) !== Math.sign(w) || p[0] < 4 ? f : `${p[0]} a ${p[1]} % ${u < 0 ? 'menos' : 'más'}`; }; const z = une(ZS[c], ZS[d], null); const x = une(XS[a], XS[b], null); return `${z ? `cuesta ${z} que su promedio del año` : preci(ZS[o.j])} y ${x ? `llega ${x}` : lleg(XS[o.i])}`; };
const sit = (i, j) => `${preci(ZS[j])} y ${lleg(XS[i])}`;
/** Cada cuánto va una raya de altura. */
const PASO = TOPE > 60 ? 25 : TOPE > 30 ? 15 : 10;
/** De amarillo a rojo sobre lo usual; de azul a gris por debajo. */
const colorUsual = (v) => {
  if (v > US) {
    const t = entre((v - US) / (TOPE - US || 1), 0, 1);
    return [mezcla(255, 236, t), mezcla(176, 70, t), mezcla(96, 64, t)];
  }
  const t = 1 - v / (US || 1);
  return [mezcla(122, 90, t), mezcla(150, 116, t), mezcla(178, 148, t)];
};
/** El color de una columna: dorado al empezar y, con el nivel puesto, según pase o no de lo usual. */
const colorDe = (v, plano) => {
  const c = colorUsual(v);
  return [255, 196, 77].map((b, k) => mezcla(b * (0.55 + 0.45 * v / TOPE), c[k], plano));
};
export default {
  id: 'quiebre', n: 8, nombre: 'El punto de quiebre', dato: 'pasado', dura: 1300, entra: { sube: 0 }, usa: ['precio', 'llegadas'], precio: [], listo: !!Q && MX.v > 0,
  pregunta: '¿En qué situaciones el precio se disparó más veces?',
  escenas: [
    { l: 'Cada columna es algo que <b class="oro">ya pasó</b>.', s: 'A la izquierda llegaba menos; a la derecha, más. Al fondo estaba barato; adelante, caro. El alto: cuántas veces terminó en alza fuerte.', d: () => `Este cerro no es un pronóstico: es el promedio de ${miles(Q.casos)} semanas de precios desde ${Q.de.slice(0, 4)}. Cada columna junta las semanas parecidas. Hacia la izquierda, semanas en que llegaba menos comida. Hacia el fondo, semanas en que estaba barata para su año. El alto dice cuántas de cada cien terminaron con el precio más de diez por ciento arriba, cuatro semanas después.`, m: { sube: 1, plano: 0, alto: 0, aqui: 0, yaw: -34, pitch: 27 } },
    { l: `Lo usual es <b class="oro">${US}</b> de cada 100.`, s: () => 'El nivel punteado. Lo que pasa de ahí, en rojo, son situaciones donde se disparó más que lo usual.', d: () => `En una semana cualquiera, ${US} de cada cien terminaron en un alza fuerte. Ese es el nivel punteado. Todo lo que sale por encima es una situación que merece una segunda mirada.`, m: { sube: 1, plano: 1, alto: 0, aqui: 0 } },
    { l: `Donde más se disparó: <b class="rojo">${MX.v}</b> de cada 100.`, s: () => `Cuatro semanas después, cuando ${sitR(MX)}. Lo que menos: ${MN.v}, cuando ${sitR(MN)}.`, d: () => `La parte más alta del cerro: ${MX.v} de cada cien, cuando ${sitR(MX)}. La más baja: ${MN.v}, cuando ${sitR(MN)}. ${ZS[MX.j] < -8 ? 'Un alza fuerte vino más veces después de un precio barato. Por eso conviene mirar lo barato, no solo lo caro.' : 'Ahí es donde conviene vigilar cada semana.'} Van juntas: es una asociación, no una causa.`, m: { sube: 1, plano: 1, alto: 1, aqui: 0, yaw: -28, pitch: 26 } },
    { si: !!AQUI, precio: ['lima', 'otros'], l: () => (AQUI.v === null || AQUI.fuera ? `Hoy ${La.replace(/^./, (c) => c.toLowerCase())} está <b class="azul">fuera del mapa</b>.` : `Hoy ${La.replace(/^./, (c) => c.toLowerCase())} está <b class="azul">aquí</b>.`), s: () => `${preci(AQUI.z).replace(/^./, (c) => c.toUpperCase())} y ${llegaHoy(AQUI.x)}. ${AQUI.v === null || AQUI.fuera ? 'Muy pocas veces pasó algo así: no alcanza para contar.' : `Con precio y llegada parecidos, ${AQUI.v} de cada 100 terminaron más de 10 % arriba, cuatro semanas después; ${AQUI.v === US ? 'justo lo usual' : Math.abs(AQUI.v - US) <= 3 ? `casi lo usual, ${US}` : `lo usual es ${US}`}.`}${VEA || (ALTOS.length ? ` Más arriba hoy: ${lista(ALTOS.map((x) => `${x.n} (${x.v})`))}.` : '')}`, d: () => `¿Y hoy? ${La} ${preci(AQUI.z)}, y ${llegaHoy(AQUI.x)}.${feriadoT()} ${AQUI.v === null || AQUI.fuera ? 'Casi nunca estuvo así, y con tan pocas veces no vamos a dar un número.' : `Otras veces, con precio y llegada parecidos, ${AQUI.v} de cada cien terminaron más de diez por ciento arriba, cuatro semanas después; lo usual es ${US}.`}${ALTOS.length ? ` Más arriba que ${La.replace(/^./, (c) => c.toLowerCase())} están hoy ${lista(ALTOS.map((x) => x.n))}. Es una cuenta de otras veces; la lista que pasó la prueba es otra.` : ''} Es lo que pasó otras veces, no un pronóstico.`, m: { sube: 1, plano: 1, alto: 0, aqui: 1, yaw: -28, pitch: 30 } },
  ],
  debajo: () => `Se toman todas las semanas de ${Q?.alimentos ?? (Q?.hoy ?? []).length + (Q?.fuera ?? []).length} alimentos en Lima desde ${mesL(Q.de)}: ${miles(Q.casos)} casos. Cada columna es un promedio suavizado: pesan más las semanas más parecidas, y dice cuántas de cada 100 terminaron, cuatro semanas después, con el precio más de 10 % arriba. Donde hubo muy pocas no hay columna. El precio se compara con su promedio del año contando igual cada variedad. ${TRES || 'No es un pronóstico.'}`,
  sirve: 'Ver qué combinación de precio y llegadas merece atención, y qué alimentos están hoy ahí.',
  variables: [['Precio contra su promedio del año', 'explica'], ['Cambio de lo que llega', 'probar'], ['Las dos a la vez', 'probar']],
  fuente: () => `MIDAGRI, SIEA: precio mayorista y toneladas de Lima, hasta el ${fecha(cuando(['precio', 'llegadas']))}. Promedio propio de semanas pasadas.`,
  hace({ W, H, tel, mini }) {
    let gira = 0; let mano = null; const n = XS.length; const r = ZS.length; const LX = 117 / n; const LY = 92 / r; const X0 = -58.5; const Y0 = -46; let esc = 0;
    const proy = (m) => { const a = ((m.yaw + gira + (tel ? 6 : 0)) * Math.PI) / 180; const p = ((m.pitch + (tel ? 12 : 0)) * Math.PI) / 180; const k = mini ? Math.min(W / 185, H / 125) : tel ? W / 172 : Math.min(W / 190, H / 128); const ox = W * (tel ? 0.515 : 0.53); const oy = H * (mini ? 0.72 : tel ? 0.64 : 0.66); return (x, y, z) => { const u = x * Math.cos(a) - y * Math.sin(a); const v = x * Math.sin(a) + y * Math.cos(a); return [ox + u * k, oy + v * Math.sin(p) * k - z * Math.cos(p) * k, v]; }; };
    const ALTO = tel ? A * 1.75 : A; // en el teléfono la loma crece para arriba, que es donde hay lugar
    const sx = (i) => X0 + i * LX; const sy = (j) => Y0 + j * LY; const al = (i, j) => (M[j][i] ?? 0) * ALTO;
    const x1 = X0 + n * LX;
    const y1 = Y0 + r * LY;
    const hz = US * ALTO;
    const L = tel ? 11.5 : 13;
    /** El centro de una columna, a la altura z. */
    const centro = (P, o, z) => P(sx(o.i) + LX / 2, sy(o.j) + LY / 2, z);
    const linea = (g, P, a, b, c, w = 1, dash = []) => {
      const p = P(...a);
      const q = P(...b);
      g.strokeStyle = c;
      g.lineWidth = w;
      g.setLineDash(dash);
      g.beginPath();
      g.moveTo(p[0], p[1]);
      g.lineTo(q[0], q[1]);
      g.stroke();
      g.setLineDash([]);
    };
    /** La columna que se señala: la que tocó quien mira, la más alta o la de hoy. */
    const enfoque = (m) => {
      if (mano) return { i: mano[0], j: mano[1] };
      if (m.alto > 0.5) return MX;
      return m.aqui > 0.5 && AQUI && AQUI.v !== null && !AQUI.fuera ? AQUI : null;
    };
    const dibujaSuelo = (g, P) => {
      g.fillStyle = 'rgba(124,196,255,0.07)';
      g.beginPath();
      [[X0, Y0], [x1, Y0], [x1, y1], [X0, y1]].forEach(([x, y], i) => {
        const q = P(x, y, 0);
        if (i) g.lineTo(q[0], q[1]);
        else g.moveTo(q[0], q[1]);
      });
      g.fill();
    };
    const dibujaRejilla = (g, P) => {
      for (let v = PASO; v <= TOPE; v += PASO) linea(g, P, [X0, Y0, v * ALTO], [x1, Y0, v * ALTO], 'rgba(142,162,181,0.28)');
    };
    const columna = (i, j, m, foco) => {
      const v = M[j][i];
      const o = entre(m.sube * 2.4 - (i / n + j / r) * 0.75, 0, 1);
      const esta = foco && foco.i === i && foco.j === j;
      return {
        x0: sx(i) + 0.7,
        x1: sx(i) + LX - 0.7,
        y0: sy(j) + 0.5,
        y1: sy(j) + LY - 0.5,
        z0: 0,
        z1: Math.max(0.5, v * ALTO * o),
        color: esta ? [255, 255, 255] : colorDe(v, m.plano),
        borde: esta ? '#ffffff' : null,
        grueso: 2,
      };
    };
    const dibujaColumnas = (g, P, m, foco) => {
      const cajas = [];
      for (let j = 0; j < r; j++) {
        for (let i = 0; i < n; i++) if (M[j][i] !== null) cajas.push(columna(i, j, m, foco));
      }
      prismas(g, P, cajas);
    };
    /** ¿La columna de hoy queda encima del rótulo de lo usual, que va en s? */
    const tapaUsual = (P, m, s) => {
      const k = AQUI ? centro(P, AQUI, 0) : [-999, -999];
      return m.aqui > 0.5 && Math.abs(k[0] - s[0] - 40) < 110 && Math.abs(k[1] - s[1]) < 24;
    };
    /** Escribe lo usual en la esquina libre. Devuelve dónde quedó, para no pisarlo. */
    const rotuloUsual = (g, P, m, q) => {
      const s = P(q[0][0], q[0][1], hz);
      const tapa = tapaUsual(P, m, s);
      const e = tapa ? P(q[2][0], q[2][1], hz) : s;
      escribe(g, `usual: ${US} de 100`, tapa ? e[0] - 4 : e[0] + 4, e[1] - 9, { tam: tel ? 12 : 14, peso: 700, ancla: tapa ? 'right' : 'left' });
      return [tapa ? e[0] - 50 : e[0] + 50, e[1] - 9];
    };
    /** El nivel punteado. Devuelve dónde quedó su rótulo, si lo lleva. */
    const dibujaNivelUsual = (g, P, m) => {
      g.globalAlpha = m.plano;
      const q = [[X0 - 2, y1 + 2], [x1 + 2, y1 + 2], [x1 + 2, Y0 - 2], [X0 - 2, Y0 - 2]];
      q.forEach((a, i) => linea(g, P, [...a, hz], [...q[(i + 1) % 4], hz], i === 2 ? 'rgba(255,255,255,0.35)' : '#f3f7fb', 1.6, [6, 5]));
      const conRotulo = !mini && !(tel && m.aqui > 0.5);
      const usualEn = conRotulo ? rotuloUsual(g, P, m, q) : null;
      g.globalAlpha = 1;
      return usualEn;
    };
    const rotulosAltura = (g, P) => {
      for (let v = PASO; v <= TOPE; v += PASO) {
        const q = P(X0, Y0, v * ALTO);
        escribe(g, tel ? String(v) : `${v} de 100`, Math.max(q[0] - 6, tel ? 16 : 52), q[1] + 4, { tam: tel ? 10.5 : 12, peso: 500, color: N.suave, ancla: 'right' });
      }
    };
    const rotuloEje = (g, P, x, y, t, an, c = N.suave, dy = 12) => {
      const q = P(x, y, 0);
      const izq = tel ? 48 : 128;
      escribe(g, t, entre(q[0], an === 'right' ? izq : 6, W - 6), q[1] + dy, { tam: L, peso: 600, ancla: an, color: c });
    };
    // ejes con palabras: qué es izquierda y derecha, fondo y frente
    const rotulosLlegadas = (g, P) => {
      for (const v of [XS[0], 0, XS.at(-1)]) {
        const i = cerca(XS, v);
        rotuloEje(g, P, sx(i) + LX / 2, y1 + 5, `${signo(Math.round(XS[i]))} %`, 'center');
      }
      const q = P(0, y1 + (tel ? 16 : 13), 0);
      const t = tel ? '← llega menos · llega más →' : '← llega menos     cuánto cambió lo que llega     llega más →';
      escribe(g, t, q[0], q[1] + (tel ? 44 : 24), { tam: L + 0.5, peso: 600, ancla: 'center' });
    };
    const rotulosPrecio = (g, P) => {
      rotuloEje(g, P, X0 - 3, Y0 + LY, tel ? 'barato' : 'barato para su año', 'right', '#f3f7fb', 4);
      rotuloEje(g, P, X0 - 3, y1 - LY, tel ? 'caro' : 'caro para su año', 'right', '#f3f7fb', 4);
    };
    /** ALTO qué altura va el rótulo de la columna señalada, cuya punta está en q. */
    const sobreFoco = (q) => Math.max(q[1] - (tel ? 60 : 74), 46);
    const puntosAltos = (g, P) => {
      for (const h of ALTOS) {
        const q = centro(P, h, h.v * ALTO);
        g.fillStyle = N.oro;
        g.beginPath();
        g.arc(q[0], q[1] - 5, 4, 0, 7);
        g.fill();
      }
    };
    /** Lo que ya está escrito cerca de las columnas: el nivel usual y las líneas de la columna señalada. */
    const sitiosOcupados = (P, foco, usualEn) => {
      const pu = usualEn ? [usualEn] : [];
      if (!foco) return pu;
      const q = centro(P, foco, M[foco.j][foco.i] * ALTO);
      const y = sobreFoco(q);
      const x = entre(q[0], 90, W - 90);
      pu.push([x, y - 22], [x, y - 8], [x, y + 6]);
      return pu;
    };
    /** Los nombres de los otros alimentos más arriba hoy: cada uno sube hasta encontrar lugar. */
    const rotulosAltos = (g, P, pu) => {
      for (const h of ALTOS) {
        const q = centro(P, h, h.v * ALTO);
        let y = q[1] - 20;
        while (pu.some((b) => Math.abs(b[1] - y) < 17 && Math.abs(b[0] - q[0]) < 125)) y -= 18;
        pu.push([q[0], y]);
        g.strokeStyle = 'rgba(255,196,77,0.7)';
        g.lineWidth = 1;
        g.beginPath();
        g.moveTo(q[0], q[1] - 8);
        g.lineTo(q[0], y + 4);
        g.stroke();
        const estilo = { borde: 7, tinta: 'rgba(5,14,24,0.96)', tam: L + 1, peso: 700, ancla: 'center', color: N.oro };
        escribe(g, `${h.n} ${h.v}`, entre(q[0], 44, W - 50), y, estilo);
      }
    };
    /** Hoy, cuando cae donde casi nunca pasó: un punto en el suelo, sin número. */
    const dibujaHoySinCuenta = (g, P) => {
      const q = centro(P, AQUI, 0);
      g.fillStyle = N.azul;
      g.beginPath();
      g.arc(q[0], q[1], 6, 0, 7);
      g.fill();
      g.strokeStyle = '#fff';
      g.lineWidth = 1.5;
      g.stroke();
      escribe(g, `${nom}, ${HOY_T}`, q[0], q[1] - 14, { tam: L + 2, peso: 800, ancla: 'center' });
    };
    const dibujaHoy = (g, P, foco, usualEn) => {
      puntosAltos(g, P);
      if (!tel) rotulosAltos(g, P, sitiosOcupados(P, foco, usualEn));
      if (AQUI && (AQUI.v === null || AQUI.fuera)) dibujaHoySinCuenta(g, P);
    };
    const rotuloFoco = (g, P, m, foco) => {
      const v = M[foco.j][foco.i];
      const q = centro(P, foco, v * ALTO);
      const lado = tel ? 122 : 130;
      const bx = entre(q[0], lado, W - lado);
      const by = sobreFoco(q);
      g.strokeStyle = '#fff';
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(q[0], q[1] - 2);
      g.lineTo(bx, by + 10);
      g.stroke();
      escribe(g, `${v} de 100`, bx, by - 14, { tam: tel ? 23 : 30, peso: 800, ancla: 'center' });
      const pie = mano || m.alto > 0.5 ? 'en alza fuerte, 4 semanas después' : `${nom}, ${HOY_T}`;
      escribe(g, pie, bx, by + 4, { tam: L, peso: 600, ancla: 'center', color: N.suave });
    };
    const yo = {
      lienzo: true, corre: false, escena(i) { esc = i; gira = 0; mano = null; }, mueve(dx) { gira = entre(gira + dx * 0.25, -50, 50); yo.api.ensucia(); },
      toca(x, y) { const P = proy(yo.api.ahora); let m = null; let d = 22; for (let j = 0; j < r; j++) for (let i = 0; i < n; i++) { if (M[j][i] === null) continue; const q = P(sx(i) + LX / 2, sy(j) + LY / 2, al(i, j)); const e = Math.hypot(q[0] - x, q[1] - y); if (e < d) { d = e; m = [i, j]; } } if (String(m) !== String(mano)) { mano = m; yo.api.ensucia(); } return m ? `Cuando ${sit(m[0], m[1])}: ${M[m[1]][m[0]]} de cada 100 terminaron en alza fuerte` : null; },
      dibuja(g, m) {
        fondoNoche(g, W, H);
        const P = proy(m);
        const foco = enfoque(m);
        dibujaSuelo(g, P);
        dibujaRejilla(g, P);
        dibujaColumnas(g, P, m, foco);
        const usualEn = m.plano > 0.02 ? dibujaNivelUsual(g, P, m) : null;
        if (mini) return;
        rotulosAltura(g, P);
        rotulosLlegadas(g, P);
        rotulosPrecio(g, P);
        if (m.aqui > 0.5 && !mano) dibujaHoy(g, P, foco, usualEn);
        if (foco) rotuloFoco(g, P, m, foco);
        void esc;
      },
    }; return yo;
  },
};
