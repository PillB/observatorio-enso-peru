// Pide el estado del tablero cada 60 s, en pausa mientras nadie mira, y conserva lo último válido de cada documento.
//
// Los documentos viven solo en la memoria de la página: nada interno se guarda en el navegador. Si la sesión vence, lo
// interno se borra también de la memoria; lo externo y la proyección, que salen de fuentes públicas, siguen a la vista
// con su hora.

export const CADA = 60e3;
/** Lo que dura una sesión. Sin respuesta del servidor por más tiempo, nadie puede decir que siga abierta. */
export const SESION = 12 * 3600e3;
const ESQUEMAS = { externo: 'tablero-externo/1', interno: 'tablero-interno/1', prospectiva: 'tablero-prospectiva/1' };
export const vacio = () => ({ externo: null, interno: null, prospectiva: null });

/** Une lo que llegó con lo que había. Un documento de otra versión no se interpreta: queda el anterior y un aviso. */
export function aceptar(antes, llego) {
  const docs = { ...antes }, raros = [];
  for (const [nombre, esquema] of Object.entries(ESQUEMAS)) {
    const doc = llego?.[nombre];
    if (!doc) continue; // null: nunca llegó, o el servidor no lo tiene ahora
    if (doc.schema === esquema) docs[nombre] = doc;
    else raros.push(nombre);
  }
  return { docs, raros };
}

/**
 * Un consultor con todo lo del navegador inyectado, para probarlo con reloj simulado.
 *   pide(etag) → Response; visible() → bool; expira() → hora en que vence la sesión, o null
 *   avisa(estado) recibe {docs, raros, fallo, sesion, porque, desfase, ultima, vista}; ``porque``: «vencida» o «permiso»
 * ``vista``: hora del servidor de lo último que llegó bien. ``ultima``, la del equipo, solo mide cuánto pasó.
 * ``desfase``: cuánto se adelanta el reloj del servidor al del equipo; el televisor de una sala puede tener mal la hora.
 */
export function consultor({ pide, visible, avisa, expira = () => null, ahora = Date.now, cada = CADA, reloj = globalThis }) {
  let e = { docs: vacio(), raros: [], fallo: null, sesion: false, porque: null, desfase: 0, ultima: null, vista: null };
  let quien = 0; // cambia al salir: una respuesta que venía en camino ya no es de esta sesión
  let etag = null, turno = null, enCurso = false, activo = false, ultimoPedido = -Infinity;

  const cambia = (x) => { e = { ...e, ...x }; avisa(e); };

  function sinSesion(porque) {
    activo = false; // sin sesión no se pregunta más: vuelve a empezar quien ingresa
    etag = null;
    cambia({ docs: { ...e.docs, interno: null }, sesion: false, porque, fallo: null });
  }

  /** Lo interno se oculta a su hora aunque no haya red o el servidor falle: un televisor puede quedar así toda la noche. */
  function caduca() {
    const vencio = ahora() + e.desfase >= (expira() ?? Infinity) || ahora() - (e.ultima ?? Infinity) >= SESION;
    if (e.docs.interno && vencio) sinSesion('vencida');
  }

  async function conDatos(r, mia) {
    const llego = await r.json();
    if (mia !== quien) return;
    const { docs, raros } = aceptar(e.docs, llego);
    etag = r.headers.get('ETag');
    cambia({ docs, raros, fallo: null, sesion: true, ultima: ahora(), vista: ahora() + e.desfase });
  }

  async function atiende(r, mia) {
    if (mia !== quien) return undefined;
    const hora = Date.parse(r.headers.get('Date') || '');
    if (Number.isFinite(hora)) e.desfase = Math.abs(hora - ahora()) > 5000 ? hora - ahora() : 0;
    if (r.status === 401) return sinSesion('vencida');
    if (r.status === 403) return sinSesion('permiso');
    if (r.status === 304) return cambia({ fallo: null, sesion: true, ultima: ahora(), vista: ahora() + e.desfase });
    if (!r.ok) return cambia({ fallo: `El servidor respondió ${r.status}` });
    return conDatos(r, mia);
  }

  async function consulta() {
    if (enCurso) return;
    const mia = quien;
    enCurso = activo = true;
    ultimoPedido = ahora();
    try {
      await atiende(await pide(etag), mia);
    } catch {
      if (mia === quien) cambia({ fallo: 'Sin conexión con el servidor' });
    } finally {
      if (mia === quien) {
        enCurso = false;
        caduca();
      }
    }
  }

  const toca = () => activo && visible() && ahora() - ultimoPedido >= cada - 50;
  return {
    consulta,
    /** Al volver a mirar la pestaña: una consulta, si ya pasó su minuto. */
    vuelve: () => (toca() ? consulta() : undefined),
    empieza() { turno ??= reloj.setInterval(() => { caduca(); if (toca()) consulta(); }, cada); },
    para() { reloj.clearInterval(turno); turno = null; },
    olvida() { quien += 1; enCurso = false; activo = false; etag = null; e = { ...e, docs: vacio(), sesion: false, porque: null, ultima: null }; },
    estado: () => e,
  };
}
