// 7. La cascada: las toneladas que faltaron o sobraron, región por región, y el precio, variedad por variedad. Las dos son cuentas exactas.
import { D, abiertaT, sinAnio, PRE, REG, RIOS, VARI, cambio, de, dir, hay, la, letras, lista, masmenos, mil, nom, pct, soles, tramo, va } from './datos.js';
import { ca, li, parte, tx } from './svg.js';
import { coma, entre, mezcla, miles } from './base.js';

const [A, Z] = RIOS?.total ?? [0, 0]; const DT = Z - A; const PT = pct(A, Z); const VT = va(PT); const TRES = REG.slice(0, 3).map((r) => ({ n: r.n === 'Lima' ? 'Región Lima' : r.n, v: r.t[1] - r.t[0] })); const OTROS = DT - TRES.reduce((s, x) => s + x.v, 0); const tipo = (v) => (v >= 0 ? 'sube' : 'baja'); const meses = (f) => { const M = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Set', 'Oct', 'Nov', 'Dic']; return `${M[+f.slice(5, 7) - 1]} ${f.slice(0, 4)}`; };
const T = [[RIOS ? meses(RIOS.aa) : '', A, 'base'], ...TRES.map((x) => [x.n, x.v, tipo(x.v)]), ['Las demás', OTROS, tipo(OTROS)], [RIOS ? meses(RIOS.a) : '', Z, 'base']]; const NP = T.length - 2;
const TOPE = (() => { let c = A; let m = Math.max(A, Z, 1); for (const x of T.slice(1, -1)) { c += x[1]; m = Math.max(m, c); } return m * 1.08; })();
const X0 = TRES[0]; const CON = TRES.find((x) => x.v * (X0?.v ?? 0) < 0); const nom_ = (x) => x.n.replace('Región', 'la región'); const Nom_ = (x) => nom_(x).replace(/^./, (c) => c.toUpperCase());
/** ¿Viene tarde o se perdió? Con qué comparar en las cuatro semanas que siguen: lo que esa región mandó ahí otros años. */
const TARDE = (() => { const q = REG[0]?.luego; if (!q || !X0 || !(REG[0].t[1] < (REG[0].antes?.[0] ?? 0) * 0.9)) return ''; const m = (v, f) => miles(f(v / 100) * 100); return ` ¿Lo de ${nom_(X0)} viene tarde o se perdió? Lo dicen las próximas cuatro semanas: otros años mandó ahí entre ${m(q[0], Math.floor)} y ${m(q[1], Math.ceil)} toneladas.`; })();
/** ¿Y si el año raro fue el pasado? Las mismas cuatro semanas en los años de antes. Solo se dice si lo de ahora queda fuera de todos. */
const SIETE = (() => { const a = REG[0]?.antes; if (!a || !X0) return ''; const h = REG[0].t[1]; const m = (v, f) => `${miles(f(v / 100) * 100)} toneladas`; const N_ = letras(a[2]); return h < a[0] * 0.9 ? ` En estas mismas semanas de los ${N_} años anteriores nunca mandó menos de ${m(a[0], Math.floor)}.` : h > a[1] * 1.1 ? ` En estas mismas semanas de los ${N_} años anteriores nunca mandó más de ${m(a[1], Math.ceil)}.` : ''; })();
/** El precio, abierto por variedad: cuánto pesa cada una por cuánto cambió. Suma justo el cambio total. */
const V3 = VARI.slice(0, 3); const DP = PRE.hay ? PRE.ahora - PRE.antes : 0; const VO = DP - V3.reduce((s, x) => s + x.aporte, 0); const E = PRE.hay ? [['Hace 8 semanas', PRE.antes, 'base'], ...V3.map((x) => [x.n, x.aporte, tipo(x.aporte)]), ...(VARI.length > 3 ? [['Otras', VO, tipo(VO)]] : []), [D.periodo.precio ? `Semana al ${sinAnio(D.bloques.precio.hasta)}` : 'Ahora', PRE.ahora, 'base']] : []; const conP = PRE.hay && VARI.length > 1; const TP = (() => { let c = PRE.antes ?? 0; let m = Math.max(PRE.antes ?? 0, PRE.ahora ?? 0, 0.01); for (const x of E.slice(1, -1)) { c += x[1]; m = Math.max(m, c); } return m * 1.1; })();
/** Lo que cada cascada deja arriba y abajo para el texto. */
const margenes = ({ tel, mini }) => {
  if (mini) return { mt: 14, mb: 12 };
  if (tel) return { mt: 42, mb: 46 };
  return { mt: 56, mb: 58 };
};
const margenLado = ({ tel, mini }) => {
  if (mini) return 10;
  return tel ? 8 : 24;
};
/** Letra de las barras: la cifra de arriba y el nombre de abajo, con su ancho en letras y el alto de sus renglones. `chico`: hay dos cascadas o poco lugar. */
const tamanos = (tel, chico) => {
  const ancho = chico ? 9 : 11;
  if (tel) return { cifra: 12.5, nombre: 10.5, baja: 15, renglon: 12.5, ancho };
  return { cifra: chico ? 14 : 18, nombre: chico ? 12 : 13.5, baja: 20, renglon: 16, ancho };
};
/** Con poco lugar las toneladas van en miles y lo dice el título de arriba: así las cifras de dos barras vecinas no se tocan. */
const EN_MILES = Math.max(A, Z) >= 950;
const abreviado = (v) => (EN_MILES ? coma(Math.abs(v) / 1000, 1) : miles(Math.abs(v)));
/** Cómo se escribe cada barra: las de los lados, la cantidad; los escalones, con su signo. */
const poneToneladas = (v, k, chico) => {
  if (k === 'base') return chico ? abreviado(v) : `${miles(v)} t`;
  return `${v > 0 ? '+' : '−'}${chico ? abreviado(v) : miles(Math.abs(v))}`;
};
const ponePrecio = (v, k) => (k === 'base' ? soles(v) : `${v >= 0 ? '+' : '−'}${coma(Math.abs(v), 2)}`);
const selloToneladas = (dos, chico) => {
  const unidad = EN_MILES ? 'Miles de toneladas' : 'Toneladas';
  if (dos > 0.3) return `${unidad}, ${tramo(RIOS.de, RIOS.a)}`;
  if (chico) return `${unidad} en 28 días`;
  return `Toneladas ${de.replace(/^de la /, 'de ').replace(/^del /, 'de ')} que entraron a Lima en 28 días`;
};
export default {
  id: 'cascada', n: 7, nombre: 'La cascada', dato: 'medido', dura: 1200, entra: { paso: 0 }, usa: ['llegadas'], listo: !!RIOS && A > 0 && REG.length > 0,
  pregunta: '¿De dónde sale la diferencia?',
  escenas: [
    { l: VT < 0 ? `${DT < -1.5 ? 'Faltaron' : 'Faltó'} <b class="rojo">${mil(-DT).replace(' t', '')}</b> toneladas ${de.replace(/^de la /, 'de ').replace(/^del /, 'de ')}.` : VT > 0 ? `Entraron <b class="verde">${mil(DT).replace(' t', '')}</b> toneladas más.` : `Entró casi ${miles(Z) === miles(A) ? 'lo mismo' : '<b class="oro">lo mismo</b>'} que hace un año.`, s: () => `${miles(A)} toneladas del ${tramo(RIOS.ade, RIOS.aa)}; ${miles(Z)} del ${tramo(RIOS.de, RIOS.a)}. Mismos 28 días.`, d: () => `Empecemos por lo que entró. En las mismas cuatro semanas, a Lima ${VT === 0 ? `entró casi la misma cantidad ${de} que hace un año` : `entró ${masmenos(PT)} ${nom} que hace un año: ${miles(Math.abs(DT))} toneladas de diferencia`}.`, m: { paso: 0, fin: 1, pre: 0 } },
    { l: X0 && Math.abs(X0.v) >= Math.abs(DT) && VT ? `La diferencia está en un <b class="${X0.v < 0 ? 'rojo' : 'verde'}">solo</b> lugar.` : `Lo que más cambió fue <b class="${X0?.v < 0 ? 'rojo' : 'verde'}">${X0 ? nom_(X0) : ''}</b>.`, s: () => `${Nom_(X0)} mandó ${miles(Math.abs(X0.v))} toneladas ${X0.v < 0 ? 'menos' : 'más'}.${VT && X0.v * DT > 0 && Math.abs(X0.v) > Math.abs(DT) ? ' Es más que toda la diferencia.' : ''}${SIETE}`, d: () => `Y el cambio tiene dirección. ${Nom_(X0)} sola mandó ${miles(Math.abs(X0.v))} toneladas ${X0.v < 0 ? 'menos' : 'más'} que hace un año.${VT && X0.v * DT > 0 && Math.abs(X0.v) > Math.abs(DT) ? ' Eso es más que toda la diferencia.' : ''}${SIETE ? ` ¿Y si el año pasado fue el raro? No: ${SIETE.trim().replace(/^./, (c) => c.toLowerCase())}` : ''} Los datos dicen de dónde; por qué, hay que preguntarlo allá.`, m: { paso: 1, fin: 0, pre: 0 } },
    { si: TRES.length > 1, l: CON ? (X0.v < 0 ? `${Nom_(CON)} tapó <b class="verde">${CON.v >= -X0.v ? 'todo el hueco' : 'una parte'}</b>.` : `${Nom_(CON)} mandó <b class="rojo">menos</b>.`) : OTROS * (X0?.v ?? 0) < 0 && Math.abs(OTROS) >= 0.5 ? `Las demás juntas ${X0.v < 0 ? 'taparon una parte' : 'mandaron <b class="rojo">menos</b>'}.` : 'Las demás fueron para <b class="oro">el mismo lado</b>.', s: () => `${lista(TRES.slice(1).map((x) => `${Nom_(x)} ${x.v < 0 ? 'restó' : 'sumó'} ${miles(Math.abs(x.v))}`))}; ${Math.abs(OTROS) < 0.5 ? 'las demás juntas quedaron igual' : `las demás juntas ${OTROS < 0 ? 'restaron' : 'sumaron'} ${miles(Math.abs(OTROS))}`}.`, d: () => `Ahora el resto. ${lista(TRES.slice(1).map((x) => `${nom_(x)} ${x.v < 0 ? 'restó' : 'sumó'} ${miles(Math.abs(x.v))} toneladas`)).replace(/^./, (c) => c.toUpperCase())}. Las demás, juntas, ${Math.abs(OTROS) < 0.5 ? 'quedaron igual' : `${OTROS < 0 ? 'restaron' : 'sumaron'} ${miles(Math.abs(OTROS))}`}. ${OTROS ? `La conversación de hoy es con ${letras(TRES.length)} regiones, no con todas.` : ''}${TARDE}`.replace(/  +/g, ' ').trim(), m: { paso: NP, fin: 1, pre: 0 } },
    { si: conP, usa: ['precio'], l: () => `El precio ${dir > 0 ? 'sube' : dir < 0 ? 'baja' : 'se mueve poco'}: lo que más pesa es la variedad <b class="oro">${V3[0].n}</b>.`, s: () => `De ${soles(PRE.antes)} a ${soles(PRE.ahora)} en ocho semanas. De esos ${soles(Math.abs(DP))}, ${soles(Math.abs(V3[0].aporte))} vienen de esa variedad, que es ${V3[0].parte} % de lo que entra. ${abiertaT()}`.trim(), d: () => `Y el precio se abre igual. En ocho semanas pasó de ${soles(PRE.antes)} a ${soles(PRE.ahora)} por kilo. Cada escalón es una variedad: cuánto cambió por cuánto pesa. La que más pone es la ${V3[0].n}, porque es ${V3[0].parte} por ciento de lo que entra. Es una cuenta exacta: dice dónde está el cambio, no la causa.`, m: { paso: NP, fin: 1, pre: 1 } },
  ],
  debajo: 'Son dos restas. La primera: las toneladas de estas cuatro semanas menos las mismas de hace un año, región por región. La segunda: el precio de cada variedad en la última semana completa menos hace ocho semanas, por lo que pesa esa variedad en lo que entra. Las dos suman justo el total, sin modelo y sin ejemplo.',
  sirve: 'Un informe o una lámina: se entiende sin que nadie la explique.',
  variables: [['Toneladas por región', 'explica'], ['Precio por variedad', 'explica'], ['Peso de cada variedad', 'contexto']],
  fuente: () => `MIDAGRI, SIEA. Toneladas: ${tramo(RIOS.de, RIOS.a)} contra ${tramo(RIOS.ade, RIOS.aa)}.${conP ? ` Precio: semana completa que termina el ${tramo(D.periodo.precio[1], D.periodo.precio[2]).split(' al ')[1]}, contra ocho semanas antes.` : ''}`,
  hace({ W, H, tel, mini }) {
    /** Una cascada: base, escalones y base. Colores por tonelada (rojo falta, verde llega) o por precio (dorado sube, celeste baja). */
    const cascada = (Q, { x0, w, yA, h, tope, paso, fin, chico, col, pone, sello, ancho = null }) => {
      const { mt, mb } = margenes({ tel, mini });
      const pp = w / Q.length;
      const bw = pp * (tel ? 0.8 : 0.72);
      const Y = (v) => yA + h - mb - (v / tope) * (h - mb - mt);
      const fx = (j) => x0 + j * pp + (pp - bw) / 2;
      const letra = { ...tamanos(tel, chico), ...(ancho && { ancho }) };
      let c = Q[0][1];
      /** Cuánto se ve ya de una barra, de 0 a 1: la primera siempre, los escalones por turno y la última al final. */
      const avance = (k, j) => {
        if (k !== 'base') return entre(paso - (j - 1), 0, 1);
        return j ? fin : 1;
      };
      const cifra = ([, v, k], x, y, a) => {
        const color = k === 'base' ? '' : col[k].replace('r-', 'd-');
        return tx(x, y - 8, pone(v, k, chico), { s: letra.cifra, p: 800, a: 'middle', c: color, o: a });
      };
      const nombre = ([t], x, a) => {
        const y = yA + h - mb + letra.baja;
        return parte(t, letra.ancho).slice(0, 2).map((s, q) => tx(x, y + q * letra.renglon, s, { s: letra.nombre, p: 600, a: 'middle', o: a })).join('');
      };
      const barra = (q, j) => {
        const [, v, k] = q;
        const a = avance(k, j);
        if (a <= 0.01) return '';
        const x = fx(j);
        const y1 = k === 'base' ? Y(0) : Y(c);
        const y2 = k === 'base' ? Y(v) : Y(c + v * a);
        const y = Math.min(y1, y2);
        let s = '';
        if (k !== 'base') {
          s += li(`M${x - (pp - bw)} ${Y(c)}H${x}`, 'l-tenue', 1.5, { r: '3 3', o: a });
          c += v * a;
        }
        s += ca(x, y, bw, Math.max(1.5, Math.abs(y2 - y1)), col[k], { r: 4, o: a });
        if (!mini && a > 0.05) s += cifra(q, x + bw / 2, y, a) + nombre(q, x + bw / 2, a);
        return s;
      };
      let o = li(`M${x0} ${Y(0)}H${x0 + w}`, 'l-linea', 1.5);
      o += Q.map(barra).join('');
      if (!mini) o += tx(x0, yA + (tel ? 14 : 24), sello, { s: tel ? 12 : 14, p: 600, c: 'd-s' });
      return { o, Y, fx, bw };
    };
    /** Cómo se reparte el lienzo. Con el precio en escena, las toneladas dejan la mitad: abajo en teléfono, a la derecha en grande. */
    const reparte = (dos) => ({
      dos,
      ml: margenLado({ tel, mini }),
      hA: tel ? mezcla(H, H * 0.5, dos) : H,
      wA: tel ? W : mezcla(W, W * 0.5, dos),
      chico: tel || dos > 0.3,
    });
    const toneladas = (m, { dos, ml, hA, wA, chico }) => cascada(T, {
      x0: ml, w: wA - 2 * ml, yA: 0, h: hA, tope: TOPE, paso: m.paso, fin: m.fin, chico,
      col: { base: 'r-azul', baja: 'r-rojo', sube: 'r-verde' }, pone: poneToneladas, sello: selloToneladas(dos, chico), ancho: chico ? 8 : null,
    });
    /** La diferencia entera, en punteado, de la primera barra a la última. */
    const diferencia = (a) => {
      const x1 = a.fx(0) + a.bw;
      const x2 = a.fx(T.length - 1);
      const c = DT < 0 ? 'rojo' : 'verde';
      const raya = li(`M${x1} ${a.Y(A)}H${x2 + a.bw}`, `l-${c}`, 2, { r: '6 5' });
      const cuanto = `${DT < 0 ? '−' : '+'}${miles(Math.abs(DT))} t`;
      return raya + tx((x1 + x2) / 2, a.Y(A) - 12, cuanto, { s: tel ? 20 : 30, p: 800, a: 'middle', c: `d-${c}` });
    };
    const precios = ({ dos, ml, hA, wA }) => {
      const lugar = tel ? { x0: ml, w: W - 2 * ml, yA: hA + 4, h: H - hA - 4 } : { x0: wA + 26, w: W - wA - 50, yA: 0, h: H };
      const b = cascada(E, {
        ...lugar, tope: TP, paso: entre(dos * 1.4 - 0.4, 0, 1) * (E.length - 2), fin: entre(dos * 3 - 2, 0, 1), chico: true,
        col: { base: 'r-gris', baja: 'r-agua', sube: 'r-oro' }, pone: ponePrecio,
        sello: `Precio: semana al ${sinAnio(D.bloques.precio.hasta)}, contra hace 8 semanas`,
      });
      const division = tel ? '' : li(`M${wA + 8} 20V${H - 20}`, 'l-linea', 1.5);
      return `<g opacity="${entre(dos * 1.6 - 0.6, 0, 1).toFixed(2)}">${division}${b.o}</g>`;
    };
    return { lienzo: false, corre: false, dibuja(m) {
      const marco = reparte(m.pre);
      const a = toneladas(m, marco);
      let o = a.o;
      if (m.paso < 0.05 && m.fin > 0.5 && !mini && VT) o += diferencia(a);
      if (m.pre > 0.02 && E.length) o += precios(marco);
      return o;
    } };
  },
};
