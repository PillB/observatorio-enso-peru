# 2026-12-28 · Una bajada colgada ya no detiene la publicación

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La publicación 52391957757 se quedó en «Fetch the Peru relay copies» desde las 5:09 hasta las 5:38 p. m. de Lima, cuando se canceló. En las tres corridas anteriores ese paso tomó 7 u 8 segundos, y desde otra máquina la rama respondía al instante. Los pasos que bajan ramas no tenían plazo: los habría cortado el del trabajo entero, 85 minutos | Datos de la corrida |
| R1 | Meta: que una bajada que no responde se corte sola, se repita y, si no llega, la publicación siga y lo diga. Puertas: G1, G4, G6. Roles: QRE, DSV | Sin prueba: es la meta |
| R2 | Bajan ramas de datos cuatro pasos de `observatory.yml`, y un quinto pide el histórico por la API. Solo el de dengue repetía, y ninguno tenía plazo | `test_trae_rama.py` |
| R3 | Rutas: un plazo por paso (corta, pero pierde la copia del Perú a la primera), los límites de velocidad de git (no cubren una conexión que nunca abre) o un plazo por intento con tres intentos. La tercera | `test_una_bajada_que_se_cuelga_se_corta_y_se_repite` |
| R4 | Tres formas de fallar, abajo | Abajo |
| R5 | `scripts/ci/trae-rama.sh` para las tres ramas que van a una carpeta; `timeout` en la de dengue y en la del histórico | `test_trae_rama.py` |
| R6 | Con un git que se cuelga dos veces, los pasos escritos en el flujo terminan con la copia puesta. Con los pasos de antes, las pruebas no terminan | `test_una_bajada_que_se_cuelga_se_corta_y_se_repite` |
| R7 | Se cuelga la consulta y no la bajada; nunca responde; la rama no existe; no se puede preguntar por los documentos subidos a mano | `test_si_nunca_responde_la_publicacion_sigue_y_lo_dice`, `test_no_poder_preguntar_por_los_documentos_no_es_que_nadie_subio_nada` |
| R7b | `test_los_lugares_no_salen_del_navegador` falló por azar en los PR 337, 355 y 358: contaba como pedidos suyos los últimos archivos del lector de avisos, que el Tablero trae aparte y en una máquina ocupada llegan tarde. Ahora espera a que termine esa bajada; la comparación exacta sigue igual. Con dos de esos archivos retrasados 700 ms, la prueba de antes falla y la de ahora pasa | `test_los_lugares_no_salen_del_navegador` |
| R7c | En Firefox, `abre` (`test_tablero_pantallas.py`) agotó dos veces los 30 segundos de «networkidle» en la misma prueba, y la siguiente, con la misma página, pasó. Ahora lleva la cuenta de los pedidos: si queda alguno sin terminar falla y lo nombra; si no queda ninguno, la página ya terminó de leer y solo se perdió el aviso del navegador | `abre`, en cada prueba de pantallas |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Decision red team

1. El plazo corta una bajada lenta pero buena. Gap: la rama más grande, data-peru, pesa 179 MB y baja en 8 segundos; con 50 por intento tendría que ir seis veces más lento, tres veces seguidas. Trade-off T270.
2. «No responde» se confunde con «no existe» y la edición calla que faltan documentos. Fixed: `test_no_poder_preguntar_por_los_documentos_no_es_que_nadie_subio_nada`.
3. La edición sale sin la copia del Perú y nadie lo nota. Fixed: el pipeline ya abre la incidencia cuando falta la carpeta (`test_channels.py`), y el paso deja el aviso (`test_si_nunca_responde_la_publicacion_sigue_y_lo_dice`).
4. La descarga del histórico se corta a la mitad y el pipeline lee medio archivo. Fixed: el plazo iba en el paso, que muere sin limpiar; ahora va en la orden y el archivo a medias se borra (`test_el_historico_cortado_a_la_mitad_no_deja_medio_archivo`).
5. Las listas de dengue, que no usan el guion, siguen colgadas o copian lo de otra rama que quedó en FETCH_HEAD. Holds: con una bajada que nunca responde no copian nada y lo dicen (`test_dengue_que_nunca_responde_no_copia_nada_y_lo_dice`).

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T270 | 2026-12-28 | Cada bajada de una rama de datos tiene tres intentos de 50 segundos, y la del histórico uno de 150 | Si GitHub no responde en los tres, la edición sale sin esa copia y con su incidencia | Antes, una sola bajada colgada dejaba el sitio sin ninguna edición nueva hasta por 85 minutos | Si data-peru pasa de 1 GB o una bajada buena tarda más de 45 segundos |
