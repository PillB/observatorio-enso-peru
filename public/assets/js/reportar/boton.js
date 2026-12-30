// El botón «Reportar un problema» del modo de pruebas. La ventana se descarga recién al tocarlo.
import { apagaPruebas } from '../lib/pruebas.js';
import { dropPreviewParams } from '../sitio.js';

function estilo() {
  const l = document.createElement('link');
  l.rel = 'stylesheet';
  l.href = new URL('../../css/reportar.css', import.meta.url).href;
  document.head.append(l);
}

/** Ctrl + Alt + Q, también en Mac: ahí ⌘ + ⌥ + Q cierra el navegador. En Windows, Ctrl + Alt es AltGr: si la tecla escribió otra letra («@» en un teclado alemán), no se toma. */
export function esAtajo(e, mac) {
  if (!e.ctrlKey || e.metaKey || !e.altKey || e.repeat || e.isComposing) return false;
  if (e.key.toLowerCase() === 'q') return true;
  return e.code === 'KeyQ' && (mac || [...e.key].length !== 1);
}

/** `lee()` da lo que se ve ahora: { sitio, publicada, codigo }. */
export function ponBoton(lee) {
  estilo();
  const b = document.createElement('button');
  b.type = 'button';
  b.id = 'rep-boton';
  b.className = 'btn';
  b.textContent = 'Reportar un problema';
  b.setAttribute('aria-haspopup', 'dialog');
  document.body.append(b);
  document.body.classList.add('rep-pruebas');
  const ctl = new AbortController();
  // También de la dirección: si quedara «?pruebas=1», recargar lo volvería a encender.
  const apaga = () => { apagaPruebas(); dropPreviewParams(['pruebas']); ctl.abort(); b.remove(); document.body.classList.remove('rep-pruebas'); };
  let abriendo = false;
  const abre = async () => {
    if (abriendo || document.querySelector('dialog[open], .rep-barra')) return;
    abriendo = true;
    try {
      const { abreVentana } = await import('./ventana.js');
      await abreVentana({ lee, boton: b, apaga });
    } catch (e) {
      console.warn(e);
      b.textContent = 'No se pudo abrir. Reintentar';
    } finally { abriendo = false; }
  };
  b.addEventListener('click', abre);
  const mac = /mac|iphone|ipad/i.test(navigator.platform || '');
  addEventListener('keydown', (e) => { if (esAtajo(e, mac)) { e.preventDefault(); abre(); } }, { signal: ctl.signal });
}
