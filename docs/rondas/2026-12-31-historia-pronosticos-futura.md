# Activación futura: series de fotos nacionales comparables
Complementa #574 sin retrasar su primera publicación. Auditoría de `ext_serie.py`: las series semanales conocidas crecen desde octubre/noviembre; la ventana diaria de 56 a 364 días y la memoria de 728 días permiten validación. Dos medidas adicionales sí tienen fotos comparables sin historia para el pronóstico: tramos nacionales interrumpidos (MTC) y camas UCI ocupadas por dengue (MINSA).

| Ronda | Qué se hizo | Prueba independiente |
|---|---|---|
| R0 | Distinguir foto de tramos cerrados del acumulado de nuevos cierres; parte nacional de MINSA no debe revelar los pequeños. | Contratos de `ext_mtc.vias` y `ext_camas._personas`. |
| R1 | Guardar una foto por día con el registro de la fuente más próximo al mediodía, sin duplicar ni inventar lecturas. | `test_fotos_pronostico_acumulan_una_lectura_por_dia_sin_imputar_faltantes`. |
| R2 | No habilitar fórmulas de suma sobre fotos; metadato independiente `pronostico: promedio`. | El mismo 15 durante una semana pronostica 15, no 105. |
| R3 | Simular pérdida de vigencia y supresión; no convierte un día sin datos en cero. | Dos huecos distintos conservados en una ventana de 56 días. |
| R4 | Al elegir un indicador de siempre en un tema personalizado, marcar solo su presentación; no convertirlo a fórmula ni alterar su semáforo. | Fixture real de servicios y transporte, antes/después de adjuntar historia sintética. |
| R5 | Pruebas de toda la lógica del tablero y techo de complejidad. | Suite Node y CI. |
| R6 | No completar retrospectivamente fotos faltantes con el acumulado; los nuevos datos desbloquean automáticamente cuando cumplen la validación. | Prueba de 56 corridas y transición en #574. |
| R7 | Revisión DOM/DSV/UXA y del contrato de publicación. | Pendiente CI y revisión ajena. |
| R8 | Fusionar después de #574 y verificar manifest y actualización real. | Sin prueba: se comprueba en el sitio publicado, después de unir. |

## Compensaciones y deriva
- Solo historial nacional de fotos, no se promete a nivel de provincia/departamento. No se inventan las observaciones anteriores; se empieza a recopilar cuando se despliegue. En una semana próxima, 15 tramos en promedio no significa que se cierren 105 tramos.
- La lectura del MTC tiene fecha y alcance de toda la red nacional; si cambia cobertura de reporte, se debe revisar la comparabilidad y no rellenar huecos. MINSA suprime poblaciones pequeñas: la fecha suprimida queda en null.
- Los cortes de luz de las últimas 24 h no son una foto anclada al último inicio de corte: antes de automatizar su historia de fotos hay que identificar el instante real de cálculo (no mezclar el acumulado de nuevas incidencias). Las declaratorias de emergencia de combustible cuentan normas administrativas; sus fechas conocidas de inicio/vencimiento exigen un método estructural, no fingir demanda ni escasez con Holt-Winters. Avisos oficiales, acumulados anuales, mínimos parciales y fórmulas sin serie propia quedan sin pronóstico.
- Reservar pronóstico para tarjetas personalizadas preserva la disposición original. Su revisión visual en teléfonos y zoom 200 % queda pendiente.
