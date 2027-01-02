// Revisa el documento de «Ruta de los alimentos» (tablero-cadenas/1) antes de dibujar nada. La página, las pruebas y quien lo publica llaman a esta
// misma revisión: dos copias de una regla se separan. La forma, campo por campo, está en docs/tablero/cadenas/contrato.md.
//
// Lo que cuida, por orden de daño: que una coincidencia no se lea como causa; que un pronóstico sin probar no se lea como probado;
// que lo que no se explica se vea; y que un hueco no sea un cero.
import { adaptacion } from './reglas-adaptacion.js';
import { arrastre } from './reglas-arrastre.js';
import { aviso } from './reglas-avisos.js';
import { enLima, exige, unicos } from './reglas-base.js';
import { bloqueos } from './reglas-bloqueos.js';
import { calendario } from './reglas-calendario.js';
import { camino } from './reglas-caminos.js';
import { basico } from './reglas-canasta.js';
import { cara } from './reglas-caras.js';
import { duracion } from './reglas-duracion.js';
import { aporte, clave, enlace, junto, respuesta, sinChoque } from './reglas-enlaces.js';
import { limite } from './reglas-limites.js';
import { menosLlega } from './reglas-menos-llega.js';
import { nodo, portada } from './reglas-nodos.js';
import { origen } from './reglas-origenes.js';
import { pronostico, yaPaso } from './reglas-pronosticos.js';
import { alza } from './reglas-alza.js';
import { repeticion } from './reglas-repeticiones.js';
import { riego } from './reglas-riego.js';
import { siembra } from './reglas-siembra.js';
import { sustituto } from './reglas-sustitutos.js';
import { aceituna } from './reglas-aceituna.js';
import { vuelta } from './reglas-vuelta.js';

/** Lo que la pantalla muestra habla de lo que pasa, no del trabajo: qué falta medir, qué se está probando o qué creemos va en ``motivo`` o en la
 *  documentación (lecturas.md), nunca en un texto que alguien lee al decidir. */
const TRABAJO = /todav[ií]a(?! ahí)|aún(?!\p{L})|aprob|en prueba|sin (medir|validar|revisar|firmar)|creemos|pendiente|validaci|revisad|firmad|provisional/iu;
const deNodo = (n) => [n.nombre, n.unidad, n.normal?.como, n.reciente?.variedad, n.reciente?.normal?.como, n.visitas?.variedad, n.fuente?.institucion];
const deCamino = (o) => [o.nombre, ...[...(o.cortes ?? []), ...(o.restringida ?? [])].flatMap((c) => [c.que, c.entre])];
const deLimite = (l) => [l.etapa, l.quePasa, l.enElPeru, l.cuidado, l.pierde?.por, l.casos?.lima?.paso?.frase, l.casos?.lima?.paso?.calor?.frase];
const deCaja = (c) => [c.nombre, c.unidad, c.dice, c.otrasVeces?.dice, c.esperado?.enSoles?.dice, c.porDuracion?.dice, c.porDuracion?.unidad, c.ultimo?.que, c.ultimo?.dice, c.ultimo?.sinElNino, ...(c.vuelve ?? []).map((v) => v.dice)];
/** De cada lista, o cosa suelta, qué textos se leen en la pantalla. */
const SE_LEE = {
  nodos: deNodo,
  enlaces: (e) => [e.frase, e.efecto?.por, e.efecto?.unidad],
  caminos: (c) => c.origenes.flatMap(deCamino),
  limites: deLimite,
  avisos: (x) => [x.frase],
  repeticiones: (x) => [x.frase, x.precio?.frase, x.ahora?.antes?.frase],
  sustitutos: (x) => Object.values(x.frases ?? {}),
  riego: (x) => Object.values(x.frases ?? {}),
  caras: (x) => Object.values(x.frases ?? {}),
  menosLlega: (x) => [x.frase, x.vuelve?.frase],
  bloqueos: (b) => [b.dias?.frase, b.semanas?.frase],
  duracion: (x) => (x.caminos ?? []).flatMap(({ caro: c }) => [c?.que, c?.usual, c?.fuente?.institucion, c?.cosecha?.dice, ...(c?.frases ?? [])]),
  calendario: (x) => [x.riesgo, x.piso, x.lima?.tope?.frase],
  siembra: (s) => [s.titulo, s.lluvia?.frase, s.calor?.frase, s.precio?.frase],
  adaptacion: (x) => x.hechos.flatMap((h) => [h.dice, ...h.cifras.map((c) => c.unidad)]),
  vuelta: (x) => x.renglones.flatMap((r) => [r.que, r.dice, r.evento, r.lugar, ...r.cifras.map((c) => c.unidad)]),
  arrastre: (x) => [x.quienes, ...x.columnas, ...x.cajas.flatMap(deCaja), ...x.flechas.map((f) => f.texto)],
};
const seMuestra = (doc) => Object.entries(SE_LEE).flatMap(([lista, textos]) => [doc[lista] ?? []].flat().flatMap(textos));
const sinTrabajo = (doc) => seMuestra(doc).forEach((t) => exige(!TRABAJO.test(t ?? ''), 'K12', `un texto para la pantalla habla del trabajo y no de lo que pasa: «${t}»`));

