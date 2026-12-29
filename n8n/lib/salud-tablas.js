// Dengue y leptospirosis: convierte las tablas de la sala diaria del CDC Perú en los CSV del handover sanitario y comprueba sus
// sumas. Sin red. Un vacío es «sin dato», nunca cero. Los conteos se leen completos y se
// tapan al escribir (salud-tapar.js). Los mensajes no llevan cifras de personas, porque quedan publicados.
const FUENTE_CDC = 'CDC Perú (MINSA), Sala situacional diaria';
/** ``suprimido`` nombra las columnas de personas que van vacías por ser de 1 a 4, o para que no se deduzca otra. */
const COLA = ['fecha_corte', 'fuente', 'anio_epidemiologico', 'ubigeo', 'suprimido'];
const COLUMNAS = {
  cdc_departamento: ['enfermedad', 'departamento', 'confirmados', 'probables', 'casos', 'hospitalizados', 'fallecidos_atribuidos', 'fallecidos_en_investigacion', 'fallecidos_total', ...COLA],
  cdc_provincia: ['enfermedad', 'departamento', 'provincia', 'casos', 'fallecidos', 'confirmados', 'probables', 'hospitalizados', ...COLA],
  cdc_distrito: ['enfermedad', 'departamento', 'provincia', 'distrito', 'casos', 'fallecidos', 'confirmados', 'probables', 'hospitalizados', ...COLA],
  cdc_semana: ['enfermedad', 'departamento', 'semana', 'medida', 'valor', ...COLA],
  cdc_edad_sexo: ['enfermedad', 'departamento', 'medida', 'dimension', 'categoria', 'confirmados', 'probables', 'total', ...COLA],
  cdc_provincia_semana: ['enfermedad', 'departamento', 'provincia', 'medida', 'semana', 'valor', ...COLA],
  cdc_provincia_edad_sexo: ['enfermedad', 'departamento', 'provincia', 'medida', 'dimension', 'categoria', 'confirmados', 'probables', 'total', ...COLA],
  cdc_provincia_cobertura: ['enfermedad', 'departamento', 'provincia', 'medida', 'formato', 'esperado', 'estado', 'motivo', ...COLA],
};
/** Lo que se cuenta → cómo lo pide la página, dónde está su tabla semanal y cómo empieza su título. */
const MEDIDAS = {
  casos: { tipo: 'CASOS', semanal: 'casos_sem', titulo: 'Casos' },
  hospitalizados: { tipo: 'HOSP', semanal: 'hosp_sem', titulo: 'Hospitalizados' },
  fallecidos: { tipo: 'DEF', semanal: 'def_sem', titulo: 'Defunciones' },
};
/** La sala oculta los hospitalizados de dengue: no se publican. */
const MEDIDAS_DE = { dengue: ['casos', 'fallecidos'], leptospirosis: ['casos', 'hospitalizados', 'fallecidos'] };

const simple = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\*/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
/** «LA LIBERTAD****» → LA LIBERTAD. Las cuatro DIRIS y Lima Región son el departamento de Lima. */
const departamentoDe = (n) => (/^(DIRIS )?LIMA\b/.test(simple(n)) ? 'LIMA' : String(n).replace(/\*/g, '').trim().toUpperCase());

/** Un conteo es un entero desde cero. Vacío es sin dato; cualquier otra cosa es un cambio de la fuente. */
function conteo(v, donde) {
  if (v === undefined || v === null || v === '') return null;
  if (!Number.isInteger(v) || v < 0) throw new Error(`${donde}: «${String(v).slice(0, 40)}» no es un conteo; la sala cambió de formato`);
  return v;
}
const suma = (lista) => (lista.some((v) => v === null) ? null : lista.reduce((a, b) => a + b, 0));

/** La tabla viene por columnas; sale por filas. Los asteriscos de los encabezados remiten a notas al pie. */
function porFilas(datos, exige, donde) {
  const columnas = Object.entries(datos).map(([k, v]) => [k.replace(/\*/g, '').trim(), v]);
  const nombres = columnas.map(([k]) => k);
  const falta = exige.filter((c) => !nombres.includes(c));
  if (falta.length) throw new Error(`${donde}: falta la columna ${falta.join(', ')}; la sala cambió de formato`);
  return columnas[0][1].map((_, i) => Object.fromEntries(columnas.map(([k, v]) => [k, v[i]])));
}

const DE_DEPARTAMENTO = { confirmados: 'Confirmados', probables: 'Probables', casos: 'Total de casos', hospitalizados: 'Total de hospitalizados',
  fallecidos_atribuidos: 'Relacionados a dengue', fallecidos_en_investigacion: 'En investigación', fallecidos_total: 'Total de fallecidos' };

