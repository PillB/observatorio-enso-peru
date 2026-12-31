// Volver a probar un reporte: abrir la pantalla donde pasó, anotar qué publicación se vio y decir cómo quedó.
import { RESULTADOS } from './reportes-estados.js';
import { aUtc, cuando, h } from './tablero-piezas.js';

const SITIO = new URL('../', import.meta.url);

const CON_AREA = ['zona', 'memoria']; // las demás llaman «dep» al lugar
/** La pantalla del reporte, con sus filtros y, si la persona lo compartió, su lugar. Todo sale de listas cerradas (reportar/reporte.js). */
export const pantallaDe = ({ vista, filtros, lugar }) => {
  const u = new URL(SITIO), q = new URLSearchParams({ ...filtros, ...(lugar ? { [CON_AREA.includes(vista) ? 'area' : 'dep']: lugar } : {}) }).toString();
  u.hash = `#/${vista || ''}${q && `?${q}`}`;
  return u.href;
};

/** La hora de la publicación que muestra el sitio ahora, en UTC, o '' si no se pudo saber. */
export async function publicadaAhora() {
  try {
    const r = await fetch(new URL('data/dashboard.json', SITIO), { cache: 'no-cache' });
    return r.ok ? new Date((await r.json()).generatedAt).toISOString().replace(/\.\d{3}Z$/, 'Z') : '';
  } catch { return ''; }
}

const campo = (rotulo, control) => h('label', {}, rotulo, control);
const opcion = ([id, nombre]) => h('label', { class: 'r-opcion' }, h('input', { type: 'radio', name: 'resultado', value: id }), nombre);

const PIDE = {
  sitio: ({ hora }) => `El arreglo se ve en las publicaciones desde ${cuando(hora)}.`,
  dato: ({ hora, que }) => `Se corrigió el dato: ${que}. Mire que en la pantalla su hora sea ${cuando(hora)} o posterior.`,
};

/** El formulario. `envia(ruta, datos, control)` guarda y vuelve a pintar el reporte. */
export function volverAProbar(r, envia) {
  const deDato = r.arreglo.tipo === 'dato', visto = h('p', { role: 'status' });
  let publicada = '';
  const abre = async () => {
    visto.textContent = 'Viendo qué publicación es…';
    publicada = await publicadaAhora();
    visto.textContent = publicada ? `Va a ver la publicación de ${cuando(publicada)}.` : 'No se pudo saber qué publicación es. Revise la conexión y ábrala otra vez.';
  };
  const f = h('form', { class: 'r-paso', onsubmit: (ev) => {
    ev.preventDefault();
    const x = f.elements;
    envia('prueba', { vuelta: r.arreglo.vuelta, resultado: x.resultado.value, publicada, dato: x.dato?.value ? aUtc(x.dato.value) : '', nota: x.nota.value }, f);
  } },
  h('p', {}, PIDE[r.arreglo.tipo](r.arreglo)),
  h('p', {}, h('a', { class: 'btn', href: pantallaDe(r.contexto), target: '_blank', rel: 'noopener', onclick: abre }, 'Abrir la pantalla del reporte')), visto,
  h('fieldset', {}, h('legend', {}, 'Qué pasó al probar'), RESULTADOS.map(opcion)),
  deDato && campo('Qué hora dice el dato en la pantalla (hora de Lima)', h('input', { name: 'dato', type: 'datetime-local' })),
  campo('Qué vio (opcional). Lo leen quienes supervisan', h('textarea', { name: 'nota', rows: 2, maxlength: 1000 })),
  h('div', { class: 'gc-actions' }, h('button', { type: 'submit', class: 'btn btn-primary' }, 'Guardar la prueba')));
  return [h('h3', {}, 'Volver a probar'), f];
}

const RESULTADO = Object.fromEntries(RESULTADOS);
/** Una prueba en la historia. */
export const dichoPrueba = (d) => `${d.mia ? 'Su prueba' : 'Prueba'}: ${RESULTADO[d.resultado]}${d.vale ? '' : ', viendo algo anterior al arreglo: no cuenta'}.${d.nota ? ` ${d.nota}` : ''}`;
