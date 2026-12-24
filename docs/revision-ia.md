# Revisión automática de los PR de colaboradores

Cuando Mirloct abre un PR, o le sube commits, Claude lo revisa y deja sus comentarios en español en pocos minutos. Los
PR de otras personas y los de Dependabot no se revisan solos. La revisión es un consejo: no aprueba, no pide cambios y
no bloquea la fusión.

Flujo: [`revision-ia.yml`](../.github/workflows/revision-ia.yml). Código: [`scripts/revision-ia/`](../scripts/revision-ia/).

## Qué deja en el PR

- Un comentario fijo, que se actualiza en cada corrida: qué hace el PR, cuántos hallazgos hay y qué archivos no se
  revisaron por completo.
- Un comentario por hallazgo, en su línea: en qué caso falla, qué sale mal y cómo se corrige.
- Si no pudo revisar, el comentario fijo lo dice con el motivo y la corrida queda en rojo. Nunca aparece como «sin
  hallazgos».

Un PR en borrador espera a que se marque como listo. Un push nuevo cancela la revisión en curso y empieza otra, que
lee los hilos anteriores para no repetirlos.

## Uso

| Quiero… | Cómo |
|---|---|
| Revisar un PR de cualquier autor | *Actions → revision-ia → Run workflow*, con el número del PR. Sin marcar «Comentar en el PR», el resultado queda solo en el resumen de la corrida |
| Sumar o quitar a una persona | La lista de usuarios de GitHub en la condición del trabajo `revisar` de `revision-ia.yml` |
| Cambiar qué busca o cómo escribe | [`instrucciones.md`](../scripts/revision-ia/instrucciones.md). También lee [`AGENT.md`](../AGENT.md) |
| Usar otro modelo | La variable `REVISION_IA_MODELO` del repositorio. Sin ella, el que da por omisión el plan |
| Apagarla | *Actions → revision-ia → ⋯ → Disable workflow* |

## Configuración (una vez)

Hace falta ser administrador del repositorio. **Antes de fusionar el flujo**, porque sin la política del paso 1 GitHub
marca una corrida fallida en cada PR:

```bash
scripts/revision-ia/configurar.sh
```

El guion hace estos tres pasos, que también se pueden hacer en la web:

1. *Settings → Actions → Policies*: una política activa para el archivo `.github/workflows/revision-ia.yml` que permita
   los eventos `pull_request_target` y `workflow_dispatch`. GitHub
   [bloquea `pull_request_target` en los repositorios públicos](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)
   desde el 2 de diciembre de 2026.
2. *Settings → Environments*: el entorno `revision-ia`, con *Selected branches and tags* y solo la rama `main`.
3. En ese entorno, el secreto `CLAUDE_CODE_OAUTH_TOKEN` con lo que muestra `claude setup-token`. Dura un año. No lo
   guardes también como secreto del repositorio.

## Costo

No hay un cobro aparte: usa el plan de Claude de quien generó el token, con sus mismos límites. En las pruebas, un PR
chico gastó el equivalente a 0,5 dólares de la API y uno de 4400 líneas, 2,9. Cada push a un PR abierto es otra revisión.
Si el plan llega a su límite, el PR lo dice. Los equipos de GitHub Actions son gratis en un repositorio público.

## Seguridad

El riesgo: un modelo lee texto que escribió otra persona, en una corrida que tiene un secreto. Un PR puede traer
instrucciones escondidas para el modelo. Lo que lo contiene:

| Barrera | Qué impide |
|---|---|
| `pull_request_target`, sin descargar el PR | El flujo, las instrucciones y `AGENT.md` salen de `main`. El PR se lee solo como diff, en texto: ni su código ni su `CLAUDE.md` se ejecutan o se cargan |
| Claude solo tiene Read, Grep y Glob, en modo `dontAsk` | No hay consola, escritura ni red, y no puede leer fuera de la carpeta |
| Dos trabajos separados | El que tiene el secreto de Claude no puede escribir en GitHub; el que comenta no tiene el secreto ni corre un modelo |
| Secreto en un entorno limitado a `main` | Un colaborador que edita un flujo en su rama no lo puede leer. Un secreto del repositorio sí lo podría leer |
| El texto se limpia antes de publicarse | Sin menciones, imágenes, HTML ni sugerencias de un clic; lo que parece una credencial se oculta |
| Acciones fijadas por SHA y Claude Code por versión y huella | Una versión alterada no entra sola |

`python/tests/test_revision_ia.py` falla si se quita una de estas barreras.

