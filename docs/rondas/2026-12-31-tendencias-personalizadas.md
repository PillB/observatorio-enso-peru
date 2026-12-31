# Flechas y pronóstico semanal al personalizar

La causa: `listo` solo comparaba conteos no semanales, y al cambiar el número perdía el cambio. Para una ocupación derivada, usar el valor anterior de camas libres en vez de la ocupación también daría el signo contrario.

| Ronda | Decisión y evidencia | Prueba |
|---|---|---|
| R0 | Reproducir selección UCI y precios con una lectura anterior y la historia real del 29/12. | `tablero-tendencia-indicador.test.mjs` |
| R1 | Comparar el indicador mismo, no el anterior que tenía la tarjeta; evitar una flecha diaria junto a un acumulado anual. | precio, camas y semanas cerradas |
| R2 | Evaluar ingenuo, media móvil, SES, Holt amortiguado, y en series diarias estacional ingenuo y Holt-Winters aditivo. [FPP, rolling origin](https://otexts.com/fpp3/tscv.html). MAE del mismo horizonte, mínimo cuatro orígenes; empate a favor del más simple. | constante, tendencia, historia real |
| R3 | No imputar huecos ni semanas que todavía suben; el corte real limita el horizonte y los porcentajes no pasan de 100. | hueco, dato incompleto, UCI |
| R4 | El porcentaje observado se separa de la magnitud normalizada para el umbral; puntos porcentuales no son cambio relativo. | precio, umbral y ocupación |
| R5 | Mostrar cambio junto a flecha del indicador elegido y proyección aparte, sin alterar el semáforo; razón de ausencia y MAE en detalle. | render de tarjeta real |
| R6 | Comparar la misma selección al volver a cargar. | `test_personalizar_no_pierde_flecha_y_pronostico_en_uci` |
| R7 | Techo de complejidad, pruebas anteriores, CI de navegador. | `tools.complexity`, test de Python y Node |
| R8 | Pendiente revisión ajena DOM/DSV/UXA, Chromium y publicación. No se declara listo mientras falten. | CI del SHA y manifiesto público |

## Red team y límites

- No usar datos futuros en entrenamiento: cada origen solo recibe el prefijo.
- Un dato sin publicar no equivale a cero; se usa el tramo continuo, no se rellena. Una fecha futura/atrasada no genera predicción presentable.
- No se estima un año completo con pocas semanas ni se confunde promedio de próxima semana con el acumulado de noviembre. Los modelos que requieren historia larga no son elegibles.
- La MAE de selección no es una evaluación externa ni un intervalo de confianza. Cuatro orígenes son un mínimo operativo; no garantizan calidad. En escenario de datos cambiantes se debe revalidar. La comparación con ingenuo es visible.
- La ocupación usa denominadores del mismo día de cada semana. Una proyección de porcentaje permanece en [0, 100]; no extrapola el número de hospitales.
- El porcentaje de cambio real usa el valor anterior real; si es cero no hay porcentaje. No se interpreta el color de una predicción como alerta oficial.
- Una fórmula arbitraria sin historia de la misma fórmula queda sin proyección; no se le presta la historia de otro indicador. Los acumulados, alertas oficiales y cifras mínimas no son pronósticos estadísticos semanales.
- El bloque nuevo está acotado a las tarjetas personalizadas, para no agrandar de golpe el modo sala ni el tablero de siempre; puede aumentar el alto en la vista personalizada. La flecha y la magnitud son texto, no solo color; falta comprobar el layout real en Chromium.

No se agrega un ID T si no se ha reservado uno con el equipo. Compensaciones: cobertura limitada a medidas con historial comparable; modelos sencillos con hiperparámetros fijos (sin optimización de toda la historia ni búsqueda con datos futuros); pronóstico puntual, no intervalo calibrado; el resultado de la comparación de modelos no sustituye un modelo epidemiológico o de peligros especializado.

## R9: activación automática y prueba de deriva

No hay una fecha o lista fija de indicadores habilitados por cantidad de datos. Cada actualización del tablero evalúa los datos de la misma medida y vuelve a seleccionar un modelo; pasa de «Pronóstico: datos insuficientes» a una proyección sin cambiar código ni preferencias cuando pasa las guardas. Una semana provisional no habilita la estimación; si se pierde continuidad o el corte caduca, vuelve a mostrar datos insuficientes. Una medida sin contrato de historia comparable necesita antes que su fuente publique esa historia.

| Medida en fixture real del 29/12 | Modelo seleccionado | Estimación (30/12–05/01) | MAE semanal vs ingenuo |
|---|---|---:|---:|
| Ocupación hospitalaria | Media móvil | 72,43 % | 1,54 vs 1,95 pp |
| Camas libres | Ingenuo estacional | 4452,43 | 143,71 vs 719,94 |
| Ocupación UCI | Media móvil | 84,38 % | 0,98 vs 2,12 pp |
| Camas UCI libres | Media móvil | 177,93 | 10,17 vs 36,17 |
| Ocupación UVICLIN | SES α=0,5 | 73,66 % | 1,90 vs 2,38 pp |
| Camas UVICLIN libres | Holt-Winters aditivo | 205,64 | 13,67 vs 54,34 |
| Cortes de agua en curso | Media móvil | 30,86 | 3,27 vs 8,18 |
| Cortes imprevistos | Media móvil | 23,14 | 1,80 vs 3,79 |

Ocho de 71 medidas evaluadas tuvieron historia suficiente en ese fixture; no son predicciones en vivo. Los errores se miden sobre 4–5 orígenes de selección, no en un conjunto independiente; no se extrapola su superioridad a futuros eventos extremos.

## R10: navegador real, reloj del servidor y del equipo

La primera ejecución de Chromium descubrió un fallo de la prueba, no un defecto del indicador: la API de prueba fijaba su cabecera Date al 04/01 y la página al 29/12; el código corregía el reloj y rechazaba las camas atrasadas. Se usa la hora de servidor 29/12 18:20 UTC (después de la publicación archivada). Resultado local Chromium 158: 2/2, 1366×768 y 390×844, cambio a UCI, recarga, después selección de UCI por dengue sin historia y aviso visible. No sustituye CI oficial de Chromium/otros motores. No se ha cambiado la política de frescura.

## R11: desbloqueos de main, sin esperar el visor
Los dos fallos preexistentes señalados por #572 se reproducen en 22272099: la herramienta combustibles_precios.py no tenía DOM/DSV y la prueba de zoom de Alimentos buscaba Imprimir en una cabecera que ofrece Personalizar. Se portan solamente las dos correcciones de #572, no su implementación. La prueba de roles queda más estricta (ruta nueva con roles), la de zoom sigue comprobando ancho y visibilidad del control realmente presente. Resultado local: 70/70 de indicadores/proceso no-browser con TAP explícito y el caso browser Alimentos 1/1 en Chromium 158. No se rebajan las puertas de merge.

## R12: detalle accesible y compatibilidad de dibujos
La tarjeta y la ventana de información usaban dos caminos: `conColorEn` no adjuntaba serie y `listaDe` omitía el detalle si no había lugares. Se comparte la función que prepara la historia y se muestra el valor, corte, modelo y error también en la ventana, accesible al tocar «i». Prueba Node con la misma fila archivada y navegador de 390×844 y 1366×768 pasan. Dos pruebas de «tira»/«matriz» fallaban también en main 22272099 con Chromium 158: la caja inline del texto comenzaba 2 px encima del final de la cifra. Se hace explícitamente block fuera de modo sala; pasan ambas, sin relajar aserción. Suite amplia anterior 150/152 (solo aquellos dos), repetición dirigida 2/2. La integración con el deslizador de #568 debe preservar la advertencia como información esencial.
