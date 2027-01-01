// 10. La bifurcación: el precio ya se movió; desde hoy el camino se abre, y cada hilo es lo que pasó de verdad otra vez que hubo un cambio parecido.
import { ABIERTA, TRES, cien, Letras, D, HIS, abiertaT, sinAnio, La, nom, PRE, S, cuando, cambio, de, fecha, mesL, soles, va } from './datos.js';
import { LETRA, N, entre, escribe, fondoNoche, mezcla, signo } from './base.js';

const Q = HIS.parecidas ? { ...HIS.parecidas, ...cien(HIS.parecidas) } : null; const serie = (S.precio?.v ?? []).filter((x) => x !== null).slice(-9); const HOY = PRE.ahora ?? serie.at(-1); const PAS = serie.map((v) => (v / HOY - 1) * 100); if (PAS.length) PAS[PAS.length - 1] = 0;
const T = 10; const grupo = (v) => (v < -T ? 0 : v > T ? 2 : 1); const LIN = (Q?.lineas ?? []).map((l) => ({ ...l, k: grupo(l.v.at(-1)) })).sort((a, b) => a.v.at(-1) - b.v.at(-1));
const GR = [['Más barato', '124,196,255', N.azul, Q?.baja], ['Casi igual', '190,204,218', '#dbe6ef', Q?.igual], ['Más caro', '255,107,94', N.rojo, Q?.sube]]; const mov = va(PRE.pct) > 0 ? 'subió' : va(PRE.pct) < 0 ? 'bajó' : 'cambió'; const may = Q ? [Q.baja, Q.igual, Q.sube].indexOf(Math.max(Q.baja, Q.igual, Q.sube)) : 0; const rangoQ = Q ? `${signo(Q.cambio[0])} y ${signo(Q.cambio[1])} %` : '';
/** ¿Está caro? Solo si subió de verdad en estas ocho semanas. */
const caro = (PRE.pct ?? 0) > 5;
/** La regla para cambiar de plan: 10 % arriba o abajo de hoy, mirada a mitad de camino. Las cuentas son de las mismas veces parecidas. */
const GA = (Q?.gatillo?.dia ?? '') > D.hoy ? Q.gatillo : null; /* con un precio de hace semanas la fecha ya pasó: no hay regla que dar */ const LOW = HOY * (1 - T / 100); const HIGH = HOY * (1 + T / 100); const PARA = { baja: caro ? 'compre por partes' : 'apoye a quien siembra', sube: 'otro origen o alimento' }; const ARR = (D.ciudades ?? []); const TODASUBE = ARR.length > 5 && ARR.every((c) => c.s > T) && !D.retenidos?.ciudades?.todas ? ` Ojo: subió en las ${ARR.length} ciudades que miramos; cambiar solo de zona puede no alcanzar.` : ''; const May = (t) => t.replace(/^./, (c) => c.toUpperCase()); const pasa = ABIERTA ? (ABIERTA.precio > HIGH ? 'ya pasa la línea de arriba' : ABIERTA.precio < LOW ? 'ya pasa la línea de abajo' : 'está entre las dos') : ''; const FUERA = !!(ABIERTA && (Q?.gatillo?.primera?.dia ?? '') > D.hoy && (ABIERTA.precio > HIGH || ABIERTA.precio < LOW));
if (Q?.simple) { const c = cien({ baja: Q.simple[0], igual: Q.simple[1], sube: Q.simple[2] }); Q.simple = [c.baja, c.igual, c.sube]; }
/** Cuántas de esas veces se dibujan: si no son todas, se dice. */
const DIB = (Q?.lineas ?? []).length; const TROZO = !Q ? '' : DIB < Q.n ? `Se dibujan ${DIB}, repartidas por cómo terminaron las ${Q.n}. ` : 'Cada hilo es una de esas veces. ';
const CUENTA = Q ? (DIB < Q.n ? `${DIB} de ${Q.n} veces` : `${Q.n} veces`) : '';
/** El hilo del mismo alimento va en dorado y encima de los otros. */
const ORD = LIN.map((_, i) => i).sort((a, b) => !!LIN[a].suya - !!LIN[b].suya); const DORADO = LIN.some((l) => l.suya);
const ninguna = Q ? (Q.propias === null ? 'otros alimentos' : Q.propias ? `${Q.propias} de ${nom}${DORADO ? ', en dorado' : ''}` : `ninguna de ${nom}`) : '';
/** Las veces del mismo alimento: se cuentan con su fecha y cómo siguieron. Sale del dato; si no hay ninguna, se dice. */
const SUYA = Q?.suyas?.[0] ?? null; const como = (v) => (v < 0 ? `costaba ${-v} % menos` : v > 0 ? `costaba ${v} % más` : 'costaba lo mismo');
const SUYAS = !Q ? '' : Q.propias === null ? `No se pudo medir si alguna fue ${de}.` : !Q.propias ? `Ninguna fue de ${nom}.` : `${Q.propias === 1 ? `Una fue de ${nom}` : `${Letras(Q.propias)} fueron de ${nom}`}${SUYA ? `${Q.propias === 1 ? ':' : '; la última,'} en ${mesL(SUYA.cuando)}${Q.propias === 1 ? '' : ','} ${SUYA.cambio > 0 ? 'había subido' : 'había bajado'} ${Math.abs(SUYA.cambio)} %, y ocho semanas después ${como(SUYA.fin)}` : ''}.`;
/** La cuenta en palabras: «unas 7 de cada 10», porque el número exacto no se sostiene con tan pocas épocas. */
const MAY = Q ? [Q.baja, Q.igual, Q.sube][may] : 0; const D10 = Math.round(MAY / 10); const unas = D10 >= 10 ? 'casi todas' : `unas ${D10} de cada 10`; /** Si los dos lados que más pesan están casi empatados, no se nombra un ganador. */
const ORDEN = Q ? [Q.baja, Q.igual, Q.sube].sort((a, b) => b - a) : [0, 0]; const REPARTIDO = ORDEN[0] - ORDEN[1] < 10; const RANGO = Q?.rango?.[may] ?? null;
/** La primera mirada: cuando cierre la semana que sigue, sobre todo si ya va fuera de las líneas. */
const PRI = (Q?.gatillo?.primera?.dia ?? '') > D.hoy ? Q.gatillo.primera : null;
const AL_ = D.bloques.precio?.hasta ? sinAnio(D.bloques.precio.hasta) : ''; const PA = ABIERTA ? (ABIERTA.precio / HOY - 1) * 100 : null;
/** Los márgenes del dibujo: a la derecha caben los puntos y las cuentas. */
const margenLados = (tel, mini) => ({ l: tel ? 12 : mini ? 14 : 66, r: tel ? 128 : mini ? 84 : 212 });
const margenAltos = (tel, mini) => ({ t: mini ? 18 : tel ? 60 : 50, b: mini ? 14 : tel ? 40 : 46 });
/** De qué porcentaje a qué porcentaje va la escala, con un poco de aire. */
const rangoPrecio = () => {
  const finos = LIN.flatMap((l) => l.v);
  const lo = Math.min(-25, PA ?? 0, ...PAS, ...finos);
  const hi = Math.max(25, PA ?? 0, ...PAS, ...finos);
  const aire = (hi - lo) * 0.06;
  return [lo - aire, hi + aire];
};
/** Una curva suave que pasa por los puntos; quien llama la pinta. */
const curva = (g, pts) => {
  g.beginPath();
  pts.forEach((p, i) => {
    if (!i) {
      g.moveTo(p[0], p[1]);
      return;
    }
    const a = pts[i - 1];
    const dx = (p[0] - a[0]) / 2;
    g.bezierCurveTo(a[0] + dx, a[1], p[0] - dx, p[1], p[0], p[1]);
  });
};
/** La semana que todavía no cierra: una raya cortada desde hoy y un punto hueco. */
const tramoAbierto = (g, [x0, y0], [x1, y1], grueso, radio) => {
  g.setLineDash([4, 5]);
  g.strokeStyle = '#f3f7fb';
  g.lineWidth = grueso;
  g.beginPath();
  g.moveTo(x0, y0);
  g.lineTo(x1, y1);
  g.stroke();
  g.setLineDash([]);
  g.fillStyle = '#0b1a29';
  g.beginPath();
  g.arc(x1, y1, radio, 0, 7);
  g.fill();
  g.stroke();
};
/** El punto dorado de hoy, con un aro que late de `radio` a `radio + crece`. */
const puntoHoy = (g, e, [x, y], radio, crece, punto) => {
  const late = e.quieto ? 0 : (Math.sin(e.reloj * 0.004) + 1) / 2;
  g.strokeStyle = `rgba(255,196,77,${0.7 - late * 0.5})`;
  g.lineWidth = 2;
  g.beginPath();
  g.arc(x, y, radio + late * crece, 0, 7);
  g.stroke();
  g.fillStyle = N.oro;
  g.beginPath();
  g.arc(x, y, punto, 0, 7);
  g.fill();
};
/** La altura media de los puntos de cada grupo, o nada si el grupo está vacío. */
const alturasMedias = (P) => [0, 1, 2].map((k) => {
  const v = P.filter((q) => q.l.k === k).map((q) => q.y);
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
});
/** Separa las cuentas de los grupos para que no se pisen: primero hacia abajo y, si no caben, de vuelta hacia arriba. */
const separaCuentas = (ys, orden, alt, techo, piso) => {
  const y = {};
  let u = -1e9;
  for (const k of orden) {
    y[k] = Math.max(ys[k], u + alt, techo);
    u = y[k];
  }
  const sobra = u - piso;
  if (sobra > 0) {
    let tope = piso;
    for (const k of [...orden].reverse()) {
      y[k] = Math.min(y[k], tope);
      tope = y[k] - alt;
    }
  }
  return y;
};
export default {
  id: 'bifurca', n: 10, nombre: 'La bifurcación', dato: 'pasado', dura: 1500, usa: ['precio'], listo: PRE.hay && PAS.length > 3,
  pregunta: '¿Qué pasó otras veces después de un cambio así?',
  escenas: [
    { marca: 'medido', l: `${La} pasó de ${soles(PRE.antes)} a <b class="oro">${soles(PRE.ahora)}</b>.`, s: () => `Precio mayorista en Lima en ocho semanas, hasta el ${fecha(cuando(['precio']))}. Cada variedad pesa por lo que entra. ${abiertaT()}${Q ? '' : ' Nunca hubo suficientes cambios así de parecidos para comparar.'}`.trim(), d: () => `Esto ya pasó y está medido: en ocho semanas, el kilo ${de} en el mayorista de Lima pasó de ${soles(PRE.antes)} a ${soles(PRE.ahora)}: ${cambio(PRE.pct)}. Es el promedio de lo que de verdad se vende, no de las variedades sueltas.${ABIERTA ? ` Aparte va la semana que todavía no cierra: ${soles(ABIERTA.precio)} con ${ABIERTA.dias} ${ABIERTA.dias === 1 ? 'día' : 'días'}.` : ''}`, m: { pasado: 1, hilos: 0, cae: 0, color: 0, gat: 0 } },
    { si: !!Q, l: () => `Otras <b class="oro">${Q.n} veces</b> ${mov} parecido.`, s: () => `Son ${Q.alimentos} alimentos, desde ${mesL(Q.de)}, medidos de la misma forma. ${TROZO}${SUYAS}`, d: () => `¿Y ahora qué? Nadie lo sabe. Lo que sí podemos mirar es qué pasó otras veces. Desde ${Q.de.slice(0, 4)}, ${Q.n} veces un alimento ${mov} parecido en ocho semanas: entre ${rangoQ}. ${TROZO}Cada hilo va hacia donde de verdad fue ese precio. ${SUYAS}${Q.propias === 1 ? ' Es una sola vez: sirve de ejemplo, no de prueba.' : ''}`, m: { pasado: 1, hilos: 1, cae: 0, color: 0, gat: 0 } },
    { si: !!Q, l: () => REPARTIDO ? 'Ocho semanas después, <b class="oro">no hubo un lado claro</b>.' : `Ocho semanas después, ${unas} ${may === 0 ? 'estaban <b class="azul">más baratas</b>' : may === 2 ? 'estaban <b class="rojo">más caras</b>' : 'estaban <b class="oro">casi igual</b>'}.`, s: () => `De 100 veces así, a las ocho semanas: ${Q.baja} más de ${T} % abajo, ${Q.sube} más de ${T} % arriba y ${Q.igual} casi igual.${Q.usual ? ` En una semana cualquiera, ${Q.usual[may]} ${['abajo', 'casi igual', 'arriba'][may]}.` : ''} ${RANGO ? `Son solo ${Q.epocas} épocas: ese ${MAY} pudo ser de ${RANGO[0]} a ${RANGO[1]}. ` : ''}Son otras veces, no la probabilidad de esta.`, d: () => `Cada punto es dónde terminó un hilo, ocho semanas después. ${REPARTIDO ? `Quedaron repartidas: de cien, ${Q.baja} más baratas, ${Q.igual} casi igual y ${Q.sube} más caras` : `${unas.replace(/^./, (c) => c.toUpperCase())} ${may === 0 ? 'estaban más baratas' : may === 2 ? 'estaban más caras' : 'estaban casi igual'}`}. Eso no dice qué va a pasar esta vez: ${Q.propias ? 'casi todas son de otros alimentos' : Q.propias === null ? 'son otros alimentos' : `son otros alimentos, ninguno ${nom}`}, y muchas pasaron en los mismos meses. Dice que no hay que dar por hecho que siga igual, ni que se arregle solo.`, m: { pasado: 1, hilos: 1, cae: 1, color: 1, gat: 0 } },
    { si: !!GA, r: 3, l: () => `Bajo <b class="azul">${soles(LOW)}</b>, ${PARA.baja}. Sobre <b class="rojo">${soles(HIGH)}</b>, otro origen o alimento.`, s: () => `${D.retenidos?.lima ? 'Primero confirme el precio nuevo. ' : ''}${ABIERTA ? `La semana incompleta va en ${soles(ABIERTA.precio)}: ${pasa}. ` : ''}${PRI ? `Mire primero cuando cierre, el ${fecha(PRI.dia, false)}; decida el ${fecha(GA.dia)}.` : `Decida el ${fecha(GA.dia)}.`} Las líneas están ${T} % abajo y arriba de ${soles(HOY)}, la última semana completa: son una regla propuesta, no un pronóstico.`, d: () => `La decisión, con número y fecha. ${FUERA ? `La semana que no cierra ${pasa}: por eso se mira ya el ${fecha(PRI.dia, false)}. ` : ''}Si al cerrar la semana del ${fecha(GA.dia)} el kilo está por debajo de ${soles(LOW)}, ${caro ? 'conviene comprar por partes, no todo de una vez' : 'hay que mirar a quien siembra, porque con ese precio puede sembrar menos'}. Si está por encima de ${soles(HIGH)}, toca buscar otro origen u otro alimento.${TODASUBE} De ${GA.baja[0]} veces que a mitad de camino ya habían bajado así, ${GA.baja[1]} seguían abajo al final. Hacia arriba avisa menos: de ${GA.sube[0]}, ${GA.sube[1]}.`, m: { pasado: 1, hilos: 1, cae: 1, color: 1, gat: 1 } },
  ],
  debajo: () => (Q ? `Cada vez se midió de la misma forma: las mismas variedades, y cada una ${Q.pesa ? 'pesa por lo que llegaba' : 'cuenta igual'}. Se buscaron todas las veces, desde ${mesL(Q.de)}, en que el precio de un alimento cambió en ocho semanas entre ${rangoQ}, y se siguió cada una ocho semanas más. Son ${Q.n} veces en ${Q.alimentos} alimentos${LIN.length < Q.n ? `; se dibujan ${LIN.length}` : ''}. Varias pasaron en los mismos meses: son ${Q.epocas} épocas. ${RANGO ? `Tomando épocas enteras al azar, ese ${MAY} va de ${RANGO[0]} a ${RANGO[1]}. ` : ''}${Q.usual ? `En una semana cualquiera de esos alimentos, ${[Q.usual[0], Q.usual[1], Q.usual[2]][may]} de 100 terminan así. ` : ''}${Q.simple ? `Si todas las variedades contaran igual, saldría ${Q.simple[0]}, ${Q.simple[1]} y ${Q.simple[2]}. ` : ''}${TRES}`.trim() : 'No hay suficientes veces parecidas para comparar.'),
  sirve: 'Discutir qué hacer sin dar por hecho que el precio va a seguir igual.',
  variables: [['Precio medido', 'contexto'], [`Cambios parecidos desde ${Q?.de.slice(0, 4) ?? 'antes'}`, 'contexto'], ['Cuánto entra a Lima', 'probar'], ['Por qué cambió', 'probar']],
  fuente: () => `MIDAGRI, SIEA: precio mayorista de Lima, pesado por toneladas, hasta el ${fecha(cuando(['precio']))}.${Q ? ` Veces parecidas, medidas igual: las que empezaron entre ${mesL(Q.de)} y ${mesL(Q.a)}.` : ''}`,
  hace({ W, H, tel, mini }) {
    const m0 = { ...margenLados(tel, mini), ...margenAltos(tel, mini) };
    const xHoy = m0.l + (W - m0.l - m0.r) * (tel ? 0.4 : 0.44);
    const xFin = W - m0.r;
    const [lo, hi] = rangoPrecio();
    const Y = (p) => H - m0.b - ((p - lo) / (hi - lo)) * (H - m0.b - m0.t); const xp = (i) => mezcla(m0.l + 8, xHoy, i / (PAS.length - 1)); const xf = (i) => mezcla(xHoy, xFin, i / 8); let sobre = null;
    const r = mini ? 2.2 : tel ? 4 : 5.6;
    const filas = {};
    /** Dónde cae cada hilo al final: los puntos de la misma altura se ponen en fila. */
    const P = LIN.map((l) => {
      const y = Math.round(Y(l.v.at(-1)) / (r * 2.15)) * r * 2.15;
      (filas[y] ??= []).push(0);
      return { l, y, x: xFin + (tel ? 12 : 18) + (filas[y].length - 1) * r * 2.15 };
    });
    const H_ = LIN.map((l) => [[xHoy, Y(0)], ...l.v.map((v, i) => [xf(i + 1), Y(v)])]); const paso = [10, 20, 25, 50, 100, 200].find((s) => (hi - lo) / s <= 6) ?? 500;
    const G = tel ? 11.5 : 13; /* el tamaño de las letras chicas */
    /** La última escena: dos líneas, una fecha y qué hacer de cada lado. */
    const ejes = (() => { const l = tel ? 14 : mini ? 10 : 76; const r = W - (mini ? 8 : tel ? 10 : 24); const t = mini ? 8 : tel ? 34 : 40; const b = H - (mini ? 8 : tel ? 42 : 48); const tope = entre(Math.abs(PA ?? 0) + 14, 30, 60); return { l, r, t, b, y: (p) => b - ((p + tope) / (2 * tope)) * (b - t), x: (k) => mezcla(l + (tel ? 10 : 14), r, k / 8) }; })();
    /** Una zona de color fuera de las dos líneas: más fuerte hacia la derecha. */
    const zonaDecide = (g, o, y0, y1, rgb) => {
      const { l, r } = ejes;
      const d = g.createLinearGradient(l, 0, r, 0);
      d.addColorStop(0, `rgba(${rgb},0.03)`);
      d.addColorStop(1, `rgba(${rgb},${0.34 * o})`);
      g.fillStyle = d;
      g.fillRect(l, y0, (r - l) * o, y1 - y0);
    };
    const hiloDecide = (g, i) => {
      const { x, y } = ejes;
      const q = LIN[i];
      const suya = q.suya && !mini;
      const on = sobre === i;
      curva(g, [[x(0), y(0)], ...q.v.map((v, n) => [x(n + 1), y(v)])]);
      g.strokeStyle = `rgba(${suya ? '255,196,77' : GR[q.k][1]},${on ? 0.95 : suya ? 0.42 : 0.2})`;
      g.lineWidth = on ? 3.5 : mini ? 1 : suya ? 2.4 : 1.6;
      g.stroke();
    };
    const hilosDecide = (g) => {
      const { l, r, t, b } = ejes;
      g.save();
      g.beginPath();
      g.rect(l, t, r - l, b - t);
      g.clip();
      ORD.forEach((i) => hiloDecide(g, i));
      g.restore();
    };
    const rayaDecide = (g, o, yy, c) => {
      const { l, r } = ejes;
      g.strokeStyle = c;
      g.lineWidth = mini ? 2 : 3;
      g.beginPath();
      g.moveTo(l, yy);
      g.lineTo(l + (r - l) * o, yy);
      g.stroke();
    };
    /** La raya vertical de la fecha en que se decide. */
    const rayaFecha = (g, { xm, ys, yb }) => {
      g.setLineDash([5, 5]);
      g.strokeStyle = 'rgba(243,247,251,0.75)';
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(xm, tel ? ys : ejes.t);
      g.lineTo(xm, tel ? yb : ejes.b);
      g.stroke();
      g.setLineDash([]);
    };
    /** ¿El precio sin cerrar se escribe debajo (1) o encima (-1) de su punto? */
    const ladoAbierta = (yp) => {
      if (yp - 46 < ejes.t) return 1;
      if (yp + 46 > ejes.b) return -1;
      return PA < 0 ? 1 : -1;
    };
    const abiertaDecide = (g) => {
      const { t, b, x, y } = ejes;
      const xa = x(Math.max(0.35, ABIERTA.dias / 7));
      const yp = entre(y(PA), t + 8, b - 8);
      tramoAbierto(g, [x(0), y(0)], [xa, yp], 2, mini ? 3.5 : 6);
      if (mini) return;
      const encima = ladoAbierta(yp) < 0;
      escribe(g, soles(ABIERTA.precio), xa - 6, yp + (encima ? -28 : 24), { tam: tel ? 14 : 18, peso: 700 });
      escribe(g, 'sin cerrar', xa - 6, yp + (encima ? -14 : 39), { tam: G, peso: 600, color: N.suave });
    };
    /** Qué hacer de un lado de las líneas, y cuántas de las otras veces siguieron así. */
    const cajaDecide = (g, xm, yc, c, titulo, plan, [veces, siguen], como) => {
      const tam = tel ? 15.5 : 25;
      g.font = `800 ${tam}px ${LETRA}`;
      const xt = Math.min(xm + (tel ? -16 : 16), ejes.r - 6 - g.measureText(May(plan)).width);
      const yy = yc - (tel ? 14 : 12);
      escribe(g, titulo, xt, yy, { tam: tel ? 13 : 17, peso: 700, color: c });
      escribe(g, May(plan), xt, yy + (tel ? 20 : 28), { tam, peso: 800 });
      if (!(veces >= 8)) return;
      const cuenta = parteEn(`otras veces, ${siguen} de ${veces} ${como}`);
      cuenta.forEach((s, i) => escribe(g, s, xt, yy + (tel ? 37 : 50) + i * 15, { tam: G, peso: 600, color: N.suave }));
    };
    const rotuloEntreDos = (g, { xm, ys, yb }) => {
      const x = xm + (tel ? 9 : 16);
      const y = (ys + yb) / 2;
      escribe(g, tel ? 'Entre las dos:' : 'Entre las dos: siga mirando', x, y + (tel ? -3 : 5), { tam: tel ? 12 : 15, peso: 600, color: '#dbe6ef' });
      if (tel) escribe(g, 'siga mirando', x, y + 13, { tam: 12, peso: 600, color: '#dbe6ef' });
    };
    /** La marca de la primera mirada, cuando cierra la semana que sigue. */
    const marcaPrimera = (g, ya) => {
      const { b, x } = ejes;
      const x1 = x(1);
      g.strokeStyle = '#f3f7fb';
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(x1, b - 7);
      g.lineTo(x1, b + 5);
      g.stroke();
      const estilo = { tam: G + 0.5, peso: 800, ancla: tel ? 'left' : 'center' };
      escribe(g, `mire: ${sinAnio(PRI.dia)}`, tel ? x(0) - 8 : x1, ya + (tel ? 16 : 0), estilo);
    };
    const fechasDecide = (g, xm) => {
      const { r, b, x } = ejes;
      const ya = b + (tel ? 19 : 24);
      escribe(g, AL_, x(0) - 8, ya, { tam: G, peso: 600, color: N.suave });
      if (PRI) marcaPrimera(g, ya);
      escribe(g, `decida: ${sinAnio(GA.dia)}`, xm, ya, { tam: G + 1.5, peso: 800, ancla: 'center' });
      escribe(g, sinAnio(GA.fin), r, ya, { tam: G, peso: 600, ancla: 'right', color: N.suave });
    };
    const rotulosLineas = (g, { ys, yb }) => {
      const x = ejes.l - 8;
      escribe(g, soles(HIGH), x, ys + 5, { tam: 14, peso: 700, ancla: 'right', color: N.rojo });
      escribe(g, soles(LOW), x, yb + 5, { tam: 14, peso: 700, ancla: 'right', color: N.azul });
    };
    const rotulosDecide = (g, k) => {
      const { l, r, t, b, x, y } = ejes;
      const { xm, ys, yb } = k;
      cajaDecide(g, xm, (t + ys) / 2, N.rojo, `Sobre ${soles(HIGH)}`, PARA.sube, GA.sube, 'siguieron arriba');
      cajaDecide(g, xm, (yb + b) / 2, N.azul, `Bajo ${soles(LOW)}`, PARA.baja, GA.baja, 'siguieron abajo');
      rotuloEntreDos(g, k);
      escribe(g, soles(HOY), x(0) + (tel ? 12 : 16), y(0) + (tel ? 20 : 24), { tam: tel ? 15 : 20, peso: 800, color: N.oro });
      fechasDecide(g, xm);
      if (!tel) rotulosLineas(g, k);
      const hilos = tel ? `${CUENTA} parecidas, ${ninguna}` : `Hilos: ${CUENTA} parecidas de otros tiempos, ${ninguna}`;
      escribe(g, hilos, tel ? l : r, t - 14, { tam: G, peso: 600, ancla: tel ? 'left' : 'right', color: N.suave });
    };
    const decide = (g, o, e) => {
      fondoNoche(g, W, H);
      const { t, b, x, y } = ejes;
      const k = { xm: x(GA.semanas), ys: y(T), yb: y(-T) };
      zonaDecide(g, o, t, k.ys, '255,107,94');
      zonaDecide(g, o, k.yb, b, '124,196,255');
      hilosDecide(g);
      rayaDecide(g, o, k.ys, N.rojo);
      rayaDecide(g, o, k.yb, N.azul);
      rayaFecha(g, k);
      puntoHoy(g, e, [x(0), y(0)], mini ? 5 : 10, 6, mini ? 4 : 7);
      if (PA !== null) abiertaDecide(g);
      if (mini) return;
      g.globalAlpha = o;
      rotulosDecide(g, k);
    };
    const parteEn = (s) => (tel && s.length > 24 ? s.split(', ').map((q, i) => (i ? q : `${q},`)) : [s]);
    /** Las rayas de la escala; la de hoy va cortada y en dorado. */
    const rayaEscala = (g, s) => {
      const hoy = s === 0;
      g.strokeStyle = hoy ? 'rgba(255,196,77,0.45)' : 'rgba(142,162,181,0.15)';
      g.lineWidth = 1;
      if (hoy) g.setLineDash([5, 5]);
      g.beginPath();
      g.moveTo(m0.l, Y(s));
      g.lineTo(xFin, Y(s));
      g.stroke();
      g.setLineDash([]);
      if (tel) return;
      escribe(g, hoy ? AL_ : `${signo(s)} %`, m0.l - 8, Y(s) + 4, { tam: G - 1, peso: 500, ancla: 'right', color: hoy ? N.oro : N.suave });
    };
    const dibujaEscala = (g) => {
      for (let s = Math.ceil(lo / paso) * paso; s <= hi; s += paso) rayaEscala(g, s);
    };
    /** Un hilo se ve entero si nadie tocó ninguno, o si es el tocado. */
    const seVe = (i) => sobre === null || sobre === i;
    const gruesoHilo = (i, suya) => {
      if (sobre === i) return 4;
      if (mini) return 1.3;
      return suya ? 3.4 : 2;
    };
    const fuerzaHilo = (i, suya) => {
      if (!seVe(i)) return 0.12;
      return sobre === i || suya ? 1 : 0.62;
    };
    const dibujaHilo = (g, i, color) => {
      const suya = LIN[i].suya && !mini;
      const delGrupo = color > 0.5 ? GR[LIN[i].k][1] : '186,202,217';
      curva(g, H_[i]);
      g.strokeStyle = `rgba(${suya ? '255,196,77' : delGrupo},${fuerzaHilo(i, suya)})`;
      g.lineWidth = gruesoHilo(i, suya);
      g.stroke();
    };
    /** El punto blanco que recorre el hilo. */
    const dibujaViajero = (g, i, reloj) => {
      const h = H_[i];
      const t = ((reloj * 0.00016 + i * 0.137) % 1) * 8;
      const k = Math.min(7, Math.floor(t));
      const u = t - k;
      const s = u * u * (3 - 2 * u);
      g.fillStyle = 'rgba(255,255,255,0.85)';
      g.beginPath();
      g.arc(mezcla(h[k][0], h[k + 1][0], u), mezcla(h[k][1], h[k + 1][1], s), 1.8, 0, 7);
      g.fill();
    };
    const dibujaHilos = (g, m, e) => {
      g.save();
      g.beginPath();
      g.rect(xHoy - 2, 0, (xFin - xHoy) * m.hilos + 4, H);
      g.clip();
      ORD.forEach((i) => {
        dibujaHilo(g, i, m.color);
        if (seVe(i) && !mini) dibujaViajero(g, i, e.reloj);
      });
      g.restore();
    };
    /** Los puntos del final: cada uno cae de su hilo a su fila. */
    const dibujaPuntos = (g, cae) => {
      P.forEach((q, i) => {
        const o = entre(cae * 2 - (i / P.length) * 0.9, 0, 1);
        if (!o) return;
        g.globalAlpha = o * (seVe(i) ? 1 : 0.25);
        g.fillStyle = GR[q.l.k][2];
        g.beginPath();
        g.arc(mezcla(xFin - 10, q.x, o), mezcla(H_[i].at(-1)[1], q.y, o), r, 0, 7);
        g.fill();
        g.globalAlpha = 1;
      });
    };
    /** El camino ya medido, de hace ocho semanas a hoy. */
    const dibujaPasado = (g, pasado) => {
      const pas = PAS.map((v, i) => [xp(i), Y(v)]);
      g.save();
      g.beginPath();
      g.rect(0, 0, mezcla(m0.l, xHoy + 20, pasado), H);
      g.clip();
      curva(g, pas);
      g.strokeStyle = 'rgba(243,247,251,0.18)';
      g.lineWidth = mini ? 6 : 12;
      g.stroke();
      g.strokeStyle = '#f3f7fb';
      g.lineWidth = mini ? 2.2 : 4;
      g.stroke();
      for (const p of pas) {
        g.fillStyle = '#f3f7fb';
        g.beginPath();
        g.arc(p[0], p[1], mini ? 1.6 : 4, 0, 7);
        g.fill();
      }
      g.restore();
    };
    const dibujaHoy = (g, e) => puntoHoy(g, e, [xHoy, Y(0)], mini ? 6 : 11, 7, mini ? 4 : 7);
    const rotuloAbierta = (g, xa, ya) => {
      const x = xa + 14;
      const dias = tel ? `incompleta, ${ABIERTA.dias} ${ABIERTA.dias === 1 ? 'día' : 'días'}` : `semana incompleta, ${ABIERTA.dias} ${ABIERTA.dias === 1 ? 'día' : 'días'}`;
      escribe(g, soles(ABIERTA.precio), x, ya + (PA < 0 ? 10 : -17), { tam: tel ? 15 : 20, peso: 700 });
      escribe(g, dias, x, ya + (PA < 0 ? 26 : 0), { tam: G, peso: 600, color: N.suave });
    };
    /** La semana sin cerrar se ve en la primera escena y se va cuando salen los hilos. */
    const dibujaAbierta = (g, hilos) => {
      const xa = xHoy + (ABIERTA.dias / 7) * (xp(1) - xp(0)) + 14;
      const ya = Y(PA);
      const o = 1 - hilos * 2;
      g.save();
      g.globalAlpha = o;
      tramoAbierto(g, [xHoy, Y(0)], [xa, ya], 2.5, tel ? 5 : 7);
      g.restore();
      if (o > 0.5) rotuloAbierta(g, xa, ya);
    };
    const rotulosPrecio = (g) => {
      const baja = PAS[0] > 0;
      const debajo = baja || (PAS.at(-2) - PAS.at(-1) > 6 && PAS[0] < -15);
      escribe(g, soles(PRE.antes), xp(0) - 2, Y(PAS[0]) + (baja ? -14 : 24), { tam: tel ? 14 : 17, peso: 700 });
      escribe(g, soles(PRE.ahora), xHoy - 14, Y(0) + (debajo ? 34 : -20), { tam: tel ? 19 : 28, peso: 800, ancla: 'right', color: N.oro });
    };
    const rotulosHilos = (g, yb) => {
      escribe(g, tel ? '8 sem. después' : '8 semanas después', xFin + 10, yb, { tam: G, peso: 600, ancla: 'right', color: N.suave });
      if (!tel) escribe(g, AL_, xHoy, yb, { tam: G, peso: 700, ancla: 'center' });
      const estilo = { tam: tel ? 12.5 : 14, peso: 700, ancla: tel ? 'left' : 'center', color: '#dbe6ef' };
      const cuenta = tel ? `${CUENTA}, ${ninguna}` : `hilos: ${CUENTA} parecidas, ${ninguna}`;
      escribe(g, cuenta, tel ? xHoy - 20 : (xHoy + xFin) / 2, m0.t - 18, estilo);
    };
    const rotulosTiempo = (g, hilos) => {
      const yb = H - m0.b + (tel ? 20 : 24);
      escribe(g, tel ? 'hace 8 sem.' : 'hace 8 semanas', xp(0) - 4, yb, { tam: G, peso: 600, color: N.suave });
      if (hilos < 0.5) escribe(g, AL_, xHoy + (tel ? 18 : 0), yb, { tam: G, peso: 700, ancla: 'center' });
      if (hilos > 0.5) rotulosHilos(g, yb);
    };
    /** De cada 100, cuántas terminaron en cada grupo, al lado de sus puntos. */
    const rotulosCuentas = (g) => {
      const ys = alturasMedias(P);
      const orden = [2, 1, 0].filter((k) => ys[k] !== null);
      const y = separaCuentas(ys, orden, tel ? 46 : 64, m0.t + 14, H - m0.b - 14);
      for (const k of orden) {
        escribe(g, String(GR[k][3]), W - 10, y[k], { tam: tel ? 22 : 30, peso: 800, ancla: 'right', color: GR[k][2] });
        escribe(g, GR[k][0].toLowerCase(), W - 10, y[k] + (tel ? 14 : 18), { tam: tel ? 11 : 13, peso: 700, ancla: 'right' });
      }
      escribe(g, 'de cada 100', W - 10, m0.t - (tel ? 2 : 18), { tam: G, peso: 600, ancla: 'right', color: N.suave });
    };
    const rotulos = (g, m) => {
      if (PA !== null && m.hilos < 0.5) dibujaAbierta(g, m.hilos);
      rotulosPrecio(g);
      rotulosTiempo(g, m.hilos);
      if (m.cae > 0.5) rotulosCuentas(g);
    };
    const yo = {
      lienzo: true, corre: true, escena() { sobre = null; },
      toca(x, y) { let m = null; let d = 20; const gat = yo.api.ahora.gat > 0.5; if (!gat && (x < xHoy || yo.api.ahora.hilos < 0.5)) { sobre = null; return null; } if (gat) LIN.forEach((l, i) => l.v.forEach((v, n) => { const e = Math.hypot(ejes.x(n + 1) - x, ejes.y(v) - y); if (e < d) { d = e; m = i; } })); else H_.forEach((h, i) => { for (const p of h) { const e = Math.hypot(p[0] - x, p[1] - y); if (e < d) { d = e; m = i; } } const e = Math.hypot(P[i].x - x, P[i].y - y); if (e < d) { d = e; m = i; } }); sobre = m; if (m === null) return null; const l = LIN[m]; return `${l.a[0].toUpperCase()}${l.a.slice(1)}, desde el ${fecha(l.cuando)}: ocho semanas después, ${signo(l.v.at(-1))} %`; },
      dibuja(g, m, e) {
        if (m.gat > 0.02 && GA) {
          g.save();
          decide(g, entre(m.gat * 1.6 - 0.6, 0, 1), e);
          g.restore();
          if (m.gat > 0.5) return;
        }
        fondoNoche(g, W, H);
        if (!mini) dibujaEscala(g);
        if (m.hilos > 0.01) dibujaHilos(g, m, e);
        if (m.cae > 0.01) dibujaPuntos(g, m.cae);
        dibujaPasado(g, m.pasado);
        dibujaHoy(g, e);
        if (!mini) rotulos(g, m);
      },
    }; return yo;
  },
};
