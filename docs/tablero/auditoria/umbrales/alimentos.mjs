// Las fichas del subtema «Alimentos» del Tablero para la página de los expertos: qué es cada una, de dónde sale, cuánto vale hoy y con qué cortes se propone colorearla.
// Los números salen de alimentos-historia.json, la foto que escribe historia-alimentos.mjs. Los de los reportes en PDF van aquí, con su página.
import { readFileSync } from 'node:fs';

const lee = (r) => JSON.parse(readFileSync(new URL(r, import.meta.url), 'utf8'));
const MES = { Ene: '01', Feb: '02', Mar: '03', Abr: '04', May: '05', Jun: '06', Jul: '07', Ago: '08', Sep: '09', Oct: '10', Nov: '11', Dic: '12' };
const num = (x, dec = 0) => { const [e, f] = Math.abs(x).toFixed(dec).split('.'); return `${x < 0 ? '−' : ''}${e.length > 4 ? e.replace(/\B(?=(\d{3})+$)/g, '\u00a0') : e}${f ? `,${f}` : ''}`; };
const LEIDO = '2026-12-31', r2 = (x) => Math.round(x * 100) / 100;

// --- Piezas
const uno = (campo) => (v) => [[{ mira: 'valor', [campo]: v }]];
const [desde, hasta] = ['desde', 'hasta'].map(uno);
/** Los dos cortes de color, del lado que es malo. */
const corte = (peor, [ambar, rojo], porque, sustento = 'nuestro') => ({ rojo: (peor === 'sube' ? desde : hasta)(rojo), ambar: (peor === 'sube' ? desde : hasta)(ambar), mejora: [], minimo: 0, sustento, porque, estado: 'propuesta', de: 'Propuesta inicial' });
const sinColor = (porque) => ({ rojo: [], ambar: [], mejora: [], minimo: 0, sustento: 'nuestro', porque, estado: 'propuesta', de: 'Propuesta inicial' });
const SIN = 'No tenemos todavía con qué comparar este número: qué valor vino antes de que más familias dejaran de comer.';
const sin = (discutir, texto = SIN) => ({ tipo: 'sin', texto, discutir, enlace: null });
const exac = (tipo, porque) => ({ tipo, porque, partes: [] });
/** Lo que el Tablero muestra igual en los cuatro periodos, con las palabras de su página de alimentos. */
const igual = (v, q, f) => Object.fromEntries(['temporada', 'mes', 'semana', 'hoy'].map((p) => [p, { v, q, f, c: null, ...(p !== 'hoy' && { solo: 1 }) }]));
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic'], delMes = ([d]) => `${MESES[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
const ficha = (id, x) => ({ id, tema: 'alimentario', peor: 'sube', nota: '', incompletos: 0, puntos: [], suma: false, tasa: false, lugares: {}, habiles: false, donde: '', alcance: 'Todo el país', leido: LEIDO, nuevo: 1, enlaces: [], modo: 'ultimo', ...x });

const HDX = ['OCHA, qué alza de la canasta es alta para el Programa Mundial de Alimentos', 'https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md'];
const ALPS = ['Programa Mundial de Alimentos, método ALPS', 'https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf'];
const FAO = ['FAO, indicador 2.c.1 de precios anormales', 'https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf'];
const CARI = ['Programa Mundial de Alimentos, guía CARI, página 6', 'https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp271451.pdf'];
const BCRP = ['Banco Central, folleto institucional', 'https://www.bcrp.gob.pe/docs/sobre-el-bcrp/folleto/folleto-institucional-2.pdf'];

