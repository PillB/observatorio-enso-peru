// Última puerta antes de publicar. No corrige nada: si algo no cuadra, se detiene y el CSV publicado queda como estaba.
const plan = $('Elegir fichas').first().json;
const pedido = $('Comprobar pedido').first().json;
const quitados = $input.first().json;
// La alerta se calcula sobre toda la tabla en cada corrida: un corte nuevo puede alargar otro ya publicado.
const r = { ...quitados, filas: conAlertas(quitados.filas, GEO, DENSIDAD) };
comprobarSalida(r, plan);
const csv = escribirCsv(r.filas);
const antes = new Set(plan.previas.map((f) => f.codigo));
const { fallas, modelo, agente } = $('Reunir filas').first().json;
const resumen = {
  rango: `${pedido.desde} a ${pedido.hasta}`, en_registro: plan.en_registro, fichas_leidas: plan.fichas.length - fallas.length,
  filas_antes: plan.previas.length, nuevas: r.filas.filter((f) => !antes.has(f.codigo)).length, filas_total: r.filas.length,
  mismo_corte: r.mismo_corte, anulados: r.anulados, sin_ficha: fallas, por_releer: [...plan.por_releer, ...fallas.map((f) => f.codigo)],
  revision: plan.revision, causas_pendientes: r.filas.filter((f) => f.causa_origen === 'pendiente').length,
  alertas: Object.fromEntries(['rojo', 'naranja', 'amarillo', 'verde', 'sin dato'].map((n) => [n, r.filas.filter((f) => f.alerta === n).length])),
  modelo, agente, resueltas_por_agente: r.filas.filter((f) => f.causa_origen === 'agente').length, reglas: r.reglas,
};
const cambia = csv !== plan.anterior;
const resultado = resultadoDe({ cambio: cambia, fallidas: fallas.length });
const faltan = fallas.length ? `; parcial, ${fallas.length} fichas sin leer` : '';
const mensaje = cambia ? `datos: cortes de agua del ${resumen.rango}, ${resumen.nuevas} nuevos (${resumen.filas_total} en total${faltan})`
  : `estado: ${resultado}, ${fallas.length} de ${plan.fichas.length} fichas sin leer`;
return [{ json: { cambio: cambia, csv, mensaje, resumen: { resultado, fichas_pedidas: plan.fichas.length, ...resumen } } }];
