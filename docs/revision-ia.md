# Revisión automática de los PR de colaboradores

Cuando Mirloct abre un PR, o le sube commits, Claude lo revisa y deja sus comentarios en español en pocos minutos. Este
flujo no revisa solo los PR de otras personas ni los de Dependabot. La revisión es un consejo: no aprueba, no pide
cambios y no bloquea la fusión.

Codex revisa aparte, con la configuración de su propia página: ya lo hacía con los PR de PillB. Tener los dos cubre los
días en que uno llega a su límite de uso.

Flujo: [`revision-ia.yml`](../.github/workflows/revision-ia.yml). Código: [`scripts/revision-ia/`](../scripts/revision-ia/).

## Qué deja en el PR

- Un comentario fijo, que se actualiza en cada corrida: qué hace el PR, cuántos hallazgos nuevos hay, qué commit se
  revisó y contra qué rama, y qué archivos no se revisaron por completo.
- Un comentario por hallazgo, en su línea: en qué caso falla, qué sale mal y cómo se corrige.
- Si no pudo revisar, el comentario fijo lo dice con el motivo y la corrida queda en rojo. Nunca aparece como «sin
  hallazgos».

Un PR en borrador espera a que se marque como listo. Un push nuevo no cancela la revisión en curso: espera a que
publique y luego lanza otra, que lee los hilos anteriores para no repetirlos. De varios push seguidos se revisa solo el
último. Cambiar la rama base del PR no lanza otra: el comentario fijo dice contra cuál se revisó.

## Uso

| Quiero… | Cómo |
|---|---|
| Revisar un PR de cualquier autor | *Actions → revision-ia → Run workflow*, con el número del PR. Sin marcar «Comentar en el PR», el resultado queda solo en el resumen de la corrida |
| Sumar o quitar a una persona | La lista de usuarios de GitHub en la condición del trabajo `revisar` de `revision-ia.yml` |
| Cambiar qué busca o cómo escribe | [`instrucciones.md`](../scripts/revision-ia/instrucciones.md). También lee [`AGENT.md`](../AGENT.md) |
| Usar otro modelo | La variable `REVISION_IA_MODELO` del repositorio. Sin ella, el que da por omisión el plan |
| Apagarla | *Actions → revision-ia → ⋯ → Disable workflow* |

## Configuración (una vez)

Hace falta ser administrador del repositorio, `gh` con esa sesión y Claude Code. **Antes de fusionar el flujo**, porque
sin la política del paso 1 GitHub marca una corrida fallida en cada PR. Mientras el guion no esté en `main`, se corre
con la orden que trae la descripción del PR #228; después, así:

```bash
scripts/revision-ia/configurar.sh
```

Terminó bien solo si la última parte dice «Listo». Se puede correr de nuevo: corrige lo que haya cambiado. Hace estos tres
pasos, que también se pueden hacer en la web:

