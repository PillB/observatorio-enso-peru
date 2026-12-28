// Modo sala: la pantalla de un televisor que nadie toca. Letra que se lee desde lejos y, para que entre, menos filas: primero
// las de más nivel. Cambia de pantalla cada 30 s, se puede pausar, guarda los controles mientras nadie mueve el mouse, y
// avisa 15 minutos antes de que venza la sesión para que alguien ingrese de nuevo antes de la reunión. Como nadie lo toca,
// vuelve solo: tras un corte de luz, si quedó en pausa o si alguien dejó una ventana abierta.
import { PALABRA } from './cifras.js';
import { rangoDe, sinColor } from './modelo1.js';
import { AL_MENOS } from './paneles.js';
import { reloj as horaDe } from './tiempo.js';

export const CADA_PANTALLA = 30e3;
export const AVISO_ANTES = 15 * 60e3;
/** Cuánto siguen a la vista los controles después de mover el mouse o tocar una tecla. */
export const A_LA_VISTA = 4e3;
/** Sin mouse ni teclado este tiempo, una pausa o una ventana abierta es algo que alguien dejó y se fue. */
export const ABANDONO = 15 * 60e3;
/** En este navegador, si el televisor estaba en modo sala. Sin cuenta ni datos. */
export const RECUERDO = 'tablero-sala';

// --- Qué entra -----------------------------------------------------------------------------------------------------

/** Cuántas líneas de cada lista entran a 1920 × 1080 con ninguna letra menor de 24 px. */
export const ENTRAN = { filas: 5, tarjetas: 2, lluvia: 3, zonas: 2, medidas: 2 };

/** Primero el nivel confirmado; después, lo que calló estando alto; después lo que tiene algo que decir, y al final los
 * huecos. A igual peso, el orden de siempre. */
const peso = (f) => rangoDe(f) * 10 + (f.antes?.rango || 0) + (f.chip === 'sin_dato' ? 0 : 0.5);

const enNivel = (r) => PALABRA[r].toLowerCase();
/** Qué se dice de una fila que no entró; '' si no hay nada que advertir. Lo que no se sabe también se dice. */
function advierte(f) {
  if (rangoDe(f)) return `en ${enNivel(rangoDe(f))}`;
  if (f.chip === 'sin_dato') return 'sin dato';
  if (f.chip !== 'atrasado') return '';
  return f.antes?.rango ? `sin actualizar desde ${enNivel(f.antes.rango)}` : 'sin actualizar';
}

/** «ENFEN: Alerta de El Niño Costero». No tiene color, así que ninguna cuenta de niveles lo diría. */
const estados = (f) => sinColor(f.lista).map((i) => `${f.titulo}: ${i.nivel.texto}${i.estado === 'vigente' ? '' : ', sin actualizar'}`);
/** ¿De la fila no hay nada más que decir que su estado? Si otra fuente le da un nivel o le falta, también se cuenta. */
const soloEstado = (f) => sinColor(f.lista).length > 0 && !rangoDe(f) && !f.antes?.rango && f.chip !== 'sin_dato';

function cuentan(filas) {
  if (!filas.length) return [];
  const cuenta = new Map();
  for (const dice of filas.map(advierte).filter(Boolean)) cuenta.set(dice, (cuenta.get(dice) || 0) + 1);
  const quienes = filas.length === 1 ? 'Otro tema' : `Otros ${filas.length} temas`;
  return [`${quienes}: ${[...cuenta].map(([dice, n]) => `${n} ${dice}`).join(', ') || 'ninguno en aviso'}`];
}

/** Lo que no entró, sin esconder un estado, un nivel ni un hueco: «ENFEN: Alerta de El Niño Costero. Otros 4 temas: 1 en rojo, 2
 * sin dato». `filas` viene ordenada. */
export const otros = (filas) => [...filas.flatMap(estados), ...cuentan(filas.filter((f) => !soloEstado(f)))].join('. ');

