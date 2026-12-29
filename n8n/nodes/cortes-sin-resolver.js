// El modelo solo resuelve lo que el texto dice. Al agente, que gasta varias consultas por lote, le llega nada más lo que quedó sin causa.
const pendientes = $('Juntar fichas').first().json.filas.filter((f) => f.causa_origen === 'pendiente');
const respuestas = $input.all().map((i) => i.json);
const causas = causasDelModelo(respuestas);
const faltan = respuestas.every((r) => r.error) ? [] : pendientes.filter((f) => (causas.get(f.codigo) ?? SIN_PRECISAR) === SIN_PRECISAR);
if (!faltan.length) return [{ json: { nada: true } }];
return lotesDe(faltan).map((json) => ({ json }));
