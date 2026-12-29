# Datos sanitarios, corte del 28 de diciembre de 2026

Foto única para usar los datos antes de que corra el flujo [`n8n/datos-sanitarios/`](../../../n8n/datos-sanitarios/README.md). No se actualiza: lo de cada día irá a la rama `data-sanitario`, con los mismos nombres y columnas.

| Archivos | De dónde salen | ¿Los actualiza el flujo? |
|---|---|---|
| Los ocho `cdc_*.csv` | Sala diaria del CDC, leída el 29 de diciembre con el código del flujo. Las 1032 tablas por provincia quedaron validadas | Sí |
| `incidentes_candidatos.csv` | Contraloría, 28 de diciembre, leída por un programa. SUSALUD no dio coincidencias. Títulos **por revisar** | Sí, con una columna más: `detectado` |
| `incidentes_verificados_muestra.csv` | Tres avisos de la Contraloría, contrastados con su ficha oficial | No |
| `camas_dengue.csv` | Camas ocupadas por dengue, por DISA. RENOXI (MINSA) | No |
| `camas_disponibilidad_departamento.csv` | Capacidad y camas disponibles por servicio y departamento. RENOXI (MINSA) | No |
| `camas_matrices_disa.csv` | Los valores tal como salen en las páginas 2 a 7 del informe de RENOXI | No |

Las columnas de los `cdc_*.csv` y de los candidatos están explicadas en [`n8n/nodes/salud-leeme.md`](../../../n8n/nodes/salud-leeme.md).

- **Vacío nunca es cero**: es «sin dato», o una cifra tapada si la columna `suprimido` la nombra.
- **De 1 a 4 personas no se da el número**: la celda va vacía y `suprimido` la nombra. Para que no se saque restando, a veces se tapa también una cifra mayor. Vale para los `cdc_*.csv` y para los pacientes con dengue de los tres archivos de camas. En `camas_matrices_disa.csv` también se tapan los atendidos de las unidades febriles, y con ellos el rendimiento, que los delata.
- En la UCI, si se tapan las camas de dengue, también `ocupadas_fuente`, porque juntas dan `ocupadas_totales`.
- «Disponibles» es del servicio entero: el informe no dice cuántas camas están reservadas para dengue.
- **«Disponibles» de emergencia no quiere decir holgura.** Lambayeque tiene 7 y, a la vez, 111 de sobredemanda. La sobredemanda está en `camas_matrices_disa.csv`, por DISA, en el indicador `SOBRE DEMANDA`.
- Una DISA no es un departamento: Lima tiene varias.
- **De Madre de Dios no hay dato de camas**, ni está en los totales nacionales: el informe no lo trae. Eso no es cero camas. Tampoco están todos los servicios de todos los departamentos: si falta la fila, falta el dato.
- **En UCI, `ocupadas_fuente` no incluye las camas de dengue**; en hospitalización y emergencia, sí. En la UCI de Piura están ocupadas las 54: no queda ninguna. Para comparar servicios, usar `ocupadas_totales` y `disponibles`.

## Cómo se leyeron las camas

Un programa abrió el [informe público de Power BI](https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9) de RENOXI con un navegador, el 28 de diciembre, y copió las tablas que se ven en pantalla. No las bajó una persona ni se usaron consultas internas.

## Lo que se quitó

La primera versión de esta foto llevaba los conteos completos. El 29 de diciembre quien administra el tablero confirmó la regla de 1 a 4 (T76) y se volvió a armar con el código del flujo.

También traía ocho alertas de DIGEMID entre los candidatos y una en la muestra. Las leyó un programa, y el sitio de DIGEMID rechaza la lectura automática: a ENSO solo entra lo que baje de ahí una persona. Por eso se quitaron, y el flujo tampoco le pide nada.
