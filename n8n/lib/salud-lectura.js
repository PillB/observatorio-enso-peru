// Recorre la sala: primero el país, después cada departamento con sus provincias. Usa salud-tablas.js y salud-sala.js.
/** n8n corta un nodo de código a los 300 segundos, y con él lo leído y el aviso. Pasada ``fin`` no sale otro pedido; el último tarda 60 como mucho. */
const conLimite = (pedir, fin, reloj = Date.now) => async (...args) => {
  if (reloj() >= fin) throw new Error('la sala tarda demasiado: se acabó el tiempo de esta lectura');
  return pedir(...args);
};
const acumulado = (fila, medida) => fila[medida === 'fallecidos' && 'fallecidos_total' in fila ? 'fallecidos_total' : medida];

/** Pide primero y comprueba después: una tabla que no cuadra (``rechaza``) no es una sesión caída, que sí se vuelve a intentar. */
async function edades(sesion, enfermedad, lugar, fila, deCasos, rechaza = (e) => { throw e; }) {
  const salen = [];
  for (const medida of MEDIDAS_DE[enfermedad].filter((m) => acumulado(fila, m) > 0)) {
    const datos = medida === 'casos' ? deCasos : await sesion.edad(lugar, MEDIDAS[medida].tipo);
    try {
      salen.push(...leerEdadSexo(datos ?? {}, medida, acumulado(fila, medida), `${enfermedad}, ${lugar}, ${medida} por edad y sexo`));
    } catch (e) {
      rechaza(new Error(`${enfermedad}, ${lugar}, ${medida}: ${e.message}`));
    }
  }
  return salen;
}

/** Las tablas nacionales de una enfermedad. Si algo no cuadra, falla: de aquí sale el acumulado con que se comprueba lo demás. */
async function leerPais(pedir, enfermedad, corte) {
  const sesion = nuevaSesion(pedir, { enfermedad, corte });
  const t = await sesion.abrir();
  const departamento = leerDepartamentos(t.tbl_dep, enfermedad);
  const distrito = leerDistritos(t.tbl_dis, enfermedad);
  const provincia = sumarProvincias(distrito, departamento, enfermedad);
  const nacional = departamento.at(-1);
  // En los primeros cortes del año puede no haber ni un fallecido, y entonces la sala no manda esa tabla.
  const semana = MEDIDAS_DE[enfermedad].filter((m) => acumulado(nacional, m) > 0).flatMap((m) => leerSemanas(t[`tbl_${MEDIDAS[m].semanal}`] ?? {}, 'Departamento', m, `${enfermedad}, ${m} por semana`));
  for (const m of MEDIDAS_DE[enfermedad]) comprobarSemanas(semana.filter((f) => f.medida === m), departamento, m, enfermedad);
  const edad = (await edades(sesion, enfermedad, 'Perú', nacional, t.tbl_edad_sexo)).map((f) => ({ departamento: 'NACIONAL', ...f }));
  return { enfermedad, corte, anio: t.anio, departamento, distrito, provincia, semana, edad };
}

function comprobarSemanas(filas, departamentos, medida, enfermedad) {
  for (const d of departamentos) {
    const s = filas.filter((f) => f.departamento === d.departamento).reduce((a, f) => a + f.valor, 0);
    if (s !== acumulado(d, medida)) throw new Error(`${enfermedad}, ${d.departamento}: las semanas suman ${s} ${medida} y el acumulado dice ${acumulado(d, medida)}`);
  }
}

/** Una provincia: sus semanas y sus edades. Lo que no cuadra se rechaza y se anota; lo demás sigue. */
async function leerProvincia(sesion, enfermedad, fila, salida) {
  const lugar = `${fila.departamento} - ${fila.provincia}`;
  const marca = { departamento: fila.departamento, provincia: fila.provincia };
  const t = await sesion.lugar(fila.departamento, fila.provincia);
  for (const medida of MEDIDAS_DE[enfermedad].filter((m) => fila[m] > 0)) {
    const { tipo, semanal } = MEDIDAS[medida];
    const deEdad = medida === 'casos' ? t.tbl_edad_sexo : await sesion.edad(lugar, tipo);
    const lectores = [
      ['edad', () => leerEdadSexo(deEdad ?? {}, medida, fila[medida], lugar)],
      ['sem', () => semanasDeProvincia(t[`tbl_${semanal}`], medida, fila[medida], lugar)],
    ];
    for (const [formato, leer] of lectores) salida.cobertura.push({ ...marca, medida, formato, esperado: fila[medida], ...intentar(leer, salida[formato], marca) });
  }
}

