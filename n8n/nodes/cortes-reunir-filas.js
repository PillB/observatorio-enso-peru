// Junta lo leído con la respuesta del modelo. Del modelo solo se acepta un código pedido con una causa de la lista;
// cualquier otra cosa se ignora y el corte queda pendiente para la próxima corrida.
const plan = $('Elegir fichas').first().json;
const leido = $('Juntar fichas').isExecuted ? $('Juntar fichas').first().json : { filas: [], fallas: [] };
const respuestasDe = (nombre) => ($(nombre).isExecuted ? $(nombre).all().map((i) => i.json) : []);
const [delModelo, delAgente] = ['Preguntar la causa', 'Agente investigador'].map(respuestasDe);
const [modelo, agente] = [delModelo, delAgente].map(causasDelModelo);
// «Sin precisar» solo es definitivo si lo dijo el agente, que buscó. Si el agente falló, el corte queda pendiente y se reintenta.
const hallada = (codigo) => {
  const [m, a] = [modelo.get(codigo) ?? SIN_PRECISAR, agente.get(codigo)];
  if (m !== SIN_PRECISAR) return { causa: m, causa_origen: 'modelo' };
  return a && { causa: a, causa_origen: 'agente' };
};
const filas = leido.filas.map(({ _detalle, ...f }) => (f.causa_origen === 'pendiente' ? { ...f, ...hallada(f.codigo) } : f));
const uso = (r) => ({ consultas: r.length, fallidas: r.filter((x) => x.error).length });
return [{ json: { previas: plan.previas, leidas: filas, anulados: plan.anulados, fallas: leido.fallas,
  modelo: uso(delModelo), agente: uso(delAgente) } }];
