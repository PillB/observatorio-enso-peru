# Datos sanitarios: dengue, leptospirosis e incidentes (propuesta, en revisión)

Un solo flujo de n8n para lo que el handover del 28 de diciembre hacía con varios programas: las dos salas diarias del [CDC](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue), hasta distrito, y los títulos de Contraloría, SUSALUD y DIGEMID sobre establecimientos de salud. Publica todo en la rama `data-sanitario`.

`enso-n8n-datos-sanitarios.json` es la versión para el n8n del proyecto. Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)`. No trae claves y no usa ningún modelo de IA. No se edita a mano: sale de `n8n/datos-sanitarios.mjs`, `n8n/lib/salud-*` y `n8n/nodes/salud-*` con `node n8n/build.mjs`.

## Estructura

```mermaid
flowchart TD
  T["Cuatro veces al día · Ejecutar a mano"] --> C["Configuración"]
  C --> G["Leer rama, estado, histórico e incidentes<br/>en el mismo commit"]
  G --> I["Leer índice<br/>Contraloría, SUSALUD y DIGEMID"]
  I --> P["Leer sala del país<br/>dengue y leptospirosis"]
  P -->|"corte nuevo"| D["Leer departamento<br/>uno por uno, con sus provincias"] --> D
  D --> A["Armar tablas<br/>comprobar sumas, ubigeo, histórico"]
  P -->|"mismo corte"| A
  A --> W["Crear árbol y Crear commit"] --> U["Publicar<br/>sin forzar; crea la rama si falta"] --> R["Resumen"]
```

| Tramo | Qué hace | Si falla |
|---|---|---|
| Sala del CDC | Abre una sesión como la de la página y pide sus tablas de una en una. No usa navegador ni baja los 1031 Excel | Vuelve a abrir la sesión, hasta tres veces. Si falta una provincia, no reemplaza las tablas de detalle ya publicadas y lo intenta en la corrida siguiente |
| Comprobación | Los departamentos suman el país, los distritos suman el departamento en cada columna, y las semanas, edades y sexos suman el acumulado de cada lugar | Si no cuadran los acumulados o las semanas del país o de un departamento, no toca las tablas del CDC y la corrida termina en error. Una provincia que no cuadra queda `rechazado`, y las edades de un departamento que no cuadran no salen y se nombran en `departamentos_rechazados`. La corrida avisa. Si no cuadra más de la mitad, queda el detalle anterior |
| Incidentes | Lee la primera página de cada índice y suma los títulos nuevos **por revisar** | Conserva los anteriores y anota la fuente en `estado.json`. Un 403 queda como `bloqueada` y no se evade; salvo el de DIGEMID, que ya se conoce, la corrida termina en error |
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
- Los conteos salen completos, también los de 1 a 4, por decisión de quien aporta los datos. El sitio los oculta en sus propias tablas: cómo mostrar estos lo decide quien lo mantiene.
- DIGEMID responde 403 a los servidores. Sus alertas solo entran si el flujo corre en un equipo que esa página acepte.
- Un incidente es un título que coincide con ciertas palabras: no prueba el hecho ni que siga vigente.
- El sitio no lee todavía estos CSV.

## Si se aprueba

Falta pasar el JSON a `n8n/dist` (de `PROPOSALS` a `WORKFLOWS` en `n8n/build.mjs`) y sumarlo a `docs/n8n.md` y al diagrama de arquitectura.
