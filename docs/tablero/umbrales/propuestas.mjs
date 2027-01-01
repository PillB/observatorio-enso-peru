// Qué umbral de nivel se propone para cada indicador y de dónde sale. Orden de preferencia: un corte oficial; una fuente publicada; la historia (percentiles 75 y 95); el azar de
// una cuenta; y, solo si no hay nada, un juicio nuestro que lo dice. ``nivel: [medio, alto]``; sin él sale de la historia. ``mira``: valor (el número), tasa (por 100 000 en 2
// semanas) o anual (% frente al año pasado). ``base``: oficial, publicada, historia, derivada o juicio. En los textos, [nombre](enlace).
// ``cambio``: de dónde sale el del cambio si no es de su propia historia: {como: id} usa el de otro, {azar: x} el azar de una cuenta y {fijo, texto} uno puesto.

const F = {
  ops: '[meta de la OPS](https://www.paho.org/es/noticias/20-6-2024-pesar-record-casos-dengue-america-latina-caribe-mantiene-baja-tasa-letalidad)',
  lepto: '[estudio mundial de leptospirosis](https://pmc.ncbi.nlm.nih.gov/articles/PMC4574773)',
  ms: '[boletín de Mato Grosso del Sur, Brasil](https://agenciadenoticias.ms.gov.br/wp-content/uploads/2026/08/Boletim-Epidemiologico-Dengue-SE32-2026.pdf)',
  piura: '[umbrales del SENAMHI para el río Piura](https://www.gob.pe/institucion/senamhi/noticias/1467344-senamhi-da-a-conocer-umbrales-de-inundacion-en-la-cuenca-del-rio-piura)',
  chira: '12 de marzo de 2026: [1850 en Sullana, según el operador](https://servicios.regionpiura.gob.pe/datosh/pdf/2026-03-12), y [los cultivos arrasados, según El Tiempo](https://eltiempo.pe/local/sullana-crecida-del-rio-arraso-con-cultivos-de-arroz-y-platano/)',
  poechos: '[521 millones de m³ en la cota 106](https://diariocorreo.pe/edicion/piura/piura-proyectan-llenar-poechos-hasta-la-cota-106-para-almacenar-521-millones-de-m3-de-agua-noticia/)',
  nice: '[guía NG94 de NICE](https://www.nice.org.uk/guidance/ng94/documents/draft-guideline-39)',
  uci: '[revisión sobre la ocupación de cuidados intensivos](https://figshare.utas.edu.au/articles/journal_contribution/Optimal_occupancy_in_the_ICU_a_literature_review/22986377)',
  bcrp: '[Banco Central](https://www.bcrp.gob.pe/docs/sobre-el-bcrp/folleto/folleto-institucional-2.pdf)',
  alps: '[método ALPS del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf)',
  sunass: '[artículo 76 del reglamento de la SUNASS](https://busquedas.elperuano.pe/dispositivo/NL/2115294-1)',
  doe: '[formulario DOE-417 de Estados Unidos](https://doe417.pnnl.gov/files/DOE417_Form_Instructions.pdf)',
  coes: '[proyección del COES para 2026](https://www.infobae.com/peru/2026/12/23/no-habra-racionamiento-ni-apagones-por-falta-de-electricidad-lo-que-hay-detras-de-la-emergencia-del-sistema-electrico-nacional/)',
  minsa: '[ficha 30 del MINSA](https://hndac.gob.pe/wp-content/uploads/FICHA-30-DISPONIBILIDAD-DE-MEDICAMENTOS.pdf)',
  sofi: '[informe de Naciones Unidas de julio de 2026](https://www.paho.org/es/noticias/21-7-2026-informe-naciones-unidas-niveles-hambre-mundo-disminuyen-por-tercer-ano)',
  escuelas: '[87 101 servicios educativos públicos en 2025](https://escale.minedu.gob.pe/documents/inicio/Publicaciones/Boletin%20regional/Magnitudes-PERU.pdf)',
  vial: '[27 525 km de red vial nacional](https://elbuho.pe/?p=430764)',
  def: 'reportes [251](https://www.defensoria.gob.pe/wp-content/uploads/2025/02/Reporte-Mensual-de-Conflictos-Sociales-N-251-Enero-2025.pdf), [262](https://www.defensoria.gob.pe/wp-content/uploads/2026/01/Reporte-de-conflictos-sociales-n.%C2%BA-262-%E2%80%93-diciembre-2025.pdf) y [270](https://www.defensoria.gob.pe/wp-content/uploads/2026/09/Reporte-de-conflictos-sociales-n-270.pdf) de la Defensoría',
  euromomo: '[EuroMOMO](https://euromomo.eu/how-it-works/frequently-asked-questions)',
  hdx: '[Programa Mundial de Alimentos, según OCHA](https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md)',
  cari: '[guía CARI del Programa Mundial de Alimentos](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp271451.pdf)',
  siembras: 'reportes [3](https://cdn.www.gob.pe/uploads/document/file/9974754/7645562-reporte-alertivo-n-03.pdf?v=1778857223), [6](https://cdn.www.gob.pe/uploads/document/file/10445674/7645562-reporte-alertivo-n-06.pdf?v=1786638670), [7](https://cdn.www.gob.pe/uploads/document/file/10997349/7645562-reporte-alertivo-n-07.pdf?v=1795205423) y [8](https://cdn.www.gob.pe/uploads/document/file/11141896/7645562-reporte-alertivo-n-08.pdf?v=1797464073) de 2026',
  sinpad: '[catálogo de emergencias del observatorio](https://enso-peru.pages.dev/)',
};
const oficial = (nivel, texto, mas) => ({ nivel, base: 'oficial', texto, ...mas }), publicada = (nivel, texto, mas) => ({ nivel, base: 'publicada', texto, ...mas });
const juicio = (nivel, texto, mas) => ({ nivel, base: 'juicio', texto, ...mas }), historia = (texto, mas) => ({ base: 'historia', texto, ...mas });
const derivada = (nivel, texto, mas) => ({ nivel, base: 'derivada', texto, ...mas });
const comoEl = (id) => ({ como: id });
const YA = 'Son los mismos cortes con que el semáforo mira solo la cantidad.';
const estacional = (que) => juicio([15, 30], `${que} suben y bajan con la estación: por eso se comparan con las mismas semanas del año pasado y no con un número fijo. No hallamos un corte publicado; 15 % y 30 % son los que ya usa el semáforo.`, { mira: 'anual' });
const total = (id, que, sem) => ({ base: 'historia', aLaFecha: id, texto: `Es un total del año y nunca baja: solo se puede juzgar frente a otros años en la misma fecha. Para saber si empeora ahora, use «${sem}».`, cambio: comoEl(id), que });
const precio = () => historia(`El ${F.alps} y el [indicador 2.c.1 de la FAO](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf) comparan cada precio con lo usual de su propia historia, y la FAO pide al menos 5 años. Aquí hay dos: usamos el mismo principio con percentiles, sin quitar la estación.`);
const dano = (que, mas) => ({ base: 'historia', de: 'dano', texto: `Se cuenta lo nuevo de cada semana (${que}), no el total. Sale de las semanas de noviembre a abril desde 2016, en el ${F.sinpad}. Ese catálogo reúne más reportes que los del COEN que lee el Tablero: lo del COEN es un mínimo y puede quedar un nivel por debajo.`, ...mas });
const victimas = (que) => dano(que, { nivel: [1, 5], base: 'juicio', nota: 'Una sola víctima ya sube el nivel a medio, sea o no frecuente: eso es juicio nuestro.' });
const siembra = () => publicada([-7, -12], `El MIDAGRI pinta cada cultivo con su semáforo, pero no publica los números. En sus ${F.siembras} puso en rojo lo que había bajado 12,3 % o más, y en ámbar lo que bajó entre 6,8 % y 10,3 %. −7 % y −12 % son esos límites redondeados: es lectura nuestra, no un corte escrito por el ministerio.`,
  { periodo: 'desde agosto, frente a lo usual', cambio: { fijo: [2.5, 5], puntos: true, texto: 'Hay dos lecturas de esta campaña. Entre el nivel medio y el alto hay 5 puntos: bajar 2,5 es la mitad de esa distancia y 5, toda. Es juicio nuestro.' } });