// --- De los precios y el ingreso del SIEA, semana por semana
const VISOR_SIEA = 'https://app.powerbi.com/view?r=eyJrIjoiNzlmYjZjNjAtMDgxNi00Mzg0LTlkM2QtMjFmOTdhY2MwZWQ3IiwidCI6IjdmMDg0NjI3LTdmNDAtNDg3OS04OTE3LTk0Yjg2ZmQzNWYzZiJ9';
const SEMANAS = 'La serie compara los 7 días que terminan cada sábado con los mismos 7 de cuatro semanas antes. El número grande cambia con el periodo que se elija, igual que en el Tablero.';
const SIN_VISTA = 'El visor del SIEA muestra cada precio y cada ingreso, pero no esta cuenta: por eso no hay captura.';
const OTROS = 'Hay otros dos métodos publicados, el ALPS y el 2.c.1 de la FAO, que además descuentan la estación. ¿Conviene pasar a uno de ellos?';
function semanal(h) {
  const de = (id, x) => ficha(id, { cada: 'semana', fuente: 'SIEA, MIDAGRI; cuenta del Tablero', url: VISOR_SIEA, nota: SEMANAS, leido: h.leido, puntos: h.puntos[id], lugares: h.lugares[id] || {}, visor: h.visor[id], ...x, evid: { c: [], f: SIN_VISTA, ...x.evid } });
  return [
    de('alimentos-dep-criticos', { nombre: 'Departamentos donde comer lo básico subió 10 % o más', que: 'Departamentos en «nivel crítico»: los mismos kilos de alimentos básicos cuestan 10 % más, o peor, que cuatro semanas antes', unidad: 'departamentos',
      escala: 'De los departamentos con precios suficientes, que cambian de una semana a otra: de 11 a 19 de 25 en dos años.', evid: { p: ['Por departamento se suma lo que cuestan al mes los kilos de alimentos básicos que come una persona, con los precios de su ciudad.', 'Se cuenta el departamento si esa suma subió 10 % o más.', 'La papa empuja la mayoría de los casos de diciembre de 2026.'] },
      enlaces: [HDX, ALPS], dano: sin('¿Cuántos departamentos a la vez hacen un problema nacional? ¿Pesan igual todos, o por población?'),
      corte: corte('sube', [2, 5], 'Que 10 % es mucho para un departamento viene del Programa Mundial de Alimentos. Cuántos departamentos hacen un problema del país es juicio nuestro: en dos años, 3 de cada 4 semanas no tuvieron ninguno.'),
      exactitud: exac('estimado', 'Usa precios de mercados de una ciudad por departamento y lo que comía cada persona en 2025, según el INEI. Los departamentos sin precios no se cuentan.') }),
    de('alimentos-costo-basico', { nombre: 'Costo de comer lo básico, por persona', que: 'Cuánto cuestan al mes los alimentos básicos que come una persona, en el departamento que queda en la mitad', unidad: 'soles por persona al mes',
      escala: 'Soles al mes por persona. No incluye pan ni comidas fuera del hogar: no es la canasta del INEI.', evid: { p: ['Kilos que consume una persona al mes, del INEI (Enaho 2025), por el precio de cada alimento en mercados minoristas.', 'De todos los departamentos con dato se toma el que queda en la mitad.'] },
      enlaces: [], dano: sin('¿Sirve el costo en soles, o basta con cuánto subió?'),
      corte: sinColor('Sin color a propósito: el número salta según qué departamentos informaron, y no solo porque los precios suban. El color va en «Alza del costo de comer lo básico».'),
      exactitud: exac('estimado', 'Combina precios de ciudades con el consumo de 2025. En «Último mes» entran 19 departamentos y en las otras vistas, 13 o 14: por eso da S/ 116 en una y S/ 132 en las otras.') }),
    de('alimentos-costo-alza', { nombre: 'Alza del costo de comer lo básico', que: 'Cuánto cambió lo que cuestan los alimentos básicos de una persona, en el departamento que queda en la mitad', unidad: '%',
      escala: 'Porcentaje de alza frente a cuatro semanas antes.', evid: { p: ['Los mismos kilos y alimentos en las dos fechas: solo cambia el precio.', 'Un departamento entra si hay precio de los dos momentos.'] },
      enlaces: [HDX, ALPS, FAO], dano: sin(OTROS),
      corte: corte('sube', [5, 10], 'El Programa Mundial de Alimentos llama alta a un alza de la canasta de 10 % o más en un mes. 5 %, la mitad, es juicio nuestro. Son los cortes que ya usa la página de alimentos.', 'publicado'),
      exactitud: exac('estimado', 'Usa precios de mercados de una ciudad por departamento. No descuenta la estación.') }),
    de('alimentos-suben-10', { nombre: 'Alimentos que suben 10 % o más', que: 'Cuántos alimentos básicos subieron 10 % o más de precio al consumidor, en el departamento que queda en la mitad', unidad: 'alimentos',
      escala: 'De unos 25 alimentos con precio esa semana.', evid: { p: ['Por alimento se toma el alza del departamento que queda en la mitad.', 'Se cuentan los que llegan a 10 %.'] },
      enlaces: [HDX], dano: sin('¿Cuentan igual todos los alimentos? La papa y el arroz pesan más que el ajo.'),
      corte: corte('sube', [2, 5], 'Sale de dos años de semanas: 3 de cada 4 no pasaron de 2 alimentos y 19 de cada 20, de 5.'),
      exactitud: exac('aproximado', 'Hay ciudades que no informan todos los días. En una semana, un alimento puede apoyarse en pocas ciudades: el alza del bonito de fines de diciembre sale de dos.') }),
    de('alimentos-lima-menos', { nombre: 'Alimentos que llegan menos a Lima', que: 'Cuántos alimentos básicos entraron a los mercados mayoristas de Lima 10 % menos, o peor', unidad: 'alimentos',
      escala: 'De los alimentos con ingreso esa semana: casi siempre 18.', alcance: 'Solo los mercados mayoristas de Lima.', evid: { p: ['Toneladas de 7 días frente a los mismos 7 días de cuatro semanas antes.', 'La última semana tiene la Navidad adentro, y entra menos de casi todo: en «Último mes» son 2 y no 10.'] },
      enlaces: [], dano: sin('¿Descontamos Navidad y Año Nuevo? ¿O se mira solo junto con el precio?', 'Que llegue menos no prueba que falte: puede venderse en otro lugar. No sabemos desde cuántos alimentos se nota en las ollas.'),
      corte: corte('sube', [6, 10], 'Sale de dos años de semanas: 3 de cada 4 no pasaron de 6 alimentos y 19 de cada 20, de 10.'),
      exactitud: exac('exacto', 'Es lo que registran los mercados mayoristas al entrar cada camión. No cuenta lo que se vende fuera de ellos.') }),
    de('alimentos-lima-cambio', { nombre: 'Ingreso a Lima de los alimentos básicos', que: 'Cuánto cambió el total de toneladas de 18 alimentos básicos que entran a los mercados mayoristas de Lima', unidad: '%', peor: 'baja',
      escala: 'Porcentaje frente a los mismos 7 días de cuatro semanas antes.', alcance: 'Solo los mercados mayoristas de Lima.', evid: { p: ['Se suman las toneladas de los 18 alimentos en cada tramo de 7 días y se comparan.', 'No es lo mismo que «Alimentos en Lima frente a lo usual», que mira un solo día y todos los productos.'] },
      enlaces: [], dano: sin('¿Descontamos Navidad y Año Nuevo?', 'Que llegue menos no prueba que falte: puede venderse en otro lugar.'),
      corte: corte('baja', [-4, -11], 'Sale de dos años de semanas: 1 de cada 4 bajó 4 % o más y 1 de cada 20, 11 % o más.'),
      exactitud: exac('exacto', 'Es lo que registran los mercados mayoristas al entrar cada camión. No cuenta lo que se vende fuera de ellos.') }),
    de('alimentos-mayor-alza', { nombre: 'La mayor alza al por mayor en Lima', que: 'El alimento básico que más subió de precio en los mercados mayoristas de Lima', unidad: '%',
      escala: 'Porcentaje de alza del alimento que más subió, que cambia de una semana a otra.', alcance: 'Solo los mercados mayoristas de Lima.', evid: { p: ['Se compara el precio promedio de las mismas variedades en los dos tramos, y se toma la mayor alza. Cada variedad cuenta según las toneladas que entraron a Lima en 2025.', 'Lima informa casi a diario: un salto aparece aquí antes que en las otras ciudades.'] },
      enlaces: [ALPS, FAO], dano: sin(`Un solo alimento que salta es común, sobre todo el limón. ${OTROS}`),
      corte: corte('sube', [73, 99], 'Sale de dos años de semanas: siempre hay un alimento que sube mucho, y un corte de 30 % habría estado encendido 7 de cada 10 semanas.'),
      exactitud: exac('exacto', 'Es el precio que registran los mercados mayoristas de Lima.') }),
  ];
}

