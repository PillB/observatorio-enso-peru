// Une lo leído hoy con lo que ya está en la rama de datos y arma los archivos del commit. Usa salud-tablas.js, salud-tapar.js y salud-incidentes.js.
const ESTADO = 'estado.json';
const HISTORICO = 'cdc_departamento_historico.csv';
const INCIDENTES = 'incidentes_candidatos.csv';
const TABLAS_CDC = Object.keys(COLUMNAS).map((t) => `${t}.csv`);
/** Las que salen de recorrer los departamentos. Van juntas: la cobertura dice qué hay en las otras tres. */
const DETALLE = ['cdc_edad_sexo', 'cdc_provincia_semana', 'cdc_provincia_edad_sexo', 'cdc_provincia_cobertura'];
/** Un acumulado puede bajar algo, porque se descartan casos. Más que esto es una lectura incompleta. */
const BAJA_MAXIMA = 0.1;
/** La sala se actualiza de lunes a viernes: con un feriado largo pasan hasta 5 días. */
const DIAS_ATRASO = 5;

/** Lo publicado en la rama. Un archivo que está en la lista y no se puede leer detiene la corrida: si no, se perdería lo guardado. */
function leerPublicado(rama, arbol, archivos) {
  if (rama.statusCode === 404) return { nueva: true, parents: [], base: {}, lista: [], textos: {} };
  for (const r of [rama, arbol]) if (r.statusCode !== 200) throw new Error(`GitHub respondió ${r.statusCode} al leer la rama de datos; no se publica nada`);
  const lista = arbol.body.tree;
  const textos = {};
  for (const [nombre, r] of Object.entries(archivos)) {
    if (!lista.some((f) => f.path === nombre)) continue;
    textos[nombre] = String(r.data ?? r.body ?? '');
    if (r.statusCode !== 200 || !textos[nombre]) throw new Error(`GitHub respondió ${r.statusCode} al leer ${nombre}; no se publica nada`);
  }
  return { nueva: false, parents: [rama.body.commit.sha], base: { base_tree: rama.body.commit.commit.tree.sha }, lista, textos };
}

/** ¿Ya está publicado este corte? Un «rechazado» no se vuelve a pedir: la fuente no cuadra. Uno al que le faltó algo no se publicó. */
const yaPublicado = (previo, cortes) => Boolean(previo?.corte) && Object.entries(cortes).every(([e, c]) => previo.corte[e] === c);

function comprobarRetroceso(previo, paises) {
  for (const p of paises) {
    const antes = previo?.corte?.[p.enfermedad];
    if (!antes) continue;
    if (p.corte < antes) throw new Error(`${p.enfermedad}: la sala dice corte ${p.corte} y ya está publicado el ${antes}`);
    const { casos } = p.departamento.at(-1);
    // Si el total publicado va tapado, no hay con qué comparar.
    const previos = previo.totales[p.enfermedad].casos;
    if (p.anio === previo.anio[p.enfermedad] && casos < previos * (1 - BAJA_MAXIMA)) throw new Error(`${p.enfermedad}: los casos bajan más de ${BAJA_MAXIMA * 100} % frente al corte publicado; la lectura parece incompleta`);
  }
}

/** Por nombre, con NACIONAL al final. La sala ordena de más a menos casos, y ese orden diría entre qué cifras está una tapada. */
const LUGAR = ['enfermedad', 'departamento', 'provincia', 'distrito'];
const porNombre = (a, b) => (a.enfermedad === b.enfermedad && (a.departamento === 'NACIONAL') - (b.departamento === 'NACIONAL'))
  || LUGAR.map((c) => (a[c] ?? '').localeCompare(b[c] ?? '')).find(Boolean) || 0;