/** La tabla nacional por DIRESA, DIRIS o GERESA, sumada por departamento, más la fila NACIONAL. */
function leerDepartamentos(datos, enfermedad) {
  const donde = `${enfermedad}, tabla por departamento`;
  const campos = Object.entries(DE_DEPARTAMENTO).filter(([k]) => k !== 'hospitalizados' || enfermedad === 'leptospirosis');
  const filas = porFilas(datos, ['Unidad', ...campos.map(([, v]) => v)], donde);
  const grupos = new Map();
  for (const f of filas) {
    const d = departamentoDe(f.Unidad);
    grupos.set(d, [...(grupos.get(d) ?? []), f]);
  }
  const fila = (departamento, propias) => ({ departamento, ...Object.fromEntries(campos.map(([k, v]) => [k, suma(propias.map((f) => conteo(f[v], donde)))])) });
  const salen = [...[...grupos].map(([d, propias]) => fila(d, propias)), fila('NACIONAL', filas)];
  for (const f of salen) {
    if (f.confirmados + f.probables !== f.casos || f.fallecidos_atribuidos + f.fallecidos_en_investigacion !== f.fallecidos_total) throw new Error(`${donde}: ${f.departamento} no suma su total`);
  }
  return salen;
}

const DE_DISTRITO = { casos: 'Casos', fallecidos: 'Fallecidos', confirmados: 'Confirmados', probables: 'Probables', hospitalizados: 'Hospitalizados' };
/** El CDC marca algunos distritos con «****», una llamada a nota al pie; no es parte del nombre. */
const sinNotas = (t) => t.replace(/\*+/g, '').trim();
function leerDistritos(datos, enfermedad) {
  const donde = `${enfermedad}, tabla por distrito`;
  const campos = Object.entries(DE_DISTRITO).slice(0, enfermedad === 'dengue' ? 2 : 5);
  return porFilas(datos, ['Departamento', 'Provincia', 'Distrito', ...campos.map(([, v]) => v)], donde).map((f) => {
    if (!f.Departamento || !f.Provincia || !f.Distrito) throw new Error(`${donde}: una fila no dice su lugar`);
    return { departamento: departamentoDe(f.Departamento), provincia: sinNotas(f.Provincia), distrito: sinNotas(f.Distrito), ...Object.fromEntries(campos.map(([k, v]) => [k, conteo(f[v], donde)])) };
  });
}

/** Las provincias salen de sumar distritos; cada departamento tiene que dar lo que dice la tabla nacional. */
function sumarProvincias(distritos, departamentos, enfermedad) {
  const grupos = new Map();
  for (const f of distritos) {
    const clave = `${f.departamento}|${f.provincia}`;
    grupos.set(clave, [...(grupos.get(clave) ?? []), f]);
  }
  const provincias = [...grupos.values()].map(([f, ...resto]) => {
    const { distrito, departamento, provincia, ...cifras } = f;
    return { departamento, provincia, ...Object.fromEntries(Object.keys(cifras).map((k) => [k, suma([f, ...resto].map((x) => x[k]))])) };
  }).sort((a, b) => a.departamento.localeCompare(b.departamento) || a.provincia.localeCompare(b.provincia));
  for (const d of departamentos.filter((x) => x.departamento !== 'NACIONAL')) {
    const propias = provincias.filter((p) => p.departamento === d.departamento);
    const otras = ['confirmados', 'probables', 'hospitalizados'].filter((k) => propias.some((p) => k in p));
    for (const [k, total] of [['casos', d.casos], ['fallecidos', d.fallecidos_total], ...otras.map((k) => [k, d[k]])]) {
      const s = suma(propias.map((p) => p[k]));
      if (s !== total) throw new Error(`${enfermedad}, ${d.departamento}: sus provincias no suman los ${k} de la tabla nacional`);
    }
  }
  return provincias;
}

/** Una fila por lugar y semana publicada. Una semana que la tabla no trae no tiene fila. ``esperado`` es el acumulado del lugar. */
function leerSemanas(datos, columna, medida, donde) {
  const grupos = new Map();
  for (const f of porFilas(datos, [columna, 'Total'], donde)) {
    const lugar = columna === 'Departamento' ? departamentoDe(f[columna]) : 'provincia';
    const semanas = Object.entries(f).filter(([k]) => /^\d+$/.test(k)).map(([k, v]) => [Number(k), conteo(v, donde)]);
    if (suma(semanas.map(([, v]) => v)) !== f.Total) throw new Error(`${donde}: las semanas de ${f[columna]} no suman su total`);
    for (const [s, v] of semanas) {
      for (const l of columna === 'Departamento' ? [lugar, 'NACIONAL'] : [lugar]) grupos.set(`${l}|${s}`, (grupos.get(`${l}|${s}`) ?? 0) + v);
    }
  }
  return [...grupos].map(([k, valor]) => ({ departamento: k.split('|')[0], semana: Number(k.split('|')[1]), medida, valor }))
    .sort((a, b) => a.departamento.localeCompare(b.departamento) || a.semana - b.semana);
}

