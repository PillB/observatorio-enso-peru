# Datos sanitarios: dengue, leptospirosis e incidentes (propuesta, en revisión)

Un solo flujo de n8n para lo que el handover del 28 de diciembre hacía con varios programas: las dos salas diarias del [CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue), hasta distrito, y los títulos de Contraloría y SUSALUD sobre establecimientos de salud. Publica todo en la rama `data-sanitario`.

`enso-n8n-datos-sanitarios.json` es la versión para el n8n del proyecto. Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)`. No trae claves y no usa ningún modelo de IA. No se edita a mano: sale de `n8n/datos-sanitarios.mjs`, `n8n/lib/salud-*` y `n8n/nodes/salud-*` con `node n8n/build.mjs`.

## Estructura

```mermaid
flowchart TD
  T["Cuatro veces al día · Ejecutar a mano"] --> C["Configuración"]
  C --> G["Leer rama, estado, histórico e incidentes<br/>en el mismo commit"]
  G --> I["Leer índice<br/>Contraloría y SUSALUD"]
  I --> P["Leer sala del país<br/>dengue y leptospirosis"]
  P -->|"corte nuevo"| D["Leer departamento<br/>uno por uno, con sus provincias"] --> D
  D --> A["Armar tablas<br/>comprobar sumas, tapar de 1 a 4, ubigeo, histórico"]
  P -->|"mismo corte"| A
  A --> W["Crear árbol y Crear commit"] --> U["Publicar<br/>sin forzar; crea la rama si falta"] --> R["Resumen"]
```

| Tramo | Qué hace | Si falla |
|---|---|---|
| Sala del CDC | Abre una sesión como la de la página y pide sus tablas de una en una. No usa navegador ni baja los 1031 Excel | Vuelve a abrir la sesión, hasta tres veces. Si falta una provincia, no publica ese corte y lo intenta en la corrida siguiente: tapar dos veces el mismo corte con distinto detalle dejaría despejar cifras |
| Comprobación | Los departamentos suman el país, los distritos suman el departamento en cada columna, y las semanas, edades y sexos suman el acumulado de cada lugar | Si no cuadran los acumulados o las semanas del país o de un departamento, no toca las tablas del CDC y la corrida termina en error. Una provincia que no cuadra queda `rechazado`, y las edades de un departamento que no cuadran no salen y se nombran en `departamentos_rechazados`. La corrida avisa. Si no cuadra más de la mitad, queda el detalle anterior |
| Tapado | Al escribir, deja vacías las cifras de 1 a 4 personas y las que hagan falta para que no se deduzcan, y las nombra en `suprimido`. Lo decide mirando las ocho tablas juntas (`n8n/lib/salud-tapar.js`) | Si una cifra se pudiera deducir y no quedara qué tapar, la corrida se detiene y no publica nada |
| Incidentes | Lee la primera página de cada índice y suma los títulos nuevos **por revisar** | Conserva los anteriores y anota la fuente en `estado.json`. Un 403 queda como `bloqueada` y no se evade, y la corrida termina en error |
| Publicación | Todos los archivos en un solo commit de la rama, que no se une a `main` | La rama queda como estaba. También si otra corrida publicó mientras tanto |

## Actualización

El CDC publica **un corte por día, de lunes a viernes**, con los datos hasta las 8:00. El flujo mira a las 9:40, 13:40, 17:40 y 21:40 de Lima, por si el corte sale tarde. Con un corte nuevo recorre todo; si ya está publicado entero, solo revisa los índices de incidentes.

`estado.json` dice cómo terminó la última corrida (`completo`, `sin_novedades` o `con_fallas`), el corte publicado y cuántas tablas de provincia se validaron. Para saber si hay datos nuevos basta comparar `cdc.corte`. Más de cinco días sin corte nuevo hace que la corrida termine en error.

Las columnas están explicadas en [`n8n/nodes/salud-leeme.md`](../nodes/salud-leeme.md), que es también el README de la rama de datos.

## Comprobado

- El 29 de diciembre, con el código del flujo y desde un servidor en la nube, se leyó entero el corte del 28: 207 064 casos y 470 fallecidos de dengue; 24 810 casos y 107 fallecidos de leptospirosis. El dengue tomó 262 segundos.
- Contra las tablas del handover: país, departamentos, provincias, distritos y semanas, iguales, salvo la marca `****` de 84 distritos, que se quitó del nombre. Las 144 tablas de provincia que allá no se bajaron y la que no cuadraba aquí quedaron validadas: 1032 de 1032.
- `n8n/test/e2e-sanitarios.mjs` corre este mismo archivo en n8n real, con el CDC y GitHub falsos: crea la rama, repite sin novedades, falla al publicar, recibe un corte nuevo y uno que no cuadra.
- Una corrida real completa dentro de n8n, con la credencial de GitHub, **todavía no se hizo**.

La foto de ese corte está en [`data/tablero/sanitario-2026-12-28/`](../../data/tablero/sanitario-2026-12-28/LEEME.md), para usarla antes de la primera corrida.

## Para que corra en la nube

1. **Importar** `enso-n8n-datos-sanitarios.json` y revisar que los nodos de GitHub muestren `GitHub ENSO (n8n)`.
2. **Probar sin tocar los datos.** En «Configuración», cambiar `rama` por una de prueba y ejecutar a mano: el flujo la crea. Tarda unos 12 minutos. Comprueba también si el CDC y gob.pe responden desde ese n8n.
3. **Poner el «Error workflow»**, como en los otros flujos.
4. **Volver a `data-sanitario` y publicar.** Que escriba un solo equipo.

## Límites

- **No trae camas.** ENSO ya lee ese tablero cada hora (`python/enso/tablero/ext_camas.py`). El handover pide leerlo por la pantalla, y este n8n no tiene navegador.
- Por distrito y por provincia, la sala de dengue da el total de casos: no separa confirmados de probables ni muestra hospitalizados.
- **De 1 a 4 personas no se da el número** (T76), ni se puede sacar restando o cruzando dos tablas del mismo corte. Los avisos y `estado.json` tampoco llevan cifras de personas que estén tapadas. En el corte del 28 quedan a la vista los casos de 46 de los 50 departamentos y totales nacionales; lo que más se tapa es semana y edad por provincia. Los números completos están en la página del CDC.
- El tapado mira un corte. Quien compare dos cortes seguidos puede acercarse a una cifra que un día se tapó por complemento y al otro no.
- No trae las alertas de DIGEMID, que el handover sí incluía: su sitio rechaza la lectura automática, y a ENSO solo entra lo que baje de ahí una persona.
- Un incidente es un título que coincide con ciertas palabras: no prueba el hecho ni que siga vigente.
- El sitio no lee todavía estos CSV.

## Si se aprueba

Falta pasar el JSON a `n8n/dist` (de `PROPOSALS` a `WORKFLOWS` en `n8n/build.mjs`) y sumarlo a `docs/n8n.md` y al diagrama de arquitectura.
