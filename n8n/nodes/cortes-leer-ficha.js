// Una ficha que no se pudo leer no detiene a las demás: queda anotada y se vuelve a pedir en la próxima corrida.
const pedidas = $('De ocho en ocho').all(1, $runIndex);
const items = $input.all();
const leer = async (corte, i) => {
  try {
    if (!items[i]?.binary) throw new Error('la ficha no se pudo bajar');
    const pdf = await this.helpers.getBinaryDataBuffer(i, 'data');
    return { fila: armarFila(corte, leerFicha(textoConPosicion(pdf), corte.codigo), GEO) };
  } catch (e) {
    return { falla: { codigo: corte.codigo, motivo: String(items[i]?.json?.error?.message || e.message).slice(0, 200) } };
  }
};
return Promise.all(pedidas.map(async (p, i) => ({ json: await leer(p.json, i) })));