function intentar(leer, destino, marca) {
  try {
    destino.push(...leer().map((f) => ({ ...f, ...marca })));
    return { estado: 'validado', motivo: '' };
  } catch (e) {
    return { estado: 'rechazado', motivo: e.message };
  }
}

function semanasDeProvincia(datos, medida, esperado, lugar) {
  const filas = leerSemanas(datos ?? {}, 'Distrito', medida, lugar);
  const s = filas.reduce((a, f) => a + f.valor, 0);
  if (s !== esperado) throw new Error(`La suma semanal no coincide (${s} de ${esperado})`);
  return filas;
}

/** Una sesión: lo del departamento, si falta, y una provincia tras otra. ``faltan`` se vacía a medida que llegan enteras. */
async function recorrer(sesion, fila, faltan, salida, queda) {
  await sesion.abrir();
  const t = await sesion.lugar(fila.departamento);
  if (!salida.edadDepartamento) {
    const rechazos = [];
    salida.edadDepartamento = await edades(sesion, salida.enfermedad, fila.departamento, fila, t.tbl_edad_sexo, (e) => rechazos.push(e.message));
    salida.rechazos = rechazos;
  }
  while (faltan.length && queda()) {
    await leerProvincia(sesion, salida.enfermedad, faltan[0], salida);
    faltan.shift();
  }
}

/** Una provincia a medias se vuelve a pedir entera. */
function quitarProvincia(salida, provincia) {
  for (const k of ['edad', 'sem', 'cobertura']) salida[k] = salida[k].filter((f) => f.provincia !== provincia);
}

const LIMITES = { segundos: 200, intentos: 3, reloj: Date.now };
/** Un departamento con sus provincias, en una sesión. Si se cae, se abre otra y sigue donde quedó; lo que no llegue queda «sin_archivo». */
async function leerDepartamento(pedir, { enfermedad, corte, fila, provincias, hasta }, opciones) {
  const { segundos, intentos, reloj } = { ...LIMITES, ...opciones };
  const salida = { enfermedad, departamento: fila.departamento, edadDepartamento: null, edad: [], sem: [], cobertura: [], rechazos: [], avisos: [] };
  // ``hasta`` es de la corrida entera: n8n la corta a los 50 minutos, y antes hay que publicar lo que haya y el aviso.
  const fin = Math.min(reloj() + segundos * 1000, hasta);
  const faltan = [...provincias];
  const pedirATiempo = conLimite(pedir, fin, reloj);
  const queda = () => reloj() < fin;
  const incompleto = () => faltan.length > 0 || !salida.edadDepartamento;
  for (let i = 0; i < intentos && incompleto() && queda(); i += 1) {
    try {
      await recorrer(nuevaSesion(pedirATiempo, { enfermedad, corte, reloj }), fila, faltan, salida, queda);
    } catch (e) {
      quitarProvincia(salida, faltan[0]?.provincia);
      salida.avisos.push(`${enfermedad}, ${fila.departamento}: ${e.message}`);
    }
  }
  for (const p of faltan) salida.cobertura.push(...sinArchivo(enfermedad, p));
  return salida;
}

const sinArchivo = (enfermedad, p) => MEDIDAS_DE[enfermedad].filter((m) => p[m] > 0).flatMap((medida) => ['edad', 'sem'].map((formato) => ({
  departamento: p.departamento, provincia: p.provincia, medida, formato, esperado: p[medida], estado: 'sin_archivo', motivo: '' })));

// @export
if (typeof module !== 'undefined') module.exports = { conLimite, leerPais, leerDepartamento };
