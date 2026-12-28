// Compara el registro de la Sunass con el CSV publicado: solo se bajan las fichas nuevas, las que cambiaron y las que
// podrían ser el mismo corte. Un nodo HTTP deja la respuesta completa: statusCode y data o body.
const cfg = $('Configuración').first().json;
const carpeta = $('Listar rama').first().json;
if (carpeta.statusCode !== 200) throw new Error(`GitHub respondió ${carpeta.statusCode} al abrir la rama de datos. Revisa la credencial y que la rama exista`);
const publicado = carpeta.body.find((a) => a.path === cfg.archivo);
const estado = carpeta.body.find((a) => a.path === cfg.archivo_estado);
const csv = $('Leer CSV publicado').first().json;
if (publicado && csv.statusCode !== 200) throw new Error(`GitHub respondió ${csv.statusCode} al leer el CSV publicado`);
const previas = publicado ? leerCsv(csv.data) : [];
const filas = leerRegistro($input.first().json.data, $('Comprobar pedido').first().json);
const fichas = fichasPorLeer(filas, previas, { modelo: cfg.usar_modelo === 'si', revisarDesde: diaDeRevision(Number(cfg.revisar_dias)) });
const plan = {
  sha: publicado ? publicado.sha : null, sha_estado: estado ? estado.sha : null, anterior: publicado ? csv.data : '', previas, en_registro: filas.length,
  anulados: filas.filter((f) => f.estado === 'ANULADO').map((f) => f.codigo), fichas,
};
return [{ json: plan }];