// --- Del Banco Central y el INEI, mes por mes
const dia1 = (m) => { const [mes, ano] = m.split('.'); return `${ano}-${MES[mes]}-01`; };
const HOGAR = 4, LINEA = 307;
/** El mes que todavía no tiene ingreso publicado usa el último: así lo hace el Tablero. */
function contra(canasta, ingreso) {
  const orden = Object.entries(ingreso).map(([m, v]) => [dia1(m), v]).sort(), ultimo = (d) => orden.filter((x) => x[0] <= d).at(-1)?.[1];
  return canasta.filter(([d]) => ultimo(d)).map(([d, v]) => [d, r2(100 * v / ultimo(d))]);
}
export function delBanco(b) {
  const serie = (c) => Object.entries(b.series[c]).map(([m, v]) => [dia1(m), v]), canasta = serie('PN39445PM').map(([d, i]) => [d, HOGAR * LINEA * i / b.promedio2025.PN39445PM]);
  return { precios: serie('PN01273PM').map(([d, v]) => [d, r2(v)]), canasta: canasta.map(([d, v]) => [d, r2(v)]), sueldo: contra(canasta, b.series.PN02124PM), formal: contra(canasta, b.series.PN37696PM) };
}
function mensual(b) {
  const s = delBanco(b), fin = (l) => l.at(-1)[1], cuando = (l) => delMes(l.at(-1)), minimo = Object.values(b.series.PN02124PM).at(-1), formal = Object.values(b.series.PN37696PM).at(-1);
  const de = (id, x) => ficha(id, { cada: 'mes', donde: 'Lima Metropolitana', alcance: 'Solo Lima Metropolitana y el Callao.', ...x });
  const COMO = `Línea de pobreza extrema de Lima y Callao en 2025, S/ ${LINEA} por persona, por ${HOGAR} personas y por el alza de los alimentos desde entonces: S/ ${num(fin(s.canasta))} en noviembre de 2026.`;
  const ESTIMADA = exac('estimado', 'Es una estimación del equipo a partir de una línea del INEI. No es la canasta que publica el INEI ni lo que gasta una familia de verdad.');
  const PARTE = 'El Programa Mundial de Alimentos ordena a los hogares por la parte de su gasto que se va en comida: menos de 50 %, de 50 a 65 %, de 65 a 75 % y más de 75 %.';
  return [
    de('precios-lima-anual', { nombre: 'Alza de todos los precios en un año, Lima', que: 'Índice de precios de todos los productos y servicios frente al mismo mes del año anterior', unidad: '%', fuente: 'INEI, por el BCRP', url: 'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN01273PM/html', puntos: s.precios, visor: igual(`+${num(fin(s.precios), 1)}\u00a0%`, 'alza de todos los precios en un año, en Lima', cuando(s.precios)),
      escala: 'Porcentaje de alza frente al mismo mes del año anterior.', enlaces: [BCRP], evid: { c: ['n-ipc-lima'], p: ['6,27 % en noviembre de 2026. Es el mismo número en el informe del INEI y en la serie del Banco Central.', 'Sirve para comparar: los alimentos subieron 7,37 %, más que el resto.'] },
      dano: sin('¿Lo mantenemos, si ya está el alza de precios de todo el país?', 'No tenemos un dato por semana de familias que dejaron de comer o de comprar. El corte mira qué tan raro es el cambio, no qué daño causó.'),
      corte: corte('sube', [3, 6], '3 % es el techo del rango meta de inflación del Banco Central. El doble, para el rojo, es juicio nuestro: los mismos cortes que las otras alzas en un año.', 'publicado'), exactitud: exac('estimado', 'El INEI lo calcula con una muestra de productos y precios de Lima, no con todas las ventas. Es la cifra oficial.') }),
    de('comer-minimo', { nombre: 'Costo de comer lo mínimo, familia de cuatro en Lima', que: 'Cuánto cuesta al mes la comida mínima de cuatro personas, sin ningún otro gasto', unidad: 'soles al mes', fuente: 'INEI y BCRP; estimación del equipo', url: 'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN39445PM/html', puntos: s.canasta, visor: igual(`S/\u00a0${num(fin(s.canasta))}`, 'cuesta comer lo mínimo un mes, cuatro personas en Lima', cuando(s.canasta)),
      escala: 'Soles al mes, para cuatro personas. Solo comida.', enlaces: [BCRP], evid: { c: ['n-pobreza', 'bcrp-alimentos'], p: [COMO, '4 × 307 × 130,967 ÷ 121,4973 = 1323,71.', 'No es lo mismo que «Canasta de una familia de cuatro», que suma vivienda, transporte y otros gastos.'] },
      dano: sin('¿Sirve en soles, o basta con el alza de los alimentos?'), corte: { ...corte('sube', [3, 6], 'Se mira cuánto subió en un año y no los soles: 3 % es el techo del rango meta de inflación del Banco Central y 6 %, el doble, es juicio nuestro.', 'publicado'), rojo: [[{ mira: 'anual', desde: 6 }]], ambar: [[{ mira: 'anual', desde: 3 }]] }, exactitud: ESTIMADA }),
    de('comer-minimo-sueldo', { nombre: 'Parte del sueldo mínimo que se va en comer lo mínimo', que: 'La comida mínima de cuatro personas en Lima frente a un sueldo mínimo', unidad: '%', fuente: 'INEI y BCRP; estimación del equipo', url: 'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN02124PM/html', puntos: s.sueldo, visor: igual(`${num(fin(s.sueldo))}\u00a0%`, 'de un sueldo mínimo se va en comer lo mínimo, cuatro personas en Lima', cuando(s.sueldo)),
      escala: 'Más de 100 % quiere decir que un solo sueldo mínimo no alcanza para comer.', enlaces: [CARI], evid: { c: ['n-pobreza', 'bcrp-alimentos'], p: [COMO, `Entre el sueldo mínimo, S/ ${num(minimo)}: ${num(fin(s.sueldo), 2)} %.`, 'Bajó en octubre porque el sueldo mínimo subió de S/ 1130 a S/ 1230, no porque la comida bajara.'], f: 'Falta la captura de la serie del sueldo mínimo.' },
      dano: sin('Con un solo sueldo mínimo sale siempre en rojo. ¿Lo comparamos con 100 %, o con los ingresos reales de los hogares?'), corte: corte('sube', [50, 65], `${PARTE} Aquí se divide entre un sueldo y no entre el gasto del hogar: usar 50 y 65 es una referencia, no una medida igual.`, 'publicado'), exactitud: ESTIMADA }),
    de('comer-minimo-formal', { nombre: 'Parte del ingreso formal que se va en comer lo mínimo', que: 'La comida mínima de cuatro personas en Lima frente al ingreso promedio de un trabajador formal privado', unidad: '%', fuente: 'INEI, BCRP y SUNAT; estimación del equipo', url: 'https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN37696PM/html', puntos: s.formal, visor: igual(`${num(fin(s.formal))}\u00a0%`, 'del ingreso formal privado se va en comer lo mínimo, cuatro personas', `${cuando(s.formal)}, con el ingreso de octubre`),
      nota: 'Baja sola en los meses de utilidades y gratificaciones: marzo, julio y diciembre.', escala: 'La mayoría de quienes trabajan es informal y gana menos que esto.', enlaces: [CARI], evid: { c: ['n-pobreza', 'bcrp-alimentos'], p: [COMO, `Entre el ingreso promedio del sector formal privado, S/ ${num(formal)} en octubre, el último publicado: ${num(fin(s.formal), 2)} %.`], f: 'Falta la captura de la serie del ingreso formal.' },
      dano: sin('Deja fuera a los informales, que son la mayoría. ¿Hay un ingreso informal por mes que se pueda usar?'), corte: corte('sube', [50, 65], `${PARTE} Aquí se divide entre un ingreso y no entre el gasto del hogar: usar 50 y 65 es una referencia, no una medida igual.`, 'publicado'), exactitud: ESTIMADA }),
  ];
}

