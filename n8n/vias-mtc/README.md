# Vías interrumpidas del MTC (propuesta, en revisión)

Flujo de n8n que baja los reportes del centro de emergencias del MTC, el [diurno](https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos) y el [nocturno](https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturno), abre cada Excel y publica tres CSV en un mismo commit: el último estado de cada tramo, su histórico y la lista de reportes leídos. Hoy se prueba en un n8n local (2.47.7, Windows). La propuesta es pasarlo al n8n del proyecto.

`enso-n8n-vias-mtc.json` es ese flujo. Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)` y el nodo «Gemini» viene sin credencial. No trae claves ni datos de personas.

## Estructura

```mermaid
flowchart TD
  T["Cada 3 horas, de 7 a 22 · Ejecutar a mano"] --> G["Leer lo ya publicado"]
  G --> Q{"¿Están el de anoche, el de hoy<br/>y, desde las 19:00, el de esta noche?"}
  Q -- "sí" --> Z["Resumen"]
  Q -- "no" --> P["Páginas diurna y nocturna"] --> E["Elegir todos los reportes que falten"]
  E -- "nada nuevo" --> Z
  E --> X["Bajar cada Excel y leer<br/>las hojas Transportes y Resumen"]
  X --> L["Limpiar<br/>Python; si no hay ejecutor, JavaScript"]
  L --> M["Leer novedades (modelo)<br/>solo los textos que cambiaron"]
  M --> A["Agente verificador<br/>solo lo que contradice al MTC"]
  A --> C["Armar CSV"] --> W["Publicar las tres tablas<br/>en un solo commit"] --> Z