/** Las filas de las ocho tablas, con las columnas del handover más el año epidemiológico y el ubigeo. */
function tablasDe(paises, departamentos, indice) {
  const tablas = Object.fromEntries(Object.keys(COLUMNAS).map((t) => [t, []]));
  const poner = (tabla, p, filas) => {
    for (const f of filas) tablas[tabla].push({ enfermedad: p.enfermedad, ...f, fecha_corte: p.corte, fuente: FUENTE_CDC, anio_epidemiologico: p.anio, ubigeo: ubigeoDe(indice, f) });
  };
  for (const p of paises) {
    const suyos = departamentos.filter((d) => d.enfermedad === p.enfermedad);
    const juntos = (k) => suyos.flatMap((d) => d[k]);
    for (const [tabla, k] of [['cdc_departamento', 'departamento'], ['cdc_provincia', 'provincia'], ['cdc_distrito', 'distrito'], ['cdc_semana', 'semana']]) poner(tabla, p, p[k]);
    poner('cdc_edad_sexo', p, [...suyos.flatMap((d) => (d.edadDepartamento ?? []).map((f) => ({ departamento: d.departamento, ...f }))), ...p.edad]);
    poner('cdc_provincia_semana', p, juntos('sem'));
    poner('cdc_provincia_edad_sexo', p, juntos('edad'));
    poner('cdc_provincia_cobertura', p, juntos('cobertura'));
  }
  for (const filas of Object.values(tablas)) filas.sort(porNombre);
  return tablas;
}

/** Una foto por corte y departamento. Si un corte se vuelve a leer, su foto se reemplaza. Los cortes no se suman entre sí. */
function sumarHistorico(texto, filas) {
  const columnas = COLUMNAS.cdc_departamento;
  const clave = (f) => `${f.fecha_corte}|${f.enfermedad}`;
  const hoy = new Set(filas.map(clave));
  const previas = leerCsv(texto, columnas, HISTORICO).filter((f) => !hoy.has(clave(f)));
  return escribirCsv(columnas, [...previas, ...filas].sort((a, b) => clave(a).localeCompare(clave(b)) || a.departamento.localeCompare(b.departamento)));
}

/** Al cambiar el año epidemiológico de una enfermedad, las tablas publicadas quedan en cierre-AAAA/enfermedad/. La sala solo muestra el
 * año en curso, y las dos enfermedades pueden cambiar en días distintos. */
function cierreDeAnio(previo, paises, lista) {
  const cambian = paises.filter((p) => previo?.anio?.[p.enfermedad] && previo.anio[p.enfermedad] !== p.anio);
  const tablas = lista.filter((f) => TABLAS_CDC.includes(f.path));
  return cambian.flatMap((p) => tablas.map((f) => ({ path: `cierre-${previo.anio[p.enfermedad]}/${p.enfermedad}/${f.path}`, mode: '100644', type: 'blob', sha: f.sha })));
}

/** Un detalle rechazado casi entero no pisa el publicado. Si no hay nada publicado, algo es mejor que nada. */
const seGuardaDetalle = (masivo, lista) => masivo.length === 0 || !lista.some((f) => f.path === `${DETALLE[1]}.csv`);

/** Las tablas que la sala mandó y no cuadran, si son más de la mitad de las de una enfermedad: eso es un cambio de la página, no un lugar mal sumado. */
function rechazoMasivo(cobertura, departamentos) {
  const grupos = new Map();
  const anotar = (clave, mal) => { const [n, malas] = grupos.get(clave) ?? [0, 0]; grupos.set(clave, [n + 1, malas + mal]); };
  for (const f of cobertura) anotar(`${f.enfermedad}, ${f.formato} por provincia`, f.estado === 'rechazado');
  for (const d of departamentos) anotar(`${d.enfermedad}, edad por departamento`, d.rechazos.length > 0);
  return [...grupos].filter(([, [n, malas]]) => malas * 2 > n).map(([clave]) => clave);
}

const cuenta = (filas, estado) => filas.filter((f) => f.estado === estado).length;
const diasEntre = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);

