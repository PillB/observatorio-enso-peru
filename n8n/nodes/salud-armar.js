// Une lo leído con lo publicado y prepara un solo árbol: los CSV que cambiaron, el estado de la corrida y el README.
const publicado = leerPublicado($('Leer rama').first().json, $('Leer lista de archivos').first().json, {
  [ESTADO]: $('Leer estado').first().json, [HISTORICO]: $('Leer histórico').first().json, [INCIDENTES]: $('Leer incidentes').first().json });
const leidos = $input.all().map((i) => i.json);
return [{ json: armar({ pais: leidos.find((l) => l.tipo === 'pais'), departamentos: leidos.filter((l) => l.tipo === 'leido'), respuestas: $('Leer índice').all().map((i) => i.json),
  publicado, indice: indiceUbigeo(GEO), ahora: Date.now(), leeme: LEEME }) }];