Lo que queda: un texto hábil en el PR puede lograr que la revisión calle un problema o diga algo falso. Por eso no
cuenta para fusionar, y un PR «sin hallazgos» no es un PR seguro.

## Por qué esta opción

Comparadas en diciembre de 2026 para este caso: repositorio público en una cuenta personal, sin estrellas, y revisar a
un solo autor, desde una rama o desde un fork.

| Opción | Por qué no |
|---|---|
| [CodeRabbit](https://docs.coderabbit.ai/management/plans.md) | Con menos de 10 estrellas [hay que pedir cada revisión a mano](https://kb.coderabbit.ai/articles/8856795235-how-do-i-activate-coderabbit-pro-for-my-open-source-project). Solo tiene lista de autores excluidos, y su aplicación pide escribir en el código y en los flujos |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/code-review) | En un repositorio personal, la revisión automática depende de la licencia de quien abre el PR: Mirloct tendría que pagar 10 dólares al mes |
| [Claude Code Review](https://code.claude.com/docs/en/code-review.md) | Solo en los planes Team y Enterprise |
| [Tarea programada de Claude](https://code.claude.com/docs/en/routines.md) con filtro de autor | Actúa con la cuenta de GitHub del dueño, parte del código del PR y no hay confirmación de que atienda forks |
| [claude-code-action](https://github.com/anthropics/claude-code-action) | La alternativa más cercana. Descarta los forks salvo que se active una opción, y su modelo corre con un token que puede comentar. Aquí el modelo no tiene token de GitHub |
| Greptile, cubic, Bugbot, Codex, Gemini | De pago para este caso, sin filtro por autor o cerrados |

Ningún estudio independiente señala un mejor revisor: los resultados cambian según quién mide. Lo que sigue se midió en
este repositorio.

## Qué se probó

Con PR reales de este repositorio y sin publicar nada (24 de diciembre de 2026):

| PR | Tamaño | Tiempo | Gasto equivalente | Resultado |
|---|---|---|---|---|
| #223, un flujo | 1 archivo | 32 s | 0,47 dólares | 2 hallazgos. Uno, confirmado leyendo el código, ya estaba en `main` |
| #219, avisos del SENAMHI | 3 archivos | 34 s | 0,56 | 2 hallazgos. Uno, confirmado igual, ya estaba en `main` |
| #219 con dos errores puestos a propósito | 3 archivos | 39 s | 0,65 | Encontró los dos, como críticos, y el anterior |
| #153 | 13 archivos, 1108 líneas | 2 min | 1,79 | 6 hallazgos, sin contrastar uno por uno |
| #225, el primero de Mirloct, en su primer commit | 32 archivos, 4405 líneas | 3 min | 2,94 | 10 hallazgos |

El #225 ya tenía una revisión hecha aparte, con diez observaciones: esta encontró siete, entre ellas las cinco que
aquella pedía corregir antes de fusionar. No vio un nombre de campo distinto al del contrato, un indicador que da solo el
departamento con más casos ni una diferencia entre la ANA y el SENAMHI. Sumó tres que aquella no tenía y que se
comprobaron en las tablas: un estado «resuelto» con recuperación parcial, dos distritos ausentes y una nota que contradice
su tabla. La comparación la favorece un poco: leyó la descripción del PR ya corregida, que menciona varios de esos puntos.

Son cinco corridas, no una medida de cuántos errores se le escapan.

## Límites conocidos

- No ejecuta el código ni las pruebas: revisa leyendo. Eso lo hace [`ci.yml`](../.github/workflows/ci.yml).
- No abre los enlaces de las fuentes, así que no comprueba una cifra contra su documento original.
- No incluye las copias de fuentes de `python/tests/fixtures/`, los archivos generados ni los binarios, y de un diff de
  más de 3000 líneas lee las primeras 3000. El comentario fijo los nombra.
- Publica como mucho 10 hallazgos por corrida y dice cuántos dejó fuera.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| «Event 'pull_request_target' is not allowed» en la corrida | Falta la política: `scripts/revision-ia/configurar.sh` |
| «Falta el secreto CLAUDE_CODE_OAUTH_TOKEN» | Igual, el mismo guion |
| Motivo con «authentication» o «401» | El token venció o se revocó: genera otro con `claude setup-token` y repite el guion |
| Motivo con «limit» | El plan llegó a su límite de uso. Lanza la revisión a mano cuando se renueve |
| «Claude Code salió con 124» | Pasó de 20 minutos. Conviene partir el PR |
