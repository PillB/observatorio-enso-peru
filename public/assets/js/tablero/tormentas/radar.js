// Qué dice el pronóstico de radar (`tablero-radar/1`) a una hora dada. Funciones puras: reciben el documento y la hora. Lo que nunca se
// confunde: «no se ve lluvia que llegue», «el radar no alcanza a ver de dónde viene» y «no hay imágenes».
import { corta } from '../../lib/lista.js';
import { ms, reloj } from '../tiempo.js';
import { diaDe, dura, MINUTO } from './lectura.js';

export const CIUDADES = [['PIU', 'Piura'], ['LIM', 'Lima']];
/** Lo que un radar no ve aunque esté dentro de su alcance: el de Lima está en los cerros y su haz cruza la ciudad a unos 3 km de altura. */
export const NO_VE = { LIM: 'Este radar está en los cerros, a 2880 m, y mira por encima de la ciudad: ve tormentas, no garúa ni lluvia de nubes bajas. Los ecos muy chicos y sueltos no se muestran, porque casi nunca son lluvia.' };
/** Lo normal son 10 a 25 minutos: el SENAMHI tarda unos 7 en publicarla (Lima, hasta 22) y se pide cada 10. */
export const ATRASADA = 45;
const RELOJ_CORRIDO = 5;
const SIN = 'Todavía no hay predicción con radar';
/** Hay imágenes, pero no se comprobó que lo que marcan sea lluvia (`sinComprobar`): no es que falte el dato ni que esté seco. */
const NO_CONFIABLE = 'Todavía no damos predicción con este radar: marca lluvia donde el satélite no ve ninguna.';

const entrada = (doc, clave) => doc?.radares.find((r) => r.clave === clave);
const conDia = (iso, ahora) => (diaDe(iso) === diaDe(new Date(ahora).toISOString()) ? reloj(iso) : `${reloj(iso)} del ${diaDe(iso)}`);

/** Si la entrada de un radar sirve ahora. `clase`: normal, demora, vencido o sin. */
export function vigencia(doc, clave, ahora) {
  if (doc?.sinComprobar?.includes(clave)) return { vale: false, clase: 'sin', texto: NO_CONFIABLE, sinComprobar: true };
  const r = entrada(doc, clave);
  if (!r) return { vale: false, clase: 'sin', texto: doc ? 'Este radar no tiene imágenes recientes.' : `${SIN}.` };
  const edad = Math.floor((ahora - ms(r.imagen)) / MINUTO), hora = conDia(r.imagen, ahora);
  if (edad < -RELOJ_CORRIDO) return { vale: false, clase: 'sin', texto: `La hora de este equipo está atrasada: la imagen es de las ${hora}, hora de Lima.` };
  if (ahora >= ms(r.venceEn)) return { vale: false, clase: 'vencido', texto: `Sin radar desde las ${hora}. No quiere decir que no llueva: mire el pronóstico por satélite, más abajo, y los avisos del SENAMHI.` };
  if (edad > ATRASADA) return { vale: true, clase: 'demora', texto: `Última imagen de radar: ${hora}, hace ${dura(edad)}. Está atrasada, y cada minuto dice menos.` };
  return { vale: true, clase: 'normal', texto: `Imagen de radar de las ${hora}, hace ${Math.max(0, edad)} minutos.` };
}

/** Pasado este rato desde la imagen, los estudios publicados casi no hallan ventaja sobre suponer que nada se mueve (docs/tormentas.md, D11). */
export const LEJOS = 60;
const mm = (x) => (x < 1 ? 'menos de 1 mm/h' : `hasta ${Math.round(x)} mm/h`);
/** Cuánto llueve. El radar de Lima da la fuerza del eco: en milímetros podría equivocarse al doble, así que ahí se dice con palabras. */
const eco = (x) => (x < 5 ? 'eco débil' : x < 20 ? 'eco fuerte' : 'eco muy fuerte');
const cuanto = (r, x) => (r.radar.deEco ? eco(x) : mm(x));

/** Cuándo llueve en un lugar según una de sus dos llegadas (`lluvia` o `fuerte`). La hora se dice como un rato: `hora` es la del medio, o null si ya llovía.
 * Lo que se vio va con la hora de la imagen: media hora después puede haberse ido. */
function llega(r, x, que, ahora, fin = `, ${cuanto(r, x.maximoMmH)}`) {
  if (x.yaLlueve) return { hora: null, texto: `a las ${reloj(r.imagen)} había ${que} cerca${fin}`, aclara: '' };
  const [a, b] = x.entre;
  if (ms(b) <= ahora) return { hora: null, texto: `habría llegado ${que} entre las ${reloj(a)} y las ${reloj(b)}${fin}`, aclara: '' };
  const rato = ms(a) <= ahora ? `en cualquier momento hasta las ${reloj(b)}` : `entre las ${reloj(a)} y las ${reloj(b)}`;
  const lejos = ms(x.hora) - ms(r.imagen) > LEJOS * MINUTO;
  return { hora: x.hora, texto: `${lejos ? 'podría llegar ' : ''}${que} ${rato}${fin}`, aclara: lejos ? '; a más de una hora de la imagen es poco seguro' : '' };
}

