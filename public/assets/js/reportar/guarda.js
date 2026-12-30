// Los reportes y el borrador, en este navegador (IndexedDB: las imágenes no caben en localStorage). Nada sale de aquí solo.
// Si el navegador no deja guardar, se usa la memoria de la página y `seguro` queda en falso: la ventana lo avisa antes de escribir.

const pedido = (r) => new Promise((ok, mal) => { r.onsuccess = () => ok(r.result); r.onerror = () => mal(r.error); });
const hecho = (tx) => new Promise((ok, mal) => { tx.oncomplete = () => ok(); tx.onabort = tx.onerror = () => mal(tx.error); });

function abreBase() {
  return new Promise((ok, mal) => {
    const r = indexedDB.open('enso-reportes', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('reportes', { keyPath: 'id' }); r.result.createObjectStore('borrador'); };
    r.onsuccess = () => ok(r.result);
    r.onerror = () => mal(r.error);
    r.onblocked = () => mal(new Error('otra pestaña tiene abierta una versión anterior'));
  });
}

class EnBase {
  constructor(db) { this.db = db; this.seguro = true; db.onversionchange = () => db.close(); }

  tx(tiendas, modo, haz) {
    const tx = this.db.transaction(tiendas, modo);
    haz(tx);
    return hecho(tx);
  }

  async lista() { return pedido(this.db.transaction('reportes').objectStore('reportes').getAll()); }

  /** Todos o ninguno. `add` y no `put`: un número repetido falla y no pisa el que había. */
  agrega(reportes, quitaBorrador = false) {
    return this.tx(['reportes', 'borrador'], 'readwrite', (tx) => {
      reportes.forEach((r) => tx.objectStore('reportes').add(r));
      if (quitaBorrador) tx.objectStore('borrador').clear();
    });
  }

  borra(id) { return this.tx('reportes', 'readwrite', (tx) => tx.objectStore('reportes').delete(id)); }

  async borrador() {
    const t = this.db.transaction('borrador').objectStore('borrador');
    const [b, imagenes] = await Promise.all([pedido(t.get('actual')), pedido(t.get('imagenes'))]);
    return b ? { ...b, imagenes: imagenes || [] } : null;
  }

  /** Las imágenes van aparte y solo cuando cambian: cada tecla guarda el texto, no 800 KB. */
  ponBorrador(b, conImagenes = true) {
    return this.tx('borrador', 'readwrite', (tx) => {
      const t = tx.objectStore('borrador');
      if (!b) { t.clear(); return; }
      const { imagenes, ...resto } = b;
      t.put(resto, 'actual');
      if (conImagenes) t.put(imagenes, 'imagenes');
    });
  }
}

/** Lo mismo, solo mientras la página esté abierta. */
export class EnMemoria {
  constructor() { Object.assign(this, { seguro: false, m: new Map(), b: null }); }
  async lista() { return [...this.m.values()]; }
  async agrega(reportes, quitaBorrador = false) { reportes.forEach((r) => this.m.set(r.id, r)); if (quitaBorrador) this.b = null; }
  async borra(id) { this.m.delete(id); }
  async borrador() { return this.b; }
  async ponBorrador(b) { this.b = b; }
}

export async function abreGuarda() {
  try { return new EnBase(await abreBase()); } catch (e) { console.warn('Reportes: no se puede guardar en este navegador', e); return new EnMemoria(); }
}