1. *Settings → Actions → Policies*: una política activa para el archivo `.github/workflows/revision-ia.yml` que permita
   los eventos `pull_request_target` y `workflow_dispatch`. GitHub
   [bloquea `pull_request_target` en los repositorios públicos](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)
   desde el 2 de diciembre de 2026. En pruebas públicas
   ([una](https://github.com/Exypte/pull-request-target-default-rule),
   [otra](https://github.com/Smith-synapsis-ai/lab-p016-prt-policy-scope)), una política así levantó el bloqueo también
   para los demás flujos del repositorio, y solo volvió al borrarla. Por eso una prueba impide que otro flujo use ese
   evento.
2. *Settings → Environments*: el entorno `revision-ia`, con *Selected branches and tags* y solo la rama `main`.
3. En ese entorno, el secreto `CLAUDE_CODE_OAUTH_TOKEN` con lo que muestra `claude setup-token`. Dura un año. No lo
   guardes también como secreto del repositorio.

Después de fusionar, dos comprobaciones: una corrida a mano en verde dice que el token sirve, y en el siguiente PR de
PillB `revision-ia` tiene que salir como omitida (*skipped*). Si sale como fallida, falta la política.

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
| Secreto en un entorno limitado a `main` | Un colaborador que edita un flujo en su rama no lo puede leer. Un secreto del repositorio sí lo podría leer. No protege de quien puede escribir en `main` |
| El texto se limpia antes de publicarse | Sin menciones, imágenes, HTML, tablas ni bloques de código, que es donde GitHub ofrece aplicar un cambio con un clic; lo que parece una credencial se oculta |
| Acciones fijadas por SHA y Claude Code por versión y huella | Una versión alterada no entra sola |

`python/tests/test_revision_ia.py` falla si se quita una de estas barreras.

Lo que queda:

- **`main` no está protegida.** Un colaborador con permiso de escritura puede subir o fusionar en `main` un flujo que use
  el entorno `revision-ia` y leer el token. Se cierra con una regla en *Settings → Rules* que solo deje escribir en
  `main` al dueño. Ningún flujo se rompe con ella: `probe-sources.yml`, el único que sube algo ahí, deja entonces el
  registro de la semana en una rama y abre un issue con el enlace del PR. Deja apagado *Allow GitHub Actions to create
  and approve pull requests*: ningún flujo lo necesita y, además de abrir PR, permite aprobarlos. Si el token se filtra,
  revócalo en la cuenta de Claude.
- **Un texto hábil en el PR puede lograr que la revisión calle un problema o diga algo falso.** Por eso no cuenta para
  fusionar, y un PR «sin hallazgos» no es un PR seguro.
- **Un colaborador puede gastar el límite del plan** con muchos PR o muchos push. Cada corrida se detiene a los 20
  minutos o al equivalente de 10 dólares.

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
| Greptile, cubic, Bugbot, Gemini | De pago para este caso, sin filtro por autor o cerrados |

[Codex](https://learn.chatgpt.com/docs/third-party/github.md) no está en la tabla porque se usa además de este flujo. Hasta
el 24 de diciembre revisó 50 de los 104 PR de PillB y su límite de uso lo detuvo en otros 48, la última vez el 14 de
diciembre. No revisó el primer PR de Mirloct. Su política de repositorio *All PRs* debería incluirlo; no deja elegir
autores, así que también revisa los de Dependabot. Escribe casi siempre en inglés, revisa al abrir el PR y lee
`AGENTS.md`. Ese archivo existe desde el 28 de diciembre y solo manda a leer `AGENT.md`: por qué, en
[las rondas](rondas/2026-12-28-vista-personal-del-tablero.md) de ese día.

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
| #225 en su segundo commit, con los hilos y el comentario fijo de la primera revisión | 32 archivos | 2 min 20 s | 2,89 | No repitió ninguno de los 8 hilos ya respondidos, repitió el hallazgo sin corregir que no tenía hilo y sumó 3 menores |

El #225 ya tenía una revisión hecha aparte, con diez observaciones: esta encontró siete, entre ellas las cinco que
aquella pedía corregir antes de fusionar. No vio un nombre de campo distinto al del contrato, un indicador que da solo el
departamento con más casos ni una diferencia entre la ANA y el SENAMHI. Sumó tres que aquella no tenía y que se
comprobaron en las tablas: un estado «resuelto» con recuperación parcial, dos distritos ausentes y una nota que contradice
su tabla. La comparación la favorece un poco: leyó la descripción del PR ya corregida, que menciona varios de esos puntos.

Codex revisó los mismos commits del #219 y del #223 sin comentar nada. No sirve para compararlos: los dos errores
confirmados eran anteriores a esos PR.

Son seis corridas, no una medida de cuántos errores se le escapan.

## Límites conocidos

- No ejecuta el código ni las pruebas: revisa leyendo. Eso lo hace [`ci.yml`](../.github/workflows/ci.yml).
- No abre los enlaces de las fuentes, así que no comprueba una cifra contra su documento original.
- No incluye las copias de fuentes de `python/tests/fixtures/`, los archivos generados ni los binarios. De un diff lee
  las primeras 3000 líneas y los primeros 20 000 caracteres de cada una. El comentario fijo lo dice.
- Publica como mucho 10 hallazgos por corrida y dice cuántos dejó fuera.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| «GitHub restricts `pull_request_target` on public repositories by default» en la página de la corrida | Falta la política: `scripts/revision-ia/configurar.sh`. Esa corrida no se puede repetir: sube otro commit o lanza la revisión a mano |
| «Event '…' is not allowed to trigger Actions workflows» | La política no incluye ese evento: el mismo guion la corrige |
| «Falta el secreto CLAUDE_CODE_OAUTH_TOKEN» | Igual, el mismo guion |
| Motivo con «authentication» o «401» | El token venció o se revocó: genera otro con `claude setup-token` y repite el guion |
| Motivo con «limit» | El plan llegó a su límite de uso. Cuando se renueve, usa *Re-run failed jobs* en esa corrida |
| «Claude Code salió con 124» | Pasó de 20 minutos. Conviene partir el PR |