function bloqueCdc({ pais, departamentos, publicado, previo, indice, hoy }) {
  if (pais.error) return { archivos: {}, extra: [], estado: { ...previo, resultado: 'error', error: pais.error, pendiente: undefined } };
  if (pais.omitido) return { archivos: {}, extra: [], estado: conAtraso({ ...previo, resultado: 'sin_novedades', error: '', pendiente: undefined }, hoy) };
  const tablas = tablasDe(pais.paises, departamentos, indice);
  const corte = Object.fromEntries(pais.paises.map((p) => [p.enfermedad, p.corte]));
  const cobertura = Object.fromEntries(['validado', 'sin_archivo', 'rechazado'].map((e) => [e, cuenta(tablas.cdc_provincia_cobertura, e)]));
  const sinEdad = departamentos.filter((d) => !d.edadDepartamento).map((d) => `${d.enfermedad}, ${d.departamento}`);
  // Un corte se publica una vez y entero: tapado dos veces con distinto detalle, lo que se ve en una sirve para despejar la otra.
  if (cobertura.sin_archivo + sinEdad.length) return { archivos: {}, extra: [], estado: conAtraso({ ...previo, resultado: 'incompleto', error: '', avisos: departamentos.flatMap((d) => d.avisos), pendiente: { corte, provincias: cobertura.sin_archivo, departamentos: sinEdad } }, hoy) };
  const masivo = rechazoMasivo(tablas.cdc_provincia_cobertura, departamentos);
  const detalle = seGuardaDetalle(masivo, publicado.lista);
  // Hasta aquí, todo con las cifras completas. Lo que se escribe sale de ``publicas``.
  const publicas = tapar(tablas);
  const salen = Object.entries(publicas).filter(([t]) => detalle || !DETALLE.includes(t));
  const archivos = Object.fromEntries(salen.map(([t, filas]) => [`${t}.csv`, escribirCsv(COLUMNAS[t], filas)]));
  archivos[HISTORICO] = sumarHistorico(publicado.textos[HISTORICO], publicas.cdc_departamento);
  const nacional = (e) => publicas.cdc_departamento.find((f) => f.enfermedad === e && f.departamento === 'NACIONAL');
  const sinTapar = (v) => (v === '' ? null : v);
  const totales = Object.fromEntries(pais.paises.map((p) => [p.enfermedad, { casos: sinTapar(nacional(p.enfermedad).casos), fallecidos: sinTapar(nacional(p.enfermedad).fallecidos_total) }]));
  const estado = { resultado: 'actualizado', error: '', corte, corte_detalle: detalle ? corte : previo?.corte_detalle, anio: Object.fromEntries(pais.paises.map((p) => [p.enfermedad, p.anio])), totales, cobertura,
    departamentos_rechazados: departamentos.flatMap((d) => d.rechazos), rechazo_masivo: masivo,
    sin_ubigeo: tablas.cdc_distrito.filter((f) => !f.ubigeo).map((f) => `${f.departamento} / ${f.provincia} / ${f.distrito}`),
    filas: { ...previo?.filas, ...Object.fromEntries(salen.map(([t, filas]) => [t, filas.length])) }, avisos: departamentos.flatMap((d) => d.avisos) };
  return { archivos, extra: cierreDeAnio(previo, pais.paises, publicado.lista), estado: conAtraso(estado, hoy) };
}
const conAtraso = (estado, hoy) => ({ ...estado, atrasado: Object.values(estado.corte ?? {}).some((c) => diasEntre(c, hoy) > DIAS_ATRASO) });

function bloqueIncidentes({ respuestas, publicado, hoy }) {
  const leidos = INDICES.map((indice, i) => [indice.fuente, leerIndice(indice, respuestas[i], hoy)]);
  const previas = leerCsv(publicado.textos[INCIDENTES], COLUMNAS_INCIDENTES, INCIDENTES);
  const filas = unirIncidentes(previas, leidos.flatMap(([, l]) => l.filas));
  const cambio = filas.length > previas.length;
  return { archivos: cambio ? { [INCIDENTES]: escribirCsv(COLUMNAS_INCIDENTES, filas) } : {},
    estado: { total: filas.length, nuevos: filas.length - previas.length, fuentes: Object.fromEntries(leidos.map(([f, l]) => [f, { estado: l.estado, motivo: l.motivo }])) } };
}

