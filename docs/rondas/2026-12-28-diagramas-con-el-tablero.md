# 2026-12-28 · Diagramas de arquitectura y documentos al día, con el Tablero

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La última puesta al día completa fue #209 (22 de diciembre). Desde entonces entraron unas 50 fusiones, y los diagramas no tenían ninguna caja del Tablero, que ya estaba en producción. #260 y #318 también cambian `docs/arquitectura.json` | Sin prueba: `--check` no puede avisar de algo que nadie dibujó |
| R1 | Describir solo lo fusionado en `main`: primero hasta `e35ce1b`, ya publicado (`20261228T0220Z-90a8ff08`), y después #260, #322, #257, #326, #318, #273, #331, #334, #336, #332, #319, #330, #339, #341, #344 (con #292 y #293), #328 y #325, que entraron mientras este PR esperaba. No tocar código, flujos, `AGENT.md` ni `CLAUDE.md`. Sin revisar por QRE, SEC, DOM ni UXA | `python -m tools.architecture --check` |
| R2 | Cada afirmación se comparó con el código, los flujos, las corridas de GitHub Actions y los archivos publicados. El campo `evidence` de cada caja dice de dónde sale | `--check` comprueba que los archivos y los símbolos citados existan |
| R3 | Alternativas para el Tablero: una sola caja en el diagrama completo (esconde sus robots, su base y sus fallas), un diagrama aparte (deja de estar unido a lo demás) u ocho cajas y dos anexos. Se eligió la tercera. Las tormentas de #260 van en caja y anexo propios (A17), porque se calculan en otra máquina y fallan de otro modo. El reloj de n8n de #318 tiene caja propia: no corre hasta que alguien lo active, y dentro de otra caja eso no se vería | `test_architecture_annexes_detail_every_box_and_stay_in_sync` |
| R4 | Cinco objeciones abajo | Las que se citan |
| R5 | Completo: 67 cajas y 138 conexiones (antes 57 y 117). Simplificado: 12 cajas. Anexos nuevos A15, A16 y A17, y correcciones en los otros 14. Se corrigieron 34 documentos | Pruebas de cuentas, códigos, infraestructura, registro y arquitectura |
| R6 | Una segunda lectura, hecha por sesiones que no escribieron los cambios, encontró 47 cosas que corregir en el repositorio, unas nuevas y otras de antes. La más repetida: más de diez lugares decían que el portal del ENFEN no responde desde GitHub Actions, y responde desde el 30 de noviembre, como tarde. Lo de #260 tuvo su propia segunda lectura, con 22 observaciones: 21 corregidas y una fuera de alcance, un comentario viejo en `ambiente.py` | Las mismas pruebas, otra vez tras corregir |
| R7 | Lo que puede envejecer lleva su fecha: cada cuánto corre de verdad `tablero.yml` y desde dónde responde el portal del ENFEN | Sin prueba: son mediciones fechadas |
| R7, la CI | Al sumar cajas por #257 y #318 fallaron dos pruebas: una buscaba una caja de A2 por su posición, y el reloj de n8n no tenía lugar en el simplificado. Ahora la busca por su nombre, y el reloj va en «Tablero» | `test_architecture_counts_come_from_the_code`, que falla si se cambia la cifra, y `test_architecture_diagrams_are_drawn_from_the_model` |
| R8 | Quedan fuera los errores de código que se encontraron al leer; van en el PR | Sin prueba: informe |

## Compensaciones de antes que cambiaron

Las filas de [TRADEOFFS.md](../TRADEOFFS.md) ya no se editan. Al leer el código, dos dicen algo que ya no es así:

- T39: la página de tormentas pide el cálculo cada 14 minutos si está al día, y cada 2 a 11 si no llega uno nuevo. Con el cálculo
  detenido, el cupo gratis de Cloudflare alcanza para unas 1 500 pestañas abiertas 12 horas, no 2 000.
- T41: `tablero-dengue.yml` también instala desde la memoria de Actions con permiso de escribir. `tablero-tormentas.yml` la usa,
  pero solo corre pruebas, sin token ni permiso de escribir.

## Decision red team

Nueve cajas y tres anexos para el Tablero, en los mismos diagramas del observatorio.

1. Prometer «cada hora» cuando no pasa. `tablero.yml` pide cuatro turnos por hora, pero del 25 al 28 de diciembre pasaron de 3,5 a 8 horas entre envíos. Fixed: la caja, el recorrido y A15 dicen lo programado y lo medido.
2. Dar por funcionando lo que no calcula, o al revés. La página de tormentas se publicó el 28 de diciembre a las 11:21 sin ningún cálculo, y el primero llegó hacia las 12:00, cuando los diagramas ya decían que no llegaba ninguno. Fixed: la caja, A16 y A17 dicen desde cuándo calcula y qué muestra la página si la Mac se apaga.
3. Contar por el diagrama algo de la organización que usa la mitad interna. Fixed: solo se describe lo que ya está en el código público, sin nombres, cuentas ni datos.
4. El diagrama completo queda más denso. Fixed: ninguna línea cruza una caja y ningún texto se sale (medido en los 38 dibujos, en claro y en oscuro). Gap: en cerca de la mitad de los números pasa otra línea por encima; ya pasaba en 58 de 117. Se arregla en `edge_svg`, dibujando los números al final.
5. Una evidencia que cita un nombre dentro de un archivo que no es Python no se comprueba: solo que el archivo exista. Gap: ampliar `check_evidence` a JavaScript.

**29 de diciembre.** Se suma lo fusionado desde la #326 hasta la #408: cinco temas con semáforo y mapa, indicadores a elección, los relojes de n8n y
Cloudflare, la revisión diaria de pluviómetros y ríos, las tormentas en Google Cloud, los cortes de luz de OSINERGMIN, las lagunas del INAIGEM y el
radar a 2 horas. Límite: se dibuja lo que dicen el código y los documentos; no se comprobó en las cuentas de Google ni de n8n.
