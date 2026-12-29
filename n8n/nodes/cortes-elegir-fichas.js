// Compara el registro de la Sunass con el CSV publicado: solo se bajan las fichas nuevas, las que cambiaron y las que
// podrían ser el mismo corte. Un nodo HTTP deja la respuesta completa: statusCode y data o body.
const cfg = $('Configuración').first().json;
const rama = $('Leer rama').first().json;
if (rama.statusCode !== 200) throw new Error(`GitHub respondió ${rama.statusCode} al abrir la rama de datos. Revisa la credencial y que la rama exista`);
// El CSV se lee en ese mismo commit, del que después sale el nuevo. Un 404 ahí es que todavía no hay archivo.
const csv = $('Leer CSV publicado').first().json;
const publicado = csv.statusCode === 200;
if (!publicado && csv.statusCode !== 404) throw new Error(`GitHub respondió ${csv.statusCode} al leer el CSV publicado`);
const previas = publicado ? leerCsv(csv.data) : [];
const filas = leerRegistro($input.first().json.data, $('Comprobar pedido').first().json);
const fichas = fichasPorLeer(filas, previas, { modelo: cfg.usar_modelo === 'si', revisarDesde: diaDeRevision(Number(cfg.revisar_dias)) });
const plan = {
  commit: rama.body.commit.sha, arbol: rama.body.commit.commit.tree.sha, anterior: publicado ? csv.data : '', previas, en_registro: filas.length,
  anulados: filas.filter((f) => f.estado === 'ANULADO').map((f) => f.codigo), fichas,
};
return [{ json: plan }];