/** Si la lluvia común llega al menos media hora antes que la fuerte (con menos, es el borde de la misma tormenta), son dos noticias, y la primera es la más próxima y la más segura. Los dos ratos pueden tocarse:
 * cuanto más lejos, más anchos. */
const DOS_NOTICIAS = 30 * MINUTO;
const antes = (l) => Boolean(l.lluvia?.entre && l.fuerte.entre) && ms(l.fuerte.hora) - ms(l.lluvia.hora) >= DOS_NOTICIAS;

const dice = (estado, { hora, texto, aclara }) => ({ estado, hora, texto: texto + aclara });

function conLluvia(r, l, ahora) {
  if (!l.fuerte) return dice('lluvia', llega(r, l.lluvia, 'lluvia', ahora));
  const fuerte = llega(r, l.fuerte, 'lluvia fuerte', ahora);
  if (antes(l)) {
    const lluvia = llega(r, l.lluvia, 'lluvia', ahora, ''); // sin cuánto: el máximo de la entrada ya cuenta la fuerte que viene detrás
    return dice('fuerte', { ...fuerte, hora: lluvia.hora ?? fuerte.hora, texto: `${lluvia.texto}; después, ${fuerte.texto}` });
  }
  if (l.fuerte.yaLlueve || !l.lluvia?.yaLlueve) return dice('fuerte', fuerte);
  return dice('fuerte', { ...fuerte, hora: null, texto: `a las ${reloj(r.imagen)} ya llovía cerca; ${fuerte.texto}` });
}

/** Lo que se dice de un lugar (la ciudad o un distrito de la entrada `r`): primero la lluvia fuerte; si no, la que haya; si no, hasta qué hora no se ve ninguna, o que no se sabe. */
export function enLugar(r, l, ahora) {
  if (l.fuerte || l.lluvia) return conLluvia(r, l, ahora);
  if (ms(l.seSabeHasta) <= ahora) return { estado: 'sin', hora: null, texto: r.imagenes > 1 ? 'no se sabe: el aire que llega viene de donde el radar no alcanza a ver' : `todavía no se sabe: ${UNA_SOLA}` };
  return { estado: 'nada', hora: null, texto: `el radar no ve lluvia que llegue antes de las ${reloj(l.seSabeHasta)}` };
}

/** Los porcentajes que se pueden dar, por media hora: solo los que pasaron el examen (`habla`) y de lo que todavía no pasó. */
export function porcentajes(r, l, ventanas, ahora) {
  const que = r.habla.fuerte ? 'fuerte' : 'lluvia';
  return l.p[que].map((p, i) => ({ desde: new Date(ms(r.imagen) + ventanas[i][0] * MINUTO).toISOString(), hasta: new Date(ms(r.imagen) + ventanas[i][1] * MINUTO).toISOString(), p, que }))
    .filter((x) => x.p !== null && ms(x.hasta) > ahora);
}

const TENDENCIA = { crece: 'crecía', 'se debilita': 'se debilitaba', estable: 'seguía igual', 'recién aparece': 'recién aparecía' };

const UNA_SOLA = 'con una sola imagen no se ve hacia dónde va la lluvia';

/** Una mancha de lluvia en palabras, como estaba en la imagen: por eso va en pasado y quien la use dice antes la hora. */
export function describe(r, m) {
  const crece = TENDENCIA[m.tendencia], va = m.rumbo ? `iba al ${m.rumbo} a ${m.velocidadKmH} km/h` : r.imagenes > 1 ? 'casi no se movía' : '';
  const como = va ? `${va}, ${crece ?? 'todavía no se sabe si crece'}` : 'todavía no se sabe hacia dónde va ni si crece';
  return `${como}, ${cuanto(r, m.maximoMmH)} en ${m.areaKm2} km²`;
}

/** Las que llevan flecha en el mapa: con más, no se lee ninguna. */
export const conFlecha = (r) => corta(r.manchas, 15);

/** Qué lista es la de las manchas y dónde está lo que no trae: el documento manda las más intensas, el mapa pinta todas. */
export function listaDeManchas(r) {
  const { length } = r.manchas, faltan = r.manchasVistas - length, flechas = conFlecha(r);
  return { titulo: faltan ? `Las ${length} más intensas de ${r.manchasVistas} manchas` : `Las ${length} manchas`,
    nota: [flechas.faltan ? `En la imagen llevan flecha las ${flechas.van.length} más intensas.` : '', faltan ? `${faltan === 1 ? 'La otra solo está pintada' : `Las otras ${faltan} solo están pintadas`} en el mapa.` : ''].filter(Boolean).join(' ') };
}

