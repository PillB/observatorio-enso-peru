# Datos del Perú para «cadenas»

Precios, toneladas que entran a Lima y de dónde vienen, vías, peajes, diésel y semanas de crisis. Las series van en la carpeta `datos/` del proyecto, **no en el repositorio**: aquí están el código
que las arma, la forma que tienen y por qué se decidió así. Cada archivo tiene al lado su nota (`siea.md`, `via.md`, `crisis.md`…), con la dirección, la licencia, los años, los huecos y las
correcciones de la fuente.

## La forma

Un `.csv.gz` por fuente, con cinco columnas: `serie,lugar,fecha,valor,publicado`. `datos_base.escribe` revisa cada fila y no deja nada a medias: si una no cumple, queda el archivo anterior.

* **`serie`**: `grupo.variable` y, si hace falta, `.detalle`. En minúscula, sin tildes y con guiones: `precio-mayor.papa`, `via.interrumpidas.mtc`.
* **`lugar`**: el UBIGEO del departamento (2 dígitos) o de la provincia (4), `lima-mayor` para los mercados mayoristas de Lima, o `PE`.
* **Un hueco no se escribe.** Un cero solo sale si la fuente informó ese día y no hubo nada.
* **`publicado`** es el primer día en que alguien pudo leer el dato. Cuando la fuente no guarda versiones es un supuesto, y la nota lo dice. Cuenta los feriados fijos y la Semana Santa: un precio del
  jueves 31 de diciembre de 2026 es del lunes 4 de enero.

## Qué hay y cómo se rehace

| Archivos | Código | Se rehace |
|---|---|---|
| `siea-ingreso`, `-ingreso-variedad`, `-origen`, `-precio-lima`, `-precio-ciudad` | `datos_siea.py` | Con un comando, abajo |
| `via-bloqueos` (Defensoría) | `datos_protestas.py` | A mano: baja los PDF y saca sus cuadros con `pdfplumber` |
| `via-estado` (COEN, MIMP y MTC) | `datos_vias.py`, `datos_coe.py`, `datos_hoy.py` | Lo nuevo está en la rama `data-vias-mtc`. Lo viejo ya no cambia |
| `via-peajes` (MTC y OSITRAN) | `datos_peajes.py` | Cada trimestre, de dos registros abiertos |
| `semanas-crisis`, `crisis` | `datos_crisis.py` | Sale de las vías y de la lluvia |
| `combustible-diesel`, `mercado-diario` (MINEM y BCRP) | `datos_combustible.py` | El diésel de hoy lo lee el Tablero cada día |
| `rutas-a-lima` (OpenStreetMap) | `tools/cadenas_rutas.py` | Cuando cambie el mapa |
| `resultados/partes/vias.json`, `diesel.json` y `caminos.json` | `datos_hoy.py`, `datos_caminos.py` | Con cada reporte del MTC |

```
cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA
```

Baja lo que falta, vuelve a leer los últimos 60 días y escribe las cinco del SIEA. La primera vez son unos 420 pedidos, cerca de diez minutos; con lo bajado, tres. Lo que la fuente corrige no se pierde: la
lectura y la serie anteriores pasan a `antes/` con su hora, para saber qué decía el día en que se hizo un pronóstico. Con lo bajado el 31 de diciembre de 2026 repite una por una las 7,9 millones de
cifras entregadas ese día.

**Desde el 1 de enero de 2027 el índice de Lima no cambia de escala ni de pesos**: sigue en los soles de 2026 y pesa las variedades con las toneladas de 2025, para que la emergencia no entre en los
pesos. Un pronóstico de diciembre y su resultado de enero se comparan tal cual. Lo que cuesta: si en 2027 cambia de verdad la variedad que come Lima, el índice tardará en verlo; los precios de cada
variedad van aparte y sí lo muestran. Los mercados habituales de 2027 también son los de 2026: si uno cierra, el alimento se queda sin cifra, y se nota, en vez de bajar en silencio.

## Trampas de las fuentes