/** Dos desgloses separados: no se cruzan ni se suman entre sí. Cada uno tiene que dar el acumulado. */
function leerEdadSexo(datos, medida, esperado, donde) {
  const filas = porFilas(datos, ['Dimensión', 'Categoría', 'Confirmados', 'Secundario', 'Total'], donde).map((f) => ({
    medida, dimension: f.Dimensión, categoria: f.Categoría, confirmados: conteo(f.Confirmados, donde), probables: conteo(f.Secundario, donde), total: conteo(f.Total, donde) }));
  for (const d of ['Curso de vida', 'Sexo']) {
    const s = suma(filas.filter((f) => f.dimension === d).map((f) => f.total));
    if (s !== esperado) throw new Error(`La suma de ${d} no coincide con el acumulado`);
  }
  const rota = filas.find((f) => f.confirmados + f.probables !== f.total);
  if (rota) throw new Error(`${rota.categoria}: confirmados y probables no suman su total`);
  return filas;
}

const celda = (v) => (/[",\n\r]/.test(String(v ?? '')) ? `"${String(v).replaceAll('"', '""')}"` : String(v ?? ''));
const escribirCsv = (columnas, filas) => `${[columnas, ...filas.map((f) => columnas.map((c) => f[c]))].map((l) => l.map(celda).join(',')).join('\n')}\n`;
function leerCsv(texto, columnas, archivo) {
  if (!texto) return [];
  const filas = [[]];
  for (const m of texto.matchAll(/(?:"((?:[^"]|"")*)"|([^",\n]*))(,|\n|$)/g)) {
    if (m.index === texto.length) break;
    filas.at(-1).push(m[1] === undefined ? m[2] : m[1].replaceAll('""', '"'));
    if (m[3] === '\n') filas.push([]);
  }
  const [cabecera, ...resto] = filas.filter((f) => f.length);
  if (cabecera.join() !== columnas.join() || resto.some((f) => f.length !== columnas.length)) throw new Error(`${archivo} publicado no tiene las columnas esperadas; no se publica nada, para no borrar lo guardado`);
  return resto.map((f) => Object.fromEntries(columnas.map((c, i) => [c, f[i]])));
}

/** Nombres del CDC que no están así en la lista del INEI → ubigeo. Los códigos son los de python/enso/tablero/den_sala.py. */
const OTROS_UBIGEOS = { 'APURIMAC|GRAU|MARISCAL GAMARRA': '030703', 'CUSCO|LA CONVENCION|KIMBIRI': '080907', 'JUNIN|HUANCAYO|SAN PEDRO DE SANO': '120132',
  'LORETO|MARISCAL RAMON CASTILLA|SANTA ROSA DE LORETO': '160405', 'JUNIN|CHUPACA|SAN JUAN DE ISCOS': '120906' };
const limpio = (t) => simple(t).replace(/\(.*?\)/g, '').replace(/[^A-Z0-9]+/g, ' ').trim();
function indiceUbigeo(geo, otros = OTROS_UBIGEOS) {
  const indice = new Map(geo.departamentos.map((d) => [limpio(d.nombre), d.ubigeo]));
  const nombre = new Map([...geo.departamentos, ...geo.provincias].map((x) => [x.ubigeo, limpio(x.nombre)]));
  for (const p of geo.provincias) indice.set(`${nombre.get(p.ubigeo.slice(0, 2))}|${limpio(p.nombre)}`, p.ubigeo);
  for (const d of geo.distritos) indice.set(`${nombre.get(d.ubigeo.slice(0, 2))}|${nombre.get(d.ubigeo.slice(0, 4))}|${limpio(d.nombre)}`, d.ubigeo);
  for (const [k, u] of Object.entries(otros)) indice.set(k, u);
  return indice;
}
/** Vacío si el nombre no está en la lista: nunca se adivina. */
const ubigeoDe = (indice, f) => indice.get([f.departamento, f.provincia, f.distrito].filter(Boolean).map(limpio).join('|')) ?? '';

// @export
if (typeof module !== 'undefined') module.exports = { COLUMNAS, FUENTE_CDC, MEDIDAS, MEDIDAS_DE, simple, departamentoDe, leerDepartamentos, leerDistritos, sumarProvincias, leerSemanas, leerEdadSexo, escribirCsv, leerCsv, indiceUbigeo, ubigeoDe };
