# El nombre nuevo no debe anular una restricción escrita para el anterior

PR #547, SHA 5261f44a. La integración con main 338b1e93 no choca. El acuerdo de #234 exige un solo nombre genérico y respetar una negativa; no cambia el encabezado ni se hacen pedidos reales.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se reprodujo una regla Allow más larga de un nombre que anulaba el Disallow de otro; Python y n8n devolvían permitido. | test_no_se_elude_el_rechazo_de_un_nombre_por_el_allow_del_otro: tres casos fallan antes |
| R1 | La política del token actual y su fallback se respetan; una restricción explícita del nombre anterior se conserva. SEC/QRE y revisión del dueño pendientes. | test_nombre_generico.py, n8n/test/lib.test.mjs |
| R2 | RFC 9309 §2.2.1 y §2.2.2: https://www.rfc-editor.org/rfc/rfc9309.html. Se unen grupos del mismo token, no grupos de tokens diferentes. | pruebas test_registry.py y n8n/test/lib.test.mjs de reglas y empates |
| R3 | Ruta A: mezclar reglas y elegir la más larga (permite la ruta rechazada). Ruta B: cada política decide si permite y se requiere ambas, elegida. | Tres pruebas de conflicto entre nombres, incluida política * actual |
| R4 | Cinco casos: Allow nuevo contra Disallow viejo y viceversa; wildcard actual con solo grupo viejo; wildcard no anula grupo actual explícito; múltiples grupos del mismo token conservan regla larga. | test_nombre_generico.py y n8n/test/lib.test.mjs |
| R5 | Se separa selección y evaluación de políticas en Python y JS; se regenera n8n/dist. | 97 Python pasan, 282 n8n pasan |
| R6 | Las 3 pruebas de regresión fallaron antes, pasan después. Sin ampliar techo. | tools.complexity, test_complexity.py, n8n/build.mjs --check |
| R7 | Simular un sitio que agrega Disallow explícito para nombre anterior, o que bloquea en *, sin acceder a ninguna fuente. | prueba de tres casos y de los nombres actuales |
| R8 | Cambia únicamente esta decisión de acceso, en dirección conservadora; no valida todas las fuentes ni autoriza a rodear un rechazo. | Sin prueba: informe de evidencia |

Compensación: con una política más restrictiva se pueden dejar de recoger datos anteriormente permitidos por error. Es preferible mostrar falta y solicitar permiso. Las reglas especiales ya documentadas por el proyecto para fuentes públicas se revisan aparte: este cambio no las amplía.
