# Datos sanitarios: dengue, leptospirosis e incidentes

Rama solo de datos. La escribe el flujo de n8n `n8n/datos-sanitarios/`, en un solo commit por corrida. No editar a mano.

CSV en UTF-8, separados por comas, con punto decimal. **Vacío nunca es cero**: es «sin dato», o una cifra tapada si la columna `suprimido` la nombra.

**De 1 a 4 personas no se da el número**: la celda va vacía y `suprimido` la nombra. Para que no se saque restando, a veces se tapa también una cifra mayor.

| Archivo | Una fila es | Clave |
|---|---|---|
| `cdc_departamento.csv` | enfermedad y departamento, o `NACIONAL` | enfermedad, departamento, fecha_corte |
| `cdc_provincia.csv` | enfermedad y provincia. Suma de sus distritos | + provincia |
| `cdc_distrito.csv` | enfermedad y distrito | + provincia, distrito |
| `cdc_semana.csv` | enfermedad, departamento o `NACIONAL`, semana y medida | + semana, medida |
| `cdc_edad_sexo.csv` | enfermedad, departamento o `NACIONAL`, medida y categoría | + medida, dimension, categoria |
| `cdc_provincia_semana.csv` | lo mismo que `cdc_semana.csv`, por provincia | + provincia, semana, medida |
| `cdc_provincia_edad_sexo.csv` | lo mismo que `cdc_edad_sexo.csv`, por provincia | + provincia, medida, dimension, categoria |
| `cdc_provincia_cobertura.csv` | cada tabla de provincia que se esperaba | + provincia, medida, formato |
| `cdc_departamento_historico.csv` | las filas de `cdc_departamento.csv` de cada corte guardado | enfermedad, departamento, fecha_corte |
| `incidentes_candidatos.csv` | un título de Contraloría o SUSALUD **por revisar** | enlace, categoria |
| `estado.json` | cómo terminó la última corrida | |

Los CSV del CDC, salvo el histórico, son el último corte. Un corte se publica una sola vez y entero: si falta una tabla, siguen los del corte anterior y `cdc.pendiente` en `estado.json` dice qué falta. Si la sala cambia y más de la mitad de las tablas de provincia no cuadran, `cdc_edad_sexo.csv` y los tres de provincia con semanas, edades y cobertura se quedan en el corte anterior: lo dicen su `fecha_corte` y `corte_detalle`. Los cortes anteriores están en los commits de esta rama.

Al cambiar el año epidemiológico de una enfermedad, las tablas del año que termina quedan en `cierre-AAAA/enfermedad/`. Usar ahí solo las filas de esa enfermedad.

## Columnas

| Columna | Qué es |
|---|---|
| `fecha_corte` | Día del corte que dice la sala. Es la versión del dato, no la fecha de los contagios |
| `anio_epidemiologico` | Año de las semanas y de los acumulados |
| `ubigeo` | Código del INEI: 2 dígitos el departamento, 4 la provincia, 6 el distrito. Vacío en `NACIONAL` |
| `casos` | Notificados en el año: `confirmados` más `probables`. En dengue, el CDC no separa los dos por distrito ni por provincia |
| `hospitalizados` | Solo leptospirosis. La sala no muestra los de dengue |
| `fallecidos_atribuidos`, `fallecidos_en_investigacion` | En dengue, eso mismo. **En leptospirosis son los confirmados y los probables** |
| `fallecidos`, `fallecidos_total` | La suma de los dos |
| `medida` | `casos`, `hospitalizados` o `fallecidos` |
| `confirmados`, `probables` con `medida` = `fallecidos` | Los atribuidos y los que se investigan, como en las columnas de fallecidos |
| `dimension` | `Curso de vida` o `Sexo`. Son dos desgloses del mismo total: no se cruzan ni se suman |
| `suprimido` | Las columnas de esa fila que van vacías por la regla de 1 a 4, separadas por `;`. Vacío: no se tapó nada |
| `esperado` (cobertura) | El acumulado que la tabla tenía que sumar |
| `estado` (cobertura) | `validado`, o `rechazado`: no suma el acumulado y no se publica. Eso no es cero |
| `estado` (incidentes) | `por revisar`. Que un título coincida no prueba el hecho ni que siga vigente |
| `detectado` | Día en que el flujo vio el título por primera vez |

## Para no equivocarse

- No sumar `NACIONAL` con los departamentos, ni un corte con otro: cada corte corrige a los anteriores.
- Una celda tapada no es siempre de 1 a 4: puede ser mayor. No poner ahí un número.
- Al sumar una columna con celdas tapadas, el resultado queda corto. Usar la fila del lugar mayor.
- Una semana sin fila es una semana que la sala no trae. Las últimas dos o tres semanas todavía suben.
- Lima junta las cuatro DIRIS y Lima Región. Callao va aparte.
- Cruzar por `ubigeo`, no por el nombre. El CDC marca algunos distritos con `****`, una llamada a nota al pie; aquí el nombre sale sin ella.

Fuente: CDC Perú (MINSA), [sala situacional diaria de dengue](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) y [de leptospirosis](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis). Ahí están los conteos completos.
