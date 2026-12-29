# Cortes de agua potable (rama solo de datos)

`cortes_sunass.csv` reúne los cortes de agua potable que publica la Sunass en su [registro de interrupciones](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html), con el lugar y la razón que da la ficha de cada corte. Lo escribe un flujo de n8n que corre cada 3 horas, de 7:00 a 22:00 de Lima, si el equipo donde vive está encendido. Pide desde dos semanas atrás hasta dos semanas adelante, así que incluye cortes anunciados que todavía no empiezan. No está unido a `main` y no lleva código.

`estado.json` cuenta la última corrida: `completo`, `parcial` o `sin_novedades`, y las fichas que no abrieron.

Dirección para leerlo: `https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-cortes-agua/cortes_sunass.csv`

| Columna | Qué es |
| --- | --- |
| `codigo` | Código del corte en la Sunass. No se repite |
| `ubigeo`, `departamento`, `provincia`, `distrito` | Lugar. Si el corte toca varios distritos, `ubigeo` es el de la provincia. Leer `ubigeo` como texto: puede empezar con cero |
| `direccion` | Dirección que escribió la empresa; si no la puso, la localidad |
| `inicio`, `retorno_previsto` | Hora de Lima. El retorno es el anunciado: no confirma que el agua volvió |
| `tipo` | `imprevista` o `programada` |
| `causa` | Razón del corte, en palabras uniformes |
| `motivo` | Razón que marcó la empresa |
| `causa_origen` | De dónde salió `causa`: `ficha`, `regla`, `modelo`, `agente` o `pendiente` (se vuelve a intentar) |
| `conexiones`, `cifra_dudosa` | Conexiones afectadas; no sumar las que llevan `si` en `cifra_dudosa` |
| `horario_dudoso` | `si` cuando el retorno no es posterior al inicio |
| `empresa`, `estado_registro` | Empresa de agua y estado del registro |
| `horas` | Duración anunciada de la fila |
| `horas_seguidas` | Duración del corte en la zona: suma los tramos seguidos del mismo lugar |
| `densidad` | Habitantes por km² del distrito (población del INEI de 2022) |
| `alerta` | `rojo`, `naranja`, `amarillo`, `verde` o `sin dato` |

**Alerta.** Más de 8 horas seguidas es `rojo`. De 6 a 8 es `amarillo`, o `naranja` si el distrito tiene 1500 hab/km² o más. De 4 a menos de 6 es `verde`, o `amarillo` en esos distritos densos. Menos de 4 es `verde`. La alerta no dice si el corte sigue: para eso hay que comparar `inicio` y `retorno_previsto` con la hora actual.

Contar filas no es contar fallas: algunas empresas parten un mismo corte en tramos seguidos, uno por fila.

Una celda vacía significa que no hay dato, no que sea cero.
