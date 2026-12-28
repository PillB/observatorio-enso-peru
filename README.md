# Vías nacionales interrumpidas y restringidas (rama solo de datos)

Tramos de la red vial nacional afectados, según los reportes diarios del centro de emergencias del Ministerio de Transportes y Comunicaciones: el [diurno](https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos) y el [nocturno](https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturno). Los escribe un flujo de n8n. No está unida a `main` y no lleva código.

| Archivo | Una fila es | Dirección |
| --- | --- | --- |
| `vias_mtc.csv` | un tramo, con su último estado | `https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/vias_mtc.csv` |
| `vias_mtc_historico.csv` | un tramo en un reporte | `https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/vias_mtc_historico.csv` |
| `vias_mtc_reportes.csv` | un reporte leído | `https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/vias_mtc_reportes.csv` |

Para leer los tres sin mezclar dos corridas, hay que pedirlos por el mismo commit y no por el nombre de la rama.

Para saber qué está cerrado: `vigente` = `si` y `estado` = `interrumpido`, **según el reporte de `ultimo_reporte`, no en este momento**. Si ese reporte tiene más de dos días, la tabla no dice cómo están las vías hoy.

## `vias_mtc.csv`

| Columna | Qué es |
| --- | --- |
| `codigo` | Código del tramo en el MTC. No se repite |
| `vigente` | `si` cuando el tramo figura en el último reporte leído y su tránsito no es normal |
| `estado` | Lo que marcó el MTC: `interrumpido`, `restringido` o `normal` |
| `estado_desde`, `estado_anterior` | Primer reporte seguido con ese estado, y el estado que tenía antes. El histórico empieza el 20 de diciembre de 2026: `2026-12-20 noche` significa «esa noche o antes» |
| `ubigeo`, `departamento`, `provincia`, `distrito` | Lugar. Leer `ubigeo` como texto: puede empezar con cero |
| `ruta`, `tramo`, `sector`, `km_inicio`, `km_fin`, `metros` | Vía y kilómetros. `metros` es el largo afectado, si el MTC lo da |
| `evento`, `origen`, `fecha_evento` | Qué pasó, por qué y cuándo |
| `ocurrencia`, `novedad` | Cómo empezó (hasta 500 letras) y el último párrafo fechado, con las palabras del MTC, sin correos, celulares ni nombres |
| `ruta_alterna` | La que indica el MTC |
| `latitud`, `longitud` | Vacías si el MTC escribió un punto fuera del Perú |
| `paso_texto`, `evidencia` | Lo que un modelo de lenguaje entendió de `novedad`: `cerrado`, `parcial`, `libre` o `no dice`, con la frase textual que lo respalda |
| `paso_origen` | `modelo`, `agente`, `regla` (sin novedad que leer) o `pendiente` (sin leer; se vuelve a intentar mientras el tramo siga vigente). Vacío si dejó de estar vigente sin leerse |
| `revisar` | `si` cuando `paso_texto` contradice a `estado`. No cambia el estado |
| `primer_reporte`, `ultimo_reporte`, `fuente` | Primer y último reporte donde figura, y el Excel del que salió la fila |

## `vias_mtc_historico.csv`

`reporte` (fecha y turno: `dia` o `noche`), `codigo` y `estado`.

## `vias_mtc_reportes.csv`

`reporte`, `fuente` (su Excel), `interrumpidos` y `restringidos`. Los dos totales son los de la hoja «Resumen» del propio reporte. El último reporte leído es el de la última fila: si dice 0 y 0, ningún tramo queda `vigente` y no es un error.

## Alcance y límites

- Solo cubre la red vial nacional. Una vía regional o vecinal cortada no figura. Tampoco se leen los aeropuertos, puertos ni trenes que trae el mismo Excel.
- No todas las restricciones son por lluvias o por El Niño: `origen` y `evento` dicen la causa.
- Si el MTC repite un tramo en el mismo reporte con dos estados, queda el más grave.
- El total puede diferir en una o dos filas del resumen del MTC: aquí un tramo repetido, o con dos códigos, cuenta una vez.
- Una celda vacía significa que no hay dato, no que sea cero.
- No incluye los nombres, correos ni teléfonos del personal que trae el Excel.
