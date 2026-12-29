# Datos sanitarios, corte del 28 de diciembre de 2026

Foto única para usar los datos antes de que corra el flujo [`n8n/datos-sanitarios/`](../../../n8n/datos-sanitarios/README.md). No se actualiza: lo de cada día irá a la rama `data-sanitario`, con los mismos nombres y columnas.

| Archivos | De dónde salen | ¿Los actualiza el flujo? |
|---|---|---|
| Los ocho `cdc_*.csv` | Sala diaria del CDC, leída el 29 de diciembre con el código del flujo. Las 1032 tablas por provincia quedaron validadas | Sí |
| `incidentes_candidatos.csv` | Contraloría y DIGEMID, 28 de diciembre. Títulos **por revisar** | Sí, con una columna más: `detectado`. DIGEMID rechaza a los servidores |
| `incidentes_verificados_muestra.csv` | Cuatro avisos leídos a mano | No |
| `camas_dengue.csv` | Camas ocupadas por dengue, por DISA. RENOXI (MINSA) | No |
| `camas_disponibilidad_departamento.csv` | Capacidad y camas disponibles por servicio y departamento. RENOXI (MINSA) | No |
| `camas_matrices_disa.csv` | Los valores tal como salen en las páginas 2 a 7 del informe de RENOXI | No |

Las columnas de los `cdc_*.csv` y de los candidatos están explicadas en [`n8n/nodes/salud-leeme.md`](../../../n8n/nodes/salud-leeme.md).

- **Vacío es «sin dato», nunca cero.** Los conteos salen completos, también los de 1 a 4.
- «Disponibles» es del servicio entero: el informe no dice cuántas camas están reservadas para dengue.
- **«Disponibles» de emergencia no quiere decir holgura.** Lambayeque tiene 7 y, a la vez, 111 de sobredemanda. La sobredemanda está en `camas_matrices_disa.csv`, por DISA, en el indicador `SOBRE DEMANDA`.
- Una DISA no es un departamento: Lima tiene varias.