// --- De los reportes del MIDAGRI
const REPORTE8 = 'https://cdn.www.gob.pe/uploads/document/file/11141896/7645562-reporte-alertivo-n-08.pdf?v=1797464073', ALERTA5 = 'https://cdn.www.gob.pe/uploads/document/file/11152937/8748807-alerta-n-05.pdf?v=1797625092';
const SEMAFORO = 'El MIDAGRI pinta cada cultivo con su propio semáforo, pero no publica los números. En sus reportes 3, 6, 7 y 8 de 2026 puso en rojo lo que había bajado 12,3 % o más, y en ámbar lo que bajó entre 6,8 % y 10,3 %. −7 % y −12 % son esos límites, redondeados.';
/** [id, cómo se llama, de agosto a setiembre, de agosto a octubre, hectáreas usuales, sembradas]. Reportes 7 y 8 de 2026. */
const SIEMBRAS = [
  ['siembras', 'los principales cultivos', -16.9, -15.3, 579811, 491210], ['siembras-papa', 'papa', -15.8, -12.3, 170203, 149212],
  ['siembras-arroz', 'arroz', -13.7, -15.6, 99986, 84413], ['siembras-maiz', 'maíz amiláceo', -37.9, -26.7, 103123, 75544],
];
const siembra = ([id, que, set, oct, usual, sembradas]) => ficha(id, { nombre: `Siembras de ${que} frente a lo usual`, que: `Hectáreas sembradas de ${que} desde agosto frente al promedio de las últimas cinco campañas`, unidad: '%', cada: 'mes', peor: 'baja', fuente: 'MIDAGRI, Reporte alertivo de siembras N.º 08-2026', url: REPORTE8,
  nota: 'Cada mes suma desde agosto, el inicio de la campaña: no es lo sembrado solo en ese mes.', puntos: [['2026-09-01', set], ['2026-10-01', oct]], visor: igual(`${num(oct, 1)}\u00a0%`, `siembras de ${que}, frente a lo usual`, 'De agosto a octubre de 2026'), escala: 'Porcentaje frente a lo usual. Lo que no se siembra ahora falta en los mercados desde marzo.',
  evid: { c: ['n-siembras'], p: [`De agosto a octubre de 2026 se sembraron ${num(sembradas)} hectáreas; lo usual son ${num(usual)}: ${num(oct, 1)} %.`, `Hasta setiembre iba en ${num(set, 1)} % (reporte N.º 07).`, 'El reporte le pone el círculo rojo, su nivel de «alerta».'] },
  dano: sin('¿Cuánta siembra menos se nota después en el precio? Hay campañas pasadas para medirlo.', 'No hemos medido todavía cuánto sube el precio meses después de sembrar menos.'), corte: corte('baja', [-7, -12], SEMAFORO, 'publicado'), exactitud: exac('estimado', 'Son datos preliminares que el MIDAGRI corrige en reportes siguientes.') });