/** Los rechazos se avisan una vez, en la corrida que leyó el corte: volver a pedirlo no los arregla. */
function rechazosDe(cdc) {
  if (cdc.resultado !== 'actualizado') return [];
  const avisos = cdc.rechazo_masivo.map((g) => `CDC: ${g}: más de la mitad de las tablas no se pudo aceptar; revisar si la sala cambió. El detalle publicado es del corte ${JSON.stringify(cdc.corte_detalle)}`);
  if (cdc.sin_ubigeo.length) avisos.push(`CDC: ${cdc.sin_ubigeo.length} distritos sin ubigeo, por un nombre nuevo o cambiado: ${cdc.sin_ubigeo.join(', ')}`);
  const n = cdc.cobertura.rechazado + cdc.departamentos_rechazados.length;
  return n ? [...avisos, `CDC: ${n} tablas no cuadran y no se publican; el motivo está en la cobertura y en departamentos_rechazados`] : avisos;
}
const callado = ([, { estado }]) => estado !== 'leida';

/** Lo que tiene que ver una persona. */
function fallasDe({ cdc, incidentes }) {
  const fallas = [];
  if (cdc.error) fallas.push(`CDC: ${cdc.error}`);
  if (cdc.atrasado) fallas.push(`CDC: el corte tiene más de ${DIAS_ATRASO} días (${JSON.stringify(cdc.corte)})`);
  if (cdc.pendiente) fallas.push(`CDC: al corte ${JSON.stringify(cdc.pendiente.corte)} le faltan ${cdc.pendiente.provincias} tablas de provincia y ${cdc.pendiente.departamentos.length} de departamento; no se publica hasta leerlo entero, y la próxima corrida lo vuelve a pedir`);
  const mudos = Object.entries(incidentes.fuentes).filter(callado).map(([f, e]) => `${f}: ${e.estado}, ${e.motivo}`);
  return [...fallas, ...rechazosDe(cdc), ...mudos];
}

function armar(datos) {
  const { publicado, ahora } = datos;
  const anterior = publicado.textos[ESTADO] ? JSON.parse(publicado.textos[ESTADO]) : {};
  const hoy = new Date(ahora - 5 * 3600000).toISOString().slice(0, 10);
  const cdc = bloqueCdc({ ...datos, previo: anterior.cdc, hoy });
  const incidentes = bloqueIncidentes({ ...datos, hoy });
  const archivos = { ...cdc.archivos, ...incidentes.archivos };
  const bloques = { cdc: cdc.estado, incidentes: incidentes.estado };
  const fallas = fallasDe(bloques);
  const estado = { formato: 'datos-sanitarios-estado/1', corrida: new Date(ahora).toISOString(), resultado: resultadoDe(fallas, archivos), ...bloques, fallas };
  const archivo = ([path, content]) => ({ path, mode: '100644', type: 'blob', content });
  const tree = [...Object.entries({ ...archivos, [ESTADO]: `${JSON.stringify(estado, null, 2)}\n`, 'README.md': datos.leeme }).map(archivo), ...cdc.extra];
  return { estado, mensaje: mensajeDe(cdc, incidentes), nueva: publicado.nueva, parents: publicado.parents, cuerpo: { ...publicado.base, tree } };
}
const resultadoDe = (fallas, archivos) => (fallas.length ? 'con_fallas' : Object.keys(archivos).length ? 'completo' : 'sin_novedades');
function mensajeDe(cdc, incidentes) {
  const partes = [];
  if (Object.keys(cdc.archivos).length) partes.push(`corte ${[...new Set(Object.values(cdc.estado.corte))].join(' y ')} del CDC`);
  if (incidentes.estado.nuevos) partes.push(`${incidentes.estado.nuevos} incidentes por revisar`);
  return partes.length ? `datos: sanitarios, ${partes.join(' y ')}` : 'estado: datos sanitarios sin novedades';
}

// @export
if (typeof module !== 'undefined') module.exports = { ESTADO, HISTORICO, INCIDENTES, leerPublicado, yaPublicado, comprobarRetroceso, tablasDe, sumarHistorico, cierreDeAnio, bloqueCdc, bloqueIncidentes, armar };
