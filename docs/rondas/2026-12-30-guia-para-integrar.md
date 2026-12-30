# 2026-12-30 · Guía para integrar cambios y datos, y quién aprueba si falta un equipo

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los pasos estaban repartidos entre `AGENT.md`, `REVIEW_ROLES.md`, `operaciones.md` y los documentos del Tablero. Nada decía qué pasa si falta quien aprueba | Sin prueba: es un documento que faltaba |
| R1 | Meta: que otro equipo pueda seguir sin preguntar. Solo cambian documentos | `test_review_roles` |
| R2 | Se leyeron esos documentos, `ci.yml`, `externo.py` y las listas públicas; cada orden y ruta citada sale de ahí | `test_enlaces` |
| R3 | Repetir todo en un documento largo: se desactualiza. Solo enlaces: no da el orden. Elegida: los pasos en orden, y el detalle enlazado | Sin prueba: es una elección de redacción |
| R4 | Cinco formas de equivocarse, abajo | Abajo |
| R5 | `docs/process/INTEGRAR.md` y tres líneas en el supuesto 3 de `REVIEW_ROLES.md` | `test_review_roles` |
| R6 | Se corrieron las pruebas de los documentos | `test_review_roles`, `test_rondas_registradas` |
| R7 | Si cambian las reglas, mandan `AGENT.md` y `REVIEW_ROLES.md`, y la guía lo dice al empezar | Sin prueba: es una frase del documento |
| R8 | El plazo de 2 horas es propuesta nuestra y falta que el propietario lo confirme. No lo revisó ningún otro rol | Sin prueba: es un informe |

## Decision red team

Decisión: si pillb1 no responde en 2 horas, pillb2 revisa, aprueba y fusiona con las mismas comprobaciones.

1. pillb2 aprueba su propio trabajo. Fixed: lo revisa otra sesión que no lo escribió, sección 1 de la guía.
2. Se lee como permiso para todo. Fixed: la guía lista lo que sigue esperando al propietario.
3. Alguien se hace pasar por un equipo, porque todos usan la misma cuenta. Gap: la firma es solo texto; ya pasaba antes de esta regla.
4. Los dos equipos aprueban commits distintos. Fixed: vale solo el commit que está en la PR, y con dos opiniones no se fusiona.
5. Dos horas es poco de noche o mucho en una urgencia. Gap: el plazo lo fija el propietario.