/** Devuelve el mismo documento si se puede usar; si no, falla con la regla y el lugar. */
export function revisa(doc) {
  portada(doc);
  const nodos = new Set(doc.nodos.map((n) => n.id));
  exige(nodos.size > 0 && nodos.size === doc.nodos.length && unicos(doc.enlaces.map((e) => e.id)), 'K2', 'no trae nodos, o repite un nodo o un vínculo');
  doc.nodos.forEach((n) => nodo(n, enLima(doc.generado)));
  exige(unicos(doc.origenes.map((o) => o.nodo)), 'K10', 'un nodo trae dos orígenes');
  doc.origenes.forEach((o) => origen(o, doc.nodos));
  exige(unicos(doc.caminos.map((c) => c.nodo)), 'K11', 'un nodo trae dos veces sus caminos');
  doc.caminos.forEach((c) => camino(c, doc));
  exige(unicos((doc.limites ?? []).map((l) => l.regla)), 'K13', 'un límite viene dos veces');
  (doc.limites ?? []).forEach((l) => limite(l, doc));
  [['avisos', aviso, 'K14'], ['repeticiones', repeticion, 'K15'], ['sustitutos', sustituto, 'K16'], ['basicos', basico, 'K17'], ['bloqueos', bloqueos, 'K19'], ['riego', riego, 'K20'], ['caras', cara, 'K21'], ['duracion', duracion, 'K22'], ['calendario', calendario, 'K24'], ['arrastre', arrastre, 'K25'], ['siembra', siembra, 'K26'], ['adaptacion', adaptacion, 'K27'], ['vuelta', vuelta, 'K28'], ['aceituna', aceituna, 'K29']].forEach(([lista, mira, regla]) => {
    const l = doc[lista] ?? [];
    exige(unicos(l.map((x) => x.id ?? x.departamento ?? x.alimento)), regla, `«${lista}» trae dos veces lo mismo`);
    l.forEach((x) => mira(x, doc));
  });
  if (doc.menosLlega) menosLlega(doc.menosLlega, doc);
  doc.enlaces.forEach((e) => enlace(e, nodos));
  // El que vale en un solo sentido no reparte cambios ni dibuja curvas: se aplicaría también al otro.
  const de = (...clases) => doc.enlaces.filter((e) => clases.includes(e.evidencia) && !e.sentido);
  const par = (e) => `${e.de}>${e.a}`, conCurva = new Set(de('efecto', 'estudio').map((e) => `${par(e)} ${e.evidencia}`)), probados = new Set(de('efecto').map(par));
  doc.juntos.filter((j) => j.claro).forEach((j) => probados.add(`${clave(j.a, j.b)}>${j.sobre}`));
  sinChoque(doc.enlaces);
  exige(unicos(doc.pronosticos.map((p) => p.nodo)), 'K7', 'un nodo trae dos pronósticos');
  doc.aportes.forEach((a) => aporte(a, probados, nodos));
  doc.pronosticos.forEach((p) => { pronostico(p, nodos, doc); yaPaso(p, doc); alza(p, doc); });
  doc.respuestas.forEach((r) => respuesta(r, conCurva));
  doc.juntos.forEach((j) => junto(j, nodos));
  sinTrabajo(doc);
  return doc;
}