const cultivos = (id, nombre, valor, [ambar, rojo], porque, paso) => ficha(id, { nombre, que: `Hectáreas de cultivos ${id.includes('perdidos') ? 'perdidas' : 'afectadas'} por las lluvias en Piura y Tumbes, según el Ministerio de Agricultura`, unidad: 'hectáreas de cultivo', cada: 'mes', fuente: 'MIDAGRI, Alerta Agropecuaria N.º 5', url: ALERTA5, donde: 'Piura y Tumbes', alcance: 'Solo Piura y Tumbes.',
  puntos: [['2026-12-01', valor]], visor: igual(num(valor), `hectáreas de cultivos ${id.includes('perdidos') ? 'perdidas' : 'afectadas'} por lluvias en Piura y Tumbes, preliminar`, 'Al 16 dic'), escala: 'Hectáreas, en número redondo. No son las hectáreas inundadas que ve el satélite.', evid: { c: ['n-alerta-agro'], p: [paso, 'La alerta se elaboró el 16 de diciembre, y dice que la cifra es preliminar.', 'La misma alerta cita a los gremios arroceros, que hablan de hasta 40 000 hectáreas afectadas, sin verificación en campo: no se usa.'] },
  dano: sin('¿Desde cuántas hectáreas se activa el apoyo a los agricultores?', 'No sabemos cuántas familias perdieron su cosecha.'), corte: corte('sube', [ambar, rojo], porque), exactitud: exac('aproximado', 'El reporte dice «unas» y «cerca de». Es preliminar y todavía no se termina de evaluar en campo.') });