/** Lo que se dibuja en la sala, a partir de lo que se dibuja siempre. ``menos``: las filas que hoy no entran. */
export function paraSala(v, menos = 0) {
  const filas = [...v.filas].sort((a, b) => peso(b) - peso(a)), entran = Math.max(AL_MENOS, ENTRAN.filas - menos);
  return {
    ...v, filas: filas.slice(0, entran), otros: otros(filas.slice(entran)), contraste: { ...v.contraste, caben: ENTRAN.tarjetas },
    // Las listas van enteras: quien las dibuja corta, y así dice de cuántas.
    caben: { tabla: ENTRAN.lluvia, zonas: ENTRAN.zonas, medidas: ENTRAN.medidas },
  };
}

// --- El modo -------------------------------------------------------------------------------------------------------

export function sala({ redibuja, expira, pantalla, hora = Date.now, almacen = () => localStorage, loc = location, doc = document, reloj = globalThis }) {
  let activo = false, pausa = null, uso = 0, turno = null, quieto = null, completa = false, donde = ''; // `pausa`: desde qué hora
  let seVe = true, recordo = false; // `seVe`: si están las pantallas, y no el ingreso o una página pública
  const raiz = doc.documentElement;
  const usa = (f) => { try { return f(almacen()); } catch { return null; } }; // almacenamiento bloqueado: funciona sin recuerdo

  /** Lo que alguien dejó en pausa o abierto y se fue: si no se suelta, el televisor muestra lo mismo todo el día. */
  function suelta() {
    doc.querySelector('dialog[open]')?.close();
    if (pausa === null) return;
    pausa = null;
    redibuja();
  }

  function gira() {
    if (!seVe) return;
    if (hora() - uso >= ABANDONO) suelta();
    if (pausa !== null || doc.querySelector('dialog[open]')) return;
    loc.hash = pantalla() === 1 ? '#/viene' : '#/';
  }

  /** Alguien está ahí: los controles vuelven y se guardan solos. */
  function despierta() {
    if (!activo || !seVe) return;
    uso = hora();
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

  function pone(si) {
    activo = si;
    pausa = null;
    completa = false;
    reloj.clearInterval(turno);
    turno = activo ? reloj.setInterval(gira, CADA_PANTALLA) : null;
    viste();
  }

  /** Letra de televisor y controles que se guardan, solo donde está el botón para salir de la sala. */
  function viste() {
    raiz.classList.toggle('tb-sala', activo && seVe);
    raiz.classList.toggle('tb-quieta', false);
    reloj.clearTimeout(quieto);
    despierta();
  }

  function cambia() {
    pone(!activo);
    usa((a) => (activo ? a.setItem(RECUERDO, '1') : a.removeItem(RECUERDO)));
    if (activo) raiz.requestFullscreen?.()?.catch(() => {}); // sin permiso, sigue en la ventana
    else if (doc.fullscreenElement) doc.exitFullscreen();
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

  /** Lo que hay que saber de lejos: que no está girando, y los minutos que quedan de sesión. */
  function avisos(ahora) {
    const quedan = (expira() ?? Infinity) - ahora;
    const lista = pausa === null ? [] : [`En pausa desde las ${horaDe(new Date(pausa).toISOString())}: no cambia de pantalla. Sigue sola tras ${ABANDONO / 60e3} minutos sin uso.`];
    if (quedan <= 0 || quedan > AVISO_ANTES) return lista;
    return [...lista, `La sesión vence en ${Math.ceil(quedan / 60e3)} min. Salga e ingrese de nuevo para no perder los datos internos.`];
  }

  return {
    activo: () => activo, pausado: () => pausa !== null, cambia, avisos,
    pausa() { pausa = pausa === null ? hora() : null; redibuja(); },
    /** Se ven las pantallas, o el ingreso o una página pública, donde la sala espera: ahí no hay con qué salir de ella. La
     * primera vez que se ven, un televisor que se recargó o al que se le cortó la luz vuelve a la sala, sin pantalla
     * completa: el navegador la da solo a quien toca algo. */
    sigue(ve) {
      if (ve !== seVe) { seVe = ve; viste(); }
      if (!ve || recordo) return;
      recordo = true;
      if (usa((a) => a.getItem(RECUERDO)) === '1') pone(true);
    },
  };
}
