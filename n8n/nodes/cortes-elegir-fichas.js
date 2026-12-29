// Compara el registro de la Sunass con el CSV publicado: solo se bajan las fichas nuevas, las que cambiaron y las que
// podrían ser el mismo corte. Un nodo HTTP deja la respuesta completa: statusCode y data o body.
const cfg = $('Configuración').first().json;
const rama = $('Leer rama').first().json;
if (rama.statusCode !== 200) throw new Error(`GitHub respondió ${rama.statusCode} al abrir la rama de datos. Revisa la credencial y que la rama exista`);
// El CSV se lee en ese mismo commit, del que después sale el nuevo. Un 404 ahí es que todavía no hay archivo.
const publicado = (nodo, que) => {
  const { statusCode, data } = $(nodo).first().json;
  if (statusCode !== 200 && statusCode !== 404) throw new Error(`GitHub respondió ${statusCode} al leer ${que}`);
  return statusCode === 200 ? data : '';
};
const anterior = publicado('Leer CSV publicado', 'el CSV publicado');
const previas = anterior ? leerCsv(anterior) : [];
const estado = JSON.parse(publicado('Leer estado publicado', 'el estado publicado') || '{}');
const porReleer = estado.por_releer ?? [];
const pedido = $('Comprobar pedido').first().json;
const filas = leerRegistro($input.first().json.data, pedido);
// Lo reciente se relee una vez al día, en la primera corrida que termina bien. Las demás piden solo lo nuevo o cambiado.
const hoy = diaDeRevision(0);
const reciente = diaDeRevision(Number(cfg.revisar_dias));
const toca = estado.revision !== hoy;
const loCubre = pedido.desde <= reciente && pedido.hasta >= hoy;
const fichas = fichasPorLeer(filas, previas, { modelo: cfg.usar_modelo === 'si', revisarDesde: toca ? reciente : '9999-12-31', porReleer });
const enRegistro = new Set(filas.map((f) => f.codigo));
const plan = {
  commit: rama.body.commit.sha, arbol: rama.body.commit.commit.tree.sha, anterior, previas, en_registro: filas.length,
  anulados: filas.filter((f) => f.estado === 'ANULADO').map((f) => f.codigo), fichas,
  reintentos: fichas.map((f) => f.codigo).filter((c) => porReleer.includes(c)),
  revision: toca && !loCubre ? estado.revision : hoy,
  // Una ficha que falló y es de otras fechas sigue anotada hasta la corrida que las pida.
  por_releer: porReleer.filter((c) => !enRegistro.has(c)),
};
return [{ json: plan }];
