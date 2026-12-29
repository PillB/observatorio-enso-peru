// Herramienta del agente: la explicación completa de una ficha, ya sin nombres, correos ni teléfonos.
const pedido = String(query.codigo ?? query).trim();
const f = $('Juntar fichas').first().json.filas.find((x) => x.codigo === pedido);
return f ? JSON.stringify({ codigo: f.codigo, empresa: f.empresa, distrito: f.distrito, direccion: f.direccion, inicio: f.inicio, retorno_previsto: f.retorno_previsto, tipo: f.tipo, texto: f._detalle })
  : `No hay una ficha leída con el código ${pedido}.`;