| Fuente | Trampa | Qué se hace |
|---|---|---|
| SIEA, toneladas | No escribe ceros: un mercado que no informó se ve igual que uno donde no entró nada | El día sale solo si informaron todos los mercados habituales del alimento |
| SIEA, precios | Casi todos los domingos y feriados repite los del día anterior | El día en que un mercado repite 95 % de sus precios no sale |
| SIEA, ciudades | En enero de 2024 cambió los nombres de variedades | `RELEVOS` las une y descuenta lo que una cuesta de más que la otra |
| SIEA, los envases | Un envase sin precio viene en 0 y baja el promedio | El 0 no cuenta |
| Defensoría | El archivo de octubre de 2025 trae el reporte de marzo de 2024. Desde septiembre de 2026 ya no hay lista con fechas | El mes sale de las fechas de sus filas; después de agosto no se inventa nada |
| Boletín del COEN | Cambió de forma dos veces, y a veces mira un solo departamento | `miro` dice cuáles miró: de los demás no se escribe un cero |
| Cuadro del MIMP | Deja en blanco los ceros: «Pasco 1 13 14» puede ser una vía interrumpida o una restringida | Se lee por la posición, y si sus sumas no dan no se usa (10 de 308) |
| Registro de peajes del MTC | 838 meses en 0 son peajes que no cobraron, no vías sin camiones | No se escriben |
| Diésel del BCRP | Es un índice sin la inflación | Se le devuelve con el IPC y se lleva a soles con los meses en común con el MINEM |
| MINEM y OSINERGMIN | Uno es el promedio de los grifos y el otro su mediana: el salto entre ambos no existió | Nunca en una misma línea |
| Reporte de vías del MTC | Cuenta cortes, no vías: una sola carretera puede sumar once | La pantalla dice «cortes» |

## Decisiones, y lo que se les puede objetar

| Decisión | La objeción más fuerte | Por qué se queda, y qué la cambiaría |
|---|---|---|
| Un índice del precio de Lima, con las variedades pesadas por las toneladas del año anterior, y desde 2027 por las de 2025 | Nadie pagó ese precio | Un promedio simple salta cuando una variedad falta un día. Van también los precios de cada variedad, sin tocar |
| Quitar los días copiados | El precio pudo repetirse de verdad | Con 95 % de los precios de un mercado iguales a la vez, no. El limón de los miércoles, que sí cambió una vez, se dejó |
| Tres días de bloqueo por semana, o tres vías cortadas a la vez, hacen una semana de crisis | Los números son nuestros | Se fijaron antes de ver ningún error de pronóstico, y no se tocan por el resultado. Otra regla es otra lista, no un ajuste |
| La ruta a Lima es la más rápida de un mapa | Nadie la vio pasar | No hay un registro público de por dónde va cada camión. Coincide con el desvío que dio el MTC en diciembre de 2026 (Urcos y Abancay). Un conteo de garitas la reemplazaría |
| Un corte cuenta si coinciden vía y provincia, y a menos de 5 km de la ruta | El punto del MTC puede estar mal puesto | Solo por la provincia, un corte en otra vía quitaría el paso a quien no va por ahí. El 31 de diciembre los 22 cortes traían vía, kilómetro y punto |
| «Otro camino» es uno que va por otra provincia y tarda menos del doble | Un camión puede aceptar más, o usar una trocha | El doble deja dentro el desvío oficial y fuera ir de Piura a Lima por Tarapoto. Donde no hay, la pantalla no debe decir «sin salida» |
| No se dice qué es lo usual del diésel | Un lector quiere comparar | OSINERGMIN se guarda desde febrero de 2026: en un año se podrá |
| Una provincia sale si mandó 0,5 % o más; lo de las demás va en `.resto` | Casi nadie mirará ese resto | Con él las partes suman el total todos los días, y se nota si falta un origen |

## Lo que no hay

* Bloqueos con fecha desde septiembre de 2026, ni cortes por lluvia de 2019 y 2022.
* Por dónde viajó cada carga, ni lo que se perdió en el camino.
* Cuánto tardó de verdad en publicarse cada precio antes de diciembre de 2026.

Las pruebas están en `python/tests/test_cadenas_datos*.py`, con pedazos de los boletines publicados en `python/tests/fixtures/cadenas`.
