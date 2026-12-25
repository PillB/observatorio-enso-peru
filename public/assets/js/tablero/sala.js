// Modo sala: la pantalla de un televisor que nadie toca. Letra que se lee desde lejos y, para que entre, menos filas: primero
// las de más nivel. Cambia de pantalla cada 30 s, se puede pausar, guarda los controles mientras nadie mueve el mouse, y
// avisa 15 minutos antes de que venza la sesión para que alguien ingrese de nuevo antes de la reunión.
import { PALABRA } from './cifras.js';

export const CADA_PANTALLA = 30e3;
export const AVISO_ANTES = 15 * 60e3;
/** Cuánto siguen a la vista los controles después de mover el mouse o tocar una tecla. */
export const A_LA_VISTA = 4e3;

// --- Qué entra -----------------------------------------------------------------------------------------------------

/** Cuántas líneas de cada lista entran a 1920 × 1080 con ninguna letra menor de 24 px. */
export const ENTRAN = { filas: 5, tarjetas: 2, lluvia: 3, zonas: 2, medidas: 2 };

const rango = (f) => (/^r[1-3]$/.test(f.chip) ? Number(f.chip[1]) : 0);
/** Primero el nivel confirmado; después, lo que calló estando alto; después lo que tiene algo que decir, y al final los
 * huecos. A igual peso, el orden de siempre. */
const peso = (f) => rango(f) * 10 + (f.antes?.rango || 0) + (f.chip === 'sin_dato' ? 0 : 0.5);

/** Lo que no entró, sin esconder un nivel: «Otros 5 temas: 2 en rojo, 1 en naranja». */
function otros(filas) {
  if (!filas.length) return '';
  const cuenta = [3, 2, 1].map((r) => [filas.filter((f) => rango(f) === r).length, r]).filter(([n]) => n);
  return `Otros ${filas.length} temas: ${cuenta.map(([n, r]) => `${n} en ${PALABRA[r].toLowerCase()}`).join(', ') || 'ninguno en aviso'}`;
}

/** Lo que se dibuja en la sala, a partir de lo que se dibuja siempre. */
export function paraSala(v) {
  const filas = [...v.filas].sort((a, b) => peso(b) - peso(a));
  return {
    ...v, filas: filas.slice(0, ENTRAN.filas), otros: otros(filas.slice(ENTRAN.filas)), contraste: { ...v.contraste, caben: ENTRAN.tarjetas },
    tabla: v.tabla.slice(0, ENTRAN.lluvia), zonas: v.zonas.slice(0, ENTRAN.zonas), caben: { medidas: ENTRAN.medidas },
  };
}

// --- El modo -------------------------------------------------------------------------------------------------------

export function sala({ redibuja, expira, pantalla, loc = location, doc = document, reloj = globalThis }) {
  let activo = false, pausado = false, turno = null, quieto = null, completa = false, donde = '';
  const raiz = doc.documentElement;

  function gira() {
    if (pausado || doc.querySelector('dialog[open]')) return;
    loc.hash = pantalla() === 1 ? '#/viene' : '#/';
  }

  /** Alguien está ahí: los controles vuelven y se guardan solos. */
  function despierta() {
    if (!activo) return;
    raiz.classList.toggle('tb-quieta', false);
    reloj.clearTimeout(quieto);
    quieto = reloj.setTimeout(() => raiz.classList.toggle('tb-quieta', true), A_LA_VISTA);
  }

  /** Al cambiar de pantalla el navegador manda un «mousemove» aunque el mouse esté quieto: solo cuenta si cambió de lugar. */
  function mueve(ev) {
    const aqui = `${ev.screenX},${ev.screenY}`;
    if (aqui === donde) return;
    donde = aqui;
    despierta();
  }

  function cambia() {
    activo = !activo;
    pausado = completa = false;
    raiz.classList.toggle('tb-sala', activo);
    raiz.classList.toggle('tb-quieta', false);
    reloj.clearInterval(turno);
    reloj.clearTimeout(quieto);
    turno = activo ? reloj.setInterval(gira, CADA_PANTALLA) : null;
    if (activo) raiz.requestFullscreen?.()?.catch(() => {}); // sin permiso, sigue en la ventana
    else if (doc.fullscreenElement) doc.exitFullscreen();
    despierta();
    redibuja();
  }

  /** Quien sale de pantalla completa con Escape quiere dejar la sala, no quedarse con ella en una ventana. */
  function alCambiarPantalla() {
    if (doc.fullscreenElement) completa = true;
    else if (activo && completa) cambia();
  }

  doc.addEventListener('fullscreenchange', alCambiarPantalla);
  doc.addEventListener('mousemove', mueve);
  for (const t of ['pointerdown', 'keydown']) doc.addEventListener(t, despierta);

  /** Lo que hay que saber antes de que se apague: minutos que quedan de sesión. */
  function avisos(ahora) {
    const quedan = (expira() ?? Infinity) - ahora;
    if (quedan <= 0 || quedan > AVISO_ANTES) return [];
    return [`La sesión vence en ${Math.ceil(quedan / 60e3)} min. Salga e ingrese de nuevo para no perder los datos internos.`];
  }

  return { activo: () => activo, pausado: () => pausado, cambia, avisos, pausa() { pausado = !pausado; redibuja(); } };
}
