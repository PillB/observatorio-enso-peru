// ¿Lo que anotó una persona ya está entre lo oficial? Para no contar dos veces lo mismo. Funciones puras: las usan la consola, antes de
// guardar, y el detalle de cada tema, cada vez que se dibuja (lo oficial puede llegar horas después que lo anotado).
//
// Solo sugiere. Dos cortes de agua en el mismo distrito pueden ser dos cortes: quien decide es la persona, y lo anotado no se suma nunca.
import { esEvento, temaDe } from './reciente.js';
import { danadaPorHuaico } from './temas.js';
import { ms } from './tiempo.js';

/** Hasta cuánto puede separarse la hora de un hecho de la que dio la fuente. Provisional: los reportes del COEN llegan uno o dos días después. */
const HOLGURA = 3 * 24 * 3600e3;
const CON_UBIGEO = new Set(['departamento', 'provincia', 'distrito']);
/** Cada daño y la familia oficial que lo cuenta, por peligro. */
const DANO = { fallecidos: 'fallecidos', desaparecidos: 'desaparecidos', heridos: 'heridos', damnificados: 'damnificados', afectados: 'afectados', viviendasDestruidas: 'viviendas-destruidas' };
const VICTIMAS = new RegExp(`^(${Object.values(DANO).join('|')})-(?:huaicos|lluvias)$`);

const familiaDe = (i) => i.familia ?? String(i.id).split(':')[0];

/** Cuántas cifras del código comparten dos lugares, si uno está dentro del otro; 0 si no. Todo el país solo se parece a todo el país. */
export function comparten(a, b) {
  if (a.nivel === 'nacional' || b.nivel === 'nacional') return a.nivel === b.nivel ? 1 : 0;
  if (!CON_UBIGEO.has(a.nivel) || !CON_UBIGEO.has(b.nivel)) return a.nivel === b.nivel && a.codigo === b.codigo ? 6 : 0;
  const [corto, largo] = [a.codigo, b.codigo].sort((x, y) => x.length - y.length);
  return largo.startsWith(corto) ? corto.length : 0;
}

/** Un hecho que empezó mucho antes que lo anotado, o que se supo mucho después, es otro. Sin la hora de inicio, lo que sigue abierto puede ser el mismo. */
function aLaVez(hecho, hora) {
  const t = ms(hora);
  if (!Number.isFinite(t)) return false;
  return t <= ms(hecho.corte) + HOLGURA && (!hecho.inicio || t >= ms(hecho.inicio) - HOLGURA);
}

/** Qué cuenta un hecho: lo que dicen sus daños y, si es de «Impacto humano», lo que nombra su texto («Dos fallecidos en…»). */
function queCuenta(hecho) {
  const suyos = Object.entries(DANO).filter(([k]) => Number.isInteger(hecho.danos?.[k])).map(([, f]) => f);
  if (hecho.dimension !== 'impacto') return suyos;
  const texto = `${hecho.hecho ?? ''} ${hecho.unidad ?? ''}`.toLowerCase();
  const dichos = [...suyos, ...Object.values(DANO).filter((f) => texto.includes(f.slice(0, 7)))];
  return dichos.length ? dichos : Object.values(DANO);
}
const cuentaDano = (cuenta, familia) => cuenta.includes(VICTIMAS.exec(familia)?.[1]);
/** Un huaico que cortó una vía está en lo oficial como vía cortada: es lo único que lista los huaicos ocurridos. */
const delMismoTema = (hecho, i) => esEvento(i) && (temaDe(i) === hecho.dimension || (hecho.dimension === 'quebradas' && danadaPorHuaico(i)));

/** El dato oficial, con lo que hace falta para compararlo; null si le falta el lugar o la hora: una fuente que cambió de forma no rompe la consola. */
function candidato(crudo) {
  if (!crudo?.id || !crudo.ambito?.codigo || !crudo.datosHasta) return null;
  return { ...crudo, familia: familiaDe(crudo) };
}

function parecido(hecho, i, cuenta) {
  if (hecho.referencia === i.id) return { i, exacto: true, cerca: 7 };
  if (i.estado === 'sin_dato' || (i.valor === 0 && !esEvento(i))) return null;
  const cerca = comparten(hecho.ambito, i.ambito);
  return cerca && aLaVez(hecho, i.datosHasta) && (delMismoTema(hecho, i) || cuentaDano(cuenta, i.familia)) ? { i, exacto: false, cerca } : null;
}

const porCercania = (a, b) => b.cerca - a.cerca || String(b.i.datosHasta).localeCompare(String(a.i.datosHasta)) || String(a.i.id).localeCompare(String(b.i.id));

/** Lo oficial que se parece a ``hecho``, lo más cercano primero: [{i, exacto, cerca}]. */
export function oficiales(hecho, indicadores) {
  const cuenta = queCuenta(hecho);
  return indicadores.map(candidato).filter(Boolean).map((i) => parecido(hecho, i, cuenta)).filter(Boolean).sort(porCercania);
}

/** Otros hechos anotados que pueden ser el mismo. ``id``: el del que se edita, que no se compara consigo. */
export const anotadosIguales = (hecho, otros, id = null) => otros.filter((o) => o.id !== id && o.situacion !== 'anulado' && o.dimension === hecho.dimension
  && comparten(hecho.ambito, o.ambito) && aLaVez(hecho, o.inicio ?? o.corte));