const POCOS = (que) => ({ fijo: [50, 100], texto: `Casi todas las semanas son menos de 5 ${que}, y un porcentaje sobre tan pocos engaña. Se usa la regla general del Tablero: subir la mitad (50 %) es medio y duplicarse (100 %), alto.` });
const enRiesgo = () => juicio([30, 60], 'El riesgo de cada zona es del SENAMHI. Cuánta área hace un problema es juicio nuestro: 30 % es cerca de un tercio del cultivo y 60 %, el doble.', { periodo: 'en el mes', cambio: { fijo: [10, 20], puntos: true, texto: 'Hay un solo mes leído. Entre el nivel medio y el alto hay 30 puntos: subir 10 es un tercio de esa distancia y 20, dos tercios. Es juicio nuestro.' } });
const parteDelIngreso = (que) => publicada([50, 65], `La ${F.cari} ordena a los hogares por la parte de su gasto que se va en comida: es media desde 50 % y alta desde 65 %. ${que}`, { cambio: { fijo: [5, 10], puntos: true, texto: 'Hay 13 meses, y no alcanzan para comparar cambios. Entre el nivel medio y el alto hay 15 puntos: subir 5 es un tercio de esa distancia y 10, dos tercios. Es juicio nuestro.' } });
const regla = (nivel, texto, id) => juicio(nivel, texto, { cambio: { regla: id } });