const danados = () => [
  cultivos('cultivos-afectados-ha', 'Hectáreas de cultivo afectadas por lluvias', 10000, [4900, 24600], 'Son 1 % y 5 % de las 491 210 hectáreas sembradas en el país hasta octubre. Los porcentajes son juicio nuestro.', 'Unas 10 000 hectáreas afectadas en Piura y Tumbes.'),
  cultivos('cultivos-perdidos-ha', 'Hectáreas de cultivo perdidas por lluvias', 1000, [2500, 4900], 'Son 0,5 % y 1 % de las 491 210 hectáreas sembradas en el país hasta octubre. Los porcentajes son juicio nuestro.', 'Cerca de 1 000 hectáreas perdidas, que son parte de las afectadas.'),
];

// --- Del pronóstico del SENAMHI
const CULTIVOS = [['Arroz', 'arroz', '01', 0], ['Maíz', 'maiz', '02', 1], ['Papa', 'papa', '03', 2], ['Quinua', 'quinua', '07', 3], ['Palta', 'palta', '08', 4]];
const MAPA = (n) => `https://idesep.senamhi.gob.pe/geoserver/wms/reflect?format=application/openlayers&layers=g_11_${n}:11_${n}_001_03_001_531_0000_00_00`;
const riesgos = (g) => CULTIVOS.map(([nombre, id, n]) => {
  const i = g.indicadores.find((x) => x.id === `riesgo-${id}`), son = g.riesgo[nombre]; if (!i || !son) throw new Error(`alimentos-historia.json no trae el riesgo de «${nombre}»: no se escribió nada`);
  const mes = `${i.hasta.slice(0, 7)}-01`, peores = Object.values(son).filter((v) => v >= 60).length;
  return ficha(`riesgo-${id}`, { nombre: `Cultivo de ${nombre.toLowerCase()} en riesgo por el clima`, que: `Parte del área de ${nombre.toLowerCase()} que el pronóstico del SENAMHI pone en riesgo alto o muy alto este mes`, unidad: '%', cada: 'mes', fuente: 'SENAMHI, riesgo agroclimático', url: MAPA(n), puntos: [[mes, i.valor]], visor: igual(`${num(i.valor, 1)}\u00a0%`, `del cultivo de ${nombre.toLowerCase()} está en riesgo alto o muy alto por el clima`, delMes([mes])),
    lugares: Object.fromEntries(Object.entries(son).map(([d, v]) => [d, [[mes, v]]])), escala: 'Es un pronóstico para el mes, no un daño medido.', evid: { c: [], p: [`${num(i.valor, 1)} % del área de ${nombre.toLowerCase()} del país, en diciembre de 2026.`, `Hay dato de ${Object.keys(son).length} departamentos; en ${peores}, es 60 % del cultivo o más.`, 'Se suma el área de cada zona del mapa por su nivel de riesgo.'], f: 'El mapa del SENAMHI no muestra este total: hay que sumarlo. Falta una captura.' },
    dano: sin('¿Cuánto del cultivo en riesgo alto se pierde de verdad? Falta comparar pronósticos pasados con cosechas.', 'No hemos comparado estos pronósticos con lo que después se cosechó.'), corte: corte('sube', [30, 60], 'El nivel de riesgo de cada zona es del SENAMHI. Cuánta área hace un problema es juicio nuestro: 30 % es cerca de un tercio del cultivo y 60 %, el doble. Hay un solo mes leído.'), exactitud: exac('estimado', 'Es un pronóstico del clima cruzado con el mapa de cultivos.') });
});

