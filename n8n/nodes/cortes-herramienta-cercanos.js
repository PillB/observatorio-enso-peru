// Herramienta del agente: otros cortes de la misma empresa y distrito, a diez días o menos. Sirve para las ampliaciones,
// que no repiten la causa del corte que alargan. Mira lo leído en esta corrida y lo que ya estaba publicado.
const DIEZ_DIAS = 864e6;
const pedido = String(query.codigo ?? query).trim();
const leidas = $('Juntar fichas').first().json.filas;
const f = leidas.find((x) => x.codigo === pedido);
if (!f) return `No hay una ficha leída con el código ${pedido}.`;
const vistos = new Set(leidas.map((x) => x.codigo));
const todas = [...leidas, ...$('Elegir fichas').first().json.previas.filter((x) => !vistos.has(x.codigo))];
const lejos = (x) => Math.abs(Date.parse(x.inicio) - Date.parse(f.inicio));
const distritos = (x) => x.distrito.split('; ').filter(Boolean);
const cerca = todas.filter((x) => x.codigo !== f.codigo && x.empresa === f.empresa && lejos(x) <= DIEZ_DIAS && distritos(x).some((d) => distritos(f).includes(d)))
  .sort((a, b) => lejos(a) - lejos(b)).slice(0, 10);
return cerca.length ? JSON.stringify(cerca.map((x) => ({ codigo: x.codigo, inicio: x.inicio, direccion: x.direccion, causa: x.causa,
  // El texto de un vecino va solo si su causa tampoco se sabe: puede llevar nombres y casi nunca hace falta.
  ...(x.causa === 'Otra, sin precisar' ? { texto: (x._detalle || '').slice(0, 200) } : {}) })))
  : 'No hay otros cortes de esa empresa en ese distrito a diez días o menos.';