export const PROPUESTAS = {
  // --- Enfermedades
  'dengue-se': juicio([50, 150], `Casos por 100 000 habitantes en 2 semanas. ${YA} No hallamos un corte publicado para dos semanas. Como referencia, el ${F.ms} llama media a una incidencia desde 100 y alta desde 300, pero en todo el año.`, { mira: 'tasa' }),
  'dengue-hospital-se': juicio([3, 10], `Hospitalizados por 100 000 habitantes en 2 semanas. ${YA} No hallamos un corte publicado.`, { mira: 'tasa' }),
  'dengue-muertes-se': juicio([0.05, 0.2], `Muertes por 100 000 habitantes en 2 semanas: 0,2 es una muerte por semana por cada millón de personas. ${YA}`, { mira: 'tasa' }),
  'dengue-letalidad': publicada([0.1, 0.2], `La ${F.ops} para la región es 0,05 %. Todo 2026 estuvo por encima, así que se proponen 2 y 4 veces la meta: el múltiplo es juicio nuestro.`),
  'dengue-graves': historia('Baja cuando se detectan más casos leves, así que un nivel bajo no basta para estar tranquilos.'),
  'dengue-distritos-local': juicio([95, 189], 'Son 1 de cada 20 y 1 de cada 10 de los 1892 distritos del país.'),
  'dengue-distritos-esporadico': juicio([189, 284], 'Son 10 % y 15 % de los 1892 distritos. Que baje puede ser malo: un distrito sale de aquí cuando pasa a tener contagio local.'),
  'dengue-dep-acelera': juicio([3, 5], 'De 25 departamentos: 3 son 1 de cada 8 y 5, 1 de cada 5.', { cambio: { azar: 3 } }),
  'dengue-confirmados-se': derivada([8700, 26000], 'Son los 50 y 150 casos por 100 000 en 2 semanas de «Casos de dengue por semana», llevados a una semana con 34,6 millones de habitantes: 50 × 346,4 ÷ 2 y 150 × 346,4 ÷ 2. Los confirmados llegan tarde: las últimas semanas siempre salen más bajas de lo que serán.', { cambio: comoEl('dengue-se') }),
  'dengue-muertes-confirmadas': derivada([200, 400], 'Es un total del año. Son 0,1 % y 0,2 % de los 211 492 casos de 2026, los cortes de «Muertes por cada 100 casos de dengue»: 211 y 423, redondeados. Cambia si cambia el total de casos.', { cambio: comoEl('dengue-muertes-se') }),
  'dengue-casos': total('dengue-se', 'casos', 'Casos de dengue por semana'),
  'dengue-muertes': derivada([200, 400], 'Es un total del año. Son 0,1 % y 0,2 % de los 211 492 casos de 2026, los cortes de «Muertes por cada 100 casos de dengue»: 211 y 423, redondeados. Para saber si empeora ahora, mire las muertes por semana.', { cambio: comoEl('dengue-muertes-se') }),
  'dengue-incidencia': publicada([100, 300], `Es un total del año por 100 000 habitantes, y el ${F.ms} lo juzga igual: media desde 100 y alta desde 300.`, { cambio: comoEl('dengue-se') }),
  'leptospirosis-se': juicio([1, 5], `Casos por 100 000 habitantes en 2 semanas. Un ${F.lepto} estima para la región andina 21,9 al año, cerca de 0,8 cada dos semanas. Medio es pasar de eso; alto, unas 6 veces: el múltiplo es juicio nuestro.`, { mira: 'tasa' }),
  'leptospirosis-hospital-se': juicio([0.3, 1], `Hospitalizados por 100 000 habitantes en 2 semanas. ${YA} Salen de lo visto en 2026.`, { mira: 'tasa' }),
  'leptospirosis-muertes-se': juicio([3, 7], 'Son tan pocas por semana que se cuentan de a una.', { cambio: { azar: 3 } }),
  'leptospirosis-letalidad': juicio([0.5, 1], 'La mitad de 2026 estuvo por debajo de 0,5 %. No hallamos una meta publicada.'),
  'leptospirosis-graves': historia('Baja cuando se detectan más casos leves, así que un nivel bajo no basta para estar tranquilos.'),
  'leptospirosis-dep-acelera': juicio([2, 4], 'De 25 departamentos. En 2026 el máximo fue 4.', { cambio: { azar: 2 } }),
  'leptospirosis-casos': derivada([9000, 45000], 'Es un total del año, y no hay años anteriores con que compararlo. Son los cortes por semana de «Casos de leptospirosis por semana» sostenidos todo el año: 1 y 5 por 100 000 cada 2 semanas × 26 × 346,4 = 9006 y 45 032.', { cambio: comoEl('leptospirosis-se') }),
  'leptospirosis-muertes': derivada([130, 250], 'Es un total del año. Son 0,5 % y 1 % de los 25 264 casos de 2026, los cortes de su letalidad: 126 y 253, redondeados.', { cambio: { azar: 107 } }),
  'diarreas-se': estacional('Las diarreas'), 'neumonias-se': estacional('Las neumonías'), 'neumonias-60-se': estacional('Las neumonías'), 'respiratorias-se': estacional('Las infecciones respiratorias'),
  ...Object.fromEntries([['diarreas-hospital-cambio', 'Episodios de diarrea por semana'], ['neumonias-hospital-cambio', 'Neumonías por semana, toda la población'], ['neumonias-5-cambio', 'Neumonías por semana, toda la población'], ['neumonias-5-hospital-cambio', 'Neumonías por semana, toda la población']].map(([id, de]) => [id, juicio([15, 30], 'Ya es un cambio: lo que va del año frente a la misma fecha de 2025. Se usan los 15 % y 30 % de las otras enfermedades con estación.', { cambio: { fijo: [5, 10], puntos: true, texto: `Hay una sola lectura. Entre el nivel medio y el alto hay 15 puntos: subir 5 es un tercio de esa distancia y 10, dos tercios. Es juicio nuestro. Para un cambio reciente es mejor «${de}».` } })])),
  'diarreas-casos': total('diarreas-se', 'episodios', 'Episodios de diarrea por semana'), 'neumonias-casos': total('neumonias-se', 'episodios', 'Neumonías por semana, toda la población'), 'respiratorias-casos': total('respiratorias-se', 'episodios', 'Infecciones respiratorias en menores de 5 años'),
  'diarreas-hospital': derivada([14000, 16000], 'Es un total del año. La fuente dice que son 13 578, un 10,6 % más que en la misma fecha de 2025: entonces eran 12 277. Medio es 15 % más que eso (14 118) y alto, 30 % más (15 960), redondeados.', { cambio: comoEl('diarreas-se') }),
  'neumonias-hospital': derivada([43000, 49000], 'Es un total del año. La fuente dice que son 33 806, un 9,6 % menos que en la misma fecha de 2025: entonces eran 37 396. Medio es 15 % más que eso (43 006) y alto, 30 % más (48 615), redondeados.', { cambio: comoEl('neumonias-se') }),
  'diarreas-muertes': juicio([40, 50], 'Es un total del año, y solo tenemos el de 2026 (32). Medio y alto son lo que ya no se explica por azar si lo normal fuera eso: 32 + 1,28 × √32 = 39 y 32 + 2,5 × √32 = 46, redondeados hacia arriba. Falta el total de otros años.', { cambio: { azar: 32 } }),
  'neumonias-muertes': derivada([3700, 4200], 'Es un total del año, y solo tenemos el de 2026 (3218). Medio y alto son 15 % y 30 % más, los mismos pasos de los episodios: 3701 y 4183, redondeados. Falta el total de otros años.', { cambio: comoEl('neumonias-se') }),
  'neumonias-60-muertes': derivada([3000, 3400], 'Es un total del año, y solo tenemos el de 2026 (2617). Medio y alto son 15 % y 30 % más, los mismos pasos de los episodios: 3010 y 3402, redondeados. Falta el total de otros años.', { cambio: comoEl('neumonias-60-se') }),
  'neumonias-5-muertes': derivada([150, 170], 'Es un total del año, y solo tenemos el de 2026 (134). Medio y alto son 15 % y 30 % más, los mismos pasos de los episodios: 154 y 174, redondeados. Falta el total de otros años.', { cambio: comoEl('neumonias-se') }),
  'respiratorias-razon': derivada([8600, 9300], 'Es un total del año por 10 000 menores de 5. Son los cortes de los episodios en lo que va del año pasados a tasa: 1 740 291 episodios son 7790 por 10 000, así que 1 930 000 son 8640 y 2 070 000 son 9266, redondeados.', { cambio: comoEl('respiratorias-se') }),
  'regla-dengue-minimo': regla([100, 1000], 'Es una regla del Tablero para cada departamento, no una medida. 100 casos por semana es la de hoy. 1000 es el corte alto del dengue, 150 por 100 000 en 2 semanas, para un departamento medio de 1,4 millones: 1039, redondeado.', 'dengue-se'),
  // --- Inundación
  'lluvia-distritos-naranja': juicio([189, 378], 'El nivel de cada distrito es oficial, del SENAMHI. Cuántos hacen un problema nacional es juicio nuestro: 1 de cada 10 y 1 de cada 5 de los 1892 distritos.'),
  'lluvia-distritos-rojo': juicio([19, 95], 'El nivel de cada distrito es oficial, del SENAMHI. Cuántos hacen un problema nacional es juicio nuestro: 1 de cada 100 y 1 de cada 20 de los 1892 distritos.'),
  'rio-umbral': juicio([5, 20], 'El umbral de cada estación es oficial, del SENAMHI. Cuántas estaciones hacen un nivel nacional es juicio nuestro, sin historia que lo respalde. Cuenta igual una en amarillo que una en rojo.', { cambio: { azar: 14 } }),
  'fallecidos-lluvias': victimas('fallecidos'), 'desaparecidos-lluvias': { ...victimas('desaparecidos'), cambio: { azar: 1 } }, 'fallecidos-huaicos': victimas('fallecidos'), 'desaparecidos-huaicos': { ...victimas('desaparecidos'), cambio: { azar: 1 } },
  'heridos-lluvias': dano('heridos'), 'damnificados-lluvias': dano('damnificados', { minimo: 200 }), 'afectados-lluvias': dano('afectados', { minimo: 1000 }), 'viviendas-destruidas-lluvias': dano('viviendas destruidas'),
  'heridos-huaicos': dano('heridos', { nivel: [3, 14], nota: 'El medio se sube de 1 a 3: un solo herido no distingue una semana mala.' }), 'damnificados-huaicos': dano('damnificados', { minimo: 20 }), 'afectados-huaicos': dano('afectados', { minimo: 50 }), 'viviendas-destruidas-huaicos': dano('viviendas destruidas'),
  'caudal-piura-ciudad': oficial([1300, 1900], `Son los umbrales naranja y rojo del puente Sánchez Cerro: ${F.piura}. El amarillo, 900, queda dentro del nivel bajo.`, { minimo: 650 }),
  'caudal-tambogrande': oficial([700, 1200], `Son los umbrales naranja y rojo de Tambogrande: ${F.piura}. El amarillo, 500, queda dentro del nivel bajo.`, { minimo: 350 }),
  'caudal-sullana': juicio([1800, 2500], `Corte provisional: el equipo lo aceptó el 31 de diciembre de 2026, a la espera de un ingeniero del río, porque no hay un umbral oficial para este punto. Se comparó con los reportes de desborde desde 2016: en 11 crecidas de 1300 a 1799 no hubo ninguno; de 1800 a 2499 hubo en 1 de 3 (${F.chira}) y desde 2500, en 4 de 6. Son pocos casos. Vale para lo más alto en 24 horas, que es lo que se comparó. Aguas abajo, en el puente Simón Rodríguez, la prensa cita 1300 como rojo del SENAMHI.`, { minimo: 900 }),
  'poechos-descarga': derivada([1800, 2500], `Lo que suelta la represa pasa por Sullana: se usan los cortes provisionales de ese punto. No se probaron para la represa. No descuenta lo que entra o sale en el camino.`, { minimo: 900 }),
  'poechos-entrada': derivada([1800, 2500], `Con la represa casi llena, lo que entra tiene que salir hacia Sullana: se usan los cortes provisionales de ese punto. No se probaron para la represa. Con espacio libre, el riesgo es menor.`, { minimo: 900 }),
  'poechos-volumen': juicio([390, 470], `Mira el riesgo de quedarse sin espacio para frenar una crecida, no la falta de agua para riego. Son 75 % y 90 % de lo que se proyectó guardar: ${F.poechos}. Los porcentajes son juicio nuestro.`, { minimo: 200 }),
  'avisos-lluvia-rojo-dias': juicio([1, 5], 'Días de la semana con algún aviso rojo del SENAMHI. Un día ya es medio; 5 de 7, casi toda la semana. Desde el 21 de noviembre fue alto casi siempre.', { cambio: { fijo: [2, 4], puntos: true, texto: 'Se mide en días y no en porcentaje, porque son 7 a lo más: 2 días más que la semana anterior es medio y 4 es más de media semana. Es juicio nuestro, con 9 semanas de historia.' } }),
  'avisos-lluvia-nuevos': juicio([6, 8], 'En 9 semanas hubo de 3 a 6 avisos nuevos, 5 lo más común. Medio es llegar al máximo visto; alto, lo que por azar pasaría 1 de cada 8 semanas: 5 + 1,28 × √5 = 7,9. Un aviso largo en rojo es peor que tres cortos en amarillo: mire también los días en rojo.', { cambio: { azar: 5 } }),
  'umbral-lluvia': juicio([10, 20], 'Había 194 estaciones con dato: 10 es 1 de cada 20 y 20, 1 de cada 10. Hay una sola lectura.', { cambio: { azar: 7 } }),
  'inundado-ha': juicio([10000, 20000], 'Hay una sola pasada del satélite, 17 702 hectáreas, y no hallamos una publicación que diga desde cuánto es grave. 10 000 hectáreas son 100 km². Es el umbral con menos sustento de la inundación: pide el criterio de quien conoce Piura.', { cambio: { fijo: [25, 50], texto: 'No hay otra pasada con que comparar. 25 % y 50 % son juicio nuestro: el radar no ve toda el agua, y un cambio menor puede ser de la imagen y no del agua.' } }),
  'vias-crecida': derivada([1400, 2800], `Son 5 % y 10 % de los ${F.vial}: 1376 y 2753 km, redondeados. El modelo puede avisar de más y hay una sola lectura; los porcentajes son juicio nuestro.`, { cambio: { fijo: [25, 50], texto: 'Hay una sola lectura. 25 % y 50 % son juicio nuestro, altos a propósito: el modelo cambia de una corrida a otra.' } }),
  'avisos-lluvia': juicio([3, 5], 'Con unos 5 avisos nuevos por semana que duran 2 o 3 días, lo usual son 2 a la vez; por azar se llega a 3 o más 1 de cada 3 días y a 5 o más, 1 de cada 19. El nivel de cada aviso, que es oficial, importa más que cuántos hay.', { cambio: { azar: 3 } }),
  'regla-lluvia-probable': regla([20, 40], 'Es la regla que ya usa el Tablero para cada ciudad, no una medida: desde 20 % el tema deja el verde y desde 40 % la ciudad se cuenta.'),
  'regla-tormentas': regla([20, 40], 'Es una regla del Tablero para cada distrito, no una medida: hoy marca desde 20 %. Para el alto se propone 40 %, el mismo de la lluvia probable.'),
  // --- Huaicos
  'vias-cerradas': juicio([3, 10], 'Hay 9 días de historia, todos en plena emergencia. Un solo cierre que aísle una ciudad puede ser más grave que diez.', { cambio: { azar: 15 } }),
  'vias-departamentos-cerradas': juicio([3, 5], 'De 25 departamentos: 5 es 1 de cada 5. Hay 9 días de historia, todos en plena emergencia, de 2 a 4.', { cambio: { azar: 4 } }),
  'vias-restringidas': juicio([140, 150], 'Hay 9 días de historia, y casi no cambia: entre 116 y 126. Medio y alto son lo que ya no se explica por azar alrededor de 122: 122 + 1,28 × √122 = 136 y 122 + 1,96 × √122 = 144, redondeados hacia arriba. Como toda la historia es de emergencia, lo normal puede ser mucho menos.', { cambio: { azar: 124 } }),
  'quebradas-distritos': juicio([189, 378], 'El aviso es oficial, del SENAMHI. Cuántos distritos hacen un nivel nacional es juicio nuestro: 1 de cada 10 y 1 de cada 5 de los 1892. Aquí también entra el amarillo.', { cambio: comoEl('lluvia-distritos-naranja') }),
  'expuestos-escuelas': derivada([8700, 17000], `Es 1 de cada 10 y 1 de cada 5 de los ${F.escuelas}: 8710 y 17 420, redondeados. La misma proporción que se usa para los distritos en aviso.`, { cambio: comoEl('lluvia-distritos-naranja') }),
  'expuestos-ccpp': derivada([15000, 30000], 'No pudimos leer un total de centros poblados. Se llevan los cortes de las escuelas con la proporción del aviso del 29 de diciembre: 14 546 centros por 8435 escuelas = 1,72; 8710 × 1,72 y 17 420 × 1,72, redondeados.', { cambio: comoEl('lluvia-distritos-naranja') }),
  'expuestos-salud': derivada([1600, 3300], 'No pudimos leer un total de establecimientos. Se llevan los cortes de las escuelas con la proporción del aviso del 29 de diciembre: 1593 establecimientos por 8435 escuelas = 0,19; 8710 × 0,19 y 17 420 × 0,19, redondeados.', { cambio: comoEl('lluvia-distritos-naranja') }),
  'expuestos-vias': derivada([2800, 5500], `Son 1 de cada 10 y 1 de cada 5 de los ${F.vial}: 2753 y 5505, redondeados.`, { cambio: comoEl('lluvia-distritos-naranja') }),
  'lagunas-alerta': juicio([1, 2], 'Una sola laguna que se desborda puede causar un desastre: una ya es medio y dos, alto.', { cambio: { azar: 2 } }),
  // --- Alimentario
  'precio-alimentos-anual': publicada([3, 6], `3 % es el techo del rango meta de inflación del ${F.bcrp}, que es para todos los precios y no solo alimentos. El doble, para el alto, es juicio nuestro.`),
  'precio-alimentos-mes': juicio([0.6, 1.2], 'Se pasó de 1,2 % 1 de cada 10 meses en tres años; la mitad es medio.'),
  'mercado-total-cambio': juicio([-13, -25], 'Lo malo es que baje. De −13 % se bajó 1 de cada 10 días en el último año, y de −25 %, muy pocos. Es el mercado de Lima: no dice si falta comida en otra región.'),
  'mercado-total': historia('Lo malo es que baje. Unos días de la semana entra mucho más que otros: para un día suelto es mejor «Alimentos en Lima frente a lo usual», que ya lo descuenta.'),
  'mercado-papa': historia('Lo malo es que baje. Unos días de la semana entra mucho más que otros: conviene mirarlo en la semana.'),
  ...Object.fromEntries(['papa', 'cebolla', 'limon', 'tomate', 'zanahoria', 'pollo'].map((x) => [`precio-${x}`, precio()])),
  'vias-entre-departamentos': juicio([3, 6], 'Por estas carreteras llegan los alimentos. Hay dos días de historia: es un punto de partida.', { cambio: { azar: 5 } }),
  'departamentos-aislados': juicio([1, 2], 'Un departamento aislado ya corta el abastecimiento de su población. El corte de esta ficha pinta rojo desde uno: si prefieren eso, no queda un nivel medio.', { cambio: { azar: 1 } }),
  'precios-anual': publicada([3, 6], `3 % es el techo del rango meta de inflación del ${F.bcrp}. El doble, para el alto, es juicio nuestro.`),
  'canasta-familia': publicada([3, 6], `Se mira cuánto subió en un año, en %, y no los soles: 3 % es el techo del rango meta de inflación del ${F.bcrp} y 6 %, el doble. Hay un solo mes leído.`, { mira: 'anual', cambio: comoEl('precios-anual') }),
  'inseguridad-alimentaria': publicada([23, 26], `Se compara con lo publicado para 2025: 22,9 % en América Latina y el Caribe y 25,8 % en el mundo, según el ${F.sofi}. Es un dato del año entero y no se mueve con la emergencia.`, { cambio: { fijo: [2, 4], puntos: true, texto: 'Sale una vez al año y tenemos un solo año. 2 y 4 puntos son juicio nuestro: 2,9 puntos es lo que separa a América Latina del mundo.' } }),
  'produccion-caidas': juicio([5, 10], 'Hay una sola lectura (12). Son 1 de cada 5 y 2 de cada 5 si cada caída fuera de un departamento distinto; un producto cuenta en cada departamento donde cae.', { cambio: { azar: 12 } }),
  'cultivos-riesgo-muy-alto': juicio([5, 10], 'De 25 departamentos: 5 es 1 de cada 5 y 10, 2 de cada 5. Hay un solo mes leído.', { cambio: { azar: 13 } }),
  combustible: juicio([1, 2], 'Una declaratoria del MINEM ya es una alerta oficial. Dos a la vez, el alto, es juicio nuestro.', { cambio: { azar: 2 } }),
  'gas-departamentos': juicio([1, 3], 'Un departamento en emergencia ya es una alerta oficial. Tres, el alto, es juicio nuestro.', { cambio: { azar: 3 } }),
  'ayuda-alimentos': juicio([19, 95], 'Son 1 de cada 100 y 1 de cada 20 de los 1892 distritos. Aquí el nivel mide cuánta ayuda se mueve, no un peligro: que suba puede ser bueno, porque llega, o malo, porque hace falta.', { periodo: 'en 30 días', cambio: { azar: 15 } }),
  // --- La página de alimentos: cuatro semanas frente a las cuatro anteriores, con dos años de semanas
  'alimentos-dep-criticos': juicio([2, 5], `El 10 % con que se cuenta a un departamento viene del ${F.hdx}. Cuántos hacen un problema del país es juicio nuestro: 5 es 1 de cada 5 de los 25 departamentos y 2, algo menos de la mitad de eso.`, { periodo: 'en cuatro semanas', cambio: POCOS('departamentos') }),
  'alimentos-costo-basico': historia('Cuidado: también sube o baja según qué departamentos informaron esa semana. Para saber si comer se encarece es mejor «Alza del costo de comer lo básico».', { periodo: 'por persona al mes' }),
  'alimentos-costo-alza': publicada([5, 10], `El ${F.hdx} llama alta a un alza de la canasta de 10 % o más en un mes. 5 %, la mitad, es juicio nuestro. No descuenta la estación, como sí hace el ${F.alps}.`, { periodo: 'en cuatro semanas' }),
  'alimentos-suben-10': historia('Cuántos de unos 25 alimentos subieron 10 % o más en cuatro semanas.', { periodo: 'en cuatro semanas', cambio: POCOS('alimentos') }),
  'alimentos-lima-menos': historia('Cuántos de hasta 18 alimentos entraron a Lima 10 % menos en cuatro semanas. Navidad y Año Nuevo bajan el ingreso de casi todos: en esas semanas conviene mirar «Último mes».', { periodo: 'en cuatro semanas' }),
  'alimentos-lima-cambio': historia('Lo malo es que baje. Navidad y Año Nuevo bajan el ingreso de casi todo: en esas semanas conviene mirar «Último mes».', { periodo: 'en cuatro semanas', nivel: [-4, -11] }),
  'alimentos-mayor-alza': historia('Siempre hay un alimento que sube mucho, y un corte de 30 % habría estado encendido 7 de cada 10 semanas.', { periodo: 'en cuatro semanas' }),
  'precios-lima-anual': publicada([3, 6], `3 % es el techo del rango meta de inflación del ${F.bcrp}. El doble, para el alto, es juicio nuestro.`, { cambio: comoEl('precios-anual') }),
  'comer-minimo': publicada([3, 6], `Se mira cuánto subió en un año, en %, y no los soles: 3 % es el techo del rango meta de inflación del ${F.bcrp} y 6 %, el doble, es juicio nuestro.`, { mira: 'anual', cambio: comoEl('precio-alimentos-anual') }),
  'comer-minimo-sueldo': parteDelIngreso('Aquí se divide entre un solo sueldo mínimo y no entre el gasto del hogar: es una referencia, y con ella sale siempre alto. Más de 100 % quiere decir que no alcanza.'),
  'comer-minimo-formal': parteDelIngreso('Aquí se divide entre el ingreso de un trabajador formal y no entre el gasto del hogar: es una referencia. Baja sola en marzo, julio y diciembre, por utilidades y gratificaciones.'),
  siembras: siembra(), 'siembras-papa': siembra(), 'siembras-arroz': siembra(), 'siembras-maiz': siembra(),
  'cultivos-afectados-ha': derivada([4900, 24600], 'Son 1 % y 5 % de las 491 210 hectáreas sembradas en el país de agosto a octubre de 2026: 4912 y 24 561, redondeados. Los porcentajes son juicio nuestro.', { periodo: 'desde que empezaron las lluvias', cambio: { fijo: [50, 100], texto: 'Hay una sola lectura. Se usa la regla general del Tablero: subir la mitad (50 %) es medio y duplicarse (100 %), alto.' } }),
  'cultivos-perdidos-ha': derivada([2500, 4900], 'Son 0,5 % y 1 % de las 491 210 hectáreas sembradas en el país de agosto a octubre de 2026: 2456 y 4912, redondeados. Una hectárea perdida pesa más que una afectada: por eso el corte es más bajo. Los porcentajes son juicio nuestro.', { periodo: 'desde que empezaron las lluvias', cambio: { fijo: [50, 100], texto: 'Hay una sola lectura. Se usa la regla general del Tablero: subir la mitad (50 %) es medio y duplicarse (100 %), alto.' } }),
  'riesgo-arroz': enRiesgo(), 'riesgo-maiz': enRiesgo(), 'riesgo-papa': enRiesgo(), 'riesgo-quinua': enRiesgo(), 'riesgo-palta': enRiesgo(),
  'regla-costo-basico': regla([5, 10], `Es la regla que ya usa la página de alimentos para cada departamento, no una medida: desde 5 % está en vigilancia y desde 10 %, en nivel crítico. El 10 % en un mes es del ${F.hdx}.`, 'alimentos-costo-alza'),
  'regla-alza-alimento': regla([10, 30], 'Es la regla que ya usa la página de alimentos para cada ciudad, no una medida: en una semana nombra un alimento desde 10 % y en un mes, desde 30 %.'),
  'regla-alza-carne': regla([10, 20], 'Es la regla que ya usa la página de alimentos para cada ciudad, no una medida: en una semana nombra una carne desde 10 % y en un mes, desde 20 %.'),
  // --- Servicios
  'agua-cortes': juicio([57, 79], 'Vale para los cortes de todo el día. El Tablero cuenta los que están abiertos a la vez, y ahí la misma frecuencia da 32 y 43.'),
  'agua-imprevistos': juicio([42, 55], 'Vale para los cortes de todo el día. El Tablero cuenta los que están abiertos a la vez, y ahí la misma frecuencia da 22 y 30.'),
  'desague-cortes': juicio([2, 4], 'Es raro que haya más de uno.', { cambio: { azar: 1 } }),
  'agua-empresas-calladas': juicio([2, 3], 'Mide si las empresas avisan, no si falta agua. 3 es lo más que hubo.', { cambio: { azar: 2 } }),
  'luz-cortes': juicio([24, 41], 'Hay un mes de historia: es un punto de partida.'),
  'luz-usuarios': juicio([300000, 450000], `Hay un mes de historia. Como referencia, el ${F.doe} obliga a reportar un solo corte desde 50 000 clientes; aquí se suman todos los del día.`),
  'demanda-electrica-cambio': juicio([6, 9], 'Compara con el año pasado. Falta la reserva del sistema para saber si de verdad aprieta.', { cambio: {} }),
  'demanda-electrica-max': publicada([8400, 8700], `La ${F.coes} era de 8646 MW como máximo del año: el alto es pasar de eso. El medio es juicio nuestro.`, { piso: [1, 3] }),
  'agua-mas-18h': publicada([10, 16], `Las 18 horas son las del ${F.sunass}: desde ahí la empresa debe dar agua por otro medio. Cuántos cortes hacen un nivel es juicio nuestro.`),
  'agua-conexiones': juicio([400000, 450000], 'Hay un mes de historia: es un punto de partida.'),
  'agua-conexiones-18h': juicio([25000, 75000], `Las 18 horas son las del ${F.sunass}; la cantidad de conexiones es juicio nuestro, con un mes de historia.`),
  'cortes-anunciados': juicio([12, 14], 'Hay una sola lectura (8). Medio y alto son lo que ya no se explica por azar si lo normal fuera eso: 8 + 1,28 × √8 = 11,6 y 8 + 1,96 × √8 = 13,5, redondeados hacia arriba. Un corte anunciado deja prepararse: pesa menos que uno imprevisto.', { periodo: 'para los próximos 4 días', cambio: { azar: 8 } }),
  'luz-abiertos': juicio([5, 20], 'Cortes sin hora de retorno. Hay una sola lectura: es un punto de partida.', { cambio: { azar: 5 } }),
  'regla-agua-horas': regla([6, 8], 'Es la regla que ya usa el Tablero para cada distrito, no una medida. El '.concat(F.sunass, ' pide dar agua por otro medio desde las 18 horas: la nuestra avisa antes.')),
  'regla-luz-horas': regla([4, 8], 'Es una regla del Tablero para cada corte, no una medida. Hoy cualquier corte sin retorno es ámbar y desde 8 horas es rojo; aquí el medio empieza a la mitad.'),
  'regla-luz-usuarios': regla([10000, 50000], `Es una regla del Tablero para cada corte, no una medida. 50 000 clientes es el corte del ${F.doe}; el medio, 1 de cada 5 de eso, es juicio nuestro.`),
  // --- Sanitario
  'hospitalizacion-ocupacion': publicada([85, 90], `La ${F.nice}, del Reino Unido, pide planificar para no pasar de 90 %; 85 % es el límite que se usaba antes.`),
  'uci-ocupacion': publicada([85, 90], `Se usan los de hospitalización, de la ${F.nice}; llevarlos a cuidados intensivos es juicio nuestro. Una ${F.uci} pone lo ideal en 70 a 75 %: con ese criterio, todo el último año estaría por encima.`),
  'camas-disponibles': juicio([-5, -15], 'Lo malo es que baje. Compara con las mismas semanas del año pasado: de un día a otro engaña, porque en domingos y feriados informan menos hospitales.', { mira: 'anual' }),
  'uci-disponibles': juicio([-10, -20], 'Lo malo es que baje. Compara con las mismas semanas del año pasado.', { mira: 'anual' }),
  'camas-dengue-por-hospital': juicio([3, 4], 'Casi nunca se pasó de 4 en tres años. No depende de cuántos hospitales informan, y por eso es más firme que el total de camas.'),
  'camas-dengue-ocupadas': juicio([450, 800], 'Sube también porque informan más hospitales: mire a la vez las camas por hospital. El semáforo pide además que crezca para llegar a rojo.'),
  'uviclin-ocupacion': juicio([60, 80], 'Más bajo que en hospitalización, por precaución: no tenemos una fuente que diga qué tan rápido se llenan estas camas.'),
  'uviclin-camas': historia('Habilitar camas es una respuesta y también señal de que hacen falta.'),
  'camas-dengue-uci': derivada([60, 120], 'Son 5 % y 10 % de las camas de cuidados intensivos que informan: 171 libres con 85,3 % de ocupación son 171 ÷ 0,147 = 1163 camas; salen 58 y 116, redondeados. Los porcentajes son juicio nuestro.', { cambio: comoEl('camas-dengue-ocupadas') }),
  medicinas: juicio([2, 5], `Cuenta notas de la Contraloría, no medicinas. La ${F.minsa} mide otra cosa, la disponibilidad: pide 90 % y da por malo menos de 80 %. Con ese dato habría un corte oficial; con las notas es juicio nuestro.`, { periodo: 'en 30 días', cambio: { azar: 3 } }),
  'defunciones-cambio': juicio([7, 14], `En los 12 meses anteriores el cambio fue de −5 % a 7 %: medio es pasar de lo más alto y alto, el doble. ${F.euromomo} usa la misma idea con la variación normal: 2 desviaciones es un exceso y 4, uno sustancial.`, { cambio: { fijo: [5, 10], puntos: true, texto: 'Hay un solo mes leído. En los 12 meses anteriores el cambio se movió en un rango de 12 puntos, de −5 % a 7 %: medio, 5, es algo menos de la mitad de ese rango y alto, 10, casi todo.' } }),
  'defunciones-suben': juicio([6, 13], 'En los 6 meses anteriores fueron de 0 a 5: medio es pasar de eso y alto, la mitad de los 25 departamentos.', { cambio: { azar: 9 } }),
  'camas-uviclin-libres': historia('Lo malo es que baje. También baja cuando se cierran unidades: mírelo junto con la ocupación.'),
  // --- Conflictos
  'conflictos-activos': historia(`Sale de los ${F.def}, mes a mes desde enero de 2024.`, { de: 'mes' }),
  conflictos: historia(`Sale de los ${F.def}, mes a mes desde enero de 2024. Incluye los latentes, que no están ocurriendo: para decidir pesa más los activos.`, { de: 'mes' }),
  'protestas-mes': historia(`Sale de los ${F.def}, mes a mes desde enero de 2024.`, { de: 'mes' }),
  protestas: juicio([2, 5], 'Cuenta notas de la Defensoría en 7 días, no protestas. Hay una sola lectura: es un punto de partida.', { periodo: 'en 7 días', cambio: { azar: 1 } }),
  // --- El Niño
  icen: oficial([1.31, 2.11], 'Son categorías del ENFEN: más de 1,3 es El Niño moderado y más de 2,1, fuerte. Más de 3,5 es extraordinario.'),
  'nino12-semana': publicada([1.3, 2.1], 'Son los números del ICEN, que es un promedio de tres meses; usarlos para una semana es juicio nuestro.'),
};

