const todas = $input.all().map((i) => i.json);
const plan = $('Elegir fichas').first().json;
const previas = new Map(plan.previas.map((f) => [f.codigo, f]));
const filas = todas.filter((t) => t.fila).map((t) => conservarCausa(t.fila, previas.get(t.fila.codigo)));
const fallas = todas.filter((t) => t.falla).map((t) => t.falla);
comprobarCobertura(fallas, todas.length, plan.reintentos);
return [{ json: { filas, fallas, pendientes: filas.filter((f) => f.causa_origen === 'pendiente').length } }];