// --- Las reglas de la página de alimentos
const REPO = 'https://github.com/PillB/observatorio-enso-peru/blob/222720991a3348f1d8b4338069aef0542e85523b/';
const reglaDe = (id, nombre, que, [ambar, rojo], escala, porque, pasos, donde, discutir, enlaces = []) => ficha(id, { nombre: `Regla: ${nombre}`, que, unidad: '%', cada: 'dia', fuente: 'Regla del Tablero', url: `${REPO}${donde}`, nota: 'Es una regla que el Tablero ya usa para cada lugar, no una cifra del país.', escala, enlaces,
  evid: { c: [], p: pasos, f: 'No hay una fuente que capturar: la regla la pusimos nosotros.' }, dano: sin(discutir, 'No la hemos comparado con daños pasados.'), corte: corte('sube', [ambar, rojo], porque), exactitud: exac('exacto', 'Es una regla nuestra, no un dato.') });
const reglas = () => [
  reglaDe('regla-costo-basico', 'cuándo un departamento está en nivel crítico', 'Cuánto debe subir el costo de comer lo básico para que el Tablero ponga a un departamento en vigilancia o en nivel crítico', [5, 10], 'Porcentaje de alza en el periodo que se elija.', '10 % en un mes es lo que el Programa Mundial de Alimentos llama un alza alta de la canasta. 5 %, para vigilar, es juicio nuestro.', ['Desde 5 % el departamento sale «en vigilancia» y desde 10 %, «crítico».', 'La misma regla se usa en una semana y desde noviembre, aunque el 10 % publicado es para un mes.'], 'public/assets/js/tablero/publico/alimentos-modelo.js#L33', '¿Un mismo 10 % para una semana, un mes y desde noviembre?', [HDX]),
  reglaDe('regla-alza-alimento', 'desde cuánto se nombra el alza de un alimento', 'Cuánto debe subir un alimento en una ciudad para que el Tablero lo ponga entre las alzas críticas', [10, 30], 'Porcentaje de alza: 30 en un mes; 10 en una semana o un día.', 'Son los números que usa hoy la página de alimentos. Los dos son juicio nuestro.', ['En un mes, desde 30 %, con 5 registros o más y confirmada al por mayor.', 'En una semana o un día, desde 10 %.'], 'docs/tablero/alimentos.md?plain=1#L20', '¿Debe ser igual para la papa, que se come a diario, y para el ajo?', [ALPS, FAO]),
  reglaDe('regla-alza-carne', 'desde cuánto se nombra el alza de una carne', 'Cuánto debe subir el pollo, la res, el cerdo o la oveja en una ciudad para que el Tablero lo muestre', [10, 20], 'Porcentaje de alza: 20 en un mes; 10 en una semana o un día.', 'Son los números que usa hoy la página de alimentos. La carne sube menos de golpe que las verduras: por eso su corte es más bajo. Es juicio nuestro.', ['En un mes, desde 20 %, con 5 días o más de precios en cada mes.', 'En una semana o un día, desde 10 %.'], 'docs/tablero/alimentos.md?plain=1#L21', '¿Conviene uno solo para el pollo, que es la carne que más se come?'),
];