/** De cuántas capitales de distrito no se sabe a esta hora. Cada media hora son más: el aire que llega viene cada vez de más lejos. */
const enCurso = (r, ventanas, ahora) => ventanas.slice(0, -1).filter(([, fin]) => ms(r.imagen) + fin * MINUTO <= ahora).length;
export const cuantosSinSaber = (r, ventanas, ahora) => r.distritosSinSaber[enCurso(r, ventanas, ahora)];

/** Cuando ningún distrito tiene lluvia ni la espera: hasta qué hora se sabe. De unos se sabe por un rato y de otros hasta el final. */
export function ningunoConLluvia(r, ventanas, ahora) {
  const i = enCurso(r, ventanas, ahora), n = r.distritosSinSaber[i], resto = r.distritosVistos - n, hastaElFin = r.distritosVistos - r.distritosSinSaber.at(-1);
  if (!resto) return '';
  const a = (k) => reloj(new Date(ms(r.imagen) + ventanas[k][1] * MINUTO).toISOString()), fin = ventanas.length - 1, todos = resto === hastaElFin;
  const mas = !todos && hastaElFin ? ` (en ${hastaElFin} de ellas, antes de las ${a(fin)})` : '';
  return `En ninguna de las ${n ? `otras ${resto}` : resto} capitales de distrito a su alcance se veía lluvia cerca, ni se ve llegar antes de las ${a(todos ? fin : i)}${mas}.`;
}

/** Lo mismo en una frase, con su porqué; vacía si se sabe de todas. */
export function sinSaber(r, n) {
  if (!n) return '';
  const porque = r.imagenes > 1 ? 'están detrás de un cerro, o el aire les llega de donde el radar no alcanza a ver' : UNA_SOLA;
  return n === r.distritosVistos ? `De las ${n} capitales de distrito a su alcance no se sabe si llegará lluvia: ${porque}.` : `De ${n} de las ${r.distritosVistos} capitales de distrito a su alcance no se sabe: ${porque}.`;
}

/** Cuánto acierta: la cuenta y no una fracción, que con pocos casos parecería que acierta siempre. Con pocos días se dice, y sin medir también. */
export function acierta(r) {
  const a = r.aciertos;
  if (!a) return 'Todavía no está medido cuánto acierta. Sirve para ver hacia dónde va la lluvia, no para decidir solo con esto.';
  if (!a.dijo && !a.llegaron) return `En ${a.dias} días de imágenes no hubo lluvias suficientes para medir cuánto acierta.`;
  const minutos = a.minutosDeError ? ` La hora falló por ${a.minutosDeError[0]} minutos o menos la mitad de las veces.` : '';
  return `En ${a.dias} días de imágenes, ${a.diasConLlegadas} con lluvia que llegó a algún distrito: llegadas anunciadas, ${a.dijo}, y se cumplieron ${a.dijoYLlego}; llegadas que hubo, ${a.llegaron}, y había anunciado ${a.dijoYLlego}. Se cuentan, cada media hora, las capitales de distrito que el radar alcanza a ver.${minutos}`;
}

/**
 * Lo que dice el radar de Piura o de Lima en una línea, para otras pantallas. `doc`: GET /api/tablero/radar, o null.
 * `{ texto, hay, hora, vale, detalle: [{ nombre, valor }] }`: `hay` es si se ve o se espera lluvia; `hora`, cuándo empezaría, en el medio del rato que dice `texto` (null si ya llovía en la imagen).
 */
export function enCiudad(doc, clave, ahora) {
  const v = vigencia(doc, clave, ahora), r = entrada(doc, clave);
  if (!v.vale) return { texto: v.clase === 'vencido' ? `Sin radar desde las ${conDia(r.imagen, ahora)}` : v.texto.replace(/\.$/, ''), hay: false, hora: null, vale: false, detalle: [] };
  const l = enLugar(r, r.ciudad, ahora), [m] = r.manchas, nose = cuantosSinSaber(r, doc.ventanas, ahora);
  const detalle = [{ nombre: 'Imagen', valor: reloj(r.imagen) }, ...(m ? [{ nombre: `La lluvia más intensa, a las ${reloj(r.imagen)}`, valor: describe(r, m) }] : []), { nombre: 'Distritos con lluvia o por llegar', valor: `${r.distritos.length} de ${r.distritosVistos}${nose ? `; de ${nose} no se sabe` : ''}` }];
  if (NO_VE[clave]) detalle.push({ nombre: 'Qué no ve', valor: NO_VE[clave] });
  return { texto: l.texto[0].toUpperCase() + l.texto.slice(1), hay: ['fuerte', 'lluvia'].includes(l.estado), hora: l.hora, vale: true, detalle };
}
