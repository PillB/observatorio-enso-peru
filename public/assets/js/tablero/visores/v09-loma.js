// 9. La loma del cultivo: cada cultivo tiene una loma de temperatura donde rinde; el clima del mes empuja a unos fuera y a otros los deja arriba.
import { LIMITES, ID, letras, lista, mesL } from './datos.js';
import { ca, li, poli, pu, tx } from './svg.js';
import { coma, entre, mezcla } from './base.js';

// lim: fuera de ahí no rinde · bien: donde mejor rinde · normal y hoy: temperatura medida en la zona. Si falta un límite, la loma se abre y no se marca.
const AB = 7; const sin = (x) => x === null || x === undefined; const K = { 'promedio del día': 'promedio', 'máxima del día': 'máxima', 'mínima de la noche': 'mínima de noche' };
/** Otro límite del mismo cultivo: pasado o no con t grados de más. */
const pasa_ = (o, t) => (!sin(o.lim[1]) && o.hoy + t > o.lim[1]) || (!sin(o.lim[0]) && o.hoy + t < o.lim[0]); const rot = (o) => { const alto = !sin(o.lim[1]) && o.hoy > o.lim[1]; return { g: coma(alto ? o.lim[1] : o.lim[0], 0), dim: { 'mínima de la noche': 'la noche', 'máxima del día': 'el día', 'promedio del día': 'el promedio' }[o.var] ?? o.var }; };
const DIA = { máxima: 'bien de día', promedio: 'bien en promedio', 'mínima de noche': 'bien de noche' };
/** Falta uno de los dos bordes de lo cómodo. */
const sinBien = (c) => sin(c.bien[0]) || sin(c.bien[1]);
/** Los pies de la loma: el límite publicado o, si falta, un borde abierto. */
const pies = (c) => {
  const [b0, b1] = c.bien;
  const [l0, l1] = c.lim;
  const sb = sinBien(c);
  const a = sin(l0) ? (sb ? c.normal : b0) - AB : l0;
  const d = sin(l1) ? (sb ? c.normal : b1) + AB : l1;
  return [a, d];
};
/** Cuánto le aprieta la temperatura del mes: 3 es fuera de la loma. */
const cuantoAprieta = (c, [a, d]) => {
  const [b0, b1] = c.bien;
  if ((c.hoy < a && !sin(c.lim[0])) || (c.hoy > d && !sin(c.lim[1]))) return 3; // solo un límite publicado se puede pasar
  if (sinBien(c)) return 0.5;
  return c.hoy > b1 || c.hoy < b0 ? 1 + Math.abs(c.hoy - entre(c.hoy, b0, b1)) / AB : 0;
};
const otroPasado = (c) => (c.otros ?? []).filter((o) => pasa_(o, 0)).sort((x, y) => x.despues - y.despues)[0] ?? null;
const TODOS = (LIMITES?.cultivos ?? []).filter((c) => !sin(c.hoy) && !sin(c.normal)).map((c) => {
  const sb = sinBien(c);
  const lim = pies(c);
  const [a, d] = lim;
  const ojo = otroPasado(c);
  return {
    n: c.n,
    ojo,
    de: c.de ?? null,
    zona: c.punto,
    que: K[c.var] ?? c.var,
    lim,
    ve: [!sin(c.lim[0]), !sin(c.lim[1])],
    bien: sb ? [a + (d - a) * 0.42, a + (d - a) * 0.66] : [c.bien[0], c.bien[1]],
    sb,
    normal: c.normal,
    hoy: c.hoy,
    aprieta: cuantoAprieta(c, lim) + (ojo ? 0.5 : 0),
    suyo: c.suyo || c.id === ID,
  };
}); const ord = [...TODOS].sort((a, b) => b.aprieta - a.aprieta); const L = (ord.length <= 4 ? ord : (() => { const r = ord.slice(2); const o = r.find((c) => c.ojo) ?? r.at(-2); return [ord[0], ord[1], o, r.filter((c) => c !== o).at(-1)]; })()); const su = ord.find((c) => c.suyo); if (su && !L.includes(su)) L[1] = su;
const X0 = Math.floor(Math.min(8, ...L.map((c) => c.lim[0])) - 2); const X1 = Math.ceil(Math.max(30, ...L.map((c) => Math.max(c.lim[1], c.hoy + 3))) + 2);
const rinde = (t, c) => { const [a, d] = c.lim; const [b, e] = c.bien; if (t < a || t > d) return 0; if (t >= b && t <= e) return 1; const u = t < b ? (t - a) / (b - a || 1) : (d - t) / (d - e || 1); return 0.5 - 0.5 * Math.cos(Math.PI * u); };
const COL = { rojo: ['d-rojo', 'r-rojo', 'l-rojo', 'c-rojo'], oro: ['d-oro', 'r-oro', 'l-oro', 'c-oro'], verde: ['d-verde', 'r-verde', 'l-verde', 'c-verde'] };
/** Por qué le aprieta: el otro límite que pasó o, si no hay, lo cómodo. */
const porQueAprieta = (c) => {
  if (!(c.ojo && c.ojo.hoy > c.ojo.lim[1])) return 'Pasó lo cómodo';
  return `Pasa los ${rot(c.ojo).g}°${c.ojo.efecto ? `: ${c.ojo.efecto.replace(/^.* y /, '')}` : ' de otro límite'}`;
};
const holgura = (c, t) => (c.ve[1] && c.lim[1] - t < 3 ? `Le quedan ${coma(c.lim[1] - t, 1)} °C` : 'Donde mejor rinde');
/** Cómo está el cultivo con t grados: color, palabra y explicación. */
const esta = (c, t) => {
  if (c.ve[1] && t > c.lim[1]) return ['rojo', 'Fuera', 'Más calor del que aguanta'];
  if (c.ve[0] && t < c.lim[0]) return ['rojo', 'Fuera', 'Más frío del que aguanta'];
  if (c.sb) return ['verde', 'Dentro', 'Dentro de lo que aguanta'];
  if (t > c.bien[1]) return ['oro', 'Le aprieta', porQueAprieta(c)];
  if (t < c.bien[0]) return ['oro', 'Le falta calor', 'Por debajo de lo cómodo'];
  if (c.ojo) return ['oro', `Ojo: ${rot(c.ojo).dim}`, `Pasa los ${rot(c.ojo).g}°${c.ojo.etapa ? ` de ${c.ojo.etapa}` : ''}`];
  return ['verde', 'En su punto', holgura(c, t)];
};
/** Lo mismo, pero con el supuesto puesto: si se pasa por menos de dos décimas, queda en su límite. */
const estaEn = (c, t, mas) => {
  const e = esta(c, t);
  const justo = mas && e[0] === 'rojo' && Math.max(t - (c.lim[1] ?? 1e9), (c.lim[0] ?? -1e9) - t) < 0.2;
  return justo ? ['oro', 'En su límite', 'Justo donde deja de rendir'] : e;
};
const G = (c) => c.hoy - c.normal; const MAYOR = [...L].sort((a, b) => Math.abs(G(b)) - Math.abs(G(a)))[0]; const g0 = (LIMITES?.zonas ?? []).filter((z) => L.some((c) => c.zona === z.punto)).map((z) => z.exceso).sort((a, b) => Math.abs(b) - Math.abs(a))[0] ?? (MAYOR ? G(MAYOR) : 0); const sig = g0 < 0 ? -1 : 1; const MAS = 3 * sig; const ZON = (LIMITES?.zonas ?? []).filter((z) => L.some((c) => c.zona === z.punto)); const conZ = ZON.length > 0 && ZON.length === new Set(L.map((c) => c.zona)).size; /* la misma medida en todas las zonas: el promedio del día */
const zonas = (conZ ? ZON.map((z) => [z.punto, z.exceso]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])) : [...new Map(L.map((c) => [c.zona, c])).values()].map((c) => [c.zona, G(c)])).map(([z, e]) => `${z.toLowerCase()}, ${coma(Math.abs(e), 1)} °C ${e < 0 ? 'menos' : 'más'}`);
const por = (t) => { const r = { rojo: [], oro: [], verde: [], ojo: [] }; for (const c of L) { const q = esta(c, c.hoy + t); r[q[0] === 'oro' && q[1].startsWith('Ojo') ? 'ojo' : q[0]].push(c.n.toLowerCase()); } return r; }; const HOY = por(0); const SI = por(MAS); const caen = SI.rojo.filter((n) => !HOY.rojo.includes(n)); const v = (l, a, b) => (l.length > 1 ? b : a); /* se pasa por menos de dos décimas: queda en el límite */ const JUS = caen.filter((n) => { const c = L.find((x) => x.n.toLowerCase() === n); const t = c.hoy + MAS; return Math.max(t - (c.lim[1] ?? 1e9), (c.lim[0] ?? -1e9) - t) < 0.2; }); const FUE = caen.filter((n) => !JUS.includes(n));
const M = LIMITES?.mes ? mesL(LIMITES.mes) : ''; const parte0 = [HOY.rojo.length && `Fuera: ${lista(HOY.rojo)}`, HOY.oro.length && `a ${lista(HOY.oro)} le${v(HOY.oro, '', 's')} aprieta`, HOY.verde.length && `bien: ${lista(HOY.verde)}`, ...L.filter((c) => HOY.ojo.includes(c.n.toLowerCase())).map((c) => `${c.n.toLowerCase()}: ${DIA[c.que] ?? 'bien'}, pero ${rot(c.ojo).dim} ya pasa su límite${c.ojo.etapa ? ` de ${c.ojo.etapa}` : ''}`)].filter(Boolean).join('; '); const RAIZ = L.filter((c) => c.ojo && HOY.oro.includes(c.n.toLowerCase())).map((c) => c.ojo.efecto && c.ojo.var === 'mínima de la noche' ? `${c.n}: de noche pasa de ${rot(c.ojo).g} °C. Un estudio dice que ahí da ${c.ojo.efecto}; otro pone el límite en ${coma(c.lim[1], 0)}.` : `${c.n} pasó uno de sus límites, el de ${rot(c.ojo).g} °C${c.ojo.etapa ? ` para ${c.ojo.etapa}` : ''}; el otro, no: es de ${coma(c.ojo.hoy > (c.ojo.lim[1] ?? 1e9) ? c.lim[1] : c.lim[0], 0)}.`).join(' '); const MAL_ = HOY.rojo.length + HOY.oro.length + HOY.ojo.length;
/** Quién publicó cada límite que se dibuja. */
const DE = (() => { const m = new Map(); for (const c of L) { if (c.de) m.set(c.de, [...(m.get(c.de) ?? []), c.n.toLowerCase()]); if (c.ojo?.de && c.ojo.de !== c.de) m.set(c.ojo.de, [...(m.get(c.ojo.de) ?? []), `${c.n.toLowerCase()} (${rot(c.ojo).dim})`]); } return [...m]; })(); const PERU = /SENAMHI|SENASA|INIA|Perú/; const deT = DE.map(([k, v]) => `${lista(v)}, ${k}`).join('; '); const P0 = parte0.replace(/^./, (c) => c.toUpperCase());
export default {
  id: 'loma', n: 9, nombre: 'La loma del cultivo', dato: 'medido', dura: 1700, usa: ['limites'], listo: L.length > 1,
  pregunta: '¿A qué cultivo le hace daño esta temperatura, y a cuál no?',
  escenas: [
    { l: 'Cada cultivo tiene su <b class="verde">loma</b>.', s: 'Arriba rinde bien. A los lados, hace mucho frío o mucho calor para él.', d: 'Piense en una loma. Arriba, el cultivo rinde bien. Si hace más frío o más calor de lo que aguanta, se va cayendo por un lado. Cada cultivo tiene la suya. Los límites no son nuestros: vienen de estudios ya publicados, algunos de otros países.', m: { t: 0, marca: 0 } },
    { l: Math.abs(g0) < 0.5 ? `En ${M} hizo <b class="oro">lo normal</b>.` : `En ${M} hizo <b class="${sig > 0 ? 'rojo' : 'azul'}">${coma(Math.abs(g0), 1)} °C</b> ${sig > 0 ? 'más' : 'menos'}.`, s: () => `${zonas.join('. ').replace(/(^|\. )([a-z])/g, (_, p, c) => p + c.toUpperCase())}${conZ ? ', en el promedio del día' : ''}. La pelota es la temperatura medida.`, d: () => `Ahora mire la pelota: es la temperatura que se midió en ${M}. ${Math.abs(g0) < 0.5 ? 'Fue un mes casi normal, y las pelotas casi no se mueven.' : `Comparado con lo normal de ese mes: ${zonas.join('; ')}. Eso empuja las pelotas hacia ${sig > 0 ? 'la derecha, el lado del calor' : 'la izquierda, el lado del frío'}.`}`, m: { t: 1, marca: 0 } },
    { l: MAL_ && HOY.verde.length ? `El mismo clima <b class="rojo">aprieta</b> a unos y a otros no.` : HOY.verde.length ? 'Los cultivos que miramos están <b class="verde">en su punto</b>.' : 'A todos los que miramos <b class="rojo">les aprieta</b>.', s: () => `${P0}.`, d: () => `${P0}. ${RAIZ}${RAIZ ? ' ' : ''}${L.some((c) => HOY.ojo.includes(c.n.toLowerCase()) && c.ojo.despues) ? `${L.filter((c) => HOY.ojo.includes(c.n.toLowerCase()) && c.ojo.despues).map((c) => `El ${c.n.toLowerCase()}`).join(' y ')} todavía no entra en esa etapa: es un aviso. ` : ''}${HOY.verde.length && MAL_ ? 'No hay un solo clima malo para todo.' : 'Hay que mirar cultivo por cultivo.'} Esto dice si la temperatura está dentro de lo que aguanta la planta; no dice cuántas toneladas se pierden.`, m: { t: 1, marca: 1 } },
    { marca: 'supuesto', l: `¿Y si ${MAS > 0 ? 'sube' : 'baja'} <b class="oro">${Math.abs(MAS)} °C</b> más?`, s: () => `Supuesto: ${caen.length ? `${FUE.length ? `${lista(FUE)} se ${v(FUE, 'saldría', 'saldrían')}${JUS.length ? ', y ' : ''}` : ''}${JUS.length ? `${lista(JUS)} ${v(JUS, 'quedaría', 'quedarían')} justo en su límite` : ''}.` : 'ninguno más se saldría.'}${SI.verde.length ? ` ${v(SI.verde, 'Aguanta', 'Aguantan')} ${lista(SI.verde)}.` : ''}`, d: () => `Hagamos la pregunta que sigue. Si la temperatura ${MAS > 0 ? 'sube' : 'baja'} ${letras(Math.abs(MAS))} grados más, ${caen.length ? `${FUE.length ? `${lista(FUE)} se ${v(FUE, 'saldría', 'saldrían')} de su loma${JUS.length ? ', y ' : ''}` : ''}${JUS.length ? `${lista(JUS)} ${v(JUS, 'quedaría', 'quedarían')} justo en su límite` : ''}` : 'ninguno más se saldría de su loma'}${SI.verde.length ? `, y ${v(SI.verde, 'aguanta', 'aguantan')} ${lista(SI.verde)}` : ''}. Es un supuesto, no un pronóstico del clima. Sirve para saber a quién preguntar primero, no para decidir solo con esto qué sembrar.`, m: { t: 1, mas: MAS, marca: 1 } },
  ],
  debajo: () => `${DE.length ? `De dónde sale cada límite: ${deT}. ${DE.some(([k]) => !PERU.test(k)) ? 'Los de otros países sirven de guía: aquí la planta puede aguantar algo distinto. ' : ''}` : ''}Si un cultivo tiene varios límites, se dibuja el más completo, o el más ancho si dos estudios no coinciden, y se avisa si pasó otro. «Fuera» se dice solo cuando pasó todos. La temperatura es la medida en la zona ese mes. La loma une los límites con lo cómodo: la forma es una ayuda para mirar, no un cálculo de toneladas. Solo entran cultivos cuyo límite no se pasa en un año normal de esa zona.`,
  sirve: 'Explicar por qué a un alimento le afecta el clima y a otro no.',
  variables: [['Temperatura medida', 'contexto'], ['Límites del cultivo', 'contexto'], ['Temperatura normal', 'contexto'], ['Efecto en la cosecha', 'probar'], ['Efecto en el precio', 'probar']],
  fuente: () => `Temperatura: estaciones del SENAMHI, ${M}, contra lo normal del mes. ${DE.length ? `Límites: ${deT}.` : ''}`,
  hace({ W, H, tel, mini }) {
    const cw = W / 2;
    const ch = H / Math.ceil(L.length / 2);
    /** El sitio del cultivo número i: su esquina, el suelo de la loma y las dos escalas. */
    const sitio = (i) => {
      const x0 = (i % 2) * cw;
      const y0 = Math.floor(i / 2) * ch;
      const pad = mini ? 8 : tel ? 8 : 20;
      const base = y0 + ch - (mini ? 12 : tel ? 44 : 40);
      const alto = ch - (mini ? 34 : tel ? 136 : 142);
      const X = (t) => x0 + pad + ((t - X0) / (X1 - X0)) * (cw - 2 * pad);
      const Y = (r) => base - r * alto;
      return { x0, y0, pad, base, X, Y };
    };
    /** Los puntos de la curva: x, y y la temperatura de cada uno. */
    const perfil = (c, { X, Y }) => {
      const p = [];
      const np = 90;
      for (let k = 0; k <= np; k++) {
        const q = mezcla(c.lim[0], c.lim[1], k / np);
        p.push([X(q), Y(rinde(q, c)), q]);
      }
      return p;
    };
    const rotuloRindeBien = (c, { Y }, p) => {
      if (mini || tel || c.sb) return '';
      const arriba = p.filter((q) => q[2] >= c.bien[0] && q[2] <= c.bien[1]);
      const cabe = arriba.length > 1 && arriba.at(-1)[0] - arriba[0][0] > 62;
      return cabe ? tx((arriba[0][0] + arriba.at(-1)[0]) / 2, Y(1) + 20, 'rinde bien', { s: 11.5, p: 600, a: 'middle', c: 'd-verde' }) : '';
    };
    const dibujaLoma = (c, s) => {
      const { X, base } = s;
      const p = perfil(c, s);
      const relleno = `<path class="c-verde" d="${poli([[X(c.lim[0]), base], ...p, [X(c.lim[1]), base]])}Z"/>`;
      const suelo = li(`M${X(X0)} ${base}H${X(X1)}`, 'l-linea', 2);
      return relleno + suelo + li(poli(p), 'l-verde', mini ? 2 : 3.5) + rotuloRindeBien(c, s, p);
    };
    /** La marca de lo normal, de donde parte la pelota. */
    const marcaNormal = (c, { X, Y }) =>
      pu(X(c.normal), Y(rinde(c.normal, c)) - (mini ? 4 : 9), mini ? 3 : 7, 'l l-tenue', { e: 'stroke-width="2" stroke-dasharray="3 3"' });
    const R = mini ? 5 : tel ? 9 : 12;
    /** La pelota es la temperatura, apoyada en la loma: su sombra en la loma, el cuerpo y un brillo. */
    const dibujaPelota = (gx, apoyo, color) => {
      const gy = apoyo - R;
      const sombra = `<ellipse class="r-tinta" cx="${gx.toFixed(1)}" cy="${(apoyo + 1).toFixed(1)}" rx="${R * 0.9}" ry="2.5" opacity="0.16"/>`;
      return sombra + pu(gx, gy, R, color) + pu(gx - R * 0.3, gy - R * 0.35, R * 0.28, 'd-blanco', { o: 0.7 });
    };
    const rotuloCultivo = (c, { x0, y0, pad }) => {
      const nom2 = tel && c.n.length > 13 ? c.n.replace(' y banano', '').replace(' amarillo duro', ' amarillo') : c.n;
      const nombre = tx(x0 + pad, y0 + (tel ? 22 : 32), nom2, { s: tel ? 14.5 : 19, p: 800 });
      return nombre + tx(x0 + pad, y0 + (tel ? 37 : 50), tel ? c.zona : `${c.zona}, ${c.que}`, { s: tel ? 11 : 12.5, c: 'd-s' });
    };
    const rotuloEstado = ([cu, txt, cola], { x0, y0, pad }, o) => {
      if (tel) return tx(x0 + pad, y0 + 53, txt, { s: 12.5, p: 800, c: COL[cu][0], o });
      const x = x0 + cw - pad - 2;
      return tx(x, y0 + 32, txt, { s: 17, p: 800, a: 'end', c: COL[cu][0], o }) + tx(x, y0 + 50, cola, { s: 12, a: 'end', c: 'd-s', o });
    };
    const rotuloTemperatura = (t, gx, apoyo, { x0, pad }) => {
      const lx = entre(gx, x0 + pad + 24, x0 + cw - pad - 24);
      const pon = (c) => tx(lx, apoyo - R - R - (tel ? 6 : 9), `${coma(t, 1)} °C`, { s: tel ? 13 : 16, p: 800, a: 'middle', c });
      return pon('d-borde') + pon(''); // con borde del color del papel: a veces cae sobre la curva
    };
    /** Los límites publicados, en el suelo. El que falta no se marca. */
    const marcasLimite = (c, { X, base }) => c.lim.map((q, k) => {
      if (!c.ve[k]) return '';
      const raya = li(`M${X(q)} ${base}v6`, 'l-tenue', 1.5);
      return raya + tx(X(q), base + (tel ? 18 : 20), `${coma(q, 0)}°`, { s: tel ? 11 : 12, a: 'middle', c: 'd-s', p: 600 });
    }).join('');
    const dibujaCultivo = (c, i, m) => {
      const s = sitio(i);
      const { x0, y0 } = s;
      const t = mezcla(c.normal, c.hoy, m.t) + (m.mas ?? 0);
      const e = estaEn(c, t, m.mas);
      const gx = s.X(entre(t, X0, X1));
      const apoyo = s.Y(rinde(t, c));
      let o = ca(x0 + 3, y0 + 3, cw - 6, ch - 6, 'r-caja', { r: mini ? 6 : 14 });
      o += dibujaLoma(c, s);
      if (m.t > 0.03) o += marcaNormal(c, s);
      o += dibujaPelota(gx, apoyo, m.marca > 0.5 ? COL[e[0]][1] : 'r-azul');
      if (mini) return o + tx(x0 + 12, y0 + 20, c.n, { s: 11, p: 700 });
      o += rotuloCultivo(c, s);
      if (m.marca > 0.02) o += rotuloEstado(e, s, m.marca);
      o += rotuloTemperatura(t, gx, apoyo, s) + marcasLimite(c, s);
      if (tel) o += tx(x0 + cw / 2, s.base + 33, `${c.que} del mes`, { s: 10.5, a: 'middle', c: 'd-s' });
      return o;
    };
    return {
      lienzo: false, corre: false,
      toca(x, y) { const c = L[Math.floor(y / (H / 2)) * 2 + Math.floor(x / (W / 2))]; if (!c) return null; return `${c.n}, ${c.zona.toLowerCase()}: ${coma(c.hoy, 1)} °C de ${c.que}; lo normal es ${coma(c.normal, 1)}.${c.sb ? '' : ` Rinde bien entre ${coma(c.bien[0], 0)} y ${coma(c.bien[1], 0)}.`}${c.ojo ? ` Otro límite, el de ${rot(c.ojo).g} °C (${c.ojo.var}), ya se pasó: ${coma(c.ojo.hoy, 1)}.` : ''}`; },
      dibuja(m) {
        return L.map((c, i) => dibujaCultivo(c, i, m)).join('');
      },
    };
  },
};
