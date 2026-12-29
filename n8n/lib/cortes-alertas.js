// Nivel de alerta de cada corte de agua: manda la duración y la densidad del distrito la sube un paso. Lógica pura, sin red.
// El responsable de los datos fijó el rojo (más de 8 horas) y el amarillo (desde 6). Los demás valores son una propuesta: se cambian aquí.
const ALERTA = { rojo: 8, amarillo: 6, vigilar: 4, densa: 1500, pausa: 1 };
const HORA = 3600000;

const instante = (texto) => Date.parse(`${texto.replace(' ', 'T')}:00Z`);
const enHoras = (ms) => Math.round((ms / HORA) * 100) / 100;

const soloLetras = (texto) => plano(texto).replace(/[^A-Z0-9]/g, '');
const mismaDireccion = (a, b) => a.lugar !== '' && a.lugar === b.lugar;
/** El tramo siguiente a veces trae la dirección escrita de otra forma, pero la misma cifra de conexiones y el mismo motivo. */
const mismasConexiones = (a, b) => a.conexiones !== '' && a.conexiones === b.conexiones && a.motivo === b.motivo && Math.abs(b.desde - a.hasta) <= ALERTA.pausa * HORA;
const sigueA = (bloque, t) => t.desde - bloque.hasta <= ALERTA.pausa * HORA
  && bloque.tramos.some((a) => a.distrito === t.distrito && (mismaDireccion(a, t) || mismasConexiones(a, t)));

const tramoDe = (f) => ({ codigo: f.codigo, desde: instante(f.inicio), hasta: instante(f.retorno_previsto), distrito: [f.empresa, f.ubigeo, f.distrito].join('|'),
  lugar: soloLetras(f.direccion), conexiones: f.conexiones, motivo: f.motivo });

/** Une los tramos de una zona que se tocan, se cruzan o dejan una hora o menos con agua: la gente los vive como un solo corte. */
function tramosSeguidos(filas) {
  let bloques = [];
  for (const t of filas.map(tramoDe).sort((a, b) => a.desde - b.desde)) {
    const previos = bloques.filter((b) => sigueA(b, t));
    const unido = { desde: Math.min(t.desde, ...previos.map((b) => b.desde)), hasta: Math.max(t.hasta, ...previos.map((b) => b.hasta)), tramos: [...previos.flatMap((b) => b.tramos), t] };
    bloques = [...bloques.filter((b) => !previos.includes(b)), unido];
  }
  return new Map(bloques.flatMap((b) => b.tramos.map((t) => [t.codigo, enHoras(b.hasta - b.desde)])));
}

/** Habitantes por km² del distrito. Si el corte toca varios, cuenta el más denso. Vacío si no hay dato. */
function densidadDe(f, geo, densidad) {
  const nombres = f.distrito.split('; ').map(plano);
  const codigos = f.ubigeo.length === 6 ? [f.ubigeo]
    : geo.distritos.filter((d) => f.ubigeo && d.ubigeo.startsWith(f.ubigeo) && nombres.includes(plano(d.nombre))).map((d) => d.ubigeo);
  const valores = codigos.map((u) => densidad.distritos[u]).filter((v) => v !== undefined);
  return valores.length ? Math.max(...valores) : '';
}

/** Más de 8 horas siempre es rojo. En un distrito denso, amarillo pasa a naranja y un corte de 4 a 6 horas pasa a amarillo. */
function nivelDe(horas, porKm2) {
  const denso = porKm2 !== '' && porKm2 >= ALERTA.densa;
  if (horas > ALERTA.rojo) return 'rojo';
  if (horas >= ALERTA.amarillo) return denso ? 'naranja' : 'amarillo';
  return denso && horas >= ALERTA.vigilar ? 'amarillo' : 'verde';
}

/** Agrega a cada fila horas, horas seguidas en la zona, densidad y alerta. Sin una duración creíble no hay color, nunca verde. */
function conAlertas(filas, geo, densidad) {
  const creible = (f) => instante(f.retorno_previsto) > instante(f.inicio);
  const seguidas = tramosSeguidos(filas.filter(creible));
  return filas.map((f) => {
    const porKm2 = densidadDe(f, geo, densidad);
    if (!creible(f)) return { ...f, horas: '', horas_seguidas: '', densidad: String(porKm2), alerta: 'sin dato' };
    const total = seguidas.get(f.codigo);
    return { ...f, horas: String(enHoras(instante(f.retorno_previsto) - instante(f.inicio))), horas_seguidas: String(total),
      densidad: String(porKm2), alerta: nivelDe(total, porKm2) };
  });
}

// @export
const { plano } = require('./cortes.js');
module.exports = { ALERTA, conAlertas, densidadDe, nivelDe, tramosSeguidos };
