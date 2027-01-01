// Redibujar sin molestar a quien lee. La pantalla se arma entera cada minuto, pero en la página solo se cambia lo que cambió:
// lo demás son los mismos elementos de antes, con su desplazamiento, su foco, lo desplegado y el texto seleccionado.

/** Lo que distingue a un elemento de su vecino: su id, su enlace o su primer data-. */
const clave = (n) => [...(n.attributes || [])].find((a) => a.name === 'id' || a.name === 'href' || a.name.startsWith('data-'));
const nombre = (n) => { const a = clave(n); return `${n.nodeName} ${a ? `${a.name}=${a.value}` : ''}`; };

/** Una barra que la persona ya arrastró deja de hacerle caso a su atributo: sin esto, el botón de la semana siguiente cambiaba la página y no la perilla. */
const corre = (viejo, name, value) => { if (name === 'value' && viejo.type === 'range') viejo.value = value; };
function atributos(viejo, nuevo) {
  for (const { name } of [...viejo.attributes]) if (name !== 'open' && !nuevo.hasAttribute(name)) viejo.removeAttribute(name); // ``open``: lo abrió la persona
  for (const { name, value } of [...nuevo.attributes]) if (viejo.getAttribute(name) !== value) { viejo.setAttribute(name, value); corre(viejo, name, value); }
}

function iguala(viejo, nuevo) {
  if (viejo.isEqualNode(nuevo)) return;
  if (nombre(viejo) !== nombre(nuevo)) viejo.replaceWith(nuevo);
  else if (viejo.nodeType !== 1) viejo.nodeValue = nuevo.nodeValue;
  else { atributos(viejo, nuevo); if (!nuevo.hasAttribute('data-aparte')) hijos(viejo, nuevo); } // ``data-aparte``: lo llena otro, como el mapa
}

/** Deja a ``viejo`` con los hijos de ``nuevo``, tocando solo los que difieren. */
export function hijos(viejo, nuevo) {
  const antes = [...viejo.childNodes], ahora = [...nuevo.childNodes];
  ahora.forEach((n, k) => (antes[k] ? iguala(antes[k], n) : viejo.append(n)));
  for (const n of antes.slice(ahora.length)) n.remove();
}

/** Cómo volver a encontrar el elemento con foco si hubo que reemplazarlo. */
function marcaDe(raiz, el) {
  const a = el && raiz.contains(el) ? clave(el) : null;
  return a ? `[${a.name}="${CSS.escape(a.value)}"]` : null;
}

export function pintor(raiz, doc = document) {
  let antes = null;
  return {
    borra() { antes = null; raiz.replaceChildren(); },
    /** Lleva la página a ``html``. Dice si cambió algo. */
    pinta(html) {
      if (html === antes) return false;
      antes = html;
      const caja = doc.createElement('template'), foco = marcaDe(raiz, doc.activeElement);
      caja.innerHTML = html;
      hijos(raiz, caja.content);
      if (foco && !raiz.contains(doc.activeElement)) raiz.querySelector(foco)?.focus({ preventScroll: true });
      return true;
    },
  };
}