/** Los del Tablero que esta página llama de otra forma. */
export const EN_TABLERO = { vias: 'vias-cerradas', 'camas-ocupacion': 'hospitalizacion-ocupacion', 'camas-uci-ocupacion': 'uci-ocupacion', 'camas-uci-disponibles': 'uci-disponibles', 'camas-uviclin-ocupacion': 'uviclin-ocupacion' };
/** Los que solo tiene el Tablero. Un aviso por nivel ya trae su color, que es oficial: bajo, medio y alto son amarillo, naranja y rojo. */
const POR_NIVEL = (que) => oficial([2, 3], `${que} ya trae un nivel oficial del SENAMHI: amarillo es bajo; naranja, medio, y rojo, alto.`, { nombre: que, unidad: 'nivel', peor: 'sube', cambio: { fijo: [1, 2], puntos: true, texto: 'Se mide en niveles y no en porcentaje: subir uno, de amarillo a naranja, es medio; subir dos, alto. Es juicio nuestro.' } });
export const SOLO_TABLERO = {
  'lluvia-provincias': POR_NIVEL('El aviso de lluvia de cada provincia'), 'lluvia-departamentos': POR_NIVEL('El aviso de lluvia de cada departamento'), 'quebradas-aviso': POR_NIVEL('El aviso de activación de quebradas'), 'rio-estaciones': POR_NIVEL('El umbral de cada estación de río'),
  embalses: juicio([90, 100], 'Mira el riesgo de quedarse sin espacio para frenar una crecida, no la falta de agua: 100 % es sin espacio y 90 %, casi. Es juicio nuestro.', { nombre: 'Agua almacenada en cada embalse', unidad: '%', peor: 'sube', cambio: { fijo: [5, 10], puntos: true, texto: 'Se mide en puntos de su capacidad. Entre el nivel medio y el alto hay 10 puntos: subir 5 es la mitad del camino y 10, todo. Es juicio nuestro.' } }),
  'diarreas-se-cambio': historia('Ya es un cambio: esta semana frente a la anterior. Su nivel es el mismo corte del cambio de una semana de las diarreas.', { nombre: 'Cambio de las diarreas en una semana', unidad: '%', peor: 'sube', nivelComo: ['diarreas-se', 'semana'], cambio: { fijo: [5, 15], puntos: true, texto: 'Son los mismos cortes de su nivel, en puntos: pasar de no crecer a crecer 5 % es medio y a crecer 15 %, alto.' } }),
};