/** Las 25 fichas, en el orden en que se muestran. */
export const fichasDeAlimentos = (foto = lee('alimentos-historia.json')) => [...semanal(foto), ...mensual(foto.banco), ...SIEMBRAS.map(siembra), ...danados(), ...riesgos(foto.generales), ...reglas()];

const YA = { 'precio-alimentos-anual': ['alza de los alimentos en un año, en Lima', 1, '+'], 'inseguridad-alimentaria': ['de la población tuvo inseguridad alimentaria moderada o severa en 2025', 1, ''] };
/** Lo que el Tablero dice de una ficha de antes, con el último número de la propia ficha; nada si no es una de ellas. */
export function yaEnTablero(k) {
  const x = YA[k.id]; if (!x) return null;
  const [que, dec, signo] = x, [dia, v] = k.puntos.at(-1);
  return igual(`${signo}${num(v, dec)}\u00a0%`, que, k.id === 'inseguridad-alimentaria' ? 'Año 2025' : delMes([dia]));
}

// --- Las capturas. Las marcas van en partes de la hoja; las del detalle se sacan de las mismas con el recorte.
const HOJA = { w: 1241, a: 1754 }, H = '31 de diciembre, ';
const CAPTURAS = {
  'n-siembras': { t: 'MIDAGRI, Reporte alertivo del avance de siembras N.º 08-2026, página 1', u: REPORTE8, corte: [0.22, 0.205, 0.83, 0.39], m: [[0.735, 0.283, 0.041, 0.0832, 'Frente a lo usual: arroz −15,6 %, papa −12,3 %, maíz amiláceo −26,7 % y total nacional −15,3 %']] },
  'n-alerta-agro': { t: 'MIDAGRI, Alerta Agropecuaria N.º 5, página 1', u: ALERTA5, corte: [0.11, 0.295, 0.95, 0.5], m: [[0.135, 0.4045, 0.782, 0.0315, 'Unas 10 000 hectáreas afectadas y cerca de 1 000 perdidas']] },
  'n-pobreza': { t: 'INEI, evolución de la pobreza monetaria 2016-2025, página 58 del archivo', u: 'https://cdn.www.gob.pe/uploads/document/file/9911812/8088591-peru-evolucion-de-la-pobreza-monetaria-2016-2025.pdf#page=58', corte: [0.1, 0.05, 0.92, 0.4], m: [[0.405, 0.1335, 0.066, 0.018, 'Lima y Callao: S/ 307 por persona al mes']] },
  'n-ipc-lima': { t: 'INEI, informe de precios N.º 12, diciembre de 2026, página 1', u: 'https://cdn.www.gob.pe/uploads/document/file/11054527/8883430-informe-de-precios-n-12-diciembre-2026-variacion-de-los-indicadores-de-precios-de-la-economia.pdf', corte: [0.22, 0.205, 1, 0.31], m: [[0.8, 0.2705, 0.049, 0.0155, 'Lima Metropolitana: 6,27 %']] },
};
const r4 = (x) => Math.round(x * 1e4) / 1e4;
function enDetalle([x0, y0, x1, y1], m) {
  const [ancho, alto] = [x1 - x0, y1 - y0];
  return { w: Math.trunc(HOJA.w * x1) - Math.trunc(HOJA.w * x0), a: Math.trunc(HOJA.a * y1) - Math.trunc(HOJA.a * y0), m: m.map(([x, y, w, a, t]) => [r4((x - x0) / ancho), r4((y - y0) / alto), r4(w / ancho), r4(a / alto), t]) };
}
export const capturasDeAlimentos = (hora) => Object.fromEntries(Object.entries(CAPTURAS).map(([id, { t, u, corte: c, m }]) => [id, { z: enDetalle(c, m), t, u, h: `${H}${hora}`, d: 1, ...HOJA, m }]));
/** Las imágenes, como datos: la página es un solo archivo. */
export const imagenes = () => Object.fromEntries(Object.keys(CAPTURAS).flatMap((id) => [`${id}-z`, id]).map((n) => [n, `data:image/webp;base64,${readFileSync(new URL(`capturas/${n}.webp`, import.meta.url), 'base64')}`]));
