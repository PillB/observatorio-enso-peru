// Comprueba lo publicado antes de pedir nada, y entrega los índices que se leen: uno por ítem.
leerPublicado($('Leer rama').first().json, $('Leer lista de archivos').first().json, {
  [ESTADO]: $('Leer estado').first().json, [HISTORICO]: $('Leer histórico').first().json, [INCIDENTES]: $('Leer incidentes').first().json });
return INDICES.map((json) => ({ json }));
