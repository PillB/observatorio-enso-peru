# 2026-12-29 · «Un año antes» son 364 días

Duda de la auditoría de indicadores en el PR 234 (pillb2), acordada con el otro equipo. La historia por semana se comparaba con la semana del
mismo número del año pasado. 2025 tuvo 53 semanas: desde entonces esa queda a 371 días, y no a 364.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: la semana 53 no tenía con qué compararse y salía sin dato | `test_el_anio_pasado_es_la_semana_de_364_dias_antes` |
| R1 | Meta: comparar con la semana que cae en las mismas fechas. Roles: DOM, MLX y QRE | La misma |
| R2 | La semana del 6 al 12 de diciembre de 2026 se comparaba con la del 30 de noviembre al 6 de 2025. Las series por día y la página de los expertos ya usaban 364 | `test_el_anio_pasado_sale_de_la_sala_o_de_la_referencia` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_serie.py` resta `UN_ANIO`, igual que las series por día. Se quitó `_hace_un_anio`. También la descripción de `haceUnAno` en el contrato | Las pruebas de `test_tablero_serie.py` |
| R6 | Probado a los dos lados del cambio de año, y con las semanas vecinas presentes para que tomar la de al lado falle | `test_el_anio_pasado_es_la_semana_de_364_dias_antes` |
| R7 | Pasada la primera semana de enero de 2027 las dos cuentas dan lo mismo | El tercer y el cuarto caso de esa prueba |
| R8 | Informe en el PR, con los colores que cambian | Sin prueba: es un informe |

## Qué colores cambian

Con los datos del 29 de diciembre, dos semanas contra las del año pasado. Ningún corte se tocó.

| Diarreas en | Antes | Ahora |
|---|---|---|
| Perú | +22,0 %, ámbar | +24,7 %, ámbar |
| Amazonas | +10,0 %, verde | +16,4 %, **ámbar** |
| Huancavelica | +14,1 %, verde | +17,8 %, **ámbar** |
| Tacna | +12,1 %, verde | +22,5 %, **ámbar** |

Neumonías pasa de −4,9 a 0,0 % y respiratorias, de −6,4 a −1,6 %: siguen en verde.

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Dejar el mismo número de semana | Es como lo publica el CDC, pero compara fechas distintas durante todo 2026 |
| Promediar las dos semanas vecinas | Suaviza el año pasado y no este |
| **364 días** | Elegida. Mismo día de la semana y casi las mismas fechas |

1. El acumulado del año sigue por semana epidemiológica. Fixed: eso no lo calcula este archivo y no cambia.
2. Cada año se corre un día frente al calendario. Trade-off T517.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T517 | Un año son 52 semanas justas | La semana de Navidad puede quedar un día corrida de un año a otro |