```

| Situación | Qué hace |
|---|---|
| Ya están el nocturno de ayer y el diurno de hoy (a las 19 y a las 22, también el nocturno de hoy) | Termina sin pedir nada al MTC |
| El reporte no trae ningún tramo | Se acepta solo si su hoja «Resumen» dice 0 y 0: queda en `vias_mtc_reportes.csv`, ningún tramo sigue vigente y la historia se conserva |
| GitHub falla al publicar, o alguien cambió la rama desde que se leyó | No cambia ninguna tabla, termina en error y la corrida siguiente lee todo de nuevo |
| No hay reporte nuevo | Termina bien, no publica, y la corrida siguiente vuelve a mirar |
| Las dos páginas o todos los Excel fallan | Termina en error, no publica, y la corrida siguiente lo intenta otra vez |
| Falla un reporte y otro no, o una página cambió | Publica lo que se leyó y termina en error con el motivo |
| Más de dos días sin un diurno nuevo | Termina en error, para que una tabla vieja no pase por actual |
| Llega un reporte atrasado | Entra en su lugar del histórico, sin reemplazar datos más nuevos |
| El modelo no responde | El CSV sale igual y esos textos quedan `pendiente` |

El **estado** es siempre el de la columna del MTC, y el reporte se rechaza si no cuadra con su propia hoja «Resumen» (se tolera una fila, salvo que decida entre ningún afectado y alguno). El modelo solo dice si el texto del día afirma que se pasa, con una cita textual comprobada. Si dice que se pasa por una vía interrumpida, o que está cerrada una restringida, la fila queda con `revisar` = `si`.

## Resultado

Primera corrida real, el 27 de diciembre de 2026 a las 18:45 de Lima, en la rama [`data-vias-mtc`](https://github.com/PillB/observatorio-enso-peru/tree/data-vias-mtc), que explica las columnas:

| Medida | Valor |
|---|---|
| Reportes leídos | 10, del 20 al 26 de diciembre |
| Tramos en la tabla | 158, sin códigos repetidos |
| Filas del histórico | 1261, iguales a los Excel según un programa aparte |
| En el diurno del 26 de diciembre | 6 interrumpidos y 118 restringidos, igual que el resumen del MTC |
| Textos leídos por el modelo | 124; 23 dicen si se pasa, los demás no lo dicen |

La limpieza de esa carga la hizo el respaldo en JavaScript, porque el n8n de Windows no trae ejecutor de Python. Las dos versiones dan lo mismo con esos Excel fuera de n8n; el nodo de Python dentro de n8n todavía no se ha visto funcionar: en las imágenes `n8nio/n8n` 2.44.4 y 1.123.85 de la prueba automática también actuó el respaldo.

La primera corrida por horario, ese día a las 22:00, sumó los 4 reportes que faltaban: 169 tramos y 1780 filas, con 6 interrumpidos y 126 restringidos en el nocturno del 27.

## Para que corra en la nube

1. **Importar** `enso-n8n-vias-mtc.json`. Está probado en n8n 2.47.7, y la prueba automática lo corre en 2.44.4 y 1.123.85.
2. **Elegir las credenciales.** Los ocho nodos de GitHub deben mostrar `GitHub ENSO (n8n)`, y «Gemini» necesita la suya. Usa `gemini-3.5-flash-lite`; para otro modelo se reemplaza ese nodo por uno de chat que admita herramientas, conectado a «Leer novedades» y a «Agente verificador».
3. **Probar sin tocar los datos.** Crear una rama desde `data-vias-mtc`, borrar en ella los tres CSV y poner su nombre en `rama`, en «Configuración». Con los CSV borrados, la corrida pide las páginas, baja unos 10 Excel y usa el modelo.
4. **Ver si gob.pe y su cdn responden.** Lo mide el [paso 10 de la guía de n8n](../../docs/n8n.md#puesta-al-día-en-una-sola-sesión), sin credenciales; hasta tener ese resultado, este flujo no se instala. Si bloquean a ese servidor no se evade: habría que correrlo en el [servidor del Perú](../../docs/servidor-peru.md), que hoy no tiene n8n.
5. **Devolver `rama`** a `data-vias-mtc`.
6. **Poner el «Error workflow»**, como en los otros flujos. Las fallas parciales avisan por ahí.
7. **Publicarlo** y apagar el del equipo local el mismo día.

## Límites

- Solo cubre la red vial nacional. Una vía regional o vecinal cortada no figura. Tampoco se leen los aeropuertos, puertos, trenes ni comunicaciones que trae el mismo Excel.
- `vigente` se refiere al último reporte leído, no a este momento.
- No todo se debe a las lluvias: el 26 de diciembre eran 120 de 124.
- El histórico empieza el 20 de diciembre: `estado_desde` no puede ir más atrás.
- Las páginas ofrecen los últimos cinco reportes de cada turno. Si el flujo no corre en más tiempo, los anteriores se pierden.
- El agente actuó una sola vez con datos reales, el 27 de diciembre a las 22:00: un texto decía «restricción» en un tramo que el MTC marca interrumpido, y la fila quedó con `revisar` = `si`.
- `python/enso/tablero/ext_mtc.py` ya lee el diurno para contar tramos por departamento. Este flujo agrega kilómetro, texto, coordenadas, turno nocturno e historia, y `ext_mtc_tabla.py` ya lee `vias_mtc.csv`: si le cambian las columnas, hay que cambiarlo también.

## Antes de poner las credenciales: qué se guarda y qué sale

La columna «Administración / Responsable» del Excel trae nombres, correos y teléfonos: no se usa, no se publica y no va al modelo. Del texto libre se quitan correos, celulares y nombres que siguen a «Ing.», «Sr.» y similares. Podría escaparse un nombre sin título; en los 10 reportes revisados no apareció ninguno.

**Qué texto recibe el modelo.** Por cada tramo con novedad nueva, su código y su último párrafo fechado, ya sin esos datos. El agente, solo en los tramos dudosos, además puede ver el estado, el sector, el evento, cómo empezó y los últimos 14 estados. Nunca el Excel ni la columna de personal. Son textos que el MTC ya publica.

Con la [cuota gratuita de Gemini](https://ai.google.dev/gemini-api/terms), Google puede usar lo que recibe para mejorar sus productos y personas pueden leerlo. Con facturación activa dice que no lo usa para eso, y que lo registra por un tiempo limitado para detectar abusos. Conviene una clave de un proyecto con facturación.

**Qué guarda n8n.** De una corrida que termina bien, nada: el flujo trae `saveDataSuccessExecution: none`. De una que termina en error guarda todo, también el Excel completo con la columna de personal. n8n borra esas corridas a los 14 días (`EXECUTIONS_DATA_MAX_AGE`, 336 horas por defecto, con `EXECUTIONS_DATA_PRUNE` activo). Falta confirmar esos valores en el n8n del proyecto. Para no guardar tampoco las que fallan: «Save failed production executions» → «Do not save», con el «Error workflow» puesto, que recibe el motivo.

## Pruebas

`n8n/test/e2e-vias-mtc.sh <imagen> <carpeta>` importa este mismo JSON en n8n real, con Excel sintéticos y el MTC, el modelo y GitHub falsos. Comprueba la primera carga, el turno de noche, el reporte sin tramos, GitHub que falla al publicar y otra corrida que publica antes. En cada commit revisa que las tres tablas sean del mismo reporte.

## Si se aprueba

El código de los nodos está dentro del JSON. Falta partirlo en `n8n/lib` y `n8n/nodes` y armarlo con `n8n/build.mjs`, como ya se hizo con los cortes de agua y de luz. Las fuentes y sus pruebas existen fuera de este repositorio y se pueden traer en ese paso.
